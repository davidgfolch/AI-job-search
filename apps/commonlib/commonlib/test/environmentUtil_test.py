import pytest
from unittest.mock import patch, mock_open, MagicMock
import os
from commonlib.environmentUtil import (
    getEnv, getEnvBool, getEnvModified, checkEnvReload,
    getEnvMultiline, getEnvByPrefix, getEnvAll, setEnv, setEnvBulk
)
import commonlib.environmentUtil as envUtil
from commonlib.test.environmentEnvFiles import patched_env_all_paths, patched_env_local, patched_modified_paths

class TestEnvironmentUtil:
    def test_getEnvModified_exists(self):
        with patched_modified_paths(env_mtime=12345.0):
            assert getEnvModified() == 12345.0

    def test_getEnvModified_both_exist(self):
        with patched_modified_paths(env_mtime=100.0, local_mtime=150.0, secrets_mtime=200.0):
            assert getEnvModified() == 200.0

    def test_getEnvModified_none_exist(self):
        with patched_modified_paths():
            assert getEnvModified() is None

    @pytest.mark.parametrize('exists,is_file,should_load', [(False, False, False), (True, False, False), (True, True, True)])
    def test_load_dotenv_skips_non_files(self, exists, is_file, should_load):
        path = MagicMock(exists=lambda: exists, is_file=lambda: is_file)
        with patch.object(envUtil, 'load_dotenv') as load:
            envUtil._load_dotenv(path)
        assert load.called is should_load

    @patch('commonlib.environmentUtil._is_env_file', return_value=True)
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_checkEnvReload(self, mock_get_mod, mock_load, mock_is_env_file):
        envUtil.envLastModified = 100
        mock_get_mod.return_value = 200
        checkEnvReload()
        assert mock_load.call_count == 3
        assert [c.kwargs['dotenv_path'] for c in mock_load.call_args_list] == [envUtil.ENV_PATH, envUtil.ENV_LOCAL_PATH, envUtil.ENV_SECRETS_PATH]
        assert envUtil.envLastModified == 200

    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_checkEnvReload_no_change(self, mock_get_mod, mock_load):
        envUtil.envLastModified = 100
        mock_get_mod.return_value = 100
        checkEnvReload()
        mock_load.assert_not_called()

    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_checkEnvReload_precedence(self, mock_get_mod, mock_load):
        mock_load.side_effect = lambda *a, **k: os.environ.update(COMMONLIB_DB_HOST='127.0.0.1', A_NEW_SETTING='changed')
        with patch.object(envUtil, '_processEnvSnapshot', {'COMMONLIB_DB_HOST': 'mysql_db'}):
            envUtil.envLastModified, mock_get_mod.return_value = 100, 200
            checkEnvReload()
        assert os.environ['COMMONLIB_DB_HOST'] == 'mysql_db'
        assert os.environ.pop('A_NEW_SETTING') == 'changed'

    def test_getEnvMultiline(self):
        def side_effect(key, required=False):
            mapping = {'KEY_1': 'Part1', 'KEY_2': 'Part2'}
            return mapping.get(key)
        with patch('commonlib.environmentUtil.getEnv', side_effect=side_effect):
            result = getEnvMultiline('KEY')
            assert result == 'Part1Part2'

    def test_getEnvMultiline_empty(self):
        with patch('commonlib.environmentUtil.getEnv', return_value=None):
            result = getEnvMultiline('KEY')
            assert result == ''

    def test_getEnvByPrefix(self):
        with patch.dict(os.environ, {'MYPREFIX_A': 'valA', 'MYPREFIX_B': 'valB', 'OTHER_C': 'valC'}):
            result = getEnvByPrefix('MYPREFIX_')
            assert result == {'A': 'valA', 'B': 'valB'}
            assert 'C' not in result

    def test_getEnvByPrefix_required_fail(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="Required environment variables"):
                getEnvByPrefix('MISSING_', required=True)

    def test_getEnv_required_missing(self):
        with pytest.raises(ValueError, match="Required environment variable"):
            getEnv('NONEXISTENT_VAR_XYZ', required=True)

    def test_getEnvBool_true(self):
        with patch.dict(os.environ, {'MY_BOOL': 'true'}):
            assert getEnvBool('MY_BOOL') is True

    def test_getEnvBool_false(self):
        with patch.dict(os.environ, {'MY_BOOL': 'false'}):
            assert getEnvBool('MY_BOOL') is False

    def test_getEnvBool_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('MY_BOOL_MISSING', None)
            assert getEnvBool('MY_BOOL_MISSING', default=True) is True

    @patch('commonlib.environmentUtil.dotenv_values')
    def test_getEnvAll(self, mock_dotenv_values):
        def mock_dotenv(path):
            if str(path).endswith('.env.secrets.example'):
                return {'SECRET_KEY1': 'secret_default1', 'SHARED_KEY': 'default'}
            if str(path).endswith('.env.secrets'):
                return {'SECRET_KEY1': 'secret_actual1', 'SHARED_KEY': 'secret_value'}
            if str(path).endswith('.env.local'):
                return {'KEY1': 'local1', 'SHARED_KEY': 'local_value', 'LOCAL_ONLY': 'yes'}
            if str(path).endswith('.env'):
                return {'KEY1': 'actual1', 'KEY3': '', 'SHARED_KEY': 'env_value'}
            return {}
        mock_dotenv_values.side_effect = mock_dotenv
        with patched_env_all_paths():
            result = getEnvAll()
            assert result['KEY1'] == 'local1'
            assert result['SECRET_KEY1'] == 'secret_actual1'
            assert result['SHARED_KEY'] == 'secret_value'
            assert result['LOCAL_ONLY'] == 'yes'

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_setEnv_existing_file(self, mock_get_mod, mock_load, mock_set_key):
        with patched_env_local(True):
            mock_get_mod.return_value = 300
            setEnv('NEW_KEY', 'NEW_VALUE')
            mock_set_key.assert_called_once()
            assert mock_set_key.call_args.args[0] == '/fake/.env.local'
            assert mock_load.call_count == 3

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    @patch('commonlib.environmentUtil.dotenv_values', return_value={})
    def test_setEnv_new_file(self, mock_dotenv_values, mock_get_mod, mock_load, mock_set_key):
        m_open = mock_open()
        with patched_env_local(False), patch('builtins.open', m_open):
            mock_get_mod.return_value = 400
            setEnv('NEW_KEY', 'NEW_VALUE')
        assert m_open.call_args.args[1:] == ('w',), 'the new file is created for writing'
        assert m_open.call_args.kwargs == {'encoding': 'utf-8'}

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_setEnvBulk_existing_file(self, mock_get_mod, mock_load, mock_set_key):
        with patched_env_local(True):
            mock_get_mod.return_value = 500
            setEnvBulk({'K1': 'V1', 'K2': 'V2'})
            assert mock_set_key.call_count == 2
            assert all(c.args[0] == '/fake/.env.local' for c in mock_set_key.call_args_list)

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    @patch('commonlib.environmentUtil.dotenv_values', return_value={})
    def test_setEnvBulk_new_file(self, mock_dotenv_values, mock_get_mod, mock_load, mock_set_key):
        m_open = mock_open()
        with patched_env_local(False), patch('builtins.open', m_open):
            mock_get_mod.return_value = 600
            setEnvBulk({'K1': 'V1', 'K2': 'V2'})
        assert m_open.call_count == 1
        assert m_open.call_args.args[1:] == ('w',)

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_setEnv_keeps_injected_value(self, mock_get_mod, mock_load, mock_set_key):
        mock_load.side_effect = lambda *a, **k: os.environ.update(COMMONLIB_DB_HOST='127.0.0.1')
        with patched_env_local(True), patch.object(envUtil, '_processEnvSnapshot', {'COMMONLIB_DB_HOST': 'mysql_db'}):
            mock_get_mod.return_value = 300
            setEnv('COMMONLIB_DB_HOST', '127.0.0.1')
        assert os.environ['COMMONLIB_DB_HOST'] == 'mysql_db'

    @patch('commonlib.envWriteUtil.set_key')
    @patch('commonlib.environmentUtil.load_dotenv')
    @patch('commonlib.environmentUtil.getEnvModified')
    def test_setEnvBulk_keeps_injected_value(self, mock_get_mod, mock_load, mock_set_key):
        mock_load.side_effect = lambda *a, **k: os.environ.update(COMMONLIB_MONGO_URI='mongodb://localhost:27017/')
        with patched_env_local(True), patch.object(envUtil, '_processEnvSnapshot', {'COMMONLIB_MONGO_URI': 'mongodb://mongo_db:27017/'}):
            mock_get_mod.return_value = 500
            setEnvBulk({'COMMONLIB_MONGO_URI': 'mongodb://localhost:27017/'})
        assert os.environ['COMMONLIB_MONGO_URI'] == 'mongodb://mongo_db:27017/'

