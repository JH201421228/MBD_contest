// BE의 app/core/enums.py와 값이 일치해야 한다.

export const UserRole = {
    RESEARCHER: "RESEARCHER",
    ADMIN: "ADMIN",
};

export const ViewType = {
    A4C: "A4C",
    A2C: "A2C",
};

export const CaseStatus = {
    DRAFT: "DRAFT",
    UPLOADED: "UPLOADED",
    QUALITY_CHECKING: "QUALITY_CHECKING",
    QUALITY_FAILED: "QUALITY_FAILED",
    QUALITY_PASSED: "QUALITY_PASSED",
    SEGMENTING: "SEGMENTING",
    SEGMENTATION_FAILED: "SEGMENTATION_FAILED",
    SEGMENTED: "SEGMENTED",
    INTERPRETING: "INTERPRETING",
    INTERPRETATION_FAILED: "INTERPRETATION_FAILED",
    INTERPRETED: "INTERPRETED",
    REPORTING: "REPORTING",
    REPORT_FAILED: "REPORT_FAILED",
    REPORT_READY: "REPORT_READY",
};

export const UploadStatus = {
    PENDING: "PENDING",
    UPLOADED: "UPLOADED",
    METADATA_PENDING: "METADATA_PENDING",
    READY: "READY",
    FAILED: "FAILED",
};

export const JobStatus = {
    QUEUED: "QUEUED",
    RUNNING: "RUNNING",
    SUCCEEDED: "SUCCEEDED",
    FAILED: "FAILED",
    CANCELLED: "CANCELLED",
};

export const JobType = {
    METADATA: "METADATA",
    QUALITY: "QUALITY",
    SEGMENTATION: "SEGMENTATION",
    INTERPRETATION: "INTERPRETATION",
    REPORT: "REPORT",
};

export const RiskLevel = {
    LOW: "LOW",
    INTERMEDIATE: "INTERMEDIATE",
    HIGH: "HIGH",
};

/** 업로드 제한. BE의 MAX_UPLOAD_BYTES와 맞춘다. */
export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024;

export const ALLOWED_VIDEO_EXTENSIONS = ["mp4", "avi"];
export const ALLOWED_VIDEO_CONTENT_TYPES = ["video/mp4", "video/x-msvideo", "video/avi"];

/** 파이프라인이 진행 중이라 폴링이 필요한 상태 */
export const IN_FLIGHT_JOB_STATUSES = [JobStatus.QUEUED, JobStatus.RUNNING];
