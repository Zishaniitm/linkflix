"""Search-engine pages: one landing page per tool/keyword, plus legal pages, sitemap and robots.txt.

Every page is the same app (paste box + player), but the server writes a unique title, description,
headline, how-to steps, FAQ and structured data (JSON-LD) into the HTML, so Google can index it
without running JavaScript.
"""
from __future__ import annotations

import html
import json
import time

from . import config

E = html.escape

# Each landing page targets one search intent. Keep claims honest: only list what actually works.
PAGES: dict[str, dict] = {
    "youtube-video-downloader": {
        "name": "YouTube Video Downloader",
        "title": "YouTube Video Downloader – Save in 4K, 1080p, MP4 & MP3",
        "desc": "Free YouTube video downloader. Paste a link to watch instantly or save the video in 4K, 1080p, 720p MP4, or as MP3 audio. Subtitles, transcripts and playlists supported.",
        "h1": "YouTube Video Downloader", "accent": "4K, 1080p, MP4 & MP3",
        "sub": "Paste any YouTube link: watch, shorts, live replays or playlists. Stream it right here with a pro player, or download the exact quality you want.",
        "example": "https://www.youtube.com/watch?v=…",
        "points": ["Every resolution YouTube offers, from 144p up to 4K/8K and HDR",
                   "MP4 or MKV video, MP3 (128–320 kbps), M4A, OPUS, WAV or FLAC audio",
                   "Captions as SRT/VTT/TXT, a searchable transcript and an AI summary",
                   "Playlists: open any video from the list"],
        "faq": [("Is this YouTube downloader free?", "Yes. There are no sign-ups, no watermarks and no download limits beyond fair-use speed limits."),
                ("Can I download YouTube videos in 4K or 1080p?", "Yes. Pick 2160p (4K), 1440p or 1080p in the download panel. The video and audio are joined into one MP4 or MKV file automatically."),
                ("YouTube video download kaise kare?", "YouTube par video ka link copy karein, yahan paste karein aur Play dabayein. Phir Download panel se quality (1080p, 720p…) ya MP3 chunein."),
                ("Can I save only the audio?", "Yes. Open the Audio tab and choose MP3, M4A, OPUS, WAV or FLAC.")]},
    "youtube-to-mp3": {
        "name": "YouTube to MP3 Converter",
        "title": "YouTube to MP3 Converter – 320 kbps, M4A, WAV & FLAC",
        "desc": "Convert YouTube videos to MP3 (128, 192 or 320 kbps), M4A, OPUS, WAV or FLAC. Fast, free and with title tags. Paste a link and download the audio.",
        "h1": "YouTube to MP3", "accent": "up to 320 kbps",
        "sub": "Turn any YouTube video, song or podcast into an audio file. Choose MP3, M4A, OPUS, WAV or FLAC, with title and artist tags added automatically.",
        "example": "https://youtu.be/…",
        "points": ["MP3 at 128, 192 or 320 kbps", "Original-quality M4A or OPUS without re-encoding loss",
                   "Lossless WAV and FLAC for editing", "Works for music, podcasts, lectures and SoundCloud too"],
        "faq": [("How do I convert YouTube to MP3?", "Paste the YouTube link, press Play, open the Audio tab in the download panel and pick MP3 320 kbps (or any other format)."),
                ("Which audio format is best?", "MP3 320 kbps works everywhere. M4A/OPUS keep the original quality and are smaller. WAV/FLAC are best for audio editing."),
                ("YouTube se MP3 kaise banaye?", "Link paste karein, Play dabayein, Download → Audio tab kholein aur MP3 320 kbps chunein. File seedhe aapke device mein save ho jaayegi.")]},
    "youtube-transcript": {
        "name": "YouTube Transcript Generator",
        "title": "YouTube Transcript Generator – Copy or Download Text",
        "desc": "Get the full transcript of any YouTube video as text, with clickable timestamps. Copy it or download TXT, SRT or VTT. Videos without captions can be transcribed with AI.",
        "h1": "YouTube Transcript", "accent": "text, SRT & AI summary",
        "sub": "Read, search and copy the transcript of any video. Click a line to jump to that moment. No captions? Generate them with AI speech-to-text.",
        "example": "https://www.youtube.com/watch?v=…",
        "points": ["Transcript in every caption language the video has", "Search inside the transcript and jump to any line",
                   "Download as TXT (with or without timestamps), SRT or VTT", "AI summary with key points and a timestamped outline"],
        "faq": [("How do I get a YouTube transcript?", "Paste the video link and press Play. Open the Transcript tab under the player and choose a language."),
                ("What if the video has no subtitles?", "Use “Generate with AI”. Speech-to-text runs on the server and creates a transcript you can read, download and use as captions."),
                ("Can I summarize a YouTube video?", "Yes. The AI summary tab gives a TL;DR, key points and an outline with timestamps.")]},
    "instagram-reel-downloader": {
        "name": "Instagram Reel Downloader",
        "title": "Instagram Reel & Video Downloader – HD MP4",
        "desc": "Download Instagram Reels, IGTV and video posts in HD MP4, or save the audio as MP3. Paste the Instagram link and watch or download instantly.",
        "h1": "Instagram Reel Downloader", "accent": "HD MP4 & MP3",
        "sub": "Paste a link to a Reel or video post from a public account. Watch it here or save it in the best quality Instagram provides.",
        "example": "https://www.instagram.com/reel/…",
        "points": ["Reels, video posts and IGTV", "Original HD quality MP4", "Extract the audio of a Reel as MP3", "No Instagram app or login needed for you"],
        "faq": [("Can I download Instagram Reels in HD?", "Yes. LinkBox saves the highest quality Instagram serves for that Reel, usually 720p–1080p MP4."),
                ("Does it work for private accounts?", "No. Only public posts can be opened. Private content stays private."),
                ("Instagram reel download kaise kare?", "Reel ke ⋯ menu se “Copy link” karein, yahan paste karein aur Download dabayein.")]},
    "facebook-video-downloader": {
        "name": "Facebook Video Downloader",
        "title": "Facebook Video Downloader – HD & SD MP4, Reels",
        "desc": "Download public Facebook videos and Reels in HD or SD MP4, or convert them to MP3. Paste the Facebook video link to watch or save it.",
        "h1": "Facebook Video Downloader", "accent": "HD MP4 & Reels",
        "sub": "Works with public Facebook videos, Reels and watch links. Stream them here or save them as MP4 or MP3.",
        "example": "https://www.facebook.com/watch?v=…",
        "points": ["Public videos, Reels and fb.watch links", "HD and SD quality", "MP3 audio extraction", "Fast in-browser preview"],
        "faq": [("How do I download a Facebook video?", "Click Share → Copy link on the video, paste it here and choose a quality in the download panel."),
                ("Why does a Facebook video not open?", "Videos shared only with friends or groups are private and can't be downloaded. Use public videos."),
                ("Facebook video download kaise kare?", "Video ka link copy karein, LinkBox par paste karein, aur HD ya SD quality chunkar download karein.")]},
    "twitter-video-downloader": {
        "name": "Twitter (X) Video Downloader",
        "title": "Twitter / X Video Downloader – Save X Videos & GIFs",
        "desc": "Download videos and GIFs from X (Twitter) posts in the best quality as MP4. Paste the post link to watch or save it.",
        "h1": "X / Twitter Video Downloader", "accent": "MP4 & GIFs",
        "sub": "Paste the link of any public X (Twitter) post that has a video or GIF, and pick the resolution you want.",
        "example": "https://x.com/user/status/…",
        "points": ["Every resolution X provides", "Animated GIFs saved as MP4", "Works with x.com and twitter.com links", "Audio-only MP3 option"],
        "faq": [("How do I download a video from X (Twitter)?", "Tap Share → Copy link on the post, paste it here and press Play or Download."),
                ("Can I download GIFs from Twitter?", "Yes. X stores GIFs as short MP4 videos, which you can download directly.")]},
    "tiktok-video-downloader": {
        "name": "TikTok Video Downloader",
        "title": "TikTok Video Downloader – MP4 & MP3",
        "desc": "Download TikTok videos as MP4 or save the sound as MP3. Paste the TikTok link to watch or download.",
        "h1": "TikTok Video Downloader", "accent": "MP4 & MP3",
        "sub": "Paste a TikTok video link to watch it here or save it as MP4. You can also keep just the sound as MP3.",
        "example": "https://www.tiktok.com/@user/video/…",
        "points": ["MP4 video in the best available quality", "Sound/music as MP3", "Works with short vm.tiktok.com links", "No app needed"],
        "faq": [("How do I download a TikTok video?", "Tap Share → Copy link in TikTok, paste it here and press Download."),
                ("Why doesn't TikTok work in my country?", "TikTok is blocked in some countries (for example India), so the server can't reach it there. The site owner can add a proxy in Settings.")]},
    "terabox-video-player": {
        "name": "TeraBox Video Player",
        "title": "TeraBox Video Player Online – Watch & Download TeraBox Links",
        "desc": "Play TeraBox share links online without the app, or download the file. Supports terabox.com, 1024terabox and teraboxapp links, including folders.",
        "h1": "TeraBox Video Player", "accent": "watch without the app",
        "sub": "Paste a TeraBox share link to stream the video right in your browser, with a seek bar, speed control and subtitles. You can also download the file.",
        "example": "https://www.terabox.com/s/1…",
        "points": ["terabox.com, 1024terabox.com, teraboxapp.com and more", "Shared folders: pick the video from a list",
                   "Stream online with the full player, no app or login", "Direct download of the original file"],
        "faq": [("How do I play a TeraBox link online?", "Copy the TeraBox share link, paste it here and press Play. The video streams in the browser."),
                ("Can I download from TeraBox without the app?", "Yes. After the link opens, use Download to save the original file."),
                ("TeraBox video kaise chalaye bina app ke?", "TeraBox share link yahan paste karein aur Play dabayein. Video browser mein hi chal jaayega, app ki zarurat nahi."),
                ("Why does a TeraBox link fail?", "The share may be deleted, expired or password-protected. TeraBox also changes its website often; if it breaks, try again later.")]},
    "pinterest-video-downloader": {
        "name": "Pinterest Video Downloader",
        "title": "Pinterest Video Downloader – Save Video Pins as MP4",
        "desc": "Download Pinterest video pins and idea pins as MP4. Paste the pin link to watch or save it in HD.",
        "h1": "Pinterest Video Downloader", "accent": "video pins as MP4",
        "sub": "Paste the link of a Pinterest video pin and save it in the best quality available.",
        "example": "https://www.pinterest.com/pin/…",
        "points": ["Video pins and idea pins", "pin.it short links", "HD MP4", "Clear message for photo-only pins"],
        "faq": [("How do I download a Pinterest video?", "Open the pin, copy its link (Share → Copy link), paste it here and press Download."),
                ("Why does it say the pin has no video?", "That pin is a photo. Only pins with a video can be downloaded.")]},
    "reddit-video-downloader": {
        "name": "Reddit Video Downloader",
        "title": "Reddit Video Downloader – With Sound, MP4",
        "desc": "Download Reddit videos with sound as MP4. LinkBox joins Reddit's separate video and audio streams for you automatically.",
        "h1": "Reddit Video Downloader", "accent": "with sound",
        "sub": "Reddit stores video and audio separately. LinkBox joins them, so your download always has sound.",
        "example": "https://www.reddit.com/r/…/comments/…",
        "points": ["Video + audio merged automatically", "All available resolutions", "v.redd.it links", "MP3 audio option"],
        "faq": [("Why do Reddit downloads have no sound elsewhere?", "Reddit serves audio as a separate stream. LinkBox downloads both and merges them into one MP4."),
                ("How do I download a Reddit video?", "Copy the post link, paste it here, choose a quality and download.")]},
    "vimeo-downloader": {
        "name": "Vimeo Downloader",
        "title": "Vimeo Video Downloader – HD MP4",
        "desc": "Download public Vimeo videos in HD MP4 or stream them with a pro player. Paste the Vimeo link to start.",
        "h1": "Vimeo Downloader", "accent": "HD MP4",
        "sub": "Paste a link to a public Vimeo video to watch it here or download it in HD.",
        "example": "https://vimeo.com/…",
        "points": ["Up to 4K where available", "Subtitles when the creator added them", "MP4 or MKV", "Audio-only MP3"],
        "faq": [("Can I download any Vimeo video?", "Only public videos. Videos the creator protected with a password or privacy settings can't be downloaded."),
                ("How do I download from Vimeo?", "Copy the video URL, paste it here and pick a quality.")]},
    "dailymotion-downloader": {
        "name": "Dailymotion Downloader",
        "title": "Dailymotion Video Downloader – MP4 in HD",
        "desc": "Download Dailymotion videos in HD MP4 or MP3. Paste the link to watch or save.",
        "h1": "Dailymotion Downloader", "accent": "HD MP4",
        "sub": "Paste a Dailymotion link to stream it or download it in the quality you like.",
        "example": "https://www.dailymotion.com/video/…",
        "points": ["All Dailymotion qualities", "dai.ly short links", "MP4 and MP3", "Built-in player with speed control"],
        "faq": [("How do I download a Dailymotion video?", "Paste the video URL here, press Play and choose a quality in the download panel.")]},
    "soundcloud-downloader": {
        "name": "SoundCloud Downloader",
        "title": "SoundCloud Downloader – Save Tracks as MP3",
        "desc": "Download SoundCloud tracks as MP3 or M4A, or listen with the built-in player. Paste the track link to start.",
        "h1": "SoundCloud Downloader", "accent": "MP3 & M4A",
        "sub": "Paste a SoundCloud track link to listen here or save it as MP3/M4A with title and artist tags.",
        "example": "https://soundcloud.com/artist/track",
        "points": ["MP3 up to 320 kbps", "Original M4A/OPUS", "Cover art preview", "Title & artist tags"],
        "faq": [("Can I download SoundCloud songs as MP3?", "Yes, for tracks that are publicly playable. Open the Audio tab and choose MP3.")]},
    "m3u8-player": {
        "name": "M3U8 Player Online",
        "title": "M3U8 Player Online – Play HLS Streams & Download as MP4",
        "desc": "Play .m3u8 (HLS) streams online in your browser and download them as a single MP4 file. Free online HLS player with quality switching.",
        "h1": "M3U8 Player Online", "accent": "HLS → MP4",
        "sub": "Paste an .m3u8 (HLS) playlist URL to play it instantly, switch qualities, and save the whole stream as one MP4.",
        "example": "https://example.com/stream/master.m3u8",
        "points": ["Master and media playlists", "Quality switching for multi-bitrate streams", "Download the stream as MP4", "Subtitles in the playlist are supported"],
        "faq": [("What is an M3U8 file?", "It's a playlist used by HLS video streaming. It points to many small video pieces that play one after another."),
                ("How do I convert M3U8 to MP4?", "Paste the .m3u8 URL, open the download panel and choose a quality. LinkBox joins the pieces into one MP4.")]},
    "online-video-player": {
        "name": "Online Video Player",
        "title": "Online Video Player – Play Any Video Link in Your Browser",
        "desc": "Play any video URL online: MP4, WebM, M3U8 or links from 1,700+ websites. A VLC-style player with speed, subtitles, quality, zoom, snapshots and PiP.",
        "h1": "Online Video Player", "accent": "for any link",
        "sub": "A VLC-style player in your browser. Paste a video link from almost any site, or a direct .mp4/.m3u8 file, and it just plays.",
        "example": "https://…/video.mp4",
        "points": ["Speed 0.25×–4×, volume boost up to 200%", "Subtitles with style settings", "Aspect ratio, zoom, loop, snapshots, picture-in-picture",
                   "Resume where you left off, even after closing the browser"],
        "faq": [("Which links can it play?", "Direct video files (.mp4, .webm, .m3u8) and pages from 1,700+ sites like YouTube, X, Vimeo, TED, Dailymotion and more."),
                ("Does it remember where I stopped?", "Yes. Reopen the video and it offers to resume, or start over.")]},
    "video-to-mp3": {
        "name": "Video to MP3 Converter",
        "title": "Video to MP3 Converter Online – From Any Link",
        "desc": "Convert any online video to MP3, M4A, OPUS, WAV or FLAC. Paste a link from YouTube, Instagram, Facebook, X and more, and download the audio.",
        "h1": "Video to MP3 Converter", "accent": "from any link",
        "sub": "Paste a video link from almost any site and turn it into an audio file in the format you need.",
        "example": "https://…",
        "points": ["MP3 128/192/320 kbps", "M4A and OPUS original quality", "WAV and FLAC lossless", "Metadata tags included"],
        "faq": [("How do I convert a video to MP3?", "Paste the video link, press Play, then choose MP3 in the Audio tab of the download panel."),
                ("Video se audio kaise nikale?", "Video ka link paste karein, Download → Audio tab mein MP3 ya WAV chunein.")]},
    "ai-video-summarizer": {
        "name": "AI Video Summarizer",
        "title": "AI Video Summarizer – Summarize Any Video in Seconds",
        "desc": "Summarize YouTube and other videos with AI: TL;DR, key points and a timestamped outline, in English or Hindi. Works from captions or AI speech-to-text.",
        "h1": "AI Video Summarizer", "accent": "TL;DR in seconds",
        "sub": "Paste a video link and get a short summary, key points and an outline with timestamps, in English or हिंदी.",
        "example": "https://www.youtube.com/watch?v=…",
        "points": ["TL;DR, key points and clickable outline", "English or Hindi summaries", "Uses the captions, or AI speech-to-text when there are none", "Read the full transcript too"],
        "faq": [("How does the AI summary work?", "LinkBox reads the video's transcript and Claude writes a short summary with the main points and timestamps."),
                ("Can I get the summary in Hindi?", "Yes. Choose हिंदी before generating the summary.")]},
    "subtitle-downloader": {
        "name": "Subtitle Downloader",
        "title": "Subtitle Downloader – Get SRT, VTT & TXT From Video Links",
        "desc": "Download subtitles and closed captions from YouTube, TED, Vimeo and more as SRT, VTT or TXT, in every available language.",
        "h1": "Subtitle Downloader", "accent": "SRT, VTT & TXT",
        "sub": "Paste a video link to see every caption language it has, then download them as SRT, VTT or plain text.",
        "example": "https://www.ted.com/talks/…",
        "points": ["All available languages, including auto-generated ones", "SRT, VTT and TXT", "Preview captions in the player first", "AI captions for videos that have none"],
        "faq": [("How do I download subtitles from YouTube?", "Paste the link, open Download → Subtitles and pick a language. Choose SRT for most video players."),
                ("SRT or VTT, which should I use?", "SRT works in almost every video player. VTT is the web format used in browsers.")]},
}

