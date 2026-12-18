# LinkFlix container: Python app + ffmpeg + Node.js (YouTube needs a JS runtime).
FROM python:3.12-slim

# ffmpeg for merging/converting; node for YouTube's player challenges
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node

WORKDIR /app
COPY requirements.txt requirements-ai.txt ./
# Set --build-arg WITH_WHISPER=1 to include AI speech-to-text (needs ~1 GB RAM at runtime).
ARG WITH_WHISPER=0
RUN pip install --no-cache-dir -r requirements.txt \
 && if [ "$WITH_WHISPER" = "1" ]; then pip install --no-cache-dir -r requirements-ai.txt; fi

COPY server ./server
COPY web ./web

ENV LINKFLIX_PUBLIC=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000
EXPOSE 8000
# Keep yt-dlp fresh on every start: sites change often.
CMD pip install --no-cache-dir -q -U "yt-dlp[default,curl-cffi]" || true; python -m server
