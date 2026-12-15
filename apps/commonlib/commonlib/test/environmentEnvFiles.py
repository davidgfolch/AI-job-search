"""Patch helpers for the environmentUtil tests: the shared .env path mocks."""
from contextlib import contextmanager
from unittest.mock import MagicMock, patch


def _mock_path(path_text: str, exists: bool = True):
    mock = MagicMock()
    mock.exists.return_value = exists
    mock.__str__.return_value = path_text
    mock.stat.return_value.st_mtime = 0.0
    return mock


@contextmanager
def patched_modified_paths(env_mtime=None, local_mtime=None, secrets_mtime=None):
    """Patch the three .env paths with the given modification times (None = absent)."""

    def make(name, path_text, mtime):
        mock = _mock_path(path_text, exists=mtime is not None)
        mock.stat.return_value.st_mtime = mtime
        return patch(f'commonlib.environmentUtil.{name}', mock)

    patches = [
        make('ENV_PATH', '/fake/.env', env_mtime),
        make('ENV_LOCAL_PATH', '/fake/.env.local', local_mtime),
        make('ENV_SECRETS_PATH', '/fake/.env.secrets', secrets_mtime),
    ]
    with patches[0], patches[1], patches[2]:
        yield


@contextmanager
def patched_env_local(exists: bool = True):
    """Patch ENV_LOCAL_PATH with a mock whose exists()/str() are stubbed."""
    with patch('commonlib.environmentUtil.ENV_LOCAL_PATH', _mock_path('/fake/.env.local', exists)):
        yield


@contextmanager
def patched_env_all_paths():
    """Patch the four .env paths read by getEnvAll."""
    names = {
        'ENV_PATH': '/fake/.env',
        'ENV_LOCAL_PATH': '/fake/.env.local',
        'ENV_SECRETS_EXAMPLE_PATH': '/fake/.env.secrets.example',
        'ENV_SECRETS_PATH': '/fake/.env.secrets',
    }
    patches = [patch(f'commonlib.environmentUtil.{name}', _mock_path(text)) for name, text in names.items()]
    with patches[0], patches[1], patches[2], patches[3]:
        yield
