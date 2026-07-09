from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "toxic_app_worker",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    # On indique à Celery où trouver les tâches
    include=["app.worker.tasks"] 
)

# Configuration optionnelle pour bien tracker le statut des tâches
celery_app.conf.task_track_started = True