#!/bin/bash
# Double-click to start Alpha Sentinel on http://127.0.0.1:5051
# It runs in the background: you can close this window and it keeps running.
# To stop it, double-click "Stop Alpha Sentinel.command".
cd "$(dirname "$0")"
PY=python3
mkdir -p logs
is_ours() { curl -s -m 2 "http://127.0.0.1:$1/api/config" 2>/dev/null | grep -q "google_client_id"; }

for P in 5051 5052 5053; do
  if is_ours $P; then
    echo "Alpha Sentinel is already running: http://127.0.0.1:$P"
    open "http://127.0.0.1:$P"; exit 0
  fi
done

echo "Checking dependencies..."
$PY -m pip install -q -r requirements.txt 2>&1 | grep -v -i "warning" | tail -3
$PY -m pip install -q -U yfinance 2>&1 | grep -v -i "warning" | tail -2

PORT=5051
while lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; do PORT=$((PORT+1)); done
export PORT
nohup bash services/launcher/run_server.sh >> logs/server.log 2>&1 &
disown
echo "Starting Alpha Sentinel on http://127.0.0.1:$PORT ..."
for i in $(seq 1 60); do
  sleep 1
  if is_ours $PORT; then
    echo ""
    echo "  Alpha Sentinel is running  ->  http://127.0.0.1:$PORT"
    echo "  You can close this window; it keeps running in the background."
    echo "  To stop it: double-click 'Stop Alpha Sentinel.command'. Log: logs/server.log"
    open "http://127.0.0.1:$PORT"; exit 0
  fi
done
echo "The server did not answer within 60 s. Last lines of logs/server.log:"
tail -n 20 logs/server.log
