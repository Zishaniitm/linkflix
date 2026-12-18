# LinkFlix

LinkFlix lets you paste a video link from YouTube, X/Twitter, TED, SoundCloud, Dailymotion, or a direct `.mp4`/`.m3u8` (1,700+ supported sites). It checks the link, then you can **stream** it in a VLC-style player or **download** it in any quality.

This is a learning project. It shows how a real streaming and download system works end to end.

---

## चलाने का तरीका (Quick start)

1. Double-click **`run.bat`**. The first run sets everything up by itself.
2. The browser opens **http://127.0.0.1:8000** automatically.
3. Paste a link, then click **Play** or pick an option from the **Download** panel.

Requirements: **Python 3.10+** and **Node.js** (YouTube needs it). ffmpeg comes bundled; you don't install it separately.
If a site stops working, run **`update.bat`**. Sites change often, and updating yt-dlp fixes most problems.

---

## Features

| Area | What you get |
|---|---|
| Link check | Accepts messy pasted text, http(s) only. Blocks local/LAN addresses (SSRF protection), detects DRM services, and rate-limits requests |
| Clear errors | Private, removed, age-restricted, login-only, region-blocked, DRM and unsupported links each get a plain-language reason and a hint |
| Streaming | Up to 4K/60. Separate audio and video are joined live by ffmpeg without re-encoding. Starts in about 1–2 s, and seeking is exact |
| Player | Title bar, seek bar (buffer, hover time, chapter marks, drag), quality, speed 0.25–4×, subtitles (with size/background), volume boost to 200%, aspect/zoom, loop, snapshot (PNG), PiP, fullscreen, resume where you left off, media keys |
| Downloads & converter | MP4/MKV in every resolution. Convert to MP3 320/192/128, M4A, OPUS, WAV or FLAC. Subtitles as SRT, VTT or TXT. Queue with live progress, speed and ETA, plus cancel and delete |
| Transcript | Searchable transcript under the player. Click a line to jump there; it follows the video. Copy it or save as TXT (with/without timestamps), SRT or VTT |
| AI | **Speech-to-text** (faster-whisper, free, on your CPU) for videos without captions; the result also works as subtitles. **AI summary** (Gemini, or Claude) with a TL;DR, key points and a clickable timestamped outline, in English or Hindi |
| SEO | 19 keyword landing pages (`/terabox-video-player`, `/youtube-to-mp3`…), FAQ structured data, sitemap, robots.txt, Open Graph image, web-app manifest, gzip |
| Public hosting | Public mode: owner token for accounts/settings, per-visitor downloads, auto-delete, rate limits, stream cap, built-in traffic stats. See **[DEPLOY.md](DEPLOY.md)** |
| Accounts | Accounts page: upload cookies from a **dummy account** (Instagram, Facebook, TikTok, X, Reddit, Vimeo, Pinterest, TeraBox…). No passwords. Shows connected/expired status per site |
| Network | Proxy/VPN setting (HTTP or SOCKS) for blocked sites (e.g. TikTok in India), with a connection test |
| Resume | Position is saved every few seconds and when the tab/browser closes. Reopening shows "Resumed from 5:13 · Start over". Continue-watching cards show progress and time left |
| Extras | Playlists and TeraBox folders (pick a video), history, mobile layout |

### Player keyboard shortcuts
| Key | Action | Key | Action |
|---|---|---|---|
| Space / K | Play / pause | F | Fullscreen |
| ← / → | −5 / +5 s | J / L | −10 / +10 s |
| ↑ / ↓ | Volume | M | Mute |
| C | Subtitles on/off | S | Snapshot |
| `[` / `]` | Slower / faster | `=` | Normal speed |
| 0–9 | Jump to 0–90 % | P | Picture-in-picture |
| , / . | Frame step (paused) | Double-click left/right | −10 / +10 s |

Mouse wheel over the video changes the volume.

---

## Going live

