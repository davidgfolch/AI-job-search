# Setup Guide

## System Requirements

- **Python**: 3.11 or newer is required by every module (`scrapper` needs at least 3.11.5); see each `apps/*/pyproject.toml` for the exact ranges. The containers run 3.11 (`backend`) and 3.12 (the AI workers, `cron` and `aiFormFiller`).
- **Node.js**: 22.12 or newer for the `apps/web` test suite; CI and the web image use Node 24.
- **Docker**: For running services in containers.
- **Ruff**: Optional locally, required by CI. Installed once for the whole repo by `scripts/install.*` (manual command in step 7.3).
- **pre-commit**: Optional locally. Installs the commit hooks that run the same ruff and ESLint rules (step 7.4).

`scripts/install.sh` (Linux) / `scripts/install.bat` (Windows) automate the app dependencies, the shared host tools (Crawlee, Ruff, CodeGraph) and the default Ollama model pull. They need Python, Poetry, uv and npm on `PATH`, so install those first (steps 1–4) and run the script from a **new** terminal. The steps below remain the manual path for the pieces you prefer to do yourself.

## Package Managers

This project uses different package managers for different components:

- **Poetry**: Used by `apps/scrapper`, `apps/commonlib`.
- **uv**: Used by `apps/backend`, `apps/aiEnrich`, `apps/aiEnrichSkill`, `apps/aiCvMatcher`, `apps/cron`, and `apps/aiFormFiller`.
- **npm**: Used by `apps/web` and `apps/e2e`.

## Installation Steps

> **VS Code**: open `.vscode/AI-job-search.code-workspace` after installation. The workspace picks each app's `.venv`; the root `pyproject.toml` (not required to run or deploy) supplies the shared environment, the linting tools and the cross-module imports such as `commonlib`.

### 1. Install Python 3.11

Install **3.11** (patch 5 or newer): it is the lowest version accepted by every module (see System Requirements).

**Windows 11:**

```powershell
winget install Python.Python.3.11
# or download the installer from https://www.python.org/downloads/ and tick
# "Add python.exe to PATH" during setup
```

**Linux (Debian/Ubuntu):**

Ubuntu 22.04's apt `python3.11` is `3.11.0~rc1`, too old for `scrapper`
(`apps/scrapper/run.sh` fails with `Current Python version (3.11.0) is not allowed by the project (>=3.11.5,<3.14)`).
Skip the apt package: uv (step 3) installs a supported interpreter for the project.

