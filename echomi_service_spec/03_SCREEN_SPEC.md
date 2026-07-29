# 화면 정의서

## 공통

- Sidebar: Home, Upload, Quality, Segmentation, Analysis, Results, Explainability, Reports, History
- Header: Case ID, 알림, 사용자
- 상단 고정 경고: `Research prototype only. Not for clinical diagnosis.`
- 상태별 Toast, Confirm Modal, Error Card

## SCR-001 Login

| 요소 | 설명 |
|---|---|
| Email | 필수, 이메일 검증 |
| Password | 필수 |
| Login | 성공 시 Home |
| Error Alert | 인증 실패 |

## SCR-002 Home

- Start New Analysis
- 5단계 workflow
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
5. Clip generation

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

## SCR-006 Analysis Progress

Stepper:
- Quality
- Segmentation
- 3D CNN
- Grad-CAM
- Report

표시:
- progress
- current step
- model version
- clip/frame 정보
- elapsed
- job error/retry

2초 polling, 완료 시 Results 이동

## SCR-007 Results

상단:
- MI Risk Score
- Risk Level
- Confidence
- Quality
- View
- Frames
- Model Version

카드:
- Key Frame
- LV Overlay
- Grad-CAM Preview

Action:
- Explainability
- Report
- Reanalyze
- New Analysis

AI Summary는 “MI-associated pattern”만 표현하고 진단 문구는 금지한다.

## SCR-008 Explainability

탭:
- Key Frame
- Frame-wise
- Segmentation
- Temporal Importance

기능:
- original/segmented/heatmap
- opacity
- frame slider
- temporal graph
- highest-risk clip

## SCR-009 Report

- Report metadata
- HTML preview
- PDF status
- Download
- model version
- generated time
- disclaimer

## SCR-010 History

필터:
- 기간, view, risk, status, model, keyword

표:
- ID, 제목, 날짜, view, quality, risk, status, report, action

## SCR-011 Admin Model Registry

- Type, Name, Version, Metrics, Checksum, Active
- 활성화 확인 modal
- 한 type에 active 1개
