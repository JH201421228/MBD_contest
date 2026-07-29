# EchoMI Assist 전체 개발 명세


---

<!-- 00_README.md -->

# EchoMI Assist 개발 문서 패키지

## 서비스 정의

A4C 심장초음파 cine video를 입력받아 다음 흐름을 자동화하는 연구용 웹 서비스다.

```text
영상 업로드
→ 품질 검사
→ 2D CNN 기반 LV 분할/ROI 추출
→ segmented video 생성
→ 3D CNN 기반 MI-associated risk score
→ Key-frame Grad-CAM
→ PDF/HTML 결과 리포트
```

본 서비스는 **연구용 프로토타입**이며 임상 진단·치료 결정에 사용할 수 없다.

## MVP 고정 범위

- 입력: A4C MP4/AVI 1개
- 품질검사: codec, frame 수, FPS, 해상도, 밝기, contrast, blur, motion coverage
- 분할: LV cavity/ROI
- 분류: 32-frame clip 기반 3D ResNet-18 또는 R(2+1)D-18
- 출력: MI Risk Score, Risk Level, Confidence, LV overlay, Grad-CAM, PDF
- 사용자: RESEARCHER, ADMIN
- 기술: React/Vite/React Query/Axios/Zustand, FastAPI, MariaDB, Redis/Celery, PyTorch, MinIO/S3

## 문서 목록

1. PRD
2. 기능 명세서
3. 화면 정의서
4. API 명세서 + OpenAPI
5. ERD·데이터 사전 + MariaDB DDL
6. 시스템 아키텍처
7. AI 파이프라인 명세
8. 테스트·인수 기준
9. 백로그·로드맵
10. 폴더 구조
11. 보안·개인정보
12. 로컬 환경 예시

## MVP 완료 정의

```text
로그인
→ 새 분석 생성
→ A4C 업로드
→ Quality PASS
→ LV segmentation 완료
→ 3D CNN 추론 완료
→ Risk/Grad-CAM 확인
→ PDF 다운로드
→ History 재조회
```


---

<!-- 01_PRD.md -->

# EchoMI Assist PRD

## 1. 제품 개요

**EchoMI Assist**는 A4C 심장초음파 cine video에서 좌심실 영역을 자동 추출하고, 시간에 따른 LV motion pattern을 3D CNN으로 분석하여 MI-associated risk와 설명가능성 결과를 제공하는 연구용 웹 애플리케이션이다.

## 2. 해결하려는 문제

연구자가 심초음파 동영상을 분석하려면 video validation, frame 처리, segmentation, classification, XAI, 결과 정리를 별도로 수행해야 한다. 본 서비스는 이를 하나의 end-to-end workflow로 통합한다.

## 3. 목표 사용자

| 사용자 | 목적 |
|---|---|
| 연구자 | 분석 실행, 결과 비교, 리포트 다운로드 |
| AI 개발자 | 모델·전처리 검증 |
| 공모전 심사위원 | 전체 파이프라인 시연 확인 |
| 관리자 | 모델 버전, 실패 job, 시스템 상태 관리 |

## 4. 목표

- A4C 영상 업로드와 preview
- 자동 품질검사 및 분석 gate
- 2D CNN LV segmentation
- segmented LV video 생성
- 3D CNN MI risk inference
- Key-frame Grad-CAM
- 결과 대시보드
- PDF/HTML 리포트
- Case history
- 모델·전처리 버전 기록

## 5. 비목표

- 임상 진단
- probe guidance
- 실제 의료장비/PACS 연동
- 심근경색 병변의 확정 pixel mask
- 직접 식별 개인정보 저장
- A4C+A2C fusion(MVP 이후)
- 실시간 streaming inference

## 6. 사용자 시나리오

### 정상 흐름

1. 로그인
2. Case 생성
3. A4C video 업로드
4. metadata 추출
5. quality check
6. LV segmentation
7. temporal clips 생성
8. 3D CNN inference
9. Grad-CAM 생성
10. 결과 확인
11. PDF report 생성

### 품질 실패