Verify in a **new** terminal (Linux's system `python3` can stay at 3.10):

```bash
python --version    # Windows
python3 --version   # Linux
```

### 2. Install Poetry (Python)

Poetry is used by `apps/scrapper` and `apps/commonlib`.

```bash
# Windows (PowerShell)
(Invoke-WebRequest -Uri https://install.python-poetry.org -UseBasicParsing).Content | python -

# Linux/Mac
curl -sSL https://install.python-poetry.org | python3 -
```

### 3. Install uv (Python)

Required for `apps/backend`, `apps/aiEnrich`, `apps/aiEnrichSkill`, `apps/aiCvMatcher`, `apps/cron` and `apps/aiFormFiller`.

```bash
# Windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On Ubuntu 22.04, add a supported interpreter for the Poetry modules (skipped elsewhere):

```bash
uv python install 3.11 --default
# one-off, only if Poetry already picked the old interpreter; resolve from the repo root:
PY="$(uv python find 3.11)"
(cd apps/scrapper && poetry env use "$PY")
```

### 4. Install Node.js & npm

Download and install from [nodejs.org](https://nodejs.org/). Use 22.12 or newer (Node 24 recommended) — the web test suite needs it.

### 5. Install GitHub CLI (recommended)

Required by the agent tooling to process Dependabot PRs (see the `dependabot-agent` skill in `.claude/skills/`, [AGENTIC_SDLC.md](AGENTIC_SDLC.md), and [README_GITHUB.md](README_GITHUB.md)).

```bash
# Windows
winget install GitHub.cli

# Linux/Mac
curl -fsSL https://cli.github.com/packages/install.sh | sh  # or use your distro's package manager
```

Then authenticate:

```bash
gh auth login
```

Verify with `gh auth status`.

### 6. Install Ollama & required models

> **Note**: If you are using Docker, you do not need to install Ollama manually — add the `ollama` profile to run it containerized: `docker-compose --profile ollama up -d` (see [DOCKER_DEV.md](DOCKER_DEV.md)). If Ollama is already installed on your host, skip that: the AI modules auto-detect it and the `ollama` container is opt-in.

> **No-Ollama alternative**: both enrichment workers can use a free-tier cloud provider instead of Ollama (`AI_ENRICH_LLM_BACKEND` / `AI_ENRICHSKILL_BACKEND` in `.env`); keys go in `.env.secrets` and the available providers are listed in [LLM_PROVIDERS.md](LLM_PROVIDERS.md). Ollama remains the default and is still needed by `aiFormFiller` when its provider is `local`.

Download and install from [ollama.com/download](https://ollama.com/download).

Run the following command to pull the models used by the AI modules:

The model follows `COMMONLIB_LLM_PROFILE` (see [LLM_PROVIDERS.md](LLM_PROVIDERS.md#model-selection)): `auto` detects the accelerator, `cpu` uses the small model and `gpu` the larger variant of the same family. An explicit `AI_ENRICH_OLLAMA_MODEL` / `AI_ENRICHSKILL_OLLAMA_MODEL` always wins. `scripts/install.sh` / `scripts/install.bat` pull whichever model that resolves to, so these are only the manual equivalents:

```bash
# CPU profile (the auto default on a machine without an accelerator)
ollama pull qwen2.5:3b

# GPU profile (COMMONLIB_LLM_PROFILE=gpu)
ollama pull qwen2.5:7b

# Optional alternatives (recommended in apps/aiEnrich/README.md)
ollama pull phi3.5:3b
ollama pull llama3.2:1b
```

If you are running the Dockerized Ollama server (`docker-compose up -d ollama`), pull the models through the container instead:

```bash
docker exec ai-job-search-ollama ollama pull qwen2.5:3b   # or qwen2.5:7b for the gpu profile
```

### 6.1 ISP blocking the Ollama registry (e.g. Movistar)

Some ISPs (e.g. Movistar) block or time out the model download host `r2.cloudflarestorage.com` (Cloudflare R2), so `ollama pull` hangs and fails with `dial tcp ...:443: i/o timeout`. Pull the same models from HuggingFace instead and alias them to the expected names:

```bash
# qwen2.5:3b (cpu profile) — use Qwen2.5-7B-Instruct-GGUF:q4_k_m / qwen2.5:7b for the gpu profile
ollama pull hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:q4_k_m
ollama cp hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:q4_k_m qwen2.5:3b
ollama rm hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:q4_k_m   # alias shares the same files; keep the list clean

```

The `ollama rm` removes the temporary HuggingFace tag (it shares the same blobs, so no space is freed/lost).

For the Dockerized server, prefix each command with `docker exec ai-job-search-ollama ollama`.

The helper install script picks this path automatically when `r2.cloudflarestorage.com` is unreachable; set `OLLAMA_PULL_SOURCE=hf` to force it.

### 7. Install Crawlee (source-page analysis)

`scripts/install.sh` / `scripts/install.bat` install Crawlee, CodeGraph and Ruff; the commands in sections 7, 7.2, 7.3 and 7.4 are the manual equivalents (7.1 installs Chrome, a separate host prerequisite).

Required by the `crawlee-page-analyst` agent skill to analyze a source page after a site/DOM redesign and produce scrapper-change requirements before selectors are edited (see [AGENTIC_SDLC.md](AGENTIC_SDLC.md)).

```bash
uv tool install "crawlee[all]"
```

> If you use `PlaywrightCrawler` and the browser binaries are missing, run `playwright install chromium` once.

### 7.1 Install Google Chrome & system libraries (scrapper)

The scrapper runs natively on the host — it is **not** a Docker service. Launch it with
`apps/scrapper/run.sh` (Linux/Mac) or `apps/scrapper/run.bat` (Windows), which run
`python -m scrapper.main` through Poetry. It therefore needs Google Chrome on the host;
ChromeDriver itself is downloaded automatically by `undetected-chromedriver`.

**Windows:** install Google Chrome from https://www.google.com/chrome/.

**Linux (Debian/Ubuntu):** install Chrome and the libraries it needs to run headless:

```bash
wget -q -O /tmp/google-chrome-key.pub https://dl-ssl.google.com/linux/linux_signing_key.pub
sudo gpg --dearmor -o /usr/share/keyrings/google-chrome-keyring.gpg /tmp/google-chrome-key.pub
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome-keyring.gpg] http://dl.google.com/linux/chrome/deb/ stable main" | sudo tee /etc/apt/sources.list.d/google-chrome.list
sudo apt-get update
sudo apt-get install -y google-chrome-stable \
    gcc wget gnupg unzip curl ca-certificates \
    fonts-liberation libasound2 libatk-bridge2.0-0 libatk1.0-0 libatspi2.0-0 \
    libcups2 libdbus-1-3 libdrm2 libgbm1 libgtk-3-0 libnspr4 libnss3 \
    libwayland-client0 libxcomposite1 libxdamage1 libxfixes3 libxkbcommon0 \
    libxrandr2 xdg-utils
```

### 7.2 Install CodeGraph (default code intelligence)

[CodeGraph](https://github.com/colbymchenry/codegraph) is installed by its official installer, then wired into the detected agents with a local index:

```bash
# Linux/Mac
curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh

# Windows (PowerShell)
powershell -Command "irm https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1 | iex"

