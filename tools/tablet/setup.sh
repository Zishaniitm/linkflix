#!/data/data/com.termux/files/usr/bin/bash
# One-time LinkFlix setup on an Android tablet/phone in Termux. Run from the linkflix folder:
#   bash tools/tablet/setup.sh
set -e
cd "$(dirname "$0")/../.."
echo "== 1/5 Updating Termux packages"
pkg update -y && pkg upgrade -y -o Dpkg::Options::="--force-confnew"
echo "== 2/5 Installing Python, ffmpeg, Node.js, Cloudflare tunnel, Rust (build tool)"
pkg install -y python git ffmpeg nodejs-lts cloudflared rust binutils openssl curl
echo "== 3/5 Installing LinkFlix's Python parts (first time takes 10-20 minutes: pydantic is compiled)"
export ANDROID_API_LEVEL="$(getprop ro.build.version.sdk)"   # needed by Rust builds on Android
pip install -r requirements-tablet.txt
echo "== 4/5 Settings file"
if [ ! -f .env ]; then
  cp tools/tablet/env.example .env
  echo "   Created .env -> fill it in next:  nano .env"
else
  echo "   .env already exists (kept)"
fi
echo "== 5/5 Start automatically when the tablet restarts (needs the Termux:Boot app)"
mkdir -p ~/.termux/boot
cp tools/tablet/boot.sh ~/.termux/boot/linkflix
git config core.fileMode false
chmod +x ~/.termux/boot/linkflix tools/tablet/*.sh
echo
echo "Done. Next: fill in .env (nano .env), then start with:  bash tools/tablet/start.sh"
