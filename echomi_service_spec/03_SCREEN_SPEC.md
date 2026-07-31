# 화면 정의서

## 공통

- Sidebar: Home, Upload, Quality, Segmentation, Interpretation, Results, Evidence, Reports, History
- Header: Case ID, 알림, 사용자
- 상단 고정 경고: `Research prototype only. Not for clinical diagnosis.`
- 상태별 Toast, Confirm Modal, Error Card
- VLM 생성 텍스트가 표시되는 모든 영역에는 `AI-generated` 배지를 붙인다.

## SCR-001 Login

| 요소 | 설명 |
|---|---|
| Email | 필수, 이메일 검증 |
| Password | 필수 |
| Login | 성공 시 Home |
| Error Alert | 인증 실패 |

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
- upload progress
- video preview
- filename, size, duration, FPS, resolution
- notes
- Run Quality Check

오류:
- 확장자/MIME
- 2GB 초과
- codec 미지원
- 업로드 실패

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
- segmentation model version
- VLM provider / model / prompt version
- 전송한 key frame 수, 지표 항목 수
- 호출 시도 횟수(재시도 발생 시 노출)
- elapsed
- job error/retry

2초 polling, 완료 시 Results 이동

VLM 호출 중에는 `외부 API 호출 중` 상태와 예상 소요시간을 안내한다.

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
- SEGMENTATION: artifact URI, checksum
- VLM: provider, model id, prompt version, endpoint, 단가
- 활성화 확인 modal
- 한 type에 active 1개

## SCR-012 Admin VLM Usage

- 기간별 호출 수, 성공/실패, 재시도율
- 평균 지연, p95 지연
- token 사용량, 추정 비용
- 실패 사유 분포(TIMEOUT / RATE_LIMITED / SCHEMA_INVALID / FORBIDDEN_PHRASE / PROVIDER_ERROR)
