"""S3StorageService kiểm bằng moto (mock AWS, không gọi AWS thật)."""

import boto3
import pytest
from moto import mock_aws

from app.core import aws as aws_module

BUCKET = "test-bucket"


@pytest.fixture
def s3_service(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "s3_bucket", BUCKET)
    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    aws_module.get_client.cache_clear()  # tránh cache client thật giữa các test

    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=BUCKET)
        from app.storage.s3 import S3StorageService

        yield S3StorageService()

    aws_module.get_client.cache_clear()


def test_save_read_roundtrip(s3_service):
    key = "users/u1/jobs/j1/cv/resume.pdf"
    s3_service.save(key, b"hello world")
    assert s3_service.read(key) == b"hello world"


def test_exists(s3_service):
    key = "users/u1/jobs/j1/jd/jd.pdf"
    assert s3_service.exists(key) is False
    s3_service.save(key, b"data")
    assert s3_service.exists(key) is True


def test_delete(s3_service):
    key = "a/b/c.pdf"
    s3_service.save(key, b"x")
    s3_service.delete(key)
    assert s3_service.exists(key) is False


def test_presigned_put_url(s3_service):
    url = s3_service.generate_presigned_put("a/b/c.pdf", "application/pdf")
    assert url.startswith("https://") and BUCKET in url
