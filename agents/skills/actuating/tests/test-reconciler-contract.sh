#!/usr/bin/env bash
set -euo pipefail

local_only=false
for arg in "$@"; do
  case "$arg" in
    --local-only) local_only=true ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

skill_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
skills_root=$(CDPATH='' cd -- "$skill_root/.." && pwd)
ledger_bin="${LEDGER_BIN:-ledger}"
jaq_bin="${JAQ_BIN:-$(command -v jaq || command -v jq)}"

# 1. Validate SKDC-v1 decision contract against Tune's passive Ledger definition
"$ledger_bin" validate \
  --definition "$skills_root/tune/definitions/ledger/skill-decision-contract.json" \
  --input "contract=$skill_root/references/decision-contract.json" \
  --format json >/dev/null

if [ "$local_only" = true ]; then
  echo "actuating reconciler (local-only): decision-contract validated via ledger; Review Fold corpus skipped"
else
  JAQ_BIN="$jaq_bin" LEDGER_BIN="$ledger_bin" sh "$skills_root/review-fold/tests/test-counterexample-corpus.sh"
  echo "actuating reconciler: SKDC-v1 ledger validation and Review Fold corpus integration passed"
fi
