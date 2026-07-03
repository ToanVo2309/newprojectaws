from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import assert_owner_or_admin, get_current_user
from app.core.config import settings
from app.database.session import get_db
from app.models.analysis_job import AnalysisJob
from app.models.uploaded_file import UploadedFile
from app.models.user import User
from app.schemas.upload import (
    ConfirmRequest,
    ConfirmResponse,
    PresignRequest,
    PresignResponse,
    UploadedFileResponse,
    UploadResponse,
)
from app.services.upload_service import (
    build_storage_path,
    calculate_checksum,
    safe_filename,
    validate_file,
)
from app.storage.factory import get_storage_service

router = APIRouter(prefix="/uploads", tags=["Uploads"])


def _set_job_file(job: AnalysisJob, file_type: str, object_key: str, storage_type: str) -> None:
    """Cách A: gắn file key inline vào job (nguồn sự thật cho worker)."""
    if file_type == "cv":
        job.cv_file_key = object_key
    else:
        job.jd_file_key = object_key
    job.storage_type = storage_type
    job.updated_at = datetime.now(timezone.utc)


def to_file_response(file: UploadedFile) -> UploadedFileResponse:
    return UploadedFileResponse(
        id=str(file.id),
        user_id=str(file.user_id),
        job_id=str(file.job_id) if file.job_id else None,
        file_type=file.file_type,
        original_filename=file.original_filename,
        storage_type=file.storage_type,
        storage_path=file.storage_path,
        mime_type=file.mime_type,
        file_size=file.file_size,
        checksum=file.checksum,
        upload_status=file.upload_status,
        created_at=file.created_at,
        uploaded_at=file.uploaded_at,
        deleted_at=file.deleted_at,
    )


@router.post("", response_model=UploadResponse, status_code=201)
async def upload_file(
    job_id: UUID = Form(...),
    file_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if file_type not in ["cv", "jd"]:
        raise HTTPException(status_code=400, detail="file_type must be cv or jd")

    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    assert_owner_or_admin(job.user_id, current_user)

    if job.status not in ["uploaded", "failed"]:
        raise HTTPException(status_code=409, detail="Cannot upload file for this job status")

    content = await validate_file(file)
    checksum = calculate_checksum(content)
    storage_path = build_storage_path(current_user.id, job.id, file_type, file.filename or "uploaded_file")
    saved_path = get_storage_service().save(storage_path, content)

    uploaded_file = UploadedFile(
        user_id=current_user.id,
        job_id=job.id,
        file_type=file_type,
        original_filename=file.filename or "uploaded_file",
        storage_type=settings.storage_provider,
        storage_path=saved_path,
        object_key=saved_path,
        mime_type=file.content_type or "application/octet-stream",
        file_size=len(content),
        checksum=checksum,
        upload_status="uploaded",
    )
    db.add(uploaded_file)
    db.flush()

    if file_type == "cv":
        job.cv_file_id = uploaded_file.id
    else:
        job.jd_file_id = uploaded_file.id
    # Cách A: đồng thời set file key inline để worker đọc thống nhất.
    _set_job_file(job, file_type, saved_path, settings.storage_provider)

    db.commit()
    db.refresh(uploaded_file)

    return UploadResponse(
        file_id=str(uploaded_file.id),
        job_id=str(job.id),
        file_type=uploaded_file.file_type,
        original_filename=uploaded_file.original_filename,
        upload_status=uploaded_file.upload_status,
        file_size=uploaded_file.file_size,
        checksum=uploaded_file.checksum,
    )


@router.post("/presign", response_model=PresignResponse)
def presign_upload(
    payload: PresignRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Cấp presigned PUT URL để client upload CV/JD thẳng lên S3 (mũi tên ⑤ trong sơ đồ)."""
    if payload.file_type not in ["cv", "jd"]:
        raise HTTPException(status_code=400, detail="file_type must be cv or jd")

    job = db.query(AnalysisJob).filter(AnalysisJob.id == UUID(payload.job_id)).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    assert_owner_or_admin(job.user_id, current_user)
    if job.status not in ["uploaded", "failed"]:
        raise HTTPException(status_code=409, detail="Cannot upload file for this job status")

    storage = get_storage_service()
    object_key = build_storage_path(current_user.id, job.id, payload.file_type, payload.filename)
    try:
        upload_url = storage.generate_presigned_put(object_key, payload.content_type)
    except NotImplementedError:
        raise HTTPException(
            status_code=400,
            detail="Presigned upload requires STORAGE_PROVIDER=s3",
        )

    return PresignResponse(
        upload_url=upload_url,
        object_key=object_key,
        expires_in=settings.presigned_url_expiry,
    )


@router.post("/confirm", response_model=ConfirmResponse)
def confirm_upload(
    payload: ConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Xác nhận file đã lên S3, gắn object key vào job (Cách A) sau khi client PUT xong."""
    if payload.file_type not in ["cv", "jd"]:
        raise HTTPException(status_code=400, detail="file_type must be cv or jd")

    job = db.query(AnalysisJob).filter(AnalysisJob.id == UUID(payload.job_id)).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    assert_owner_or_admin(job.user_id, current_user)
    if job.status not in ["uploaded", "failed"]:
        raise HTTPException(status_code=409, detail="Cannot upload file for this job status")

    storage = get_storage_service()
    if not storage.exists(payload.object_key):
        raise HTTPException(status_code=400, detail="Object not found in storage")

    # Ghi metadata phụ (không bắt buộc theo Cách A, nhưng giữ để truy vết).
    uploaded_file = UploadedFile(
        user_id=current_user.id,
        job_id=job.id,
        file_type=payload.file_type,
        original_filename=payload.original_filename,
        storage_type="s3",
        storage_path=payload.object_key,
        bucket_name=settings.s3_bucket,
        object_key=payload.object_key,
        mime_type=payload.mime_type or "application/octet-stream",
        file_size=0,
        checksum="",
        upload_status="uploaded",
    )
    db.add(uploaded_file)
    db.flush()
    if payload.file_type == "cv":
        job.cv_file_id = uploaded_file.id
    else:
        job.jd_file_id = uploaded_file.id
    _set_job_file(job, payload.file_type, payload.object_key, "s3")
    db.commit()

    return ConfirmResponse(
        job_id=str(job.id),
        file_type=payload.file_type,
        object_key=payload.object_key,
        storage_type="s3",
        upload_status="uploaded",
    )


@router.get("/{file_id}", response_model=UploadedFileResponse)
def get_upload(
    file_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uploaded_file = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    if not uploaded_file:
        raise HTTPException(status_code=404, detail="File not found")
    assert_owner_or_admin(uploaded_file.user_id, current_user)
    return to_file_response(uploaded_file)


@router.delete("/{file_id}")
def delete_upload(
    file_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uploaded_file = db.query(UploadedFile).filter(UploadedFile.id == file_id).first()
    if not uploaded_file:
        raise HTTPException(status_code=404, detail="File not found")
    assert_owner_or_admin(uploaded_file.user_id, current_user)

    uploaded_file.upload_status = "deleted"
    uploaded_file.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "File soft deleted"}
