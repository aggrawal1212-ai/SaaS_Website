"""Optional Celery task entrypoints for media jobs.

The module is safe to import without Celery installed. In local development the
management command `process_media_jobs` executes the same database jobs.
"""
from __future__ import annotations

try:  # pragma: no cover - depends on optional Celery installation
    from celery import shared_task
except Exception:  # pragma: no cover
    shared_task = None


def _run_job(job_id: str) -> dict:
    from .jobs import run_media_job, serialize_media_job
    from .models import MediaJob

    job = MediaJob.objects.get(pk=job_id)
    return serialize_media_job(run_media_job(job))


if shared_task is not None:  # pragma: no cover - exercised only with Celery installed
    @shared_task(name="documents.run_media_job")
    def run_media_job_task(job_id: str) -> dict:
        return _run_job(job_id)
else:
    class _LocalTaskShim:
        def delay(self, job_id: str) -> dict:
            return _run_job(job_id)

    run_media_job_task = _LocalTaskShim()
