# 시스템 아키텍처

```mermaid
flowchart LR
  B[Browser] --> FE[React/Vite]
  FE --> API[FastAPI]
  FE --> OBJ[MinIO/S3 Presigned Upload]
  API --> DB[(MariaDB)]
  API --> REDIS[(Redis)]
  REDIS --> GPUW[Celery GPU Worker]
  REDIS --> CPUW[Celery CPU Worker]
  GPUW --> OBJ
  CPUW --> OBJ
  GPUW --> SEG[2D LV Segmentation]
  GPUW --> QNT[LV Quantification / Key Frame]
  CPUW --> VLM[VLM Adapter]
  VLM --> EXT[[External VLM API]]
  CPUW --> PDF[Report Renderer]
```

자체 GPU 추론은 2D LV segmentation 하나뿐이다. 위험도 판단과 소견 서술은 외부 VLM API가 담당하므로 GPU가 아닌 네트워크 I/O 작업이며 별도 CPU worker에서 처리한다.

## 구성

### Frontend
- React Query: server state
- Axios: API
- Zustand: upload/form 임시 상태
- video player, progress polling, LV area curve 차트, findings/evidence 연결 뷰

### FastAPI
- JWT
- Case CRUD
- presigned URL
- job orchestration
- ownership/role
- result/download URL
- VLM API key는 API/worker 서버에만 존재하며 브라우저로 노출하지 않는다.

### VLM Adapter
- `VLMProvider` 인터페이스로 provider를 추상화한다.

```python
class VLMProvider(Protocol):
    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        ...
```

- 구현체는 provider별로 분리한다(`AnthropicProvider` 등).
- 공통 책임: 이미지 인코딩, JSON schema 강제, timeout, 재시도/backoff, 사용량·비용 계산, 응답 원문 저장.
- provider 교체는 `model_versions`의 활성 VLM 레코드 변경만으로 이루어진다.

### Worker Queue
권장 queue:
- metadata
- quality
- gpu (segmentation + quantification)
- vlm (외부 API 호출)
- report

GPU 1대 MVP에서는 segmentation과 quantification을 `gpu` queue에서 순차 처리한다. `vlm` queue는 GPU를 쓰지 않으므로 concurrency를 4까지 올려 다른 Case의 GPU 작업과 겹쳐 실행한다.

### 외부 의존성
- 외부 VLM API는 단일 장애점이다. `/health/vlm`으로 provider 연결성을 주기 점검한다.
- provider rate limit에 대비해 worker 측 토큰 버킷으로 초당 호출 수를 제한한다.
- 일/월 비용 상한을 설정하고 초과 시 신규 interpretation을 429로 차단한다.

### Object Storage
```text
cases/{case_id}/
  original/
  preview/
  segmentation/{segmentation_id}/
    masks/
    overlay/
    keyframes/
  interpretation/{interpretation_id}/
    request/
    response/
  reports/
```

### MariaDB
대형 binary 금지. metadata와 수치/경로만 저장한다. VLM 요청 payload와 원문 응답은 object storage에 저장하고 DB에는 key만 남긴다.

## 비동기 Chain

```text
metadata
→ quality
→ segmentation (+ quantification, key frame)
→ interpretation (외부 VLM API)
→ report
```

실패 시 이후 task 중단.

## 동시성
- 사용자당 active analysis 2건
- GPU worker concurrency 1
- VLM worker concurrency 4
- worker prefetch 1
- provider rate limit 초과 시 재시도 큐로 이관

## Health
- `/health/live`
- `/health/ready`
- `/health/models` (segmentation 모델 로드 상태)
- `/health/vlm` (활성 VLM provider 연결성)
- `/health/storage`

## 로그 공통
- request_id
- user_id
- case_id
- job_id
- model_version
- provider / vlm_model / prompt_version
- attempt
- duration_ms
- input/output token, estimated_cost_usd

VLM 요청·응답 본문은 기본 로그에 남기지 않는다. 디버그가 필요하면 object storage의 저장본을 참조한다.

## 장애
- transient error만 retry
- 외부 VLM 4xx(인증·요청 오류)는 재시도 금지, 429/5xx/timeout만 지수 backoff 재시도
- OOM은 자동 frame 축소 금지
- partial artifact 삭제
- 사용자 오류 문구와 내부 stack trace 분리
- provider 장애 시 정량 지표까지의 결과는 보존하고 interpretation만 재시도 가능하게 둔다
