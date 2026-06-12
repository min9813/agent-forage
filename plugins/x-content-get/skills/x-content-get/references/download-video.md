# Downloading + transcribing an X post's video

## Step 1: get the direct video link

Use the fxtwitter/vxtwitter JSON (see `fetch-x-content.md`) to read `media[].url`
(`https://video.twimg.com/.../*.mp4`):

```bash
VIDEO_URL=$(curl -s "https://api.fxtwitter.com/i/status/{id}" \
  | jq -r '.tweet.media.all[] | select(.type=="video") | .url')
```

When multiple resolutions exist, the path encodes it
(`amplify_video/.../vid/avc1/{WxH}/...mp4`); pick the largest MP4, or use the HLS
`.m3u8` from `formats[]` via yt-dlp for the best quality.

## Step 2: download

```bash
# direct link, no dependencies
curl -L -o video.mp4 "$VIDEO_URL"
file video.mp4   # "ISO Media, MP4 ..." == success

# or yt-dlp (robust; handles HLS and any caption track that exists)
yt-dlp -f best -o "%(id)s.%(ext)s" "https://x.com/{user}/status/{id}"
```

`yt-dlp` not installed? Use `uvx yt-dlp ...` or `pipx install yt-dlp`.

## Step 3: transcribe (X videos usually have no captions)

X almost never ships caption tracks, so transcribe the audio:

```bash
# openai-whisper via uvx (no install needed); models: tiny/base/small/medium/large-v3
uvx --from openai-whisper whisper video.mp4 \
  --language en --model small --output_format txt --output_dir ./transcript
```

- Need raw audio first? `ffmpeg -i video.mp4 -ar 16000 -ac 1 audio.wav`
- ~5 min of audio: `small` finishes in tens of seconds to a couple minutes on CPU.
  Use `medium`/`large-v3` when accuracy matters more than speed.

> The `scripts/x_get.py --transcribe` flag automates steps 1–3.

## Worked example

```bash
# 1. direct link
curl -s "https://api.fxtwitter.com/liquidai/status/2063658222121054643" \
  | jq -r '.tweet.media.all[0].url'
# -> https://video.twimg.com/amplify_video/2063657994487787520/vid/avc1/1920x1080/X-W1mcgRc48XGZpA.mp4?tag=27

# 2. download (33 MB / 290.9 s / 1920x1080)
curl -L -o interview.mp4 "<url-from-step-1>"

# 3. transcribe
uvx --from openai-whisper whisper interview.mp4 --language en --model small \
  --output_format txt --output_dir ./transcript
```
