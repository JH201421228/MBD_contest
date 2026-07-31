# 배포 및 환경

## 배포 토폴로지

```text
[Browser]
   ├── Firebase Hosting        : React SPA (FE/dist)
   ├── Firebase Auth           : Google 로그인
   └── Firebase Storage        : 영상 업로드 / artifact

[Cloudtype]
   ├── echomi-api              : FastAPI (uvicorn)
   ├── echomi-worker           : Celery worker
   ├── MariaDB                 : 애플리케이션 DB
   └── Redis                   : Celery broker / result backend

[자체 인프라]
   └── NPU 서버                : LV segmentation 추론 endpoint

[외부]
   └── VLM API                 : 해석·리포트 본문 생성
```

## Firebase

### 최초 설정
1. Firebase 프로젝트 생성 (EchoMI 전용, TinySteps 프로젝트 재사용 금지)
2. Authentication → Google 제공업체 활성화
3. 승인된 도메인에 Hosting 도메인과 `localhost` 추가
4. Storage 버킷 생성 후 `FE/storage.rules` 배포
5. 서비스 계정 키 발급 → Cloudtype 환경변수 `FIREBASE_CREDENTIALS_JSON`으로 주입

Storage는 요금제에 따라 Blaze(종량제) 전환이 필요할 수 있다. 2GB급 영상을 다루므로 저장·전송 비용을 사전에 확인한다.

### Hosting 배포
```bash
cd FE
firebase use --add          # EchoMI 프로젝트 선택
npm ci
npm run build
firebase deploy --only hosting
firebase deploy --only storage   # Storage Rules
```

`firebase.json`의 SPA rewrite(`** → /index.html`)가 있어야 새로고침 시 404가 나지 않는다.

### 수명주기 규칙
원본 영상 30일 자동 삭제를 버킷 수명주기 규칙으로 구성한다. 대상 경로는 `users/*/cases/*/original/`이다.

## Cloudtype

### 서비스 구성

| 서비스 | 빌드 루트 | 실행 커맨드 |
|---|---|---|
| echomi-api | `BE/` | `uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| echomi-worker | `BE/` | `celery -A app.worker worker -l INFO -Q metadata,quality,segmentation,vlm,report --concurrency=2` |

두 서비스는 같은 Dockerfile을 사용하고 커맨드만 다르다.

### Dockerfile 요건
- `ffmpeg` 설치 필수 (영상 decode·preview 생성). 기본 Python 빌드팩에는 포함되지 않으므로 Dockerfile로 배포한다.
- `mysqlclient` 빌드에 필요한 시스템 패키지 확인
- 비루트 사용자로 실행 권장

### 주의사항
- **파일시스템은 휘발성이다.** 중간 산출물은 컨테이너 임시 디렉터리에 두되, 영구 데이터는 반드시 Firebase Storage에 쓴다. 로그 파일도 재시작 시 소실되므로 stdout 로깅을 신뢰 원본으로 삼는다.
- **인스턴스 재시작 시 진행 중 job이 유실된다.** Celery `acks_late=True`와 `task_reject_on_worker_lost=True`를 설정해 재수행되도록 한다.
- **무료 플랜은 유휴 시 슬립될 수 있다.** 워커가 슬립되면 큐가 처리되지 않으므로 시연·운영 구간에서는 유료 플랜을 사용한다.
- HTTP 요청 타임아웃이 있으므로 영상 처리는 전부 비동기 job으로 돌린다. 동기 엔드포인트에서 추론을 기다리지 않는다.

### 배포 후 확인
1. `GET /health/live`, `/health/db`
2. `GET /health/npu`, `/health/vlm`
3. Firebase Hosting 도메인에서 로그인 → `POST /auth/login` 200
4. CORS: Hosting 도메인이 `CORS_ORIGINS`에 포함되어 있는지

## NPU 서버 연계

- endpoint와 인증 토큰은 `model_versions`(SEGMENTATION)와 환경변수로 나누어 관리한다. endpoint는 DB, 토큰은 환경변수다.
- Cloudtype에서 나가는 아웃바운드 IP가 고정되지 않을 수 있다. IP allowlist를 쓴다면 이 점을 먼저 확인하고, 불가하면 mTLS 또는 토큰 인증으로 대체한다.
- NPU 서버는 TLS로 노출한다. 사설 인증서를 쓴다면 CA 인증서를 컨테이너에 포함시킨다.
- 배포 전 `/health/npu`로 연결성을 확인하고, 실패 시 신규 job을 받지 않도록 한다.

## 환경변수

`.env.example` 참조. 구분은 다음과 같다.

| 그룹 | 주입 위치 | 비고 |
|---|---|---|
| `VITE_*` | FE 빌드 시점 | 번들에 포함됨. 비밀값 금지 |
| `DB_*`, `REDIS_URL` | Cloudtype | 애드온 연결 정보 |
| `FIREBASE_CREDENTIALS_JSON` | Cloudtype 시크릿 | 서비스 계정 JSON 문자열 |
| `NPU_*` | Cloudtype 시크릿 | endpoint 토큰 |
| `VLM_*` | Cloudtype 시크릿 | API key, 비용 상한 |
| `CORS_ORIGINS` | Cloudtype | Firebase Hosting 도메인 포함 |

## 로컬 개발

`docker-compose.example.yml`로 MariaDB·Redis만 띄우고 API·워커는 호스트에서 실행하는 방식을 권장한다. Firebase는 로컬에서도 실제 프로젝트를 사용하되, 개발용 프로젝트를 따로 두어 프로덕션 데이터와 섞이지 않게 한다.

```bash
docker compose -f echomi_service_spec/docker-compose.example.yml up -d mariadb redis

cd BE
pip install -r requirements.txt
uvicorn app.main:app --reload
celery -A app.worker worker -l INFO -Q metadata,quality,segmentation,vlm,report

cd FE
npm install
npm run dev
```

로컬 기본값은 `VLM_PROVIDER=mock`, `SEGMENTATION_PROVIDER=mock`이다. 실제 NPU·VLM 호출은 명시적으로 전환할 때만 발생한다.
