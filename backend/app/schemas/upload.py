from datetime import datetime
from pydantic import BaseModel


class UploadResponse(BaseModel):
    file_id: str
    job_id: str
    file_type: str
    original_filename: str
    upload_status: str
    file_size: int
    checksum: str


class PresignRequest(BaseModel):
    job_id: str
    file_type: str          # cv | jd
    filename: str
    content_type: str | None = None


class PresignResponse(BaseModel):
    upload_url: str         # presigned PUT URL để client upload thẳng lên S3
    object_key: str         # key sẽ dùng lại khi confirm
    expires_in: int


class ConfirmRequest(BaseModel):
    job_id: str
    file_type: str          # cv | jd
    object_key: str
    original_filename: str
    mime_type: str | None = None


class ConfirmResponse(BaseModel):
    job_id: str
    file_type: str
    object_key: str
    storage_type: str
    upload_status: str


class UploadedFileResponse(BaseModel):
    id: str
    user_id: str
    job_id: str | None
    file_type: str
    original_filename: str
    storage_type: str
    storage_path: str
    mime_type: str
    file_size: int
    checksum: str
    upload_status: str
    created_at: datetime | None
    uploaded_at: datetime | None
    deleted_at: datetime | None