- decode 실패, 32 frame 미만, 최소 해상도 미달, motion coverage 부족 시 분석을 차단한다.
- 실패 사유와 재업로드 가이드를 제공한다.

### Segmentation 실패

- mask 실패 frame 비율이 기준 이상이면 ROI fallback을 수행한다.
- fallback도 실패하면 분석을 중단하고 원인을 기록한다.

## 7. 역할

### RESEARCHER
- 본인 Case 생성·조회·재분석·삭제
- 결과 및 보고서 다운로드

### ADMIN
- 전체 Case 및 job 조회
- 실패 job retry
- model version 등록·활성화
- audit log 조회

## 8. Case 상태

```text
DRAFT
→ UPLOADED
→ QUALITY_CHECKING
→ QUALITY_FAILED | QUALITY_PASSED
→ SEGMENTING
→ SEGMENTATION_FAILED | SEGMENTED
→ ANALYZING
→ ANALYSIS_FAILED | ANALYZED
→ EXPLAINING
→ EXPLAINABILITY_FAILED | COMPLETED
→ REPORT_READY
```

## 9. 성공 지표

| 지표 | MVP 목표 |
|---|---:|
| 업로드 성공률 | 95% 이상 |
| 분석 완료율 | 90% 이상 |
| PDF 생성 성공률 | 95% 이상 |
| 데모 1건 전체 처리 | 120초 이내 |
| API 오류율 | 5% 미만 |

모델 지표는 영상 단위 AUROC, Sensitivity, Specificity, F1, Brier/ECE를 사용한다.

## 10. 릴리스

### MVP
A4C, quality, segmentation, 3D CNN, key-frame Grad-CAM, PDF, history

### V1.1
A2C, frame-wise Grad-CAM video, model registry UI, 관리자 retry

### V2
A4C+A2C multi-view, RWMA segment 정량화, DICOM 익명화, 외부검증


---

<!-- 02_FUNCTIONAL_SPEC.md -->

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
- video, quality, segmentation, analysis, XAI, report를 통합 반환

### CASE-003 목록
- status, risk_level, view_type, 기간, 검색어, owner, page, sort 필터

### CASE-004 삭제
- soft delete
- object는 보존정책에 따라 비동기 삭제
- audit 기록

### CASE-005 재분석
- 기존 원본 video 재사용
- 새로운 analysis revision 생성
- 기존 결과 보존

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

## ANALYSIS

### ANA-001 Temporal Window
- clip_length 32
- stride 16
- resize 112×112
- short clip: interpolation/padding
- long video: sliding windows

### ANA-002 Clip Prediction
- start/end frame
- raw probability
- class
- processing time

### ANA-003 Aggregation
MVP: `mean(clip probabilities)`

대안: median, max, top-k mean, quality-weighted mean

### ANA-004 Calibration
- validation 기반 temperature scaling
- raw/calibrated probability 모두 저장
- UI는 calibrated 사용

### ANA-005 Risk Level
- model version별 low/high threshold 저장
- LOW / INTERMEDIATE / HIGH

### ANA-006 결과
- probability
- risk
- confidence/uncertainty
- clips
- highest-risk clip
- frames used
- model version

## XAI

### XAI-001 Key-frame
- 최고 risk clip 선택
- temporal activation이 큰 frame 선택

### XAI-002 Grad-CAM
- MI class
- target layer
- original/mask/heatmap/overlay 저장

### XAI-003 문구
“강조 영역은 모델 예측에 영향을 준 영역이며 병변 위치를 확정하지 않습니다.”

## REPORT

### RPT-001 내용
Case, video, quality, segmentation, risk, confidence, model version, Grad-CAM, limitation, disclaimer

### RPT-002 불변성
생성 당시 prediction snapshot을 저장하고 재분석 후에도 변경하지 않는다.

## HISTORY

- Case ID, 날짜, view, quality, risk, status, report
- 열기, report, 재분석, 삭제

## ADMIN

- model version 등록/활성화
- job retry/cancel
- audit log


---

<!-- 03_SCREEN_SPEC.md -->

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


---

<!-- 04_API_SPEC.md -->

# REST API 상세 명세

