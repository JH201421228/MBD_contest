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
