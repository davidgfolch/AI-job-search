---
trigger: always_on
---

## `.env*` keys are grouped by owning module

Every key declared in a `.env*` file (`.env`, `.env.local`, `.env.secrets`, `scripts/.env.secrets.example`) starts with the prefix of the module that owns it, so a key's owner is obvious from its name alone.

| Owner | Prefix |
|-------|--------|
| Shared by several modules | `COMMONLIB_` |
| backend | `BACKEND_` |
| scrapper | `SCRAPPER_` |
| aiEnrich | `AI_ENRICH_` |
| aiEnrichSkill | `AI_ENRICHSKILL_` |
| aiCvMatcher | `AI_CVMATCHER_` |
| aiFormFiller | `AI_FORM_` |
| cron | `CRON_` |
| web | `WEB_` |
| e2e | `E2E_` |
| Infrastructure services | `OLLAMA_`, `PROMETHEUS_`, `GRAFANA_`, `GF_`, `HEALTHCHECK_` |

A key read by more than one module belongs in `COMMONLIB_` and is read from `commonlib`. A module key that a second module happens to read for reporting stays module-owned; do not move shared configuration into a module.

### Rename hard, no aliases

The name is the contract: rename the declaration, the readers, the compose interpolation, the tests, the fixtures and the docs in the same change. Do not keep legacy aliases.

### Allowlisted platform contracts

These are third-party or platform names that cannot be renamed:

`TZ`, `HF_HOME`, `PYTHONUNBUFFERED`, `CI`, `VITEST`, `NODE_ENV`, `VITE_*`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`, `MONGO_INITDB_ROOT_USERNAME`, `MONGO_INITDB_ROOT_PASSWORD`, `MONGO_INITDB_DATABASE`.

### Enforcement

The rule is checked in the tool call, so it does not depend on remembering it:

| Mechanism | Harness | What it does |
|-----------|---------|--------------|
| `.claude/rules/env-key-prefixes.md` | all | This rule (the canonical policy) |
| `apps/commonlib/commonlib/test/architecture/architecture_env_keys.py` + `test_env_keys_use_module_prefixes` | test suite | Fails when a `.env*` key, a literal env reader, or a reader using a module-level string constant lacks an allowed prefix |
| `.claude/hooks/env-keys.py` | Claude Code (`PreToolUse` on `Edit`/`MultiEdit`/`Write`/`NotebookEdit`) | Blocks an edit that adds an unprefixed key to a `.env*` file |
| `.opencode/plugins/env-keys.js` | opencode | Same block |
