# AGENTS.md

This file provides guidance to agentic coding assistants working with code in this repository.

## Project Overview

AI-powered job search monorepo with multi-platform scraping, AI enrichment, and web interface for managing job applications.

## Monorepo Structure

| Component | Path | Tech Stack | Package Manager |
|-----------|------|------------|----------------|
| **commonlib** | `apps/commonlib/` | Python utilities | Poetry |
| **scrapper** | `apps/scrapper/` | Python, Selenium + Scrapling | Poetry |
| **backend** | `apps/backend/` | Python, FastAPI | uv |
| **aiEnrich** | `apps/aiEnrich/` | Python, Ollama | uv |
| **aiEnrichSkill** | `apps/aiEnrichSkill/` | Python, Ollama & HuggingFace | uv |
| **aiCvMatcher** | `apps/aiCvMatcher/` | Python, SentenceTransformers | uv |
| **aiFormFiller** | `apps/aiFormFiller/` | Python, FastAPI + browser extension | uv |
| **cron** | `apps/cron/` | Python, MongoDB-backed scheduler | uv |
| **web** | `apps/web/` | React, TypeScript, Vite | npm |
| **e2e** | `apps/e2e/` | Playwright | npm |

## Build & Test Commands

### Test Execution
All tests run through the centralized runner — never `npm test`, `uv run pytest` or `poetry run pytest` directly:
```bash
# One module (add commonlib when the change involves it)
./scripts/test.sh commonlib backend

# Several modules
./scripts/test.sh commonlib web e2e

# E2E only
./scripts/test.sh e2e
```

### Parallel Development (sibling clones)
Feature and Dependabot work runs in a throwaway sibling clone so the main tree stays clean:
```bash
./scripts/dev.sh new <name>     # ../ai_job_search-<name> + branch feat/<name> (from master)
./scripts/dev.sh dep <pr>       # ../ai_job_search-dependabot-<pr> with the PR checked out
./scripts/dev.sh new dependabot-session  # session clone for the staging sync + promotion
./scripts/dev.sh sync           # fast-forward staging from master (inside the session clone)
./scripts/dev.sh test <module>  # scripts/test.sh inside the clone
./scripts/dev.sh sandbox <svc>  # scripts/test-sandbox.sh inside the clone
./scripts/dev.sh commit "msg" | push | pr [title] | merge [-k] | cleanup <name>
```

### Full Suite & Coverage
```bash
# All tests with coverage
./scripts/test.sh --coverage

# Specific app tests (single or multiple)
./scripts/test.sh web
./scripts/test.sh backend
./scripts/test.sh commonlib web
./scripts/test.sh commonlib web e2e
./scripts/test.sh --coverage backend  # with coverage

# E2E tests only
./scripts/test.sh e2e
```

### Development, Linting & Running Apps
```bash
# Dependencies (whole workspace, commonlib first)
./scripts/install.sh    # or .\scripts\install.bat

# Dev servers (per-module wrappers; .bat equivalents on Windows)
./apps/backend/run.sh      # FastAPI + reload, port 8000
./apps/web/run.sh          # Vite dev server, port 5173
./apps/scrapper/run.sh     # scrapper (pass a platform to run just that one)
```

Web production build (`npm run build` in `apps/web`) and the per-module details are in [apps/web/README.md](../apps/web/README.md) and [README_DEVELOPMENT.md](../READMEs/README_DEVELOPMENT.md).

