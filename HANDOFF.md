# EchoMI Assist — 인수인계 문서

최종 갱신: 2026-08-01 · 기준 브랜치 `dev` (`333aef1`)

이 문서는 **지금까지 무엇이 되어 있고, 무엇이 남았는지**를 다음 작업자가 바로 이어받을 수 있게 정리한 것이다.
명세는 `echomi_service_spec/` 12개 문서에 있고, 이 문서는 그 명세 대비 구현 격차만 다룬다.

---

## 1. 5분 안에 돌려보기

외부 서비스(Firebase / MariaDB / Redis / ffmpeg / NPU / VLM) 없이 전체가 동작한다.

```bash
# 백엔드
cd BE
cp .env.local.example .env
pip install -r requirements.txt
python -m scripts.seed_mock --reset
uvicorn app.main:app --reload          # http://localhost:8000

# 프론트엔드 (다른 터미널)
cd FE
cp .env.local.example .env
npm install
npm run dev                            # 터미널에 찍힌 포트로 접속
```

로그인 화면에서 **로컬 계정으로 로그인**만 누르면 된다. 자세한 내용은 `LOCAL_DEV.md`.

검증 명령:

```bash
cd BE && python -m pytest app/tests -q   # 48 passed
cd FE && npm run lint && npm run build   # 0 errors
```

---

## 2. 현재 구현 상태

### 2.1 동작하는 것

| 영역 | 상태 | 위치 |
|---|---|---|
| Firebase Auth ID Token 검증 + dev 우회 | 완료 | `BE/app/core/deps.py` |
| 역할(RESEARCHER/ADMIN) 판정 | 완료 | `BE/app/core/deps.py:require_admin` |
| Case CRUD + 소유권 | 완료 | `BE/app/api/v1/cases.py` |
| 업로드 경로 발급 → 업로드 → 완료 검증 | 완료 | `BE/app/api/v1/videos.py` |
| metadata 추출 (ffprobe / mock) | 완료 | `BE/app/tasks/metadata.py` |
| Quality Check (QC-001/002 배점) | 완료 | `BE/app/pipeline/quality.py` |
| Segmentation (NPU 배치 추론 + 후처리) | 완료 | `BE/app/tasks/segmentation.py`, `pipeline/masks.py` |
| 정량화 (area curve, ED/ES, EF-proxy, 6-sector) | 완료 | `BE/app/pipeline/quantification.py` |
| VLM 해석 + 4단계 검증 + repair 1회 | 완료 | `BE/app/tasks/interpretation.py`, `pipeline/interpretation.py` |
| 리포트 HTML 렌더링 | 완료 | `BE/app/pipeline/report.py` |
| 화면 7종 (Quality~History) | 완료 | `FE/src/pages/` |
| 단계 순서 강제 (409) | 완료 | `BE/app/api/v1/pipeline.py` |
| NPU/VLM health 캐시 + 503 차단 | 완료 | `BE/app/services/health.py` |
| 로컬 목 모드 (외부 의존성 0) | 완료 | `BE/app/core/config.py` 모드 스위치 |

### 2.2 어댑터 (교체 지점)

```
BE/app/providers/segmentation/   base.py(Protocol) / npu_http.py / mock.py
BE/app/providers/vlm/            base.py(Protocol) / anthropic.py / mock.py
```

기본값은 둘 다 `mock`. 실제 호출은 `SEGMENTATION_PROVIDER=npu_http`,
`VLM_PROVIDER=anthropic`으로 명시 전환할 때만 발생한다.

---

## 3. 남은 작업

우선순위는 **P0(공모전 시연 필수) → P1(운영 필요) → P2(있으면 좋음)** 순이다.

---

### P0-1. Firebase 프로젝트 연결 · 사람이 해야 함

**왜 막혀 있나**: EchoMI용 Firebase 프로젝트가 없다. `FE/.firebaserc`가 아직
이전 프로젝트(`tinysteps-f98ed`)를 가리킨다. 프로젝트 생성·과금 설정은 대신 할 수 없다.

**할 일**

