CREATE DATABASE IF NOT EXISTS echomi
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE echomi;

-- 인증은 Firebase Auth가 담당한다. 비밀번호·refresh token을 저장하지 않으며
-- PK는 Firebase UID다. 이 테이블은 역할과 소유권 판정을 위한 애플리케이션 레코드다.
CREATE TABLE users (
  uid VARCHAR(128) PRIMARY KEY,
  email VARCHAR(255) NULL,
  name VARCHAR(100) NULL,
  picture VARCHAR(500) NULL,
  role VARCHAR(30) NOT NULL DEFAULT 'RESEARCHER',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  last_login_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  KEY idx_users_email (email),
  CONSTRAINT ck_users_role CHECK (role IN ('RESEARCHER', 'ADMIN'))
) ENGINE=InnoDB;

-- model_type: SEGMENTATION | VLM
-- 둘 다 원격 추론이므로 모델 artifact를 보관하지 않는다.
-- SEGMENTATION: NPU 서버 endpoint, input_spec_json 필수
-- VLM: provider, endpoint, prompt_version 필수
CREATE TABLE model_versions (
  id CHAR(36) PRIMARY KEY,
  model_type VARCHAR(30) NOT NULL,
  name VARCHAR(120) NOT NULL,
  version VARCHAR(80) NOT NULL,
  endpoint VARCHAR(1024) NOT NULL,
  endpoint_alias VARCHAR(80) NULL,
  remote_model_id VARCHAR(120) NULL,
  input_spec_json JSON NULL,
  provider VARCHAR(60) NULL,
  prompt_version VARCHAR(80) NULL,
  request_params_json JSON NULL,
  pricing_json JSON NULL,
  metrics_json JSON NULL,
  is_active BOOLEAN NOT NULL DEFAULT FALSE,
  created_by VARCHAR(128) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_model_version (model_type, name, version),
  KEY idx_model_active (model_type, is_active),
  CONSTRAINT fk_model_created_by FOREIGN KEY (created_by) REFERENCES users(uid),
  CONSTRAINT ck_model_type CHECK (model_type IN ('SEGMENTATION', 'VLM')),
  CONSTRAINT ck_model_required_fields CHECK (
    (model_type = 'SEGMENTATION'
      AND remote_model_id IS NOT NULL
      AND input_spec_json IS NOT NULL)
    OR
    (model_type = 'VLM'
      AND provider IS NOT NULL
      AND prompt_version IS NOT NULL)
  )
) ENGINE=InnoDB;

CREATE TABLE cases (
  id CHAR(36) PRIMARY KEY,
  owner_uid VARCHAR(128) NOT NULL,
  title VARCHAR(200) NOT NULL,
  view_type VARCHAR(20) NOT NULL DEFAULT 'A4C',
  status VARCHAR(40) NOT NULL DEFAULT 'DRAFT',
  notes TEXT NULL,
  current_revision INT NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  deleted_at DATETIME(6) NULL,
  KEY idx_cases_owner_created (owner_uid, created_at),
  KEY idx_cases_status (status),
  CONSTRAINT fk_cases_owner FOREIGN KEY (owner_uid) REFERENCES users(uid)
) ENGINE=InnoDB;

-- object_key는 Firebase Storage 경로: users/{uid}/cases/{case_id}/original/{uuid}.{ext}
CREATE TABLE videos (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  object_key VARCHAR(1024) NOT NULL,
  preview_object_key VARCHAR(1024) NULL,
  original_filename VARCHAR(255) NOT NULL,
  content_type VARCHAR(100) NOT NULL,
  size_bytes BIGINT NOT NULL,
  checksum_sha256 CHAR(64) NOT NULL,
  upload_status VARCHAR(30) NOT NULL DEFAULT 'UPLOADED',
  codec VARCHAR(50) NULL,
  container_format VARCHAR(50) NULL,
  duration_ms BIGINT NULL,
  fps DECIMAL(8,3) NULL,
  width INT NULL,
  height INT NULL,
  frame_count INT NULL,
  metadata_json JSON NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_videos_case (case_id),
  CONSTRAINT fk_videos_case FOREIGN KEY (case_id) REFERENCES cases(id)
) ENGINE=InnoDB;

CREATE TABLE quality_checks (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  video_id CHAR(36) NOT NULL,
  algorithm_version VARCHAR(80) NOT NULL,
  status VARCHAR(30) NOT NULL,
  decision VARCHAR(20) NULL,
  overall_score DECIMAL(6,2) NULL,
  metrics_json JSON NULL,
  warnings_json JSON NULL,
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_qc_case (case_id),
  CONSTRAINT fk_qc_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_qc_video FOREIGN KEY (video_id) REFERENCES videos(id)
) ENGINE=InnoDB;

