import errno
import re
import pytest
from pathlib import Path
from unittest.mock import patch
from dotenv import dotenv_values, set_key as real_set_key
from commonlib.envWriteUtil import remove_keys, set_keys

_KEY_LINE = re.compile(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=')


def _count_key_occurrences(env_file, key):
    return sum(1 for line in env_file.read_text(encoding='utf-8').splitlines()
               if _KEY_LINE.match(line) and _KEY_LINE.match(line).group(1) == key)




def _busy_for_mount(env_file):
    def busy(path, key, value, **kwargs):
        if Path(path) == env_file:
            raise OSError(errno.EBUSY, 'Device or resource busy')
        return real_set_key(path, key, value, **kwargs)
    return busy


class TestEnvWriteUtil:
    def test_set_keys_writes_existing_file(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('OLD=old\nKEEP=keep\n', encoding='utf-8')
        set_keys(env_file, {'OLD': 'new', 'NEW': 'val'})
        values = dotenv_values(env_file)
        assert values['OLD'] == 'new'
        assert values['NEW'] == 'val'
        assert values['KEEP'] == 'keep'
        assert _count_key_occurrences(env_file, 'OLD') == 1
        assert _count_key_occurrences(env_file, 'NEW') == 1

    def test_set_keys_rewrites_bind_mounted_file_in_place(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('OLD=old\nKEEP=keep\n', encoding='utf-8')
        with patch('commonlib.envWriteUtil.set_key', side_effect=_busy_for_mount(env_file)):
            set_keys(env_file, {'OLD': 'new'})
        values = dotenv_values(env_file)
        assert values['OLD'] == 'new'
        assert values['KEEP'] == 'keep'
        assert _count_key_occurrences(env_file, 'OLD') == 1

    def test_set_keys_does_not_duplicate_keys_on_repeated_writes(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('KEY=first\nKEEP=keep\n', encoding='utf-8')
        set_keys(env_file, {'KEY': 'second'})
        set_keys(env_file, {'KEY': 'third'})
        assert dotenv_values(env_file)['KEY'] == 'third'
        assert _count_key_occurrences(env_file, 'KEY') == 1

    def test_setEnv_through_environmentUtil_does_not_duplicate_keys(self, tmp_path):
        # End-to-end via environmentUtil.setEnv which uses envWriteUtil under the hood
        env_local = tmp_path / '.env.local'
        from commonlib.environmentUtil import setEnv
        # Need to patch the module's paths
        import commonlib.environmentUtil as envUtil
        with patch.object(envUtil, 'ENV_LOCAL_PATH', env_local), \
             patch.object(envUtil, 'ENV_SECRETS_PATH', tmp_path / '.env.secrets'), \
             patch.object(envUtil, 'ENV_PATH', tmp_path / '.env'):
            env_local.write_text('KEY=first\n', encoding='utf-8')
            setEnv('KEY', 'second')
            setEnv('KEY', 'third')
            assert _count_key_occurrences(env_local, 'KEY') == 1
            from dotenv import dotenv_values
            assert dotenv_values(env_local)['KEY'] == 'third'

    def test_set_keys_bind_mount_eperm_falls_back(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('K=old\n', encoding='utf-8')
        def busy(path, key, value, **kwargs):
            if Path(path) == env_file:
                raise OSError(errno.EPERM, 'Operation not permitted')
            return real_set_key(path, key, value, **kwargs)
        with patch('commonlib.envWriteUtil.set_key', side_effect=busy):
            set_keys(env_file, {'K': 'new'})
        assert dotenv_values(env_file)['K'] == 'new'

    def test_set_keys_propagates_other_write_errors(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('K=old\n', encoding='utf-8')
        with patch('commonlib.envWriteUtil.set_key', side_effect=OSError(errno.EACCES, 'Permission denied')):
            with pytest.raises(OSError):
                set_keys(env_file, {'K': 'new'})
        assert dotenv_values(env_file)['K'] == 'old'

    def test_remove_keys_keeps_other_lines_and_comments(self, tmp_path):
        env_file = tmp_path / '.env'
        env_file.write_text('# comment\nKEEP=1\nDROP=old\n export EXPORTED=2\n', encoding='utf-8')
        remove_keys(env_file, {'DROP', 'EXPORTED'})
        assert env_file.read_text(encoding='utf-8') == '# comment\nKEEP=1\n'

    def test_remove_keys_skips_missing_file(self, tmp_path):
        remove_keys(tmp_path / '.env.local', {'DROP'})
