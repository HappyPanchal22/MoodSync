"""
app/worker/celery_app.py - Celery Application Configuration

Creates and configures the Celery application instance.
This is the entry point for all background task processing.

Celery needs two Redis connections:
- broker_url: where FastAPI pushes tasks (the to-do list)
- result_backend: where workers store task results (the done list)

We use Redis database 1 for Celery (database 0 is for caching/rate limiting)
to keep concerns separated even though it's the same Redis instance.
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

# Redis database 0 = caching and rate limiting (Day 4)
# Redis database 1 = Celery broker and results (Day 5)
BROKER_URL = settings.redis_url.replace("/0", "/1")
RESULT_BACKEND = settings.redis_url.replace("/0", "/2")

celery_app = Celery(
    "moodsync",
    broker=BROKER_URL,
    backend=RESULT_BACKEND,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    # Serialize tasks as JSON — human readable, language agnostic
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],

    # Timezone
    timezone="UTC",
    enable_utc=True,

    # Task result expiry — keep results for 1 hour then auto-delete
    result_expires=3600,

    # Retry failed tasks automatically, up to 3 times
    task_max_retries=3,

    # How long before a task is considered failed (5 minutes)
    task_soft_time_limit=300,

    # Worker settings
    worker_prefetch_multiplier=1,
    # Prefetch of 1 means: worker only takes one task at a time.
    # Default is 4 (worker grabs 4 tasks at once). For ML tasks
    # that are memory-intensive, grabbing 1 at a time prevents
    # memory overflow.

    task_acks_late=True,
    # Acknowledge task AFTER completion, not before.
    # Default: acknowledge when received (if worker crashes mid-task,
    # task is lost). With acks_late: if worker crashes, task goes back
    # to queue and another worker picks it up.
)
