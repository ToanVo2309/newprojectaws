"""SQSQueueService kiểm bằng moto (mock AWS, không gọi AWS thật)."""

import json

import boto3
import pytest
from moto import mock_aws

from app.core import aws as aws_module


@pytest.fixture
def sqs_setup(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "aws_region", "us-east-1")
    aws_module.get_client.cache_clear()

    with mock_aws():
        client = boto3.client("sqs", region_name="us-east-1")
        queue_url = client.create_queue(QueueName="test-queue")["QueueUrl"]
        monkeypatch.setattr(settings, "sqs_queue_url", queue_url)
        from app.queue.sqs_queue import SQSQueueService

        yield SQSQueueService(), client, queue_url

    aws_module.get_client.cache_clear()


def test_enqueue_sends_json_message(sqs_setup):
    service, client, queue_url = sqs_setup
    message = {"job_id": "j1", "cv_file_key": "a", "jd_file_key": "b", "storage_type": "s3"}
    service.enqueue_analysis_job(message)

    received = client.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=1)
    body = json.loads(received["Messages"][0]["Body"])
    assert body == message
