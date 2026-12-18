# Putting LinkFlix online (live), SEO and traffic

This guide covers making the site live for you and your friends, getting it on Google, and seeing your traffic.

---

## 0. Before you go live: read this

- **Legal.** Downloading from YouTube, Instagram and others is against their terms, and saving copyrighted videos without permission is illegal in many countries. A public "downloader" website can receive copyright (DMCA) notices, and Google removes or demotes pages that get many of them. Keep the Terms/Privacy/Copyright pages (already built in), answer notices, and never add DRM sites.
- **Your server's IP matters.** YouTube blocks most cloud/datacenter IPs ("Sign in to confirm you're not a bot"). Instagram and TikTok are similar. Your **home PC** (option A) avoids this. On a cloud server, connect a dummy account's cookies, or set a residential proxy, on the Accounts page.
- **Public mode.** Always set `LINKFLIX_PUBLIC=1` and a long `LINKFLIX_ADMIN_TOKEN` on a public server (the Docker image already sets public mode). Then:
  - visitors can't touch your accounts or proxy;
  - each visitor only sees their own downloads;
  - files auto-delete after 6 hours;
  - rate limits are tighter.

All settings are listed in [.env.example](.env.example).

---

## 1. Choose where to run it

| Option | Cost | Good for | Limits |
|---|---|---|---|
| **A. Your PC + Cloudflare Tunnel** | Free (domain optional) | You + friends. YouTube works best (home IP) | PC must stay on |
| **B. VPS with Docker** (Oracle Cloud Always-Free, Hetzner ~€4/mo, DigitalOcean $6/mo) | Free to ~₹500/mo | A real public site, always on | YouTube may need cookies/proxy |
| **C. Render / Railway / Koyeb** | Free tier (sleeps) or ~$7/mo | Quick demo from GitHub in 5 minutes | 512 MB RAM, sleeps when idle, YouTube often blocked, disk wiped on restart |

### A. Your PC + Cloudflare Tunnel (recommended to start)

1. Run LinkFlix as usual (`run.bat`).
2. Install cloudflared:
   ```powershell
   winget install --id Cloudflare.cloudflared
   ```
3. Quick test link (random `*.trycloudflare.com` address, no account needed):
   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```
   Share the printed `https://….trycloudflare.com` link with friends.
4. For a permanent address with your own domain, add the domain to a free Cloudflare account. Then go to **Zero Trust → Networks → Tunnels → Create tunnel**, install the connector it shows, and add a public hostname `your-domain.com → http://localhost:8000`.
5. Before sharing, start LinkFlix in public mode. Create a `.env`-style setup, or set these in PowerShell first:
   ```powershell
   $env:LINKFLIX_PUBLIC="1"; $env:LINKFLIX_ADMIN_TOKEN="<long random text>"; $env:LINKFLIX_SITE_URL="https://your-domain.com"; .\.venv\Scripts\python -m server
   ```

### B. VPS with Docker (always-on public site)

```bash
git clone https://github.com/<you>/linkflix.git && cd linkflix
cp .env.example .env        # edit: ADMIN_TOKEN, SITE_URL, analytics, GEMINI_API_KEY
mkdir -p data
DOMAIN=your-domain.com docker compose up -d --build
```

Point your domain's **A record** to the server IP. Caddy gets the HTTPS certificate automatically.

- **Update:**
  ```bash
  git pull && docker compose up -d --build
  ```
- **AI speech-to-text:** build with `--build-arg WITH_WHISPER=1`. It needs about 1 GB of RAM.

### C. Render (simplest cloud)

