# 화면 정의서

## 공통

- Sidebar: Home, Upload, Quality, Segmentation, Interpretation, Results, Evidence, Reports, History
- Header: Case ID, 알림, 사용자
- 상단 고정 경고: `Research prototype only. Not for clinical diagnosis.`
- 상태별 Toast, Confirm Modal, Error Card
- VLM 생성 텍스트가 표시되는 모든 영역에는 `AI-generated` 배지를 붙인다.

## SCR-001 Login

Firebase Auth Google 로그인만 제공한다. 이메일·비밀번호 입력 필드는 두지 않는다.

| 요소 | 설명 |
|---|---|
| 서비스명·설명 | EchoMI Assist / 연구용 프로토타입 안내 |
| Google 계정으로 로그인 | Firebase 팝업 → ID Token → `POST /auth/login` |
| 진행 상태 | 로그인 처리 중 버튼 비활성화 |
| Error Alert | 팝업 취소, 네트워크 오류, 백엔드 검증 실패 |
| Disclaimer | 임상 사용 불가 고정 문구 |

동작:
- 이미 로그인된 상태로 진입하면 원래 가려던 경로(없으면 Home)로 리다이렉트한다.
- 백엔드 검증이 실패하면 Firebase 로그인을 롤백(`signOut`)하여 반쪽 로그인 상태를 남기지 않는다.

## SCR-002 Home

- Start New Analysis
- 5단계 workflow(Upload → Quality → Segmentation → Interpretation → Report)
- 최근 Case 5건
- 총 분석/완료/실패/평균시간
- Demo Case

## SCR-003 Upload

- Case title
- View: A4C 기본, A2C Beta
- drag & drop / browse
- upload progress (Firebase Storage 재개 가능 업로드 진행률)
- 업로드 일시정지/재개/취소
- video preview
- filename, size, duration, FPS, resolution
- notes
- Run Quality Check

오류:
- 확장자/MIME
- 2GB 초과
- codec 미지원
- 업로드 실패 (네트워크 끊김 시 재개 안내)
- Storage 권한 오류 (`storage/unauthorized`) → 재로그인 안내

## SCR-004 Quality Check

좌측:
- video player

우측:
- overall score
- PASS/WARNING/FAIL
- frame, FPS, resolution
- brightness, contrast, blur
- motion coverage
- detected view

하단:
- checklist/warning
- Proceed
- Upload Another

버튼:
- PASS: 진행
- WARNING: 확인 checkbox 후 진행
- FAIL: 진행 불가

## SCR-005 Segmentation

Stepper:
1. Decoding
2. Frame extraction
3. LV segmentation
4. Reconstruction
5. Quantification

콘텐츠:
- Original frame
- LV mask
- Overlay
- frame slider
- overlay video
- confidence
- failed frame ratio
- temporal consistency
- fallback 여부

정량 지표 패널:
- LV area curve 그래프(ED/ES 마커)
- EF-proxy (area-based)
- sector별 wall motion 표 및 hypokinetic 후보 강조
- 선정된 key frame 썸네일(2~4장)
- phase detection 실패 시 대체 선정 안내

## SCR-006 Interpretation Progress

Stepper:
- Quality
- Segmentation
- Quantification
- VLM Interpretation
- Report

표시:
- progress
- current step
- segmentation model version 및 NPU endpoint 별칭
- NPU batch 진행률 (완료 batch / 전체 batch)
- VLM provider / model / prompt version
- 전송한 key frame 수, 지표 항목 수
- 호출 시도 횟수(재시도 발생 시 노출)
- elapsed
- job error/retry

2초 polling, 완료 시 Results 이동

외부 의존 단계는 상태를 구분해 안내한다.
- Segmentation: `NPU 서버 추론 중` + batch 진행률
- Interpretation: `외부 VLM API 호출 중` + 예상 소요시간

NPU 또는 VLM 재시도가 발생하면 `재시도 중 (n/3)`을 노출해 멈춘 것처럼 보이지 않게 한다.

## SCR-007 Results

상단:
- Risk Level (LOW/INTERMEDIATE/HIGH)
- VLM Confidence (LOW/MEDIUM/HIGH)
- EF-proxy
- Quality
- View
- Frames
- Segmentation Model / VLM Model / Prompt Version

카드:
- Key Frame (ED/ES)
- LV Overlay
- Findings 요약(AI-generated 배지)

Action:
- Evidence
- Report
- Reanalyze
- New Analysis

`insufficient_evidence=true`인 경우 Risk Level 대신 `판단 보류` 배지와 사유를 표시하고 Report 생성을 막지 않되 리포트에도 동일하게 표기한다.

AI Summary는 “MI-associated pattern”만 표현하고 진단 문구는 금지한다. 확률값(0~1 score)은 표시하지 않는다.

## SCR-008 Evidence

탭:
- Key Frame
- Findings
- Quantitative Metrics
- Raw Response (ADMIN 전용)

기능:
- original/segmented overlay 토글, opacity, frame slider
- findings 항목 클릭 시 연결된 key frame 또는 지표 행을 하이라이트
- evidence 목록: claim, source(METRIC/KEY_FRAME), reference
- reference를 지표 표·key frame과 양방향 연결
- limitations 목록 표시

고정 문구:
“본 소견은 외부 VLM이 생성한 서술이며, 병변 위치나 진단을 확정하지 않습니다.”

## SCR-009 Report

- Report metadata
- HTML preview
- PDF status
- Download
- segmentation model version / VLM provider·model·prompt version
- generated time
- disclaimer

## SCR-010 History

필터:
- 기간, view, risk, status, model, keyword

표:
- ID, 제목, 날짜, view, quality, risk, status, report, action

## SCR-011 Admin Model Registry

- Type(SEGMENTATION/VLM), Name, Version, Metrics, Active
- SEGMENTATION: NPU endpoint, batch size, timeout, 모델 식별자
- VLM: provider, model id, prompt version, endpoint, 단가
- 활성화 확인 modal
- 한 type에 active 1개
- 저장 시 endpoint 연결 테스트 버튼 (health 호출)

## SCR-012 Admin Usage & Health

외부 의존성 2종을 한 화면에서 본다.

NPU:
- 현재 health 상태 및 최근 확인 시각
- 기간별 batch 호출 수, 성공/실패, 재시도율
- 평균/p95 지연
- 실패 사유 분포(TIMEOUT / CONNECTION_ERROR / SERVER_ERROR / INVALID_RESPONSE)

VLM:
- 기간별 호출 수, 성공/실패, 재시도율
- 평균 지연, p95 지연
- token 사용량, 추정 비용, 일/월 상한 대비 소진율
- 실패 사유 분포(TIMEOUT / RATE_LIMITED / SCHEMA_INVALID / FORBIDDEN_PHRASE / PROVIDER_ERROR)

## SCR-013 Admin Users

- uid, email, name, role, 가입일, 최근 로그인
- role 변경 (RESEARCHER ↔ ADMIN), 확인 modal
- 본인 role은 변경할 수 없다
