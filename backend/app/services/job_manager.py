import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional


class JobManager:
    """In-process background task tracker with progress & cooperative cancellation."""

    def __init__(self):
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def create_job(self, user_id: str, job_type: str, dataset_id: Optional[str] = None) -> str:
        job_id = str(uuid.uuid4())
        with self._lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "user_id": user_id,
                "dataset_id": dataset_id,
                "job_type": job_type,
                "status": "pending",
                "progress": 0,
                "message": "Queued",
                "result": None,
                "error": None,
                "cancelled": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        return job_id

    def update_job(self, job_id: str, status: str, progress: int, message: str, result: Any = None, error: Optional[str] = None):
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            job["status"] = status
            job["progress"] = progress
            job["message"] = message
            job["updated_at"] = datetime.now(timezone.utc).isoformat()
            if result is not None:
                job["result"] = result
            if error is not None:
                job["error"] = error

    def cancel_job(self, job_id: str, user_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job["user_id"] != user_id:
                return False
            job["cancelled"] = True
            if job["status"] in {"pending", "running"}:
                job["status"] = "cancelled"
                job["message"] = "Cancelled by user"
            return True

    def is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(job_id)
            return bool(job and job["cancelled"])

    def get_job(self, job_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job["user_id"] != user_id:
                return None
            return dict(job)

    def list_user_jobs(self, user_id: str) -> list[Dict[str, Any]]:
        with self._lock:
            return [dict(j) for j in self._jobs.values() if j["user_id"] == user_id][-20:]


job_manager = JobManager()
