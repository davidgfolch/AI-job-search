// lint-enforce OpenCode plugin
// Guarantees ruff static analysis runs after a Python file change.
//
// When a .py file under apps/ or scripts/ is edited, record it. On the next
// shell command, remind to run `./scripts/lint.sh python <files>` (or inject
// the changed files into an explicit `lint.sh python <files...>` invocation).
//
// Mirrors .claude/hooks/lint-enforce.py behavior.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

// Constants
const EDIT_TOOLS = new Set(["edit", "write", "patch", "multiedit"]);
const SHELL_TOOLS = new Set(["shell", "bash"]);

// A runner path: `./scripts/lint.sh`, `scripts\lint.bat`, `lint.sh`, ...
const RUNNER_PATH = /^(?:\.[\\/])?(?:scripts[\\/])?lint[.](?:sh|bat)/i;
const WORD_BREAKS = new Set([" ", "\t", "\n", "\r", ";", "&", "|", "(", ")", "{", "}", "<", ">"]);
const COMMAND_SEPARATORS = new Set([";", "&", "|", "(", "\n", "\r"]);

const MARKER = "[lint-enforce]";

// State paths
const STATE_DIR = join(tmpdir(), ".ai-job-search");

// Helper: compute state file path
function statePath(root) {
  const key = createHash("sha256").update(root).digest("hex").slice(0, 16);
  return join(STATE_DIR, `ai-job-search-lint-enforce-${key}`);
}

// Helper: read state JSON
function loadState(root) {
  try {
    return JSON.parse(readFileSync(statePath(root), "utf-8"));
  } catch {
    return { pending: [], reminded: false };
  }
}

// Helper: write state JSON
function saveState(root, state) {
  try {
    mkdirSync(STATE_DIR, { recursive: true });
    writeFileSync(statePath(root), JSON.stringify(state));
  } catch {}
}

function findRunners(command) {
  const found = [];
  let quote = null;
  let atCommandStart = true;
  let i = 0;
  while (i < command.length) {
    const ch = command[i];
    if (quote) {
      if (ch === quote) quote = null;
      i++;
      continue;
    }
    if (ch === '"' || ch === "'") {
      quote = ch;
      atCommandStart = false;
      i++;
      continue;
    }
    if (COMMAND_SEPARATORS.has(ch)) {
      atCommandStart = true;
      i++;
      continue;
    }
    if (ch === " " || ch === "\t") {
      i++;
      continue;
    }
    if (atCommandStart) {
      const match = RUNNER_PATH.exec(command.slice(i));
      const end = match ? i + match[0].length : -1;
      if (match && (end === command.length || WORD_BREAKS.has(command[end]))) {
        found.push({ start: i, end });
        i = end;
        atCommandStart = false;
        continue;
      }
    }
    atCommandStart = false;
    i++;
  }
  return found;
}

function findRunner(command) {
  return findRunners(command)[0] || null;
}

// Add pending Python file to state
function recordPythonFile(pending, filePath) {
  const p = filePath.replace(/\\/g, "/");
  if (p.endsWith(".py") && (p.startsWith("apps/") || p.startsWith("scripts/"))) {
    if (!pending.includes(p)) pending.push(p);
  }
}

// Add pending files to an explicit `lint.sh python` invocation
function injectTargets(command, pending) {
  if (!pending.length) return command;
  if (/lint\.sh\s+python(\s+.*)?$/i.test(command)) {
    const existing = command.match(/\b[\w/\\.-]+\.py\b/g) || [];
    const wanted = pending.filter((p) => !existing.includes(p));
    if (wanted.length) return command + " " + wanted.join(" ");
  }
  return command;
}

function buildReminder(pending) {
  const seen = new Set();
  const uniq = [];
  for (const p of pending) if (!seen.has(p)) { seen.add(p); uniq.push(p); }
  const targets = uniq.join(" ");
  return `${MARKER} Python files changed. Run ruff before finishing: ./scripts/lint.sh python ${targets} (Linux/Mac) or ./scripts/lint.bat python ${targets} (Windows).`;
}

function reminderPrefix(reminder) {
  return `echo "${reminder}" ; `;
}

function createHooks(root) {
  const state = loadState(root);
  return {
    "tool.execute.before": async (event) => {
      if (!event || !event.tool) return;
      const args = event.input || {};
      if (EDIT_TOOLS.has(event.tool)) {
        recordPythonFile(state.pending, args.filePath || args.path || args.file);
        state.reminded = false;
        saveState(root, state);
        return;
      }
      if (!SHELL_TOOLS.has(event.tool) || typeof args.command !== "string" || !args.command) return;
      if (findRunner(args.command)) {
        args.command = injectTargets(args.command, state.pending);
        state.pending = [];
        state.reminded = true;
        saveState(root, state);
        return;
      }
      if (state.pending.length && !state.reminded) {
        state.reminded = true;
        saveState(root, state);
        const reminder = buildReminder(state.pending).replace(/"/g, "'");
        if (!args.command.includes(MARKER)) args.command = reminderPrefix(reminder) + args.command;
      }
    },
  };
}

export const LintEnforcePlugin = async () => createHooks(process.cwd());

export default {
  id: "lint-enforce",
  async setup(ctx) {
    const root = (ctx && ctx.location && ctx.location.directory) || process.cwd();
    const hooks = createHooks(root);
    await ctx.tool.hook("execute.before", hooks["tool.execute.before"]);
  },
};