## 공통

Base URL: `/api/v1`

Header:

```http
Authorization: Bearer <token>
X-Request-ID: optional
Idempotency-Key: optional
```

성공:

```json
{"data": {}, "meta": {}, "request_id": "req_..."}
```

실패:

```json
{
  "error": {
    "code": "QUALITY_CHECK_FAILED",
    "message": "Video quality is insufficient.",
    "details": []
  },
  "request_id": "req_..."
}
```

HTTP:
- 200 조회/성공
- 201 생성
- 202 비동기 접수
- 204 삭제
- 400 요청 오류
- 401 인증
- 403 권한
- 404 없음
- 409 상태 충돌
- 413 파일 초과
- 422 검증
- 429 제한
- 500 서버

## Auth

### POST `/auth/login`

```json
{"email":"researcher@example.com","password":"password"}
```

```json
{
  "data": {
    "access_token": "...",
    "refresh_token": "...",
    "expires_in": 1800,
    "user": {"id":"usr_01","email":"researcher@example.com","role":"RESEARCHER"}
  }
}
```

### POST `/auth/refresh`
### POST `/auth/logout`

## Cases

### POST `/cases`

```json
{"title":"A4C Demo","view_type":"A4C","notes":"Competition demo"}
```

Response 201:

```json
{"data":{"id":"case_01","status":"DRAFT","view_type":"A4C"}}
```

### GET `/cases`

Query:
- page, size
- status
- risk_level
- view_type
- created_from/to
- q
- sort

### GET `/cases/{case_id}`
Case, video, quality, segmentation, analysis, XAI, report 통합 반환

### DELETE `/cases/{case_id}`
Soft delete

### POST `/cases/{case_id}/reanalyze`

```json
{
  "segmentation_model_version_id":"mv_seg_02",
  "classification_model_version_id":"mv_cls_03"
}
```

## Upload

### POST `/cases/{case_id}/videos/upload-url`

```json
{
  "filename":"echo.mp4",
  "content_type":"video/mp4",
  "size_bytes":104857600
}
```

```json
{
  "data":{
    "upload_url":"https://...",
    "object_key":"cases/case_01/original/uuid.mp4",
    "expires_in":900
  }
}
```

### POST `/cases/{case_id}/videos/complete`

```json
{
  "object_key":"cases/case_01/original/uuid.mp4",
  "original_filename":"echo.mp4",
  "content_type":"video/mp4",
  "size_bytes":104857600,
  "checksum_sha256":"..."
}
```

Response 202:

```json
{"data":{"video_id":"vid_01","job_id":"job_meta_01","status":"METADATA_PENDING"}}
```

### GET `/videos/{video_id}`

## Quality

### POST `/cases/{case_id}/quality-checks`

Response 202:

```json
{"data":{"quality_check_id":"qc_01","job_id":"job_qc_01","status":"QUEUED"}}
```

### GET `/quality-checks/{id}`

```json
{
  "data":{
    "id":"qc_01",
    "status":"SUCCEEDED",
    "decision":"PASS",
    "overall_score":84,
    "metrics":{
      "frame_count":312,
      "fps":30,
      "width":720,
      "height":576,
      "brightness_score":86,
      "contrast_score":78,
      "blur_score":91,
      "motion_coverage_score":88,
      "view_confidence":0.94
    },
    "warnings":[
      {"code":"LOW_CONTRAST","severity":"WARNING","message":"Contrast is slightly low."}
    ]
  }
}
```

## Segmentation

### POST `/cases/{case_id}/segmentations`

```json
{"model_version_id":"mv_seg_02","strategy":"FULL_MASK"}
```

Response 202.

### GET `/segmentations/{id}`

```json
{
  "data":{
    "id":"seg_01",
    "status":"SUCCEEDED",
    "strategy":"FULL_MASK",
    "model_version":"lvseg-v1",
    "mean_confidence":0.92,
    "failed_frame_ratio":0.03,
    "temporal_consistency":0.89,
    "fallback_used":false,
    "artifacts":{
      "overlay_preview_url":"...",
      "overlay_video_url":"...",
      "segmented_video_url":"..."
    }
  }
}
```

