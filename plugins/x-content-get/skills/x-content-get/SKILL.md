---
name: x-content-get
description: >-
  Fetch the actual content of a SPECIFIC x.com / twitter.com post — its full text,
  author, media URLs, embedded video, and a whisper transcript of that video — without
  the paid X API, login, or cookies. Use this whenever the user pastes an x.com or
  twitter.com status URL and wants to read it, quote it, save it, download its video/GIF,
  or transcribe the video, AND whenever WebFetch on an x.com URL fails (402/blocked) or
  returns nothing. Triggers on "get this tweet", "download this X video", "what does this
  post say", "transcribe this twitter video", "grab the text from this x.com link". This
  is for ONE known post; for searching X or summarizing trends across many posts, use the
  x-search skill instead.
---

# x-content-get

Pull content out of a single X (Twitter) post when the normal path doesn't work.
Plain `WebFetch` on `x.com` usually fails (HTTP 402 / JS wall), and the official API
costs $200+/month. This skill uses free public mirrors and direct media links instead.

## When to reach for this

- The user gives an `x.com/.../status/<id>` (or `twitter.com/...`) link and wants the
  text, the video, or a transcript.
- `WebFetch` on an X URL returned 402 / empty / a login wall.
- You need the *verbatim* post text as a citable source (mirrors return the real text,
  not a summary).

For searching across X, analyzing trends, or summarizing many accounts/posts, use a
search-oriented skill (e.g. a Grok-backed `x-search`) — that's a different job. This
skill is about extracting one specific post you already have the URL for.

## The fast path: `scripts/x_get.py`

One self-contained script does everything. It needs only Python stdlib for text/media
and video download; transcription pulls `openai-whisper` on demand via `uvx`.

```bash
XGET="${CLAUDE_PLUGIN_ROOT}/skills/x-content-get/scripts/x_get.py"

# Text + author + date + media URLs (human readable)
python "$XGET" "https://x.com/<user>/status/<id>"

# Raw JSON (pipe into jq for specific fields)
python "$XGET" <id> --json | jq -r '.tweet.text'

# Download the post's video into ./out/
python "$XGET" "<url>" --download-video ./out

# Download AND transcribe the video (full audio transcript, not caption scraping)
python "$XGET" "<url>" --transcribe --whisper-model small --language en

# Read the post AND its thread/replies as Markdown (via Jina Reader)
python "$XGET" "<url>" --via jina
```

The default (`mirror`) path tries `api.fxtwitter.com` first and falls back to
`api.vxtwitter.com`, so a single mirror outage doesn't break it. Accepts either a full URL
or a bare status id.

## Two paths — pick by what you need

- **`mirror` (default)** — fx/vx JSON: **verbatim** post text + **direct media URLs**, so
  this is the path for an exact citation or for downloading/transcribing the video. Focused
  on the single post.
- **`--via jina`** — Jina Reader renders the page and returns Markdown, capturing the
  **surrounding thread/replies** (and it works on non-X URLs too). Best for *reading* the
  conversation; it does **not** hand back a downloadable MP4 or transcribe audio. Optional
  `JINA_API_KEY` (env var) raises the rate limit; no key works but is throttled.

Both avoid hitting `x.com` directly (the request goes to `r.jina.ai` / `api.fxtwitter.com`),
which is why they get past tools that block x.com. Good combo: read context with `--via
jina`, then pull the exact text/media with the default mirror path. See
`references/jina-thread-reading.md` for details.

## How it works (so you can debug or do it by hand)

The whole trick is replacing `x.com` with a free mirror host that returns JSON:

```bash
curl "https://api.fxtwitter.com/i/status/<id>"   # rich JSON: .tweet.text, .tweet.media.all[].url
curl "https://api.vxtwitter.com/i/status/<id>"   # simpler JSON: .text, .mediaURLs[]
```

`.tweet.media.all[].url` (fxtwitter) / `.mediaURLs[]` (vxtwitter) is the **direct MP4
link** — download it with `curl -L` or feed the post URL to `yt-dlp`. X videos rarely
carry caption tracks, so for a real transcript you download the audio/video and run
whisper, which is exactly what `--transcribe` automates.

When you need more detail (all mirror fields, yt-dlp options, whisper model tradeoffs,
the current liveness of each method, or manual fallbacks like Nitter forks), read:

- `references/fetch-x-content.md` — every way to get post text + media, with field maps
  and `jq` recipes, plus a 2026 liveness table of which mirrors/tools still work.
- `references/download-video.md` — downloading video (direct link / yt-dlp) and
  transcribing with whisper, including audio extraction with ffmpeg.
- `references/jina-thread-reading.md` — reading a post + its thread/replies via Jina
  Reader (`r.jina.ai`), rate limits / `JINA_API_KEY`, and when to prefer it over fx/vx.

## Good practice

When you save fetched media for the user, drop a small sidecar next to it recording the
post URL, the direct media link, and the date fetched (e.g. `<file>.source.md`). These
mirrors are unofficial and can change; provenance keeps the artifact trustworthy later.
