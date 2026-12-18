#!/data/data/com.termux/files/usr/bin/sh
# Termux:Boot runs this when the tablet starts: keep the CPU awake and start LinkFlix.
termux-wake-lock
mkdir -p ~/linkflix/logs
cd ~/linkflix && bash tools/tablet/start.sh >> ~/linkflix/logs/boot.log 2>&1