## Analysis

### POST `/cases/{case_id}/analyses`

```json
{
  "segmentation_id":"seg_01",
  "model_version_id":"mv_cls_03",
  "clip_length":32,
  "stride":16,
  "aggregation_method":"MEAN"
}
```

Response 202.

### GET `/analyses/{id}`

```json
{
  "data":{
    "id":"ana_01",
    "status":"SUCCEEDED",
    "raw_probability":0.701,
    "calibrated_probability":0.680,
    "risk_level":"INTERMEDIATE",
    "confidence":0.74,
    "uncertainty":0.12,
    "total_clips":8,
    "high_risk_clip_count":5,
    "highest_risk_clip_index":3,
    "frames_used":144,
    "model_version":"r2plus1d18-mi-v1",
    "clip_predictions":[
      {"index":0,"start_frame":0,"end_frame":31,"probability":0.58}
    ]
  }
}
```

## Explainability

### POST `/analyses/{analysis_id}/explainability`

```json
{"mode":"KEY_FRAME_GRADCAM","target_class":"MI"}
```

### GET `/explainability/{id}`

```json
{
  "data":{
    "id":"xai_01",
    "status":"SUCCEEDED",
    "mode":"KEY_FRAME_GRADCAM",
    "key_frame_index":42,
    "target_layer":"layer4.1.conv2",
    "artifacts":{
      "original_frame_url":"...",
      "segmentation_overlay_url":"...",
      "heatmap_url":"...",
      "gradcam_overlay_url":"..."
    },
    "disclaimer":"Highlighted regions do not directly localize myocardial infarction."
  }
}
```

## Reports

### POST `/cases/{case_id}/reports`

```json
{"format":"PDF","language":"ko-KR"}
```

### GET `/reports/{id}`

### POST `/reports/{id}/download-url`

```json
{"data":{"download_url":"...","expires_in":900}}
```

## Jobs

### GET `/jobs/{id}`

```json
{
  "data":{
    "id":"job_01",
    "type":"ANALYSIS",
    "status":"RUNNING",
    "progress":64,
    "step":"3D_CNN_INFERENCE",
    "error":null
  }
}
```

### POST `/jobs/{id}/cancel`
### POST `/jobs/{id}/retry`

## Model Versions

### GET `/model-versions`
### POST `/admin/model-versions`
### POST `/admin/model-versions/{id}/activate`

## Idempotency

다음 요청은 `Idempotency-Key`를 지원한다.

- upload complete
- quality check
- segmentation
- analysis
- explainability
- report


---

<!-- 05_ERD_AND_DATA_DICTIONARY.md -->

# ERD 및 데이터 사전

```mermaid
erDiagram
  USERS ||--o{ CASES : owns
  CASES ||--o{ VIDEOS : contains
  CASES ||--o{ QUALITY_CHECKS : has
  CASES ||--o{ SEGMENTATIONS : has
  CASES ||--o{ ANALYSES : has
  CASES ||--o{ REPORTS : has
  VIDEOS ||--o{ QUALITY_CHECKS : evaluated
  VIDEOS ||--o{ SEGMENTATIONS : input
  SEGMENTATIONS ||--o{ ANALYSES : input
  ANALYSES ||--o{ CLIP_PREDICTIONS : contains
  ANALYSES ||--o{ EXPLAINABILITY_RESULTS : explains
  MODEL_VERSIONS ||--o{ SEGMENTATIONS : runs
  MODEL_VERSIONS ||--o{ ANALYSES : runs
  CASES ||--o{ JOBS : executes
  USERS ||--o{ AUDIT_LOGS : creates
```

## 주요 테이블

### users
- id UUID
- email unique
- password_hash
- role RESEARCHER/ADMIN
- status ACTIVE/LOCKED

### cases
- owner_id
- title
- view_type
- pipeline status
- notes
- current_revision
- soft delete

### videos
- object_key, preview_key
- filename, MIME, size, checksum
- codec, duration, FPS, resolution, frame_count
- metadata_json

