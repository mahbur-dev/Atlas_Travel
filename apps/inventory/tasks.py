"""Scheduled inventory maintenance."""
from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger("atlas.inventory")


@shared_task(name="apps.inventory.tasks.expire_holds")
def expire_holds() -> int:
    from .services import expire_holds as run

    expired = run()
    if expired:
        logger.info("Expired %s inventory holds", expired)
    return expired


@shared_task(name="apps.inventory.tasks.expire_allotments")
def expire_allotments() -> int:
    from .services import expire_allotments as run

    released = run()
    if released:
        logger.info("Released %s allotment nights", released)
    return released
