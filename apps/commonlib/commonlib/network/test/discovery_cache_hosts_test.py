"""Tests for the multi-host discovery cache helpers (`cached_discover_hosts`)."""
from unittest.mock import MagicMock

from commonlib.network import discovery_cache as cache
from commonlib.network import discovery_cache_hosts as hosts


class TestCachedDiscoverHosts:
    def test_lists_every_verified_host_and_caches_it(self):
        scan = MagicMock(return_value=["10.0.0.1", "10.0.0.2", "10.0.0.3"])
        verify = MagicMock(side_effect=[True, False, True])
        assert hosts.cached_discover_hosts("ollama_hosts", verify=verify, scan=scan) == ["10.0.0.1", "10.0.0.3"]
        assert cache.read_entry("ollama_hosts")["hosts"] == ["10.0.0.1", "10.0.0.3"]

    def test_cached_hosts_skip_the_scan(self):
        hosts.write_hosts_entry("ollama_hosts", ["10.0.0.1", "10.0.0.2"])
        scan = MagicMock()
        assert hosts.cached_discover_hosts("ollama_hosts", verify=MagicMock(return_value=True), scan=scan) == ["10.0.0.1", "10.0.0.2"]
        scan.assert_not_called()

    def test_no_verified_hosts_is_negatively_cached(self):
        scan = MagicMock(return_value=["10.0.0.1"])
        assert hosts.cached_discover_hosts("ollama_hosts", verify=MagicMock(return_value=False), scan=scan) == []
        assert cache.read_entry("ollama_hosts")["hosts"] == []
