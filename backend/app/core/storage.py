import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Optional

import psutil

from app.core.config import get_settings


SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or f"dataset_{uuid.uuid4().hex[:8]}"


def get_user_storage_dir(user_id: str, subdir: str = "uploads") -> Path:
    settings = get_settings()
    safe_user = re.sub(r"[^a-zA-Z0-9_-]", "", str(user_id))
    if not safe_user:
        raise ValueError("Invalid user identifier for storage")
    target = (settings.storage_path / subdir / safe_user).resolve()
    base = settings.storage_path.resolve()
    if base not in target.parents:
        raise ValueError("Unsafe storage path detected")
    target.mkdir(parents=True, exist_ok=True)
    return target


def save_upload_bytes(user_id: str, filename: str, content: bytes, subdir: str = "uploads") -> Path:
    directory = get_user_storage_dir(user_id, subdir=subdir)
    unique_name = f"{uuid.uuid4().hex}_{sanitize_filename(filename)}"
    path = (directory / unique_name).resolve()
    if directory not in path.parents:
        raise ValueError("Path traversal attempt rejected")
    path.write_bytes(content)
    return path


def delete_file_safely(path_str: Optional[str]) -> bool:
    if not path_str:
        return False
    settings = get_settings()
    try:
        target = Path(path_str).resolve()
        base = settings.storage_path.resolve()
        if base in target.parents and target.exists() and target.is_file():
            target.unlink()
            return True
    except Exception:
        pass
    return False


def check_memory_budget(required_bytes: int) -> tuple[bool, dict]:
    vm = psutil.virtual_memory()
    # Allow up to 40% of currently available RAM for a single dataset load
    safe_budget = int(vm.available * 0.4)
    info = {
        "available_mb": round(vm.available / (1024 * 1024), 2),
        "total_mb": round(vm.total / (1024 * 1024), 2),
        "percent_used": vm.percent,
        "required_mb": round(required_bytes / (1024 * 1024), 2),
    }
    return required_bytes <= max(safe_budget, 256 * 1024 * 1024), info


def cleanup_temp_dir(path: Path) -> None:
    if path.exists() and path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
