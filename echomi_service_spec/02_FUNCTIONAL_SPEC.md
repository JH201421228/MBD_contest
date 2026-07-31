# 기능 명세서

## AUTH

인증은 Firebase Auth에 위임한다. 백엔드는 토큰을 발급하지 않고 검증만 한다. 비밀번호·refresh token을 저장하지 않는다.

### AUTH-001 로그인
- FE: Firebase Google 팝업 로그인 → ID Token 획득
- FE → BE: `Authorization: Bearer <Firebase ID Token>`으로 `POST /auth/login`
- BE: Admin SDK `verify_id_token`으로 검증 후 uid 기준 사용자 조회/생성(upsert)
- 출력: user profile(uid, email, name, picture, role, is_new_user)
- 실패: 401 `INVALID_ID_TOKEN` / `TOKEN_EXPIRED`

### AUTH-002 토큰 갱신
- Firebase SDK가 클라이언트에서 자동 갱신한다(기본 1시간 만료).
- Axios 요청 인터셉터가 매 요청마다 `getIdToken()`으로 최신 토큰을 첨부한다.
- 백엔드에 refresh 엔드포인트를 두지 않는다.

### AUTH-003 로그아웃
- Firebase `signOut` 호출
- client 캐시(React Query) 초기화
- 서버 측 세션 상태가 없으므로 별도 API 호출이 필요 없다

### AUTH-004 역할
- `users.role`은 `RESEARCHER`(기본) 또는 `ADMIN`
- 최초 로그인 시 `RESEARCHER`로 생성
- ADMIN만 다른 사용자의 role을 변경할 수 있다
- 역할은 Firebase custom claim이 아니라 애플리케이션 DB를 신뢰 원본으로 삼는다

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

저장소는 Firebase Storage를 사용한다. 2GB급 파일은 재개 가능 업로드가 필요하므로, 업로드는 브라우저가 Firebase Storage SDK로 직접 수행하고 서버는 경로 발급과 사후 검증만 담당한다.

### VID-001 업로드 경로 발급
- 입력: filename, content_type, size_bytes
- 검증: 확장자·MIME 화이트리스트, 크기 상한(2GB)
- 출력: 서버가 생성한 `object_key`
- object_key 규칙:

```text
users/{uid}/cases/{case_id}/original/{uuid}.{ext}
```

경로 선두에 uid를 두는 이유는 Firebase Storage Rules가 애플리케이션 DB를 조회할 수 없기 때문이다. Rules는 `request.auth.uid`와 경로의 uid가 일치하는지만 검사하여 타인 경로 쓰기를 차단한다(11_SECURITY_PRIVACY 참조).

### VID-002 Upload Complete
- 클라이언트가 업로드 완료 후 object_key와 checksum을 전달
- 서버가 Admin SDK로 object 존재·크기·content type을 재확인
- 클라이언트가 보낸 크기와 실제 크기가 다르면 422
- object_key가 요청자 uid 경로가 아니면 403
- metadata job enqueue

### VID-003 Metadata
- codec, format, duration, FPS, width, height, frame_count
- poster/preview 생성

### VID-004 다운로드 URL
- 결과 artifact·리포트는 Admin SDK의 signed URL로 제공한다(기본 15분).
- Storage 객체는 공개로 두지 않는다.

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

mask 추론은 자체 NPU 서버에서 수행한다. Cloudtype 워커는 전처리·후처리·artifact 생성만 담당한다.

### SEG-001 실행
1. decode (Cloudtype 워커)
2. frame 처리 및 정규화 (Cloudtype 워커)
3. **NPU 서버로 frame batch 전송 → mask 수신** (원격 HTTP)
4. threshold
5. largest component
6. hole filling/morphology
7. temporal smoothing
8. overlay/segmented video 생성

### SEG-001a NPU 호출 규약
- 애플리케이션은 `SegmentationProvider` 인터페이스에만 의존한다.
- 전송 단위는 frame batch이며, 기본 batch size 16. 영상 전체를 한 번에 보내지 않는다.
- 요청·응답 계약은 07_AI_PIPELINE_SPEC의 NPU 추론 계약을 따른다.
- timeout 기본 30초/batch, 재시도 최대 3회(2s, 4s, 8s backoff + jitter).
- 연결 실패·timeout·5xx만 재시도한다. 4xx는 즉시 실패한다.
- 모든 batch 시도를 `npu_requests`에 기록한다.
- endpoint·인증정보·batch size는 `model_versions`(model_type=SEGMENTATION)에 저장한다.

### SEG-001b 부분 실패 처리
- 특정 batch가 최종 실패하면 해당 frame들을 실패 frame으로 표시하고 나머지로 진행한다.
- 실패 frame 비율이 SEG-002의 FAILED 기준을 넘으면 fallback 또는 중단으로 이어진다.
- 전체 batch의 절반 이상이 실패하면 NPU 장애로 간주하고 즉시 중단한다(`NPU_UNAVAILABLE`).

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

- segmentation model version(NPU endpoint 포함) 등록/활성화
- VLM provider/model/prompt version 등록/활성화
- NPU 가용성·지연·실패율 조회
- VLM 사용량·비용·실패율 조회
- 사용자 역할 변경 (RESEARCHER ↔ ADMIN)
- job retry/cancel
- audit log
