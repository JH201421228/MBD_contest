# EchoMI Assist PRD

## 1. 제품 개요

**EchoMI Assist**는 A4C 심장초음파 cine video에서 좌심실 영역을 자동 추출하고, 시간에 따른 LV motion pattern을 3D CNN으로 분석하여 MI-associated risk와 설명가능성 결과를 제공하는 연구용 웹 애플리케이션이다.

## 2. 해결하려는 문제

연구자가 심초음파 동영상을 분석하려면 video validation, frame 처리, segmentation, classification, XAI, 결과 정리를 별도로 수행해야 한다. 본 서비스는 이를 하나의 end-to-end workflow로 통합한다.

## 3. 목표 사용자

| 사용자 | 목적 |
|---|---|
| 연구자 | 분석 실행, 결과 비교, 리포트 다운로드 |
| AI 개발자 | 모델·전처리 검증 |
| 공모전 심사위원 | 전체 파이프라인 시연 확인 |
| 관리자 | 모델 버전, 실패 job, 시스템 상태 관리 |

## 4. 목표

- A4C 영상 업로드와 preview
- 자동 품질검사 및 분석 gate
- 2D CNN LV segmentation
- segmented LV video 생성
- 3D CNN MI risk inference
- Key-frame Grad-CAM
- 결과 대시보드
- PDF/HTML 리포트
- Case history
- 모델·전처리 버전 기록

## 5. 비목표

- 임상 진단
- probe guidance
- 실제 의료장비/PACS 연동
- 심근경색 병변의 확정 pixel mask
- 직접 식별 개인정보 저장
- A4C+A2C fusion(MVP 이후)
- 실시간 streaming inference

## 6. 사용자 시나리오

### 정상 흐름

1. 로그인
2. Case 생성
3. A4C video 업로드
4. metadata 추출
5. quality check
6. LV segmentation
7. temporal clips 생성
8. 3D CNN inference
9. Grad-CAM 생성
10. 결과 확인
11. PDF report 생성

### 품질 실패

- decode 실패, 32 frame 미만, 최소 해상도 미달, motion coverage 부족 시 분석을 차단한다.
- 실패 사유와 재업로드 가이드를 제공한다.

### Segmentation 실패

- mask 실패 frame 비율이 기준 이상이면 ROI fallback을 수행한다.
- fallback도 실패하면 분석을 중단하고 원인을 기록한다.

## 7. 역할

### RESEARCHER
- 본인 Case 생성·조회·재분석·삭제
- 결과 및 보고서 다운로드

### ADMIN
- 전체 Case 및 job 조회
- 실패 job retry
- model version 등록·활성화
- audit log 조회

## 8. Case 상태

```text
DRAFT
→ UPLOADED
→ QUALITY_CHECKING
→ QUALITY_FAILED | QUALITY_PASSED
→ SEGMENTING
→ SEGMENTATION_FAILED | SEGMENTED
→ ANALYZING
→ ANALYSIS_FAILED | ANALYZED
→ EXPLAINING
→ EXPLAINABILITY_FAILED | COMPLETED
→ REPORT_READY
```

## 9. 성공 지표

| 지표 | MVP 목표 |
|---|---:|
| 업로드 성공률 | 95% 이상 |
| 분석 완료율 | 90% 이상 |
| PDF 생성 성공률 | 95% 이상 |
| 데모 1건 전체 처리 | 120초 이내 |
| API 오류율 | 5% 미만 |

모델 지표는 영상 단위 AUROC, Sensitivity, Specificity, F1, Brier/ECE를 사용한다.

## 10. 릴리스

### MVP
A4C, quality, segmentation, 3D CNN, key-frame Grad-CAM, PDF, history

### V1.1
A2C, frame-wise Grad-CAM video, model registry UI, 관리자 retry

### V2
A4C+A2C multi-view, RWMA segment 정량화, DICOM 익명화, 외부검증
