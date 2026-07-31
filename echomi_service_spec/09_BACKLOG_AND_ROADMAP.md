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

## 4주차 Quantification + VLM 연동
- LV area curve, ED/ES 검출
- EF-proxy, sector wall motion
- key frame 선정 및 마스킹
- `VLMProvider` 어댑터 + mock provider
- 프롬프트 v1, 출력 JSON schema, 검증기
- 실제 provider 연동, 재시도/타임아웃
- Results UI

## 5주차 Evidence/Report
- Evidence UI (findings ↔ 지표/key frame 연결)
- HTML/PDF 렌더러
- 리포트 snapshot 불변성
- History

## 6주차 안정화
- E2E
- performance
- failure handling (VLM 장애 시나리오 포함)
- 비용 상한·사용량 대시보드
- 프롬프트 골든 케이스 회귀
- demo dataset
- deployment
- presentation

## Epic
1. Authentication
2. Case/Upload
3. Quality
4. Segmentation
5. Quantification
6. VLM Interpretation
7. Report
8. Operations (비용·사용량·프롬프트 버전)

## 우선순위

### P0
Auth, Upload, Quality, Segmentation, Quantification, VLM Interpretation, Results, Disclaimer

### P1
Evidence UI, PDF, History, Retry, VLM 사용량·비용 기록

### P2
A2C, provider 다중화·failover, 프롬프트 A/B, Admin Registry, Multi-view

## 팀 역할

| 역할 | 담당 |
|---|---|
| AI 1 | Segmentation/Quality |
| AI 2 | LV 정량화/Key frame/VLM 프롬프트·검증 |
| Backend | FastAPI/DB/Queue/Storage/VLM 어댑터 |
| Frontend | React/Video/Result/Evidence/Report |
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
- MariaDB/Redis/MinIO/API/GPU Worker/VLM Worker

### AI-001 Seg Adapter
```python
class SegmentationService:
    def predict_video(self, input_path: str, output_dir: str):
        ...
```

### AI-002 Quantification
```python
class LvQuantificationService:
    def compute(self, masks_dir: str) -> LvMetrics:
        ...

    def select_key_frames(self, metrics: LvMetrics) -> list[KeyFrame]:
        ...
```

### AI-003 VLM Provider Adapter
```python
class VLMProvider(Protocol):
    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        ...


class MockVLMProvider(VLMProvider):
    """기록된 응답을 재생한다. CI 기본 구현."""
```

### AI-004 응답 검증기
```python
class InterpretationValidator:
    def validate(self, response: VLMResponse, request: InterpretationRequest) -> ValidationResult:
        ...
```
