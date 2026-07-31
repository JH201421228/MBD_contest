# AI 파이프라인 명세

## 목표

- 2D CNN: LV cavity/ROI mask (유일한 자체 학습 모델)
- 정량화: LV area curve, ED/ES, EF-proxy, sector wall motion, key frame 선정
- 외부 VLM API: risk level 판단 + 소견·근거 서술

3D CNN 분류기와 Grad-CAM은 사용하지 않는다. 설명가능성은 정량 지표와 VLM이 제시한 근거(evidence)를 key frame·지표에 연결하는 방식으로 제공한다.

## 입력

Raw:
- A4C
- MP4/AVI
- 3~15초 권장
- FPS/해상도 가변

Segmentation normalized:
```text
[C,H,W] = [3,256,256]
float32, per-frame
```

## Preprocess
1. decode
2. orientation
3. UI border 제거 optional
4. sector crop
5. resize/normalize
6. segmentation
7. 정량화 및 key frame 선정

temporal window(clip) 생성 단계는 제거되었다. 시간 정보는 clip tensor가 아니라 mask 시계열 지표로 다룬다.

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

## Quantification

### Area curve
- frame별 mask 면적(px, sector 면적 대비 정규화)
- window 5 이동평균 smoothing

### Cardiac phase
- smoothing된 curve의 극대점 = ED, 극소점 = ES
- peak prominence 기준으로 노이즈 극점 제거
- 첫 완전 cycle을 대표 cycle로 사용
- 산출: `ed_frame_index`, `es_frame_index`, `cycle_count`, `heart_rate_bpm`

### EF-proxy
```text
ef_proxy = (area_ED - area_ES) / area_ED × 100
```
단일 평면 면적 기반 근사값이며 임상 EF가 아니다. 모든 표기에 `EF-proxy (area-based)`를 병기한다.

### Regional wall motion
- mask centroid 기준 극좌표로 경계를 샘플링
- 6 sector(basal/mid/apical × septal/lateral)로 분할
- sector별 fractional shortening = (r_ED − r_ES) / r_ED
- 전체 sector 평균 대비 40% 이상 낮은 sector를 `hypokinetic_candidate=true`

### Key frame
- 필수: ED, ES
- 선택: hypokinetic_candidate가 가장 두드러진 frame 최대 2장
- 총 2~4장, 각각 원본 frame과 LV overlay frame을 쌍으로 저장

### 실패 처리
- 유효 cycle 미검출 시 `phase_detection_failed=true`, key frame은 등간격 4장으로 대체
- EF-proxy와 sector 지표는 null로 두고 VLM 입력에서 제외한다.

## VLM Interpretation

### Provider 어댑터

```python
class VLMProvider(Protocol):
    def interpret(self, request: InterpretationRequest) -> VLMResponse:
        ...
```

- 애플리케이션 코드는 provider SDK를 직접 참조하지 않는다.
- provider/model/prompt_version은 `model_versions`(model_type=VLM)에서 활성 레코드로 결정한다.
- 기본 파라미터: `temperature=0`, `max_output_tokens=1500`, `timeout=60s`, JSON schema 강제 출력.

### 요청 구성

| 블록 | 내용 |
|---|---|
| system | 역할, 진단 금지, 근거 필수, 불확실 시 `insufficient_evidence`, 출력 schema |
| images | key frame 2~4쌍(원본 + overlay), 각 이미지에 `kf_ed`/`kf_es` 등 id 라벨 부여 |
| metrics | LV 정량 지표 JSON |
| quality | quality score/decision/warning, segmentation confidence·failed ratio·fallback |
| context | view_type, FPS, frame_count, 사용자 notes(데이터 블록으로 격리) |

이미지는 장평 512px 이하로 리사이즈하고 burn-in 텍스트 영역을 마스킹한 뒤 전송한다. 원본 영상 전체는 전송하지 않는다.

### 출력 schema

```json
{
  "risk_level": "LOW | INTERMEDIATE | HIGH",
  "confidence": "LOW | MEDIUM | HIGH",
  "summary": "string",
  "findings": [
    {"region": "string", "observation": "string", "severity": "NORMAL | BORDERLINE | ABNORMAL"}
  ],
  "evidence": [
    {"claim": "string", "source": "METRIC | KEY_FRAME", "reference": "string"}
  ],
  "limitations": ["string"],
  "insufficient_evidence": false
}
```

### 검증 파이프라인
1. JSON schema 검증
2. `evidence[].reference` ↔ 입력 지표 key/key frame id 대조
3. 금지 표현 필터
4. risk_level vs 정량 지표 정합성 확인 → 불일치 시 `metric_mismatch=true` 기록(차단하지 않음)

1~3 실패 시 위반 항목을 명시한 repair 요청 1회. 재실패 시 `INTERPRETATION_FAILED`.

### 재시도
- 429/5xx/네트워크/timeout: 최대 3회, 지수 backoff(2s, 4s, 8s) + jitter
- 400/401/403: 즉시 실패
- 모든 시도를 `vlm_requests`에 기록

### 비용·사용량
- 요청마다 input/output token과 추정 비용을 계산해 저장한다.
- 단가는 `model_versions.pricing`에서 읽는다.
- 일/월 상한 초과 시 신규 호출을 차단한다.

## Model Package

### Segmentation
- model.pt
- config.json
- preprocessing.json
- metrics.json
- checksum
- git commit
- training data version

### VLM
학습 artifact가 없다. 대신 다음을 버전 관리한다.
- provider, model id
- prompt template (`prompts/echomi-a4c-v3.md`), prompt_version
- output JSON schema
- request params(temperature, max tokens, timeout)
- 금지 표현 목록 버전
- 골든 케이스 회귀 결과

프롬프트 파일은 저장소에서 버전 관리하고, 변경 시 prompt_version을 올린 새 `model_versions` 레코드로 등록한다.

## 재현성
- seed (segmentation 및 전처리)
- PyTorch/CUDA
- segmentation model checksum
- preprocessing version
- VLM provider/model/prompt_version
- request params 및 temperature=0
- 요청 payload와 원문 응답 보관

VLM은 temperature=0에서도 완전한 결정성을 보장하지 않는다. 동일 입력의 재현성은 저장된 원문 응답으로 확보하며, 리포트는 저장된 해석을 렌더링하므로 항상 동일하다.
