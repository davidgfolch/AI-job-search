from commonlib.ollama.ollama_server_slot import server_slot


def test_server_slot_allows_one_holder_per_server(monkeypatch, tmp_path):
    monkeypatch.setenv("COMMONLIB_OLLAMA_ACTIVITY_DIR", str(tmp_path))
    with server_slot("http://a:11434") as first:
        assert first is True
        with server_slot("http://a:11434") as second:
            assert second is False
        with server_slot("http://b:11434") as other:
            assert other is True
    with server_slot("http://a:11434") as again:
        assert again is True
