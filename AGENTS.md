# AGENTS.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Project Overview

AI Job Search is a monorepo for scraping, managing, and AI-enriching job offers from multiple platforms (LinkedIn, Infojobs, Glassdoor, Tecnoempleo, Indeed).

## Build and Development Commands

### Environment Setup
Secrets (`.env.secrets`, copied from `scripts/.env.secrets.example`) and dependency installation are documented once in [README_INSTALL.md](READMEs/README_INSTALL.md); `./scripts/install.sh` / `.\scripts\install.bat` performs the full install.
```bash
# Start services with Docker
docker-compose up -d
```

### Ollama: host vs container
The `ollama` service is opt-in (`--profile ollama`) and no module hard-depends on it, so it never starts implicitly. The workers can stay in Docker with Ollama on the host, in a container or on another LAN machine: they resolve the server at startup (configured URL → Docker/host fallbacks → LAN scan) and probe it before sending a batch. Setup, `.env` pins, subnets and probe knobs are documented once in [Distributed execution & LAN service auto-discovery](READMEs/DISTRIBUTED_EXECUTION.md#ollama-host-container-or-another-lan-machine).
Containers reach the host through `extra_hosts: host.docker.internal=host-gateway` (`backend`, `aienrich`, `aienrichskill`). Without it that name does not resolve and the workers crash-loop on `ollama.unreachable`.

### Sandboxed Docker Verification (dependabot-agent)
Brings a service up in an isolated `dependabot-test` project so the live `ai-job-search-*` stack and its data are never touched. Uses `docker-compose.test.override.yml` (renamed `-test` containers, remapped ports, data under `.docker-sandbox/`), and tears the sandbox down on exit.
```bash
# Windows
.\scripts\test-sandbox.bat <service> [--profile <name>] [--no-db-clone] [--keep]
# Linux/Mac
./scripts/test-sandbox.sh <service> [--profile <name>] [--no-db-clone] [--keep]

# Examples
.\scripts\test-sandbox.bat backend
.\scripts\test-sandbox.bat --profile aiEnrichSkill aienrichskill
```
- `backend` auto-clones the live MySQL `jobs` DB into the sandbox (via `scripts/mysql/backup.*`); skip with `--no-db-clone`.
- Mongo boots fresh/empty from `scripts/mongo/init.js`; ollama/prometheus/grafana are never duplicated.
- Profile-gated ai workers need their profile (`--profile aienrich|aiEnrichSkill`).
- Ollama-dependent services (`aienrich`, `aienrichskill`) are validated build-only + unit tests + ci-gate, not `up`.

### Parallel Development (sibling clones)
`scripts/dev.sh` (Linux/Mac) and `scripts/dev.bat` (Windows) run feature work in a throwaway sibling clone, so the main workspace, its branches, its lockfiles and its running stack stay untouched:
```bash
./scripts/dev.sh new <name>        # ../ai_job_search-<name>, branch feat/<name> from master, runtime state copied + deps synced
./scripts/dev.sh dep <pr>          # ../ai_job_search-dependabot-<pr>, PR checked out, deps refreshed for its base
./scripts/dev.sh list | status | sync | cleanup <name>
./scripts/dev.sh test [modules] | sandbox <service> | commit "msg" | push | pr [title] [--base br] | merge [-k]
```
- Clones are named `ai_job_search-*`, live beside the repo, and `cleanup`/`merge` refuse to delete anything else.
- Git state comes from a clean `git clone`; the clone then inherits `.env.secrets`, gitignored lockfiles, `node_modules` and a CodeGraph DB snapshot from the caller. A sibling uv cache on the same filesystem hardlinks packages into each clone's venv instead of copying them. Pass modules to `new`/`dep` to prepare only those (default: all); `dev test` reuses the selection. See [Dependabot PR workflow](READMEs/AGENTIC_SDLC.md#dependabot-pr-workflow).
- `test` and `sandbox` delegate to the existing `scripts/test.sh` / `scripts/test-sandbox.sh` inside the clone they are called from.
- Local e2e is serialized across clones through the shared `../.ai-job-search-e2e.lock` (fixed dev-server port, 3 browser projects × half the CPU cores), and runs **chromium only** locally; `E2E_ALL_BROWSERS=1` restores firefox/webkit, while CI keeps the full matrix. `merge` waits for the pipeline with `DEV_CHECKS_TIMEOUT` (default 40 min).
- `sync` fast-forwards `staging` from `master` and pushes it; run it before Dependabot work so PRs are built on a current base. It stops instead of creating a merge commit when the branches diverged.
- `new` branches from `master` and `pr` targets `master` (pass `--base staging` only for the Dependabot gate); `merge` waits for green checks, squash-merges, deletes the branch and then the clone (keep it with `-k`).
- Only one sandbox at a time: `dependabot-test` is a fixed compose project with fixed ports.

### Dependencies
[README_INSTALL.md](READMEs/README_INSTALL.md) covers the dependency install, automated by the setup script or per app. Package managers: Poetry (`scrapper`), uv (`commonlib`, `backend`, `aiEnrich`, `aiEnrichSkill`, `aiCvMatcher`, `aiFormFiller`, `cron`) and npm (`web`, `e2e`).

### Web Frontend (apps/web)
```bash
# Dev server
./apps/web/run.sh   # Windows: .\apps\web\run.bat

# Lint (from the repo root)
./scripts/lint.sh web
```
Note: vitest 5 (apps/web) requires Node >= 22.12.0; prefer Node 24/26 (CI uses 24). If local Node is 22.12.0 and vitest workers fail with undici/zstd errors, use Node 24+ (e.g. `export PATH="$HOME/.nvm/versions/node/v26.8.2/bin:$PATH"`).

The dev server resolves the backend API at startup (`apps/web/src/common/backendResolver.ts`): it waits for a candidate to answer `/health` (`WEB_BACKEND_WAIT_TIMEOUT_SECONDS`, default 120) before serving, and a watchdog (`backendWatchdog.ts`) re-resolves the backend after `WEB_BACKEND_MAX_RETRIES` consecutive failures, retargeting the live Vite proxy. In Docker the candidates are `backend:8000` → `host.docker.internal:8000` → `localhost:8000`; the web service maps `host.docker.internal=host-gateway` through `extra_hosts`. The wait and the watchdog are skipped under vitest, so the test suite never waits for a running backend.

### E2E Tests (apps/e2e)
```bash
# Run Playwright tests through the centralized runner
./scripts/test.sh e2e

E2E never touches the live backend/DB: the runner pins its dev server to an unreachable backend and a shared guard fails unmocked writes. See [E2E isolation](READMEs/README_DEVELOPMENT.md#e2e-isolation-from-the-live-stack).

# Interactive UI mode (inside apps/e2e)
npm run test:ui

# Generate test code (inside apps/e2e)
npm run codegen
```

### Testing
Always use the centralized test script to run tests. Never run `poetry run pytest`, `uv run pytest`, or `npm test` directly. Always include `commonlib` as it contains architecture tests and is a shared library; also include any other modified `apps/*` modules.
```bash
# Run all tests (Linux/Mac)
./scripts/test.sh

# Run all tests (Windows)
.\scripts\test.bat

# Run commonlib + specific modified apps (Linux/Mac)
./scripts/test.sh commonlib scrapper web e2e

# Run commonlib + specific modified apps (Windows)
.\scripts\test.bat commonlib scrapper web e2e

# With coverage (also runs the web+scrapper coverage gates)
./scripts/test.sh --coverage
```

Coverage floors are 90% on **statements and lines** (functions and branches are reported only). The frontend gate runs on the union of web unit and e2e coverage; the scrapper gate on production statements only. See [READMEs/README_DEVELOPMENT.md](READMEs/README_DEVELOPMENT.md#coverage-gates).

Run the suites when the change touches test code, production code, or the test runner scripts (`scripts/test.sh`, `scripts/test.bat`). Skip them when the change is limited to documentation or non-test scripts/config (CI workflows, coverage gates, install/sandbox helpers, agent rules and skills) - those are not exercised by the unit or e2e suites, so state in the summary that the suites were skipped for that reason.

This requirement is enforced in the tool call, not left to memory: `architecture_test.py` (file length, layering, test naming, sibling tests, bare `print()`, the `console=` contract) lives in commonlib, so a runner call that omits `commonlib` silently skips it.

| Mechanism | Harness | What it does |
|-----------|---------|--------------|
| `.claude/rules/test-enforcement.md` | all | Canonical policy: which changes require the suite and how it must be invoked |
| `.claude/hooks/test-enforce.py` | Claude Code (`PreToolUse` on `Edit`/`MultiEdit`/`Write`/`NotebookEdit` and on `Bash`) | Adds `commonlib` and the changed modules to a `scripts/test.sh` / `scripts/test.bat` invocation, and injects a reminder with the exact command to run |
| `.opencode/plugins/test-enforce.js` | opencode | Same behavior: injects the missing targets into a test-runner call and prints the reminder once on the next shell call |

Changes that require the suite: `apps/**/*.py`, `apps/web/src/**`, `apps/e2e/**`, the test runners themselves, `.env*`, dependency manifests (`pyproject.toml`, `package.json`, lock files) and other `scripts/**` files. Documentation, CI workflows, coverage gates, install/sandbox helpers and agent rules/skills do not.

### Static Analysis
Static analysis is a blocking CI gate (`static-analysis` job). Run it locally with the same entry point CI uses:
```bash
# Whole repo: ruff + web eslint/tsc + e2e eslint
./scripts/lint.sh          # or .\scripts\lint.bat

# Per target
./scripts/lint.sh python   # ruff over apps/ and scripts/ (root ruff.toml)
./scripts/lint.sh web      # eslint + tsc -b over apps/web
./scripts/lint.sh e2e      # eslint over apps/e2e
```
Ruff is installed once for the whole repo by `scripts/install.*`; no app needs it in its own environment. Rule set (Ruff selectors, bugbear rules), the unused-argument conventions, pre-commit hooks and VS Code wiring are documented once in [READMEs/README_DEVELOPMENT.md#static-analysis](READMEs/README_DEVELOPMENT.md#static-analysis).

### Running Individual Apps
Each app has a runner in its own directory (`run.sh` on Linux/Mac, `run.bat` on Windows):
```bash
./apps/backend/run.sh          # FastAPI + reload, port 8000
./apps/web/run.sh              # Vite dev server, port 5173
./apps/scrapper/run.sh         # scrapper loop; pass a platform (e.g. linkedin) to run only that site
./apps/aiEnrich/run.sh
./apps/aiEnrichSkill/run.sh
./apps/aiFormFiller/run.sh
./apps/cron/run.sh
```
`apps/aiCvMatcher` has no runner: start it with Docker (`docker-compose up -d aicvmatcher`) or `uv run aicvmatcher` from `apps/aiCvMatcher`. Module-specific flags and configuration: each `apps/<module>/README.md`.

## Architecture

### Module Dependency Graph
```
commonlib ← backend
commonlib ← scrapper  
commonlib ← aiEnrich
commonlib ← aiEnrichSkill
commonlib ← aiCvMatcher
commonlib ← aiFormFiller
commonlib ← cron
backend ← web (via REST API)
```

### Key Components

**commonlib** (`apps/commonlib/commonlib/`)
- Shared library used by all Python apps
- `mysqlUtil.py`, `sqlUtil.py`: Database access layer
- `aiEnrichRepository.py`: AI enrichment data persistence
- `skill_enricher_service.py`: Skill extraction logic
- Installed as local dependency: `commonlib = {path = "../commonlib", develop = true}`

**backend** (`apps/backend/`)
- FastAPI REST API serving the web frontend
- Entry point: `main.py`
- API docs at `/docs` (Swagger) and `/redoc`
- **Repositories** (`repositories/`):
  - `jobs_repository.py`: Facade for backward compatibility
  - `jobReadRepository.py`: Read operations (list, count, fetch)
  - `jobWriteRepository.py`: Write operations (create, update)
  - `jobDeleteRepository.py`: Delete operations with transaction support
  - `jobQueryRepository.py`: Query operations for applied jobs
  - `statistics_repository.py`: Statistics queries
  - `snapshots_repository.py`: Job snapshots for historical data
  - `combinedStatsRepository.py`: Combined stats (active + archived)

**web** (`apps/web/src/`)
- React 19 + TypeScript + Vite frontend
- State: TanStack Query (React Query)
- Routing: React Router
- Structure: `components/`, `pages/`, `hooks/`, `services/`, `types/`

**scrapper** (`apps/scrapper/scrapper/`)
- `navigator/`: Selenium browser automation per site (e.g., `linkedinNavigator.py`)
- `services/`: Business logic per site (e.g., `LinkedinService.py`)
- Coordinator scripts: `linkedin.py`, `infojobs.py`, etc.
- Supports `SCRAPPER_USE_UNDETECTED_CHROMEDRIVER=true` for bot detection bypass

**aiEnrichSkill** (`apps/aiEnrichSkill/`)
- Skill enrichment module supporting Ollama and HuggingFace backends
- Extracted from `aiEnrich` (Ollama)
- See `apps/aiEnrichSkill/README.md` for configuration

**aiCvMatcher** (`apps/aiCvMatcher/`)
- Local fast CV matching service
- Uses local `SentenceTransformers` from Hugging Face
- Operates on the pending CV match queue in the database


**e2e** (`apps/e2e/`)
- Playwright E2E tests for the web application

### Database
- MySQL 9 (Docker service `mysql_db`)
- Default credentials: `root/rootPass`, database: `jobs`
- Init scripts: `scripts/mysql/`

## Configuration

Environment variables are split across two files:
- `.env` (config): non-sensitive settings (cadencies, flags, URLs, model config)
- `.env.secrets` (credentials, copied from `scripts/.env.secrets.example`): emails, passwords, API keys
- `SCRAPPER_*_RUN_CADENCY`: Scraping frequency (e.g., `2h`, `40m`)
- `SCRAPPER_*_RUN_CADENCY_7-19=40m`: Time-based cadency override for specific hours
- `SCRAPPER_JOBS_SEARCH`: Comma-separated job search terms
- `AI_CVMATCHER_ENABLED=True`: Enable CV matching (uses the CV in `apps/aiCvMatcher/cv/cv.txt`)
- `SCRAPPER_USE_UNDETECTED_CHROMEDRIVER=True`: Bypass bot detection

## Code Style

- **Max line length**: 200 characters
- **Method signatures**: Keep parameters on the same line when possible, avoid line-per-parameter
- **Closing braces/parens**: Keep on the same line as last content, not on their own line
- **Method bodies**: Avoid extra spaces inside parentheses, e.g., `func(arg)` not `func( arg )`. Avoid empty lines inside method bodies.
- **Logging**: Structured events via `commonlib.observability` (see [Structured Logging](READMEs/README_DEVELOPMENT.md#structured-logging)). Bare `print()` is only allowed for presentational output listed in `PRINT_ALLOWLIST` in `apps/commonlib/commonlib/test/architecture/architecture_logging.py` — a commonlib architecture test enforces this.

## Documentation Policy (fix if wrong, high-level only)

Documentation is not a changelog: fix docs the change made wrong, and update the user-facing READMEs only for user-visible features, UI flows and setup/run steps.
SQL DDL, API endpoints and JSON payloads are code-owned (`scripts/mysql/ddl.sql`, route handlers, CodeGraph) — link to the source rather than copying them.
The policy is defined once in `.claude/rules/documentation-update.md` and described in
[READMEs/AGENTIC_SDLC.md](READMEs/AGENTIC_SDLC.md#documentation-policy-fix-if-wrong-high-level-only) — link to it instead of duplicating mechanics.
State in the final summary which docs you updated, or that none needed changes.

## Database Safety (ask before any write)

The `jobs` MySQL database is live production data. **Never execute a data or schema mutation on your own initiative.** Measure the current state with read-only SQL, state the exact statement and the expected row count, then wait for the user's explicit "yes". This covers `INSERT`/`UPDATE`/`DELETE`/`DROP`/`TRUNCATE`/`ALTER`/`CREATE`/`GRANT`, piping a `.sql` file into a client, mongo/redis writes, and volume-destroying commands such as `docker compose down -v`. Read-only access (`SELECT`, `SHOW`, `EXPLAIN`, logs, `.env`, `docker compose restart`) is always fine.

Enforced by `.claude/rules/db-mutation-permission.md` + `.claude/hooks/db-mutation.py` (Claude Code) and `.opencode/plugins/db-mutation.js` (opencode), which **block the tool call**. After the user approves a specific statement, re-run it with the `AI_DB_WRITE_APPROVED` token in the command. Details: [READMEs/AGENTIC_SDLC.md](READMEs/AGENTIC_SDLC.md#database-changes-require-user-permission-enforced-guardrail).

## Branch Workflow

`master` is the default branch for every non-Dependabot change (features, fixes, docs, CI, agent rules). `staging` is reserved for Dependabot sessions: sync `master` into `staging` when one starts, promote `staging` into `master` when it ends green, and never start a feature/fix/docs change on `staging`. The full policy lives in `.claude/rules/branch-workflow.md`.

## Skills

Agent skills are located in `.claude/skills/`:
- `skill-builder`: Create new agent skills
- `docs-writer`: Write/update docs (short root README, one canonical source + links, `scripts/*` entry points)
- `e2e-implementer`: Create Playwright E2E tests
- `test-implementer`: Implement unit tests
- `codegraph`: Query the CodeGraph code-intelligence index (explore/node/impact/affected); the default for codebase questions
- `version-bumper`: Bump the version of any apps/* module following semver
- `dependabot-agent`: Process open GitHub Dependabot PRs in a throwaway sibling clone (`../ai_job_search-dependabot-<pr>`)
- `gh-actions-debug`: Debug GitHub Actions / Dependabot run failures with the gh CLI
- `scrapling-implementer`: Scrapling library usage (fetching, parsing, spiders)
- `crawlee-page-analyst`: Analyze a source page that changed (DOM/URL redesign) with Crawlee before changing `apps/scrapper`, producing selector-level requirements
- `view-backend-logs`: How to view backend logs using docker-compose

## CodeGraph (code intelligence)

For codebase questions, use CodeGraph before the first grep, search or source-file read (and put this rule in every subagent prompt that explores code): `codegraph_explore` / `codegraph_node` MCP tools when available, otherwise `codegraph explore "<question>"` / `codegraph node <symbol>`; `callers`/`callees`/`impact`/`affected` for relationships. Read raw files only for lines CodeGraph or an earlier read already located.

Tool docs, index lifecycle and the `.codegraph/` rules: [READMEs/AGENTIC_SDLC.md](READMEs/AGENTIC_SDLC.md#codegraph-code-intelligence); full command list: `.claude/skills/codegraph/SKILL.md`.
