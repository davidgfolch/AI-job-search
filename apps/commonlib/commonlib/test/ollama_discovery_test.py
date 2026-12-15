from unittest.mock import MagicMock, patch

from commonlib import ollama_discovery


def test_discovery_status_reports_the_resolved_server():
    with patch('commonlib.ollama_discovery.resolve_ollama_url', return_value='http://lan:11434') as resolve, \
         patch('commonlib.ollama_discovery._candidate_urls', return_value=('http://configured:11434',)), \
         patch('commonlib.ollama_discovery._host_ip', return_value='1.2.3.4'), \
         patch('commonlib.ollama_discovery._is_lan_url', return_value=True), \
         patch('commonlib.ollama_discovery.get_last_ollama_server', return_value={'url': 'http://lan:11434', 'ip': '1.2.3.4', 'is_lan': True}):
        status = ollama_discovery.discovery_status('http://configured:11434')

    resolve.assert_called_once()
    assert status['resolvedUrl'] == 'http://lan:11434'
    assert status['reachable'] is True
    assert status['serverIp'] == '1.2.3.4'
    assert status['isLan'] is True
    assert status['lastKnownUrl'] == 'http://lan:11434'


def test_discovery_status_reports_unreachable_when_nothing_answers():
    log = MagicMock()
    with patch('commonlib.ollama_discovery.resolve_ollama_url', return_value=None), \
         patch('commonlib.ollama_discovery._candidate_urls', return_value=()), \
         patch('commonlib.ollama_discovery.get_last_ollama_server', return_value=None):
        status = ollama_discovery.discovery_status(None, log=log)

    assert status['reachable'] is False
    assert status['serverIp'] is None
    assert status['isLan'] is False
    assert status['candidates'] == []


def test_maybe_persist_skips_auto_and_empty_config():
    with patch('commonlib.ollama_discovery.getEnvFile', side_effect=['auto', '']):
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False


def test_maybe_persist_leaves_a_reachable_custom_value_alone():
    with patch('commonlib.ollama_discovery.getEnvFile', return_value='http://mine:11434'), \
         patch('commonlib.ollama_discovery._candidate_urls', return_value=('http://configured:11434',)), \
         patch('commonlib.ollama_discovery._ping_url', return_value=True), \
         patch('commonlib.ollama_discovery.setEnv') as set_env:
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434') is False
    set_env.assert_not_called()


def test_maybe_persist_writes_a_stale_configured_url():
    log = MagicMock()
    with patch('commonlib.ollama_discovery.getEnvFile', return_value='http://old:11434'), \
         patch('commonlib.ollama_discovery._candidate_urls', return_value=('http://old:11434',)), \
         patch('commonlib.ollama_discovery._ping_url', return_value=False), \
         patch('commonlib.ollama_discovery.setEnv') as set_env:
        assert ollama_discovery.maybe_persist_discovered_url('AI_K', None, 'http://lan:11434', log=log) is True

    set_env.assert_called_once_with('AI_K', 'http://lan:11434')
    log.info.assert_called_once()
    assert log.info.call_args.args[0] == 'ollama.discovery_persisted'
