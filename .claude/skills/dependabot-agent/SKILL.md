---
name: dependabot-agent
description: Run only in a Dependabot session on `staging` (every other change belongs on `master`). Sync master into staging first inside a dedicated session clone, process open GitHub Dependabot PRs inside a throwaway sibling clone (../ai_job_search-dependabot-<pr>, created with scripts/dev.sh dep) and promote staging to master from the session clone, so the main workspace is never touched: check the library changelog for breaking changes, make required changes and build, run all tests, sandbox-build AND run the affected docker-compose services, verify the logs are error-free, confirm the GitHub pipeline completes, then merge and delete the clone, and promote staging to master when everything is green. Any sandbox error aborts the process. Requires the GitHub CLI (gh).
---

# Dependabot Agent Instructions

This skill automates the handling of Dependabot PRs in this monorepo. Every PR is handled in its own throwaway sibling clone (`../ai_job_search-dependabot-<pr>`) created with the shared dev workflow (`scripts/dev.sh`, or `scripts/dev.bat` on Windows) — the same per-feature clone flow `../rag-systems` uses with `scripts/dev.*` (`new` → work → `merge` → delete the clone). The main workspace is **never touched at all — not even by a branch move**: the `staging` sync (step 0) and the `staging → master` promotion (step 8) run in a dedicated session clone (`../ai_job_search-dependabot-session`) next to it. Dependabot opens PRs against the `staging` branch (see `.github/dependabot.yml`), grouping minor/patch updates per ecosystem. A workflow (`.github/workflows/dependabot-auto-merge.yml`) enables squash auto-merge for grouped `minor-patch`/`github-actions` PRs once `ci-gate` is green; it runs on `pull_request_target` because Dependabot-triggered `pull_request` runs get a read-only token and no secrets. Verify the merge actually happened instead of assuming it: this agent does the changelog sanity check, runs the module tests locally, builds the affected docker-compose services, verifies the logs, fixes failures, pushes to the PR branch, and merges explicitly when auto-merge did not fire.

`staging` is **only** for this session. Features, fixes, docs and any other non-Dependabot work are done on `master` (see `.claude/rules/branch-workflow.md`). Each session syncs `master` into `staging` at the start (step 0) and promotes `staging` back into `master` at the end when everything is green (step 8) — **both inside sibling clones, never in the main workspace**.

## Prerequisites

- GitHub CLI installed and authenticated: `gh auth status`.
- Local env ready: `docker-compose up -d` (MySQL) and `.env.secrets` present in the main workspace (copy `scripts/.env.secrets.example` if missing — **never commit it**). The main workspace is only the source those gitignored files are copied from; its branches are never changed.
- The main workspace's git state is irrelevant and must be left exactly as found: **no `git checkout`, `pull`, `merge`, `commit` or `push` there**, not even the `staging` sync. Step 0 and step 8 run in the session clone.
- Only one sandbox at a time: `scripts/test-sandbox.*` always uses the fixed compose project `dependabot-test` with remapped ports, so never run two sandboxes at once.

## Isolated workspace (sibling clones)

Every clone is a sibling of the project root, always prefixed `ai_job_search-`:

```
<parent>/ai_job_search                       # main workspace — never touched, not even a branch move
<parent>/ai_job_search-dependabot-session    # session clone: staging sync (step 0) + promotion (step 8)
<parent>/ai_job_search-dependabot-276        # clone for PR #276
```

```bash
# Session clone for the staging sync and the promotion. Run from the main workspace or any
# workspace copy: it only creates the sibling clone (branch feat/dependabot-session from master),
# copies gitignored runtime state (.env.secrets, lockfiles, node_modules, CodeGraph snapshot)
# and rebuilds Python envs offline. The main workspace is not modified.
./scripts/dev.sh new dependabot-session
cd "$(dirname "$(git rev-parse --show-toplevel)")/ai_job_search-dependabot-session"

# Per-PR clone: creates ../ai_job_search-dependabot-<n>, runs `gh pr checkout <n>`
# (branch + upstream tracking), copies the same runtime state and then refreshes npm deps
# and CodeGraph for the PR's manifest changes. It can be launched from any clone; it never
# edits the caller's working tree.
./scripts/dev.sh dep <n>
cd "$(dirname "$(git rev-parse --show-toplevel)")/ai_job_search-dependabot-<n>"

# Windows
.\scripts\dev.bat new dependabot-session
.\scripts\dev.bat dep <n>
```

