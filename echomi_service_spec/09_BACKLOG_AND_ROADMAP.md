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