-- lv_metrics_json: area curve, ED/ES index, EF-proxy, sector wall motion,
--                  phase_detection_failed
CREATE TABLE segmentations (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  video_id CHAR(36) NOT NULL,
  model_version_id CHAR(36) NOT NULL,
  revision INT NOT NULL DEFAULT 1,
  strategy VARCHAR(30) NOT NULL DEFAULT 'FULL_MASK',
  status VARCHAR(30) NOT NULL,
  mean_confidence DECIMAL(8,5) NULL,
  failed_frame_ratio DECIMAL(8,5) NULL,
  temporal_consistency DECIMAL(8,5) NULL,
  fallback_used BOOLEAN NOT NULL DEFAULT FALSE,
  representative_mask_key VARCHAR(1024) NULL,
  overlay_preview_key VARCHAR(1024) NULL,
  overlay_video_key VARCHAR(1024) NULL,
  segmented_video_key VARCHAR(1024) NULL,
  ed_frame_index INT NULL,
  es_frame_index INT NULL,
  ef_proxy DECIMAL(6,2) NULL,
  phase_detection_failed BOOLEAN NOT NULL DEFAULT FALSE,
  lv_metrics_json JSON NULL,
  metrics_json JSON NULL,
  npu_endpoint_alias VARCHAR(80) NULL,
  npu_remote_model_id VARCHAR(120) NULL,
  npu_model_revision VARCHAR(80) NULL,
  npu_total_batches INT NULL,
  npu_failed_batches INT NULL,
  npu_retried_batches INT NULL,
  npu_inference_time_ms BIGINT NULL,
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_seg_case_revision (case_id, revision),
  CONSTRAINT fk_seg_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_seg_video FOREIGN KEY (video_id) REFERENCES videos(id),
  CONSTRAINT fk_seg_model FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
) ENGINE=InnoDB;

-- NPU 서버 추론 시도 단위 기록. batch 부분 실패와 재시도 추적용.
CREATE TABLE npu_requests (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  segmentation_id CHAR(36) NOT NULL,
  batch_no INT NOT NULL,
  attempt_no INT NOT NULL,
  start_frame INT NOT NULL,
  end_frame INT NOT NULL,
  endpoint VARCHAR(1024) NOT NULL,
  remote_model_id VARCHAR(120) NULL,
  model_revision VARCHAR(80) NULL,
  http_status INT NULL,
  latency_ms BIGINT NULL,
  error_code VARCHAR(100) NULL,
  error_message TEXT NULL,
  requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_npu_attempt (segmentation_id, batch_no, attempt_no),
  KEY idx_npu_requested_at (requested_at),
  CONSTRAINT fk_npu_segmentation FOREIGN KEY (segmentation_id) REFERENCES segmentations(id)
) ENGINE=InnoDB;

-- VLM 입력으로 사용하는 key frame. masked=FALSE 인 frame은 외부로 전송하지 않는다.
CREATE TABLE key_frames (
  id CHAR(36) PRIMARY KEY,
  segmentation_id CHAR(36) NOT NULL,
  frame_key VARCHAR(40) NOT NULL,
  role VARCHAR(20) NOT NULL,
  frame_index INT NOT NULL,
  original_object_key VARCHAR(1024) NOT NULL,
  overlay_object_key VARCHAR(1024) NULL,
  masked BOOLEAN NOT NULL DEFAULT FALSE,
  sent_to_vlm BOOLEAN NOT NULL DEFAULT FALSE,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_key_frame (segmentation_id, frame_key),
  CONSTRAINT fk_kf_segmentation FOREIGN KEY (segmentation_id) REFERENCES segmentations(id),
  CONSTRAINT ck_kf_role CHECK (role IN ('ED', 'ES', 'EXTRA'))
) ENGINE=InnoDB;

