#!/bin/bash
#set -x

# Parse arguments
coverage=0
targets=()
app_args=""

for arg in "$@"; do
    if [ "$arg" == "--coverage" ]; then
        coverage=1
        echo "Coverage enabled"
    elif [ -d "$arg" ]; then
        targets+=("$arg")
    elif [ -d "apps/$arg" ]; then
        targets+=("apps/$arg")
    else
        app_args="$app_args $arg"
    fi
done

# E2E is serialized across sibling clones: the dev server port (5174) is fixed and each
# Playwright project uses half the CPU cores, so two concurrent runs collide (strictPort)
# and saturate the machine. The lock sits next to the clones, shared by the main
# workspace and every ai_job_search-* checkout.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
E2E_LOCK="$(cd "$ROOT/.." && pwd)/.ai-job-search-e2e.lock"
E2E_LOCK_WAIT=7200

acquire_e2e_lock() {
    if [ -n "${CI:-}" ] || [ -n "${E2E_LOCK_HELD:-}" ]; then return 0; fi
    local waited=0
    while ! mkdir "$E2E_LOCK" 2>/dev/null; do
        # shortcut: staleness is age-based because pids are not comparable across Git
        # Bash, WSL and cmd; a killed run blocks other clones for up to an hour.
        if find "$E2E_LOCK" -maxdepth 0 -mmin +60 2>/dev/null | grep -q .; then
            echo "Removing stale e2e lock (older than 60m): $E2E_LOCK"
            rm -rf "$E2E_LOCK"
            continue
        fi
        if [ "$waited" -eq 0 ]; then
            echo "E2E suite is running in $(cat "$E2E_LOCK/owner" 2>/dev/null || echo 'another clone'), waiting... (delete $E2E_LOCK if that run is dead)"
        fi
        sleep 5
        waited=$((waited + 5))
        if [ "$waited" -ge "$E2E_LOCK_WAIT" ]; then
            echo "Timed out waiting for the e2e lock: $E2E_LOCK" >&2
            return 1
        fi
    done
    echo "$(basename "$ROOT") (pid $$)" > "$E2E_LOCK/owner" 2>/dev/null || true
    E2E_LOCK_HELD=1
    trap 'rm -rf "$E2E_LOCK"' EXIT INT TERM
}

release_e2e_lock() {
    if [ -z "${E2E_LOCK_HELD:-}" ]; then return 0; fi
    rm -rf "$E2E_LOCK"
    E2E_LOCK_HELD=
}

run_test() {
    local dir=$1
    echo ""
    echo "Testing $(basename "$dir")..."
    pushd "$dir" > /dev/null
    
    local ret=0
    if [ -f "package.json" ]; then
        if [ $coverage -eq 1 ]; then
            npm test -- run --coverage
            ret=$?
            npx coverage-badges --label "$(basename "$dir")" --source coverage/coverage-summary.json
        else
            npx vitest run
            ret=$?
        fi
    elif [ -f "pyproject.toml" ]; then
        local node_ret=0
        if compgen -G "test/*.test.mjs" > /dev/null; then
            node --test test/*.test.mjs
            node_ret=$?
        fi
        if [ -f "uv.lock" ]; then
            if [ $coverage -eq 1 ]; then
                uv run -m coverage run -m pytest
                ret=$?
                uv run -m coverage report -m
                uv run -m coverage xml
                uv run genbadge coverage -i coverage.xml -o coverage.svg -n "$(basename "$dir")"
            else
                uv run -m pytest
                ret=$?
            fi
        else
            if [ $coverage -eq 1 ]; then
                poetry run coverage run -m pytest
                ret=$?
                poetry run coverage report -m
                poetry run coverage xml
                poetry run genbadge coverage -i coverage.xml -o coverage.svg -n "$(basename "$dir")"
                if [ "$(basename "$dir")" == "scrapper" ]; then
                    poetry run python ../../scripts/coverage/scrapper_coverage_gate.py --xml coverage.xml || ret=1
                fi
            else
                poetry run pytest
                ret=$?
            fi
        fi
        if [ $node_ret -ne 0 ] && [ $ret -eq 0 ]; then ret=$node_ret; fi
    else
        echo "No known project type found in $(basename "$dir")"
        ret=1
    fi
    popd > /dev/null
    return $ret
}

run_e2e_gate() {
    if [ $coverage -eq 0 ]; then
        return 0
    fi
    echo ""
    echo "Gating frontend coverage (web unit + e2e union)..."
    node "$(dirname "$0")/coverage/frontend-coverage-gate.mjs" --min 90
}

if [ ${#targets[@]} -gt 0 ]; then
    tests_failed=0
    for target in "${targets[@]}"; do
        if [ "$target" == "apps/e2e" ] || [ "$target" == "apps\e2e" ]; then
            echo ""
            echo "────────────────────────────────────────────────────────"
            echo "Running E2E tests for apps/e2e..."
            echo "────────────────────────────────────────────────────────"
            acquire_e2e_lock || exit 1
            pushd apps/e2e > /dev/null
            npm test $app_args
            ret=$?
            popd > /dev/null
            release_e2e_lock
            if [ $ret -ne 0 ]; then
                tests_failed=1
            fi
            run_e2e_gate || tests_failed=1
        else
            run_test "$target"
            if [ $? -ne 0 ]; then
                tests_failed=1
            fi
        fi
    done
    if [ $tests_failed -ne 0 ]; then
        exit 1
    fi
else
    # Execute commonlib tests first
    tests_failed=0
    if [ -d "apps/commonlib" ]; then
        run_test "apps/commonlib"
        if [ $? -ne 0 ]; then
            tests_failed=1
        fi
    fi
    # Execute other apps tests
    for dir in apps/*; do
        if [ ! -d "$dir" ]; then
            continue
        fi
        if [ "$(basename "$dir")" == "commonlib" ] || [ "$(basename "$dir")" == "e2e" ]; then
            continue
        fi
        if [ ! -f "$dir/package.json" ] && [ ! -f "$dir/pyproject.toml" ]; then
            echo "Skipping $(basename "$dir") (no package.json or pyproject.toml)"
            continue
        fi
        run_test "$dir"
        if [ $? -ne 0 ]; then
            tests_failed=1
        fi
    done

    if [ $tests_failed -eq 0 ]; then
        echo ""
        echo "────────────────────────────────────────────────────────"
        echo "Unit tests passed. Running E2E tests..."
        echo "────────────────────────────────────────────────────────"
        acquire_e2e_lock || exit 1
        pushd apps/e2e > /dev/null
        npm test
        ret=$?
        popd > /dev/null
        release_e2e_lock
        if [ $ret -ne 0 ]; then
            tests_failed=1
        fi
    else
        echo ""
        echo "Skipping E2E tests because unit tests failed."
    fi
    if [ $tests_failed -eq 0 ]; then
        run_e2e_gate || tests_failed=1
    fi
    
    if [ $tests_failed -ne 0 ]; then
        exit 1
    fi
fi