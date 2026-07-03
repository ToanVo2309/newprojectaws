"""Factory tạo boto3 client dùng chung.

Credentials KHÔNG hardcode: boto3 tự lấy theo thứ tự chuẩn
(IAM role của EC2 khi chạy trên AWS, hoặc biến môi trường/`~/.aws` khi dev local).
Client được cache theo tên service để tái sử dụng kết nối.
"""

from functools import lru_cache

import boto3

from app.core.config import settings


@lru_cache(maxsize=None)
def get_client(service_name: str):
    """Trả về boto3 client cho service (s3 | sqs | cognito-idp), cache theo tên."""
    return boto3.client(service_name, region_name=settings.aws_region)


def get_s3_client():
    return get_client("s3")


def get_sqs_client():
    return get_client("sqs")


def get_cognito_client():
    return get_client("cognito-idp")
