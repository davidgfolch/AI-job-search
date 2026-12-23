# AI Job Search Default Development Guide

This guide covers the development workflows: testing, static analysis, coverage gates and structured logging.

## Editor

The VS Code workspace (`.vscode/AI-job-search.code-workspace`) and the root `pyproject.toml` that backs it are part of the setup, documented in [README_INSTALL.md](README_INSTALL.md#installation-steps).


## Testing

Run all tests across the monorepo:

- **Linux**: `./scripts/test.sh` (Optional: `--coverage`)
- **Windows**: `.\scripts\test.bat` (Optional: `--coverage`)

Run specific app tests (single or multiple):

- **Linux**: `./scripts/test.sh commonlib` or `./scripts/test.sh commonlib web e2e`
- **Windows**: `.\scripts\test.bat commonlib` or `.\scripts\test.bat commonlib web e2e`

### When to run the suites

Run them when the change touches **test code, production code, or the test runner
scripts** (`scripts/test.sh`, `scripts/test.bat`) — always include `commonlib`, and every
other modified `apps/*` module.

Skip them when the change is limited to **documentation or non-test scripts/config**: CI
workflows, coverage gates, install/sandbox/dev-workflow helpers, agent rules and skills. Those files are
not exercised by the unit or e2e suites, so a run proves nothing; say so in the summary
instead.

### E2E isolation from the live stack

E2E specs mock every API call. The runner starts its own Vite server on port 5174 pinned to an unreachable backend (`COMMONLIB_BACKEND_URL=http://127.0.0.1:1`) and never reuses an existing server, so a leaked request cannot reach the live backend or its database. In addition, a shared auto-fixture returns 404 for unmocked reads and **fails the test** on any unmocked `POST`/`PUT`/`PATCH`/`DELETE` to `/api/`; add an explicit `page.route` mock in the spec instead. The Docker sandbox (`scripts/test-sandbox.sh` / `dev.sh sandbox`) is for Dependabot verification, not E2E.

## Parallel Development (sibling clones)

`scripts/dev.sh` (Linux/Mac) and `scripts/dev.bat` (Windows) keep feature and Dependabot work
in a throwaway sibling clone (`../ai_job_search-<name>`), so the main workspace, its branches,
its gitignored lockfiles and its running stack are never touched:

```bash
./scripts/dev.sh new <name>     # clone + branch feat/<name> from master, .env/.env.secrets/lockfiles copied
./scripts/dev.sh dep <pr>       # clone ../ai_job_search-dependabot-<pr> and check the PR out
./scripts/dev.sh new dependabot-session  # session clone for the staging sync + promotion
./scripts/dev.sh sync           # fast-forward staging from master (inside the session clone)
./scripts/dev.sh test web       # delegates to scripts/test.sh inside the clone
./scripts/dev.sh sandbox backend
./scripts/dev.sh commit "msg" | push | pr [title] [--base br] | merge [-k] | cleanup <name>
./scripts/dev.sh list | status
```

`pr` defaults to `master` (pass `--base staging` for the Dependabot gate). `merge` waits for green checks, squash-merges, deletes the
head branch and then the clone (keep it with `-k`). Deleting a clone is guarded: it must be a
sibling of the repo named `ai_job_search-*` and a git work tree. `sync` never creates a merge
commit — it aborts when `staging` and `master` have diverged.

## Static Analysis

Static analysis is a blocking CI gate (`static-analysis` job): ESLint warnings fail the
gate just like errors, so it must finish with zero warnings. Run the same checks
locally before pushing:

- **Linux**: `./scripts/lint.sh` (runs everything) or `./scripts/lint.sh python|web|e2e`
- **Windows**: `.\scripts\lint.bat` (same modes)

| Target | Tool | What it checks |
|--------|------|----------------|
| `python` | [Ruff](https://docs.astral.sh/ruff/) | `apps/` and `scripts/` against the root [`ruff.toml`](../ruff.toml) |
| `web` | ESLint + `tsc -b` | `apps/web` lint rules and the TypeScript type check |
| `e2e` | ESLint | `apps/e2e` lint rules |

Ruff is installed **once for the whole repo** (a single zero-dependency binary, see
[README_INSTALL.md](README_INSTALL.md#73-install-ruff-python-static-analysis)); no app
needs it in its own environment. `scripts/lint.sh` falls back to `uvx ruff` when the
binary is not on the `PATH`, so a one-off `uvx ruff@latest check apps/ scripts/ --config
ruff.toml` also works.

### Ruff rules in force

| Rule | Meaning |
|------|---------|
| `E9` | Syntax errors and unreadable files |
| `F401` | Unused imports |
| `F841` | Unused local variables |
| `F811` | Redefinition of an unused name (dead code) |
| `ARG` | Unused function, method and lambda arguments |
| `B` | The whole [flake8-bugbear](https://github.com/PyCQA/flake8-bugbear) set (44 rules) |

The bugbear rules that shaped this codebase the most:

| Rule | Meaning |
|------|---------|
| `B007` | Loop control variable not used within the loop body |
| `B008` | Function call in an argument default (FastAPI `Depends`/`Query` are allowed) |
| `B011` | `assert False` (removed by `python -O`) |
| `B017` | Blind `pytest.raises(Exception)` |
| `B018` | Useless expression (a statement with no effect) |
| `B027` | Empty method in an abstract base class without `@abstractmethod` |
| `B028` | `warnings.warn` without an explicit `stacklevel` |
| `B034` | `re.sub` with positional `count`/`flags` arguments |
| `B904` | `raise` without `from` inside an `except` block |
| `B905` | `zip()` without an explicit `strict=` |

`B034` catches a real bug class: `re.sub(pattern, repl, string, count=0, flags=0)`
takes `count` before `flags`, so passing `re.M` (or `re.I | re.M`) positionally
silently caps the number of replacements instead of setting the flags. Always pass
`count=` and `flags=` as keyword arguments.

Enabling the whole `B` selector means a ruff release that adds new bugbear rules
turns them on automatically. That is intentional: a new bugbear rule usually
flags a real defect, and ruff is already installed unpinned
(`uv tool install ruff`). Pin a specific ruff version if that trade-off is not
wanted.

### Marking an intentionally unused argument

Prefix the parameter with `_` (`_properties`, `_start_time`). Ruff's
`dummy-variable-rgx` already accepts that convention, so no `noqa` is needed.

When the signature is fixed by a contract, add an explicit suppression with a reason:

```python
def stamp_caller_module(logger, method_name, event_dict: dict) -> dict:  # noqa: ARG001 - structlog processor signature
```

`ARG` is **not enforced on pytest modules** (`**/test/**`, `**/tests/**`,
`**/*_test.py`, `**/conftest.py`): pytest resolves a fixture by the name of the test
parameter, so an unused parameter cannot be renamed to `_name` without breaking
fixture resolution. Those parameters exist for the side effect of the fixture.

### TypeScript rules in force

`apps/web/eslint.config.js` defines the rule policy:

- `@typescript-eslint/no-unused-vars` — **error**, ignoring names that start with `_`.
- `@typescript-eslint/no-explicit-any` — **error** in production sources, **warning**
  in test, fixture and mock files.
- `react-hooks/rules-of-hooks` and `react-hooks/refs` — **error**.
- `react-hooks/exhaustive-deps`, `react-hooks/immutability` and
  `react-hooks/set-state-in-effect` — **warning** (React Compiler advisory rules;
  making them blocking would require migrating the components to the React
  Compiler model).

The gate fails on **errors**; warnings are reported but do not break the build.
`apps/web` also exposes `npm run typecheck` (`tsc -b`), which fails on any type
error. `apps/e2e` uses `eslint.config.mjs` with the same `_`-prefix convention and
reports `no-explicit-any` as a warning (the whole module is test code).

### Pre-commit hooks

The same rules run before the commit, on the changed files only, through
[pre-commit](https://pre-commit.com/) (install per
[README_INSTALL.md](README_INSTALL.md#74-install-pre-commit-optional-local-commit-hooks));
`pre-commit run --all-files` checks the whole repo once.

[`.pre-commit-config.yaml`](../.pre-commit-config.yaml) holds three hooks:

| Hook | What it runs |
|------|--------------|
| `ruff-check` | `ruff check --config ruff.toml --fix` on the staged Python files |
| `eslint-web` | `eslint` over `apps/web/src` with the app's own config |
| `eslint-e2e` | `eslint` over `apps/e2e` with the app's own config |

The two ESLint hooks are *local* hooks: they call the `eslint` already installed
in `apps/web` and `apps/e2e`, so the workspace dependencies must be installed
(`./scripts/install.sh` / `.\scripts\install.bat`) before
the first commit. The hooks never reformat — ruff only applies safe fixes and
eslint runs without `--fix` — so a finding fails the commit instead of rewriting
the code behind the author's back.

VS Code is wired to the same tools (`.vscode/settings.json`): the Ruff
extension fixes Python on save and the ESLint extension fixes TypeScript on
save. Import sorting and `ruff format` are off, because the repository does not
use them.

## Coverage Gates

`--coverage` does not only produce reports and badges: it enforces two floors on
**statements and lines only** (functions and branches are reported, never gated).
The coverage floor is 90% for the web frontend and for the scrapper.

### Frontend: web unit + e2e union

`scripts/coverage/frontend-coverage-gate.mjs` gates the **union** of the two frontend
suites, because neither number alone is meaningful: a lazily-routed page is invisible
to the unit run and barely touched by e2e.

```bash
# Runs the web unit suite with coverage, the e2e suite, then the union gate
./scripts/test.sh --coverage web e2e
```

- Per file, `total` and `covered` are the max of the two reports. Both tools count the
  same source lines, so max is the standard approximation for a union of covered-line
  sets (an exact union is not derivable from counts alone, since the two suites may
  cover the same line).
- There is deliberately **no separate e2e floor**: the e2e badge shows the union.
- Vitest keys are absolute and monocart keys are entry-URL relative (`src/...`); the
  gate canonicalises both to `apps/web/src/...` and **fails on denominator drift**, i.e.
  when the two suites did not measure the same file set.
- Test files, CSS and `node_modules` are excluded from both feeds, so the denominator
  is production code only.
- Outputs the merged report to `apps/e2e/coverage/coverage-frontend-summary.json`.

### Scrapper: production statements

```bash
./scripts/test.sh --coverage commonlib scrapper   # runs the production-statements gate
```

Tests live inside the package, so `[tool.coverage.run] omit` keeps `*/test/*` and
`*/conftest.py` out of the denominator — without it, near-perfectly covered test files
inflated the badge by ~8.8 points. `fail_under` is intentionally **not** set: coverage.py
only compares the branch-inclusive total, which this project does not gate on.

## Structured Logging

Every Python app in `apps/*` logs through one shared `structlog` configuration in `commonlib.observability`. Records are JSON lines with a dotted `domain.action` event name and `key=value` fields, written to stdout *and* mirrored to a per-app JSONL file. The backend dashboard and the Prometheus exporter in `commonlib.prometheus_exporter` read those files, so keeping the event names and fields stable is a contract, not a style preference.

### Wiring an app

The entrypoint configures logging as its first executable statement, before any other module logs:

```python
from commonlib.observability import configure_logging, get_logger


def run():
    configure_logging("myApp")
    logger = get_logger("myApp.main")
    logger.info("app.started")
```

The order matters. `COMMONLIB_LOG_LEVEL` and `COMMONLIB_LOG_COLOR` are read once, when structlog is first configured, and frozen on each logger's first call. The app *name* is resolved per record, so a later `configure_logging()` still re-points the JSONL file; the level cannot change that late.

`module` is stamped from the **caller**, so a record names the app module that produced it even when a shared `commonlib` helper logged it: `commonlib.terminalUtil.consoleTimer` called from `aiEnrich.pipeline` records `aiEnrich.pipeline`. The processor walks past the `structlog`, `commonlib` and test-runner frames and takes the first frame outside them, stopping at `__main__`. The name given to `get_logger(name)` is only the fallback for a record with no app frame above it, and it is still bound explicitly because `structlog.get_logger(name)` hands the name to the logger factory and `PrintLoggerFactory` discards it.

Because the processor owns `module`, no call site may pass it: `logger.info("job.done", module="x")` is rejected by the architecture test in `commonlib.test.architecture.architecture_logging`. A record that carries the stamped value as data uses `source_module` instead.

### Per-job context

A worker that handles one job at a time binds the id once, so every record emitted inside the block — including the shared helpers it calls — carries `job_id`, instead of each call site repeating it:

```python
from commonlib.observability import get_logger, job_log_context

with job_log_context(id):
    result = query_and_parse(...)
    _save(repo, id, result)
```

`job_id` is unbound when the block ends, also on an exception. A record can still pass `job_id=` explicitly, which wins over the context — useful for a loop whose id is not the job being processed. `job_log_context(None)` binds nothing, so a caller can wrap a job that may not have been fetched.

This is what makes the per-job duration gauge work: `job.result` carries the same `job_id` as the `job.started` that precedes it.

### Conventions

| Rule | Example |
|---|---|
| Event names are dotted `domain.action`, never sentences | `logger.info("job.result", job_id=id, duration=1.5)` |
| No f-strings in log calls; every dynamic value is a field | `logger.warning("job.retry", attempt=2, delay=3)` — not `f"retry {n}"` |
| Levels: `debug` per-item detail, `info` lifecycle, `warning` recoverable, `error` failed operation |  |
| Inside `except`, use `logger.exception(...)`; never pass `traceback=` | `logger.exception("skill.failed", skill=name, error=str(ex))` |
| Never log secrets, env values, SQL bind values, CV text, or model prompts/answers | log lengths, ids, names, counts, durations instead |
| Never log whole documents or large blobs | pass ids and counts as fields |

Records carry `event`, `module` (the calling app module), `logger` (the app name), `level`, `thread_id` (the emitting thread), and an ISO `timestamp`, plus whatever fields the call site passes.

**Batch progress and idle countdowns are records, not prints.** `commonlib.ai.ai_helpers.footer()` ends a batch: it logs `ai.batch_completed` with the `n/m` counters and fields, and puts the human progress line in `console=`, so the counters stay queryable and `docker-compose logs` still reads as a progress line. The line is printed once per job, so it is suited to a batch of thousands, not a per-item loop; a per-item loop belongs to `printJob()`.

`commonlib.ai.ai_helpers.logIdleWait(text, duration, event, **fields)` is the same idea for the wait between cycles: one rendered record carrying the human sentence as `message=` (with `wait_seconds` and the caller's `reason`), then a `WakeableTimer` so a shutdown signal cuts the sleep short. It only logs in a container (`isDocker()`); on an interactive terminal it keeps the in-place countdown, because a person is watching it. `ai_helpers.idleWait(text, duration)` is the same wait without a record, for a cycle whose event was already logged (aiEnrichSkill's service logs `jobs.skipped` itself). Prompts a person acts on, tables, and banners stay `print`.

### Two console modes

A record can carry two halves: the structured fields the JSONL stores, and the human line a person reads. The `console` field holds the human line, so an app can keep its old console wording without giving up queryable records:

```python
logger.info("linkedin.job.processed", job_id=job_id, insert_id=id,
            console=green(f"{job_id}, {title}, {cyan(company)} - "), end="")
```

| Mode | Console | File |
|---|---|---|
| `CONSOLE_RECORD` (default) | the `console=` text if present, otherwise the rendered record | every record |
| `CONSOLE_MESSAGE` | the `console=` text only, with no timestamp, level, or event name | every record |

In `CONSOLE_RECORD` a rendered record reads `timestamp [level] thread_id [app.module] event message=... fields...`: the thread id is a plain prefix after the level so parallel workers can be told apart at a glance, the level is padded to 5 characters (the width of `error`) and longer names are shortened (`warning` becomes `warn`), the bracket names the app and module, `message=...` is the first named field, right after the prefix, because the sentence is what a person reads first; the remaining fields follow in sorted order. The positions come from the columns, so they hold wherever the call placed `message`. A record without `message` renders exactly as before.

`CONSOLE_MESSAGE` is how an app keeps a quiet, old-style console: a record without `console=` is written to the JSONL and never reaches stdout, which also mutes the chatter of the shared `commonlib` modules the app imports. The scrapper is the reference implementation (`apps/scrapper/README.md`).

| Field | Effect |
|---|---|
| `console=` | The text to print. Anything non-string is coerced; the raw text (colors included) never reaches the file, only the ANSI-stripped `message` |
| `end=` | Terminator for the console text, `"\n"` by default. `end=""` rebuilds a `print(..., end='')` progress prefix. It is ignored in `CONSOLE_RECORD` mode, which always ends the rendered record with a newline, and it never reaches the file |

The mode is resolved per record instead of when structlog is configured, so an entrypoint can select it after a shared module already logged (`commonlib.sql.query_executor` and `commonlib.ollama.ollama_client` build their loggers at import time). An entrypoint selects it with `configure_logging("<app>", console=CONSOLE_MESSAGE)`.

Two rules follow from the split:

- A record that prints something a person needed before `COMMONLIB_LOG_LEVEL=20` became the default is logged at `info`, even if the wording says "DEBUG". Keep the level meaningful, not the old severity.
- The console text is still a log line, so it obeys the same rules: no secrets, no blobs, and no query strings that carry tracking parameters.

### Configuration

All apps share these variables. Set shared defaults in `.env`, machine-local overrides in `.env.local` (gitignored; Settings saves non-secret overrides there), and credentials in `.env.secrets`. In Docker these files are bind-mounted, so edits hot-reload where supported and otherwise need a restart, not a rebuild.

| Variable | Default | Meaning |
|---|---|---|
| `COMMONLIB_LOG_LEVEL` | `20` | 10=DEBUG, 20=INFO, 30=WARNING, 40=ERROR |
| `COMMONLIB_LOG_COLOR` | `True` | Colored console output instead of raw JSON on stdout |
| `COMMONLIB_LOG_CONSOLE_MODE` | `record` | `record` renders each record, `message` prints only the `console=` text |
| `COMMONLIB_LOG_DIR` | `data/logs` | Directory holding the JSONL files |
| `COMMONLIB_LOG_APP_NAME` | `app` | Provisional app name, used until an entrypoint sets one |
| `COMMONLIB_LOG_FILE_MAX_BYTES` | `10485760` | Rotate the file once it grows past this |
| `COMMONLIB_LOG_FILE_BACKUP_COUNT` | `5` | Rotated files to keep (`<app>.jsonl.1` … `.N`) |

`COMMONLIB_LOG_CONSOLE_MODE` is what an entrypoint passes as `console=` to `configure_logging`; an app such as the scrapper hard-codes its mode and only reads the variable when no entrypoint has selected one.

### Output layout

Each app writes `data/logs/<app>.jsonl` relative to its working directory — for example `apps/cron/data/logs/cron.jsonl` on the host. The directory is created on first write, and a failing write is never fatal and never silent: losing a log line must not take down a worker, so `log_writer.append_jsonl` drops the record and reports it once per path as `logs.write_failed` with a `chown` hint, re-arming the warning after the next successful write. This is what surfaces the usual culprit — a root-owned `data/` folder created by a container and then unwritable by the host user; `install.sh` fixes those owners (see [README_INSTALL.md](README_INSTALL.md)). Containers receive the same files through the read-only log mounts declared in `docker-compose.yml`.

```bash
# Tail one app
tail -f apps/backend/data/logs/backend.jsonl

# Count events by level
jq -r '.level' apps/backend/data/logs/backend.jsonl | sort | uniq -c

# Top event names
jq -r '.event' apps/backend/data/logs/backend.jsonl | sort | uniq -c | sort -rn | head
```

Per-app details live in each module's own README (`apps/<module>/README.md`); the metrics contract built on top of these files is in [README_METRICS.md](README_METRICS.md).

## README Screenshots

The UI gallery under `READMEs/assets/screenshots/` is generated by Playwright, so it can be refreshed instead of hand-cropped.

```bash
cd apps/e2e
npm run screenshots                                             # mocked API, isolated Vite server, all viewports
E2E_SCREENSHOTS_BASE_URL=http://localhost:5173 npm run screenshots  # capture a running stack (e.g. docker-compose up -d)
E2E_SCREENSHOTS_BLUR="#job-table .company-column,.user-email" npm run screenshots  # extra selectors to blur
```

- Screens are configured in `apps/e2e/screenshots/screens.config.ts`: route, wait selector, optional interaction, mock and blur selectors. Output files are `<screen>-<viewport>.png`.
- Viewports are Playwright projects in `apps/e2e/screenshots/playwright.config.ts` (`desktop` 1640×900, `tablet` 1024×768, `mobile` 390×844). Add a project to capture another CSS size.
- Pages lock their layout to `100vh` and scroll inside, so the generator grows the viewport height until those panels show all their content (capped at `E2E_SCREENSHOTS_MAX_HEIGHT`, default 6000). Set `fitToContent: false` on a screen to keep the plain viewport capture, or give it `css` overrides for layouts that size themselves from the viewport (the statistics grid).
- Sensitive content is blurred with CSS before the capture: the per-screen `blur` selectors, the `E2E_SCREENSHOTS_BLUR` env var, and any element marked with `data-sensitive` or the `screenshot-blur` class.
- The captures run from their own config and `testDir`, so `./scripts/test.sh e2e` does not run them and CI stays unaffected.

## Agentic SDLC

Agent skills, rules, and workflows (including CodeGraph and the dependabot agent) are documented in [AGENTIC_SDLC.md](AGENTIC_SDLC.md). All agent skills live under `.claude/skills/`.

## Documentation

Documentation must stay accurate and high-level, not track every change: fix the docs a change made wrong, and update the READMEs only for user-visible or setup changes. The policy lives in `.claude/rules/documentation-update.md`; the agent mechanisms are described in [AGENTIC_SDLC.md](AGENTIC_SDLC.md#documentation-policy-fix-if-wrong-high-level-only).

## Related Documentation

- **Agentic SDLC**: [AGENTIC_SDLC.md](AGENTIC_SDLC.md)
- **Installation Guide**: [README_INSTALL.md](README_INSTALL.md)
- **Docker Development**: [DOCKER_DEV.md](DOCKER_DEV.md)
- **Contribution Guide**: [README_CONTRIBUTE.md](README_CONTRIBUTE.md)
- **Metrics & Grafana**: [README_METRICS.md](README_METRICS.md)
