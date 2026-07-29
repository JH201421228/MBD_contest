# 폴더 구조

```text
echomi-assist/
├── apps/
│   ├── web/
│   └── api/
├── services/
│   ├── ai-worker/
│   └── report-worker/
├── packages/
│   └── contracts/
├── infra/
├── docs/
└── docker-compose.yml
```

## Frontend
```text
apps/web/src/
├── api/
├── components/
│   ├── common/
│   ├── video/
│   ├── charts/
│   └── pipeline/
├── features/
│   ├── auth/
│   ├── cases/
│   ├── upload/
│   ├── quality/
│   ├── segmentation/
│   ├── analysis/
│   ├── explainability/
│   ├── reports/
│   └── history/
├── pages/
├── routes/
├── stores/
└── utils/
```

## Backend
```text
apps/api/app/
├── api/v1/endpoints/
├── core/
├── db/
├── models/
├── schemas/
├── repositories/
├── services/
├── tasks/
├── middleware/
└── main.py
```

## AI Worker
```text
services/ai-worker/app/
├── adapters/
├── preprocessing/
├── quality/
├── segmentation/
├── classification/
├── explainability/
├── artifacts/
└── tasks.py
```

공유 enum:
- CaseStatus
- JobStatus
- RiskLevel
- ViewType