### quality_checks
- algorithm_version
- status
- decision
- score
- metrics_json
- warnings_json

### segmentations
- model_version
- revision
- strategy
- confidence
- failed frame ratio
- temporal consistency
- fallback
- artifact keys

### analyses
- segmentation
- model version
- clip length/stride
- aggregation
- raw/calibrated probability
- risk, confidence, uncertainty
- processing time

### clip_predictions
- clip index
- start/end frame
- probability
- predicted class
- quality weight

### explainability_results
- target layer
- key frame
- original/mask/heatmap/overlay
- frame-wise video
- temporal importance

### reports
- format
- status
- object key
- immutable snapshot

### model_versions
- type
- version
- artifact/checksum
- input spec
- metrics
- thresholds
- active

### jobs
- type
- resource
- Celery ID
- status/progress/step
- error/retry

### audit_logs
- user/action/resource/IP/user-agent/detail

## 보존

| 데이터 | 기본 |
|---|---|
| 원본 영상 | 30일 |
| 결과 artifact | Case 삭제까지 |
| Prediction | 프로젝트 기간 |
| Report | Case 삭제까지 |
| Audit | 1년 |


---

<!-- 06_SYSTEM_ARCHITECTURE.md -->

# 시스템 아키텍처

```mermaid
flowchart LR
  B[Browser] --> FE[React/Vite]
  FE --> API[FastAPI]
  FE --> OBJ[MinIO/S3 Presigned Upload]
  API --> DB[(MariaDB)]
  API --> REDIS[(Redis)]
  REDIS --> WORKER[Celery AI Worker]
  WORKER --> OBJ
  WORKER --> SEG[2D LV Segmentation]
  WORKER --> CLS[3D CNN]
  WORKER --> XAI[Grad-CAM]
  WORKER --> PDF[Report Generator]
```

## 구성

### Frontend
- React Query: server state
- Axios: API
- Zustand: upload/form 임시 상태
- video player, progress polling, result charts

### FastAPI
- JWT
- Case CRUD
- presigned URL
- job orchestration
- ownership/role
- result/download URL

### Worker Queue
권장 queue:
- metadata
- quality
- gpu
- report

GPU 1대 MVP에서는 segmentation, analysis, XAI를 `gpu` queue에서 순차 처리한다.

### Object Storage
```text
cases/{case_id}/
  original/
  preview/
  segmentation/{segmentation_id}/
  analysis/{analysis_id}/
  explainability/{xai_id}/
  reports/
```

### MariaDB
대형 binary 금지. metadata와 수치/경로만 저장한다.

## 비동기 Chain

```text
metadata
→ quality
→ segmentation
→ analysis
→ explainability
→ report
```

실패 시 이후 task 중단.

## 동시성
- 사용자당 active analysis 2건
- GPU worker concurrency 1
- worker prefetch 1

## Health
- `/health/live`
- `/health/ready`
- `/health/models`
- `/health/storage`

## 로그 공통
- request_id
- user_id
- case_id
- job_id
- model_version
- duration_ms

## 장애
- transient error만 retry
- OOM은 자동 frame 축소 금지
- partial artifact 삭제
- 사용자 오류 문구와 내부 stack trace 분리


---

<!-- 07_AI_PIPELINE_SPEC.md -->

# AI 파이프라인 명세

## 목표

- 2D CNN: LV cavity/ROI mask
- 3D CNN: segmented clip 기반 MI-associated risk
- Grad-CAM: 모델 기여 영역 시각화

## 입력

Raw:
- A4C
- MP4/AVI
- 3~15초 권장
- FPS/해상도 가변

Normalized:
```text
[C,T,H,W] = [3,32,112,112]
float32
```

## Preprocess
1. decode
2. orientation
3. UI border 제거 optional
4. sector crop
5. resize/normalize
6. segmentation
7. temporal windows

## Segmentation

권장:
- U-Net 또는 공개 LV segmentation 모델 adapter
- per-frame inference
- temporal smoothing

후처리:
- threshold
- largest component
- hole fill
- close
- area/centroid 검사
- 실패 frame interpolation

