#!/bin/bash
# Day 11: the registry steps that follow the v1.0 freeze (protocol v1.0).
#
#   scripts/after_freeze.sh
#
# Refuses unless the protocol is frozen as v1.0 and the repository has no
# uncommitted changes. Then runs, in order and stopping at the first error:
#   1. register-texts            every downloaded body (D20)
#   2. validate --check-files    every row, link and file
#   3. section11                 the text-preparation check (§6)
#   4. language-check            possible non-English texts, listed for screening (D1, C14)
#   5. check-window              report only: anything still to fetch is seen while the
#                                licence runs (its exit code does not stop the script)
# Its output is kept in $THESIS_DATA/reports/after_freeze_<time>.log.
# Sends no LSEG request.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${THESIS_DATA:-$HOME/thesis-data}"
PROTOCOL="$REPO/collection/Corpus collection protocol.md"

head -1 "$PROTOCOL" | grep -q '^Version 1\.0,.*\*\*Frozen:\*\* yes' \
  || { echo "the protocol is not frozen as v1.0 (first line of $PROTOCOL)" >&2; exit 1; }
[ -z "$(git -C "$REPO" status --porcelain)" ] \
  || { echo "uncommitted changes in the repository; commit the freeze first" >&2; exit 1; }

mkdir -p "$DATA/reports"
LOG="$DATA/reports/after_freeze_$(date -u +%Y%m%dT%H%M%SZ).log"
echo "protocol $(shasum -a 256 "$PROTOCOL" | cut -c1-64), commit $(git -C "$REPO" rev-parse HEAD)" | tee "$LOG"
cd "$REPO/collection"
for step in "register-texts" "validate --check-files" "section11" \
            "language-check --out $DATA/reports/language_check.csv"; do
  echo "== $step ($(date -u +%H:%M:%SZ))" | tee -a "$LOG"
  # shellcheck disable=SC2086
  python3 registry_cli.py $step 2>&1 | tee -a "$LOG"
done
echo "== check-window, report only ($(date -u +%H:%M:%SZ))" | tee -a "$LOG"
python3 registry_cli.py check-window 2>&1 | tee -a "$LOG" || true
echo "done; log in $LOG"
echo "next: review the §6 cases and fix story_text.py if needed (then reprepare and section11"
echo "again), then: python3 collection/registry_cli.py assign-e5   (automatic E5, D4)"
