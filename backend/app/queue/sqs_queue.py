"""SQS queue backend.

enqueue_analysis_job gửi message JSON lên SQS. DLQ cấu hình ở tầng SQS
(redrive policy + maxReceiveCount), không phải trong code.
"""

import json

from app.core.aws import get_sqs_client
from app.core.config import settings
from app.queue.base import QueueService


class SQSQueueService(QueueService):
    def __init__(self, queue_url: str | None = None):
        self.queue_url = queue_url or settings.sqs_queue_url
        if not self.queue_url:
            raise ValueError("SQS_QUEUE_URL is required when QUEUE_PROVIDER=sqs")
        self.client = get_sqs_client()

    def enqueue_analysis_job(self, message: dict) -> None:
        self.client.send_message(
            QueueUrl=self.queue_url,
            MessageBody=json.dumps(message),
        )
