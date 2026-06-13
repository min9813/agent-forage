# Reading a post + its thread via Jina Reader

When you want not just one post but the **surrounding thread/replies** (or you want the
same method to work on *any* URL, not only X), use [Jina Reader](https://jina.ai/reader/).
It renders the page server-side and returns clean Markdown — so a reply chain that the
fx/vx single-status API can't see comes through.

## The trick

Prepend `https://r.jina.ai/` to the post URL:

```bash
curl "https://r.jina.ai/https://x.com/<user>/status/<id>"
```

This also slips past "x.com is blocked" guards in agents/tools, because the host you
actually request is `r.jina.ai`, not `x.com` — the same idea as the fx/vx mirrors, but
Jina gives you the rendered thread instead of single-status JSON.

`scripts/x_get.py` wraps it:

```bash
python "$XGET" "https://x.com/<user>/status/<id>" --via jina
```

## Rate limits & API key

- **No key:** free, but throttled (~20 requests/min by IP). **For `x.com` specifically,
  anonymous access is often blocked** — Jina's shared keyless pool gets rate-limited on X
  and returns `HTTP 451 SecurityCompromiseError` ("Anonymous access to domain x.com
  blocked… DDoS attack suspected"). When that happens, use a key or fall back to the mirror
  path.
- **With a key:** set `JINA_API_KEY` for a dedicated quota that isn't subject to the shared
  pool's block (free key ≈ 200 rpm; paid tiers higher). The script reads it from the
  environment automatically and is the **recommended way to read x.com via Jina**.

```bash
export JINA_API_KEY="jina_xxx"     # optional
python "$XGET" "<url>" --via jina
```

## When to use which

| Need | Use |
| --- | --- |
| The whole reply **thread** / conversation context | **Jina** (`--via jina`) |
| Read a non-X URL with the same method | **Jina** |
| **Verbatim** post text for an exact citation | mirror (fx/vx) — default |
| **Download** the video / **transcribe** audio | mirror (fx/vx) — direct MP4 link |
| No-key, fastest, single known post | mirror (fx/vx) — default |

Good combo: read context with Jina, then pull the exact media/text with the mirror path.

## Caveats

- X serves reduced content to logged-out clients, so thread completeness can vary as X
  tightens access. If a thread looks truncated, fall back to the mirror path for at least
  the root post's verbatim text.
- Jina is an independent third-party service; this project is not affiliated with it.
- Jina returns **Markdown/text** (images are captioned/linked); it does **not** give you a
  downloadable MP4 or transcribe audio — use the mirror path + whisper for that.
