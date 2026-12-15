"""Tests for connection_discovery: candidate probing and host resolution."""
import pytest
from unittest.mock import patch
from commonlib.sql import connection_discovery


class TestTryTargets:
    def test_small_range_first_host(self):
        with patch('commonlib.sql.connection_discovery._probe_mysql'):
            assert connection_discovery._try_targets(["10.0.0.1", "10.0.0.2"], False) == "10.0.0.1"

    def test_small_range_second_host(self):
        with patch('commonlib.sql.connection_discovery._probe_mysql', side_effect=[Exception("fail"), None]):
            assert connection_discovery._try_targets(["10.0.0.1", "10.0.0.2"], False) == "10.0.0.2"

    def test_small_range_none_reachable(self):
        with patch('commonlib.sql.connection_discovery._probe_mysql', side_effect=Exception("fail")):
            assert connection_discovery._try_targets(["10.0.0.1"], False) is None

    def test_large_range_uses_discovery(self):
        targets = [f"10.0.0.{i}" for i in range(15)]
        with patch('commonlib.network.mysql_discovery.discover_mysql_hosts', return_value=["10.0.0.1"]), \
             patch('commonlib.network.mysql_discovery.verify_mysql', return_value=True):
            assert connection_discovery._try_targets(targets, False) == "10.0.0.1"

    def test_large_range_no_open_hosts(self):
        targets = [f"10.0.0.{i}" for i in range(15)]
        with patch('commonlib.network.mysql_discovery.discover_mysql_hosts', return_value=[]):
            assert connection_discovery._try_targets(targets, False) is None

    def test_large_range_host_not_verified(self):
        targets = [f"10.0.0.{i}" for i in range(15)]
        with patch('commonlib.network.mysql_discovery.discover_mysql_hosts', return_value=["10.0.0.1"]), \
             patch('commonlib.network.mysql_discovery.verify_mysql', return_value=False):
            assert connection_discovery._try_targets(targets, False) is None


class TestResolveDbHost:
    @pytest.fixture(autouse=True)
    def _no_persist(self):
        with patch('commonlib.sql.connection_discovery.maybe_persist_mysql_host', return_value=False):
            yield

    def test_resolve_with_configured_host(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value='10.0.0.1'), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value='10.0.0.1'):
            assert connection_discovery._resolve_db_host() == '10.0.0.1'

    def test_resolve_fallback_to_localhost(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value=''), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value='127.0.0.1'):
            assert connection_discovery._resolve_db_host() == '127.0.0.1'

    def test_resolve_fallback_to_lan_discovery(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value=''), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value=None), \
             patch('commonlib.network.mysql_discovery.auto_discover_host', return_value='192.168.1.100'):
            assert connection_discovery._resolve_db_host() == '192.168.1.100'

    def test_resolve_no_host_raises(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value=''), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value=None), \
             patch('commonlib.network.mysql_discovery.auto_discover_host', return_value=None):
            with pytest.raises(ConnectionError, match="Could not connect"):
                connection_discovery._resolve_db_host()

    def test_resolve_comma_separated_groups(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value='10.0.0.1,10.0.0.2'), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value='10.0.0.2') as try_targets:
            assert connection_discovery._resolve_db_host() == '10.0.0.2'
        assert try_targets.call_args[0][0][:2] == ['10.0.0.1', '10.0.0.2']

    def test_auto_spec_skips_the_candidate_probes(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value='auto'), \
             patch('commonlib.sql.connection_discovery._try_targets') as try_targets, \
             patch('commonlib.network.mysql_discovery.auto_discover_host', return_value='192.168.1.100'):
            assert connection_discovery._resolve_db_host() == '192.168.1.100'
        try_targets.assert_not_called()

    def test_discovery_disabled_reports_configured_hosts_only(self):
        with patch('commonlib.sql.connection_discovery.getEnvFile', return_value=''), \
             patch.object(connection_discovery, 'DB_DISCOVERY_ENABLED', False), \
             patch('commonlib.sql.connection_discovery._try_targets', return_value=None):
            with pytest.raises(ConnectionError, match="COMMONLIB_DB_DISCOVERY=False"):
                connection_discovery._resolve_db_host()
