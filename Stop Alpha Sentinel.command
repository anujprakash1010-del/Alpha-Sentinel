#!/bin/bash
# Double-click to stop the background Alpha Sentinel server.
cd "$(dirname "$0")"
PORT=$(cat logs/server.port 2>/dev/null || echo 5051)
if [ -f logs/supervisor.pid ]; then kill "$(cat logs/supervisor.pid)" 2>/dev/null; sleep 2; fi
for p in $(lsof -ti tcp:$PORT -sTCP:LISTEN 2>/dev/null); do kill "$p" 2>/dev/null; done
rm -f logs/supervisor.pid
echo "Alpha Sentinel stopped (port $PORT)."