LEGAL = {
    "privacy": ("Privacy Policy", """
<p>{site} is built to collect as little as possible.</p>
<h2>What we store</h2>
<ul><li><b>On your device:</b> your watch history, playback positions and settings are kept in your browser's local storage. Clear them any time with “Clear history”.</li>
<li><b>On the server:</b> files you ask us to prepare are stored temporarily and deleted automatically{ttl}. Links you paste are processed to find the video and are not sold or shared.</li>
<li><b>Statistics:</b> we count page views and daily visitors without cookies and without storing IP addresses.{analytics}</li></ul>
<h2>Third parties</h2>
<p>When you open a link, our server reads it with the open-source tool yt-dlp, which supports more than 1,700 websites, and contacts the website that hosts the video. AI summaries send the video transcript to Anthropic's API to generate the text.</p>
<h2>Contact</h2><p>{contact}</p>"""),
    "terms": ("Terms of Use", """
<p>By using {site} you agree to these terms.</p>
<ul><li>Use {site} only for content you own, content in the public domain or under a licence that allows it, or content you have the rights holder's permission to save.</li>
<li>Respect the terms of the websites you use. Some platforms don't allow downloading.</li>
<li>{site} doesn't host videos. It processes links you provide. We don't support DRM-protected services (Netflix, Prime Video, Disney+ and similar).</li>
<li>The service is provided “as is”, without warranty. We may limit or block use that harms the service or others.</li></ul>
<p>Questions? {contact}</p>"""),
    "dmca": ("Copyright / DMCA", """
<p>{site} does not host, store long-term, or index any video. Files are processed on request and deleted automatically{ttl}.</p>
<p>If you believe your copyrighted work is being misused through this service, send a notice with: the work, the URL(s) involved, your contact details, and a statement that you are the rights holder or authorized to act for them. We will block those URLs promptly.</p>
<p>{contact}</p>"""),
}