1. Firebase 콘솔에서 EchoMI 프로젝트 생성
2. Authentication → Google 제공업체 활성화, 승인된 도메인에 `localhost`와 Hosting 도메인 추가
3. Storage 버킷 생성 (2GB 영상을 다루므로 Blaze 요금제 필요 여부 확인)
4. 서비스 계정 키 발급
5. 설정 반영
   - `FE/.firebaserc` → `firebase use --add`로 교체
   - `FE/.env` → `VITE_AUTH_MODE=firebase` + `VITE_FIREBASE_*` 6개 값
   - `BE/.env` → `AUTH_MODE=firebase`, `STORAGE_BACKEND=firebase`,
     `FIREBASE_STORAGE_BUCKET`, `FIREBASE_CREDENTIALS_PATH`(로컬) 또는
     `FIREBASE_CREDENTIALS_JSON`(Cloudtype)
6. `firebase deploy --only storage` 로 `FE/storage.rules` 배포
7. 버킷 수명주기 규칙: `users/*/cases/*/original/` 30일 자동 삭제

**검증**: 실제 Google 로그인 → 업로드 → 타인 uid 경로 업로드 시도가 `storage/unauthorized`로 거부되는지

**주의**: `APP_ENV`가 `local`이 아닌데 `AUTH_MODE=dev`거나 `STORAGE_BACKEND=local`이면
서버가 기동을 거부한다(`BE/app/core/config.py`). 의도된 안전장치다.

---

### P0-2. NPU 서버 계약 확정 · 스펙 필요

**왜 막혀 있나**: 실제 NPU 서버 인터페이스를 아직 못 받았다. 현재 계약은 **가정**이며
`echomi_service_spec/07_AI_PIPELINE_SPEC.md`의 "NPU 추론 계약 (기본안)" 절에
인용 블록으로 가정임을 표시해 두었다.

**현재 가정한 계약**

```http
POST {endpoint}
Authorization: Bearer <NPU_API_TOKEN>
{"model_id": "...", "batch_id": "...",
 "input": {"dtype":"float32","shape":[16,3,128,128],
           "encoding":"base64-npy","data":"<base64>"}}
```

응답은 `[B,1,H,W]` 또는 `[B,H,W]`의 **0~1 확률맵** + `model_id` / `model_revision` / `inference_time_ms`.

**할 일**

1. 실제 스펙 확보 (엔드포인트, 인증, 입출력 텐서 형식, 배치 상한, 타임아웃)
2. `BE/app/providers/segmentation/npu_http.py`의 `_encode_npy`/`_decode_npy`와
   페이로드 구성만 교체. **재시도·검증·기록 로직은 그대로 재사용**
3. `echomi_service_spec/07_AI_PIPELINE_SPEC.md`의 가정 블록을 실제 스펙으로 대체
4. `SEGMENTATION_PROVIDER=npu_http` + `NPU_ENDPOINT`/`NPU_API_TOKEN` 설정
5. `GET /health/npu`로 연결성 확인

**먼저 확인할 것**: Cloudtype의 아웃바운드 IP가 고정되지 않을 수 있다.
NPU 서버에서 IP allowlist를 쓸 계획이면 이 점을 먼저 확인하고,
불가하면 mTLS 또는 토큰 인증으로 가야 한다.

**입력 해상도 주의**: 현재 파이프라인 처리 해상도는 **128px**
(`BE/app/services/frames.py:WORK_SIZE`). NPU 모델이 256px을 요구하면 이 값을 올려야 하고,
그러면 mask 후처리 시간이 약 8배 늘어난다(2.9s → 19s). 성능 항목 참고.

---

### P0-3. Docker 이미지 빌드 검증 · 미검증

**상태**: `BE/Dockerfile`은 작성했지만 **한 번도 빌드해보지 못했다**
(로컬 Docker 데몬 미기동).

**할 일**

```bash
docker build -t echomi-api ./BE
docker run --rm -p 8000:8000 --env-file BE/.env echomi-api
```

확인 포인트:
- `mysqlclient` 빌드에 필요한 시스템 패키지가 충분한지
  (`build-essential`, `default-libmysqlclient-dev`, `pkg-config` 포함해 뒀음)
