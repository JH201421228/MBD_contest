# EchoMI Assist — API / Worker (BE)

A4C 심장초음파 분석 연구용 프로토타입의 FastAPI 백엔드다.

> 본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없다.

## 스택

- FastAPI + uvicorn
- SQLAlchemy 2 + Alembic + MariaDB
- Celery + Redis
- Firebase Admin SDK (ID Token 검증, Storage)
- 원격 추론 어댑터: 자체 NPU 서버(segmentation), 외부 VLM API(해석)

애플리케이션 서버는 GPU 추론을 하지 않는다. 무거운 추론은 전부 원격이며,
여기서는 오케스트레이션과 경량 후처리만 수행한다.

## 실행

```bash
pip install -r requirements.txt

# MariaDB / Redis는 컨테이너로 띄우는 것을 권장한다.
docker compose -f ../echomi_service_spec/docker-compose.example.yml up -d mariadb redis

alembic upgrade head
uvicorn app.main:app --reload

# 워커 (별도 터미널)
celery -A app.worker worker -l INFO -Q metadata,quality,segmentation,vlm,report --concurrency=2
```

테스트:

```bash
python -m pytest app/tests -q
```

CI는 외부 의존성을 호출하지 않는다. Firebase 검증은 의존성 오버라이드로,
NPU·VLM은 mock provider로 대체된다.

## 환경변수

`../echomi_service_spec/.env.example` 참조. 필수 항목:

| 변수 | 비고 |
|---|---|
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_CHARSET` | MariaDB |
| `REDIS_URL` | Celery broker/backend |
| `FIREBASE_CREDENTIALS_PATH` 또는 `FIREBASE_CREDENTIALS_JSON` | 서비스 계정. Cloudtype에서는 JSON 문자열 |
| `FIREBASE_STORAGE_BUCKET` | 영상·artifact 버킷 |
| `CORS_ORIGINS` | Firebase Hosting 도메인 포함 (콤마 구분) |

`SEGMENTATION_PROVIDER`와 `VLM_PROVIDER`의 기본값은 `mock`이다.
실제 NPU·VLM 호출은 각각 `npu_http`, `anthropic`으로 명시 전환할 때만 발생한다.

## 구조

```text
app/
├── api/v1/          # 엔드포인트 (auth, cases, videos, jobs, admin)
├── core/            # config, deps, enums, errors, firebase, logging
├── db/
├── models/          # User, Case, Video, Job, AuditLog
├── schemas/         # Pydantic
├── services/        # case, job, user, storage, video(ffprobe), health
├── providers/       # 원격 추론 어댑터
│   ├── segmentation/  # base(Protocol) / npu_http / mock
│   └── vlm/           # base(Protocol) / anthropic / mock
├── tasks/           # Celery task
├── tests/
├── worker.py        # Celery 앱
└── main.py
```

## 저장소 경로 규칙

```text
users/{uid}/cases/{case_id}/original/{uuid}.{ext}
```

경로 선두에 uid를 두는 이유는 Firebase Storage Rules가 애플리케이션 DB를
조회할 수 없어 `request.auth.uid` 비교로만 소유권을 판정할 수 있기 때문이다.
서버는 여기에 더해 DB의 Case 소유권을 이중으로 검사한다.

## 배포

Cloudtype에 API와 워커 두 서비스로 배포하며 같은 Dockerfile을 공유한다.
자세한 절차는 `../echomi_service_spec/12_DEPLOYMENT.md` 참조.
