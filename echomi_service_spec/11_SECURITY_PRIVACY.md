# 보안·개인정보·제품 안전

## 고정 문구
“본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없습니다.”

권장 용어:
- MI-associated risk
- model-predicted risk
- suspicious motion pattern
- model attention

금지:
- 확진
- 병변 위치 확정
- 진단 결과

## 개인정보 최소화
MVP 미수집:
- 이름
- 주민번호
- 전화번호
- 주소
- 실제 환자번호

Case는 UUID.

## DICOM
지원 시 PatientName, PatientID, BirthDate, Institution, Accession 등을 제거한다.
익명화 검증 전에는 DICOM 기능을 Beta/비활성화한다.

## Access
- 본인 Case
- ADMIN 전체
- Object public 금지
- Presigned 15분
- Argon2/bcrypt

## Encryption
- HTTPS
- storage encryption
- secret manager/.env
- model checksum

## Upload
- extension+MIME
- ffprobe
- 2GB
- server-generated key
- checksum
- sandbox worker

## Report
- HTML escape
- user notes XSS 방어
- disclaimer
- model version/time
