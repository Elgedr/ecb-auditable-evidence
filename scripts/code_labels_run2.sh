#!/bin/bash
# The second code-label run (protocol §5): the RICs (R:) and company
# PermIDs (P:) left out of the first run, after the freeze and before 24.11;
# then the child lists of the M: and B: codes and everything below B:261
# (code_tree.json), which labels codes LSEG does not resolve one by one.
#
#   scripts/code_labels_run2.sh
#
# Refuses unless the protocol is frozen and the repository has no
# uncommitted changes. About 4,350 requests to LSEG: Workspace must be
# running and logged in, and the Mac on power (run under caffeinate). The run
# record goes to retrieval/code_runs.jsonl, with the SHA-256 of
# code_labels.csv that item 23 records.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${THESIS_DATA:-$HOME/thesis-data}"
PROTOCOL="$REPO/collection/Corpus collection protocol.md"

head -1 "$PROTOCOL" | grep -q '^Version 1\.[0-9]*,.*\*\*Frozen:\*\* yes' \
  || { echo "the protocol is not frozen (first line of $PROTOCOL); the second code-label run comes after the freeze" >&2; exit 1; }
[ -z "$(git -C "$REPO" status --porcelain)" ] \
  || { echo "uncommitted changes in the repository; commit first" >&2; exit 1; }
pmset -g batt | grep -q "AC Power" \
  || { echo "the Mac is on battery; connect power first" >&2; exit 1; }

mkdir -p "$DATA/reports"
LOG="$DATA/reports/code_labels_run2_$(date -u +%Y%m%dT%H%M%SZ).log"
cd "$REPO/news_retrieval"
caffeinate -dims python3 resolve_news_codes.py resolve-index 2>&1 | tee "$LOG"
caffeinate -dims python3 resolve_news_codes.py tree --recursive B:261 --parents-of-prefix M B \
  2>&1 | tee -a "$LOG"
tail -4 "$DATA/retrieval/code_runs.jsonl"
