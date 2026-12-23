# aiEnrichSkill

Decoupled skill enrichment module supporting **Ollama**, **HuggingFace** and free-tier cloud providers.

Extracted from `aiEnrich` — provides AI-based enrichment of `job_skills` table (description, category and learning-path links).

## Backends

| Backend | Env Value | Requirements |
|---------|-----------|-------------|
| Ollama (default) | `ollama` | Ollama server running (URL configured in `.env`; see [Ollama Backend](#ollama-backend)) |
| HuggingFace | `huggingface` | Local transformers, GPU recommended |
| Cloud | `openrouter`, `gemini`, `groq`, `cerebras`, `hf-inference` | API key in `.env.secrets`; see [LLM providers](../../READMEs/LLM_PROVIDERS.md) |

The backend can be switched live in the web **Settings → LLM Providers** page; the worker picks up the change on its next cycle and re-resolves Ollama when switching back to it. Both the interactive pass and the idle learning-path backfill use the selected provider; only the Ollama pass takes the shared low-priority model slot.

## Usage

### Docker (recommended)

```bash
# From the repository root; add --profile ollama when Ollama is containerized
docker-compose --profile aiEnrichSkill up -d aienrichskill
```

The worker auto-discovers its dependencies, so it runs unchanged on the host, in Docker or on another LAN machine. Workers stay
in Docker: to pin a remote Ollama set `AI_ENRICH_OLLAMA_BASE_URL=http://<ollama-ip>:11434` in `.env` (compose maps it to
`AI_ENRICHSKILL_OLLAMA_BASE_URL`), or use `auto` to scan the LAN. Chains, subnets and the Ollama-side `OLLAMA_HOST`/firewall
requirements: [Distributed execution & LAN service auto-discovery](../../READMEs/DISTRIBUTED_EXECUTION.md).

### Host runner

```bash
# From the repository root
./apps/aiEnrichSkill/run.sh    # Linux/Mac
.\apps\aiEnrichSkill\run.bat   # Windows
```

Dependencies are installed by the centralized installer (`./scripts/install.sh` / `.\scripts\install.bat`); see [Setup Guide](../../READMEs/README_INSTALL.md).

## Configuration

Set these in your `.env` or `.env.secrets`:

### General
- `AI_ENRICHSKILL_ENABLED` — Enable/disable (default: `True`)
- `AI_ENRICHSKILL_BACKEND` — Backend: `ollama` or `huggingface` (default: `ollama`)
- `AI_ENRICHSKILL_CATEGORIES` — Optional comma-separated seed categories; used only when `job_skills` has no categories yet. The worker prompts with the live, normalized vocabulary from `job_skills` and may mint a new label when none fits (no fixed taxonomy in code)
- `AI_ENRICHSKILL_DEDUP` — Check unverified skill names for duplicates/aliases with the model and merge them (default `True`)
- `AI_ENRICHSKILL_DEDUP_BATCH` — Unverified skills per duplicate pass (default `50`)
- `AI_ENRICHSKILL_REPROCESS_CATEGORIES` — Also pick up skills that already have a description, so a queued refresh regenerates their category (default: `False`)
- `AI_ENRICHSKILL_REVIEW_CATEGORIES` — Idle backfill that reviews categories of skills with an empty or generic category (default: `True`)
- `AI_ENRICHSKILL_CATEGORY_REVIEW_BATCH` — Skills per idle category-review pass (default: `1`)
- `AI_ENRICHSKILL_ENRICH_LIMIT` — Max skills per run (default: `10`)
- `AI_ENRICHSKILL_TIMEOUT` — Timeout per item in seconds (default: `90`)

### Ollama Backend
- `AI_ENRICHSKILL_OLLAMA_BASE_URL` — Ollama server URL (overrides centralized default `OLLAMA_HOST_BASE_URL` in `commonlib`). Set to `auto` to skip the fixed candidates and discover a server on the LAN
- `AI_ENRICHSKILL_OLLAMA_MODEL` — Model name (default: follows `COMMONLIB_LLM_PROFILE`; the CPU profile uses `ollama/qwen2.5:3b`, the GPU profile `ollama/qwen2.5:7b`)
- `AI_ENRICHSKILL_MAX_NEW_TOKENS` — Max output tokens (default: `2048`)
- `AI_ENRICHSKILL_NUM_CTX` — Context window sent to Ollama per request (default: sized from the prompt, capped at `32768`)
- `AI_ENRICHSKILL_REPEAT_PENALTY` — Repetition penalty for Ollama (default: `1.0`, disabled)

These Ollama knobs are shared with `aiEnrich` and are not module-scoped: the first of `AI_ENRICH_*` / `AI_ENRICHSKILL_*` that is set wins, so an `AI_ENRICH_NUM_CTX` in `.env` also applies here.

Pull the default model before running — the HuggingFace fallback for ISPs that block the Ollama registry is documented once in [Setup Guide — Ollama & required models](../../READMEs/README_INSTALL.md#6-install-ollama--required-models).

### HuggingFace Backend
- `AI_ENRICHSKILL_HF_MODEL_ID` — Model ID (default: follows `COMMONLIB_LLM_PROFILE`: `Qwen/Qwen2.5-1.5B-Instruct` on CPU, `Qwen/Qwen2.5-7B-Instruct` on GPU)
- `AI_ENRICHSKILL_HF_TEMPERATURE` — Temperature (default: `0.1`)
- `AI_ENRICHSKILL_HF_TOP_P` — Top-p (default: `0.9`)
- `AI_ENRICHSKILL_HF_REPETITION_PENALTY` — Repetition penalty (default: `1.1`)
- `AI_ENRICHSKILL_BATCH_SIZE` — Skills generated together by the HF backend (default: `auto`; set a number to override). `auto` sizes the batch from the available CPUs, memory and GPU VRAM, including Docker CPU/memory limits: 1–4 on CPU, up to 16 on GPU
- `AI_ENRICHSKILL_GPU_CLEANUP` — Clear GPU cache after batch (default: `True`)
- `AI_ENRICHSKILL_INPUT_MAX_LEN` — Max input length (default: `12000`)

### Learning paths

The model proposes links, and each candidate page is loaded and checked before persisting: only substantive pages actually about
the skill are kept, in documentation → tutorial/course → video order. Homepages, search/login/error pages, thin pages and dead
videos are dropped. Missing tiers can be filled from DuckDuckGo results (the search URL itself is never stored). If nothing
verifies, no links are stored, and existing user-curated links are never overwritten.

Learning paths are stored on `job_skills.learning_path` with each link's source (model, search, manual or legacy); older plain-string values are still read.
The column is in [scripts/mysql/ddl.sql](../../scripts/mysql/ddl.sql) and the stored shape in [commonlib/skill_learning_path.py](../commonlib/commonlib/skill/skill_learning_path.py).

- `AI_ENRICHSKILL_LEARNING_PATHS` — Enable the whole feature (default: `True`). `False` removes the prompt section and disables the idle backfill.
- `AI_ENRICHSKILL_LEARNING_PATH_MAX` — Links requested/persisted per skill (default: `3`)
- `AI_ENRICHSKILL_LEARNING_PATH_BATCH` — Skills per idle backfill pass (default: `1`)
- `AI_ENRICHSKILL_LEARNING_PATH_TIMEOUT` — HTTP fetch/search timeout for link validation, in seconds (default: `5`). The links-only generation call uses `AI_ENRICHSKILL_TIMEOUT`.
- `AI_ENRICHSKILL_LEARNING_PATH_SEARCH` — Fill missing tiers with DuckDuckGo results verified by loading each page (default: `True`)
- `AI_ENRICHSKILL_LEARNING_PATH_SEARCH_RESULTS` — Search results inspected per missing tier (default: `10`)
- `AI_ENRICHSKILL_LEARNING_PATH_MAX_FAILURES` — Consecutive failures before the idle pass backs off (default: `3`)
- `AI_ENRICHSKILL_LEARNING_PATH_RETRY_SECONDS` — Backoff after a worker failure and how long a skill with no verifiable links is skipped before it is tried again (default: `900`, 15 minutes)
- `AI_ENRICHSKILL_LEARNING_DOMAINS` — Comma-separated preferred domains that rank ahead of other verified pages (defaults to a
  built-in documentation/course/video list). A URL outside this list is still accepted when its loaded content is verified as
  being about the skill.

## Architecture

There are two enrichment passes: an interactive one triggered by a new skill, *Auto-fill with AI* or the eye on a job skill badge
(sets the `enrich_requested` flag), which produces description, category and links, and a low-priority idle backfill for already-enriched skills with no learning paths. Idle cycles also resolve duplicate names. A skill with `enrich_requested = 1` starts before auto-pending skills, interrupts the running batch, runs one skill at a time (newest request first) and makes idle passes yield. The backfill uses the
selected provider; with Ollama it runs only while the shared model slot is free so real work preempts it. It writes legitimate
worker output to `job_skills`, so the container needs outbound HTTPS.

In containers the wait between idle cycles is silent and `docker-compose logs` shows one record per cycle; interactive terminals
keep the countdown. An unreachable Ollama is waited for instead of exiting (`AI_ENRICHSKILL_MAX_OLLAMA_FAILURES` controls when
the wait is announced). A skill Ollama answers for but cannot describe within `AI_ENRICHSKILL_TIMEOUT` is marked enriched with
an empty description; re-queue it with `UPDATE job_skills SET ai_enriched = 0 WHERE name = '<skill>'`.

### Inferred and duplicate skills

`aiEnrich` registers every technology it infers from a job offer in `job_skills` when the row does not exist yet, as an unverified skill (`verified = 0`). Unverified skills are never auto-enriched or auto-marked as `ai_enriched`; they are verified first by the low-priority duplicate pass: all existing skill names and the pending names are offered to the model, which groups names that refer to the same technology. The alias row is merged into the canonical one, and matching tokens in `jobs` and `job_snapshots` are renamed. Reviewed skills are marked `verified = 1`, and only then does the auto-enrichment pass pick them up (`verified = 1` and `ai_enriched = 0`). The UI can still request any skill (`enrich_requested = 1`) when the user clicks the eye on a job skill badge or *Auto-fill with AI*; that request is processed regardless of verification. Name matching is case-insensitive. No skill aliases are hardcoded, so the mechanism works for any job business field.

### Refreshing existing categories

Categories are normalized when read by `/statistics` and when written by the worker, so old spelling variants collapse without a
reprocess. The idle worker also reviews skills whose category is empty or generic, using the skill description and a bounded job
context, and stores one to four short labels. In the Skills Manager edit modal, *Suggest category* forces the same review for one
skill through `POST /api/skills/{name}/review-category`.

To regenerate descriptions, categories and learning paths with the main prompt, enable `AI_ENRICHSKILL_REPROCESS_CATEGORIES=True`
and re-queue the skills (`UPDATE job_skills SET ai_enriched = 0 WHERE category IS NOT NULL`). This is a write to the live `jobs`
table and needs explicit approval.

## Dependencies

- `commonlib` (shared library)
- `requests` (Ollama HTTP client)
- `transformers`, `torch`, `accelerate` (HuggingFace backend)
