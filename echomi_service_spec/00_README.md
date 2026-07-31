# EchoMI Assist 개발 문서 패키지

## 서비스 정의

A4C 심장초음파 cine video를 입력받아 다음 흐름을 자동화하는 연구용 웹 서비스다.

```text
영상 업로드
→ 품질 검사
→ NPU 서버 원격 추론 기반 LV 분할/ROI 추출
→ segmented video + key frame 생성
→ LV 정량 지표 산출
→ 외부 VLM API 해석 (risk level + 소견 + 근거)
→ PDF/HTML 결과 리포트
```

본 서비스는 **연구용 프로토타입**이며 임상 진단·치료 결정에 사용할 수 없다.

## 아키텍처 원칙

- **자체 학습 모델은 2D LV segmentation 하나로 제한한다.** 3D CNN 기반 분류기는 사용하지 않는다.
- **무거운 추론은 전부 애플리케이션 서버 밖에 둔다.** segmentation은 자체 NPU 서버, 위험도 판단·소견 서술은 외부 VLM API가 담당한다. Cloudtype에서 도는 API·워커는 오케스트레이션과 경량 후처리만 수행한다.
- **원격 추론 대상은 모두 교체 가능한 어댑터 뒤에 둔다.** 애플리케이션은 `SegmentationProvider`, `VLMProvider` 인터페이스에만 의존한다.
- **PDF/HTML 렌더링은 결정적(deterministic) 로컬 처리다.** VLM 호출은 해석 단계에서 1회만 수행하고, 리포트는 저장된 해석 결과를 렌더링한다.
- **인증은 Firebase Auth에 위임한다.** 자체 비밀번호를 저장하지 않는다.

## 배포 대상

| 구성요소 | 배치 |
|---|---|
| React SPA | Firebase Hosting |
| 인증 | Firebase Auth (Google 로그인) |
| 영상·artifact 저장 | Firebase Storage (GCS) |
| FastAPI + Celery 워커 | Cloudtype |
| MariaDB / Redis | Cloudtype |
| LV segmentation 추론 | 자체 NPU 서버 (원격 HTTP) |
| 해석·리포트 본문 생성 | 외부 VLM API |

## MVP 고정 범위

- 입력: A4C MP4/AVI 1개
- 인증: Firebase Auth Google 로그인, 백엔드에서 ID Token 검증
- 품질검사: codec, frame 수, FPS, 해상도, 밝기, contrast, blur, motion coverage
- 분할: LV cavity/ROI (NPU 서버 원격 추론)
- 정량화: LV area curve, EF-proxy, regional wall motion index, key frame(ED/ES) 선정
- 해석: 외부 VLM API (provider-agnostic 어댑터)
- 출력: Risk Level, VLM Confidence, 소견/근거, LV overlay, Key Frame, PDF
- 사용자: RESEARCHER, ADMIN
- 기술: React/Vite/React Query/Axios/Zustand, FastAPI, MariaDB, Redis/Celery, Firebase(Auth/Hosting/Storage), Cloudtype, NPU 추론 서버, 외부 VLM API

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
12. 배포·환경

## MVP 완료 정의

```text
Google 로그인
→ 새 분석 생성
→ A4C 업로드 (Firebase Storage)
→ Quality PASS
→ NPU segmentation 완료
→ LV 정량 지표 산출
→ VLM 해석 완료
→ Risk/소견/근거 확인
→ PDF 다운로드
→ History 재조회
```
