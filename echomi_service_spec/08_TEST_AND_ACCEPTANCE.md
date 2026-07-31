# 테스트 및 인수 기준

## 테스트
- Unit
- Integration
- API contract
- Worker
- Auth (Firebase ID Token 검증)
- NPU contract (mock provider)
- VLM contract (mock provider)
- E2E
- Performance
- Security

CI는 외부 의존성을 실제로 호출하지 않는다.
- Firebase Auth: `verify_id_token`을 스텁으로 대체하고, 의존성 오버라이드로 가짜 사용자를 주입한다.
- NPU 서버: `MockSegmentationProvider`가 고정 mask를 반환한다.
- 외부 VLM API: `MockVLMProvider`가 기록된 응답을 재생한다.

실제 호출은 별도 smoke 스위트에서 수동 실행한다.

## AC-001 정상 분석

```gherkin
Given Google 로그인한 연구자와 지원되는 A4C MP4가 있을 때
When Case를 생성하고 전체 분석을 실행하면
Then Quality는 PASS이고
And segmentation artifact가 생성되고
And LV 정량 지표와 ED/ES key frame이 산출되고
And VLM 해석의 risk_level이 LOW/INTERMEDIATE/HIGH 중 하나이며
And 모든 evidence.reference가 실제 지표 key 또는 key frame id와 일치하고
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
같은 key로 분석 요청 2회 시 resource 1개. interpretation의 경우 외부 VLM 호출도 1회만 발생해야 한다.

## AC-006 인증

```gherkin
Given 유효한 Firebase ID Token을 가진 신규 사용자가 있을 때
When POST /auth/login을 호출하면
Then 200과 함께 role=RESEARCHER, is_new_user=true가 반환되고
And 같은 토큰으로 다시 호출하면 is_new_user=false여야 한다.
```

추가 검증:
- 만료된 토큰 → 401 `TOKEN_EXPIRED`
- 위조·서명 불일치 토큰 → 401 `INVALID_ID_TOKEN`
- Authorization 헤더 없음 → 401
- 다른 사용자의 Case 접근 → 403
- RESEARCHER가 `/admin/*` 접근 → 403
- 본인 role 변경 시도 → 409 `CANNOT_CHANGE_OWN_ROLE`

## AC-007 NPU 부분 실패

```gherkin
Given mock provider가 19개 batch 중 1개에서 연속 timeout을 내도록 설정했을 때
When segmentation을 실행하면
Then 해당 batch의 frame은 실패 frame으로 표시되고
And 실패 frame 비율이 10% 이하이면 status는 SUCCEEDED이며
And npu_requests에 해당 batch의 시도 3건이 기록되어야 한다.
```

## AC-008 NPU 전면 장애

```gherkin
Given NPU health 체크가 실패 상태일 때
When segmentation 생성을 요청하면
Then 503 NPU_UNAVAILABLE이 반환되고
And job이 큐에 적재되지 않아야 한다.
```

배치 절반 이상이 실패하는 경우도 즉시 중단되어 Case가 `SEGMENTATION_FAILED`가 되어야 한다.

## AC-009 업로드 경로 권한

```gherkin
Given 사용자 A가 로그인했을 때
When 사용자 B의 uid 경로를 object_key로 하여 complete를 호출하면
Then 403 STORAGE_PATH_FORBIDDEN이 반환되어야 한다.
```

Storage Rules 단독 검증도 포함한다. 사용자 A의 토큰으로 `users/{B}/...` 경로에 직접 업로드를 시도하면 `storage/unauthorized`로 거부되어야 한다.

## AC-010 VLM 실패 처리

```gherkin
Given segmentation이 성공한 Case가 있을 때
When 외부 VLM API가 연속 3회 504를 반환하면
Then Case 상태는 INTERPRETATION_FAILED이고
And 정량 지표와 segmentation 결과는 조회 가능하며
And 리포트 생성 요청은 409 INTERPRETATION_REQUIRED를 반환하고
And vlm_requests에 3건의 시도가 기록되어야 한다.
```

## AC-011 VLM 출력 검증

```gherkin
Given mock provider가 schema를 위반한 응답을 1회 반환하도록 설정했을 때
When 해석을 실행하면
Then repair 요청이 1회 발생하고
And 두 번째 응답이 유효하면 status는 SUCCEEDED이며
And attempt_count는 2로 기록되어야 한다.
```

## AC-012 금지 표현 차단
- mock 응답에 “확진”, “진단됨” 등이 포함되면 repair 요청이 발생한다.
- repair 후에도 포함되면 `VLM_OUTPUT_FORBIDDEN_PHRASE`로 실패한다.
- 사용자 화면과 리포트에 금지 표현이 노출되지 않는다.

## AC-013 근거 부족
- `insufficient_evidence=true` 응답 시 Results에 risk level 대신 `판단 보류`가 표시된다.
- 리포트에도 동일하게 표기된다.

## AC-014 리포트 재생성
- 동일 interpretation으로 format/language만 변경해 재생성하면 VLM 호출이 0회여야 한다.
- 기존 리포트의 snapshot은 변경되지 않는다.

## API 테스트
- 모든 응답 request_id
- validation 422
- ownership
- enum
- pagination
- signed URL expiry
- NPU 실패 시 502/503/504 매핑
- VLM 실패 시 502/504 매핑
- `/interpretations/{id}/raw`는 ADMIN만 접근 가능
- `/admin/*` 전 경로에 role 검사

## Model 테스트

Seg 후처리:
- output mask shape
- empty mask
- NaN
- temporal metric

NPU contract:
- 요청 shape가 `input_spec`과 일치
- batch size가 `request_params.batch_size`를 넘지 않음
- 응답 batch 차원 불일치 시 `NPU_INVALID_RESPONSE`
- 응답에 NaN/Inf 포함 시 해당 batch 실패 처리
- 확률맵이 0~1 범위를 벗어나면 실패 처리
- timeout/5xx는 재시도, 401/400은 즉시 실패
- `model_revision`이 결과에 기록됨
- 인증 토큰이 요청 로그·에러 메시지에 노출되지 않음

Quantification:
- 합성 area curve로 ED/ES index 검출 정확도
- EF-proxy 계산식 검증
- cycle 미검출 시 `phase_detection_failed=true`와 등간격 key frame 대체
- sector 분할이 항상 6개이고 결측 없음

VLM contract:
- 요청 payload에 원본 영상이 포함되지 않음
- 이미지 장평 512px 이하, burn-in 마스킹 적용
- 사용자 notes가 지시문이 아닌 데이터 블록으로 감싸짐
- 응답 schema 검증기가 필수 필드 누락·enum 위반을 잡아냄
- reference 대조기가 존재하지 않는 key를 거부함
- 429/5xx는 재시도, 401/400은 즉시 실패
- token/비용 계산이 pricing 설정과 일치

## E2E 데이터
1. Normal A4C
2. MI A4C
3. low contrast
4. short video
5. corrupted
6. segmentation failure
7. phase detection failure (불규칙 area curve)
8. NPU 부분 batch 실패 (mock)
9. NPU 전면 장애 (mock)
10. VLM timeout (mock)
11. VLM schema 위반 (mock)

## 성능 기준

| 항목 | 기준 |
|---|---:|
| Case API p95 | 300ms |
| 조회 p95 | 500ms |
| Quality | 10초 |
| NPU batch 추론 p95 | 2초 |
| Segmentation + 정량화 | 40초 |
| VLM 해석 p95 | 25초 |
| E2E | 120초 |
| 동시 사용자 | 10 |
| 동시 segmentation job | 2 |
| 동시 VLM 호출 | 4 |

E2E 120초는 NPU·VLM 응답 시간에 크게 좌우된다. 성능 측정 시 두 원격 의존성의 지연을 별도 항목으로 분리해 기록한다.

## 보안
- Firebase ID Token 만료·위조 검증
- 다른 사용자 Case 접근 차단
- Storage Rules로 타인 경로 업로드 차단
- role 상승 시도 차단
- MIME spoof
- 대형 파일
- path traversal
- SQL injection
- XSS
- report escaping
- NPU API 토큰과 VLM API key가 응답·로그·프론트엔드 번들에 노출되지 않음
- Firebase 서비스 계정 JSON이 저장소·이미지에 포함되지 않음
- 영상 내 burn-in 텍스트를 통한 prompt injection 시도가 지시문으로 실행되지 않음
- VLM 생성 텍스트를 리포트에 삽입할 때 HTML escape 적용

## 배포 승인
- P0/P1 0건
- E2E 성공
- quality gate
- 활성 SEGMENTATION model version(NPU endpoint) 등록 및 health 통과
- 활성 VLM model/prompt version 등록 및 golden case 회귀 통과
- report disclaimer
- VLM 비용 상한 설정 확인
- Firebase Storage Rules 배포 및 규칙 테스트 통과
- Cloudtype 환경변수(시크릿 포함) 주입 확인
- Firebase Hosting 도메인이 백엔드 `CORS_ORIGINS`에 등록됨
