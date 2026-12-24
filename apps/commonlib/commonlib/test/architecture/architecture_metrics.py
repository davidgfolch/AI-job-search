import ast
from pathlib import Path
from commonlib.test.architecture.architecture_util import get_project_root, count_lines, iter_source_files

MAX_METHOD_LINES = 60

def getLongFiles():
    root_dir = get_project_root()
    result = []
    assert (root_dir / 'apps').exists(), f"Could not find apps dir at {root_dir}"
    for file_path in iter_source_files(root_dir):
        if (lines := count_lines(file_path)) > 200:
            result.append((str(file_path.relative_to(root_dir)), lines))
    return result


def getLongMethods(max_lines=MAX_METHOD_LINES, root=None):
    root = Path(root).resolve() if root else get_project_root()
    result = []
    for file_path in sorted(iter_source_files(root / 'apps', extensions={'.py'})):
        if any(part in {'test', 'tests'} for part in file_path.parts):
            continue
        try:
            tree = ast.parse(file_path.read_text(encoding='utf-8', errors='ignore'))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            length = node.end_lineno - node.lineno + 1
            if length > max_lines:
                result.append((str(file_path.relative_to(root)), node.name, node.lineno, length))
    return result