# Then wire it into the detected agents and build this project's index
codegraph install --yes --init
```

CodeGraph is the default way to explore the codebase, for humans and agents alike: prefer `codegraph explore "<question>"` / `codegraph node <symbol>` over grepping or reading whole files. See [AGENTIC_SDLC.md](AGENTIC_SDLC.md#codegraph-code-intelligence) for the workflow and `.claude/skills/codegraph/SKILL.md` for the command reference.

### 7.3 Install Ruff (Python static analysis)

[Ruff](https://docs.astral.sh/ruff/) is the Python linter used by the `static-analysis`
CI gate. It is a single zero-dependency binary installed **once for the whole repo** —
no app needs it in its own virtual environment:

```bash
uv tool install ruff
```

`scripts/lint.sh` falls back to `uvx ruff` when the binary is not on `PATH`, so the gate
runs either way. Verify the install and run the gate:

```bash
ruff --version
./scripts/lint.sh python
```

The configuration lives in the root [`ruff.toml`](../ruff.toml) and covers every
Python app. See
[README_DEVELOPMENT.md#static-analysis](README_DEVELOPMENT.md#static-analysis) for
the rules in force.

### 7.4 Install pre-commit (optional, local commit hooks)

[pre-commit](https://pre-commit.com/) runs the same ruff and ESLint rules on the
changed files before each commit, so a finding is caught locally instead of in
the pipeline:

```bash
pip install pre-commit
pre-commit install
```

This host tool is not covered by `scripts/install.*`; the install is a one-off per machine. Optional: the `static-analysis` CI gate enforces the same rules either way. Details,
including the workspace-install prerequisite (`./scripts/install.sh` / `.\scripts\install.bat`) of the `apps/web` and `apps/e2e` ESLint hooks:
[README_DEVELOPMENT.md#pre-commit-hooks](README_DEVELOPMENT.md#pre-commit-hooks).

### 8. Install Project Dependencies

You can use the helper script in the project root:

```bash
./scripts/install.sh # or .\scripts\install.bat
```

> **Note**: If you run the web app via Docker, its image auto-detects changed `package-lock.json` and reinstalls `node_modules` on start (see `apps/web/docker-entrypoint.sh`), so `docker-compose up -d --build web` after a dependency change is enough. See [DOCKER_DEV.md](DOCKER_DEV.md).

> **Note**: Sibling development clones created by `scripts/dev.sh` / `scripts/dev.bat` do not need a separate install — they inherit `node_modules` and a CodeGraph snapshot from the caller and rebuild the Python envs offline in place. See [Parallel Development](../AGENTS.md#parallel-development-sibling-clones).

### 8.1 Uninstall Project Dependencies

`scripts/uninstall.bat` (Windows) / `scripts/uninstall.sh` (Linux) remove what the
install script created — virtual environments, `node_modules`, caches and ignored
lock files — through an interactive menu, and never touch `git`-tracked files,
`.env` / `.env.secrets` or the `data/` folders.

```bash
./scripts/uninstall.sh # or .\scripts\uninstall.bat
```

Ollama models are **not** removed: they live inside the Ollama server, not the project.

## Configuration

1. Copy the secrets template:
   ```bash
   cp scripts/.env.secrets.example .env.secrets
   ```
2. Create a machine-local override file if needed:
   ```bash
   touch .env.local
   ```
   `scripts/install.*` and `scripts/dev.*` create it automatically when missing.
3. Edit `.env` for shared defaults, `.env.local` for machine-local overrides, and `.env.secrets` for credentials. The Settings UI writes non-secret overrides to `.env.local` and secret keys to `.env.secrets`; process-injected values (Docker Compose `environment:`, shell exports) still take precedence.

> **Service discovery:** MySQL, MongoDB and Ollama are resolved at runtime, so the same `.env` works in Docker, on the host or against another LAN machine; no host needs to be pinned in `docker-compose.yml`. See [Distributed execution & LAN service auto-discovery](DISTRIBUTED_EXECUTION.md) and [apps/commonlib/README.md](../apps/commonlib/README.md#service-discovery-mysql--mongodb--ollama).

## Database Setup

After starting the MySQL container (via docker-compose or script), verify the database is initialized.
If needed, manually import schema:

```bash
docker exec -i ai-job-search-mysql mysql -uroot -prootPass jobs < scripts/mysql/ddl.sql
```

## Database Backup & Restore

You can use the provided scripts in `scripts/mysql` to backup and restore the database. These scripts handle common issues like GTID warnings and secure password usage.

### Backup

```bash
# Bash
./scripts/mysql/backup.sh
```

```powershell
# Windows (CMD/PowerShell)
.\scripts\mysql\backup.bat
```

This will create a timestamped SQL file in `scripts/mysql/backups`.

### Restore

```bash
# Bash
./scripts/mysql/restore.sh scripts/mysql/backups/YYYYMMDD_HHMM_backup.sql
```

```powershell
# Windows (CMD/PowerShell)
.\scripts/mysql/restore.bat scripts/mysql/backups/YYYYMMDD_HHMM_backup.sql
```

> **Note**: The scripts automatically handle the MySQL password securely and suppress common warnings (GTID, etc).

## Related Documentation

- **Development Guide**: [README_DEVELOPMENT.md](README_DEVELOPMENT.md)
- **Docker Development**: [DOCKER_DEV.md](DOCKER_DEV.md)
- **Contribution Guide**: [README_CONTRIBUTE.md](README_CONTRIBUTE.md)
