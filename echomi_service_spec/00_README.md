# EchoMI Assist 개발 문서 패키지

## 서비스 정의

A4C 심장초음파 cine video를 입력받아 다음 흐름을 자동화하는 연구용 웹 서비스다.

```text
영상 업로드
→ 품질 검사
→ 2D CNN 기반 LV 분할/ROI 추출
→ segmented video 생성
→ 3D CNN 기반 MI-associated risk score
→ Key-frame Grad-CAM
→ PDF/HTML 결과 리포트
```

본 서비스는 **연구용 프로토타입**이며 임상 진단·치료 결정에 사용할 수 없다.

## MVP 고정 범위

- 입력: A4C MP4/AVI 1개
- 품질검사: codec, frame 수, FPS, 해상도, 밝기, contrast, blur, motion coverage
- 분할: LV cavity/ROI
- 분류: 32-frame clip 기반 3D ResNet-18 또는 R(2+1)D-18
- 출력: MI Risk Score, Risk Level, Confidence, LV overlay, Grad-CAM, PDF
- 사용자: RESEARCHER, ADMIN
- 기술: React/Vite/React Query/Axios/Zustand, FastAPI, MariaDB, Redis/Celery, PyTorch, MinIO/S3

## 문서 목록

1. PRD
2. 기능 명세서
3. 화면 정의서
4. API 명세서 + OpenAPI
5. ERD·데이터 사전 + MariaDB DDL
6. 시스템 아키텍처
7. AI 파이프라인 명세
8. 테스트·인수 기준
9. 백로그·로드맵
10. 폴더 구조
11. 보안·개인정보
12. 로컬 환경 예시

## MVP 완료 정의

```text
로그인
→ 새 분석 생성
→ A4C 업로드
→ Quality PASS
→ LV segmentation 완료
→ 3D CNN 추론 완료
→ Risk/Grad-CAM 확인
→ PDF 다운로드
→ History 재조회
```
