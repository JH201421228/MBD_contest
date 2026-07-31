# 폴더 구조

실제 저장소 구조를 기준으로 한다.

```text
EchoMI/
├── FE/                       # React SPA (Firebase Hosting 배포)
├── BE/                       # FastAPI + Celery (Cloudtype 배포)
├── prompts/                  # VLM 프롬프트 및 금지 표현 목록
├── echomi_service_spec/      # 개발 명세 문서
└── EchoMI_Assist_전체_개발_명세.md
```

FE와 BE는 각각 독립 배포 단위다. Cloudtype은 BE 디렉터리를 빌드 루트로 지정하고, Firebase Hosting은 `FE/dist`를 게시한다.

## Frontend
```text
FE/
├── src/
│   ├── api/              # axios 인스턴스, 도메인별 API 함수
│   ├── components/
│   │   ├── Layout/
│   │   ├── ProtectedRoute/
│   │   ├── LoadingSpinner/
│   │   ├── video/
│   │   ├── charts/
│   │   └── pipeline/
│   ├── features/
│   │   ├── cases/
│   │   ├── upload/
│   │   ├── quality/
│   │   ├── segmentation/
│   │   ├── interpretation/
│   │   ├── evidence/
│   │   ├── reports/
│   │   └── history/
│   ├── hooks/            # useAuth 등
│   ├── pages/            # 화면 단위 컴포넌트
│   ├── router/
│   ├── stores/           # Zustand
│   ├── styles/           # 디자인 토큰
│   ├── utils/            # getEnv 등
│   └── firebase.js       # Firebase 초기화 (Auth, Storage)
├── public/
├── firebase.json         # Hosting 설정 (SPA rewrite)
├── storage.rules         # Firebase Storage 보안 규칙
└── vite.config.js
```

## Backend
```text
BE/
├── app/
│   ├── api/v1/
│   │   ├── auth.py
│   │   ├── cases.py
│   │   ├── videos.py
│   │   ├── quality.py
│   │   ├── segmentations.py
│   │   ├── interpretations.py
│   │   ├── reports.py
│   │   ├── jobs.py
│   │   └── admin.py
│   ├── core/             # config, deps, firebase, logging
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── repositories/
│   ├── services/
│   │   └── storage.py    # Firebase Storage 경로 발급·검증·signed URL
│   ├── providers/
│   │   ├── segmentation/
│   │   │   ├── base.py   # SegmentationProvider Protocol
│   │   │   ├── npu_http.py
│   │   │   └── mock.py
│   │   └── vlm/
│   │       ├── base.py   # VLMProvider Protocol
│   │       ├── anthropic.py
│   │       └── mock.py
│   ├── pipeline/
│   │   ├── preprocessing/
│   │   ├── quality/
│   │   ├── segmentation/     # 후처리
│   │   ├── quantification/
│   │   ├── interpretation/   # payload 구성, 응답 검증
│   │   ├── report/
│   │   └── artifacts/
│   ├── tasks/            # Celery task 정의
│   ├── middleware/
│   ├── tests/
│   ├── worker.py         # Celery 앱
│   └── main.py
├── Dockerfile            # ffmpeg 포함
└── requirements.txt
```

API 서버와 워커는 같은 이미지를 공유하고 실행 커맨드만 다르게 한다. Cloudtype에서 서비스 2개(api, worker)로 배포한다.

## Prompts
```text
prompts/
├── echomi-a4c-v1.md
├── echomi-a4c-v2.md
├── echomi-a4c-v3.md
├── forbidden_phrases.ko.txt
└── golden_cases/
```

프롬프트는 코드와 함께 버전 관리하고, 변경 시 새 `prompt_version`으로 `model_versions`에 등록한다.

## 공유 enum

FE와 BE가 같은 문자열 값을 사용한다. BE는 Python Enum, FE는 상수 객체로 정의하고 값이 어긋나지 않도록 테스트로 고정한다.

- CaseStatus
- JobStatus / JobType / JobStep
- RiskLevel
- VlmConfidence
- FindingSeverity
- EvidenceSource
- ViewType
- ModelType
- UserRole
