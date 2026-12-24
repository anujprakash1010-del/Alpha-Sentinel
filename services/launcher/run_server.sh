#!/bin/bash
# Keeps Alpha Sentinel running in the background (started by "Start Alpha Sentinel.command").
# Restarts the server if it stops, keeps the Mac awake while it runs.
cd "$(dirname "$0")/../.."
PORT="${PORT:-5051}"; export PORT
PY=python3
echo $$ > logs/supervisor.pid
echo "$PORT" > logs/server.port
CHILD=""
stop() {
  [ -n "$CHILD" ] && kill "$CHILD" 2>/dev/null
  for p in $(lsof -ti tcp:$PORT -sTCP:LISTEN 2>/dev/null); do kill "$p" 2>/dev/null; done
  rm -f logs/supervisor.pid
  echo "$(date '+%Y-%m-%d %H:%M:%S') stopped" ; exit 0
}
trap stop TERM INT
while true; do
  echo "$(date '+%Y-%m-%d %H:%M:%S') starting Alpha Sentinel on http://127.0.0.1:$PORT"
  $PY app.py &
  CHILD=$!
  caffeinate -is -w "$CHILD" &
  wait "$CHILD"
  echo "$(date '+%Y-%m-%d %H:%M:%S') server exited (code $?) - restarting in 3 s"
  sleep 3
done