- Every command of the pipeline (sync, promotion, tests, sandbox, commit, push) runs **with a clone as working directory**; `scripts/test.sh`, `scripts/test-sandbox.sh` and `scripts/dev.sh` resolve their repo, `.env` and `.docker-sandbox/` from their own location, so they operate on that clone.
- Nothing is ever committed or checked out from the main workspace, and `.env.secrets` is never staged (it is gitignored in the clones too).
- `./scripts/dev.sh list` shows the sibling clones; `./scripts/dev.sh status` prints branch, dirty state and ahead/behind.
- The session clone is deleted last, with `./scripts/dev.sh cleanup dependabot-session`.

## Workflow

### 0. Sync `staging` from `master` — always, before any other action, inside the session clone

Dependabot PRs branch off `staging`, so a `staging` that is behind `master` makes every PR (and its CI) run against a stale base and dirties the `staging → master` promotion PR. Run this once per batch, from the **session clone** (never from the main workspace):

```bash
cd "$(dirname "$(git rev-parse --show-toplevel)")/ai_job_search-dependabot-session"
./scripts/dev.sh sync        # Windows: .\scripts\dev.bat sync
```

- `sync` fetches, checks out `staging`, pulls it, fast-forwards it to `master`, and pushes only when it actually advanced. It moves the session clone's branch, never the main workspace's.
- `staging` ahead of `master` is the normal pending-promotion state: if it contains only commits that are already validated, the fast-forward is a no-op and nothing is pushed.
- If the branches diverged (non-Dependabot work landed on `master`, or a promotion is mid-flight), the script stops instead of creating a merge commit. That divergence must be resolved before continuing: merge `origin/master` into `staging` and push, so the gate sits on current `master`:
  ```bash
  git checkout staging && git pull --ff-only origin staging
  git merge origin/master
  git push origin staging
  ```
  This is what un-dirties the persistent promotion PR. It only happens because a non-Dependabot change slipped onto `master` after the last batch; report it so the next session starts clean.
- Step 8 needs the session clone on `master`/`staging` anyway, so keep it until the batch is promoted and cleaned up.

### 1. List open Dependabot PRs

```bash
gh pr list --app dependabot --state open --json number,title,headRefName,baseRefName,isDraft
```

- Process PRs where `baseRefName == "staging"`.
- Any PR still targeting `master` is legacy (config was retargeted to staging). Close it with a comment; Dependabot recreates it against staging on its next run:
  ```bash
  gh pr close <n> --comment "Obsolete: now targets the staging branch (dependabot-agent)."
  ```

### 2. Process each PR (smallest PR number first)

For each open staging PR:

1. **Detect affected modules**:
   ```bash
   gh pr diff <n> --name-only
   ```
   Map paths under `apps/<name>/**` to the module name (`apps/web` → `web`, `apps/backend` → `backend`, etc.). A `commonlib` bump means all Python dependents must be tested (matches the `ci.yml` matrix logic). Only modules touched by the diff are affected; if only `.github/**` or lockfiles changed, the affected set is empty but still validate the pipeline.

2. **Determine the semver level**: read the PR body/title for the `version-update:semver-(major|minor|patch)` tag. Grouped minor/patch PRs are auto-merge eligible; semver-major and ungrouped PRs are not.

3. **Create the isolated clone and check out the PR branch**:
   ```bash
   ./scripts/dev.sh dep <n>        # Windows: .\scripts\dev.bat dep <n>
   ```
   That creates/repopulates `../ai_job_search-dependabot-<n>`, copies gitignored runtime state, refreshes deps for the PR's manifest changes and leaves the PR branch checked out with its upstream set. From here on, every command runs inside that clone.

4. **Rebase the PR onto the fresh `staging` before validating it** (step 0 moved the base, so the branch is behind):
   ```bash
   gh pr comment <n> --body "@dependabot rebase"
   # poll until the branch head moves; Dependabot force-pushes the rebased commit
   git fetch origin "<branch>" && git reset --hard "origin/<branch>"
   ```
   `git pull --ff-only` fails after the rebase force-push — always `reset --hard` the clean clone onto `origin/<branch>`. Repeat the rebase just-in-time whenever an earlier merge has moved `staging` again (notably the PRs that touch the same manifest, e.g. several `apps/scrapper/pyproject.toml` pulls).

