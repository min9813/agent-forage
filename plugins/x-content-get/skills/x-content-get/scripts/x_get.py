#!/usr/bin/env python3
"""x_get.py — Fetch content from an x.com (Twitter) post without the paid API.

Two complementary paths, both of which avoid hitting x.com directly:

  * mirror (default) — fxtwitter/vxtwitter JSON: verbatim text + DIRECT media URLs,
    so you can download the video and transcribe it. Single-status focused.
  * jina (--via jina) — Jina Reader (r.jina.ai) renders the page and returns Markdown,
    capturing the surrounding THREAD/replies and image context. Best for reading;
    it does not hand back a downloadable MP4.

No API key, login, or cookies required (an optional JINA_API_KEY raises Jina's
rate limit but is not needed).

Examples
--------
    # text + metadata + media URLs (human readable)
    python x_get.py https://x.com/liquidai/status/2063658222121054643

    # raw mirror JSON (for piping into jq)
    python x_get.py 2063658222121054643 --json

    # download the post's video into a directory
    python x_get.py <url> --download-video ./out

    # download AND transcribe (needs `uvx`; pulls openai-whisper on demand)
    python x_get.py <url> --transcribe --whisper-model small --language en

    # read the post AND its thread/replies as Markdown (via Jina Reader)
    python x_get.py <url> --via jina
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

FX_API = "https://api.fxtwitter.com/i/status/{id}"
VX_API = "https://api.vxtwitter.com/i/status/{id}"
JINA_READER = "https://r.jina.ai/"
UA = "Mozilla/5.0 (x-content-get)"


def extract_id(url_or_id: str) -> str:
    """Pull the numeric status id out of an x.com/twitter.com URL (or accept a bare id)."""
    m = re.search(r"status/(\d+)", url_or_id)
    if m:
        return m.group(1)
    if url_or_id.strip().isdigit():
        return url_or_id.strip()
    raise SystemExit(f"Could not find a status id in: {url_or_id!r}")


def to_post_url(url_or_id: str) -> str:
    """Return a full post URL — Jina needs a real URL, not a bare status id."""
    s = url_or_id.strip()
    if s.startswith(("http://", "https://")):
        return s
    if s.isdigit():
        return f"https://x.com/i/status/{s}"
    return s


def http_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_via_jina(url_or_id: str) -> str:
    """Read the post and its rendered thread/replies as Markdown via Jina Reader.

    Jina renders the page server-side, so unlike the fx/vx single-status API this
    captures the surrounding thread and image context — the trick that lets an agent
    read a whole reply chain. An optional JINA_API_KEY (env var) raises the rate
    limit; without it the free endpoint works but is throttled (~20 req/min by IP).
    """
    headers = {"User-Agent": UA, "X-Return-Format": "markdown"}
    key = os.environ.get("JINA_API_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(JINA_READER + to_post_url(url_or_id), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        hint = ""
        if e.code in (401, 402, 429, 451):
            hint = (
                "\nJina is throttling/blocking anonymous access (its shared pool gets "
                "rate-limited on x.com). Set JINA_API_KEY for a dedicated quota, or drop "
                "--via jina to use the mirror path for the post's verbatim text + media."
            )
        raise SystemExit(f"Jina Reader HTTP {e.code}: {body}{hint}")


def fetch(status_id: str):
    """Normalized post dict via fxtwitter, falling back to vxtwitter if it fails.

    Two independent mirrors are tried because either can go down without notice;
    if both fail we surface both errors so the caller can see what happened.
    """
    try:
        data = http_json(FX_API.format(id=status_id))
        t = data["tweet"]
        media = (t.get("media") or {}).get("all", []) or []
        return {
            "source": "fxtwitter",
            "url": t.get("url"),
            "text": t.get("text", ""),
            "author": (t.get("author") or {}).get("screen_name"),
            "name": (t.get("author") or {}).get("name"),
            "created_at": t.get("created_at"),
            "views": t.get("views"),
            "likes": t.get("likes"),
            "media": [
                {
                    "type": m.get("type"),
                    "url": m.get("url"),
                    "duration": m.get("duration"),
                    "width": m.get("width"),
                    "height": m.get("height"),
                }
                for m in media
            ],
            "raw": data,
        }
    except Exception as e_fx:
        try:
            data = http_json(VX_API.format(id=status_id))
            media = data.get("media_extended", []) or []
            return {
                "source": "vxtwitter",
                "url": data.get("tweetURL"),
                "text": data.get("text", ""),
                "author": data.get("user_screen_name"),
                "name": data.get("user_name"),
                "created_at": data.get("date"),
                "views": None,
                "likes": data.get("likes"),
                "media": [
                    {
                        "type": m.get("type"),
                        "url": m.get("url"),
                        "duration": ((m.get("duration_millis") or 0) / 1000) or None,
                        "width": (m.get("size") or {}).get("width"),
                        "height": (m.get("size") or {}).get("height"),
                    }
                    for m in media
                ],
                "raw": data,
            }
        except Exception as e_vx:
            raise SystemExit(
                f"Both mirrors failed.\n  fxtwitter: {e_fx}\n  vxtwitter: {e_vx}"
            )


def download(url: str, dest: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    return dest


def pick_video(info) -> str | None:
    for m in info["media"]:
        if m.get("type") == "video" and m.get("url"):
            return m["url"]
    return None


def transcribe(mp4: str, out_dir: str, model: str, language: str):
    """Transcribe audio with openai-whisper, fetched on demand through uvx.

    X videos almost never ship caption tracks, so the reliable path is to
    transcribe the audio rather than scrape on-screen captions.
    """
    cmd = [
        "uvx", "--from", "openai-whisper", "whisper", mp4,
        "--language", language, "--model", model,
        "--output_format", "txt", "--output_dir", out_dir,
    ]
    print(f"Transcribing with whisper ({model})…", file=sys.stderr)
    subprocess.run(cmd, check=True)
    txt = os.path.join(out_dir, os.path.splitext(os.path.basename(mp4))[0] + ".txt")
    if os.path.exists(txt):
        print(f"\n--- transcript ({txt}) ---")
        with open(txt, encoding="utf-8") as f:
            print(f.read())


def main():
    p = argparse.ArgumentParser(description="Fetch x.com post content without the paid API.")
    p.add_argument("url", help="x.com/twitter.com post URL or bare status id")
    p.add_argument("--json", action="store_true", help="print the raw mirror JSON and exit")
    p.add_argument("--download-video", metavar="DIR", nargs="?", const=".",
                   help="download the post's video to DIR (default: current dir)")
    p.add_argument("--transcribe", action="store_true",
                   help="download the video and transcribe it with whisper (implies download)")
    p.add_argument("--whisper-model", default="small",
                   help="whisper model: tiny/base/small/medium/large-v3 (default: small)")
    p.add_argument("--language", default="en", help="transcription language hint (default: en)")
    p.add_argument("--via", choices=("mirror", "jina"), default="mirror",
                   help="fetch path: 'mirror' (fx/vx JSON, verbatim text + media) or "
                        "'jina' (r.jina.ai Markdown, includes the thread/replies)")
    args = p.parse_args()

    if args.via == "jina":
        print(fetch_via_jina(args.url))
        if args.download_video is not None or args.transcribe:
            print("\n(note: --download-video/--transcribe use the mirror path; "
                  "rerun without --via jina to fetch the MP4)", file=sys.stderr)
        return

    status_id = extract_id(args.url)
    info = fetch(status_id)

    if args.json:
        print(json.dumps(info["raw"], ensure_ascii=False, indent=2))
        return

    print(f"# @{info['author']} ({info['name']})  —  {info['created_at']}")
    print(f"# {info['url']}  [via {info['source']}]")
    print()
    print(info["text"])
    if info["media"]:
        print("\n--- media ---")
        for m in info["media"]:
            extra = ""
            if m.get("duration"):
                extra = f"  ({m['duration']:.1f}s, {m.get('width')}x{m.get('height')})"
            print(f"[{m['type']}] {m['url']}{extra}")

    out_dir = args.download_video
    if args.transcribe and out_dir is None:
        out_dir = "."
    if out_dir is not None:
        vurl = pick_video(info)
        if not vurl:
            print("\n(no video found in this post)", file=sys.stderr)
            return
        os.makedirs(out_dir, exist_ok=True)
        dest = os.path.join(out_dir, f"x_{status_id}.mp4")
        print(f"\nDownloading video -> {dest}", file=sys.stderr)
        download(vurl, dest)
        size_mb = os.path.getsize(dest) / (1 << 20)
        print(f"Saved {size_mb:.1f} MB", file=sys.stderr)
        if args.transcribe:
            transcribe(dest, out_dir, args.whisper_model, args.language)


if __name__ == "__main__":
    main()
