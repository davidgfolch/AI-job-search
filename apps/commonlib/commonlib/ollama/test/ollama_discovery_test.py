from unittest.mock import MagicMock, patch

from commonlib.ollama import ollama_discovery


def test_list_available_ollama_urls_deduplicates_and_marks_lan():
    log = MagicMock()
    with patch('commonlib.ollama.ollama_discovery.OLLAMA_DISCOVERY_ENABLED', True), \
         patch('commonlib.ollama.ollama_discovery.get_local_ip', return_value='192.168.1.10'), \
         patch('commonlib.ollama.ollama_discovery.verify_ollama', side_effect=lambda host, port, timeout: host != '192.168.1.99'), \
         patch('commonlib.ollama.ollama_discovery.discover_ollama_hosts', return_value=['192.168.1.10', '192.168.1.20', '192.168.1.99']):
        found = ollama_discovery.list_available_ollama_urls(log=log)

    urls = {s['url'] for s in found}
    assert urls == {'http://127.0.0.1:11434', 'http://192.168.1.10:11434', 'http://host.docker.internal:11434', 'http://192.168.1.20:11434'}
    assert [s['url'] for s in found if s['isLan']] == ['http://192.168.1.20:11434']
    log.info.assert_called_once()


def test_list_available_ollama_urls_marks_disabled_servers(monkeypatch):
    monkeypatch.setattr("commonlib.ollama.ollama_server_registry.getEnvList", lambda _key: ("192.168.1.20",))
    with patch('commonlib.ollama.ollama_discovery.OLLAMA_DISCOVERY_ENABLED', True), \
         patch('commonlib.ollama.ollama_discovery.get_local_ip', return_value='192.168.1.10'), \
         patch('commonlib.ollama.ollama_discovery.verify_ollama', side_effect=lambda host, port, timeout: True), \
         patch('commonlib.ollama.ollama_discovery.discover_ollama_hosts', return_value=['192.168.1.10', '192.168.1.20']):
        found = ollama_discovery.list_available_ollama_urls(log=MagicMock())

    disabled = {s['url'] for s in found if s['disabled']}
    enabled = {s['url'] for s in found if not s['disabled']}
    assert disabled == {'http://192.168.1.20:11434'}
    assert enabled == {'http://127.0.0.1:11434', 'http://192.168.1.10:11434', 'http://host.docker.internal:11434'}


def test_discovery_status_reports_the_resolved_server():
    with patch('commonlib.ollama.ollama_discovery.resolve_ollama_url', return_value='http://lan:11434') as resolve, \
         patch('commonlib.ollama.ollama_discovery._candidate_urls', return_value=('http://configured:11434',)), \
         patch('commonlib.ollama.ollama_discovery._host_ip', return_value='1.2.3.4'), \
         patch('commonlib.ollama.ollama_discovery._is_lan_url', return_value=True), \
         patch('commonlib.ollama.ollama_discovery.get_last_ollama_server', return_value={'url': 'http://lan:11434', 'ip': '1.2.3.4', 'is_lan': True}):
        status = ollama_discovery.discovery_status('http://configured:11434')

    resolve.assert_called_once()
    assert status['resolvedUrl'] == 'http://lan:11434'
    assert status['reachable'] is True
    assert status['serverIp'] == '1.2.3.4'
    assert status['isLan'] is True
    assert status['lastKnownUrl'] == 'http://lan:11434'


def test_discovery_status_reports_unreachable_when_nothing_answers():
    log = MagicMock()
    with patch('commonlib.ollama.ollama_discovery.resolve_ollama_url', return_value=None), \
         patch('commonlib.ollama.ollama_discovery._candidate_urls', return_value=()), \
         patch('commonlib.ollama.ollama_discovery.get_last_ollama_server', return_value=None):
        status = ollama_discovery.discovery_status(None, log=log)

    assert status['reachable'] is False
    assert status['serverIp'] is None
    assert status['isLan'] is False
    assert status['candidates'] == []


def test_maybe_persist_skips_auto_and_empty_config():
    with patch('commonlib.ollama.ollama_discovery.getEnvFile', side_effect=['auto', '']):
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False


def test_maybe_persist_leaves_a_reachable_custom_value_alone():
    with patch('commonlib.ollama.ollama_discovery.getEnvFile', return_value='http://mine:11434'), \
         patch('commonlib.ollama.ollama_discovery._candidate_urls', return_value=('http://configured:11434',)), \
         patch('commonlib.ollama.ollama_discovery._ping_url', return_value=True), \
         patch('commonlib.ollama.ollama_discovery.setEnv') as set_env:
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False
    set_env.assert_not_called()


def test_maybe_persist_writes_a_stale_configured_url():
    log = MagicMock()
    with patch('commonlib.ollama.ollama_discovery.getEnvFile', return_value='http://old:11434'), \
         patch('commonlib.ollama.ollama_discovery._candidate_urls', return_value=('http://old:11434',)), \
         patch('commonlib.ollama.ollama_discovery._ping_url', return_value=False), \
         patch('commonlib.ollama.ollama_discovery.setEnv') as set_env:
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434', log=log) is True

    set_env.assert_called_once_with('AI_K', 'http://lan:11434')
    log.info.assert_called_once()
    assert log.info.call_args.args[0] == 'ollama.discovery_persisted'
