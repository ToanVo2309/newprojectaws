"""Chọn queue backend theo settings.queue_provider (giống AI/storage factory)."""

from app.core.config import settings
from app.queue.base import QueueService


def get_queue_service() -> QueueService:
    if settings.queue_provider == "sqs":
        from app.queue.sqs_queue import SQSQueueService

        return SQSQueueService()
    from app.queue.celery_queue import CeleryQueueService

    return CeleryQueueService()
