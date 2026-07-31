"""pipeline tables: quality_checks, segmentations, key_frames, npu_requests,
interpretations, vlm_requests, reports

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# SQLite는 INTEGER PRIMARY KEY만 autoincrement 한다.
AUTO_BIGINT = sa.BigInteger().with_variant(sa.Integer, "sqlite")

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quality_checks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("video_id", sa.String(36), sa.ForeignKey("videos.id"), nullable=False),
        sa.Column("algorithm_version", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("overall_score", sa.Numeric(6, 2), nullable=True),
        sa.Column("metrics_json", sa.JSON(), nullable=True),
        sa.Column("warnings_json", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_quality_checks_case_id", "quality_checks", ["case_id"])

    op.create_table(
        "segmentations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column("video_id", sa.String(36), sa.ForeignKey("videos.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("strategy", sa.String(30), nullable=False, server_default="FULL_MASK"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("mean_confidence", sa.Numeric(8, 5), nullable=True),
        sa.Column("failed_frame_ratio", sa.Numeric(8, 5), nullable=True),
        sa.Column("temporal_consistency", sa.Numeric(8, 5), nullable=True),
        sa.Column("fallback_used", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("overlay_preview_key", sa.String(1024), nullable=True),
        sa.Column("ed_frame_index", sa.Integer(), nullable=True),
        sa.Column("es_frame_index", sa.Integer(), nullable=True),
        sa.Column("ef_proxy", sa.Numeric(6, 2), nullable=True),
        sa.Column(
            "phase_detection_failed", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("lv_metrics_json", sa.JSON(), nullable=True),
        sa.Column("npu_endpoint_alias", sa.String(80), nullable=True),
        sa.Column("npu_remote_model_id", sa.String(120), nullable=True),
        sa.Column("npu_model_revision", sa.String(80), nullable=True),
        sa.Column("npu_total_batches", sa.Integer(), nullable=True),
        sa.Column("npu_failed_batches", sa.Integer(), nullable=True),
        sa.Column("npu_retried_batches", sa.Integer(), nullable=True),
        sa.Column("npu_inference_time_ms", sa.BigInteger(), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_seg_case_revision", "segmentations", ["case_id", "revision"])

    op.create_table(
        "key_frames",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "segmentation_id", sa.String(36), sa.ForeignKey("segmentations.id"), nullable=False
        ),
        sa.Column("frame_key", sa.String(40), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("frame_index", sa.Integer(), nullable=False),
        sa.Column("original_object_key", sa.String(1024), nullable=False),
        sa.Column("overlay_object_key", sa.String(1024), nullable=True),
        sa.Column("masked", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("sent_to_vlm", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("segmentation_id", "frame_key", name="uk_key_frame"),
    )

    op.create_table(
        "npu_requests",
        sa.Column("id", AUTO_BIGINT, primary_key=True, autoincrement=True),
        sa.Column(
            "segmentation_id", sa.String(36), sa.ForeignKey("segmentations.id"), nullable=False
        ),
        sa.Column("batch_no", sa.Integer(), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("start_frame", sa.Integer(), nullable=False),
        sa.Column("end_frame", sa.Integer(), nullable=False),
        sa.Column("endpoint", sa.String(1024), nullable=False),
        sa.Column("remote_model_id", sa.String(120), nullable=True),
        sa.Column("model_revision", sa.String(80), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.BigInteger(), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "segmentation_id", "batch_no", "attempt_no", name="uk_npu_attempt"
        ),
    )

    op.create_table(
        "interpretations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column(
            "segmentation_id", sa.String(36), sa.ForeignKey("segmentations.id"), nullable=False
        ),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("provider", sa.String(60), nullable=True),
        sa.Column("vlm_model", sa.String(120), nullable=True),
        sa.Column("prompt_version", sa.String(80), nullable=True),
        sa.Column("language", sa.String(20), nullable=False, server_default="ko-KR"),
        sa.Column("risk_level", sa.String(20), nullable=True),
        sa.Column("confidence", sa.String(20), nullable=True),
        sa.Column(
            "insufficient_evidence", sa.Boolean(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("metric_mismatch", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("findings_json", sa.JSON(), nullable=True),
        sa.Column("evidence_json", sa.JSON(), nullable=True),
        sa.Column("limitations_json", sa.JSON(), nullable=True),
        sa.Column("request_payload_key", sa.String(1024), nullable=True),
        sa.Column("raw_response_key", sa.String(1024), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.BigInteger(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(10, 6), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index(
        "idx_interpretation_case_revision", "interpretations", ["case_id", "revision"]
    )
    op.create_index("idx_interpretation_status", "interpretations", ["status"])

    op.create_table(
        "vlm_requests",
        sa.Column("id", AUTO_BIGINT, primary_key=True, autoincrement=True),
        sa.Column(
            "interpretation_id",
            sa.String(36),
            sa.ForeignKey("interpretations.id"),
            nullable=False,
        ),
        sa.Column("attempt_no", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(60), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("endpoint", sa.String(1024), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.BigInteger(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_usd", sa.Numeric(10, 6), nullable=True),
        sa.Column("provider_request_id", sa.String(255), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("interpretation_id", "attempt_no", name="uk_vlm_attempt"),
    )

    op.create_table(
        "reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False),
        sa.Column(
            "interpretation_id",
            sa.String(36),
            sa.ForeignKey("interpretations.id"),
            nullable=False,
        ),
        sa.Column("format", sa.String(20), nullable=False, server_default="HTML"),
        sa.Column("language", sa.String(20), nullable=False, server_default="ko-KR"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("object_key", sa.String(1024), nullable=True),
        sa.Column("snapshot_json", sa.JSON(), nullable=True),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("ix_reports_case_id", "reports", ["case_id"])


def downgrade() -> None:
    op.drop_table("reports")
    op.drop_table("vlm_requests")
    op.drop_table("interpretations")
    op.drop_table("npu_requests")
    op.drop_table("key_frames")
    op.drop_table("segmentations")
    op.drop_table("quality_checks")
