CREATE DATABASE IF NOT EXISTS echomi
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE echomi;

CREATE TABLE users (
  id CHAR(36) PRIMARY KEY,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(30) NOT NULL DEFAULT 'RESEARCHER',
  status VARCHAR(30) NOT NULL DEFAULT 'ACTIVE',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

CREATE TABLE model_versions (
  id CHAR(36) PRIMARY KEY,
  model_type VARCHAR(30) NOT NULL,
  name VARCHAR(120) NOT NULL,
  version VARCHAR(80) NOT NULL,
  artifact_uri VARCHAR(1024) NOT NULL,
  checksum_sha256 CHAR(64) NOT NULL,
  framework VARCHAR(50) NOT NULL DEFAULT 'PYTORCH',
  input_spec_json JSON NOT NULL,
  metrics_json JSON NULL,
  thresholds_json JSON NULL,
  is_active BOOLEAN NOT NULL DEFAULT FALSE,
  created_by CHAR(36) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_model_version (model_type, name, version),
  CONSTRAINT fk_model_created_by FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE cases (
  id CHAR(36) PRIMARY KEY,
  owner_id CHAR(36) NOT NULL,
  title VARCHAR(200) NOT NULL,
  view_type VARCHAR(20) NOT NULL DEFAULT 'A4C',
  status VARCHAR(40) NOT NULL DEFAULT 'DRAFT',
  notes TEXT NULL,
  current_revision INT NOT NULL DEFAULT 1,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  deleted_at DATETIME(6) NULL,
  KEY idx_cases_owner_created (owner_id, created_at),
  KEY idx_cases_status (status),
  CONSTRAINT fk_cases_owner FOREIGN KEY (owner_id) REFERENCES users(id)
) ENGINE=InnoDB;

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
  metrics_json JSON NULL,
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_seg_case_revision (case_id, revision),
  CONSTRAINT fk_seg_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_seg_video FOREIGN KEY (video_id) REFERENCES videos(id),
  CONSTRAINT fk_seg_model FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
) ENGINE=InnoDB;

CREATE TABLE analyses (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  segmentation_id CHAR(36) NOT NULL,
  model_version_id CHAR(36) NOT NULL,
  revision INT NOT NULL DEFAULT 1,
  status VARCHAR(30) NOT NULL,
  clip_length INT NOT NULL DEFAULT 32,
  stride INT NOT NULL DEFAULT 16,
  aggregation_method VARCHAR(30) NOT NULL DEFAULT 'MEAN',
  raw_probability DECIMAL(10,7) NULL,
  calibrated_probability DECIMAL(10,7) NULL,
  risk_level VARCHAR(30) NULL,
  confidence DECIMAL(10,7) NULL,
  uncertainty DECIMAL(10,7) NULL,
  total_clips INT NULL,
  high_risk_clip_count INT NULL,
  highest_risk_clip_index INT NULL,
  frames_used INT NULL,
  inference_time_ms BIGINT NULL,
  result_json JSON NULL,
  started_at DATETIME(6) NULL,
  completed_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_analysis_case_revision (case_id, revision),
  CONSTRAINT fk_analysis_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_analysis_seg FOREIGN KEY (segmentation_id) REFERENCES segmentations(id),
  CONSTRAINT fk_analysis_model FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
) ENGINE=InnoDB;

CREATE TABLE clip_predictions (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  analysis_id CHAR(36) NOT NULL,
  clip_index INT NOT NULL,
  start_frame INT NOT NULL,
  end_frame INT NOT NULL,
  probability DECIMAL(10,7) NOT NULL,
  predicted_class VARCHAR(30) NOT NULL,
  quality_weight DECIMAL(10,7) NULL,
  inference_time_ms INT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uk_clip_prediction (analysis_id, clip_index),
  CONSTRAINT fk_clip_analysis FOREIGN KEY (analysis_id) REFERENCES analyses(id)
) ENGINE=InnoDB;

CREATE TABLE explainability_results (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  analysis_id CHAR(36) NOT NULL,
  mode VARCHAR(40) NOT NULL,
  status VARCHAR(30) NOT NULL,
  target_class VARCHAR(30) NOT NULL DEFAULT 'MI',
  target_layer VARCHAR(255) NULL,
  key_frame_index INT NULL,
  original_frame_key VARCHAR(1024) NULL,
  segmentation_overlay_key VARCHAR(1024) NULL,
  heatmap_key VARCHAR(1024) NULL,
  gradcam_overlay_key VARCHAR(1024) NULL,
  framewise_video_key VARCHAR(1024) NULL,
  temporal_importance_json JSON NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  completed_at DATETIME(6) NULL,
  KEY idx_xai_analysis (analysis_id),
  CONSTRAINT fk_xai_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_xai_analysis FOREIGN KEY (analysis_id) REFERENCES analyses(id)
) ENGINE=InnoDB;

CREATE TABLE reports (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  analysis_id CHAR(36) NOT NULL,
  format VARCHAR(20) NOT NULL DEFAULT 'PDF',
  language VARCHAR(20) NOT NULL DEFAULT 'ko-KR',
  status VARCHAR(30) NOT NULL,
  object_key VARCHAR(1024) NULL,
  snapshot_json JSON NULL,
  generated_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_reports_case (case_id),
  CONSTRAINT fk_report_case FOREIGN KEY (case_id) REFERENCES cases(id),
  CONSTRAINT fk_report_analysis FOREIGN KEY (analysis_id) REFERENCES analyses(id)
) ENGINE=InnoDB;

CREATE TABLE jobs (
  id CHAR(36) PRIMARY KEY,
  case_id CHAR(36) NOT NULL,
  job_type VARCHAR(40) NOT NULL,
  resource_id CHAR(36) NULL,
  celery_task_id VARCHAR(255) NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'QUEUED',
  progress INT NOT NULL DEFAULT 0,
  step VARCHAR(80) NULL,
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
  user_id CHAR(36) NULL,
  action VARCHAR(80) NOT NULL,
  resource_type VARCHAR(50) NOT NULL,
  resource_id VARCHAR(100) NULL,
  ip_address VARCHAR(64) NULL,
  user_agent VARCHAR(512) NULL,
  detail_json JSON NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY idx_audit_user_time (user_id, created_at),
  CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;
