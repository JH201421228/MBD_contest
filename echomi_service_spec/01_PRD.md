# EchoMI Assist PRD

## 1. 제품 개요

**EchoMI Assist**는 A4C 심장초음파 cine video에서 좌심실 영역을 자동 추출하고, LV 형태·운동 정량 지표와 key frame을 외부 VLM(Vision-Language Model) API에 전달하여 MI-associated risk 판단과 근거가 포함된 서술형 리포트를 제공하는 연구용 웹 애플리케이션이다.

## 2. 해결하려는 문제

연구자가 심초음파 동영상을 분석하려면 video validation, frame 처리, segmentation, 정량화, 소견 작성, 결과 정리를 별도로 수행해야 한다. 본 서비스는 이를 하나의 end-to-end workflow로 통합한다. 위험도 판단과 서술은 자체 학습 분류 모델 대신 외부 VLM API를 사용하여, 대규모 라벨 데이터 확보 없이도 근거가 붙은 결과를 제공한다.

## 2.1 인프라 전제

애플리케이션은 GPU를 직접 보유하지 않는다. 사용 가능한 외부 자원은 세 가지다.

| 자원 | 용도 |
|---|---|
| 자체 NPU 서버 | LV segmentation 추론 (원격 HTTP 호출) |
| Cloudtype | FastAPI, Celery 워커, MariaDB, Redis |
| Firebase | Auth(Google 로그인), Hosting(SPA), Storage(영상·artifact) |

이 전제가 인증 방식(자체 JWT 발급 대신 Firebase ID Token 검증), 저장소 설계(Firebase Storage 경로 규칙), 워커 구성(GPU 큐 없음)을 결정한다.

## 3. 목표 사용자

| 사용자 | 목적 |
|---|---|
| 연구자 | 분석 실행, 결과 비교, 리포트 다운로드 |
| AI 개발자 | segmentation·전처리 검증, VLM 프롬프트 튜닝 |
| 공모전 심사위원 | 전체 파이프라인 시연 확인 |
| 관리자 | 모델·프롬프트 버전, 실패 job, NPU·VLM 가용성과 사용량·비용, 시스템 상태 관리 |

## 4. 목표

- Google 계정 로그인 (Firebase Auth)
- A4C 영상 업로드와 preview (Firebase Storage)
- 자동 품질검사 및 분석 gate
- NPU 서버 원격 추론 기반 LV segmentation
- segmented LV video 생성
- LV 정량 지표 산출(area curve, EF-proxy, regional wall motion index)
- ED/ES key frame 자동 선정
- 외부 VLM API 기반 risk level·소견·근거 생성
- 결과 대시보드
- PDF/HTML 리포트
- Case history
- segmentation 모델·전처리·VLM provider/프롬프트 버전 기록

## 5. 비목표

- 임상 진단
- probe guidance
- 실제 의료장비/PACS 연동
- 심근경색 병변의 확정 pixel mask
- 직접 식별 개인정보 저장
- 자체 학습 3D CNN 분류기 개발
- VLM 자체 학습·파인튜닝
- 자체 비밀번호 인증(Firebase Auth에 위임)
- 애플리케이션 서버에서의 GPU 추론
- A4C+A2C fusion(MVP 이후)
- 실시간 streaming inference

## 6. 사용자 시나리오

### 정상 흐름

1. Google 계정으로 로그인 (Firebase Auth)
2. Case 생성
3. A4C video 업로드 (Firebase Storage 재개 가능 업로드)
4. metadata 추출
5. quality check
6. NPU 서버 호출로 LV segmentation
7. LV 정량 지표 산출 및 ED/ES key frame 선정
8. 외부 VLM API 호출(key frame 이미지 + 정량 지표 + 품질 요약)
9. 구조화된 해석 결과 수신·검증
10. 결과 확인
11. PDF report 생성

### 품질 실패

- decode 실패, 32 frame 미만, 최소 해상도 미달, motion coverage 부족 시 분석을 차단한다.
- 실패 사유와 재업로드 가이드를 제공한다.

### Segmentation 실패

- mask 실패 frame 비율이 기준 이상이면 ROI fallback을 수행한다.
- fallback도 실패하면 분석을 중단하고 원인을 기록한다.

### NPU 서버 장애

- NPU 서버 timeout, 연결 실패, 5xx는 지수 backoff로 재시도한다.
- 재시도 소진 시 Case를 `SEGMENTATION_FAILED`로 두고, 업로드·품질검사 결과는 보존한다.
- 관리자는 NPU 서버 복구 후 해당 job을 retry할 수 있다.
- NPU 서버가 `/health/npu`에서 비정상이면 신규 segmentation 요청을 503으로 차단하고 대기열에 쌓지 않는다.

### VLM 해석 실패

- provider timeout, 429, 5xx는 지수 backoff로 재시도한다.
- 응답이 JSON schema 검증 또는 금지 표현 검사에 실패하면 1회 repair 요청을 보낸다.
- 최종 실패 시 Case를 `INTERPRETATION_FAILED`로 두고 정량 지표까지만 제공한다. 해석 없이 리포트를 생성할 수 없다.

## 7. 역할

역할은 Firebase Auth 사용자에 대응하는 애플리케이션 DB의 `users.role`로 관리한다. 신규 가입자는 `RESEARCHER`이며, `ADMIN` 승격은 관리자만 수행한다.

### RESEARCHER
- 본인 Case 생성·조회·재분석·삭제
- 결과 및 보고서 다운로드

### ADMIN
- 전체 Case 및 job 조회
- 실패 job retry
- segmentation model version(NPU endpoint 포함) 등록·활성화
- VLM provider/model/prompt 버전 등록·활성화
- NPU·VLM 가용성, 사용량·비용·실패율 조회
- 사용자 역할 변경
- audit log 조회

## 8. Case 상태

```text
DRAFT
→ UPLOADED
→ QUALITY_CHECKING
→ QUALITY_FAILED | QUALITY_PASSED
→ SEGMENTING
→ SEGMENTATION_FAILED | SEGMENTED
→ INTERPRETING
→ INTERPRETATION_FAILED | INTERPRETED
→ REPORTING
→ REPORT_FAILED | REPORT_READY
```

## 9. 성공 지표

| 지표 | MVP 목표 |
|---|---:|
| 업로드 성공률 | 95% 이상 |
| 분석 완료율 | 90% 이상 |
| NPU 추론 성공률 | 98% 이상 |
| VLM 호출 성공률 | 97% 이상 |
| VLM 응답 schema 준수율 | 99% 이상 |
| PDF 생성 성공률 | 95% 이상 |
| 데모 1건 전체 처리 | 120초 이내 |
| API 오류율 | 5% 미만 |

Segmentation 지표는 Dice, IoU, failed frame ratio, temporal consistency를 사용한다.

해석 지표는 전문가 라벨 대비 risk level 일치율(Cohen's kappa), 근거 문장과 정량 지표의 정합성, 금지 표현 발생률(0 목표)을 사용한다.

## 10. 릴리스

### MVP
Firebase Auth, A4C, quality, NPU segmentation, LV 정량화, VLM 해석, PDF, history, Cloudtype·Firebase Hosting 배포

### V1.1
A2C, VLM provider 다중화·failover, NPU 서버 다중화, 프롬프트 A/B, model·prompt registry UI, 관리자 retry, 비용 대시보드

### V2
A4C+A2C multi-view, RWMA segment 정량화 고도화, DICOM 익명화, 전문가 라벨 기반 외부검증
