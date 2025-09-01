from __future__ import annotations

import datetime as dt
import logging
from contextlib import contextmanager

from celery import shared_task
from django.conf import settings
from django.utils import timezone
import redis

from ..models import MailboxAccount, EmailMessage
from ..services.sync import sync_mailbox

logger = logging.getLogger(__name__)


def _redis() -> redis.Redis:
    return redis.from_url(settings.CELERY_BROKER_URL)


@contextmanager
def single_instance_lock(key: str, ttl: int = 9):
    r = _redis()
    acquired = r.set(name=key, value="1", nx=True, ex=ttl)
    try:
        if acquired:
            yield True
        else:
            yield False
    finally:
        if acquired:
            r.delete(key)


@shared_task
def sync_mailbox_periodic():
    with single_instance_lock("sync_mailbox_running", ttl=max(1, int(settings.POLL_INTERVAL_SECONDS) - 1)) as ok:
        if not ok:
            logger.info("sync_mailbox_periodic: skipped due to lock")
            return {"skipped": True}
        acc = MailboxAccount.objects.order_by("id").first()
        if not acc:
            return {"status": "no-account"}
        stats = sync_mailbox(acc)
        return {"status": "ok", **stats}


@shared_task
def retention_cleanup_periodic():
    days = int(getattr(settings, "EMAIL_RETENTION_DAYS", 365))
    cutoff = timezone.now() - dt.timedelta(days=days)
    qs = EmailMessage.objects.filter(received_at__lt=cutoff)
    deleted = qs.count()
    qs.delete()
    return {"deleted_messages": deleted}

