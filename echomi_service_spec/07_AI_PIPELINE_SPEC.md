# AI 파이프라인 명세

## 목표

- 2D CNN: LV cavity/ROI mask
- 3D CNN: segmented clip 기반 MI-associated risk
- Grad-CAM: 모델 기여 영역 시각화

## 입력

Raw:
- A4C
- MP4/AVI
- 3~15초 권장
- FPS/해상도 가변

Normalized:
```text
[C,T,H,W] = [3,32,112,112]
float32
```

## Preprocess
1. decode
2. orientation
3. UI border 제거 optional
4. sector crop
5. resize/normalize
6. segmentation
7. temporal windows

## Segmentation

권장:
- U-Net 또는 공개 LV segmentation 모델 adapter
- per-frame inference
- temporal smoothing

후처리:
- threshold
- largest component
- hole fill
- close
- area/centroid 검사
- 실패 frame interpolation

실패:
- mask area <1% 또는 >70%
- confidence <0.5
- centroid jump
- 5 frame 연속 실패

산출:
- binary masks
- overlay
- segmented video
- confidence/consistency

## Classification

Baseline:
- 3D ResNet-18
- R(2+1)D-18

실험:
1. raw
2. ROI crop
3. masked LV
4. raw+mask channel

학습:
- BCEWithLogits
- weighted loss/sampler
- Kinetics pretrain 검토
- patient/video-level 5-fold

## Temporal Window
- 32 frames
- stride 16
- 짧으면 interpolation/padding
- 긴 영상은 sliding window

## Aggregation

MVP:
```text
p_video = mean(p_clip)
```

후보:
- top-k mean
- quality-weighted mean
- median
- max

## Calibration
- temperature scaling
- raw/calibrated 모두 저장
- UI는 calibrated

## Uncertainty
MVP:
```text
uncertainty = std(clip probabilities)
confidence = 1 - normalized_uncertainty
```

향후:
- MC Dropout
- ensemble

## Grad-CAM
1. highest-risk clip
2. temporal importance
3. key frame
4. target MI logit
5. 마지막 conv block
6. original/mask/heatmap/overlay 저장

Grad-CAM은 병변 mask가 아니다.

## Model Package
- model.pt
- config.json
- preprocessing.json
- thresholds.json
- metrics.json
- checksum
- git commit
- training data version

## 재현성
- seed
- PyTorch/CUDA
- model checksum
- split hash
- preprocessing version
- request parameters