See **[DEPLOY.md](DEPLOY.md)**. It covers your PC + Cloudflare Tunnel, a VPS with Docker, Render, domain, Google Search Console, analytics and GitHub.

## How it works (system design)

```
 Browser (web/)                      LinkFlix server (server/, FastAPI)                Internet
 ─────────────                       ───────────────────────────────────              ────────
 paste link ──POST /api/extract──▶ security.py  verify URL, block LAN/DRM
                                    extractor.py yt-dlp → formats, subs, meta ──────▶ site page / API
                                                 cache (3 h, then re-extract)
 player.js ──GET /media/{id}/play─▶ plan():  direct | pipe | ytdlp
   direct ─GET /api/proxy/…──────▶ streaming.py byte-range proxy (8 MB chunks) ─────▶ video CDN
   pipe   ─GET /api/pipe/…?start─▶ ffmpeg -ss K  video+audio → fragmented MP4 ──────▶ video CDN
                                    (K = exact keyframe found by a quick probe)
 captions ─GET /api/subs/…───────▶ subs.py json3/vtt/srt/HLS-vtt → clean VTT
 Download ─POST /api/downloads───▶ downloads.py job queue (3 workers) → yt-dlp
 drawer   ─GET /api/downloads────◀ progress, speed, ETA → file in downloads/<job>/
```

Key ideas to study:

1. **Extraction.** Sites don't hand out a "video file". yt-dlp knows how each of 1,700+ sites hides its streams (JSON APIs, signed URLs, HLS/DASH manifests). YouTube also needs a JavaScript runtime (Node) to solve its URL signatures.
2. **Formats.** Above 360p, YouTube sends **video and audio as separate streams** (DASH). A browser can't play two files as one, so the server **remuxes** them live: `ffmpeg -c copy` repackages the data without re-encoding, so it costs almost no CPU.
3. **Seeking a live remux.** The output is a *stream*, so seeking restarts ffmpeg at a new time. Copy mode can only start at a **keyframe**, and the MP4 muxer zero-bases each track on its own. So the server first probes for the keyframe `K` before the requested time, then starts *both* inputs at `K`. That keeps audio and video in sync, and the player knows the exact offset, so captions and the seek bar stay accurate.
4. **Range proxy.** Single-file formats are proxied with HTTP `Range` requests in 8 MB chunks, so the browser can seek instantly. Expired signed URLs are re-extracted automatically.
5. **Download queue.** A thread pool runs yt-dlp with progress hooks. Merge and convert steps use ffmpeg. Finished jobs are saved in `downloads/jobs.json`.

### Project layout
```
server/  config.py      settings, ffmpeg/node discovery
         security.py    URL normalisation, SSRF + DRM guard, rate limiter
         extractor.py   yt-dlp wrapper, cache, quality options, playback plan
         streaming.py   range proxy, ffmpeg pipe, keyframe probe, thumbnails
         subs.py        subtitle parsing/convert (VTT, SRT, YouTube json3)
         downloads.py   download manager (queue, progress, persistence)
         accounts.py    cookie import (Netscape/JSON), per-site status, proxy setting
         terabox.py     TeraBox share-link resolver
         ai.py          AI summary (Gemini / Claude) + speech-to-text (faster-whisper)
         seo.py         landing pages, structured data, sitemap, robots.txt
         stats.py       cookie-free traffic counter
         main.py        API routes + serves web/
web/     index.html, css/, js/app.js (pages), js/player.js (player), js/accounts.js, js/api.js
tests/   offline unit tests →  .venv\Scripts\python -m pytest -q
```