Dependabot stops reacting to the command once its rebase rate limit is hit (a batch of PRs exhausts it: no 👀 reaction and no force-push within ~5 minutes). Fall back to merging the current base into the branch and pushing it, which is not a history rewrite and still gives a fresh CI run on the current base:

```bash
git merge origin/staging -m "chore: merge staging into the dependabot branch"
git push
```

### 3. Changelog / breaking-change gate

- For **auto-merge-eligible PRs** (grouped minor/patch), trust the grouping; no changelog review is required before proceeding.
- For **semver-major or ungrouped PRs**, check the new library's release notes/changelog (e.g. `gh api repos/<owner>/<repo>/releases` or the upstream changelog) for breaking/API changes relevant to how the module uses the library.
  - If it introduces breaking changes requiring non-trivial migration:
    ```bash
    gh pr comment <n> --body "Changelog review: this release has breaking changes (<summary>). Flagging for human review before code changes."
    ```
    and leave the PR open.
  - Otherwise continue with the build/test pipeline.

### 4. Run the TDD pipeline for the module

`scripts/dev.sh dep` already synced every app's deps from the local cache (`uv sync --offline`, `poetry install`, `npm ci --prefer-offline`, with online fallback for bumped versions) when it created the clone, so no full install is needed. `scripts/test.sh` only **runs** the suites; it does not install. If a bump still leaves a lockfile stale, regenerate it exactly as `ci.yml` does, from the clone root:

```bash
# Poetry modules (commonlib, scrapper)
(cd apps/<module> && poetry lock && poetry install --no-interaction)
# uv modules (backend, aiEnrich, aiEnrichSkill, aiCvMatcher, aiFormFiller, cron)
(cd apps/<module> && uv sync)
# npm modules (web, e2e)
(cd apps/<module> && npm install)
```

That lockfile churn is expected and committed in step 6.

Then run the suite. This regenerates lockfiles/badges like CI does (`ci.yml` runs this matrix):
```bash
# Windows
.\scripts\test.bat <module>
# Linux/Mac
./scripts/test.sh <module>
# Or via the dev workflow, which delegates to the same runner in this clone:
./scripts/dev.sh test <module>
```
For a `commonlib` bump run the full Python dependent set, e.g. `./scripts/test.sh commonlib backend scrapper aiEnrich aiEnrichSkill aiCvMatcher aiFormFiller cron`.

Run it from the clone root — never from the main workspace — so the generated lockfiles/badges belong to the PR branch. If `scripts/test.sh` is not executable in the clone, invoke it as `bash scripts/test.sh …`.

### 5. Sandbox build+run the affected docker-compose services and check logs — MANDATORY GATE

Every PR whose diff touchs a module that runs in the compose stack **must** be built **and** run in the isolated sandbox, and the logs must be clean. The sandbox uses `docker-compose.test.override.yml` (renamed `-test` containers, ports `!override` so no host port collides with the live stack, data isolated under `.docker-sandbox/`). The scripts handle build, MySQL clone, log check, and teardown:

```bash
# From the clone root.
# Windows
.\scripts\test-sandbox.bat <service>
# Linux/Mac
./scripts/test-sandbox.sh <service>
```

The sandbox always runs under the fixed compose project `dependabot-test` with remapped ports and a clone-local `.docker-sandbox/`, so it is isolated from the live stack but **not** from a second simultaneous sandbox: make sure no other `test-sandbox.*` run is active before starting one.

