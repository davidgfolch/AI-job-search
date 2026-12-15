import os
import mysql.connector as mysqlConnector

from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import getEnv, setEnv
from commonlib.observability import get_logger
from commonlib.sql.db_hosts import (
    DB_AUTO_SPECS as DB_AUTO_SPECS, DB_CANDIDATE_HOSTS as DB_CANDIDATE_HOSTS, db_candidate_hosts as db_candidate_hosts,
)

logger = get_logger("commonlib.sql.connection_discovery")

DEFAULT_DB_NAME = 'jobs'
SMALL_RANGE_THRESHOLD = 10
DB_DISCOVERY_ENABLED = os.getenv('COMMONLIB_DB_DISCOVERY', 'True').strip().lower() not in ('false', '0', 'no')


def get_db_name() -> str:
    """Database the runtime connects to (COMMONLIB_DB_NAME, default 'jobs').

    Lets a second checkout work on its own schema on the same MySQL server
    without touching the live `jobs` database.
    """
    return getEnv('COMMONLIB_DB_NAME', DEFAULT_DB_NAME) or DEFAULT_DB_NAME


def _probe_mysql(host: str, e2e_tests: bool = False, timeout: int = 3):
    """Test if MySQL is reachable at host. Raises on failure."""
    conn = mysqlConnector.connect(
        host=host, user='root', password='rootPass',
        database=None if e2e_tests else get_db_name(),
        connect_timeout=timeout,
    )
    conn.close()


def _try_targets(targets: list[str], e2e_tests: bool) -> str | None:
    """Try to find a reachable MySQL host in targets. Returns host or None."""
    if len(targets) <= SMALL_RANGE_THRESHOLD:
        for host in targets:
            try:
                _probe_mysql(host, e2e_tests)
                return host
            except Exception:
                pass
    else:
        from commonlib.network.mysql_discovery import discover_mysql_hosts, verify_mysql
        open_hosts = discover_mysql_hosts(targets=targets)
        if open_hosts:
            open_set = set(open_hosts)
            for host in targets:
                if host in open_set and verify_mysql(host):
                    return host
    return None


def mysql_discovery_status(e2e_tests: bool = False) -> dict:
    raw = (getEnvFile('COMMONLIB_DB_HOST', '') or '').strip()
    auto = raw.lower() in DB_AUTO_SPECS
    candidates = list(db_candidate_hosts(raw or None))
    resolved = next((h for h in candidates if _host_works(h, e2e_tests)), None)
    if not resolved and (auto or not raw) and DB_DISCOVERY_ENABLED:
        from commonlib.network.mysql_discovery import discover_mysql_hosts
        resolved = next((h for h in discover_mysql_hosts() if _host_works(h, e2e_tests)), None)
    persisted = maybe_persist_mysql_host(raw, resolved, e2e_tests=e2e_tests)
    options = ['auto', *DB_CANDIDATE_HOSTS]
    if resolved and resolved not in options:
        options.append(resolved)
    return {
        'envKey': 'COMMONLIB_DB_HOST', 'configured': raw, 'auto': auto, 'candidates': candidates,
        'resolvedHost': resolved, 'reachable': resolved is not None, 'options': options,
        'persisted': persisted, 'persistedValue': resolved if persisted else None,
    }


def _host_works(host: str, e2e_tests: bool = False) -> bool:
    try:
        _probe_mysql(host, e2e_tests)
        return True
    except Exception:
        return False


def maybe_persist_mysql_host(raw: str, resolved: str | None, *, e2e_tests: bool = False) -> bool:
    if not resolved:
        return False
    configured = (raw or '').strip()
    auto = configured.lower() in DB_AUTO_SPECS
    if configured == resolved:
        return False
    if auto or not configured:
        setEnv('COMMONLIB_DB_HOST', resolved)
        logger.info('mysql.discovery_persisted', env_key='COMMONLIB_DB_HOST', configured=configured, resolved=resolved)
        return True
    if configured in DB_CANDIDATE_HOSTS and not _host_works(configured, e2e_tests):
        setEnv('COMMONLIB_DB_HOST', resolved)
        logger.info('mysql.discovery_persisted', env_key='COMMONLIB_DB_HOST', configured=configured, resolved=resolved, reason='stale')
        return True
    return False


def _resolve_db_host(e2e_tests: bool = False) -> str:
    """Resolve MySQL host — try the candidate chain, fall back to (cached) LAN discovery."""
    raw = (getEnvFile('COMMONLIB_DB_HOST', '') or '').strip()
    resolved = None if raw.lower() in DB_AUTO_SPECS else _try_targets(list(db_candidate_hosts(raw)), e2e_tests)

    if not resolved and DB_DISCOVERY_ENABLED:
        from commonlib.network.mysql_discovery import auto_discover_host
        resolved = auto_discover_host()

    if resolved:
        maybe_persist_mysql_host(raw, resolved, e2e_tests=e2e_tests)
        logger.info("db.host_resolved", host=resolved)
        return resolved

    reason = "Could not connect to MySQL via configured hosts or LAN discovery"
    if not DB_DISCOVERY_ENABLED:
        reason = "Could not connect to MySQL via configured hosts (COMMONLIB_DB_DISCOVERY=False)"
    raise ConnectionError(reason)