실패:
- mask area <1% 또는 >70%
- confidence <0.5
- centroid jump
- 5 frame 연속 실패

산출:
- binary masks
- overlay
- segmented video
- confidence/consistency

## Classification

Baseline:
- 3D ResNet-18
- R(2+1)D-18

실험:
1. raw
2. ROI crop
3. masked LV
4. raw+mask channel

학습:
- BCEWithLogits
- weighted loss/sampler
- Kinetics pretrain 검토
- patient/video-level 5-fold

## Temporal Window
- 32 frames
- stride 16
- 짧으면 interpolation/padding
- 긴 영상은 sliding window

## Aggregation

MVP:
```text
p_video = mean(p_clip)
```

후보:
- top-k mean
- quality-weighted mean
- median
- max

## Calibration
- temperature scaling
- raw/calibrated 모두 저장
- UI는 calibrated

## Uncertainty
MVP:
```text
uncertainty = std(clip probabilities)
confidence = 1 - normalized_uncertainty
```

향후:
- MC Dropout
- ensemble

## Grad-CAM
1. highest-risk clip
2. temporal importance
3. key frame
4. target MI logit
5. 마지막 conv block
6. original/mask/heatmap/overlay 저장

Grad-CAM은 병변 mask가 아니다.

## Model Package
- model.pt
- config.json
- preprocessing.json
- thresholds.json
- metrics.json
- checksum
- git commit
- training data version

## 재현성
- seed
- PyTorch/CUDA
- model checksum
- split hash
- preprocessing version
- request parameters


---

<!-- 08_TEST_AND_ACCEPTANCE.md -->

# 테스트 및 인수 기준

## 테스트
- Unit
- Integration
- API contract
- Worker
- Model
- E2E
- Performance
- Security

## AC-001 정상 분석

```gherkin
Given 로그인한 연구자와 지원되는 A4C MP4가 있을 때
When Case를 생성하고 전체 분석을 실행하면
Then Quality는 PASS이고
And segmentation artifact가 생성되고
And MI Risk Score는 0~1이며
And Grad-CAM이 생성되고
And PDF를 다운로드할 수 있어야 한다.
```

## AC-002 잘못된 파일
- FE/BE 모두 거부
- 지원 형식 안내

## AC-003 Quality Fail
- 32 frame 미만이면 FAIL
- Segmentation 버튼 비활성화

## AC-004 Fallback
- failed frame ratio >25%
- fallback 활성 시 ROI fallback
- `fallback_used=true`

## AC-005 Idempotency
같은 key로 분석 요청 2회 시 resource 1개.

## API 테스트
- 모든 응답 request_id
- validation 422
- ownership
- enum
- pagination
- presigned expiry

## Model 테스트

Seg:
- output mask shape
- empty mask
- NaN
- temporal metric

Cls:
- `[B,3,32,112,112]`
- output `[B,1]`
- probability
- checksum

Grad-CAM:
- layer 존재
- 0~1
- frame 크기
- NaN 없음

## E2E 데이터
1. Normal A4C
2. MI A4C
3. low contrast
4. short video
5. corrupted
6. segmentation failure

## 성능 기준

| 항목 | 기준 |
|---|---:|
| Case API p95 | 300ms |
| 조회 p95 | 500ms |
| Quality | 10초 |
| E2E | 120초 |
| 동시 사용자 | 10 |
| GPU job | 1~2 |

## 보안
- JWT expiry
- 다른 사용자 Case
- MIME spoof
- 대형 파일
- path traversal
- SQL injection
- XSS
- report escaping

## 배포 승인
- P0/P1 0건
- E2E 성공
- quality gate
- model version
- report disclaimer


---

<!-- 09_BACKLOG_AND_ROADMAP.md -->

# 개발 백로그 및 6주 로드맵

## 1주차 기반
- Monorepo
- Docker Compose
- MariaDB/Alembic
- JWT
- Case CRUD
- MinIO
- React Shell

## 2주차 Video/Quality
- metadata
- preview
- quality metrics
- worker queue
- Quality UI
- job polling

## 3주차 Segmentation
- adapter interface
- mock
- actual model
- mask postprocess
- overlay video
- Segmentation UI

