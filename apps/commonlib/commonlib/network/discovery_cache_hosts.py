"""Multi-host variant of the shared discovery cache (`cached_discover_hosts`).

Kept beside `discovery_cache` so that module stays under the file-length limit;
the same cache file, lock and TTL rules apply.
"""
import time

from commonlib.network.discovery_cache import LOCK_TIMEOUT, _load, _save, clear, logger, read_entry, scan_lock


def write_hosts_entry(kind: str, hosts: list[str]) -> None:
    entries = _load()
    entries[kind] = {"hosts": list(hosts), "ts": time.time()}
    _save(entries)


def cached_discover_hosts(kind: str, verify, scan, log=None, tried=()) -> list[str]:
    """Resolve every reachable host of `kind` from one lock-guarded LAN scan."""
    log = log or logger
    tried = set(tried)

    def reachable(hosts):
        return [host for host in hosts or () if host not in tried and verify(host)]

    entry = read_entry(kind)
    if entry is not None:
        hosts = reachable(entry.get("hosts"))
        if hosts:
            log.info("discovery.cache_hit", kind=kind, hosts=len(hosts))
            return hosts
        clear(kind)
    with scan_lock(kind) as acquired:
        if not acquired:
            log.info("discovery.scan_lock_timeout", kind=kind, lock_secs=LOCK_TIMEOUT)
            return reachable((read_entry(kind) or {}).get("hosts"))
        entry = read_entry(kind)
        hosts = reachable((entry or {}).get("hosts"))
        if hosts:
            log.info("discovery.cache_hit", kind=kind, hosts=len(hosts))
            return hosts
        candidates = [host for host in scan() if host not in tried]
        verified = [host for host in candidates if verify(host)]
        write_hosts_entry(kind, verified)
        log.info("discovery.lan_discovered", kind=kind, hosts=len(verified))
        return verified
