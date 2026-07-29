# 기능 명세서

## AUTH

### AUTH-001 로그인
- 입력: email, password
- 출력: access/refresh token, user profile
- 실패: 401 INVALID_CREDENTIALS

### AUTH-002 로그아웃
- refresh token 폐기
- client auth state 초기화

## CASE

### CASE-001 Case 생성
- 입력: title, view_type(A4C 기본), notes
- 출력: case_id, status=DRAFT

### CASE-002 Case 상세
- video, quality, segmentation, analysis, XAI, report를 통합 반환

### CASE-003 목록
- status, risk_level, view_type, 기간, 검색어, owner, page, sort 필터

### CASE-004 삭제
- soft delete
- object는 보존정책에 따라 비동기 삭제
- audit 기록

### CASE-005 재분석
- 기존 원본 video 재사용
- 새로운 analysis revision 생성
- 기존 결과 보존

## VIDEO

### VID-001 Presigned URL 발급
- filename, content_type, size_bytes 검증
- object_key는 서버가 생성

### VID-002 Upload Complete
- object 존재, 크기, checksum 확인
- metadata job enqueue

### VID-003 Metadata
- codec, format, duration, FPS, width, height, frame_count
- poster/preview 생성

## QUALITY CHECK

### QC-001 검사 항목
- file integrity
- decoding
- frame count
- FPS
- resolution
- brightness
- contrast
- blur
- motion coverage
- selected/detected view consistency
- ultrasound sector

### QC-002 Score

```text
integrity 20 + resolution 10 + frame 10
+ brightness 10 + contrast 10 + blur 10
+ motion 20 + view 10 = 100
```

- PASS: 70 이상, fatal issue 없음
- WARNING: 50~69
- FAIL: 50 미만 또는 fatal

Fatal:
- decode 실패
- 32 frame 미만
- width/height 112 미만
- non-ultrasound
- view 심각 불일치

## SEGMENTATION

### SEG-001 실행
1. decode
2. frame 처리
3. 2D mask inference
4. threshold
5. largest component
6. hole filling/morphology
7. temporal smoothing
8. overlay/segmented video 생성

### SEG-002 Quality
- mean confidence
- failed frame ratio
- temporal consistency
- mask coverage

판정:
- SUCCESS: failed ≤10%
- WARNING: 10~25%
- FAILED: >25%

### SEG-003 Fallback
- sector crop + LV 예상 ROI crop
- 결과에 `fallback_used=true`

## ANALYSIS

### ANA-001 Temporal Window
- clip_length 32
- stride 16
- resize 112×112
- short clip: interpolation/padding
- long video: sliding windows

### ANA-002 Clip Prediction
- start/end frame
- raw probability
- class
- processing time

### ANA-003 Aggregation
MVP: `mean(clip probabilities)`

대안: median, max, top-k mean, quality-weighted mean

### ANA-004 Calibration
- validation 기반 temperature scaling
- raw/calibrated probability 모두 저장
- UI는 calibrated 사용

### ANA-005 Risk Level
- model version별 low/high threshold 저장
- LOW / INTERMEDIATE / HIGH

### ANA-006 결과
- probability
- risk
- confidence/uncertainty
- clips
- highest-risk clip
- frames used
- model version

## XAI

### XAI-001 Key-frame
- 최고 risk clip 선택
- temporal activation이 큰 frame 선택

### XAI-002 Grad-CAM
- MI class
- target layer
- original/mask/heatmap/overlay 저장

### XAI-003 문구
“강조 영역은 모델 예측에 영향을 준 영역이며 병변 위치를 확정하지 않습니다.”

## REPORT

### RPT-001 내용
Case, video, quality, segmentation, risk, confidence, model version, Grad-CAM, limitation, disclaimer

### RPT-002 불변성
생성 당시 prediction snapshot을 저장하고 재분석 후에도 변경하지 않는다.

## HISTORY

- Case ID, 날짜, view, quality, risk, status, report
- 열기, report, 재분석, 삭제

## ADMIN

- model version 등록/활성화
- job retry/cancel
- audit log
