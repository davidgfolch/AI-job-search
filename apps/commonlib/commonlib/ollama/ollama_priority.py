"""Cross-process priority marker for the Ollama-backed workers.

`aiEnrich` holds this marker for a whole enrichment batch, not only during a
single model request, so `aiEnrichSkill` yields on every Ollama server while
`aiEnrich` has work (including between jobs and while waiting for a free slot).
"""
import json
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from commonlib.observability import get_logger
from commonlib.ollama.ollama_activity import activity_dir

logger = get_logger("commonlib.ollama.ollama_priority")
REFRESH_SECONDS = 10


def priority_path(owner: str) -> Path:
    return activity_dir() / f"priority_{owner}.json"


def _write(path: Path, owner: str, busy: bool) -> None:
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"busy": busy, "updated_at": time.time(), "owner": owner}))
        os.replace(tmp, path)
    except OSError as exc:
        logger.debug("ollama.priority.write_failed", error=str(exc))


@contextmanager
def priority_activity(owner: str = "aiEnrich"):
    """Keep `owner` marked busy until the block ends, refreshing every 10 seconds."""
    path = priority_path(owner)
    stop = threading.Event()
    _write(path, owner, True)

    def heartbeat():
        while not stop.wait(REFRESH_SECONDS):
            _write(path, owner, True)

    thread = threading.Thread(target=heartbeat, daemon=True, name=f"priority-{owner}")
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=1)
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            logger.debug("ollama.priority.remove_failed", error=str(exc))
