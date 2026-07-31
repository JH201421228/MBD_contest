# 기능 명세서

## AUTH

### AUTH-001 로그인
- 입력: email, password
- 출력: access/refresh token, user profile
- 실패: 401 INVALID_CREDENTIALS

### AUTH-002 로그아웃
- refresh token 폐기
- client auth state 초기화

## CASE

### CASE-001 Case 생성
- 입력: title, view_type(A4C 기본), notes
- 출력: case_id, status=DRAFT

### CASE-002 Case 상세
- video, quality, segmentation, interpretation, report를 통합 반환

### CASE-003 목록
- status, risk_level, view_type, 기간, 검색어, owner, page, sort 필터

### CASE-004 삭제
- soft delete
- object는 보존정책에 따라 비동기 삭제
- audit 기록

### CASE-005 재분석
- 기존 원본 video 재사용
- 새로운 interpretation revision 생성
- 기존 결과 보존
- segmentation 재사용 여부를 선택할 수 있다. 재사용 시 VLM만 다시 호출한다.

## VIDEO

### VID-001 Presigned URL 발급
- filename, content_type, size_bytes 검증
- object_key는 서버가 생성

### VID-002 Upload Complete
- object 존재, 크기, checksum 확인
- metadata job enqueue

### VID-003 Metadata
- codec, format, duration, FPS, width, height, frame_count
- poster/preview 생성

## QUALITY CHECK

### QC-001 검사 항목
- file integrity
- decoding
- frame count
- FPS
- resolution
- brightness
- contrast
- blur
- motion coverage
- selected/detected view consistency
- ultrasound sector

### QC-002 Score

```text
integrity 20 + resolution 10 + frame 10
+ brightness 10 + contrast 10 + blur 10
+ motion 20 + view 10 = 100
```

- PASS: 70 이상, fatal issue 없음
- WARNING: 50~69
- FAIL: 50 미만 또는 fatal

Fatal:
- decode 실패
- 32 frame 미만
- width/height 112 미만
- non-ultrasound
- view 심각 불일치

## SEGMENTATION

### SEG-001 실행
1. decode
2. frame 처리
3. 2D mask inference
4. threshold
5. largest component
6. hole filling/morphology
7. temporal smoothing
8. overlay/segmented video 생성

### SEG-002 Quality
- mean confidence
- failed frame ratio
- temporal consistency
- mask coverage

판정:
- SUCCESS: failed ≤10%
- WARNING: 10~25%
- FAILED: >25%

### SEG-003 Fallback
- sector crop + LV 예상 ROI crop
- 결과에 `fallback_used=true`

## QUANTIFICATION

Segmentation task의 후처리 단계로 함께 수행하며 결과를 `segmentations.lv_metrics_json`에 저장한다.

### QNT-001 LV Area Curve
- frame별 mask 면적을 픽셀 및 정규화 값으로 산출
- 이동평균 smoothing 후 저장

### QNT-002 Cardiac Phase
- area curve 최대점을 ED, 최소점을 ES로 판정
- 다중 cycle이면 첫 완전 cycle을 대표 cycle로 선택
- 산출: `ed_frame_index`, `es_frame_index`, `cycle_count`, `heart_rate_bpm`(FPS 기반 추정)

### QNT-003 EF-proxy
```text
ef_proxy = (area_ED - area_ES) / area_ED × 100
```
- 단일 평면 면적 기반 근사값이며 임상 EF가 아니다. UI·리포트에 `EF-proxy (area-based)`로 표기한다.

### QNT-004 Regional Wall Motion Index
- LV mask 경계를 6개 sector(basal/mid/apical × septal/lateral)로 분할
- sector별 ED→ES 반경 변화율(fractional shortening)을 계산
- 전체 평균 대비 편차가 큰 sector를 `hypokinetic_candidate`로 표시

### QNT-005 Key Frame 선정
- 기본: ED frame, ES frame
- 추가: hypokinetic_candidate sector가 가장 두드러진 frame 최대 2장
- 총 2~4장을 VLM 입력 이미지로 사용한다.

### QNT-006 실패 처리
- area curve에서 유효 cycle을 찾지 못하면 `phase_detection_failed=true`로 기록하고, key frame은 등간격 4장으로 대체한다.
- 정량화 실패가 segmentation 실패를 의미하지는 않으며, VLM 해석은 정량 지표 없이도 진행할 수 있다(품질 저하를 응답에 명시).

## INTERPRETATION (VLM)

