# EchoMI Assist

A4C 심장초음파 cine video를 분석하는 연구용 웹 서비스.

```text
영상 업로드 → 품질 검사 → LV 분할(NPU) → 정량 지표
→ 외부 VLM 해석(risk / 소견 / 근거) → PDF·HTML 리포트
```

> **본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없습니다.**

| 구성 | 스택 |
|---|---|
| Frontend (`FE/`) | React 19, Vite 7, React Router 7, TanStack Query, Zustand |
| Backend (`BE/`) | FastAPI, SQLAlchemy 2, Alembic, Celery |
| 인증·저장소 | Firebase Auth / Storage |
| DB·큐 | MariaDB, Redis |
| 추론 | 자체 NPU 서버(segmentation), 외부 VLM API(해석) |

---

## 빠른 시작 — 로컬 목 모드

**외부 서비스가 하나도 필요 없다.** Firebase 계정도, MariaDB도, Redis도, ffmpeg도,
NPU 서버도, VLM API 키도 없이 전체 파이프라인이 동작한다.

터미널 2개가 필요하다.

### 1. API 서버

```bash
cd BE

# 최초 1회
cp .env.local.example .env
pip install -r requirements.txt
python -m scripts.seed_mock --reset      # 목 데이터 8건 생성

# 실행
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- API 문서(Swagger): http://localhost:8000/docs
- 헬스체크: http://localhost:8000/health/live

> Windows PowerShell에서 `cp`가 없으면 `Copy-Item .env.local.example .env`

### 2. 프론트엔드

```bash
cd FE

# 최초 1회
cp .env.local.example .env
npm install

# 실행
npm run dev
```

터미널에 출력되는 주소로 접속한다. 보통 http://localhost:5173 이지만
포트가 이미 쓰이면 5174, 5175… 로 자동으로 옮겨간다.

```text
➜  Local:   http://localhost:5173/
```

백엔드 CORS는 localhost의 모든 포트를 허용하도록 되어 있어(`CORS_ORIGIN_REGEX`)
포트가 바뀌어도 그대로 동작한다.

### 3. 로그인

로그인 화면에서 **로컬 계정으로 로그인** 버튼만 누르면 된다.
비밀번호도, Google 계정도 필요 없다.

기본 계정은 `dev-researcher`(ADMIN)이며, 시드된 Case 8건이 모두 보인다.

---

## 무엇이 목(mock)으로 대체되는가

| 원래 필요한 것 | 로컬 대체 | 설정 |
|---|---|---|
| Firebase Auth | 고정 dev 사용자 | `AUTH_MODE=dev` |
| Firebase Storage | 로컬 파일시스템 | `STORAGE_BACKEND=local` |
| MariaDB | SQLite 파일 | `DATABASE_URL=sqlite:///./var/echomi.db` |
| Redis + Celery 워커 | task 인라인 실행 | `CELERY_TASK_ALWAYS_EAGER=true` |
| ffmpeg / ffprobe | 합성 metadata + PNG | `MEDIA_PROBE=mock` |
| NPU 서버 | `MockSegmentationProvider` | `SEGMENTATION_PROVIDER=mock` |
| 외부 VLM API | `MockVLMProvider` | `VLM_PROVIDER=mock` |

`MEDIA_PROBE=mock`이므로 **아무 `.mp4`/`.avi` 파일이나 올려도 된다.**
파일 해시에서 결정적으로 FPS·해상도·프레임 수를 만들어내며, 같은 파일은 항상 같은 값이 나온다.

자세한 내용은 [`LOCAL_DEV.md`](LOCAL_DEV.md).

---

## 한 바퀴 돌려보기

1. **Upload** — 아무 mp4나 올린다. 업로드 → 메타데이터 추출까지 자동 진행
2. **Quality** — 품질 검사 실행. 종합 점수·세부 지표·경고 확인
3. **Segmentation** — 분할 실행. area curve의 ED/ES 마커, EF-proxy, 6-sector 벽운동, overlay 이미지
4. **Interpretation** — 해석 실행. 외부 VLM 호출(로컬에서는 mock)
5. **Results** — Risk Level, VLM Confidence, AI 생성 소견
6. **Evidence** — 근거에 마우스를 올리면 참조된 지표·key frame이 하이라이트
7. **Report** — HTML 리포트 생성 및 미리보기

사이드바의 "분석 단계" 메뉴는 Case를 열어야 활성화된다.

---

## API를 직접 호출하기

로컬 모드에서는 `Bearer dev:<uid>` 형태로 사용자를 바꿀 수 있다.

```bash
# 관리자 — 전체 Case
curl -H "Authorization: Bearer dev:dev-researcher" http://localhost:8000/api/cases

# 다른 연구자 — 본인 Case만 (권한 분리 확인)
curl -H "Authorization: Bearer dev:dev-colleague" http://localhost:8000/api/cases

# 외부 의존성 상태
curl http://localhost:8000/health/npu
curl http://localhost:8000/health/vlm
```

---

## 테스트

```bash
cd BE && python -m pytest app/tests -q      # 48 passed
cd FE && npm run lint                       # 0 errors
cd FE && npm run build
```

