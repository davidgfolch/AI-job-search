#!/usr/bin/env python3
"""Claude Code PreToolUse hook: keep .env keys grouped by module.

Every key in a .env* file must start with its owning module prefix or COMMONLIB_
when several modules share it. Platform contracts that cannot be renamed are
allowlisted. The same rule is checked by architecture_env_keys.py and mirrored
by .opencode/plugins/env-keys.js; the canonical policy lives in
.claude/rules/env-key-prefixes.md.

Reads the tool-use JSON from stdin. Exit 2 blocks the call and feeds stderr back.
"""
import json
import re
import sys
from pathlib import PurePosixPath

PREFIXES = (
    "COMMONLIB_", "BACKEND_", "SCRAPPER_", "AI_ENRICH_", "AI_ENRICHSKILL_",
    "AI_CVMATCHER_", "AI_FORM_", "CRON_", "WEB_", "OLLAMA_", "PROMETHEUS_",
    "GRAFANA_", "GF_", "HEALTHCHECK_", "VITE_",
)
PLATFORM_KEYS = {
    "TZ", "HF_HOME", "PYTHONUNBUFFERED", "CI", "VITEST", "NODE_ENV",
    "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD",
    "MONGO_INITDB_ROOT_USERNAME", "MONGO_INITDB_ROOT_PASSWORD", "MONGO_INITDB_DATABASE",
}
ENV_FILE_KEY = re.compile(r"^\s*#?\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")
EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit", "Update"}


def is_env_file(path: str) -> bool:
    return PurePosixPath(path.replace("\\", "/")).name.startswith(".env")


def is_allowed(key: str) -> bool:
    return key in PLATFORM_KEYS or key.startswith(PREFIXES)


def bad_keys(text: str) -> list[str]:
    keys = []
    for line in text.splitlines():
        match = ENV_FILE_KEY.match(line)
        if match and not is_allowed(match.group(1)):
            keys.append(match.group(1))
    return keys


def edited_texts(tool_input: dict) -> list[str]:
    texts = [tool_input.get("content"), tool_input.get("new_string")]
    for edit in tool_input.get("edits", []) or []:
        if isinstance(edit, dict):
            texts.append(edit.get("new_string"))
    return [text for text in texts if isinstance(text, str)]


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return 0
    if payload.get("tool_name", "") not in EDIT_TOOLS:
        return 0
    tool_input = payload.get("tool_input", {}) or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not isinstance(target, str) or not is_env_file(target):
        return 0
    keys = sorted({key for text in edited_texts(tool_input) for key in bad_keys(text)})
    if not keys:
        return 0
    print(
        "BLOCKED by .claude/rules/env-key-prefixes.md: unprefixed environment key(s): "
        f"{', '.join(keys)}.\n"
        "Name every key after its owning module (BACKEND_, SCRAPPER_, AI_ENRICH_, "
        "AI_ENRICHSKILL_, AI_CVMATCHER_, AI_FORM_, CRON_, WEB_) or COMMONLIB_ when "
        "several modules share it. Platform contracts are listed in the rule.\n"
        f"Offending file: {target}",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
