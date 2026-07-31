# 개발 백로그 및 6주 로드맵

## 1주차 기반
- FE/BE 저장소 정리, Dockerfile(ffmpeg)
- Cloudtype 배포 파이프라인 (api + worker + MariaDB + Redis)
- Firebase 프로젝트 생성, Auth·Hosting·Storage 활성화
- Alembic 마이그레이션 (users, cases)
- Firebase ID Token 검증 및 role 판정
- Case CRUD
- React App Shell + ProtectedRoute

## 2주차 Video/Quality
- Storage 경로 발급·완료 검증, Storage Rules 배포
- 재개 가능 업로드 UI
- metadata
- preview
- quality metrics
- worker queue
- Quality UI
- job polling

## 3주차 Segmentation
- `SegmentationProvider` 인터페이스 + mock
- NPU 서버 실제 연동, batch 분할·재시도
- npu_requests 기록, `/health/npu`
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
- performance (NPU·VLM 지연 분리 측정)
- failure handling (NPU·VLM 장애 시나리오 포함)
- 비용 상한·사용량 대시보드, NPU health 화면
- 프롬프트 골든 케이스 회귀
- demo dataset
- 프로덕션 배포 리허설
- presentation

## Epic
1. Authentication (Firebase)
2. Case/Upload (Firebase Storage)
3. Quality
4. Segmentation (NPU 원격 추론)
5. Quantification
6. VLM Interpretation
7. Report
8. Operations (배포·가용성·비용·프롬프트 버전)

## 우선순위

### P0
Auth, Upload, Quality, Segmentation, Quantification, VLM Interpretation, Results, Disclaimer, Cloudtype·Firebase 배포

### P1
Evidence UI, PDF, History, Retry, NPU·VLM 사용량 기록, Storage Rules 테스트

### P2
A2C, provider 다중화·failover, NPU 다중화, 프롬프트 A/B, Admin Registry, Admin Users, Multi-view

## 팀 역할

| 역할 | 담당 |
|---|---|
| AI 1 | Quality/전처리/NPU 연동 검증 |
| AI 2 | LV 정량화/Key frame/VLM 프롬프트·검증 |
| Backend | FastAPI/DB/Queue/Firebase Storage/원격 추론 어댑터 |
| Frontend | React/Auth/Video/Result/Evidence/Report |
| Infra·PM·QA | Cloudtype·Firebase 배포, NPU 서버 연계, 통합, 문서, 발표 |

## 첫 스프린트

### BE-001 FastAPI
- health (`/health/live`, `/health/ready`, `/health/db`)
- config
- log/error
- test

### BE-002 Auth
- Firebase Admin SDK 초기화
- ID Token 검증 의존성
- users upsert, role 판정
- ADMIN 전용 의존성

### BE-003 Case
- model/migration/CRUD/ownership

### FE-001 App Shell
- router/sidebar/header/auth guard/warning

### INFRA-001 배포
- BE Dockerfile (ffmpeg 포함)
- Cloudtype 서비스 2개(api, worker) + MariaDB/Redis
- Firebase 프로젝트, Hosting, Storage Rules
- 로컬 개발용 docker-compose

### AI-001 Segmentation Provider
```python
class SegmentationProvider(Protocol):
    def infer_batch(self, frames: list[np.ndarray]) -> BatchMaskResult:
        ...

    def health(self) -> ProviderHealth:
        ...


class MockSegmentationProvider(SegmentationProvider):
    """고정 mask를 반환한다. CI 기본 구현."""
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
