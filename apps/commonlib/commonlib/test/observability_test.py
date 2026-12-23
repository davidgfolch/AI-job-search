import json
import os
import subprocess
import sys
import threading

import pytest

from commonlib import observability
from commonlib.console_render import CONSOLE_RECORD
from commonlib.observability import configure_logging, get_app_name, get_logger, log_file_path
from commonlib.terminalColor import stripAnsi
from commonlib.test.observability_fixtures import APP_NAME_ENV, _events, _read, fake_app, log_dir  # noqa: F401 - the fixtures register by being imported here


def test_observability_imports_without_cycle():
    """A fresh interpreter must load both modules; environmentUtil logs lazily to avoid a cycle."""
    code = (
        "from commonlib.observability import configure_logging, get_logger; "
        "from commonlib.environmentUtil import getEnv; "
        "getEnv('PATH')"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


class TestConfiguration:
    def test_configure_logging_is_idempotent(self, log_dir):
        assert configure_logging("test") == "test"
        assert configure_logging("test") == "test"
        assert get_app_name() == "test"

    def test_get_logger_returns_bound_logger(self, log_dir):
        logger = get_logger("test")
        for level in ("info", "error", "debug", "warning", "exception"):
            assert hasattr(logger, level)

    def test_get_logger_binds_module_name(self, log_dir):
        assert get_logger("my.module")._context["module"] == "my.module"

    def test_structlog_configured(self, log_dir):
        import structlog
        configure_logging("test")
        processors = structlog.get_config()["processors"]
        assert any("add_log_level" in str(p) for p in processors)
        assert any(isinstance(p, structlog.processors.ExceptionRenderer) for p in processors)

    @pytest.mark.parametrize("env, expected", [(None, True), ("COMMONLIB_LOG_COLOR", False)])
    def test_color_enabled(self, log_dir, monkeypatch, env, expected):
        if env:
            monkeypatch.setenv(env, "False")
        assert observability.color_enabled() is expected

    @pytest.mark.parametrize("env, value, expected", [
        (None, None, 20),
        ("COMMONLIB_LOG_LEVEL", "30", "30"),
    ])
    def test_log_level(self, log_dir, monkeypatch, env, value, expected):
        monkeypatch.delenv("COMMONLIB_LOG_LEVEL", raising=False)
        if env:
            monkeypatch.setenv(env, value)
        assert observability._env("COMMONLIB_LOG_LEVEL", 20) == expected


class TestAppNameResolution:
    def test_explicit_app_name_wins(self, log_dir):
        assert configure_logging("scrapper") == "scrapper"
        assert get_app_name() == "scrapper"

    def test_default_app_name_without_configuration(self, log_dir):
        assert configure_logging() == "app"

    @pytest.mark.parametrize("env, value", [(APP_NAME_ENV, "fromenv")])
    def test_env_app_name_is_read(self, log_dir, monkeypatch, env, value):
        monkeypatch.setenv(env, value)
        observability._app_name = None
        assert configure_logging() == value

    def test_late_configure_overrides_import_time_default(self, log_dir):
        """A shared module importing first must not win over the entrypoint."""
        assert configure_logging() == "app"
        assert configure_logging("cron") == "cron"
        get_logger("cron.scheduler").info("cron.tick", tick=1)
        assert json.loads(_read(log_file_path("cron")))["logger"] == "cron"

    def test_file_path_follows_app_name(self, log_dir):
        configure_logging("first")
        assert log_file_path() == os.path.join(str(log_dir), "first.jsonl")
        configure_logging("second")
        assert log_file_path() == os.path.join(str(log_dir), "second.jsonl")
        configure_logging("current")
        assert log_file_path("other") == os.path.join(str(log_dir), "other.jsonl")


class TestJsonlRecords:
    def test_log_writes_expected_record(self, log_dir):
        configure_logging("test_jsonl")
        get_logger("test_jsonl.case").info("test.event", key="value", num=42)
        entry = json.loads(_read(log_file_path("test_jsonl")))
        assert (entry["event"], entry["key"], entry["num"], entry["level"], entry["logger"], entry["module"]) == ("test.event", "value", 42, "info", "test_jsonl", "test_jsonl.case")
        assert "timestamp" in entry

    def test_creates_missing_log_dir(self, log_dir):
        assert not log_dir.exists()
        configure_logging("mkdir_test")
        get_logger("mkdir_test.case").info("test.event")
        assert os.path.exists(log_file_path("mkdir_test"))

    def test_exception_records_traceback(self, log_dir):
        configure_logging("exc_test")
        logger = get_logger("exc_test.case")
        try:
            raise ValueError("boom")
        except ValueError:
            logger.exception("test.failed")
        entry = json.loads(_read(log_file_path("exc_test")))
        assert entry["level"] == "error"
        assert "ValueError" in entry["exception"]

    def test_unserializable_values_do_not_raise(self, log_dir):
        configure_logging("obj_test")
        get_logger("obj_test.case").info("test.event", payload=object())
        assert json.loads(_read(log_file_path("obj_test")))["event"] == "test.event"

    def test_records_carry_the_emitting_thread_id(self, log_dir):
        configure_logging("thread_test")
        logger = get_logger("thread_test.case")
        logger.info("test.main")
        worker_ids = []
        worker = threading.Thread(target=lambda: (worker_ids.append(threading.get_ident()), logger.info("test.worker")))
        worker.start()
        worker.join()
        entries = _events(log_file_path("thread_test"))
        assert entries[0]["thread_id"] == threading.get_ident()
        assert entries[1]["thread_id"] == worker_ids[0]
        assert entries[0]["thread_id"] != entries[1]["thread_id"]

    def test_console_level_is_at_most_error_width(self, log_dir, capsys):
        configure_logging("level_fmt", console=CONSOLE_RECORD)
        get_logger("level_fmt.case").warning("test.warn")
        get_logger("level_fmt.case").error("test.error")
        out = stripAnsi(capsys.readouterr().out)
        assert "[warn ]" in out and "[error]" in out and "warning" not in out


class TestStampCallerModule:
    def test_shared_helper_frame_is_skipped(self, fake_app):
        """The app frame wins over the shared helper the record was logged through."""
        result = fake_app.emit({"module": "commonlib.ai.ai_helpers", "event": "jobs.skipped"})
        assert result["module"] == "fake_app"

    def test_bound_name_is_kept_without_an_app_frame(self, log_dir):
        """This test module is skipped like a helper, so the logger's own name survives."""
        configure_logging("fallback")
        get_logger("fallback.case").info("test.event")
        assert _events(log_file_path("fallback"))[0]["module"] == "fallback.case"

    def test_shared_helper_name_is_kept_without_an_app_frame(self, log_dir):
        """A helper called from a test still reports itself, not the test runner."""
        configure_logging("helper_case")
        get_logger("commonlib.stopWatch").info("job.result", duration=1.0)
        assert _events(log_file_path("helper_case"))[0]["module"] == "commonlib.stopWatch"

    def test_entry_script_does_not_win(self, fake_app):
        """`__main__` above an app frame must not become the module."""
        assert observability.STACK_STOP_MODULES == frozenset({"__main__"})
        assert fake_app.emit({"module": "commonlib.ai.ai_helpers"})["module"] != "__main__"
