#!/usr/bin/env bash
# Run every evidence script. Read-only: only public HTTP queries are made.
# Output goes to ../evidence and a log to ../evidence/run.log.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../evidence
{
  for s in 01_maya_status.py 02_dash_vault_duplicates.py 03_maya_reschedule_events.py \
           04_dash_block_stuffing.py 05_dash_fund_flows.py 06_repo_timeline.py \
           07_source_excerpts.py; do
    python3 "$s"
    echo
  done
} 2>&1 | tee ../evidence/run.log
