# 테스트 및 인수 기준

## 테스트
- Unit
- Integration
- API contract
- Worker
- Model
- E2E
- Performance
- Security

## AC-001 정상 분석

```gherkin
Given 로그인한 연구자와 지원되는 A4C MP4가 있을 때
When Case를 생성하고 전체 분석을 실행하면
Then Quality는 PASS이고
And segmentation artifact가 생성되고
And MI Risk Score는 0~1이며
And Grad-CAM이 생성되고
And PDF를 다운로드할 수 있어야 한다.
```

## AC-002 잘못된 파일
- FE/BE 모두 거부
- 지원 형식 안내

## AC-003 Quality Fail
- 32 frame 미만이면 FAIL
- Segmentation 버튼 비활성화

## AC-004 Fallback
- failed frame ratio >25%
- fallback 활성 시 ROI fallback
- `fallback_used=true`

## AC-005 Idempotency
같은 key로 분석 요청 2회 시 resource 1개.

## API 테스트
- 모든 응답 request_id
- validation 422
- ownership
- enum
- pagination
- presigned expiry

## Model 테스트

Seg:
- output mask shape
- empty mask
- NaN
- temporal metric

Cls:
- `[B,3,32,112,112]`
- output `[B,1]`
- probability
- checksum

Grad-CAM:
- layer 존재
- 0~1
- frame 크기
- NaN 없음

## E2E 데이터
1. Normal A4C
2. MI A4C
3. low contrast
4. short video
5. corrupted
6. segmentation failure

## 성능 기준

| 항목 | 기준 |
|---|---:|
| Case API p95 | 300ms |
| 조회 p95 | 500ms |
| Quality | 10초 |
| E2E | 120초 |
| 동시 사용자 | 10 |
| GPU job | 1~2 |

## 보안
- JWT expiry
- 다른 사용자 Case
- MIME spoof
- 대형 파일
- path traversal
- SQL injection
- XSS
- report escaping

## 배포 승인
- P0/P1 0건
- E2E 성공
- quality gate
- model version
- report disclaimer
