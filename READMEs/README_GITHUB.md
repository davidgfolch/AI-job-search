# GitHub Automation (CI, Dependabot & Auto-merge)

All GitHub-side automation of the monorepo: the CI pipeline, Dependabot version updates, and automatic merging of dependency PRs.

## CI / GitHub Actions Pipeline

The CI workflow (`.github/workflows/ci.yml`) only tests the modules affected by a change, instead of always running the full matrix.

### How it works

1. A `changes` job uses [`dorny/paths-filter`](https://github.com/dorny/paths-filter) to detect which `apps/*` modules were modified in the push/PR.
2. It builds a dynamic test matrix containing exactly those modules, so unchanged apps are never executed.
3. The `test` job runs the matrix (`npm test`, `uv run pytest`, or `poetry run pytest` depending on the module) and uploads a coverage badge artifact per module.
4. The `e2e` job runs Playwright when `apps/e2e` or `apps/web` changed, and uploads its monocart coverage summary.
5. A `frontend-coverage` job enforces the frontend floor on the **union** of web unit + e2e coverage with `scripts/coverage/frontend-coverage-gate.mjs --min 90`, and publishes the union as the `apps/e2e` badge. It re-runs the web unit suite itself, so the gate does not depend on `apps/web` happening to be in the changed-module matrix.
6. The scrapper floor is enforced inside the matrix by `scripts/coverage/scrapper_coverage_gate.py --min 90`: it drops test files from the denominator and **fails the job** when production statements or lines fall below 90%. The other modules only emit a warning annotation when their `coverage report` is below the floor.
7. The `static-analysis` job runs Ruff over `apps/` and `scripts/`, ESLint + `tsc -b` over `apps/web`, and ESLint over `apps/e2e`. It always runs, regardless of the change detection, because it is a required gate.
8. `ci-gate` fails if any of `changes`, `test`, `e2e`, `frontend-coverage` or `static-analysis` failed.
9. On `master`/`staging`, an `update-badges` job downloads the artifacts and commits any changed coverage badges to a dedicated `badges` branch (not the protected `master`), which the README badge images load from.

### Static analysis gate

The `static-analysis` job is a **required check** on both `master` and `staging`.
It runs the same entry point developers use locally (`./scripts/lint.sh`), so a
local run and the CI run never diverge:

| Step | Command | Fails on |
|------|---------|----------|
| Python lint (ruff) | `./scripts/lint.sh python` | `E9`, `F401`, `F841`, `F811`, `ARG` and the whole flake8-bugbear set (`B`) |
| Web lint and typecheck | `./scripts/lint.sh web` | any ESLint **error** or any `tsc` type error |
| E2E lint | `./scripts/lint.sh e2e` | any ESLint **error** |

ESLint warnings are reported in the job log but do not break the build. The
Ruff rules, the `_name` convention for intentionally unused arguments and the
ESLint rule policy are documented in
[README_DEVELOPMENT.md#static-analysis](README_DEVELOPMENT.md#static-analysis).

### Coverage gates

- The floor is **90% on statements and lines**; functions and branches are reported only.
- `coverage-badges` is always called with an explicit `--source`, because `coverage-badges-cli@2.x` does not read `.coveragebadgesrc`.
- The frontend gate fails on *denominator drift*: if the vitest and monocart runs did not measure the same set of production files, the union would silently shrink.

### Change detection rules

- **Per-module**: a change under `apps/<name>/**` triggers tests only for that module.
- **Dependency propagation**: a change to `apps/commonlib` also triggers all modules that depend on it (everything except `apps/web`, which only talks to the backend via REST).
- **Infrastructure**: changes to `.github/**`, `docker-compose.yml`, `pyproject.toml`, `poetry.lock`, or `uv.lock` run the full matrix as a safety net.
- **Excluded**: changes under `scripts/` (not used by the pipeline) trigger nothing.
- If no relevant files changed, the matrix is empty and the `test` job is skipped entirely.

## Dependabot

The configuration lives in `.github/dependabot.yml`.

### Ecosystems & cadency

- **`npm`** — `apps/web`, `apps/e2e` (daily).
- **`pip`** — all Python apps (daily): `commonlib`, `scrapper`, `backend`, `aiEnrich`, `aiEnrichSkill`, `aiCvMatcher`, `aiFormFiller`, `cron`.
- **`github-actions`** — the repository root (weekly), so the CI workflows themselves stay up to date.
- Every Dependabot PR is labeled `dependencies` and each update is capped at 5 open PRs.
- **All PRs target the `staging` branch** via `target-branch: "staging"` on every update entry. Nothing from Dependabot is ever merged straight into `master`.

### Grouping strategy

Non-breaking updates are grouped per app into a single PR via a `minor-patch` group (`update-types: [minor, patch]`), so instead of one PR per dependency there is roughly one per app per day. Major version bumps stay in separate PRs for review. All GitHub Actions updates group into one weekly PR.

> **Note:** YAML anchors/aliases are **not supported** by Dependabot (`dependabot-core#1582`), so the `groups` block is intentionally repeated on each update entry.

### Adding a new app

Add an `updates` entry for the app's package manager (`npm` or `pip`). For `pip` apps, keep the `ignore` rule for the local `commonlib` dependency so Dependabot never tries to bump it to a registry version. Include the same `groups.minor-patch` block as the other entries.

## Auto-merge (staging gate)

Merging into `master` is protected by a **staging gate**. Dependency updates flow:

```
dependabot PR ──auto-merge──▶ staging ──persistent PR + auto-merge──▶ master
```

The `.github/workflows/dependabot-auto-merge.yml` workflow enables GitHub's native auto-merge for every PR labeled `dependencies` **against `staging`**.

### Behavior

- It runs when a Dependabot PR is opened, labeled, updated, reopened, or marked ready for review against `staging`.
- It uses `pull_request_target` (not `pull_request`): workflows triggered by Dependabot get a read-only token and no repository secrets, so the previous `pull_request` version could never enable auto-merge. `pull_request_target` runs in the base repository context with a write-capable `github.token`; nothing from the PR is checked out, and the token is only used for the merge call.
- Since 2 December 2026 GitHub blocks `pull_request_target` by default in public repositories, so the repository has an Actions policy (`Allow pull_request_target for Dependabot auto-merge`) that allows the event **only** for `.github/workflows/dependabot-auto-merge.yml`. Without it every run ends as `startup_failure` with zero jobs.
- It only acts on **grouped** minor/patch PRs (branch names contain the group identifiers `minor-patch` or `github-actions`).
- It enables auto-merge with **squash** merging.
- GitHub only performs the merge once **all required checks pass** (green CI).
- A semver-major guard scans the PR body for `version-update:semver-major` and **skips** auto-merge for those PRs, so a major that slips into a grouped PR still needs a human/agent.
- **A PR that fails CI simply never merges** — it stays open for the agent (the `dependabot-agent` skill in `.claude/skills/`, see [AGENTIC_SDLC.md](AGENTIC_SDLC.md)) to fix locally and push, or for a human to handle.
- **Major version bumps never auto-merge.** They are raised as separate, ungrouped PRs (branch contains the dependency name) and stay open for manual review and merge.

### Promotion to master

- `staging` is **only** the Dependabot gate. Every non-Dependabot change (features, fixes, docs) is committed and pushed to `master` directly; `staging` is brought up to date from `master` at the start of the next Dependabot session.
- A **persistent `staging → master` PR** is kept open with native auto-merge using a **merge commit** (never squash). GitHub re-evaluates it on every push to `staging`, so each validated batch is promoted once the **full** CI matrix + e2e is green. The merge commit keeps `staging` an ancestor of `master`; because `staging` forbids force-pushes, a squash would leave it permanently diverged instead of fast-forwardable.
- While an open PR targets `staging`, the promotion PR's `ci-gate` waits (via the `staging-pr-gate` job) for that PR to go green before allowing promotion, so a batch never promotes ahead of an in-flight update.
- The `dependabot-agent` session syncs `master` into `staging` before processing PRs, and promotes `staging` back into `master` when the batch is green. A regression leaves the promotion PR open — `master` stays clean and deployable.
- If the promotion PR reports `DIRTY`, merge `origin/master` into `staging` and push; the PR is re-evaluated.
- Dependabot content reaches `master` only through this PR's merge. Coverage badges are pushed to the dedicated `badges` branch by `update-badges`, so `master`'s required status checks (`ci-gate`) are never violated.

### Sandbox verification (mandatory dependabot-agent gate)

Before a Dependabot PR is merged, the agent **builds and runs** every affected compose service in an isolated sandbox and verifies the logs are error-free. The sandbox is powered by `scripts/test-sandbox.*` + `docker-compose.test.override.yml` in the `dependabot-test` project:

- Containers are renamed `ai-job-search-test-*`, host ports are remapped (`mysql 13306`, `mongo 17017`, `backend 18000`, `web 15173`, `aiformfiller 18080`), data lives in `.docker-sandbox/`, and ollama/prometheus/grafana are never duplicated.
- **No autodiscovery**: every interacting URL is pinned to deterministic sandbox addresses (`web COMMONLIB_BACKEND_URL=http://backend:8000`, `COMMONLIB_DB_HOST=mysql_db`, `COMMONLIB_MONGO_URI=… mongo_db:27017`, and `host.docker.internal` for services not deployed, e.g. ollama). `COMMONLIB_DB_DISCOVERY=False` prevents commonlib from LAN-scanning for MySQL (which would otherwise find the live DB on the docker bridge).
- Modules disabled in `.env` (`AI_*`/`AI_ENRICH*` flags) are **build-only**; `aienrich`/`aienrichskill`/`scrapper` (ollama-dependent) are build-only.
- The live MySQL `jobs` DB is dumped and restored into the sandbox (schema-only init + authenticated readiness check) so data-dependent services run on real data.
- **Any sandbox error aborts the dependabot process**: a failed build, a service not healthy, or `ERROR/CRITICAL/Traceback` in the logs means the PR is not merged until the underlying cause is fixed.

### Prerequisites (one-time, repo admin)

1. **Repo Settings → General → Pull Requests**: enable **"Allow auto-merge"**. Also keep the Actions policy that allows `pull_request_target` for `dependabot-auto-merge.yml` (Settings → Actions → Policies):
   ```bash
   gh api -X POST repos/{owner}/{repo}/actions/policies -H "X-GitHub-Api-Version: 2026-03-10" --input policy.json
   ```
   with `{"name": "Allow pull_request_target for Dependabot auto-merge", "enforcement": "active", "conditions": {"workflow_path": {"include": [".github/workflows/dependabot-auto-merge.yml"], "exclude": []}}, "rules": [{"type": "restrict_action_events", "parameters": {"allowed_events": ["pull_request_target"]}}]}`.
2. Create the `staging` branch from `master`.
3. Add a **branch protection rule / Ruleset** on `master` that **requires the `CI` check**. Without a branch protection requirement the auto-merge action cannot enable auto-merge.
4. No PAT secret is needed: `dependabot-auto-merge.yml` uses the built-in `github.token`. Merges performed by that token **do not trigger downstream `push` workflows** (GitHub's recursion guard); the persistent promotion PR is merged locally by the `dependabot-agent` session, so its push does trigger CI on `master`.
5. Create the persistent `staging → master` PR and enable auto-merge on it (any account with write access, e.g. the agent's `gh` login, since the token above is scoped to the auto-merge workflow):
   ```bash
   gh pr create --base master --head staging --title "chore: promote staging to master" --body "Auto-merge gate: promotes staging to master when the full CI matrix + e2e are green."
   gh pr merge <number> --auto --merge
   ```

### Notes & caveats

- If Dependabot fails to group an update (rare grouping edge cases), it falls back to an ungrouped PR, which will **not** auto-merge — conservative by design.
- A `commonlib` bump runs the full Python test matrix (all dependents), so those PRs take longer to reach green but still auto-merge when they pass.
- The CI `test` job runs `poetry lock` for `commonlib`/`scrapper`; if you see lockfile churn on Dependabot branches, that regeneration is the cause. The dependabot-agent skill commits this churn back to the PR branch.
- **Agent integration**: the `dependabot-agent` skill (`.claude/skills/dependabot-agent/SKILL.md`, see [AGENTIC_SDLC.md](AGENTIC_SDLC.md)) processes open dependabot PRs locally — it runs the TDD pipeline for the affected module, sandbox-builds **and runs** the affected docker-compose services, checks logs for errors, fixes failures, and pushes so auto-merge can proceed. Run it on demand with opencode.