## 4주차 Classification
- temporal window
- 3D CNN adapter
- clip predictions
- aggregation/calibration
- Results UI

## 5주차 XAI/Report
- key-frame Grad-CAM
- Explainability UI
- HTML/PDF
- History

## 6주차 안정화
- E2E
- performance
- failure handling
- demo dataset
- deployment
- presentation

## Epic
1. Authentication
2. Case/Upload
3. Quality
4. Segmentation
5. Analysis
6. XAI
7. Report
8. Operations

## 우선순위

### P0
Auth, Upload, Quality, Segmentation, Classification, Results, Disclaimer

### P1
Grad-CAM, PDF, History, Retry

### P2
A2C, Frame-wise Grad-CAM, Admin Registry, Multi-view

## 팀 역할

| 역할 | 담당 |
|---|---|
| AI 1 | Segmentation/Quality |
| AI 2 | 3D CNN/Grad-CAM |
| Backend | FastAPI/DB/Queue/Storage |
| Frontend | React/Video/Result/Report |
| PM·QA | 통합, 문서, 발표 |

## 첫 스프린트

### BE-001 FastAPI
- health
- config
- log/error
- test

### BE-002 Case
- model/migration/CRUD/ownership

### FE-001 App Shell
- router/sidebar/header/auth guard/warning

### INFRA-001 Compose
- MariaDB/Redis/MinIO/API/Worker

### AI-001 Seg Adapter
```python
class SegmentationService:
    def predict_video(self, input_path: str, output_dir: str):
        ...
```

### AI-002 Classifier Adapter
```python
class MiRiskService:
    def predict(self, clip_tensor):
        ...
```


---

<!-- 10_FOLDER_STRUCTURE.md -->

# 폴더 구조

```text
echomi-assist/
├── apps/
│   ├── web/
│   └── api/
├── services/
│   ├── ai-worker/
│   └── report-worker/
├── packages/
│   └── contracts/
├── infra/
├── docs/
└── docker-compose.yml
```

## Frontend
```text
apps/web/src/
├── api/
├── components/
│   ├── common/
│   ├── video/
│   ├── charts/
│   └── pipeline/
├── features/
│   ├── auth/
│   ├── cases/
│   ├── upload/
│   ├── quality/
│   ├── segmentation/
│   ├── analysis/
│   ├── explainability/
│   ├── reports/
│   └── history/
├── pages/
├── routes/
├── stores/
└── utils/
```

## Backend
```text
apps/api/app/
├── api/v1/endpoints/
├── core/
├── db/
├── models/
├── schemas/
├── repositories/
├── services/
├── tasks/
├── middleware/
└── main.py
```

## AI Worker
```text
services/ai-worker/app/
├── adapters/
├── preprocessing/
├── quality/
├── segmentation/
├── classification/
├── explainability/
├── artifacts/
└── tasks.py
```

공유 enum:
- CaseStatus
- JobStatus
- RiskLevel
- ViewType


---

<!-- 11_SECURITY_PRIVACY.md -->

# 보안·개인정보·제품 안전

## 고정 문구
“본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없습니다.”

권장 용어:
- MI-associated risk
- model-predicted risk
- suspicious motion pattern
- model attention

금지:
- 확진
- 병변 위치 확정
- 진단 결과

## 개인정보 최소화
MVP 미수집:
- 이름
- 주민번호
- 전화번호
- 주소
- 실제 환자번호

Case는 UUID.

## DICOM
지원 시 PatientName, PatientID, BirthDate, Institution, Accession 등을 제거한다.
익명화 검증 전에는 DICOM 기능을 Beta/비활성화한다.

## Access
- 본인 Case
- ADMIN 전체
- Object public 금지
- Presigned 15분
- Argon2/bcrypt

## Encryption
- HTTPS
- storage encryption
- secret manager/.env
- model checksum

## Upload
- extension+MIME
- ffprobe
- 2GB
- server-generated key
- checksum
- sandbox worker

## Report
- HTML escape
- user notes XSS 방어
- disclaimer
- model version/time
