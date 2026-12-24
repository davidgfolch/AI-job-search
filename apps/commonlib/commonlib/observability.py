"""Shared structured logging for every app in the monorepo.

One structlog configuration serves all modules. Each app calls
`configure_logging("<app>")` from its entrypoint, before any `get_logger()` call, so
that its JSONL file is named after the app rather than the provisional default. The
provisional default is unavoidable because shared modules such as
`commonlib.sql.query_executor` build their logger at import time, which happens before
the entrypoint runs. The writer therefore resolves the app name on every record, so an
explicit `configure_logging()` always wins no matter when it is called.

Records are JSON lines with a dotted `domain.action` event name and `key=value`
fields. Callers never interpolate into the event name and never pass f-strings, so
records stay queryable:

    logger.warning("job.retry", attempt=2, delay=3, base_url=url)

Console output goes to stdout, and every record is mirrored to a JSONL file under
`COMMONLIB_LOG_DIR` named after the app. Configuration environment variables, all shared with
`commonlib.log.log_writer`; the `AI_ENRICH_*` names predate the modules that share this
library and are read as deprecated aliases.

| Variable | Default | Meaning |
|---|---|---|
| `COMMONLIB_LOG_LEVEL` | `20` | 10=DEBUG, 20=INFO, 30=WARNING, 40=ERROR |
| `COMMONLIB_LOG_COLOR` | `True` | Colored console output instead of raw JSON on stdout |
| `COMMONLIB_LOG_DIR` | `data/logs` | Directory holding the JSONL files |
| `COMMONLIB_LOG_APP_NAME` | `app` | Provisional app name, used until an entrypoint sets one |
| `COMMONLIB_LOG_CONSOLE_MODE` | `record` | `record` renders each record, `message` prints only `console=` text |

## Two console modes

An app that wants a human console keeps the structured records for its JSONL and
passes the text to print through the `console` field:

    logger.info("scraper.page_loaded", page=3, total=10,
                console=green(f"{timestamp} - Starting page 3 of 10"))

`CONSOLE_RECORD` (the default) renders every record on stdout, while
`CONSOLE_MESSAGE` prints only the `console=` text and keeps the rest file-only, which
is how the scrapper shows its old-style output while the JSONL keeps every structured
record. Both live in `commonlib.console_render`; see that module for the details.

The mode is resolved on every record, not when structlog is configured, so an
entrypoint can select it after a shared module already logged. `COMMONLIB_LOG_LEVEL` is read when
structlog is configured and structlog freezes it on the first log call of each logger,
so an entrypoint must call `configure_logging()` before any other module logs.

## Which module a record belongs to

`module` names the app module that logged, not the shared helper that emitted the
record, so a helper in commonlib used by several workers stays attributable. A commonlib
or structlog frame means a shared component logged, so the walk continues to the first
frame outside both; the name bound by `get_logger()` is only the fallback for a record
with no app frame above it. Passing `module=` as a log field is therefore a bug, since it
overwrites the value (hence `source_module` in `dashboard_repository`). `job_id` is bound
once per unit of work with `job_log_context`, so records emitted by shared helpers such as
`commonlib.sql.query_executor` carry the same id as the call sites around them.

`thread_id` is stamped on every record from `threading.get_ident()`, so parallel workers
can be told apart in the log stream; the console renderer shows it as a prefix after the
level.
"""
import os
import sys
import threading

import structlog

from commonlib.console_render import CONSOLE_MESSAGE, color_enabled  # noqa: F401 - re-exported: apps/scrapper/scrapper/main.py and the observability tests import them from here
from commonlib.console_render import render_console, set_console_mode, split_console_text
from commonlib.environmentUtil import getEnv
from commonlib.log.log_context import job_log_context, keyword_log_context  # noqa: F401 - re-exported: call sites take the entry point as this module
from commonlib.log.log_writer import get_log_dir, make_jsonl_writer
from commonlib.remote_log_writer import remote_log_processor

DEFAULT_LOG_LEVEL = 20
DEFAULT_APP_NAME = "app"

