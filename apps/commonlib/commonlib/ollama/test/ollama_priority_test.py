from commonlib.ollama.ollama_activity import is_busy
from commonlib.ollama.ollama_priority import priority_activity, priority_path


def test_priority_activity_marks_owner_busy_until_exit(monkeypatch, tmp_path):
    monkeypatch.setenv("COMMONLIB_OLLAMA_ACTIVITY_DIR", str(tmp_path))
    assert is_busy(owner="aiEnrich") is False
    with priority_activity("aiEnrich"):
        assert priority_path("aiEnrich").exists()
        assert is_busy(owner="aiEnrich") is True
        assert is_busy(owner="aiEnrichSkill") is False
    assert is_busy(owner="aiEnrich") is False
    assert not priority_path("aiEnrich").exists()


def test_priority_activity_removes_marker_on_error(monkeypatch, tmp_path):
    monkeypatch.setenv("COMMONLIB_OLLAMA_ACTIVITY_DIR", str(tmp_path))
    try:
        with priority_activity("aiEnrich"):
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert is_busy(owner="aiEnrich") is False
