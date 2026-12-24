# LLM providers

The three AI workers (`aienrich`, `aienrichskill`, `aiFormFiller`) share one OpenAI-compatible client in [`commonlib/cloud_llm.py`](../apps/commonlib/commonlib/cloud/cloud_llm.py). Local engines stay the default; cloud providers are opt-in and can be switched live in **Settings → LLM Providers** (changes apply on the next worker cycle).

Put every key in `.env.secrets` (template: [`scripts/.env.secrets.example`](../scripts/.env.secrets.example)), never in `.env`. Settings can also write them directly. Free-tier quotas and model availability change frequently — use the official links below as the source of truth.

| Provider | Selector value | Base URL | Key | Default model |
|---|---|---|---|---|
| OpenRouter | `openrouter` | `https://openrouter.ai/api/v1` | `COMMONLIB_OPENROUTER_API_KEY` | `openrouter/free` (fallback `nvidia/nemotron-3.5-lightning:free`) |
| Google Gemini | `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai` | `COMMONLIB_GEMINI_API_KEY` | `gemini-2.5-flash-lite` |
| Groq | `groq` | `https://api.groq.com/openai/v1` | `COMMONLIB_GROQ_API_KEY` | `openai/gpt-oss-20b` |
| Cerebras | `cerebras` | `https://api.cerebras.ai/v1` | `COMMONLIB_CEREBRAS_API_KEY` | `llama-3.3-70b` |
| HuggingFace Inference | `hf-inference` | `https://router.huggingface.co/v1` | `COMMONLIB_HF_TOKEN` | `Qwen/Qwen2.5-1.5B-Instruct` |

Local values are `ollama` (aiEnrich/aiEnrichSkill), `huggingface` (aiEnrichSkill) and `local` (aiFormFiller). These do not need a cloud key.

## Official limits and model lists

- [OpenRouter free models](https://openrouter.ai/models?max_price=0) — free model slugs often end in `:free`; the `openrouter/free` router picks one automatically. Free models share 20 requests/min and 50 requests/day (1,000/day after buying 10 credits).
- [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) — limits are per project and reset daily; [model list](https://ai.google.dev/gemini-api/docs/models).
- [Groq rate limits](https://console.groq.com/docs/rate-limits) — free tier is per organization; [model list](https://console.groq.com/docs/models).
- [Cerebras models and rate limits](https://inference-docs.cerebras.ai/).
- [HuggingFace Inference Providers](https://huggingface.co/docs/inference-providers/index) — free credits are account-limited.

## Request pacing

[`commonlib/cloud_rate_limit.py`](../apps/commonlib/commonlib/cloud/cloud_rate_limit.py) keeps the published free-tier request ceilings in `MAX_REQUESTS_PER_MINUTE` and `MAX_REQUESTS_PER_DAY` (20/50 OpenRouter free, 10/20 Gemini Flash-Lite, 3/100 Groq gpt-oss-20b, 5/100 Cerebras trial, 10/100 HuggingFace Inference). Groq's 3/min keeps each ~2K-token skill request under its 8K tokens/min cap. `chat()` waits for the per-minute budget, tries the fallback model on HTTP 429 before blocking the provider, stops issuing requests after the daily cap, and backs off for `Retry-After` (or 60 seconds). aiEnrichSkill keeps rate-limited skills pending instead of marking them enriched. Tune the constants there when a provider changes its limits.

## Model selection

**Settings → LLM Providers** has a `COMMONLIB_LLM_PROFILE` selector at the top (see [Model selection](#model-selection)) and one provider selector and one model selector per worker. The model lists are fetched live from each provider's `/models` endpoint (Ollama uses its local `/api/tags`); free models are listed first and a search box filters the options. Lists are cached for `BACKEND_LLM_MODELS_CACHE_TTL_SECONDS` (default 7 days) and the ↻ button forces a reload. When the provider cannot be reached, a small suggested list is shown instead. Each API key field links to where the key can be created.

Cloud model overrides are **per worker** (`AI_ENRICH_<PROVIDER>_MODEL`, `AI_ENRICHSKILL_<PROVIDER>_MODEL`, `AI_FORM_<PROVIDER>_MODEL`), so the same provider can use a different model in each module. Workers read them every cycle, so Settings edits apply without a restart. Provider `<PROVIDER>_BASE_URL` overrides still apply to cloud endpoints. Local models keep their existing keys (`AI_ENRICH_OLLAMA_MODEL`, `AI_ENRICHSKILL_OLLAMA_MODEL`, `AI_ENRICHSKILL_HF_MODEL_ID`, `AI_FORM_HF_MODEL`); aiEnrich also honors `AI_ENRICH_OPENROUTER_BASE_URL` and `AI_ENRICH_OPENROUTER_FALLBACK_MODEL`.

Local model **defaults** follow the machine instead of a literal fixed in code: `COMMONLIB_LLM_PROFILE` (`auto` | `cpu` | `gpu`, default `auto`) resolves to a small model on a CPU host and the larger variant of the same family when an accelerator is detected. It only changes what is used when the corresponding `*_MODEL` key is unset, so Settings and an explicit env value always win. `aiCvMatcher` takes the same profile for its embedding model, overridable with `AI_CVMATCHER_EMBEDDING_MODEL`. Detection runs in the worker's own environment, so a Dockerized worker without GPU passthrough on a GPU host must set `COMMONLIB_LLM_PROFILE=gpu` explicitly. A `gpu` profile needs its model pulled (`docker exec ollama ollama pull qwen2.5:7b`); `scripts/install.sh` / `scripts/install.bat` resolve the profile (or an explicit `*_MODEL` override) through commonlib and pull exactly that tag, so the installer never downloads the CPU model on a GPU machine. Choosing a cloud provider is a backend choice (`AI_ENRICH_LLM_BACKEND`, `AI_ENRICHSKILL_BACKEND`, `AI_FORM_PROVIDER`), not a profile.

Thinking models (qwen3.5, qwen4) are asked not to think for extraction: their reasoning trace is billed against `AI_ENRICH_MAX_NEW_TOKENS` and truncates the JSON before it starts, which aiEnrich reports as `response reached the output token limit`. `COMMONLIB_OLLAMA_THINK` (default `False`) turns it back on for every Ollama-backed worker.

Keep a fallback model for JSON-producing jobs (aiEnrich): free routers rotate models, and a model that ignores `response_format` makes the job fail validation. OpenRouter has a configured fallback; other providers simply retry with the same model, so pick a model with structured-output support when possible.

## Not integrated

Cloudflare Workers AI also has a free allowance, but its URL contains an account ID rather than only a key, so it is documented here instead of appearing in the selectors. Use a compatible gateway such as OpenRouter if you need it through this client.
