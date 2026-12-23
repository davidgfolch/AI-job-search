import pytest

from commonlib.ollama.ollama_parallel import DEFAULT_MAX_PARALLEL, get_ollama_max_parallel


@pytest.mark.parametrize("value, expected", [
    (None, DEFAULT_MAX_PARALLEL),
    ("auto", DEFAULT_MAX_PARALLEL),
    ("1", 1),
    ("3", 3),
    ("0", 1),
    ("bogus", DEFAULT_MAX_PARALLEL),
])
def test_get_ollama_max_parallel(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("COMMONLIB_OLLAMA_MAX_PARALLEL", raising=False)
    else:
        monkeypatch.setenv("COMMONLIB_OLLAMA_MAX_PARALLEL", value)
    assert get_ollama_max_parallel() == expected
