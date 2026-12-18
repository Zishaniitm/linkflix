@echo off
rem Sites change their pages often. Updating yt-dlp fixes most "it stopped working" problems.
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install --upgrade "yt-dlp[default,curl-cffi]"
pause
