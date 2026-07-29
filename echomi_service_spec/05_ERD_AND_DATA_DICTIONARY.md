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
