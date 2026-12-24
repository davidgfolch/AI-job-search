from pathlib import Path
from commonlib.test.architecture.architecture_util import get_project_root

IGNORED_FILES = {'__init__.py', 'conftest.py', 'main.py'}


def _module_root_dirs(root):
    apps_dir = root / 'apps'
    if not apps_dir.exists():
        return []
    roots = []
    for app_dir in sorted(apps_dir.iterdir()):
        if not app_dir.is_dir() or app_dir.name in {'web', 'e2e'}:
            continue
        candidates = [app_dir, app_dir / app_dir.name]
        src_dir = app_dir / 'src'
        if src_dir.is_dir():
            candidates.extend(path for path in src_dir.iterdir() if path.is_dir())
        for path in candidates:
            if path.is_dir() and path not in roots and any(path.glob('*.py')):
                roots.append(path)
    return roots


def get_repeated_prefix_files(root=None):
    """Find module-root files that share a name prefix with another root file.

    Files with the same prefix must live together in a subpackage folder, for
    example `commonlib/ollama_*.py` moves to `commonlib/ollama/ollama_*.py`.
    """
    root = Path(root).resolve() if root else get_project_root()
    violations = []
    for package_dir in _module_root_dirs(root):
        groups = {}
        for path in sorted(package_dir.glob('*.py')):
            if path.name in IGNORED_FILES or '_' not in path.stem:
                continue
            prefix = path.stem.split('_', 1)[0]
            groups.setdefault(prefix, []).append(path)
        for prefix, paths in sorted(groups.items()):
            if len(paths) < 2:
                continue
            for path in paths:
                rel = path.relative_to(root).as_posix()
                target = (package_dir / prefix / path.name).relative_to(root).as_posix()
                violations.append((rel, f"repeated prefix '{prefix}'; move it to {target}"))
    return violations
