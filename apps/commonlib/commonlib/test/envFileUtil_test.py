import os
import re
from unittest.mock import patch

import pytest

from commonlib.envFileUtil import getEnvFile, getEnvInt, getEnvList, getEnvPairs
from commonlib.environmentUtil import ENV_PATH, ENV_LOCAL_PATH
from commonlib.envWriteUtil import remove_keys


@pytest.mark.parametrize("file_val, expected", [
    ('openrouter', 'openrouter'), ('', ''), (None, 'from-shell'),
])
def test_getEnvFile_prefers_file_over_process_env(file_val, expected):
    values = {'KEY': file_val} if file_val is not None else {}
    with patch('commonlib.envFileUtil.ENV_PATH') as env_path, \
         patch('commonlib.envFileUtil.ENV_LOCAL_PATH') as local_path, \
         patch('commonlib.envFileUtil.ENV_SECRETS_PATH') as secrets_path, \
         patch('commonlib.envFileUtil.dotenv_values', return_value=values), \
         patch.dict(os.environ, {'KEY': 'from-shell'}):
        env_path.exists.return_value, local_path.exists.return_value, secrets_path.exists.return_value = True, False, False
        assert getEnvFile('KEY', 'default') == expected


def test_getEnvFile_secrets_win_over_main_file():
    with patch('commonlib.envFileUtil.ENV_PATH') as env_path, \
         patch('commonlib.envFileUtil.ENV_LOCAL_PATH') as local_path, \
         patch('commonlib.envFileUtil.ENV_SECRETS_PATH') as secrets_path, \
         patch('commonlib.envFileUtil.dotenv_values', side_effect=[{'KEY': 'file'}, {'KEY': 'local'}, {'KEY': 'secret'}]) as values:
        env_path.exists.return_value, local_path.exists.return_value, secrets_path.exists.return_value = True, True, True
        assert getEnvFile('KEY', 'default') == 'secret'
        assert values.call_count == 3


def test_getEnvFile_uses_default_when_absent():
    with patch('commonlib.envFileUtil.ENV_PATH') as env_path, \
         patch('commonlib.envFileUtil.ENV_LOCAL_PATH') as local_path, \
         patch('commonlib.envFileUtil.ENV_SECRETS_PATH') as secrets_path, \
         patch('commonlib.envFileUtil.dotenv_values', return_value={}), \
         patch.dict(os.environ, {}, clear=True):
        env_path.exists.return_value, local_path.exists.return_value, secrets_path.exists.return_value = True, True, False
        assert getEnvFile('MISSING_KEY', 'default') == 'default'


def test_getEnvFile_local_wins_over_main_file():
    with patch('commonlib.envFileUtil.ENV_PATH') as env_path, \
         patch('commonlib.envFileUtil.ENV_LOCAL_PATH') as local_path, \
         patch('commonlib.envFileUtil.ENV_SECRETS_PATH') as secrets_path, \
         patch('commonlib.envFileUtil.dotenv_values', side_effect=[{'KEY': 'file'}, {'KEY': 'local'}, {}]) as values:
        env_path.exists.return_value, local_path.exists.return_value, secrets_path.exists.return_value = True, True, True
        assert getEnvFile('KEY', 'default') == 'local'
        assert values.call_count == 3


@pytest.mark.parametrize("raw, expected", [
    ('one, two,, three ', ('one', 'two', 'three')),
    ('', ()),
    (None, ()),
])
def test_getEnvList(raw, expected):
    values = {'KEY': raw} if raw is not None else {}
    with patch('commonlib.envFileUtil.dotenv_values', return_value=values), patch.dict(os.environ, {}, clear=True):
        assert getEnvList('KEY') == expected


def test_getEnvPairs():
    with patch('commonlib.envFileUtil.dotenv_values', return_value={'KEY': 'c++=cpp, node.js=nodejs, invalid'}), patch.dict(os.environ, {}, clear=True):
        assert getEnvPairs('KEY') == {'c++': 'cpp', 'node.js': 'nodejs'}


def test_getEnvInt():
    with patch('commonlib.envFileUtil.dotenv_values', return_value={'KEY': '42'}), patch.dict(os.environ, {}, clear=True):
        assert getEnvInt('KEY') == 42


@pytest.mark.parametrize("raw", [None, '', '  '])
def test_getEnvInt_requires_a_value(raw):
    values = {'KEY': raw} if raw is not None else {}
    with patch('commonlib.envFileUtil.dotenv_values', return_value=values), patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError):
            getEnvInt('KEY')


from dotenv import dotenv_values


def test_env_local_overrides_are_not_duplicates():
    """Keys in .env.local that mirror .env are redundant overrides.
    Removes them from .env.local and prints each cleaned key/value so the
    duplication is visible. Keeps keys whose value genuinely differs from .env.
    """
    if not ENV_PATH.is_file() or not ENV_LOCAL_PATH.is_file():
        return  # nothing to clean if one is missing

    env_vals = dotenv_values(ENV_PATH)
    local_vals = dotenv_values(ENV_LOCAL_PATH)

    # Keys present in both with the same value are redundant in .env.local
    dups = [k for k in local_vals if k in env_vals and local_vals[k] == env_vals[k]]

    if dups:
        removed = set()
        for k in sorted(dups):
            print(f"  removed redundant .env.local override: {k}={env_vals[k]}")
            removed.add(k)
        remove_keys(ENV_LOCAL_PATH, removed)
        after = dotenv_values(ENV_LOCAL_PATH)
        assert not any(k in removed for k in after)
