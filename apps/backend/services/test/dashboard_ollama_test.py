from unittest.mock import MagicMock, patch

import services.dashboard_ollama as ollama

HOST = "http://host.docker.internal:11434"
LAN = "http://192.168.1.139:11434"


def _env(key, default=None):
    values = {
        "AI_ENRICH_OLLAMA_BASE_URL": HOST + "/",
        "AI_ENRICH_LLM_BACKEND": "ollama",
        "AI_ENRICHSKILL_OLLAMA_BASE_URL": "auto",
        "AI_ENRICHSKILL_BACKEND": "ollama",
    }
    return values.get(key, default)


def _repo(usages):
    repo = MagicMock()
    repo.read_usage.side_effect = lambda module, window_seconds=None: usages[module]
    return repo


USAGES = {
    "aienrich": {
        "active": [],
        "servers": [{"url": HOST, "requests": 3, "active": False, "lastUsedAt": "2026-01-01T10:00:00Z"}],
        "lastServer": HOST,
        "lastUsedAt": "2026-01-01T10:00:00Z",
    },
    "aienrichskill": {
        "active": [LAN],
        "servers": [
            {"url": LAN, "requests": 1, "active": True, "lastUsedAt": "2026-01-01T10:01:00Z"},
            {"url": HOST, "requests": 2, "active": False, "lastUsedAt": "2026-01-01T09:00:00Z"},
        ],
        "lastServer": LAN,
        "lastUsedAt": "2026-01-01T10:01:00Z",
    },
}


@patch("services.dashboard_ollama._probe_url", side_effect=lambda url: url in (HOST, LAN))
@patch("services.dashboard_ollama._discover_ollama_lan_urls", return_value=[LAN])
@patch("services.dashboard_ollama.get_last_ollama_server", return_value={"url": HOST, "ip": "192.168.65.254", "is_lan": False})
@patch("services.dashboard_ollama.getEnvFile", side_effect=_env)
@patch("services.dashboard_ollama.is_server_disabled", return_value=False)
def test_observability_lists_servers_and_which_modules_use_them(_disabled, _env, _last, _lan, _probe):
    result = ollama.get_ollama_observability(repository=_repo(USAGES))
    servers = {server["url"]: server for server in result["servers"]}
    assert set(servers) == {HOST, LAN}
    assert servers[HOST]["reachable"] is True
    assert servers[HOST]["busy"] is False
    assert servers[HOST]["activeModules"] == []
    assert servers[HOST]["usedBy"] == ["aienrich", "aienrichskill"]
    assert servers[LAN]["busy"] is True
    assert servers[LAN]["isLan"] is True
    assert servers[LAN]["activeModules"] == ["aienrichskill"]
    modules = {module["name"]: module for module in result["modules"]}
    assert modules["aienrich"]["configuredUrl"] == HOST
    assert modules["aienrich"]["usesOllama"] is True
    assert modules["aienrichskill"]["configuredUrl"] is None
    assert modules["aienrichskill"]["activeServers"] == [LAN]


@patch("services.dashboard_ollama._probe_url", side_effect=lambda url: url == HOST)
@patch("services.dashboard_ollama._discover_ollama_lan_urls", return_value=[])
@patch("services.dashboard_ollama.get_last_ollama_server", return_value={"url": HOST, "ip": "192.168.65.254", "is_lan": False})
@patch("services.dashboard_ollama.getEnvFile", side_effect=_env)
@patch("services.dashboard_ollama.is_server_disabled", side_effect=lambda url: url == HOST)
def test_observability_marks_disabled_servers_and_filters_dead_local_aliases(_disabled, _env, _last, _lan, _probe):
    result = ollama.get_ollama_observability(repository=_repo(USAGES))
    servers = {server["url"]: server for server in result["servers"]}
    assert servers[HOST]["disabled"] is True
    assert "http://localhost:11434" not in servers
    assert "http://ollama:11434" not in servers


@patch("services.dashboard_ollama._probe_url", side_effect=lambda url: url == LAN)
@patch("services.dashboard_ollama._discover_ollama_lan_urls", return_value=[LAN])
@patch("services.dashboard_ollama.get_last_ollama_server", return_value={})
@patch("services.dashboard_ollama.getEnvFile", side_effect=_env)
@patch("services.dashboard_ollama.is_server_disabled", return_value=False)
def test_observability_keeps_unreachable_explicit_servers(_disabled, _env, _last, _lan, _probe):
    result = ollama.get_ollama_observability(repository=_repo(USAGES))
    servers = {server["url"]: server for server in result["servers"]}
    assert servers[HOST]["reachable"] is False
    assert len(result["modules"]) == 2


def test_probe_url_handles_success_and_errors():
    resp = MagicMock()
    resp.status = 200
    with patch("services.dashboard_ollama.urllib.request.urlopen") as mock_open:
        mock_open.return_value.__enter__.return_value = resp
        assert ollama._probe_url(HOST) is True
    with patch("services.dashboard_ollama.urllib.request.urlopen", side_effect=OSError("down")):
        assert ollama._probe_url(HOST) is False