**Deploy (about 10 minutes):**
1. Sign in at [render.com](https://render.com) with your GitHub account. Allow Render to see the `linkflix` repository.
2. Go to **New + → Blueprint**, pick `Zishaniitm/linkflix`, then **Apply**. Render reads `render.yaml`, builds the Dockerfile (about 5 minutes) and gives you `https://linkflix-xxxx.onrender.com`.
3. Open **Environment** and copy `LINKFLIX_ADMIN_TOKEN`. That's your owner password for the key icon (Accounts & settings, traffic stats).
4. Open the site and try a link. Every `git push` redeploys automatically.

**Always live (no sleeping):**
The free plan sleeps after 15 minutes without visitors, and the next visitor then waits about a minute. Two layers keep it awake:
- **Built-in keep-alive (already on).** `LINKFLIX_KEEPALIVE=1` makes the server visit its own `/api/ping` every 10 minutes. Render sets the public URL automatically, so you don't need to do anything. The logs show `Keep-alive: pinging …`.
- **Backup pinger (recommended, free).** On [uptimerobot.com](https://uptimerobot.com), create an HTTP(s) monitor for `https://<your-app>.onrender.com/api/ping` every 5 minutes. It wakes the app again if it was ever restarted or put to sleep, and it emails you if the site goes down.

**Free plan limits:**
- **Instance hours.** The free plan gives 750 hours per month per workspace. One service running all month uses about 744, so run only **one** free service this way.
- **Temporary disk.** The disk is wiped on every deploy or restart. Downloads, stats, uploaded cookies and the proxy saved on the Accounts page are lost. To keep cookies and proxy permanently, put them in Environment:
  - `LINKFLIX_COOKIES_B64`: your dummy account's `cookies.txt` as base64. Make it in PowerShell:
    ```powershell
    [Convert]::ToBase64String([IO.File]::ReadAllBytes("cookies.txt")) | Set-Clipboard
    ```
    Then paste it into the variable. You can combine several sites in one cookies.txt.
  - `LINKFLIX_PROXY`: e.g. `http://user:pass@host:port`.
- **Memory.** 512 MB RAM. AI speech-to-text is left out; AI summary works if you set `GEMINI_API_KEY` in Environment.
- **YouTube on cloud IPs.** YouTube often answers cloud servers with "confirm you're not a bot". Fix it with a dummy Google account's cookies (`LINKFLIX_COOKIES_B64`) or a residential proxy.
- **Paid option.** If the site grows, the paid **Starter** plan (~$7/month) never sleeps, has more power, and can add a persistent disk.

---

## 2. Domain name

Buy a short `.com` or `.in` (₹100–900/year) from Cloudflare Registrar, Namecheap, GoDaddy or Hostinger. A short, brandable name (like `linkflix.in`) is better than a keyword-stuffed one.

---

## 3. Get on Google (SEO)

Built in already:
- **19 landing pages.** Each targets a search phrase, e.g. `/youtube-video-downloader`, `/terabox-video-player`, `/instagram-reel-downloader`, `/youtube-to-mp3`, `/m3u8-player`, `/ai-video-summarizer`. Each has:
  - its own title and description;
  - a heading, how-to steps and FAQ (including Hinglish questions);
  - structured data for Google: FAQ, WebApplication and breadcrumbs.
- `/sitemap.xml` and `/robots.txt`.
- Canonical links, Open Graph/Twitter cards with a share image, a web-app manifest (installable on phones, "Share → LinkFlix").
- Fast pages: gzip, pre-rendered HTML, small JS.

To add a page for a new keyword, add an entry to `PAGES` in [server/seo.py](server/seo.py). It shows up in the sitemap and the internal links automatically.

Steps once the site is live:
1. **Google Search Console** (search.google.com/search-console):
   - Add property → URL prefix → choose the **HTML tag** method.
   - Copy only the `content="…"` code into `LINKFLIX_GOOGLE_VERIFY`, restart, then click Verify.
   - Open **Sitemaps** and submit `sitemap.xml`.
   - Use **URL inspection → Request indexing** for your main pages.
2. **Bing Webmaster Tools:** import from Search Console with one click. Bing also feeds DuckDuckGo and Yahoo.
3. **Be patient.** New sites take 2–8 weeks to show up. Ranking for big keywords like "youtube downloader" is very hard because big, old sites own them. Start with long-tail phrases ("terabox video player online without app", "youtube transcript download txt").
4. **Get links and visits:**
   - Answer relevant questions on Reddit, Quora and Stack Exchange (only where it truly helps).
   - Share it in your Telegram/WhatsApp groups.
   - Make short videos showing how to use it.
   - List it on tool directories such as AlternativeTo and Product Hunt.
   - Write a few helpful blog posts, e.g. "How to download TeraBox files without the app".

Note: Google AdSense usually rejects video-downloader sites, so plan on other ways to earn if that's a goal.

---

## 4. Put the code on GitHub

Already set up: a `.gitignore` that keeps `cookies.txt`, `settings.json`, `stats.json`, `.env` and downloads private.

1. Create an **empty** repository at github.com/new, without a README. Private is recommended because of the legal points above; Render works with private repos.
2. In this folder:
   ```powershell
   git remote add origin https://github.com/<you>/linkflix.git
   git push -u origin main
   ```
   A GitHub sign-in window opens the first time. Sign in there; never paste your password into chats or files.

---

## 5. See your traffic

| Tool | What it shows | Setting |
|---|---|---|
| **Built-in stats** (Accounts & settings page, owner token) | Daily visitors, page views, links opened, plays, downloads, AI uses, top sites/pages/referrers. No cookies | Nothing to set up |
| **Google Search Console** | Which Google searches show your site, clicks, position, indexing problems | `LINKFLIX_GOOGLE_VERIFY` |
| **Google Analytics 4** | Countries, devices, real-time users, traffic sources | `LINKFLIX_GA_ID=G-XXXX` (needs a cookie notice for EU visitors) |
| **Cloudflare Web Analytics** | Simple, free, privacy-friendly visitors & page speed | `LINKFLIX_CF_BEACON=<token>` |
| **Plausible / Umami** | Privacy-friendly analytics (paid or self-hosted) | `LINKFLIX_PLAUSIBLE_DOMAIN=your-domain.com` |
| **Server health** | Uptime alerts | Free UptimeRobot monitor on `https://your-domain.com/api/health` |

A good free combination is Search Console + Cloudflare Web Analytics + the built-in stats.

---

## 6. AI features

- **AI summary.** Create a key at [aistudio.google.com](https://aistudio.google.com/apikey) and set `GEMINI_API_KEY` (locally in `.env`, on Render under Environment). It uses `gemini-flash-latest`, which follows Google's newest Flash model; change it with `LINKFLIX_GEMINI_MODEL`. Claude still works instead: leave Gemini unset and set `ANTHROPIC_API_KEY`. Never commit a key to GitHub. `LINKFLIX_AI_PER_HOUR` limits how often each visitor can use it.
- **AI speech-to-text** for videos without captions runs free on your own CPU. Install it with:
  ```powershell
  pip install -r requirements-ai.txt
  ```
  The first use downloads a 140 MB model. Change `LINKFLIX_WHISPER_MODEL` to `small` for better accuracy, or `tiny` for low-memory servers.
