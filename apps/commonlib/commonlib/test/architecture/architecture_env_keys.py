import ast
import re
from pathlib import Path
from commonlib.test.architecture.architecture_util import get_project_root, iter_source_files

PREFIXES = (
    "COMMONLIB_", "BACKEND_", "SCRAPPER_", "AI_ENRICH_", "AI_ENRICHSKILL_",
    "AI_CVMATCHER_", "AI_FORM_", "CRON_", "WEB_", "OLLAMA_", "PROMETHEUS_",
    "GRAFANA_", "GF_", "HEALTHCHECK_", "VITE_", "E2E_",
)
PLATFORM_KEYS = {
    "TZ", "HF_HOME", "PYTHONUNBUFFERED", "CI", "VITEST", "NODE_ENV",
    "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD",
    "MONGO_INITDB_ROOT_USERNAME", "MONGO_INITDB_ROOT_PASSWORD", "MONGO_INITDB_DATABASE",
}
# Module-specific overrides that commonlib reads for its per-module fallback chain.
COMMONLIB_MODULE_OVERRIDES = {
    "AI_ENRICH_OLLAMA_BASE_URL", "AI_ENRICHSKILL_OLLAMA_BASE_URL",
    "AI_ENRICH_MAX_NEW_TOKENS", "AI_ENRICHSKILL_MAX_NEW_TOKENS",
    "AI_ENRICH_NUM_CTX", "AI_ENRICHSKILL_NUM_CTX", "AI_ENRICHSKILL_REPEAT_PENALTY",
}
# Module-owned keys a second module reads to reuse the module's LLM settings; the rule keeps them module-owned.
SHARED_KEY_EXCEPTIONS = {
    "AI_ENRICH_LLM_BACKEND", "AI_ENRICHSKILL_BACKEND", "AI_ENRICHSKILL_OLLAMA_BASE_URL",
    "AI_ENRICHSKILL_OLLAMA_MODEL", "AI_ENRICHSKILL_TIMEOUT", "SCRAPPER_JOBS_SEARCH",
}
ENV_FILE_KEY = re.compile(r"^\s*#?\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
ENV_CALLS = {"getEnv", "getEnvFile", "getEnvInt", "getEnvBool", "getEnvList", "setEnv", "getenv"}
TS_ENV = re.compile(r"(?:process\.env|import\.meta\.env)\.([A-Z][A-Z0-9_]*)")


def is_allowed(key: str) -> bool:
    return key in PLATFORM_KEYS or key.startswith(PREFIXES)


def _is_test(path: Path) -> bool:
    return "test" in path.parts or path.name.startswith("test_") or path.name.endswith("_test.py") or ".test." in path.name


def _env_file_violations(root: Path) -> list[str]:
    violations = []
    for path in sorted(root.glob(".env*")) + sorted((root / "scripts").glob(".env*")):
        if not path.is_file():
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            match = ENV_FILE_KEY.match(line)
            if match and not is_allowed(match.group(1)):
                violations.append(f"{path.relative_to(root)}:{lineno}: {match.group(1)} must start with a module prefix or COMMONLIB_")
    return violations


def _module_constants(tree: ast.Module) -> dict[str, str]:
    """Module-level string constants, so `getEnv(KEY)` resolves to the literal it holds."""
    constants: dict[str, str] = {}
    for node in tree.body:
        value = getattr(node, "value", None)
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(value, ast.Constant) and isinstance(value.value, str):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    constants[target.id] = value.value
    return constants


def _call_arg(node: ast.AST) -> ast.AST | None:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ENV_CALLS and node.args:
        return node.args[0]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "getenv" and node.args:
        return node.args[0]
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "environ":
        return node.slice
    return None


def _call_key(node: ast.AST, constants: dict[str, str]) -> str | None:
    arg = _call_arg(node)
    if isinstance(arg, ast.Name):
        key = constants.get(arg.id)
    elif isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        key = arg.value
    else:
        return None
    return key if key and ENV_NAME.match(key) else None


def env_keys_in_file(path: Path) -> set[str]:
    if path.suffix == ".py":
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        constants = _module_constants(tree)
        return {key for node in ast.walk(tree) if (key := _call_key(node, constants))}
    return set(TS_ENV.findall(path.read_text(encoding="utf-8", errors="ignore")))


def _code_violations(root: Path) -> list[str]:
    violations = []
    for path in iter_source_files(root / "apps"):
        if _is_test(path):
            continue
        for key in sorted(env_keys_in_file(path)):
            if not is_allowed(key):
                violations.append(f"{path.relative_to(root)}: {key} must start with a module prefix or COMMONLIB_")
            elif "commonlib" in path.relative_to(root).parts and not key.startswith("COMMONLIB_") and key not in COMMONLIB_MODULE_OVERRIDES:
                violations.append(f"{path.relative_to(root)}: {key} is read by commonlib, so it must start with COMMONLIB_")
    return violations


def _shared_key_violations(root: Path) -> list[str]:
    exempt = ("COMMONLIB_", "VITE_", "OLLAMA_", "PROMETHEUS_", "GRAFANA_", "GF_", "HEALTHCHECK_")
    readers: dict[str, set[str]] = {}
    for path in iter_source_files(root / "apps"):
        if _is_test(path):
            continue
        module = path.relative_to(root).parts[1]
        for key in env_keys_in_file(path):
            readers.setdefault(key, set()).add(module)
    return [
        f"{key} is read by {', '.join(sorted(modules))}; shared keys must start with COMMONLIB_"
        for key, modules in sorted(readers.items())
        if len(modules) > 1 and key not in PLATFORM_KEYS and key not in SHARED_KEY_EXCEPTIONS and not key.startswith(exempt)
    ]


def get_env_key_violations(root: Path | None = None) -> list[str]:
    root = root or get_project_root()
    return _env_file_violations(root) + _code_violations(root) + _shared_key_violations(root)
