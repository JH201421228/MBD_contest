# REST API 상세 명세

## 공통

Base URL: `/api/v1`

Header:

```http
Authorization: Bearer <Firebase ID Token>
X-Request-ID: optional
Idempotency-Key: optional
```

인증은 Firebase Auth ID Token으로만 수행한다. 서버는 토큰을 발급하지 않으며, 모든 보호된 엔드포인트에서 Admin SDK `verify_id_token`으로 검증한다. 토큰 갱신은 클라이언트 Firebase SDK가 담당한다.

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
- 502 외부 의존성(NPU/VLM) 오류
- 503 외부 의존성 이용 불가
- 504 외부 의존성 timeout

주요 error code:
- `INVALID_ID_TOKEN`
- `TOKEN_EXPIRED`
- `QUALITY_CHECK_FAILED`
- `SEGMENTATION_FAILED`
- `NPU_TIMEOUT`
- `NPU_CONNECTION_ERROR`
- `NPU_SERVER_ERROR`
- `NPU_INVALID_RESPONSE`
- `NPU_UNAVAILABLE`
- `VLM_TIMEOUT`
- `VLM_RATE_LIMITED`
- `VLM_PROVIDER_ERROR`
- `VLM_OUTPUT_SCHEMA_INVALID`
- `VLM_OUTPUT_FORBIDDEN_PHRASE`
- `INTERPRETATION_REQUIRED`
- `STORAGE_OBJECT_NOT_FOUND`
- `STORAGE_PATH_FORBIDDEN`

## Auth

자체 토큰 발급이 없으므로 `/auth/refresh`, `/auth/logout` 엔드포인트를 두지 않는다. 로그아웃은 클라이언트에서 Firebase `signOut`으로 처리한다.

### POST `/auth/login`

Body 없음. Firebase ID Token을 Authorization 헤더로 전달한다.

```http
POST /api/v1/auth/login
Authorization: Bearer <Firebase ID Token>
```

Response 200:

```json
{
  "data": {
    "message": "Login successful",
    "user": {
      "uid": "firebase-uid-abc123",
      "email": "researcher@example.com",
      "name": "홍길동",
      "picture": "https://lh3.googleusercontent.com/...",
      "role": "RESEARCHER",
      "is_new_user": false
    }
  }
}
```

최초 호출 시 uid 기준으로 사용자 레코드를 생성하고 `is_new_user=true`를 반환한다. 이후 호출은 email/name/picture를 최신 값으로 갱신한다.

실패: 401 `INVALID_ID_TOKEN` 또는 `TOKEN_EXPIRED`

### GET `/auth/me`

```json
{
  "data": {
    "uid": "firebase-uid-abc123",
    "email": "researcher@example.com",
    "name": "홍길동",
    "picture": "https://...",
    "role": "RESEARCHER"
  }
}
```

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
Case, video, quality, segmentation, interpretation, report 통합 반환

### DELETE `/cases/{case_id}`
Soft delete

### POST `/cases/{case_id}/reanalyze`

```json
{
  "segmentation_model_version_id":"mv_seg_02",
  "vlm_model_version_id":"mv_vlm_03",
  "reuse_segmentation": true
}
```

`reuse_segmentation=true`이면 기존 segmentation을 재사용하고 VLM 해석만 새 revision으로 생성한다.

## Upload

업로드는 브라우저가 Firebase Storage SDK로 직접 수행한다(재개 가능 업로드). 서버는 경로를 발급하고 완료를 검증한다.

### POST `/cases/{case_id}/videos/upload-path`

```json
{
  "filename":"echo.mp4",
  "content_type":"video/mp4",
  "size_bytes":104857600
}
```

Response 200:

```json
{
  "data":{
    "object_key":"users/firebase-uid-abc123/cases/case_01/original/uuid.mp4",
    "bucket":"echomi-prod.firebasestorage.app",
    "max_size_bytes":2147483648
  }
}
```

클라이언트는 이 `object_key`로 `uploadBytesResumable`을 호출한다. Storage Rules가 경로 선두의 uid와 `request.auth.uid` 일치를 강제하므로 별도 서명 URL이 필요 없다.

### POST `/cases/{case_id}/videos/complete`

```json
{
  "object_key":"users/firebase-uid-abc123/cases/case_01/original/uuid.mp4",
  "original_filename":"echo.mp4",
  "content_type":"video/mp4",
  "size_bytes":104857600,
  "checksum_sha256":"..."
}
```

서버 검증:
- object_key가 요청자 uid 경로인지 → 아니면 403 `STORAGE_PATH_FORBIDDEN`
- Admin SDK로 object 존재 확인 → 없으면 404 `STORAGE_OBJECT_NOT_FOUND`
- 실제 크기·content type이 요청 값과 일치하는지 → 아니면 422

