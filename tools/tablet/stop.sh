#!/data/data/com.termux/files/usr/bin/bash
# Stops LinkFlix, its restart loops and the tunnel on the tablet.
cd "$(dirname "$0")/../.."
for f in logs/server.pid logs/tunnel.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done
pkill -f "python -m server" 2>/dev/null
pkill -f "cloudflared tunnel" 2>/dev/null
# the previous start.sh (but never the one that is calling us)
if [ -f logs/start.pid ] && [ "$(cat logs/start.pid)" != "$PPID" ]; then kill "$(cat logs/start.pid)" 2>/dev/null; rm -f logs/start.pid; fi
[ "$1" = "quiet" ] || echo "LinkFlix stopped."
true