_BUILD = time.strftime("%Y-%m-%d", time.gmtime())
_TEMPLATE_CACHE: dict[str, str] = {}


def _template() -> str:
    path = config.WEB_DIR / "index.html"
    mtime = str(path.stat().st_mtime)
    if _TEMPLATE_CACHE.get("m") != mtime:
        _TEMPLATE_CACHE["t"] = path.read_text(encoding="utf-8")
        _TEMPLATE_CACHE["m"] = mtime
    return _TEMPLATE_CACHE["t"]


def _contact_html() -> str:
    if config.CONTACT:
        return f'Contact: <a href="mailto:{E(config.CONTACT)}">{E(config.CONTACT)}</a>'
    return ('Contact the site owner on GitHub: '
            '<a href="https://github.com/Zishaniitm" rel="noopener me">github.com/Zishaniitm</a>.')


def _analytics_head() -> str:
    out = []
    if config.GSC_VERIFY:
        out.append(f'<meta name="google-site-verification" content="{E(config.GSC_VERIFY)}">')
    if config.BING_VERIFY:
        out.append(f'<meta name="msvalidate.01" content="{E(config.BING_VERIFY)}">')
    if config.GA_ID:
        gid = E(config.GA_ID)
        out.append(f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>'
                   f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}"
                   f"gtag('js',new Date());gtag('config','{gid}');</script>")
    if config.PLAUSIBLE_DOMAIN:
        out.append(f'<script defer data-domain="{E(config.PLAUSIBLE_DOMAIN)}" src="{E(config.PLAUSIBLE_SRC)}"></script>')
    if config.CF_BEACON:
        token = json.dumps({"token": config.CF_BEACON})
        out.append(f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" data-cf-beacon='{E(token)}'></script>")
    return "\n  ".join(out)