-- 외부 VLM API 호출 결과. 자체 분류 모델(analyses)을 대체한다.
CREATE TABLE interpretations (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  segmentation_id CHAR(36) NOT NULL,
  model_version_id CHAR(36) NOT NULL,
  revision INT NOT NULL DEFAULT 1,
  status VARCHAR(30) NOT NULL,
  provider VARCHAR(60) NOT NULL,
  vlm_model VARCHAR(120) NOT NULL,
  prompt_version VARCHAR(80) NOT NULL,
  language VARCHAR(20) NOT NULL DEFAULT 'ko-KR',
  risk_level VARCHAR(20) NULL,
  confidence VARCHAR(20) NULL,
  insufficient_evidence BOOLEAN NOT NULL DEFAULT FALSE,
  metric_mismatch BOOLEAN NOT NULL DEFAULT FALSE,
  summary_text TEXT NULL,
  findings_json JSON NULL,
  evidence_json JSON NULL,
  limitations_json JSON NULL,
  request_payload_key VARCHAR(1024) NULL,
  raw_response_key VARCHAR(1024) NULL,
  attempt_count INT NOT NULL DEFAULT 0,
  latency_ms BIGINT NULL,
  input_tokens INT NULL,
  output_tokens INT NULL,
  estimated_cost_usd DECIMAL(10,6) NULL,
  error_code VARCHAR(100) NULL,
  error_message TEXT NULL,
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_interpretation_case_revision (case_id, revision),
  KEY idx_interpretation_status (status),
  CONSTRAINT fk_interpretation_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_interpretation_seg FOREIGN KEY (segmentation_id) REFERENCES segmentations(id),
  CONSTRAINT fk_interpretation_model FOREIGN KEY (model_version_id) REFERENCES model_versions(id),
  CONSTRAINT ck_interpretation_risk CHECK (
    risk_level IS NULL OR risk_level IN ('LOW', 'INTERMEDIATE', 'HIGH')
  ),
  CONSTRAINT ck_interpretation_confidence CHECK (
    confidence IS NULL OR confidence IN ('LOW', 'MEDIUM', 'HIGH')
  )
) ENGINE=InnoDB;

-- 외부 API 호출 시도 단위 기록. 재시도·비용·장애 분석용.
CREATE TABLE vlm_requests (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  interpretation_id CHAR(36) NOT NULL,
  attempt_no INT NOT NULL,
  provider VARCHAR(60) NOT NULL,
  model VARCHAR(120) NOT NULL,
  endpoint VARCHAR(1024) NOT NULL,
  http_status INT NULL,
  latency_ms BIGINT NULL,
  input_tokens INT NULL,
  output_tokens INT NULL,
  estimated_cost_usd DECIMAL(10,6) NULL,
  provider_request_id VARCHAR(255) NULL,
  error_code VARCHAR(100) NULL,
  error_message TEXT NULL,
  requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_vlm_attempt (interpretation_id, attempt_no),
  KEY idx_vlm_requested_at (requested_at),
  CONSTRAINT fk_vlm_interpretation FOREIGN KEY (interpretation_id) REFERENCES interpretations(id)
) ENGINE=InnoDB;

CREATE TABLE reports (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  interpretation_id CHAR(36) NOT NULL,
  format VARCHAR(20) NOT NULL DEFAULT 'PDF',
  language VARCHAR(20) NOT NULL DEFAULT 'ko-KR',
  status VARCHAR(30) NOT NULL,
  object_key VARCHAR(1024) NULL,
  snapshot_json JSON NULL,
  generated_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_reports_case (case_id),
  CONSTRAINT fk_report_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_report_interpretation FOREIGN KEY (interpretation_id) REFERENCES interpretations(id)
) ENGINE=InnoDB;

-- job_type: METADATA | QUALITY | SEGMENTATION | INTERPRETATION | REPORT
CREATE TABLE jobs (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  job_type VARCHAR(40) NOT NULL,
  resource_id CHAR(36) NULL,
  celery_task_id VARCHAR(255) NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'QUEUED',
  progress INT NOT NULL DEFAULT 0,
  step VARCHAR(80) NULL,
  attempt INT NOT NULL DEFAULT 1,
  parameters_json JSON NULL,
  error_code VARCHAR(100) NULL,
  error_message TEXT NULL,
  retry_count INT NOT NULL DEFAULT 0,
  queued_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  KEY idx_jobs_case_status (case_id, status),
  CONSTRAINT fk_jobs_case FOREIGN KEY (case_id) REFERENCES cases(id)
) ENGINE=InnoDB;

CREATE TABLE audit_logs (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_uid VARCHAR(128) NULL,
  action VARCHAR(80) NOT NULL,
  resource_type VARCHAR(50) NOT NULL,
  resource_id VARCHAR(100) NULL,
  ip_address VARCHAR(64) NULL,
  user_agent VARCHAR(512) NULL,
  detail_json JSON NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_audit_user_time (user_uid, created_at),
  CONSTRAINT fk_audit_user FOREIGN KEY (user_uid) REFERENCES users(uid)
) ENGINE=InnoDB;
