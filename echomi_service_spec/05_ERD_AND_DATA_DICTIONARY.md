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
  SEGMENTATIONS ||--o{ NPU_REQUESTS : attempts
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
- uid (PK) — Firebase Auth UID
- email, name, picture — Firebase 토큰에서 동기화
- role RESEARCHER/ADMIN
- is_active
- last_login_at

비밀번호와 refresh token을 저장하지 않는다. 인증은 Firebase Auth가 담당하고, 이 테이블은 역할과 소유권 판정을 위한 애플리케이션 측 사용자 레코드다.

### cases
- owner_uid (users.uid 참조)
- title
- view_type
- pipeline status
- notes
- current_revision
- soft delete

### videos
- object_key (Firebase Storage 경로 `users/{uid}/cases/{case_id}/original/...`), preview_key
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
- NPU 실행 정보: endpoint_alias, remote_model_id/revision, total/failed/retried batch, inference_time_ms

### npu_requests
- segmentation
- batch_no, frame 범위
- endpoint, remote_model_id
- http_status, latency_ms
- attempt_no
- error_code, error_message
- 요청 시각

batch 단위로 기록하여 부분 실패와 재시도를 추적한다.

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
- SEGMENTATION: endpoint(NPU), endpoint_alias, remote_model_id, input_spec, request_params(batch_size/timeout/max_retries)
- VLM: provider, endpoint, prompt_version, request_params, pricing
- metrics
- active (type별 1개)

두 타입 모두 원격 추론이므로 모델 artifact를 저장하지 않는다. 재현성은 원격 서버가 보고하는 모델 식별자/리비전으로 확보한다.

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

## 제거된 컬럼

인증을 Firebase Auth에 위임하면서 다음을 삭제한다.

| 컬럼 | 사유 |
|---|---|
| users.password_hash | 비밀번호를 저장하지 않음 |
| users.id (UUID) | Firebase uid를 PK로 사용 |
| refresh token 관련 일체 | 서버가 토큰을 발급하지 않음 |

## 보존

| 데이터 | 기본 | 저장 위치 |
|---|---|---|
| 원본 영상 | 30일 | Firebase Storage |
| 결과 artifact | Case 삭제까지 | Firebase Storage |
| Key frame | Case 삭제까지 | Firebase Storage |
| Interpretation | 프로젝트 기간 | MariaDB |
| VLM raw response | 90일 | Firebase Storage |
| VLM 요청 payload | 30일 | Firebase Storage |
| NPU 요청 로그 | 90일 | MariaDB |
| Report | Case 삭제까지 | Firebase Storage |
| Audit | 1년 | MariaDB |

Firebase Storage 수명주기 규칙으로 원본 영상 30일 자동 삭제를 구성한다. Case soft delete 시에는 즉시 삭제하지 않고 보존정책에 따라 비동기 정리한다.
