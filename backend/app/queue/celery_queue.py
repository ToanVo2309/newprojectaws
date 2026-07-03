from app.queue.base import QueueService
from app.core.config import settings
from celery import Celery


class CeleryQueueService(QueueService):
    def enqueue_analysis_job(self, message: dict) -> None:
        Celery("resume_queue", broker=settings.redis_url, backend=settings.redis_url).send_task("worker.tasks.process_analysis_job", args=[message], queue="celery")


queue_service = CeleryQueueService()

