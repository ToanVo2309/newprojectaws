"""SQS consumer entrypoint (chạy trên EC2 khi QUEUE_PROVIDER=sqs).

Vòng lặp long-poll SQS, xử lý từng message bằng run_analysis dùng chung.
- Thành công (completed/skipped) → xóa message khỏi queue.
- Thất bại → KHÔNG xóa; message hết visibility timeout sẽ hiện lại và được nhận lại;
  sau maxReceiveCount (cấu hình redrive policy ở tầng SQS) sẽ tự chuyển sang DLQ.

Chạy: python -m worker.sqs_consumer
"""

import json
import logging
import signal

from app.core.aws import get_sqs_client
from app.core.config import settings
from app.core.logging import setup_logging
from worker.tasks import run_analysis

logger = logging.getLogger(__name__)

_running = True


def _stop(signum, frame):
    global _running
    logger.info("Received signal %s, shutting down after current poll...", signum)
    _running = False


def _handle_message(message: dict) -> None:
    body = json.loads(message["Body"])
    run_analysis(body)


def main() -> None:
    setup_logging()
    if not settings.sqs_queue_url:
        raise RuntimeError("SQS_QUEUE_URL is required to run the SQS consumer")

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    client = get_sqs_client()
    logger.info("SQS consumer started, polling %s", settings.sqs_queue_url)

    while _running:
        response = client.receive_message(
            QueueUrl=settings.sqs_queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,  # long polling
        )
        messages = response.get("Messages", [])
        for message in messages:
            try:
                _handle_message(message)
            except Exception:
                # Lỗi đã ghi DB trong run_analysis. Không xóa message -> SQS redrive DLQ.
                logger.exception("Message processing failed, leaving for redrive/DLQ")
                continue
            client.delete_message(
                QueueUrl=settings.sqs_queue_url,
                ReceiptHandle=message["ReceiptHandle"],
            )

    logger.info("SQS consumer stopped")


if __name__ == "__main__":
    main()