### API
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/extract` `{url}` | Verify and read a link → video or playlist JSON |
| GET | `/api/media/{id}` | Video info |
| GET | `/api/media/{id}/play?q=720` | Playback plan for a quality |
| GET | `/api/proxy/{id}/{format}` | Range proxy (direct mode) |
| GET | `/api/pipe/{id}?q=&start=&sid=` | Live remux stream (pipe mode) |
| GET | `/api/subs/{id}/{lang}?auto=&fmt=vtt\|srt&dl=` | Subtitles |
| GET | `/api/thumb/{id}` | Thumbnail |
| POST/GET/DELETE | `/api/downloads…` | Download queue |
| GET/POST/DELETE | `/api/accounts…` | Connected sites, cookie upload, remove |
| PUT/POST | `/api/settings`, `/api/settings/test` | Proxy, connection test |
| GET | `/api/health` | Engine versions |

Interactive API docs: http://127.0.0.1:8000/docs

---

## Accounts (login-only sites)

1. In your normal browser, log in to the site with a **dummy / spare account**. Don't use your main account, because sites sometimes block accounts used by downloaders.
2. Install the extension **"Get cookies.txt LOCALLY"** (Chrome/Edge) or **"cookies.txt"** (Firefox).
3. On that site, export the cookies, then drop the file on LinkFlix's **Accounts & settings** page (key icon).
4. The tile turns green ("Connected"). When the login expires, upload again.

Cookies live only in `cookies.txt` on your computer and are sent only to the site they belong to. LinkFlix never asks for or stores passwords.

**TeraBox:** connect TeraBox the same way (the important cookie is `ndus`). Then paste a share link like `https://www.terabox.com/s/1…`. TeraBox has no public API, so LinkFlix imitates its web page. If TeraBox changes its site, this can break.

## DRM content: what's possible

Netflix, Prime Video, Hotstar, Disney+ and Spotify protect videos with **DRM** (Widevine / PlayReady / FairPlay). The video is encrypted, and the key is only released to a licensed player inside the user's browser or app. Tools that "rip" DRM work by extracting those keys from a device's CDM. That breaks the services' terms, and circumventing DRM is illegal in many countries (e.g. US DMCA §1201, EU Copyright Directive Art. 6). So LinkFlix will not do it.

Legitimate ways to work with this kind of content in your platform:

- **Link out / embed officially.** Show the title, poster and a "Watch on Netflix/Prime" button. Some services offer official embeds or deep links.
- **Use licensed sources.** Free, legal catalogues such as public-domain films (archive.org), Creative Commons content (Blender films, Wikimedia Commons), or YouTube embeds of official channels.
- **Learn DRM by building it for YOUR OWN videos.** This is the best system-design exercise: encode with ffmpeg, then package and encrypt with **Shaka Packager** (DASH/HLS + CENC). Play it with **Shaka Player**. Get keys from a DRM licence provider (EZDRM, Axinom, BuyDRM, PallyCon have dev/trial plans), or use ClearKey for local testing. This is exactly how Netflix-style platforms work.
- **Offline viewing** of DRM titles is only possible inside the official apps' download features.

## Honest limits

- **DRM services** (Netflix, Prime Video, Hotstar, Disney+, Spotify…) encrypt their streams. LinkFlix refuses them on purpose; it does not bypass DRM.
- **Login-only content.** Instagram, Facebook, Reddit and Vimeo often require an account. Connect one on the Accounts page (see above).
- **TikTok** is blocked in some countries (India). Set a proxy/VPN on the Accounts & settings page.
- **Photo posts** (Instagram/Pinterest images) aren't videos. LinkFlix says so instead of failing silently.
- **Private, removed or region-locked videos** can't be played by anyone outside their audience, and LinkFlix tells you which case it is.
- Seeking at very high resolutions needs a fast connection (each seek restarts the stream).
- This server is meant for your own computer (`127.0.0.1`). Don't expose it publicly. Download only content you own or have permission to save, and respect each site's terms.

### Settings (environment variables)
`LINKFLIX_PORT` (8000), `LINKFLIX_HOST` (127.0.0.1), `LINKFLIX_DOWNLOADS` (./downloads), `LINKFLIX_PARALLEL` (3 downloads at once), `LINKFLIX_FFMPEG` (path to your own ffmpeg).