def _ld(obj: dict) -> str:
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def _hero(page: dict | None) -> str:
    h1 = E(page["h1"]) if page else "Paste any link."
    accent = E(page["accent"]) if page else "Watch it. Save it."
    sub = E(page["sub"]) if page else ("YouTube, Instagram, TeraBox, X, Facebook and 1,700+ more sites. Verified in seconds, "
                                       "streamed in HD with a pro player, converted or downloaded in the exact quality you want.")
    return f"""<section class="hero"><span class="eyebrow"><span>FREE</span><span>NO SIGN-UP</span><span>1,700+ SITES</span></span>
    <h1>{h1}<br><span>{accent}</span></h1><p class="sub">{sub}</p>
    <form class="paste"><span class="lead"></span><input placeholder="Paste a video link here…" aria-label="Video link"><button class="btn-primary" type="button">Play</button></form></section>"""


def _tool_links(current: str) -> str:
    items = "".join(f'<li><a href="/{slug}"{" aria-current=page" if slug == current else ""}>{E(p["name"])}</a></li>'
                    for slug, p in PAGES.items())
    return f'<nav class="tools-nav" aria-label="All tools"><h2>All {E(config.SITE_NAME)} tools</h2><ul>{items}</ul></nav>'


def _body(slug: str, page: dict | None) -> str:
    if page:
        steps = [("Copy the link", f"Copy the address of the video. Example: <code>{E(page['example'])}</code>"),
                 ("Paste it above", "Paste it into the box and press <b>Play</b>. The link is verified in a few seconds."),
                 ("Watch or download", "Watch it in the player, or open <b>Download</b> to pick a quality, MP3, subtitles or the transcript.")]
        faqs = page["faq"]
        points = page["points"]
        intro = f"<h2>How to use the {E(page['name'])}</h2>"
    else:
        steps = [("Copy any video link", "From YouTube, Instagram, TeraBox, X, Facebook, Vimeo, TikTok, Reddit, a direct .mp4 or an .m3u8 stream."),
                 ("Paste it above", "Press <b>Play</b>. LinkBox checks the link and finds every quality the site offers."),
                 ("Watch, convert or download", "Stream it with a VLC-style player, download MP4/MKV in any resolution, convert to MP3/WAV/FLAC, or get the transcript and an AI summary.")]
        faqs = [("Is LinkBox free?", "Yes. No sign-up, no watermark."),
                ("Which sites are supported?", "More than 1,700, including YouTube, Instagram, Facebook, X (Twitter), TikTok, TeraBox, Pinterest, Reddit, Vimeo, Dailymotion, SoundCloud and TED, plus direct video and HLS links."),
                ("Can I convert a video to MP3?", "Yes. Every video can be saved as MP3, M4A, OPUS, WAV or FLAC."),
                ("Can I get a transcript or summary?", "Yes. Open the Transcript tab under the player. Videos without captions can be transcribed with AI, and any transcript can be summarized."),
                ("Video download kaise kare?", "Video ka link copy karke yahan paste karein, Play dabayein, aur Download se quality ya MP3 chunein."),
                ("Can I download Netflix or Prime Video?", "No. Those services use DRM encryption. LinkBox doesn't bypass DRM.")]
        points = ["Up to 4K/8K and HDR, MP4 or MKV", "MP3, M4A, OPUS, WAV, FLAC audio", "Subtitles (SRT/VTT/TXT), transcripts and AI summaries",
                  "Resume playback, speed, volume boost, PiP, snapshots"]
        intro = "<h2>How LinkBox works</h2>"
    steps_html = "".join(f"<li><b>{t}</b><span>{d}</span></li>" for t, d in steps)
    points_html = "".join(f"<li>{E(p)}</li>" for p in points)
    faq_html = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in faqs)
    return f"""<section class="seo-content" id="about">
  <div class="seo-grid">
    <div>{intro}<ol class="seo-steps">{steps_html}</ol></div>
    <div><h2>What you get</h2><ul class="seo-points">{points_html}</ul></div>
  </div>
  <h2>Frequently asked questions</h2><div class="faq">{faq_html}</div>
  {_tool_links(slug)}
  <p class="seo-note">Only download videos you own or have permission to save. DRM-protected services aren't supported.
  <a href="/terms">Terms</a> · <a href="/privacy">Privacy</a> · <a href="/dmca">Copyright</a></p>
</section>"""


