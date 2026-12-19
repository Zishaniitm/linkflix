#!/data/data/com.termux/files/usr/bin/bash
# Starts LinkBox on the tablet and keeps it running:
#   * the web server (restarted if it ever stops)
#   * a free Cloudflare quick tunnel that gives it a public https address
#   * every 2 minutes, tells the Render site that address, so it passes visitors' work here
#   * every 15 minutes, checks GitHub for a new LinkBox version; if there is one, it updates and restarts
#     just the web server (the public address stays the same). yt-dlp is updated once a day.
# Run:  bash tools/tablet/start.sh        Stop:  bash tools/tablet/stop.sh
cd "$(dirname "$0")/../.."
ROOT="$(pwd)"
LOG="$ROOT/logs"
mkdir -p "$LOG"
termux-wake-lock 2>/dev/null || true

# settings from .env (the server also reads it; this script needs the relay values)
if [ -f .env ]; then set -a; . ./.env; set +a; fi
export LINKFLIX_PUBLIC=1 LINKFLIX_HOST=127.0.0.1 LINKFLIX_PORT=8000 LINKFLIX_BEHIND_PROXY=1

bash tools/tablet/stop.sh quiet
echo $$ > "$LOG/start.pid"

echo "Updating LinkBox and yt-dlp…"
git config core.fileMode false   # chmod +x by setup.sh is not a local change
git pull --ff-only -q || echo "  (couldn't update the code; starting the current version)"
pip install -q -U "yt-dlp[default]" 2>/dev/null || true

( while true; do python -m server >> "$LOG/server.log" 2>&1; echo "server stopped, restarting" >> "$LOG/server.log"; sleep 3; done ) &
echo $! > "$LOG/server.pid"
( while true; do cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8000 > "$LOG/tunnel.log" 2>&1; sleep 5; done ) &
echo $! > "$LOG/tunnel.pid"

echo "Waiting for the public address…"
LAST=""; NEXT=0; CHECK=$(( $(date +%s) + 900 )); YTDLP=$(( $(date +%s) + 86400 ))
while true; do
  if [ "$(date +%s)" -ge "$CHECK" ]; then
    CHECK=$(( $(date +%s) + 900 ))
    if git fetch -q 2>/dev/null && [ "$(git rev-parse HEAD)" != "$(git rev-parse '@{u}' 2>/dev/null)" ]; then
      if git pull --ff-only -q 2>/dev/null; then
        echo "$(date '+%F %T') new LinkBox version $(git rev-parse --short HEAD); restarting the server"
        pkill -f "python -m server" 2>/dev/null || true   # the loop above starts it again with the new code
      fi
    fi
  fi
  if [ "$(date +%s)" -ge "$YTDLP" ]; then
    YTDLP=$(( $(date +%s) + 86400 ))
    pip install -q -U "yt-dlp[default]" 2>/dev/null && pkill -f "python -m server" 2>/dev/null || true
  fi
  URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$LOG/tunnel.log" 2>/dev/null | tail -1)
  NOW=$(date +%s)
  if [ -n "$URL" ] && { [ "$URL" != "$LAST" ] || [ "$NOW" -ge "$NEXT" ]; }; then
    echo "$URL" > "$LOG/url.txt"
    [ "$URL" != "$LAST" ] && echo "$(date '+%F %T') LinkBox is live at $URL"
    if [ -n "$LINKFLIX_RELAY_TO" ] && [ -n "$LINKFLIX_ADMIN_TOKEN" ]; then
      CODE=$(curl -s -m 60 -o /dev/null -w "%{http_code}" -X POST "$LINKFLIX_RELAY_TO/api/relay" \
        -H "Content-Type: application/json" -H "X-Admin-Token: $LINKFLIX_ADMIN_TOKEN" -d "{\"url\":\"$URL\"}")
      [ "$CODE" = "200" ] || echo "$(date '+%F %T') couldn't tell Render the address (HTTP $CODE); will retry"
      [ "$CODE" = "200" ] && [ "$URL" != "$LAST" ] && echo "   Render now passes all work to this tablet."
      [ "$CODE" = "200" ] && NEXT=$((NOW + 120)) || NEXT=$((NOW + 30))
    else
      NEXT=$((NOW + 300))
    fi
    LAST="$URL"
  fi
  sleep 15
done
