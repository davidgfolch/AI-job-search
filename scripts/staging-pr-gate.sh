#!/usr/bin/env bash
# Gate used by the promotion (staging -> master) PR's CI: do not let it go green
# while an open PR targeting `staging` is still running or failing. Polls until
# every such PR is green (or merged/closed) or the timeout is reached.
#
# Exit codes:
#   0 - no open staging PRs, or all of them are green
#   1 - a staging PR is failing, or the wait timed out
set -euo pipefail

TARGET_BRANCH="${STAGING_PR_GATE_TARGET:-staging}"
TIMEOUT="${STAGING_PR_GATE_TIMEOUT:-600}"   # seconds
INTERVAL="${STAGING_PR_GATE_INTERVAL:-30}"  # seconds

if [[ -z "${GH_TOKEN:-}" && -z "${GITHUB_TOKEN:-}" ]]; then
  GH_TOKEN="$(gh auth token 2>/dev/null || true)"
else
  GH_TOKEN="${GH_TOKEN:-${GITHUB_TOKEN:-}}"
fi
export GH_TOKEN

if [[ -z "${GH_TOKEN}" ]]; then
  echo "staging-pr-gate: no GitHub token available" >&2
  exit 1
fi

# Print open PR numbers targeting the target branch (excluding drafts).
open_staging_prs() {
  local out
  if ! out="$(gh pr list --base "${TARGET_BRANCH}" --state open --json number,isDraft --jq '[.[] | select(.isDraft == false) | .number] | .[]' 2>&1)"; then
    echo "staging-pr-gate: failed to list staging PRs: ${out}" >&2
    exit 1
  fi
  printf '%s\n' "${out}"
}

# Return 0 if PR is green (all checks pass/skip), 1 if failing, 2 if pending.
pr_status() {
  local pr="$1"
  local buckets
  buckets="$(gh pr checks "${pr}" --json bucket --jq '[.[].bucket] | unique | .[]' 2>/dev/null || true)"
  if [[ -z "${buckets}" ]]; then
    # No checks reported yet -> pending
    return 2
  fi
  if printf '%s\n' "${buckets}" | grep -qx 'fail'; then
    return 1
  fi
  if printf '%s\n' "${buckets}" | grep -qx 'pending'; then
    return 2
  fi
  return 0
}

deadline=$((SECONDS + TIMEOUT))
while :; do
  prs="$(open_staging_prs)"
  if [[ -z "${prs}" ]]; then
    echo "staging-pr-gate: no open PRs targeting ${TARGET_BRANCH}; gate passes"
    exit 0
  fi

  overall=0  # 0 green, 1 fail, 2 pending
  for pr in ${prs}; do
    set +e
    pr_status "${pr}"
    rc=$?
    set -e
    case "${rc}" in
      1) overall=1; echo "staging-pr-gate: PR #${pr} is failing" >&2 ;;
      2) if [[ "${overall}" != "1" ]]; then overall=2; fi; echo "staging-pr-gate: PR #${pr} still pending" ;;
      0) echo "staging-pr-gate: PR #${pr} is green" ;;
    esac
  done

  if [[ "${overall}" == "1" ]]; then
    echo "staging-pr-gate: a staging PR is failing; not promoting" >&2
    exit 1
  fi
  if [[ "${overall}" == "0" ]]; then
    echo "staging-pr-gate: all open staging PRs are green; gate passes"
    exit 0
  fi

  if (( SECONDS >= deadline )); then
    echo "staging-pr-gate: timed out waiting for staging PRs to go green" >&2
    exit 1
  fi
  echo "staging-pr-gate: waiting ${INTERVAL}s for staging PRs to go green..."
  sleep "${INTERVAL}"
done