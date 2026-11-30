#!/usr/bin/env bash
# Chunked driver: relaunch run_pilot.py chunks for one system until every run file is complete,
# or two consecutive chunks make no progress. Usage: scripts/drive.sh <system> <max_minutes> <persona...>
set -u
cd "$(dirname "$0")/.."
sys=$1; mm=$2; shift 2
venv=$(python3 -c "import sys; sys.path.insert(0,'.'); from rif.systems import SYSTEMS; print(SYSTEMS['$sys'][0])")
export RIF_RUNS_DIR=runs RIF_API_LEDGER=runs/api_calls.$sys.jsonl
mkdir -p runs/logs
done_count() { python3 - "$sys" "$@" <<'PY'
import json, os, sys
s = sys.argv[1]; n = 0
for p in sys.argv[2:]:
    for c in ("retrieval", "restudy"):
        f = f"runs/{s}__{c}__{p}.json"
        if os.path.exists(f) and json.load(open(f))["status"] in ("complete", "awaiting_delayed"): n += 1
print(n)
PY
}
total=$(( $# * 2 )); stall=0; chunk=0
while :; do
  before=$(done_count "$@")
  [ "$before" -ge "$total" ] && { echo "[$sys] ALL_DONE $before/$total"; exit 0; }
  chunk=$((chunk+1)); echo "[$sys] chunk $chunk start $(date -u +%FT%TZ) done=$before/$total"
  .venvs/$venv/bin/python scripts/run_pilot.py "$sys" --personas "$@" --max-minutes "$mm" >> runs/logs/$sys.log 2>&1
  rc=$?
  [ $rc -eq 3 ] && { echo "[$sys] STOP_RULE (see runs/logs/$sys.log)"; exit 3; }
  after=$(done_count "$@")
  echo "[$sys] chunk $chunk end $(date -u +%FT%TZ) done=$after/$total rc=$rc"
  if [ "$after" -le "$before" ]; then stall=$((stall+1)); else stall=0; fi
  [ $stall -ge 2 ] && { echo "[$sys] STALLED at $after/$total"; exit 4; }
done