백엔드 테스트는 `BE/conftest.py`가 환경을 고정하므로 로컬 `.env` 설정과 무관하게 동작한다.
CI에서도 외부 서비스 없이 그대로 돈다.

---

## 실서비스 설정으로 전환

로컬 모드로 바꿀 때 기존 설정을 `*.env.firebase.backup`으로 백업해 두었다.

```bash
cp BE/.env.firebase.backup BE/.env
cp FE/.env.firebase.backup FE/.env
```

실제 Firebase·MariaDB·Redis를 쓰려면 `BE/.env`를 이렇게 둔다.

```bash
APP_ENV=production
AUTH_MODE=firebase
STORAGE_BACKEND=firebase
MEDIA_PROBE=ffprobe
CELERY_TASK_ALWAYS_EAGER=false

DB_HOST=...
DB_PORT=3306
DB_NAME=echomi
DB_USER=...
DB_PASSWORD=...
DB_CHARSET=utf8mb4

REDIS_URL=redis://...
FIREBASE_CREDENTIALS_JSON={"type":"service_account",...}
FIREBASE_STORAGE_BUCKET=<project>.firebasestorage.app
CORS_ORIGINS=https://<project>.web.app
```

이때는 MariaDB·Redis가 필요하고, 마이그레이션과 워커를 따로 실행해야 한다.

```bash
# DB 스키마 적용
cd BE && alembic upgrade head

# API
uvicorn app.main:app --host 0.0.0.0 --port 8000

# 워커 (별도 프로세스)
celery -A app.worker worker -l INFO \
  -Q metadata,quality,segmentation,vlm,report --concurrency=2
```

MariaDB·Redis만 컨테이너로 띄우려면:

```bash
docker compose -f echomi_service_spec/docker-compose.example.yml up -d mariadb redis
```

> **안전장치**: `APP_ENV`가 `local`이 아닌데 `AUTH_MODE=dev`거나
> `STORAGE_BACKEND=local`이면 서버가 기동을 거부한다. 개발 모드가 실수로
> 배포되는 것을 막기 위한 것이다.

Firebase 프로젝트 연결과 Cloudtype 배포 절차는
[`echomi_service_spec/12_DEPLOYMENT.md`](echomi_service_spec/12_DEPLOYMENT.md) 참조.

---

## 문제 해결

**`Missing env: DB_HOST`**
`BE/.env`가 없다. `cp .env.local.example .env` 실행.

**`unable to open database file`**
SQLite 파일의 상위 디렉터리가 없다. `BE/var/`가 자동 생성되지만,
권한 문제라면 디렉터리를 직접 만든다.

**프론트에서 API 호출이 CORS로 막힘**
`BE/.env`에 `CORS_ORIGIN_REGEX=^http://(localhost|127\.0\.0\.1):\d+$`가 있는지 확인.

**포트 8000이 이미 사용 중**
```bash
# Windows
netstat -ano | findstr :8000
# macOS/Linux
lsof -i :8000
```

**Vite가 다른 포트로 뜸**
정상이다. 5173이 점유되면 자동으로 옮겨간다. 터미널에 찍힌 주소를 쓰면 된다.

**목 데이터를 초기화하고 싶음**
```bash
cd BE
python -m scripts.seed_mock --reset
```
저장 파일까지 완전히 지우려면 `BE/var/`를 삭제한 뒤 다시 실행한다.

---

## 문서

| 문서 | 내용 |
|---|---|
| [`HANDOFF.md`](HANDOFF.md) | **남은 작업 목록** — 작업 재개 시 먼저 읽을 것 |
| [`LOCAL_DEV.md`](LOCAL_DEV.md) | 로컬 목 모드 상세 |
| [`BE/README.md`](BE/README.md) | 백엔드 구조·환경변수 |
| [`FE/README.md`](FE/README.md) | 프론트엔드 구조·환경변수 |
| [`echomi_service_spec/`](echomi_service_spec/) | 개발 명세 12종 (PRD, 기능·화면·API·ERD·아키텍처·AI 파이프라인·테스트·배포) |

---

## 저장소 구조

```text
EchoMI/
├── BE/                    FastAPI + Celery
│   ├── app/
│   │   ├── api/v1/        엔드포인트
│   │   ├── core/          config, deps, enums, errors, firebase
│   │   ├── models/        SQLAlchemy 모델
│   │   ├── pipeline/      quality, masks, quantification, interpretation, report
│   │   ├── providers/     NPU·VLM 어댑터 (base / 실제 / mock)
│   │   ├── services/      storage, frames, video, job, case, health
│   │   └── tasks/         Celery task
│   ├── migrations/        Alembic
│   └── scripts/           seed_mock.py
├── FE/                    React SPA
│   └── src/
│       ├── api/           axios 클라이언트, 도메인별 API
│       ├── components/    Layout, StageNav, AreaCurve 등
│       ├── hooks/         useAuth, useCases, usePipeline
│       └── pages/         화면 단위 컴포넌트
└── echomi_service_spec/   개발 명세
```
