#!/bin/bash
# Launcher for the LLM quality harness (scripts/llm_eval).
#
# Usage:
#   ./scripts/llm-eval.sh            ask which golden tier and which model to run
#   ./scripts/llm-eval.sh core       run one tier directly (same for failure/extra)
#   ./scripts/llm-eval.sh status     golden-set size and the configured target
#   ./scripts/llm-eval.sh models     model ids available on the Ollama server
#   ./scripts/llm-eval.sh run --tier core --model qwen3.5:4b    # anything else: forwarded to llm_eval.cli
#
# A run measures the model the workers use (or --model/--backend) against the
# hand labels, next to the deterministic baseline. The venv is aiEnrich's, the
# same one scripts/llm_eval/README.md uses.
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HARNESS_DIR="$REPO_ROOT/scripts"
AI_ENRICH_DIR="$REPO_ROOT/apps/aiEnrich"

run_cli() {
    ( cd "$HARNESS_DIR" && uv run --project "$AI_ENRICH_DIR" python -m llm_eval.cli "$@" )
}

usage() {
    echo "Usage: $0 [failure|core|extra|status|models|run ...]" >&2
    echo "  no argument: ask which tier and model to run" >&2
}

# Menus write to stderr: stdout is reserved for the chosen value, which the
# caller captures with $(...).
choose_tier() {
    echo "" >&2
    echo "LLM quality harness - choose the golden tier to run:" >&2
    echo "  1) failure   offers a human rejected (only the rejected field is judged)" >&2
    echo "  2) core      hand-labelled offers (review them before trusting a number)" >&2
    echo "  3) extra     hand-labelled first-pass offers" >&2
    local choice
    if ! read -r -p "Tier [1-3]: " choice; then
        echo "No tier given." >&2
        usage
        return 2
    fi
    case "$choice" in
        1|failure) echo failure ;;
        2|core) echo core ;;
        3|extra) echo extra ;;
        *) echo "Unknown choice: '$choice'" >&2; usage; return 2 ;;
    esac
}

# Models come from the harness, so the picker shows exactly what `--model` can
# target on the reachable Ollama server. Enter keeps the configured worker model.
choose_model() {
    local models=() line choice index listing
    # --out keeps the harness log lines out of the list.
    listing="$(mktemp)"
    run_cli models --out "$listing" >/dev/null 2>&1
    while IFS= read -r line; do
        line="${line%$'\r'}"
        [ -n "$line" ] && models+=("$line")
    done < "$listing"
    rm -f "$listing"
    echo "" >&2
    if [ ${#models[@]} -gt 0 ]; then
        echo "Models on the Ollama server:" >&2
        for index in "${!models[@]}"; do
            echo "  $((index + 1))) ${models[index]}" >&2
        done
    else
        echo "No local models listed (no Ollama server answering)." >&2
    fi
    echo "  Enter) the model the workers are configured with" >&2
    if ! read -r -p "Model [1-${#models[@]}, id, or Enter]: " choice; then
        return 0
    fi
    if [ -z "$choice" ]; then
        return 0
    fi
    case "$choice" in
        *[!0-9]*) echo "$choice" ;;
        *)
            index=$((choice - 1))
            if [ "$index" -lt 0 ] || [ "$index" -ge ${#models[@]} ]; then
                echo "Unknown model number: '$choice'" >&2
                return 2
            fi
            echo "${models[index]}"
            ;;
    esac
}

if ! command -v uv >/dev/null 2>&1; then
    echo "uv not found; install it first (see READMEs/README_INSTALL.md)." >&2
    exit 1
fi

if [ $# -eq 0 ]; then
    if ! tier="$(choose_tier)"; then
        exit 2
    fi
    if ! model="$(choose_model)"; then
        exit 2
    fi
    if [ -n "$model" ]; then
        run_cli run --tier "$tier" --model "$model"
    else
        run_cli run --tier "$tier"
    fi
    exit $?
fi

case "$1" in
    failure|core|extra) run_cli run --tier "$1" "${@:2}" ;;
    -h|--help|help) usage; exit 0 ;;
    *) run_cli "$@" ;;
esac
