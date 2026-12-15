"""Shared fixtures for connection_manager tests."""
import os
from unittest.mock import patch, MagicMock
import pytest

from commonlib.sql import connection_manager


@pytest.fixture(autouse=True)
def mock_mysql_connect():
    with patch('commonlib.sql.connection_manager.mysqlConnector.connect') as mock_connect, \
         patch('commonlib.sql.connection_discovery.getEnvFile', side_effect=lambda k, d='': os.environ.get(k, d)), \
         patch('commonlib.sql.connection_discovery.maybe_persist_mysql_host', return_value=False), \
         patch.dict(os.environ, {'COMMONLIB_DB_HOST': '127.0.0.1'}, clear=False):
        mock_connect.return_value = MagicMock()
        connection_manager._pool_initialized = False
        connection_manager._read_pool_initialized = False
        connection_manager._resolved_host = None
        yield mock_connect
        connection_manager._pool_initialized = False
        connection_manager._read_pool_initialized = False
        connection_manager._resolved_host = None
