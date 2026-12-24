#!/usr/bin/env python3
"""Command line entry point for the LLM quality harness.

    python -m llm_eval.cli status
    python -m llm_eval.cli models
    python -m llm_eval.cli run --backend ollama --model qwen2.5:3b
    python -m llm_eval.cli run --backend groq --tier core --company

`run` reports the model next to the deterministic baseline on the same cases, so
a model swap is judged as a diff instead of an opinion. Predictions are saved
under `runs/` for later comparison.
"""
import argparse
import json
from pathlib import Path

from commonlib.cloud.cloud_llm import list_models

from .backends import OLLAMA, backends, resolve_ollama_server, resolve_target, run_case
from .golden import GoldenSetError, load_cases, tier_counts
from .scoring import baseline, score

RUNS_DIR = Path(__file__).resolve().parent / "runs"
LABEL_WIDTH = 26


def _percent(value: float) -> str:
    return f"{value * 100:5.1f}%"


def render(title: str, report: dict) -> None:
    print(f"\n{title}  ({report['cases']} cases)")
    for field, value in report["fields"].items():
        print(f"  {field:<{LABEL_WIDTH}} {_percent(value)}")
    for field, value in report.get("extra", {}).items():
        print(f"  {field:<{LABEL_WIDTH}} {_percent(value)}")
    if report["failed"]:
        print(f"  failed: {len(report['failed'])} case(s): {', '.join(report['failed'])}")
    if report["missing"]:
        print(f"  no prediction for: {', '.join(report['missing'])}")


def command_status(args) -> int:
    counts = tier_counts()
    print("golden set")
    for tier, count in counts.items():
        print(f"  {tier:<{LABEL_WIDTH}} {count}")
    try:
        load_cases()
        print("  every sampled offer is labelled")
    except GoldenSetError as ex:
        print(f"  {ex}")
    print("\nbackends (from commonlib.cloud.cloud_llm.PROVIDERS)")
    print(f"  {', '.join(backends())}")
    backend, model = resolve_target(args.backend, args.model)
    print(f"  configured target: {backend} / {model}")
    return 0


def command_models(args) -> int:
    """Model ids the harness can target, one per line.

    With --out the ids go to that file only, so a launcher gets a clean list
    even though the rest of the process logs to stdout.
    """
    provider = args.backend or OLLAMA
    try:
        ids = [entry["id"] for entry in list_models(provider)]
    except Exception as ex:  # noqa: BLE001 - a missing key or unknown provider is a report, not a crash
        print(f"could not list {provider} models: {ex}")
        return 2
    if args.out:
        Path(args.out).write_text("".join(f"{model_id}\n" for model_id in ids), encoding="utf-8", newline="\n")
        return 0
    for model_id in ids:
        print(model_id)
    return 0


def command_run(args) -> int:
    backend, model = resolve_target(args.backend, args.model)
    ollama_url = None
    if backend == OLLAMA:
        ollama_url = args.ollama_url or resolve_ollama_server()
        if ollama_url is None:
            print("no reachable Ollama server: start one or pass --ollama-url")
            return 2
        print(f"ollama server: {ollama_url}")
    cases = load_cases(tier=args.tier)
    if args.limit:
        cases = cases[: args.limit]
    print(f"running {len(cases)} case(s) on {backend} / {model}")
    predictions = {}
    for index, case in enumerate(cases, 1):
        predictions[case.id] = run_case(case, backend, model, with_company=args.company, ollama_url=ollama_url)
        status = predictions[case.id].get("error", "ok")
        print(f"  [{index}/{len(cases)}] {case.id} {status}")
    report = score(predictions, cases)
    render(f"{backend} / {model}", report)
    baseline_predictions = {case.id: baseline(case) for case in cases}
    render("deterministic baseline", score(baseline_predictions, cases))
    if not args.no_save:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        safe = f"{backend}-{model}".replace("/", "_").replace(":", "-")
        path = RUNS_DIR / f"{safe}.json"
        path.write_text(json.dumps({"backend": backend, "model": model, "predictions": predictions}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"\nsaved predictions to {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    status = sub.add_parser("status", help="golden-set size and the configured target")
    status.add_argument("--backend")
    status.add_argument("--model")
    status.set_defaults(func=command_status)
    models = sub.add_parser("models", help="model ids the harness can target, one per line")
    models.add_argument("--backend", help=f"one of {', '.join(backends())}; defaults to {OLLAMA}")
    models.add_argument("--out", help="write the ids to this file instead of stdout")
    models.set_defaults(func=command_models)
    run = sub.add_parser("run", help="measure a model against the golden labels")
    run.add_argument("--backend", help=f"one of {', '.join(backends())}; defaults to the configured worker")
    run.add_argument("--model", help="model id; defaults to the module's configured model")
    run.add_argument("--tier", choices=("failure", "core", "extra"), help="only this tier")
    run.add_argument("--limit", type=int, help="first N cases, for a smoke run")
    run.add_argument("--company", action="store_true", help="also run the company question (one extra call per case)")
    run.add_argument("--ollama-url", help="Ollama server for a host-side run; defaults to the first reachable candidate")
    run.add_argument("--no-save", action="store_true", help="do not write the predictions file")
    run.set_defaults(func=command_run)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except GoldenSetError as ex:
        print(f"golden set error: {ex}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