@patch('commonlib.environmentUtil.remove_keys')
@patch('commonlib.environmentUtil.set_keys')
@patch('commonlib.environmentUtil.load_dotenv')
@patch('commonlib.environmentUtil.getEnvModified', return_value=700)
@patch('commonlib.environmentUtil.dotenv_values', return_value={'AI_FORM_PROVIDER': 'same'})
def test_env_updates_keep_local_only_and_route_secrets(mock_vals, mock_get_mod, mock_load, mock_set_keys, mock_remove_keys):
    with patch.object(envUtil, '_secret_env_keys', return_value={'COMMONLIB_OPENAI_API_KEY'}), \
         patch('commonlib.environmentUtil.ENV_LOCAL_PATH') as local_path, \
         patch('commonlib.environmentUtil.ENV_SECRETS_PATH') as secrets_path:
        local_path.exists.return_value = secrets_path.exists.return_value = True
        setEnvBulk({'AI_FORM_PROVIDER': 'same', 'OTHER': 'new', 'COMMONLIB_OPENAI_API_KEY': 'sk-test'})
        mock_remove_keys.assert_called_once_with(local_path, {'AI_FORM_PROVIDER'})
        assert [call.args[0] for call in mock_set_keys.call_args_list] == [local_path, secrets_path]
        assert mock_set_keys.call_args_list[0].args[1] == {'OTHER': 'new'}
        assert mock_set_keys.call_args_list[1].args[1] == {'COMMONLIB_OPENAI_API_KEY': 'sk-test'}
