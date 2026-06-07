"""
Simple JSON file-backed session store.
Survives server restarts. Each session is one JSON file under
docs/conversations/.sessions/<transcript_id>.json
"""
import json
from pathlib import Path
from typing import Any, Optional

from app.config import settings


def _sessions_dir() -> Path:
    d = settings.output_path / ".sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(key: str, data: Any) -> None:
    path = _sessions_dir() / f"{key}.json"
    if hasattr(data, "model_dump"):
        payload = data.model_dump()
    else:
        payload = data
    path.write_text(json.dumps(payload, default=str))


def load(key: str) -> Optional[dict]:
    path = _sessions_dir() / f"{key}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def delete(key: str) -> None:
    path = _sessions_dir() / f"{key}.json"
    if path.exists():
        path.unlink()