def render(slug: str, base_url: str) -> str | None:
    base = config.SITE_URL or base_url.rstrip("/")
    site = config.SITE_NAME
    page = PAGES.get(slug)
    legal = LEGAL.get(slug)
    if slug and not page and not legal:
        return None
    url = f"{base}/{slug}" if slug else f"{base}/"

    if legal:
        name, body = legal
        title, desc = f"{name} – {site}", f"{name} of {site}."
        ttl = f" after {int(config.FILE_TTL_HOURS)} hours" if config.FILE_TTL_HOURS else ""
        analytics = " If analytics are enabled, an aggregate analytics service may also be used." if (
            config.GA_ID or config.PLAUSIBLE_DOMAIN or config.CF_BEACON) else ""
        content = body.format(site=E(site), ttl=ttl, analytics=analytics, contact=_contact_html())
        hero = f'<section class="legal"><h1>{E(name)}</h1>{content}<p><a class="btn" href="/">← Back to {E(site)}</a></p></section>'
        seo_body = ""
        lds = [_ld({"@context": "https://schema.org", "@type": "WebPage", "name": name, "url": url})]
        page_js = {"slug": slug, "legal": True}
    else:
        if page:
            title = page["title"] if len(page["title"]) + len(site) > 62 else f"{page['title']} | {site}"
            desc = page["desc"]
            faqs = page["faq"]
        else:
            title = f"{site} – Video Downloader, Online Player, MP3 Converter & AI Transcripts"
            desc = ("Paste any video link from YouTube, Instagram, TeraBox, Facebook, X, TikTok and 1,700+ sites. "
                    "Watch instantly, download in 4K/1080p MP4, convert to MP3, get subtitles, transcripts and AI summaries. Free.")
            faqs = []
        hero = _hero(page)
        seo_body = _body(slug, page)
        app_ld = {"@context": "https://schema.org", "@type": "WebApplication", "name": page["name"] if page else site,
                  "url": url, "description": desc, "applicationCategory": "MultimediaApplication",
                  "operatingSystem": "Any (web browser)", "browserRequirements": "Requires JavaScript",
                  "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}}
        lds = [_ld(app_ld)]
        if not page:
            lds.append(_ld({"@context": "https://schema.org", "@type": "WebSite", "name": site, "url": f"{base}/"}))
        else:
            lds.append(_ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": site, "item": f"{base}/"},
                {"@type": "ListItem", "position": 2, "name": page["name"], "item": url}]}))
        if faqs:
            lds.append(_ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}))
        page_js = {"slug": slug, "h1": page["h1"], "accent": page["accent"], "sub": page["sub"],
                   "example": page["example"]} if page else {"slug": ""}

    og_img = f"{base}/img/og.png"
    head = f"""<title>{E(title)}</title>
  <meta name="description" content="{E(desc)}">
  <link rel="canonical" href="{E(url)}">
  <meta name="robots" content="index,follow,max-image-preview:large">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{E(site)}">
  <meta property="og:title" content="{E(title)}">
  <meta property="og:description" content="{E(desc)}">
  <meta property="og:url" content="{E(url)}">
  <meta property="og:image" content="{E(og_img)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{E(title)}">
  <meta name="twitter:description" content="{E(desc)}">
  <meta name="twitter:image" content="{E(og_img)}">
  {"".join(lds)}
  <script>window.LF_PAGE={json.dumps(page_js, ensure_ascii=False).replace("</", "<\\/")};</script>
  {_analytics_head()}"""
    out = _template()
    out = out.replace("<!--SEO_HEAD-->", head).replace("<!--HERO-->", hero).replace("<!--SEO_BODY-->", seo_body)
    return out


def not_found_page(base_url: str) -> str:
    out = render("", base_url) or ""
    out = out.replace('<meta name="robots" content="index,follow,max-image-preview:large">',
                      '<meta name="robots" content="noindex">')
    return out


def sitemap(base_url: str) -> str:
    base = config.SITE_URL or base_url.rstrip("/")
    urls = [("", "1.0", "daily")] + [(s, "0.9", "weekly") for s in PAGES] + [(s, "0.2", "yearly") for s in LEGAL]
    rows = "".join(f"<url><loc>{E(base)}/{s}</loc><lastmod>{_BUILD}</lastmod><changefreq>{c}</changefreq>"
                   f"<priority>{p}</priority></url>" for s, p, c in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>'


def robots(base_url: str) -> str:
    base = config.SITE_URL or base_url.rstrip("/")
    return f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {base}/sitemap.xml\n"