### Static Analysis (blocking CI gate)
```bash
# Whole repo (ruff + web eslint/tsc + e2e eslint)
./scripts/lint.sh          # or .\scripts\lint.bat
./scripts/lint.sh python   # ruff over apps/ and scripts/ (root ruff.toml)
./scripts/lint.sh web      # eslint + tsc -b over apps/web
./scripts/lint.sh e2e      # eslint over apps/e2e
```
Ruff is installed once for the whole repo by `scripts/install.*`; no app needs it in its own environment. Rule set, unused-argument conventions, pre-commit hooks and VS Code wiring: [README_DEVELOPMENT.md#static-analysis](../READMEs/README_DEVELOPMENT.md#static-analysis).

## Code Style Guidelines

### Python (Commonlib, Backend, Scrapper)
- **Imports**: Group in order: stdlib, third-party, local imports
- **Types**: Use Python 3.10+ type hints consistently
- **Naming**: snake_case for variables/functions, PascalCase for classes
- **Error Handling**: Use specific exceptions, avoid bare except clauses
- **Dependencies**: uv for new projects, Poetry for legacy (commonlib, scrapper)
- **Testing**: pytest with `test_` prefix, use fixtures for setup/teardown. Use `@pytest.mark.parametrize` with descriptive `id=` for repetitive test cases.
- **Logging**: Structured events via `commonlib.observability` (root READMEs/README_DEVELOPMENT.md#structured-logging). Bare `print()` only for presentational output in the `PRINT_ALLOWLIST` (`apps/commonlib/commonlib/test/architecture/architecture_logging.py`) — enforced by a commonlib architecture test.

### TypeScript/React (Web Frontend)
- **Imports**: External libs first, then internal modules, avoid relative import hell
- **Types**: Strict TypeScript enabled, prefer explicit types over `any`
- **Components**: PascalCase for components, camelCase for functions/variables
- **Hooks**: Custom hooks pattern for state logic separation (see `apps/web/src/pages/viewer/hooks/`)
- **Testing**: Vitest with Testing Library, tests co-located with source files in `test/` subdirectories
- **React Act Warnings**: When testing hooks with `renderHook`, always wrap state updates in `act()`:
  ```typescript
  import { act } from '@testing-library/react';
  
  // ❌ Wrong - causes act(...) warning
  result.current.setTimeRange('Last week');
  await waitFor(() => expect(result.current.timeRange).toBe('Last week'));
  
  // ✅ Correct - wrapped in act()
  await act(async () => {
      result.current.setTimeRange('Last week');
  });
  await waitFor(() => expect(result.current.timeRange).toBe('Last week'));
  ```

### Architecture Patterns

#### Backend (FastAPI Layered)
```
api/          - Route handlers (FastAPI endpoints)
services/     - Business logic layer
repositories/ - Data access layer (use commonlib.sql.mysqlUtil.MysqlUtil)
models/       - Pydantic models
```
- API → Services → Repositories (no skipping layers)
- No direct database access from Services layer
- No circular dependencies between layers

#### Frontend (React/TypeScript)
- **State Management**: TanStack Query for server state, custom hooks for domain logic
- **Query Keys**: `[entity, filters]` pattern for TanStack Query
- **API Calls**: Centralized in `api/` directories using axios with error handling
- **Components**: Atomic design with pages/ as top-level organization

## Key Conventions

1. **Preserve Existing Code**: When editing files, only make changes necessary for the task at hand. Do NOT reformat, reword, or restyle code that isn't being intentionally modified. Preserve:
   - Original quote style (single vs double)
   - Original line breaks and spacing
   - Original variable/function naming
   - Original code structure unless refactoring is the explicit goal

2. **File Length**: Warn if files exceed 200 lines, fail at 300+ lines
2. **Test Location**: Tests must be in `test/` subdirectories parallel to source files
3. **Test Naming**: Test files should be `[ModuleName].test.ts` or `[module_name]_test.py`
4. **Polling**: Watcher patterns use 5-minute intervals with aggressive debouncing
5. **SQL**: Raw SQL supported via `sql_filter` parameter in backend APIs
6. **Documentation**: Avoid explanatory comments - code should be self-documenting

## Required Architecture Tests

`apps/commonlib/commonlib/test/architecture_test.py` is the only place the repo's architecture rules are enforced (file length, layered architecture across Python modules, test-file naming, sibling-test correspondence, bare `print()`, the `console=` logging contract). It lives in commonlib, so it runs **only** when commonlib is one of the modules passed to the centralized test script — always include it:

```bash
# Linux/Mac
./scripts/test.sh commonlib
# Windows
.\scripts\test.bat commonlib
```

The frontend architecture test runs as part of the `web` module:

```bash
./scripts/test.sh commonlib web      # Linux/Mac
.\scripts\test.bat commonlib web     # Windows
```

This is enforced in the tool call, not left to memory: `.claude/rules/test-enforcement.md` (canonical policy), `.claude/hooks/test-enforce.py` (Claude Code) and `.opencode/plugins/test-enforce.js` (opencode) add the missing targets to a `scripts/test.sh` / `scripts/test.bat` invocation and inject a reminder with the exact command to run. The rule applies to changes in `apps/**/*.py`, `apps/web/src/**`, `apps/e2e/**`, the test runners themselves, `.env*`, dependency manifests and other `scripts/**` files; documentation, CI workflows, coverage gates, install/sandbox helpers and agent rules/skills are excluded.

## Definition of Done

Before marking any task as complete, always verify:
1. **No architecture violations**: Run architecture tests to ensure no files exceed 200 lines
2. **Tests pass**: Ensure all related tests pass after changes — required when the change touches test code, production code, or `scripts/test.sh`/`scripts/test.bat`. Skip it when the change is only docs or non-test scripts/config (CI workflows, coverage gates, install/sandbox helpers, agent rules and skills) and say why in the summary.
3. **Lint/TypeScript clean**: Run linting and type checking commands
4. **Docs accurate**: Fix only what the change made wrong (see `.claude/rules/documentation-update.md`) and list the updated docs in your summary (or state that none were needed)

```bash
# Quick check for architecture violations (always run before finishing)
./scripts/test.sh commonlib web
```

## Testing Requirements

- **Coverage**: 90% floor on statements and lines (functions/branches are reported only). The frontend is gated on the union of web unit + e2e coverage via `scripts/coverage/frontend-coverage-gate.mjs`; the scrapper via `scripts/coverage/scrapper_coverage_gate.py`. Generate badges with `--coverage`
- **Test Order**: commonlib tests run first, then other apps, then E2E
- **Windows Compatibility**: Use appropriate conditional blocks for OS-specific code

## Environment Setup

```bash
# Full stack development
docker-compose up -d  # MySQL, MongoDB, Backend, Web, aicvmatcher, aiformfiller, cron, Prometheus, Grafana

# Ollama is opt-in (`--profile ollama`): the Ollama-backed modules auto-detect a
# host-installed server via the fallback chain in commonlib/ollama/ollama_config.py, so
# add the profile only when you want Ollama itself containerized.
docker-compose --profile aienrich up -d aienrich
docker-compose --profile ollama --profile aienrich up -d

# Install all dependencies
./scripts/install.sh   # Linux/Mac
.\scripts\install.bat  # Windows

# Remove installed dependencies (interactive menu)
./scripts/uninstall.sh   # Linux/Mac
.\scripts\uninstall.bat  # Windows
```

## Documentation Policy (fix if wrong, high-level only)

Documentation is not a changelog: fix docs the change made wrong, and update the user-facing READMEs only for user-visible features, UI flows and setup/run steps.
SQL DDL, API endpoints and JSON payloads are code-owned (`scripts/mysql/ddl.sql`, route handlers, CodeGraph) — link to the source rather than copying them.
The policy is defined once in `.claude/rules/documentation-update.md` and described in [READMEs/AGENTIC_SDLC.md](../READMEs/AGENTIC_SDLC.md#documentation-policy-fix-if-wrong-high-level-only);
don't duplicate mechanics across `README.md`, `AGENTS.md` and this file.

## Database Safety (ask before any write)

The `jobs` MySQL database is live production data: **never execute a data or schema mutation on your own initiative.** Measure first with read-only SQL (`SELECT`/`SHOW`/`EXPLAIN`), state the exact statement and the expected row count, then wait for the user's explicit "yes". Blocked without permission: `INSERT`/`UPDATE`/`DELETE`/`DROP`/`TRUNCATE`/`ALTER`/`CREATE`/`GRANT`, piping a `.sql` file into a client, mongo/redis writes, and volume-destroying commands (`docker compose down -v`, `docker volume rm`). The policy lives in `.claude/rules/db-mutation-permission.md` and is enforced in the tool call by `.claude/hooks/db-mutation.py` (Claude Code) and `.opencode/plugins/db-mutation.js` (opencode), which block it. After the user approves a specific statement, re-run it with the `AI_DB_WRITE_APPROVED` token in the command. Details: [READMEs/AGENTIC_SDLC.md](../READMEs/AGENTIC_SDLC.md#database-changes-require-user-permission-enforced-guardrail).

## Branch Workflow

`master` is the default branch for every non-Dependabot change (features, fixes, docs, CI, agent rules). `staging` is reserved for Dependabot sessions: sync `master` into `staging` when one starts, promote `staging` into `master` when it ends green, and never start a feature/fix/docs change on `staging`. The full policy lives in `.claude/rules/branch-workflow.md`.

## Skills

Agent skills are located in `.claude/skills/`:
- `skill-builder`: Create new agent skills
- `docs-writer`: Write/update docs (short root README, one canonical source + links, `scripts/*` entry points)
- `e2e-implementer`: Create Playwright E2E tests
- `test-implementer`: Implement unit tests
- `codegraph`: Query the CodeGraph code-intelligence index (explore/node/impact/affected); the default for codebase questions
- `scrapling-implementer`: Scrapling scraping library usage (fetching, parsing, spiders)
- `crawlee-page-analyst`: Analyze a source page that changed (DOM/URL redesign) with Crawlee before changing `apps/scrapper`, producing selector-level requirements
- `view-backend-logs`: How to view backend logs using docker-compose
- `version-bumper`: Bump the version of any apps/* module following semver
- `dependabot-agent`: Process open GitHub Dependabot PRs in a throwaway sibling clone (`../ai_job_search-dependabot-<pr>`)
- `gh-actions-debug`: Debug GitHub Actions / Dependabot run failures with the gh CLI

## CodeGraph (code intelligence)

For codebase questions, use CodeGraph before the first grep, search or source-file read (and put this rule in every subagent prompt that explores code): `codegraph_explore` / `codegraph_node` MCP tools when available, otherwise `codegraph explore "<question>"` / `codegraph node <symbol>`; `callers`/`callees`/`impact`/`affected` for relationships. Read raw files only for lines CodeGraph or an earlier read already located.

Tool docs, index lifecycle and the `.codegraph/` rules: [READMEs/AGENTIC_SDLC.md](../READMEs/AGENTIC_SDLC.md#codegraph-code-intelligence); full command list: `.claude/skills/codegraph/SKILL.md`.
