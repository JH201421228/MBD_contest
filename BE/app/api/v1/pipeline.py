"""파이프라인 단계 엔드포인트: quality / segmentation / interpretation / report."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_db_user, get_db
from app.core.enums import JobType
from app.core.errors import conflict, not_found, service_unavailable, unprocessable
from app.models.pipeline import Interpretation, QualityCheck, Report, Segmentation
from app.models.user import User
from app.schemas.pipeline import (
    CasePipelineResponse,
    InterpretationRequestBody,
    InterpretationResponse,
    QualityCheckResponse,
    ReportRequestBody,
    ReportResponse,
    SegmentationResponse,
    StartResponse,
)
from app.services import case as case_service
from app.services import job as job_service
from app.services import pipeline as pipeline_service

router = APIRouter(tags=["Pipeline"])


# ---------------------------------------------------------------- Quality


@router.post(
    "/cases/{case_id}/quality-checks",
    response_model=StartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_quality_check(
    case_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    case = case_service.get_case_for_user(db, case_id, user)

    video = pipeline_service.latest_video(db, case.id)
    if video is None:
        raise conflict("VIDEO_REQUIRED", "Upload a video before running a quality check.")

    qc = QualityCheck(case_id=case.id, video_id=video.id, status="QUEUED")
    db.add(qc)
    db.commit()
    db.refresh(qc)

    job = job_service.create_job(db, case.id, JobType.QUALITY.value, resource_id=qc.id)

    from app.tasks.quality import run_quality_check

    async_result = run_quality_check.delay(quality_check_id=qc.id, job_id=job.id)
    job_service.attach_celery_task(db, job, async_result.id)

    return StartResponse(id=qc.id, job_id=job.id, status="QUEUED")


@router.get("/quality-checks/{quality_check_id}", response_model=QualityCheckResponse)
def get_quality_check(
    quality_check_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    qc = db.query(QualityCheck).filter(QualityCheck.id == quality_check_id).first()
    if qc is None:
        raise not_found("Quality check")
    case_service.get_case_for_user(db, qc.case_id, user)
    return pipeline_service.serialize_quality(qc)


# ----------------------------------------------------------- Segmentation


@router.post(
    "/cases/{case_id}/segmentations",
    response_model=StartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_segmentation(
    case_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    case = case_service.get_case_for_user(db, case_id, user)

    video = pipeline_service.latest_video(db, case.id)
    if video is None:
        raise conflict("VIDEO_REQUIRED", "Upload a video before running segmentation.")

    quality = pipeline_service.latest_quality(db, case.id)
    if quality is None or quality.decision == "FAIL":
        raise conflict(
            "QUALITY_CHECK_REQUIRED",
            "A passing quality check is required before segmentation.",
        )

    # NPU가 비정상이면 큐에 쌓지 않고 즉시 거절한다. 쌓아두면 복구 시점에 폭주한다.
    from app.services.health import npu_health

    health = npu_health()
    if not health.healthy:
        raise service_unavailable(
            "NPU_UNAVAILABLE",
            f"The inference server is unavailable: {health.detail}",
        )

    revision = (
        db.query(Segmentation).filter(Segmentation.case_id == case.id).count() + 1
    )
    seg = Segmentation(
        case_id=case.id, video_id=video.id, revision=revision, status="QUEUED"
    )
    db.add(seg)
    db.commit()
    db.refresh(seg)

    job = job_service.create_job(
        db, case.id, JobType.SEGMENTATION.value, resource_id=seg.id
    )

    from app.tasks.segmentation import run_segmentation

    async_result = run_segmentation.delay(segmentation_id=seg.id, job_id=job.id)
    job_service.attach_celery_task(db, job, async_result.id)

    return StartResponse(id=seg.id, job_id=job.id, status="QUEUED")


@router.get("/segmentations/{segmentation_id}", response_model=SegmentationResponse)
def get_segmentation(
    segmentation_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    seg = db.query(Segmentation).filter(Segmentation.id == segmentation_id).first()
    if seg is None:
        raise not_found("Segmentation")
    case_service.get_case_for_user(db, seg.case_id, user)
    return pipeline_service.serialize_segmentation(db, seg)


# ---------------------------------------------------------- Interpretation


@router.post(
    "/cases/{case_id}/interpretations",
    response_model=StartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_interpretation(
    case_id: str,
    body: InterpretationRequestBody | None = None,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    case = case_service.get_case_for_user(db, case_id, user)
    body = body or InterpretationRequestBody()

    if body.segmentation_id:
        seg = (
            db.query(Segmentation)
            .filter(
                Segmentation.id == body.segmentation_id,
                Segmentation.case_id == case.id,
            )
            .first()
        )
        if seg is None:
            raise not_found("Segmentation")
    else:
        seg = pipeline_service.latest_segmentation(db, case.id)

    if seg is None or seg.status not in {"SUCCEEDED", "WARNING"}:
        raise conflict(
            "SEGMENTATION_REQUIRED",
            "A successful segmentation is required before interpretation.",
        )

    from app.services.health import vlm_health

    health = vlm_health()
    if not health.healthy:
        raise service_unavailable(
            "VLM_PROVIDER_ERROR", f"The VLM provider is unavailable: {health.detail}"
        )

    revision = (
        db.query(Interpretation).filter(Interpretation.case_id == case.id).count() + 1
    )
    interp = Interpretation(
        case_id=case.id,
        segmentation_id=seg.id,
        revision=revision,
        status="QUEUED",
        language=body.language,
    )
    db.add(interp)
    db.commit()
    db.refresh(interp)

    job = job_service.create_job(
        db, case.id, JobType.INTERPRETATION.value, resource_id=interp.id
    )

    from app.tasks.interpretation import run_interpretation

    async_result = run_interpretation.delay(
        interpretation_id=interp.id, job_id=job.id
    )
    job_service.attach_celery_task(db, job, async_result.id)

    return StartResponse(id=interp.id, job_id=job.id, status="QUEUED")


@router.get(
    "/interpretations/{interpretation_id}", response_model=InterpretationResponse
)
def get_interpretation(
    interpretation_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    interp = (
        db.query(Interpretation).filter(Interpretation.id == interpretation_id).first()
    )
    if interp is None:
        raise not_found("Interpretation")
    case_service.get_case_for_user(db, interp.case_id, user)
    return pipeline_service.serialize_interpretation(db, interp)


@router.get("/interpretations/{interpretation_id}/raw")
def get_interpretation_raw(
    interpretation_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """VLM 원문 응답. 11_SECURITY_PRIVACY에 따라 ADMIN 전용."""
    from app.core.errors import forbidden

    if not user.is_admin:
        raise forbidden("Administrator role required.")

    interp = (
        db.query(Interpretation).filter(Interpretation.id == interpretation_id).first()
    )
    if interp is None or not interp.raw_response_key:
        raise not_found("Raw response")

    from app.core.config import SIGNED_URL_EXPIRE_SECONDS
    from app.services import storage

    return {
        "download_url": storage.generate_signed_url(interp.raw_response_key),
        "expires_in": SIGNED_URL_EXPIRE_SECONDS,
    }


# ------------------------------------------------------------------ Report


@router.post(
    "/cases/{case_id}/reports",
    response_model=StartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_report(
    case_id: str,
    body: ReportRequestBody | None = None,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    case = case_service.get_case_for_user(db, case_id, user)
    body = body or ReportRequestBody()

    if body.interpretation_id:
        interp = (
            db.query(Interpretation)
            .filter(
                Interpretation.id == body.interpretation_id,
                Interpretation.case_id == case.id,
            )
            .first()
        )
        if interp is None:
            raise not_found("Interpretation")
    else:
        interp = pipeline_service.latest_interpretation(
            db, case.id, succeeded_only=True
        )

    if interp is None or interp.status != "SUCCEEDED":
        raise conflict(
            "INTERPRETATION_REQUIRED",
            "A successful interpretation is required before generating a report.",
        )

    report = Report(
        case_id=case.id,
        interpretation_id=interp.id,
        format=body.format,
        language=body.language,
        status="QUEUED",
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    job = job_service.create_job(
        db, case.id, JobType.REPORT.value, resource_id=report.id
    )

    from app.tasks.report import render_report

    async_result = render_report.delay(report_id=report.id, job_id=job.id)
    job_service.attach_celery_task(db, job, async_result.id)

    return StartResponse(id=report.id, job_id=job.id, status="QUEUED")


@router.get("/reports/{report_id}", response_model=ReportResponse)
def get_report(
    report_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise not_found("Report")
    case_service.get_case_for_user(db, report.case_id, user)
    return pipeline_service.serialize_report(report)


@router.post("/reports/{report_id}/download-url")
def create_report_download_url(
    report_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    from app.core.config import SIGNED_URL_EXPIRE_SECONDS
    from app.services import storage

    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise not_found("Report")
    case_service.get_case_for_user(db, report.case_id, user)

    if not report.object_key:
        raise unprocessable("REPORT_NOT_READY", "The report has not been rendered yet.")

    return {
        "download_url": storage.generate_signed_url(report.object_key),
        "expires_in": SIGNED_URL_EXPIRE_SECONDS,
    }


# -------------------------------------------------------- Case 통합 상태


@router.get("/cases/{case_id}/pipeline", response_model=CasePipelineResponse)
def get_case_pipeline(
    case_id: str,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
):
    """Results·Evidence·History 화면이 한 번에 쓰는 통합 조회."""
    case = case_service.get_case_for_user(db, case_id, user)

    return CasePipelineResponse(
        case_id=case.id,
        status=case.status,
        quality=pipeline_service.serialize_quality(
            pipeline_service.latest_quality(db, case.id)
        ),
        segmentation=pipeline_service.serialize_segmentation(
            db, pipeline_service.latest_segmentation(db, case.id)
        ),
        interpretation=pipeline_service.serialize_interpretation(
            db, pipeline_service.latest_interpretation(db, case.id)
        ),
        report=pipeline_service.serialize_report(
            pipeline_service.latest_report(db, case.id)
        ),
    )