Response 202:

```json
{"data":{"video_id":"vid_01","job_id":"job_meta_01","status":"METADATA_PENDING"}}
```

### GET `/videos/{video_id}`

### POST `/videos/{video_id}/download-url`

Admin SDK signed URL을 발급한다.

```json
{"data":{"download_url":"https://storage.googleapis.com/...","expires_in":900}}
```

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

NPU 서버가 비정상이면 큐에 넣지 않고 503 `NPU_UNAVAILABLE`을 반환한다.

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
    "npu":{
      "endpoint_alias":"lab-npu-01",
      "total_batches":19,
      "failed_batches":0,
      "retried_batches":1,
      "inference_time_ms":18400
    },
    "lv_metrics":{
      "ed_frame_index":12,
      "es_frame_index":27,
      "cycle_count":3,
      "heart_rate_bpm":72,
      "ef_proxy":48.2,
      "phase_detection_failed":false,
      "area_curve":[0.82,0.79,0.71],
      "sectors":[
        {"name":"mid_septal","fractional_shortening":0.12,"hypokinetic_candidate":true},
        {"name":"mid_lateral","fractional_shortening":0.31,"hypokinetic_candidate":false}
      ]
    },
    "key_frames":[
      {"id":"kf_ed","frame_index":12,"role":"ED","original_url":"...","overlay_url":"..."},
      {"id":"kf_es","frame_index":27,"role":"ES","original_url":"...","overlay_url":"..."}
    ],
    "artifacts":{
      "overlay_preview_url":"...",
      "overlay_video_url":"...",
      "segmented_video_url":"..."
    }
  }
}
```

## Interpretation

외부 VLM API를 호출해 risk level과 서술형 소견을 생성한다.

### POST `/cases/{case_id}/interpretations`

```json
{
  "segmentation_id":"seg_01",
  "model_version_id":"mv_vlm_03",
  "language":"ko-KR"
}
```

Response 202:

```json
{"data":{"interpretation_id":"int_01","job_id":"job_int_01","status":"QUEUED"}}
```

### GET `/interpretations/{id}`

```json
{
  "data":{
    "id":"int_01",
    "status":"SUCCEEDED",
    "segmentation_id":"seg_01",
    "risk_level":"INTERMEDIATE",
    "confidence":"MEDIUM",
    "insufficient_evidence":false,
    "summary":"중격 중부에서 국소적 벽운동 저하가 의심되는 패턴이 관찰됩니다.",
    "findings":[
      {"region":"mid_septal","observation":"수축기 반경 변화가 다른 분절 대비 낮습니다.","severity":"ABNORMAL"},
      {"region":"mid_lateral","observation":"수축기 운동이 유지됩니다.","severity":"NORMAL"}
    ],
    "evidence":[
      {"claim":"중격 중부 fractional shortening 저하","source":"METRIC","reference":"sectors.mid_septal.fractional_shortening"},
      {"claim":"ES frame에서 중격 경계 이동 폭이 작음","source":"KEY_FRAME","reference":"kf_es"}
    ],
    "limitations":[
      "단일 A4C 평면 기반이며 전체 심근을 평가하지 않습니다.",
      "EF-proxy는 면적 기반 근사값입니다."
    ],
    "metric_mismatch":false,
    "key_frames":[
      {"id":"kf_ed","frame_index":12,"role":"ED","original_url":"...","overlay_url":"..."},
      {"id":"kf_es","frame_index":27,"role":"ES","original_url":"...","overlay_url":"..."}
    ],
    "provider":"anthropic",
    "vlm_model":"claude-opus-5",
    "prompt_version":"echomi-a4c-v3",
    "attempt_count":1,
    "latency_ms":8420,
    "usage":{"input_tokens":2841,"output_tokens":612,"estimated_cost_usd":0.0431},
    "disclaimer":"AI-generated interpretation. Not a diagnosis."
  }
}
```

실패 응답 예:

```json
{
  "data":{
    "id":"int_02",
    "status":"FAILED",
    "error":{"code":"VLM_OUTPUT_SCHEMA_INVALID","message":"Response did not satisfy the required schema after repair."},
    "attempt_count":2
  }
}
```

### GET `/interpretations/{id}/raw` (ADMIN)

VLM 원문 응답에 대한 signed URL을 반환한다.

```json
{"data":{"download_url":"...","expires_in":900}}
```

## Reports

### POST `/cases/{case_id}/reports`

```json
{"interpretation_id":"int_01","format":"PDF","language":"ko-KR"}
```

- `interpretation_id` 생략 시 Case의 최신 성공 interpretation을 사용한다.
- 성공한 interpretation이 없으면 409 `INTERPRETATION_REQUIRED`.
- 리포트 생성은 VLM을 재호출하지 않는다.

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
    "type":"INTERPRETATION",
    "status":"RUNNING",
    "progress":64,
    "step":"VLM_REQUEST",
    "attempt":1,
    "error":null
  }
}
```

