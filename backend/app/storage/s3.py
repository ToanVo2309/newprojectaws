"""S3 storage backend + presigned URL.

Object key = storage_path (giống convention build_storage_path: users/.../{file_type}/{name}).
Bucket lấy từ settings.s3_bucket. Credentials qua IAM role (không hardcode).
"""

from botocore.exceptions import ClientError

from app.core.aws import get_s3_client
from app.core.config import settings
from app.storage.base import StorageService


class S3StorageService(StorageService):
    def __init__(self, bucket: str | None = None):
        self.bucket = bucket or settings.s3_bucket
        if not self.bucket:
            raise ValueError("S3_BUCKET is required when STORAGE_PROVIDER=s3")
        self.client = get_s3_client()

    def save(self, path: str, content: bytes) -> str:
        self.client.put_object(Bucket=self.bucket, Key=path, Body=content)
        return path

    def read(self, path: str) -> bytes:
        response = self.client.get_object(Bucket=self.bucket, Key=path)
        return response["Body"].read()

    def delete(self, path: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=path)

    def exists(self, path: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=path)
            return True
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def generate_presigned_put(self, path: str, content_type: str | None = None) -> str:
        params = {"Bucket": self.bucket, "Key": path}
        if content_type:
            params["ContentType"] = content_type
        return self.client.generate_presigned_url(
            "put_object",
            Params=params,
            ExpiresIn=settings.presigned_url_expiry,
        )

    def generate_presigned_get(self, path: str) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": path},
            ExpiresIn=settings.presigned_url_expiry,
        )
