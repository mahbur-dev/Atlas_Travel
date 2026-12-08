"""Celery application for Atlas background work."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

app = Celery("atlas")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True, name="atlas.debug_ping")
def debug_ping(self) -> str:
    """Trivial task used by the readiness check and the Phase 01 smoke test."""
    return "pong"
