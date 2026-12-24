#!/usr/bin/env python3
"""Claude Code PreToolUse hook: enforce ruff static analysis on Python changes.

When a .py file under apps/ or scripts/ is edited, record it. On the next Bash
call, remind to run `./scripts/lint.sh python <files>` (or inject the changed
files into an explicit `lint.sh python <files...>` invocation).

Mirrors .opencode/plugins/lint-enforce.js behavior.
"""
import json
import os
import re
import sys
import tempfile
import hashlib

EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit", "Update"}

# A runner path: `./scripts/lint.sh`, `scripts\lint.bat`, `lint.sh`, ...
RUNNER_PATH = re.compile(r"(?:\.[\\/])?(?:scripts[\\/])?lint[.](?:sh|bat)", re.IGNORECASE)
WORD_BREAKS = set(" \t\n\r;&|()<>{}")
COMMAND_SEPARATORS = set(";&|(\n\r")

MARKER = "[lint-enforce]"


def state_path(root: str) -> str:
    key = hashlib.sha256(root.encode("utf-8")).hexdigest()[:16]
    return os.path.join(tempfile.gettempdir(), f"ai-job-search-lint-enforce-{key}")


def load_state(root: str) -> dict:
    try:
        with open(state_path(root), "r", encoding="utf-8") as handle:
            state = json.load(handle)
    except (OSError, json.JSONDecodeError):
        state = {}
    state.setdefault("pending", [])
    state.setdefault("reminded", False)
    return state


def save_state(root: str, state: dict) -> None:
    try:
        with open(state_path(root), "w", encoding="utf-8") as handle:
            json.dump(state, handle)
    except OSError:
        pass


def find_runners(command: str):
    """Every lint.sh/bat runner invocation in the command."""
    found = []
    quote = None
    at_command_start = True
    index = 0
    length = len(command)
    while index < length:
        char = command[index]
        if quote:
            if char == quote:
                quote = None
            index += 1
            continue
        if char in "\"'":
            quote = char
            at_command_start = False
            index += 1
            continue
        if char in COMMAND_SEPARATORS:
            at_command_start = True
            index += 1
            continue
        if char in " \t":
            index += 1
            continue
        if at_command_start:
            match = RUNNER_PATH.match(command, index)
            end = match.end() if match else -1
            if match and (end == length or command[end] in WORD_BREAKS):
                found.append((index, end))
                index = end
                at_command_start = False
                continue
        at_command_start = False
        index += 1
    return found


def find_runner(command: str):
    runners = find_runners(command)
    return runners[0] if runners else None


def inject_targets(command: str, pending) -> str:
    """Add the pending Python files to an explicit lint.sh python target list."""
    runners = find_runners(command)
    if not runners or not pending:
        return command
    # Check if command already has `lint.sh python` (with optional trailing args)
    if re.search(r"lint\.sh\s+python(\s+.*)?$", command, re.IGNORECASE):
        # Append pending files that aren't already specified
        existing = re.findall(r"\b[\w/\\.-]+\.py\b", command)
        wanted = [p for p in pending if p not in existing]
        if wanted:
            return command + " " + " ".join(wanted)
    return command


def build_reminder(pending) -> str:
    """Build the reminder for changed Python files."""
    # Deduplicate while preserving order
    seen = set()
    uniq = []
    for p in pending:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    targets = " ".join(uniq)
    return (
        f"{MARKER} Python files changed. Run ruff before finishing: "
        f"./scripts/lint.sh python {targets} (Linux/Mac) or ./scripts/lint.bat python {targets} (Windows)."
    )


def handle_edit(payload: dict, root: str) -> int:
    tool_input = payload.get("tool_input", {}) or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not isinstance(target, str):
        return 0
    # Convert to relative path
    if os.path.isabs(target):
        rel = os.path.relpath(target, root)
    else:
        rel = target
    rel = rel.replace("\\", "/")
    # Only Python files under apps/ or scripts/ require lint
    if not (rel.endswith(".py") and (rel.startswith("apps/") or rel.startswith("scripts/"))):
        return 0
    state = load_state(root)
    if rel not in state["pending"]:
        state["pending"].append(rel)
    state["reminded"] = False
    save_state(root, state)
    context = build_reminder(state["pending"])
    json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": context}}, sys.stdout)
    return 0


def handle_bash(payload: dict, root: str) -> int:
    tool_input = payload.get("tool_input", {}) or {}
    command = tool_input.get("command") or ""
    if not isinstance(command, str) or not command.strip():
        json.dump(payload, sys.stdout)
        return 0
    state = load_state(root)
    if find_runner(command):
        # If lint.sh is being invoked with explicit 'python' target, inject pending files
        tool_input["command"] = inject_targets(command, state["pending"])
        state["pending"], state["reminded"] = [], True
        save_state(root, state)
        payload["tool_input"] = tool_input
        json.dump(payload, sys.stdout)
        return 0
    pending = state["pending"]
    if pending and not state["reminded"]:
        state["reminded"] = True
        save_state(root, state)
        reminder = build_reminder(pending).replace('"', "'")
        tool_input["command"] = f'echo "{reminder}" ; ' + command
        payload["tool_input"] = tool_input
    json.dump(payload, sys.stdout)
    return 0


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return 0
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    tool_name = payload.get("tool_name", "")
    if tool_name in EDIT_TOOLS:
        return handle_edit(payload, root)
    if tool_name == "Bash":
        return handle_bash(payload, root)
    json.dump(payload, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
