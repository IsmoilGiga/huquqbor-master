"""Ixtiyoriy: Celery + Redis (TZ arxitekturasi). CELERY_BROKER_URL berilmasa `manage.py run_scheduler` ishlatiladi."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "root.settings")
app = Celery("huquqbor")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.beat_schedule = {"run-all-every-minute": {"task": "huquqbor.run_all", "schedule": 60.0}}


@app.task(name="huquqbor.run_all")
def run_all_task():
    from app.services.tasks import run_all
    return run_all()