자체 학습 분류 모델을 사용하지 않는다. risk 판단과 소견 서술은 외부 VLM API 호출 1회로 생성한다.

### INT-001 입력 구성
- key frame 이미지 2~4장(원본 frame, LV overlay frame을 쌍으로 전송)
- LV 정량 지표(JSON): area curve 요약, EF-proxy, sector별 wall motion, ED/ES index
- 품질 요약: overall_score, decision, 주요 warning
- segmentation 품질: mean confidence, failed frame ratio, fallback 여부
- view_type, FPS, frame_count

전송 전 이미지에서 장비 burn-in 텍스트 영역을 마스킹한다(11_SECURITY_PRIVACY 참조).

### INT-002 Provider 어댑터
- 애플리케이션은 `VLMProvider` 인터페이스에만 의존한다.
- 요청 파라미터: model, prompt_version, temperature(기본 0), max_output_tokens, timeout, response_format(JSON schema)
- provider·model·prompt_version은 `model_versions`에 `model_type=VLM`으로 등록·활성화한다.

### INT-003 구조화 출력
VLM은 다음 JSON schema를 준수해야 한다.

```json
{
  "risk_level": "LOW | INTERMEDIATE | HIGH",
  "confidence": "LOW | MEDIUM | HIGH",
  "summary": "string",
  "findings": [
    {"region": "string", "observation": "string", "severity": "NORMAL | BORDERLINE | ABNORMAL"}
  ],
  "evidence": [
    {"claim": "string", "source": "METRIC | KEY_FRAME", "reference": "string"}
  ],
  "limitations": ["string"],
  "insufficient_evidence": false
}
```

- `evidence[].reference`는 입력으로 준 지표 key(예: `ef_proxy`, `sector.mid_septal.fs`) 또는 key frame id(예: `kf_es`)여야 한다.
- 근거를 지표/frame에 연결할 수 없으면 `insufficient_evidence=true`로 응답하고 risk_level은 반환하지 않는다.

### INT-004 응답 검증
1. JSON schema 검증
2. `evidence[].reference`가 실제 입력 key에 존재하는지 대조
3. 금지 표현 필터(확진, 진단, 병변 위치 확정 등 11_SECURITY_PRIVACY 목록)
4. risk_level과 정량 지표의 정합성 경고(예: EF-proxy 정상인데 HIGH → `metric_mismatch` 플래그 기록, 차단은 하지 않음)

1~3 중 하나라도 실패하면 위반 내용을 담아 1회 repair 요청을 보낸다. 재요청도 실패하면 `INTERPRETATION_FAILED`.

### INT-005 재시도·타임아웃
- timeout 기본 60초
- 429/5xx/네트워크 오류: 최대 3회, 지수 backoff(2s, 4s, 8s) + jitter
- 4xx(400/401/403): 재시도 없이 즉시 실패
- 모든 시도를 `vlm_requests`에 기록한다(attempt, http_status, latency, token, cost).

### INT-006 결과
- risk_level, confidence
- summary, findings, evidence, limitations
- key frame 목록 및 artifact key
- provider, model, prompt_version
- token 사용량, 호출 지연, 추정 비용
- raw response 원문(object storage에 저장, DB에는 key만)

### INT-007 프롬프트 안전
- 영상에서 추출한 텍스트·파일명·사용자 notes는 데이터 블록으로 감싸 전달하며 지시문으로 해석하지 않도록 명시한다.
- system prompt에 진단 금지·근거 필수·불확실 시 `insufficient_evidence` 규칙을 고정 포함한다.

## REPORT

### RPT-001 내용
Case, video, quality, segmentation, LV 정량 지표, risk level, VLM confidence, findings/evidence, provider·model·prompt version, key frame, LV overlay, limitation, disclaimer

### RPT-002 생성 방식
- 리포트 렌더링은 로컬 결정적 처리다. VLM을 다시 호출하지 않고 저장된 해석 결과를 사용한다.
- 동일 interpretation에 대해 format/language만 바꾼 재생성은 VLM 호출 없이 수행한다.

### RPT-003 불변성
생성 당시 interpretation snapshot을 저장하고 재분석 후에도 변경하지 않는다.

## HISTORY

- Case ID, 날짜, view, quality, risk, status, report
- 열기, report, 재분석, 삭제

## ADMIN

- segmentation model version 등록/활성화
- VLM provider/model/prompt version 등록/활성화
- VLM 사용량·비용·실패율 조회
- job retry/cancel
- audit log
