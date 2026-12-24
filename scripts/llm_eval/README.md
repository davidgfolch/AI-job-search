# LLM quality harness

Measures what `aiEnrich` actually extracts, so changing a model is a diff instead of an opinion. It is an offline tool: nothing here runs in CI or in the workers.

## Run it

From the repository root:

```bash
cd scripts
uv run --project ../apps/aiEnrich python llm_eval/sample.py          # refresh the sampled offers (read-only SELECTs)
uv run --project ../apps/aiEnrich python -m llm_eval.cli status      # set size, labelled count, configured target
uv run --project ../apps/aiEnrich python -m llm_eval.cli models      # model ids the server can target
uv run --project ../apps/aiEnrich python -m llm_eval.cli run --backend ollama --model qwen2.5:3b
uv run --project ../apps/aiEnrich python -m llm_eval.cli run --backend groq --tier core --company
```

The centralized launcher wraps the same commands: `./scripts/llm-eval.sh` / `scripts\llm-eval.bat` with no argument asks which of the three tiers to run (`failure`, `core`, `extra`) and then which model, listing the tags on the reachable Ollama server with the configured worker model as the Enter default. A tier name runs it directly (extra arguments are forwarded, e.g. `core --model qwen3.5:4b`), and any other argument is forwarded to `llm_eval.cli` (`status`, `models`, `run ...`).

`models` prints one id per line; `models --out file` writes them to a file instead, which is how the launchers fill the picker without mixing in log output. The ids come from `commonlib.cloud.cloud_llm.list_models`, the same helper behind the Settings model lists, so the picker shows what that machine really has.

`run` prints the model next to the deterministic baseline on the same cases: modality and salary come from the extractors the workers already apply (`commonlib.modality_extractor`, `aiEnrich.salary.salary_candidates`), so the report answers "does the model add anything over the rules?". Predictions are saved under `runs/` for comparison between models.

For `--backend ollama` the harness resolves one reachable server before the first case and reuses it (`host.docker.internal` from the env files is container-only, so on the host it falls back to `localhost`). Pass `--ollama-url http://my-lan-box:11434` to pin a different server; the run stops early when none answers.

## Files

| Path | Role |
|---|---|
| `golden/pool.json` | Real offers sampled read-only from `jobs` via `commonlib.sql.mysqlUtil` (same `COMMONLIB_DB_HOST` discovery as the workers), plus every job a human flagged with the job-detail rubbish button |
| `golden/labels.json` | Hand labels keyed by sampled id; `pool.json` stays untouched when a label is corrected |
| `sample.py` | Rebuilds `pool.json`; deterministic (hash-ordered), so the sample is stable across runs |
| `golden.py` | Joins the two files and validates labels against `EXTRACTION_SCHEMA` from `aiEnrich.extraction_contract` |
| `scoring.py` | Per-field metrics reusing the project normalizers |
| `backends.py` | Calls the production seam (`build_extraction_prompt` → `query_and_parse` → `_query_job`) |
| `cli.py` | `status` and `run` |

## Tiers

- `failure` — a human pressed the rubbish button on `salary`/`hybrid_info`, which writes `aienrich error: field (reason) -> value` into the job comments and nulls the field. Only that field is judged, and the correct answer is `null`. These are the most valuable cases because the wrong answer is known.
- `core` — hand-labelled cases worth reviewing before trusting a number.
- `extra` — hand-labelled first pass.

## What it does not measure

- **Verbosity.** A salary label is compared by figures, so a correct-but-verbose answer passes. The `too verbose` failure case is kept for accuracy, not for length.
- **Technology synonyms.** `React.js` and `React` count as different names; the metric is deliberately literal so it does not hide missed extractions.
- **`aiEnrichSkill`, `aiFormFiller`, `aiCvMatcher`.** They need their own sets: link validity for skills, and ranking correlation against a labelled CV set for the matcher. A field-accuracy harness does not fit them.