job type: `METADATA`, `QUALITY`, `SEGMENTATION`, `INTERPRETATION`, `REPORT`

step 예: `DECODE`, `NPU_INFERENCE`, `MASK_POSTPROCESS`, `QUANTIFICATION`, `KEY_FRAME_SELECTION`, `VLM_REQUEST`, `VLM_VALIDATION`, `RENDER_PDF`

`NPU_INFERENCE` 단계에서는 batch 진행률을 함께 반환한다.

```json
{
  "data":{
    "id":"job_02",
    "type":"SEGMENTATION",
    "status":"RUNNING",
    "progress":42,
    "step":"NPU_INFERENCE",
    "attempt":1,
    "detail":{"completed_batches":8,"total_batches":19},
    "error":null
  }
}
```

### POST `/jobs/{id}/cancel`
### POST `/jobs/{id}/retry`

## Model Versions

### GET `/model-versions`

Query: `model_type=SEGMENTATION|VLM`

### POST `/admin/model-versions`

SEGMENTATION (NPU 서버 원격 추론):

```json
{
  "model_type":"SEGMENTATION",
  "name":"lvseg",
  "version":"v1",
  "endpoint":"https://npu.lab.example.org/v1/segment",
  "endpoint_alias":"lab-npu-01",
  "remote_model_id":"lvseg-unet-v1",
  "input_spec":{"shape":[1,3,256,256],"dtype":"float32","normalize":"imagenet"},
  "request_params":{"batch_size":16,"timeout_seconds":30,"max_retries":3}
}
```

모델 가중치는 NPU 서버가 보유하므로 `artifact_uri`·`checksum_sha256`을 요구하지 않는다. 대신 NPU 서버가 응답 헤더로 반환하는 `model_id`/`model_revision`을 기록해 재현성을 확보한다.

VLM:

```json
{
  "model_type":"VLM",
  "name":"claude-opus-5",
  "version":"echomi-a4c-v3",
  "provider":"anthropic",
  "endpoint":"https://api.anthropic.com/v1/messages",
  "prompt_version":"echomi-a4c-v3",
  "request_params":{"temperature":0,"max_output_tokens":1500,"timeout_seconds":60},
  "pricing":{"input_per_1k_usd":0.003,"output_per_1k_usd":0.015}
}
```

SEGMENTATION·VLM 모두 원격 추론이므로 모델 artifact를 등록하지 않는다.

### POST `/admin/model-versions/{id}/activate`

## Admin Users

### GET `/admin/users`

Query: `role`, `q`, `page`, `size`

### PATCH `/admin/users/{uid}/role`

```json
{"role":"ADMIN"}
```

본인 uid를 대상으로 하면 409 `CANNOT_CHANGE_OWN_ROLE`.

## Admin NPU Health

### GET `/admin/npu-usage`

Query: `from`, `to`

```json
{
  "data":{
    "endpoint_alias":"lab-npu-01",
    "healthy":true,
    "checked_at":"2026-08-01T00:12:00Z",
    "total_batches":2410,
    "succeeded":2398,
    "failed":12,
    "retry_rate":0.02,
    "avg_latency_ms":940,
    "p95_latency_ms":2100,
    "failure_breakdown":{"NPU_TIMEOUT":7,"NPU_CONNECTION_ERROR":4,"NPU_SERVER_ERROR":1}
  }
}
```

## Admin VLM Usage

### GET `/admin/vlm-usage`

Query: `from`, `to`, `group_by=day|model`

```json
{
  "data":{
    "total_calls":128,
    "succeeded":124,
    "failed":4,
    "retry_rate":0.09,
    "avg_latency_ms":7920,
    "p95_latency_ms":14300,
    "input_tokens":364000,
    "output_tokens":78000,
    "estimated_cost_usd":5.42,
    "failure_breakdown":{"VLM_TIMEOUT":2,"VLM_OUTPUT_SCHEMA_INVALID":1,"VLM_PROVIDER_ERROR":1}
  }
}
```

## Idempotency

다음 요청은 `Idempotency-Key`를 지원한다.

- upload complete
- quality check
- segmentation
- interpretation
- report

VLM 호출은 과금 대상이므로 interpretation 요청의 Idempotency-Key 중복은 반드시 기존 resource를 반환하고 재호출하지 않는다.