- Use the affected composed service name, e.g. `backend` or `web`. The script brings up only that service plus its DB dependencies in the isolated `dependabot-test` project. The `aiEnrich*` workers except `aienrich`/`aienrichskill`, plus `aicvmatcher`, `cron`, and `aiformfiller`, are sandbox-runnable; the profile-gated ones need their profile, e.g. `.\scripts\test-sandbox.bat --profile aiEnrichSkill aienrichskill`.
- **Deterministic addresses — no autodiscovery**: the sandbox never autodiscovers IPs/ports. `docker-compose.test.override.yml` pins every interacting URL to the sandbox service names + internal ports (e.g. web `COMMONLIB_BACKEND_URL=http://backend:8000`, backend `COMMONLIB_DB_HOST=mysql_db` + `COMMONLIB_MONGO_URI=...mongo_db:27017`), and sets `COMMONLIB_DB_DISCOVERY=False` so commonlib never LAN-scans for MySQL (which would otherwise find the LIVE mysql at the docker bridge). Services NOT deployed in the sandbox point to the host (`host.docker.internal`, e.g. ollama at `:11434`). The web dev-proxy skips its probe/scan because `COMMONLIB_BACKEND_URL` is set.
- **Disabled aiEnrich modules are build-only**: the script reads the module enable flags from `.env` (`AI_ENRICH_JOB`/`AI_ENRICH_SKILL`, `AI_ENRICHSKILL_ENABLED`, `AI_CVMATCHER_ENABLED`). If every flag for the module is false, it does a **build-only** check and does not require the service to run/process.
- **MySQL data clone**: the script dumps the live `jobs` DB (`scripts/mysql/backup.*`) into `scripts/mysql/backups/`, then restores it into the sandbox mysql container. Skip with `--no-db-clone`. The sandbox mysql is initialized only from the schema SQL files (`ddl.sql`, `skills_data.sql`), never from the maintenance `backup.*`/`restore.*` scripts (they break the MySQL entrypoint on fresh boots due to CRLF) nor the scratch `mysql_queries.sql` (it has a SQL syntax error). The override uses a strict authenticated TCP healthcheck and the script waits for `SELECT 1` before restoring, so the clone never races the mysqld entrypoint restart.
- **Mongo**: the sandbox spins a fresh, empty Mongo seeded by `scripts/mongo/init.js` (full isolation) — the base full-stack Mongo is never touched.
- **Ollama/prometheus/grafana are never duplicated**: they are not defined in the override.
- **Ollama-dependent services** (`aienrich`, `aienrichskill`, `scrapper`): no longer hard-depend on the `ollama` service (it is opt-in via `--profile ollama`), but they are still validated **build-only** in the sandbox because the sandbox does not provide a reachable Ollama for them to do real work against. Do a **build-only** check (which still must succeed):
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.test.override.yml -p dependabot-test build <service>
  ```
  Then tear the build artifacts down.
- **Check for startup success and errors** in the sandbox:
  ```bash
  docker compose -p dependabot-test ps                 # sandbox services should be Up (healthy)
  docker compose -p dependabot-test logs <service> --tail=100
  ```
  The log check must show **zero ERROR/CRITICAL/Traceback lines** and no restart loops, non-zero exits, or failed healthchecks. The `test-sandbox.*` scripts perform this scan **automatically** and exit non-zero on failure, so treat a non-zero exit as an abort signal without further log reading.
- **A sandbox error ABORTS the dependabot process**: if the build fails, a service fails to start, or the logs contain errors, STOP — do not merge, do not move on to the next PR. Fix the underlying cause (the sandbox fix may itself be a required change) and re-run the sandbox until it is clean. Do not treat known build errors as "pre-existing and acceptable".
- **Skip ONLY** for a module that never runs in the compose stack (e.g. pure `apps/e2e` only).
- The wrapper tears down the sandbox (removes containers, the `mongo_data_sandbox` volume, and the `.docker-sandbox/` dir) on exit unless `--keep` is passed.

### 6. Green result

- Regenerate/commit any lockfile/badge churn the test run produced inside the clone (e.g. `poetry.lock`, `uv.lock`, `package-lock.json`):
  ```bash
  git add -A && git commit -m "chore: regenerate lockfile for <module>" && git push
  ```
  `./scripts/dev.sh commit "..."` / `./scripts/dev.sh push` are the equivalents once the clone has the dev workflow. `gh pr checkout` set the upstream, so the push updates the PR head branch; never force-push.
- **Check GitHub pipeline completion** — this is the acceptance gate. Wait for CI and confirm the final `ci-gate` job (from `ci.yml`) passes:
  ```bash
  gh pr checks <n> --watch
  ```
  Only treat the PR as green when the run is complete and `ci-gate` succeeded (and docker/log checks above passed).
- **Merge** — grouped `minor-patch`/`github-actions` PRs have squash auto-merge enabled by `dependabot-auto-merge.yml`, which merges as soon as `ci-gate` passes. Re-check the state instead of assuming it fired, and merge explicitly when it did not (semver-major and ungrouped PRs always need it):
  ```bash
  gh pr view <n> --json state --jq .state          # MERGED?
  gh pr merge <n> --squash                         # only if still OPEN and everything is green
  ```
  Merge a PR only once tests, sandbox and `ci-gate` are green.
- Post a short summary comment on the PR documenting what changed and that docker/log/pipeline checks passed.

### 7. Red result

- Read the failure output. Common causes: API/code breaking changes in a new version, a too-narrow dependency constraint, or lockfile churn.
- Fix only what is required to make the module green: bump constraints in the module's `pyproject.toml`/`package.json`, or patch code/tests for the new version.
- Re-run the module tests via the centralized script (`.\scripts\test.bat commonlib <module>` or `./scripts/test.sh commonlib <module>`), which also runs architecture checks:
  ```bash
  # Linux/Mac
  ./scripts/test.sh commonlib <module>
  # Windows
  .\scripts\test.bat commonlib <module>
  ```
- Re-run step 5 (sandbox build + logs via `scripts/test-sandbox.*`) after a code/constraint fix if the affected service is a composed one.
- Commit + push and re-verify until green.
- If the failure cannot be fixed within reasonable effort, post the diagnosis and leave the PR open:
  ```bash
  gh pr comment <n> --body "<root cause and what was tried>"
  ```

### 8. Wrap-up: delete the PR clones, then promote `staging` → `master` from the session clone

- **Delete the PR clone** once the PR is safely merged (or on an explicit request to discard it):
  ```bash
  ./scripts/dev.sh cleanup dependabot-<n>      # Windows: .\scripts\dev.bat cleanup dependabot-<n>
  ```
  `cleanup` refuses anything that is not a sibling directory named `ai_job_search-*` holding a git work tree, so it cannot remove the main workspace. If the delete fails (Windows editor/CodeGraph daemon holding files), stop the clone's CodeGraph daemon and retry once. On a red result keep the clone for inspection and report its path instead of deleting it.
- **In the session clone**, refresh `staging` to pick up the PRs' own merges (step 0 left the session clone on `staging`):
  ```bash
  cd "$(dirname "$(git rev-parse --show-toplevel)")/ai_job_search-dependabot-session"
  git checkout staging
  git pull --ff-only origin staging
  ```
- **If every PR processed in this session is green/merged**, promote the validated batch to `master` through the persistent `staging → master` PR with a **merge commit** (never squash: `staging` is protected against force-pushes, and a merge commit keeps it an ancestor of `master` so it can be fast-forwarded back afterwards):
  ```bash
  gh pr list --base master --head staging --json number,state,mergeStateStatus
  gh pr checks <n> --watch
  gh pr merge <n> --merge
  ```
  If no promotion PR is open and `staging` is ahead of `master`, create it and enable merge-commit auto-merge (with gh on PATH):
  ```bash
  gh pr create --base master --head staging --title "chore: promote staging to master" --body "Auto-generated persistent promotion PR from the staging gate. Auto-merge enabled."
  gh pr merge <new-pr-number> --auto --merge
  ```
  If the PR reports `DIRTY`, merge `origin/master` into `staging` in the session clone and push (step 0's divergence path), then let checks re-run.
- **After the promotion lands**, sync both branches **inside the session clone** so the gate is clean for the next session:
  ```bash
  git checkout master && git pull --ff-only
  git checkout staging && git merge --ff-only master
  ```
- **Then delete the session clone** (after the promotion, or when the session is abandoned):
  ```bash
  ./scripts/dev.sh cleanup dependabot-session
  ```
- **If the session ends red** (a PR could not be fixed or the sandbox/CI failed), do **not** promote: leave `staging` with the failing batch and the promotion PR open (auto-merge does not fire), keep the relevant clone for inspection, and report the failure. `master` must stay clean and deployable.
- If `staging` and `master` have identical content there is nothing to promote — that is the expected resting state between Dependabot sessions.

## Safety rules

- Never start a non-Dependabot change on `staging`: features, fixes, docs and lockfile work belong on `master`.
- Never push to `master` directly **within this session** and never force-push; the promotion PR handles `staging → master`.
- **Never run git commands that move a branch in the main workspace** (`checkout`, `pull`, `merge`, `reset`, `commit`, `push`). The staging sync and the promotion both happen in the session clone; the main workspace is only read to copy gitignored runtime state (`.env.secrets`, lockfiles, `node_modules`, CodeGraph snapshot) into a clone.
- Only ever delete sibling directories named `ai_job_search-*` that are git clones sitting next to the main workspace (that is what `./scripts/dev.sh cleanup` enforces).
- Never commit `.env.secrets` or any credentials.
- Only change code required to make the dependency update pass; preserve existing style and structure.
- If unsure whether a change is safe, leave the PR open with a comment instead of merging.

## Usage

Ask the agent to "process the open dependabot PRs" (optionally limit to a module, e.g. "process dependabot PRs for apps/web").