- `ffmpeg`/`ffprobe`가 PATH에 있는지
- 비루트(uid 10001) 실행 시 `/app` 쓰기 권한 문제 없는지
- healthcheck(`/health/live`)가 통과하는지

---

### P0-4. Cloudtype 배포

**할 일**: `echomi_service_spec/12_DEPLOYMENT.md` 절차대로.

서비스 2개, 같은 이미지·다른 커맨드:

| 서비스 | 빌드 루트 | 커맨드 |
|---|---|---|
| echomi-api | `BE/` | `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| echomi-worker | `BE/` | `celery -A app.worker worker -l INFO -Q metadata,quality,segmentation,vlm,report --concurrency=2` |

애드온: MariaDB, Redis. 마이그레이션 `alembic upgrade head` 1회 실행.

배포 후 반드시:
- Firebase Hosting 도메인을 `CORS_ORIGINS`에 추가
- `/health/live`, `/health/db`, `/health/npu`, `/health/vlm` 확인
- `CELERY_TASK_ALWAYS_EAGER`가 **false**인지 (로컬 전용 설정이다)

**Cloudtype 제약** (12번 문서에 명기):
- 파일시스템 휘발성 → 영구 데이터는 Storage에, 로그는 stdout이 신뢰 원본
- 인스턴스 재시작 시 job 유실 → `acks_late`/`task_reject_on_worker_lost` 이미 설정됨
- 무료 플랜 슬립 시 워커가 큐를 처리하지 않음 → 시연 구간은 유료 플랜

---

### P1-1. model_versions 테이블과 Admin 모델 레지스트리 · 미구현

**상태**: 명세(`05_ERD`, `schema_mariadb.sql`, `openapi.yaml`)에는 있으나
**코드에는 테이블도 API도 없다**. 현재는 NPU/VLM 설정을 전부 환경변수로 읽는다.

**할 일**

1. `BE/app/models/` 에 `ModelVersion` 모델 추가
   - `model_type` SEGMENTATION/VLM, `name`, `version`, `is_active` (type별 1개)
   - SEGMENTATION: `endpoint`, `endpoint_alias`, `remote_model_id`, `input_spec_json`, `request_params_json`
   - VLM: `provider`, `endpoint`, `prompt_version`, `request_params_json`, `pricing_json`
   - DDL은 `echomi_service_spec/schema_mariadb.sql`에 이미 확정본이 있다
2. 마이그레이션 `0003_model_versions.py`
3. API: `GET /model-versions`, `POST /admin/model-versions`,
   `POST /admin/model-versions/{id}/activate`
4. Provider 팩토리(`providers/*/__init__.py`)가 환경변수 대신
   **활성 model_version 레코드**를 읽도록 변경
5. 화면 SCR-011 Admin Model Registry (`FE/src/pages/AdminModelsPage/`)
   - 저장 시 endpoint 연결 테스트 버튼

**의존**: P0-2(NPU 계약)가 확정되어야 SEGMENTATION 레코드 형태가 굳는다.

---

### P1-2. 재분석 (CASE-005) · 미구현

**상태**: `04_API_SPEC.md`에 `POST /cases/{case_id}/reanalyze`가 정의되어 있으나 미구현.

**할 일**

1. 엔드포인트 추가. Body: `{segmentation_model_version_id, vlm_model_version_id, reuse_segmentation}`
2. `reuse_segmentation=true`면 기존 segmentation 재사용하고 **VLM만 새 revision으로** 실행
   (VLM 호출은 과금 대상이므로 불필요한 재분할을 피하는 게 핵심)
3. 기존 결과 보존 — `revision` 컬럼은 이미 있으므로 증가만 시키면 된다
4. 화면: Results에 "재분석" 버튼 (`FE/src/pages/ResultsPage/`)

---

### P1-3. Idempotency-Key · 미구현

**상태**: `04_API_SPEC.md`가 upload complete / quality / segmentation /
interpretation / report에 대해 요구. 미들웨어 없음.

**왜 중요한가**: 명세에 명시되어 있듯 **VLM 호출은 과금 대상**이라
interpretation 요청의 중복은 반드시 기존 resource를 반환하고 재호출하지 않아야 한다.

**할 일**

1. `idempotency_keys` 테이블 (key, user_uid, endpoint, resource_id, created_at)
2. 미들웨어 또는 의존성으로 처리: 같은 key + 같은 사용자 → 기존 resource 반환
3. 인수 기준 AC-005 테스트 추가

---

### P1-4. VLM 비용 상한 · rate limit 미적용

**상태**: 설정값은 있으나(`VLM_DAILY_COST_CAP_USD`, `VLM_MONTHLY_COST_CAP_USD`,
`VLM_RATE_LIMIT_PER_MINUTE`) **아무 데서도 강제하지 않는다**.

**할 일**

1. `vlm_requests` 테이블의 `estimated_cost_usd` 합계로 일/월 소진액 계산
2. `POST /cases/{id}/interpretations`에서 상한 초과 시 **429** 반환
3. 워커 측 토큰 버킷으로 초당 호출 수 제한 (`06_SYSTEM_ARCHITECTURE` 동시성 절)
4. NPU도 동일하게 rate limit

**실제 VLM을 붙이기 전에 반드시 해야 한다.** 안 하면 무한 루프 한 번에 비용이 폭주한다.

---

### P1-5. Admin 사용량·health 화면 (SCR-012) · API 미구현

**상태**: `04_API_SPEC.md`의 `GET /admin/npu-usage`, `GET /admin/vlm-usage` 미구현.
데이터 원본인 `npu_requests` / `vlm_requests` 테이블은 이미 채워지고 있다.

**할 일**

1. 두 엔드포인트 구현 — 기간별 호출 수, 성공/실패, 재시도율, 평균·p95 지연,
   토큰·비용, 실패 사유 분포
2. 화면 SCR-012 (`FE/src/pages/AdminUsagePage/`)
3. 화면 SCR-013 Admin Users — **API는 이미 있다**
   (`GET /api/admin/users`, `PATCH /api/admin/users/{uid}/role`), 화면만 없음

---

### P1-6. 감사 로그 기록 · 모델만 존재

**상태**: `AuditLog` 모델과 테이블은 있으나 **기록하는 코드가 한 줄도 없다**.

**할 일** — `11_SECURITY_PRIVACY.md` Audit 절의 대상:

- 로그인 (uid, IP, user-agent)
- 사용자 역할 변경 (변경자, 대상, 이전·이후 값)
- Case 생성·삭제
- NPU 추론 요청 (endpoint_alias, remote_model_id, batch 수)
- 외부 VLM 호출 (provider, model, prompt_version, 전송 이미지 수, 토큰, 비용)
- VLM raw response 조회
- model/prompt version 활성화
- 리포트 다운로드, signed URL 발급

`BE/app/services/audit.py`에 헬퍼를 만들고 각 지점에서 호출하는 게 깔끔하다.

---

### P1-7. burn-in 텍스트 마스킹 · 하드코딩됨

**상태**: `BE/app/tasks/segmentation.py`에서 `KeyFrame.masked=True`를 **무조건 넣고 있다**.
현재는 합성/전처리된 프레임이라 실제 burn-in 텍스트가 없어서 문제가 없지만,
**실제 장비 영상을 쓰는 순간 환자 정보가 외부 VLM으로 나갈 수 있다.**

**할 일**

1. sector crop 단계에서 부채꼴 바깥 영역을 확실히 검게 만드는 처리
2. 남은 텍스트 영역 검출 (밝은 직선 블록 휴리스틱 또는 OCR)
3. 마스킹 성공 시에만 `masked=True`
4. `MockVLMProvider`/`AnthropicProvider`는 이미 `masked=False`면 전송을 거부하도록
   구현되어 있으므로, 마스킹 판정만 정확해지면 안전장치가 작동한다
5. 이미지 장평 512px 이하 리사이즈 (`VLM_IMAGE_MAX_EDGE_PX`, 현재 미적용)

**이건 실제 환자 데이터를 다루기 전 필수다.**

---

### P1-8. 프롬프트 파일 분리 · 코드에 인라인

**상태**: 금지 표현 패턴이 `BE/app/pipeline/interpretation.py:FORBIDDEN_PATTERNS`에
하드코딩되어 있고, system prompt는 `providers/vlm/anthropic.py:_system_prompt()`에 있다.
명세(`10_FOLDER_STRUCTURE`)는 `prompts/` 디렉터리를 요구한다.

**할 일**

1. `prompts/` 생성
   - `echomi-a4c-v1.md` (system prompt)
   - `forbidden_phrases.ko.txt`
   - `golden_cases/` (회귀 테스트용 입력·기대 출력)
2. `VLM_PROMPT_DIR`에서 로드하도록 변경
3. 프롬프트 변경 시 `prompt_version`을 올려 새 model_version으로 등록 (P1-1 의존)

---

### P2-1. Segmentation ROI fallback (SEG-003) · 미구현

`strategy` 컬럼과 `fallback_used` 플래그는 있으나 항상 `FULL_MASK`/`false`다.
실패 frame 비율이 25%를 넘으면 sector crop + LV 예상 ROI crop으로 재시도하는
로직이 필요하다. 인수 기준 AC-004 대상.

### P2-2. PDF 렌더링

현재 HTML만 생성하고, `weasyprint`가 설치되어 있으면 자동으로 PDF를 만든다
(`BE/app/pipeline/report.py:pdf_available()`). 시스템 라이브러리 의존이 커서
기본 requirements에 넣지 않았다. Docker 이미지에 추가하려면 Dockerfile에
`libpango-1.0-0 libpangoft2-1.0-0 libcairo2` 등을 넣어야 한다.

### P2-3. Job cancel / retry

`04_API_SPEC.md`의 `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` 미구현.
관리자가 실패 job을 재시도하는 흐름(01_PRD ADMIN 역할)에 필요하다.

### P2-4. 보존 정책 정리 작업

`05_ERD` 보존 표대로 자동 삭제하는 주기 작업이 없다.
원본 영상 30일(Storage 수명주기로 대체 가능), VLM raw response 90일,
요청 payload 30일, NPU 요청 로그 90일.

### P2-5. A2C 지원

`ViewType.A2C`는 enum에만 있고 파이프라인은 A4C 전용이다. V1.1 범위.

---

## 4. 테스트 격차

현재 48개 통과. 커버리지가 없는 영역:

| 미커버 영역 | 추가할 테스트 |
|---|---|
| `pipeline/quality.py` | 합성 프레임으로 점수·판정 경계값, fatal 조건 |
| `pipeline/masks.py` | 연결성분/hole fill 정확성, 실패 프레임 보간 |
| `pipeline/quantification.py` | ED/ES 검출 정확도, EF-proxy 계산식, phase 실패 대체 |
| `pipeline/interpretation.py` | schema 위반·reference 불일치·금지 표현 각각 |
| `pipeline/report.py` | VLM 텍스트 XSS escape 확인 |
| 인수 기준 AC-006~AC-014 | `08_TEST_AND_ACCEPTANCE.md` 그대로 |
| Storage Rules | Firebase 규칙 테스트 (타인 경로 업로드 거부) |

특히 **AC-007(NPU 부분 실패)** 과 **AC-008(NPU 전면 장애)** 은
`MockSegmentationProvider(failure_plan=...)`로 바로 작성할 수 있다.
`MockVLMProvider(scripted_responses=[...])`도 schema 위반·금지 표현 시나리오를 지원한다.

CI(GitHub Actions)도 아직 없다. `pytest` + `npm run lint && npm run build`를
PR마다 돌리는 워크플로가 필요하다.

---

## 5. 알려진 제약과 함정

### 성능

- **mask 후처리가 해상도 제곱에 비례한다.** 128px에서 2.9초, 256px에서 19초.
  `BE/app/services/frames.py:WORK_SIZE`를 올릴 때 반드시 재측정할 것.
- `pipeline/masks.py`의 label propagation은 최대 512회 반복한다.
  영역 지름이 크면 그만큼 느려진다.

### 데이터베이스

- **SQLite는 `BIGINT` PK를 autoincrement 하지 않는다.** `npu_requests`,
  `vlm_requests`, `audit_logs`는 `BigInteger().with_variant(Integer, "sqlite")`로
  해결했다. 새로 autoincrement PK 테이블을 추가하면 같은 처리가 필요하다.
- MariaDB에서는 그냥 BIGINT로 동작한다.

### Celery

- 로컬은 `CELERY_TASK_ALWAYS_EAGER=true`라 task가 HTTP 요청 안에서 인라인 실행된다.
  **프로덕션에서 이 값이 켜지면 API가 블로킹된다.**
- eager 모드는 예외를 전파하지 않는다. `BE/app/tasks/guard.py`의
  `@fail_job_on_error`가 job을 FAILED로 마감해 주지만, task를 새로 추가하면
  **이 데코레이터를 반드시 붙여야 한다.** 안 붙이면 job이 RUNNING에 영원히 멈춘다.

### mock 모드의 한계

- `MEDIA_PROBE=mock`은 **실제 디코딩을 하지 않는다.** 파일 해시에서 metadata를
  만들어내므로 품질 검사 알고리즘 개발에는 쓸 수 없다.
- 합성 프레임이 좌우 대칭에 가까워 hypokinetic sector가 잘 잡히지 않는다.
  그래서 risk가 대체로 LOW로 나온다. INTERMEDIATE/HIGH 경로를 시연하려면
  `BE/app/services/frames.py:_mock_frames()`의 중격 비대칭(`hypo_strength`)을 키워야 한다.

### 기타

- `.gitignore`에서 venv 템플릿의 `[Bb]in`/`[Ll]ib`/`[Ss]cripts`/`[Ii]nclude`를
  제거했다. 이 패턴이 `BE/scripts/`를 통째로 무시하고 있었다.
  **다시 넣지 말 것.**
- `FE/.env`, `BE/.env`는 gitignore 대상이다. 로컬 모드 전환 시
  `*.env.firebase.backup`으로 백업해 두었다.
- 테스트는 `BE/conftest.py`가 환경을 고정해 로컬 `.env`와 무관하게 돈다.
  새 환경변수를 추가하면 여기도 확인할 것.

---

## 6. 권장 진행 순서

```
1. P0-3 Docker 빌드 검증          (반나절, 막힘 없음)
2. P0-1 Firebase 연결             (사람이 해야 함, 하루)
3. P1-4 VLM 비용 상한             (실제 VLM 붙이기 전 필수, 반나절)
4. P1-7 burn-in 마스킹            (실제 영상 쓰기 전 필수, 1~2일)
5. P0-2 NPU 연동                  (스펙 확보 후 1~2일)
6. P0-4 Cloudtype 배포            (하루)
7. P1-1 model_versions + 레지스트리 (2일)
8. P1-2 재분석, P1-3 Idempotency   (각 반나절)
9. P1-5 Admin 화면, P1-6 감사 로그  (2일)
10. 테스트 보강 + CI               (2일)
```

3번과 4번을 5번보다 앞에 둔 이유는 **되돌릴 수 없는 사고를 막기 위해서**다.
비용 상한 없이 실제 VLM을 붙이면 과금이 폭주할 수 있고,
마스킹 없이 실제 장비 영상을 쓰면 환자 정보가 외부로 나간다.

---

## 7. 참고 문서

| 문서 | 내용 |
|---|---|
| `echomi_service_spec/00_README.md` | 서비스 정의, 아키텍처 원칙 |
| `echomi_service_spec/02_FUNCTIONAL_SPEC.md` | 기능 ID별 상세 (QC-, SEG-, QNT-, INT-, RPT-) |
| `echomi_service_spec/04_API_SPEC.md` | 엔드포인트·에러 코드 |
| `echomi_service_spec/07_AI_PIPELINE_SPEC.md` | NPU 계약(가정), VLM 프롬프트·검증 |
| `echomi_service_spec/08_TEST_AND_ACCEPTANCE.md` | 인수 기준 AC-001~AC-014 |
| `echomi_service_spec/11_SECURITY_PRIVACY.md` | 전송 정책, Storage Rules, 감사 대상 |
| `echomi_service_spec/12_DEPLOYMENT.md` | Cloudtype·Firebase 배포 절차 |
| `LOCAL_DEV.md` | 로컬 목 모드 실행법 |
| `BE/README.md` | 백엔드 구조·환경변수 |
| `FE/README.md` | 프론트엔드 구조·환경변수 |
