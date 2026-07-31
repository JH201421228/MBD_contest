# 시스템 아키텍처

```mermaid
flowchart LR
  B[Browser] --> FE[React SPA<br/>Firebase Hosting]
  FE --> FBA[Firebase Auth]
  FE -->|resumable upload| FBS[(Firebase Storage)]
  FE --> API[FastAPI<br/>Cloudtype]

  API --> DB[(MariaDB<br/>Cloudtype)]
  API --> REDIS[(Redis<br/>Cloudtype)]
  API --> FBS
  API -.verify_id_token.-> FBA

  REDIS --> CPUW[Celery Worker<br/>Cloudtype]
  CPUW --> FBS
  CPUW --> SEGA[SegmentationProvider]
  CPUW --> VLMA[VLMProvider]
  CPUW --> PDF[Report Renderer]

  SEGA --> NPU[[자체 NPU 서버]]
  VLMA --> EXT[[외부 VLM API]]
```

애플리케이션이 소유한 실행 자원은 Cloudtype뿐이다. 무거운 추론은 두 개의 원격 의존성(NPU 서버, VLM API)이 담당하고, Cloudtype 워커는 decode·전처리·후처리·artifact 생성·렌더링만 수행한다. 따라서 GPU 큐가 존재하지 않으며 워커는 CPU와 네트워크 I/O 기준으로 구성한다.

## 외부 자원 경계

| 자원 | 소유 | 신뢰 경계 | 실패 시 영향 |
|---|---|---|---|
| Firebase Auth | Google | 외부 | 로그인 불가, 기존 세션은 토큰 만료까지 유지 |
| Firebase Storage | Google | 외부 | 업로드·다운로드 불가 |
| Firebase Hosting | Google | 외부 | SPA 접속 불가 |
| Cloudtype | PaaS | 내부 | 전체 API 중단 |
| NPU 서버 | 자체 | 외부망 경유 | segmentation 이후 단계 중단 |
| VLM API | 외부 | 외부 | 해석·리포트 중단, 정량 지표까지는 보존 |

## 구성

### Frontend (Firebase Hosting)
- React Query: server state
- Axios: API 호출, 요청 인터셉터가 Firebase ID Token 자동 첨부
- Zustand: upload/form 임시 상태
- Firebase SDK: Google 로그인, Storage 재개 가능 업로드
- video player, progress polling, LV area curve 차트, findings/evidence 연결 뷰
- SPA rewrite: 모든 경로를 `/index.html`로

### FastAPI (Cloudtype)
- Firebase Admin SDK로 ID Token 검증
- Case CRUD
- 업로드 경로 발급 및 완료 검증
- job orchestration
- ownership/role 판정 (`users.role` 기준)
- signed URL 발급 (결과·리포트 다운로드)
- 컨테이너 파일시스템은 휘발성이므로 영구 데이터를 로컬에 쓰지 않는다

### SegmentationProvider (NPU)
```python
class SegmentationProvider(Protocol):
    def infer_batch(self, frames: list[np.ndarray]) -> BatchMaskResult:
        ...

    def health(self) -> ProviderHealth:
        ...
```

- 구현체: `NpuHttpProvider`, `MockSegmentationProvider`(CI 기본)
- 공통 책임: batch 분할, 직렬화, 인증 헤더, timeout, 재시도/backoff, 지연·실패 기록
- endpoint 교체는 `model_versions`의 활성 SEGMENTATION 레코드 변경만으로 이루어진다

### VLMProvider
```python
class VLMProvider(Protocol):
    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        ...
```

- 구현체: provider별 분리(`AnthropicProvider` 등), `MockVLMProvider`(CI 기본)
- 공통 책임: 이미지 인코딩, JSON schema 강제, timeout, 재시도/backoff, 사용량·비용 계산, 응답 원문 저장

### Worker Queue
권장 queue:
- metadata
- quality
- segmentation (decode·전처리·NPU 호출·후처리)
- vlm
- report

GPU 큐는 존재하지 않는다. `segmentation` 큐는 decode와 프레임 처리로 CPU를 쓰므로 concurrency 2, `vlm`·`report`는 네트워크·렌더링 위주이므로 각각 4, 2를 기본으로 한다. Cloudtype 인스턴스 사양에 맞춰 조정한다.

### 원격 의존성 정책
- NPU: batch당 timeout 30초, 재시도 3회. batch 절반 이상 실패 시 즉시 중단.
- VLM: 요청당 timeout 60초, 재시도 3회. 일/월 비용 상한 초과 시 신규 호출 차단.
- 두 의존성 모두 worker 측 토큰 버킷으로 초당 호출 수를 제한한다.
- health 체크 실패 시 신규 job을 큐에 넣지 않고 503으로 즉시 거절한다. 쌓아두면 복구 후 폭주한다.

### Object Storage (Firebase Storage)
```text
users/{uid}/cases/{case_id}/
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

경로 선두에 uid를 두는 이유는 Storage Rules가 애플리케이션 DB를 조회할 수 없어 `request.auth.uid` 비교로만 소유권을 판정할 수 있기 때문이다. 서버는 여기에 더해 DB의 Case 소유권을 이중으로 검사한다.

### MariaDB (Cloudtype)
대형 binary 금지. metadata와 수치/경로만 저장한다. VLM 요청 payload와 원문 응답은 Storage에 저장하고 DB에는 key만 남긴다.

## 비동기 Chain

```text
metadata
→ quality
→ segmentation (decode → NPU 추론 → 후처리 → 정량화 → key frame)
→ interpretation (외부 VLM API)
→ report
```

실패 시 이후 task 중단.

## 동시성
- 사용자당 active analysis 2건
- segmentation worker concurrency 2
- VLM worker concurrency 4
- report worker concurrency 2
- worker prefetch 1
- NPU/VLM rate limit 초과 시 재시도 큐로 이관

## Health
- `/health/live`
- `/health/ready`
- `/health/db`
- `/health/npu` (활성 NPU endpoint 연결성, 60초 캐시)
- `/health/vlm` (활성 VLM provider 연결성, 60초 캐시)
- `/health/storage`

health 결과를 캐시하는 이유는 폴링마다 외부 호출이 발생하면 그 자체가 부하·비용이 되기 때문이다.

## 로그 공통
- request_id
- uid
- case_id
- job_id
- model_version
- NPU: endpoint_alias / remote_model_id / batch_no / attempt
- VLM: provider / vlm_model / prompt_version / attempt
- duration_ms
- input/output token, estimated_cost_usd

VLM 요청·응답 본문과 프레임 데이터는 로그에 남기지 않는다. 디버그가 필요하면 Storage 저장본을 참조한다.

## 장애
- transient error만 retry
- NPU/VLM 4xx(인증·요청 오류)는 재시도 금지, 429/5xx/timeout만 지수 backoff 재시도
- Cloudtype 컨테이너 재시작 시 진행 중 job은 Celery ack late 설정으로 재수행
- partial artifact 삭제
- 사용자 오류 문구와 내부 stack trace 분리
- NPU 장애 시 업로드·품질검사 결과 보존, segmentation만 재시도 가능
- VLM 장애 시 정량 지표까지의 결과 보존, interpretation만 재시도 가능
