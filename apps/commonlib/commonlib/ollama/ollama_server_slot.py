"""Per-server inference slots for the Ollama-backed workers.

One request per Ollama server at a time, shared across processes through lock
files in the activity directory, so a busy server is skipped in favour of the
next idle enabled one and two idle servers can serve two jobs in parallel.
"""
import hashlib
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from commonlib.file_lock import try_lock, unlock
from commonlib.observability import get_logger
from commonlib.ollama.ollama_activity import activity_dir

logger = get_logger("commonlib.ollama.ollama_server_slot")

SERVER_LOCK_PREFIX = "ollama_server_"


def _server_lock_path(url: str) -> Path:
    key = (url or "").strip().rstrip("/").lower()
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]
    return activity_dir() / f"{SERVER_LOCK_PREFIX}{digest}.lock"


@contextmanager
def server_slot(url: str) -> Iterator[bool]:
    """Hold one in-flight slot for `url`, or yield False when the server is busy."""
    fd = None
    acquired = False
    try:
        path = _server_lock_path(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        acquired = try_lock(fd, shared=False)
    except OSError as exc:
        logger.debug("ollama.server_slot.unavailable", error=str(exc), base_url=url)
        acquired = True
    try:
        yield acquired
    finally:
        if fd is not None:
            if acquired:
                unlock(fd)
            os.close(fd)
