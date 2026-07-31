# 폴더 구조

```text
echomi-assist/
├── apps/
│   ├── web/
│   └── api/
├── services/
│   ├── ai-worker/
│   ├── vlm-worker/
│   └── report-worker/
├── packages/
│   └── contracts/
├── prompts/
├── infra/
├── docs/
└── docker-compose.yml
```

`ai-worker`는 GPU(segmentation·정량화), `vlm-worker`는 외부 API 호출, `report-worker`는 렌더링을 담당한다. 소규모 배포에서는 세 이미지를 하나로 합치고 queue만 분리해도 된다.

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
│   ├── interpretation/
│   ├── evidence/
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
├── quantification/
├── artifacts/
└── tasks.py
```

## VLM Worker
```text
services/vlm-worker/app/
├── providers/
│   ├── base.py          # VLMProvider Protocol
│   ├── anthropic.py
│   └── mock.py
├── prompts/             # prompts/ 심볼릭 참조
├── payload/             # 이미지 리사이즈·마스킹, metrics 직렬화
├── schema/              # 출력 JSON schema
├── validation/          # schema·reference·금지표현 검증
├── usage/               # token·비용 집계
└── tasks.py
```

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

공유 enum:
- CaseStatus
- JobStatus
- RiskLevel
- VlmConfidence
- FindingSeverity
- EvidenceSource
- ViewType
- ModelType
