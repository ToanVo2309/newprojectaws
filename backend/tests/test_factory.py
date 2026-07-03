"""Factory chọn đúng provider theo settings (local vs AWS)."""

from app.core.config import settings
from app.storage.factory import get_storage_service
from app.storage.local import LocalStorageService
from app.queue.factory import get_queue_service
from app.queue.celery_queue import CeleryQueueService


def test_storage_factory_default_local():
    original = settings.storage_provider
    settings.storage_provider = "local"
    try:
        assert isinstance(get_storage_service(), LocalStorageService)
    finally:
        settings.storage_provider = original


def test_queue_factory_default_celery():
    original = settings.queue_provider
    settings.queue_provider = "celery"
    try:
        assert isinstance(get_queue_service(), CeleryQueueService)
    finally:
        settings.queue_provider = original
