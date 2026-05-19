"""
app/api/routes/listening.py - Listening history endpoints.

POST /api/listening/play  — record a song play (async, instant response)
GET  /api/listening/tasks/{task_id} — check background task status
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.api.dependencies import get_current_user
from app.models.models import User
from app.worker.tasks import process_listening_event

router = APIRouter(prefix="/api/listening", tags=["listening"])


class PlayEvent(BaseModel):
    song_id: UUID
    mood: str = "unknown"
    source: str = "recommendation"


class PlayEventResponse(BaseModel):
    status: str
    task_id: str
    message: str


@router.post("/play", response_model=PlayEventResponse)
async def record_play(
    event: PlayEvent,
    current_user: User = Depends(get_current_user),
):
    """
    Records that the authenticated user played a song.

    This endpoint returns instantly — the actual DB write and taste
    profile update happen asynchronously via Celery. The user's next
    request doesn't need to wait for background processing to complete.

    This is the core async pattern: acknowledge immediately, process later.
    """
    task = process_listening_event.delay(
        user_id=str(current_user.id),
        song_id=str(event.song_id),
        context={"mood": event.mood, "source": event.source},
    )

    return PlayEventResponse(
        status="queued",
        task_id=task.id,
        message="Play event recorded. Taste profile updating in background.",
    )


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    Polls the status of a background task by its ID.

    States:
        PENDING  — task queued, not yet picked up by a worker
        STARTED  — worker picked it up, currently running
        SUCCESS  — completed successfully, result available
        FAILURE  — failed, error details in result
        RETRY    — failed once, being retried
    """
    from app.worker.celery_app import celery_app

    task = celery_app.AsyncResult(task_id)

    response = {
        "task_id": task_id,
        "status": task.status,
    }

    if task.status == "SUCCESS":
        response["result"] = task.result
    elif task.status == "FAILURE":
        response["error"] = str(task.result)

    return response
