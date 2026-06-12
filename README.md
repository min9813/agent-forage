# 🦊 agent-forage

A [Claude Code](https://claude.com/claude-code) **plugin marketplace** of skills that send an
agent out to *forage* for knowledge — fetching, reading, and transcribing content that the
built-in tools can't reach on their own.

> The idea: give the agent ways to **go get** what it doesn't yet know, and grow from it.

## Plugins

| Plugin | What it does | External auth |
|---|---|---|
| **x-content-get** | Fetch a single `x.com` / `twitter.com` post — full text, author, media URLs, embedded video, and a **whisper transcript** of that video. | **None** (uses free public mirrors) |

## Install

```text
# 1. Add this marketplace
/plugin marketplace add min9813/agent-forage

# 2. Install a plugin
/plugin install x-content-get@agent-forage
```

Then just paste an X post URL and ask the agent to read / quote / download / transcribe it.

## x-content-get

Plain `WebFetch` on `x.com` usually fails (HTTP 402 / JS wall), and the official X API costs
$200+/month. This skill instead reads the post through free embed mirrors
(`api.fxtwitter.com`, falling back to `api.vxtwitter.com`) and downloads media via the direct
MP4 link. For video, X almost never ships caption tracks, so a real transcript is produced by
running [openai-whisper](https://github.com/openai/whisper) on the audio.

### CLI

```bash
XGET="$(...)/skills/x-content-get/scripts/x_get.py"   # ${CLAUDE_PLUGIN_ROOT} at runtime

python "$XGET" "https://x.com/<user>/status/<id>"                 # text + media URLs
python "$XGET" <id> --json | jq -r '.tweet.text'                 # raw mirror JSON
python "$XGET" "<url>" --download-video ./out                    # download the video
python "$XGET" "<url>" --transcribe --whisper-model small        # download + transcribe
```

### Requirements

- **python3** (stdlib only) — text, metadata, media URLs, and video download.
- **uvx** (optional) — only for `--transcribe`; pulls `openai-whisper` on demand.
- **ffmpeg** (optional) — only if you extract audio manually (see `references/`).

## Notes & caveats

- The mirror services (`fxtwitter` / `vxtwitter`) are **unofficial third parties**. They can
  change or go down; the script tries both and surfaces errors when neither responds.
- This fetches **public** posts only. Respect X's Terms of Service and the rights of post
  authors when saving or redistributing content.
- For *searching* across X or summarizing many posts (rather than fetching one known post),
  you want a Grok-backed search skill, not this one.

## License

MIT — see [LICENSE](LICENSE).
