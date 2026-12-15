"""Tests for connection_manager module: connection pools and retries."""
import os
import queue
import pytest
from mysql.connector.errors import PoolError
from unittest.mock import patch, MagicMock
from commonlib.sql import connection_manager


class TestGetConnection:
    def test_get_connection_returns_connection(self):
        assert connection_manager.get_connection() is not None

    def test_pool_initialized_once(self, mock_mysql_connect):
        connection_manager.get_connection()
        connection_manager.get_connection()
        assert mock_mysql_connect.call_count == 4

    def test_get_connection_gets_from_pool(self, mock_mysql_connect):
        connection_manager.get_connection()
        assert mock_mysql_connect.call_args_list[2][1] == {'pool_name': 'jobsPool'}

    def test_e2e_tests_connects_without_database(self, mock_mysql_connect):
        connection_manager.get_connection(e2e_tests=True)
        assert mock_mysql_connect.call_args_list[0][1].get('database') is None

    def test_get_connection_retry_on_pool_exhausted(self, mock_mysql_connect):
        call_count = [0]
        def side_effect(**kwargs):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise queue.Empty("Pool exhausted")
            return MagicMock()
        mock_mysql_connect.side_effect = side_effect
        connection_manager._pool_initialized = True
        assert connection_manager.get_connection() is not None

    def test_get_connection_all_retries_fail_raises(self, mock_mysql_connect):
        mock_mysql_connect.side_effect = queue.Empty("Pool exhausted")
        connection_manager._pool_initialized = True
        with pytest.raises(queue.Empty, match="All pool connections"):
            connection_manager.get_connection()

    @patch('commonlib.sql.connection_manager.DEBUG', True)
    def test_get_connection_debug_mode(self, mock_mysql_connect):
        assert connection_manager.get_connection() is not None

    def test_get_connection_legacy_delegates(self, mock_mysql_connect):
        connection_manager.getConnection(e2eTests=True)
        assert mock_mysql_connect.call_args_list[0][1].get('database') is None


class TestGetReadConnection:
    def test_read_connection_uses_the_read_pool(self, mock_mysql_connect):
        connection_manager.get_connection()
        connection_manager.get_read_connection()
        assert mock_mysql_connect.call_args_list[-1][1] == {'pool_name': 'jobsReadPool'}

    def test_read_pool_defaults_to_the_write_host(self, mock_mysql_connect):
        connection_manager.get_read_connection()
        created = [c[1] for c in mock_mysql_connect.call_args_list if c[1].get('pool_name') == 'jobsReadPool']
        assert created[0]['host'] == '127.0.0.1'

    def test_read_pool_uses_the_configured_read_host(self, mock_mysql_connect):
        with patch.dict(os.environ, {'COMMONLIB_DB_READ_HOST': '10.9.9.9'}):
            connection_manager.get_read_connection()
        created = [c[1] for c in mock_mysql_connect.call_args_list if c[1].get('pool_name') == 'jobsReadPool']
        assert created[0]['host'] == '10.9.9.9'

    def test_read_pool_initialized_once(self, mock_mysql_connect):
        connection_manager.get_read_connection()
        connection_manager.get_read_connection()
        created = [c[1] for c in mock_mysql_connect.call_args_list if c[1].get('pool_name') == 'jobsReadPool']
        assert len([c for c in created if 'host' in c]) == 1

    def test_read_connection_retries_when_exhausted(self, mock_mysql_connect):
        call_count = [0]
        def side_effect(**kwargs):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise PoolError("Pool exhausted")
            return MagicMock()
        mock_mysql_connect.side_effect = side_effect
        connection_manager._pool_initialized = True
        connection_manager._read_pool_initialized = True
        assert connection_manager.get_read_connection() is not None

    def test_read_connection_legacy_delegates(self, mock_mysql_connect):
        connection_manager.getReadConnection()
        assert mock_mysql_connect.call_args_list[-1][1] == {'pool_name': 'jobsReadPool'}


class TestGetConnectionPoolError:
    def test_get_connection_retry_on_pool_exhausted(self, mock_mysql_connect):
        call_count = [0]
        def side_effect(**kwargs):
            call_count[0] += 1
            if call_count[0] <= 2:
                raise PoolError("Pool exhausted")
            return MagicMock()
        mock_mysql_connect.side_effect = side_effect
        connection_manager._pool_initialized = True
        assert connection_manager.get_connection() is not None

    def test_get_connection_all_retries_fail_raises(self, mock_mysql_connect):
        mock_mysql_connect.side_effect = PoolError("Pool exhausted")
        connection_manager._pool_initialized = True
        with pytest.raises(queue.Empty, match="All pool connections"):
            connection_manager.get_connection()

    def test_get_connection_retry_on_mixed_errors(self, mock_mysql_connect):
        call_count = [0]
        def side_effect(**kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                raise queue.Empty("Pool exhausted")
            if call_count[0] == 2:
                raise PoolError("Pool exhausted")
            return MagicMock()
        mock_mysql_connect.side_effect = side_effect
        connection_manager._pool_initialized = True
        assert connection_manager.get_connection() is not None
