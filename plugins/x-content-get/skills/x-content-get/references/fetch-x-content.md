# Fetching post text + media from x.com

How to get a post's text, author, and media URLs from an `x.com/<user>/status/<id>`
link, with no API key, login, or cookies.

## Method A: fxtwitter / vxtwitter JSON mirrors (recommended)

These are X embed-fix services. Swap the host and you get JSON back. Most stable option
as of 2026-06.

### fxtwitter (rich JSON)

```bash
curl "https://api.fxtwitter.com/i/status/{id}"          # user not needed with /i/
curl "https://api.fxtwitter.com/{user}/status/{id}"
```

| Path | Meaning |
| --- | --- |
| `tweet.text` / `tweet.raw_text.text` | full body (with newlines) |
| `tweet.author.screen_name` / `.name` | handle / display name |
| `tweet.created_at` / `.created_timestamp` | post time |
| `tweet.views` / `.likes` / `.retweets` | engagement |
| `tweet.media.all[]` | media array |
| `tweet.media.all[].url` | **direct video/image link** |
| `tweet.media.all[].duration` | video length (s) |
| `tweet.media.all[].formats[]` | alternates, e.g. HLS `.m3u8` |

### vxtwitter (simpler JSON)

```bash
curl "https://api.vxtwitter.com/i/status/{id}"
```

| Path | Meaning |
| --- | --- |
| `text` | body |
| `user_screen_name` / `user_name` | author |
| `date` / `date_epoch` | post time |
| `mediaURLs[]` | media direct links (array) |
| `media_extended[]` | media detail (`duration_millis`, `size`, …) |

### jq recipes

```bash
# body only
curl -s "https://api.fxtwitter.com/i/status/{id}" | jq -r '.tweet.text'

# direct MP4 of the video
curl -s "https://api.fxtwitter.com/i/status/{id}" \
  | jq -r '.tweet.media.all[] | select(.type=="video") | .url'

# all media links via vxtwitter
curl -s "https://api.vxtwitter.com/i/status/{id}" | jq -r '.mediaURLs[]'
```

## Method B: Grok x-search skill (search / summarize / caption frames)

If the `x-search` skill is available, it searches and summarizes X via Grok — useful for
trends or multi-post analysis, not for verbatim extraction of one post. Its `--videos`
mode reads on-screen caption frames (fragmentary), not the audio. For a real transcript,
use the whisper path in `download-video.md`.

## Method C: fallbacks

| Method | URL / command | Status (2026-06) |
| --- | --- | --- |
| Nitter fork | `https://xcancel.com/{user}/status/{id}` | partial |
| oembed (embed HTML) | `https://publish.twitter.com/oembed?url={post_url}` | limited |
| syndication | `https://cdn.syndication.twimg.com/tweet-result?id={id}` | mostly dead |
| snscrape / vanilla Nitter | — | dead |

## Worked example

```bash
curl -s "https://api.fxtwitter.com/liquidai/status/2063658222121054643" \
  | jq '{text:.tweet.text, video:.tweet.media.all[0].url, dur:.tweet.media.all[0].duration}'
```

Returns the verbatim post body plus the direct 1080p MP4 link (290.9 s).