STACK_SKIP_PREFIXES = ("structlog", "commonlib.", "_pytest", "pluggy.", "unittest.", "pytest")
# The entry script. Reached from a test runner above every skipped frame, and from an app
# entrypoint when a record is logged at top level, where the `get_logger()` name is already
# the right answer. Either way the walk ends here with no caller found.
STACK_STOP_MODULES = frozenset({"__main__"})

_app_name: str | None = None
_configured = False


def _env(key: str, default):
    value = getEnv(key, None)
    return default if value is None or value == "" else value


def get_app_name() -> str:
    return _app_name or _env("COMMONLIB_LOG_APP_NAME", DEFAULT_APP_NAME)


def log_file_path(app_name: str | None = None) -> str:
    return os.path.join(get_log_dir(), f"{app_name or get_app_name()}.jsonl")


def _stamp_app_name(event_dict: dict) -> None:
    event_dict["logger"] = get_app_name()


def _caller_module() -> str | None:
    """Return the first frame outside `structlog` and `commonlib`, or None."""
    frame = sys._getframe(1)
    while frame is not None:
        name = frame.f_globals.get("__name__", "")
        if name in STACK_STOP_MODULES:
            return None
        if not name.startswith(STACK_SKIP_PREFIXES):
            return name
        frame = frame.f_back
    return None


def stamp_caller_module(logger, method_name, event_dict: dict) -> dict:  # noqa: ARG001 - structlog processor signature
    """Stamp the calling app module as `module`, overriding the logger's own name.

    `commonlib.terminalUtil.consoleTimer` called from `aiEnrich.pipeline` stamps
    `aiEnrich.pipeline`, so a record is attributable to the worker that produced it and
    not to whichever shared helper happened to log it. A record with no app frame above
    it (a helper called straight from a test) keeps the name bound by `get_logger()`,
    because skipping the test-runner frames makes the walk fall through to it.
    """
    caller = _caller_module()
    if caller:
        event_dict["module"] = caller
    return event_dict


def stamp_thread_id(logger, method_name, event_dict: dict) -> dict:  # noqa: ARG001 - structlog processor signature
    """Stamp the id of the thread that emitted the record."""
    event_dict.setdefault("thread_id", threading.get_ident())
    return event_dict


def configure_logging(app_name: str | None = None, console: str | None = None) -> str:
    """Configure structlog once and name the JSONL output after `app_name`.

    Safe to call repeatedly and safe to call after shared modules have already built
    their loggers: only the first call configures structlog, later calls just re-point
    the writer and the console mode, and both are read per record. Returns the
    effective app name.

    `console` selects the mode, `CONSOLE_RECORD` (default) or `CONSOLE_MESSAGE`.
    """
    global _app_name, _configured
    if app_name:
        _app_name = app_name
    if console:
        set_console_mode(console)
    if _configured:
        return get_app_name()
    _configured = True
    level = int(_env("COMMONLIB_LOG_LEVEL", DEFAULT_LOG_LEVEL))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            stamp_caller_module,
            stamp_thread_id,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", key="timestamp"),
            structlog.processors.format_exc_info,
            structlog.processors.dict_tracebacks,
            split_console_text,
            make_jsonl_writer(log_file_path, _stamp_app_name),
            remote_log_processor,
            render_console,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    return get_app_name()


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """Return a logger that falls back to `name` in its `module` field.

    The name is bound explicitly because `structlog.get_logger(name)` passes it to
    the logger factory, and `PrintLoggerFactory` discards it. `stamp_caller_module` normally
    replaces it with the calling app module, so this is the value used only when the
    record has no app frame above it.
    """
    configure_logging()
    return structlog.get_logger().bind(module=name)


def log_batch_inference_start(logger, *, batch_size: int, batch_type: str, current: int | None = None, total: int | None = None) -> None:
    """Log the start of one model call, with item progress when the caller knows it."""
    progress = {"current": current, "total": total} if total is not None else {}
    logger.info("batch.inference_start", batch_size=batch_size, type=batch_type, **progress)

