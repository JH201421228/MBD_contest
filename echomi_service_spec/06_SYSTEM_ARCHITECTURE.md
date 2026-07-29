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
