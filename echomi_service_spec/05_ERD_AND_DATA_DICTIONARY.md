# ERD 및 데이터 사전

```mermaid
erDiagram
  USERS ||--o{ CASES : owns
  CASES ||--o{ VIDEOS : contains
  CASES ||--o{ QUALITY_CHECKS : has
  CASES ||--o{ SEGMENTATIONS : has
  CASES ||--o{ INTERPRETATIONS : has
  CASES ||--o{ REPORTS : has
  VIDEOS ||--o{ QUALITY_CHECKS : evaluated
  VIDEOS ||--o{ SEGMENTATIONS : input
  SEGMENTATIONS ||--o{ KEY_FRAMES : produces
  SEGMENTATIONS ||--o{ INTERPRETATIONS : input
  INTERPRETATIONS ||--o{ VLM_REQUESTS : attempts
  INTERPRETATIONS ||--o{ REPORTS : rendered_into
  MODEL_VERSIONS ||--o{ SEGMENTATIONS : runs
  MODEL_VERSIONS ||--o{ INTERPRETATIONS : calls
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
- lv_metrics_json (area curve, ED/ES index, EF-proxy, sector wall motion, phase 검출 실패 여부)

### key_frames
- segmentation
- key `kf_ed` / `kf_es` / `kf_extra_1`…
- role ED/ES/EXTRA
- frame index
- original/overlay object key
- VLM 전송 여부 및 마스킹 적용 여부

### interpretations
- case, segmentation
- model_version (model_type=VLM)
- revision
- status
- provider, vlm_model, prompt_version, language
- risk_level (LOW/INTERMEDIATE/HIGH)
- confidence (LOW/MEDIUM/HIGH)
- insufficient_evidence, metric_mismatch
- summary_text
- findings_json, evidence_json, limitations_json
- request_payload_key, raw_response_key (object storage)
- attempt_count, latency_ms
- input/output token, estimated_cost_usd
- 시작/완료 시각

### vlm_requests
- interpretation
- attempt_no
- provider, model, endpoint
- http_status
- latency_ms
- input/output token, estimated_cost_usd
- error_code, error_message
- provider_request_id
- 요청 시각

### reports
- case, interpretation
- format
- language
- status
- object key
- immutable snapshot (interpretation + 정량 지표 + 모델/프롬프트 버전)

### model_versions
- model_type SEGMENTATION/VLM
- name, version
- SEGMENTATION: artifact_uri, checksum, input_spec, framework
- VLM: provider, endpoint, prompt_version, request_params, pricing
- metrics
- active (type별 1개)

### jobs
- type METADATA/QUALITY/SEGMENTATION/INTERPRETATION/REPORT
- resource
- Celery ID
- status/progress/step
- attempt
- error/retry

### audit_logs
- user/action/resource/IP/user-agent/detail

## 제거된 테이블

3D CNN 분류기와 Grad-CAM을 사용하지 않으므로 다음 테이블을 삭제한다.

| 테이블 | 대체 |
|---|---|
| analyses | interpretations |
| clip_predictions | 없음 (clip 단위 추론 제거) |
| explainability_results | interpretations.evidence_json + key_frames |

## 보존

| 데이터 | 기본 |
|---|---|
| 원본 영상 | 30일 |
| 결과 artifact | Case 삭제까지 |
| Key frame | Case 삭제까지 |
| Interpretation | 프로젝트 기간 |
| VLM raw response | 90일 |
| VLM 요청 payload | 30일 |
| Report | Case 삭제까지 |
| Audit | 1년 |
