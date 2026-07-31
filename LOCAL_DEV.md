# 로컬에서 목 데이터로 돌려보기

외부 서비스가 **하나도 필요 없다.** Firebase 프로젝트, MariaDB, Redis, ffmpeg,
NPU 서버, VLM API 모두 없이 전체 흐름이 동작한다.

| 원래 필요한 것 | 로컬 대체 |
|---|---|
| Firebase Auth | 고정 dev 사용자 (`AUTH_MODE=dev`) |
| Firebase Storage | 로컬 파일시스템 (`STORAGE_BACKEND=local`) |
| MariaDB | SQLite 파일 (`DATABASE_URL=sqlite:///./var/echomi.db`) |
| Redis + Celery 워커 | task 인라인 실행 (`CELERY_TASK_ALWAYS_EAGER=true`) |
| ffmpeg / ffprobe | 결정적 합성 metadata + PNG poster (`MEDIA_PROBE=mock`) |
| NPU 서버 | `MockSegmentationProvider` |
| 외부 VLM API | `MockVLMProvider` |

## 실행

```bash
# 1. 백엔드
cd BE
cp .env.local.example .env
pip install -r requirements.txt
python -m scripts.seed_mock --reset      # 목 데이터 생성
uvicorn app.main:app --reload            # http://localhost:8000

# 2. 프론트엔드 (다른 터미널)
cd FE
cp .env.local.example .env
npm install
npm run dev                              # http://localhost:5173
```

브라우저에서 열고 **로컬 계정으로 로그인** 버튼을 누르면 된다. 비밀번호도, Google 계정도 필요 없다.

> Vite는 5173이 이미 쓰이고 있으면 5174, 5175...로 옮겨간다.
> 백엔드 CORS는 `CORS_ORIGIN_REGEX`로 localhost의 모든 포트를 허용하므로 그대로 두면 된다.
> 터미널에 찍힌 실제 주소를 확인하고 접속하자.

## 생성되는 목 데이터

`scripts/seed_mock.py`가 사용자 2명과 Case 8건을 만든다.

| Case | 상태 | 용도 |
|---|---|---|
| A4C Demo 001 | REPORT_READY | 완료 상태 |
| A4C Demo 002 | INTERPRETED | VLM 해석 완료 |
| A4C Demo 003 | SEGMENTED | 분할 완료 |
| A4C Demo 004 | QUALITY_PASSED | 품질 통과 |
| A4C Demo 005 | QUALITY_FAILED | 실패 job 표시 확인 |
| A4C Demo 006 | UPLOADED | 진행 중 job 확인 |
| A4C Demo 007 | DRAFT | 영상 없는 Case |
| 다른 사용자의 Case | SEGMENTED | **권한 분리 확인용** |

기본 dev 사용자(`dev-researcher`)는 `DEV_USER_ROLE=ADMIN`이라 마지막 Case까지 8건이 모두 보인다.
`RESEARCHER` 동작을 보려면 `.env`에서 `DEV_USER_ROLE=RESEARCHER`로 바꾸고 DB를 리셋한다.

## 다른 사용자로 확인하기

API를 직접 호출할 때 `Bearer dev:<uid>` 형태로 사용자를 바꿀 수 있다.

```bash
# 연구자(다른 사용자) — 본인 Case 1건만 보여야 한다
curl -H "Authorization: Bearer dev:dev-colleague" http://localhost:8000/api/cases

# 관리자 — 전체가 보인다
curl -H "Authorization: Bearer dev:dev-researcher" http://localhost:8000/api/cases
```

## 업로드 흐름

로컬에서도 프로덕션과 같은 3단계를 그대로 탄다.

1. `POST /api/cases/{id}/videos/upload-path` — 서버가 `users/{uid}/cases/{case_id}/...` 경로 발급
2. 파일 업로드 — 프로덕션은 Firebase SDK 재개 가능 업로드, 로컬은 `PUT /api/dev/storage/{key}`
3. `POST /api/cases/{id}/videos/complete` — 경로 소유권·크기·MIME 재검증 후 metadata job 실행

`MEDIA_PROBE=mock`이라 실제 영상이 아니어도 된다. 아무 `.mp4`/`.avi` 파일이나 올리면
파일 해시에서 결정적으로 FPS·해상도·프레임 수를 만들어낸다. 같은 파일은 항상 같은 값이 나온다.

**실제 디코딩을 하지 않으므로 품질 검사 단계 개발에는 쓸 수 없다.** 그 단계부터는 ffmpeg가 필요하다.

## 저장 위치

```text
BE/var/echomi.db          SQLite DB
BE/var/storage/           업로드된 파일과 poster
```

초기화하려면 `BE/var/`를 지우고 `python -m scripts.seed_mock --reset`을 다시 실행한다.

## 프로덕션 설정으로 되돌리기

```bash
cp BE/.env.firebase.backup BE/.env      # 로컬 모드 전환 시 자동 백업된 파일
cp FE/.env.firebase.backup FE/.env
```

`APP_ENV`가 `local`이 아니면 `AUTH_MODE=dev`와 `STORAGE_BACKEND=local`은
**기동 자체가 거부된다.** 개발 모드가 실수로 배포되는 것을 막기 위한 장치다.

## 테스트

테스트는 로컬 `.env`와 무관하게 항상 같은 조건에서 돈다(`BE/conftest.py`가 환경을 고정).

```bash
cd BE
python -m pytest app/tests -q     # 48 passed
```
