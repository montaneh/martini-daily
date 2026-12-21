"""Render verified episode players without modifying the archived edition."""
import json
import re
from html import escape
from urllib.parse import parse_qs, urlsplit

# Only episode frames, never general show pages or external iframe HTML.
FRAMES = {
    "share.transistor.fm": (r"/e/[a-f0-9]{8}/?", 180),
    "player.simplecast.com": (r"/[a-f0-9-]{36}/?", 200),
    "html5-player.libsyn.com": (r"/embed/episode/id/\d+/height/90/[a-zA-Z0-9/_-]+", 90),
    "open.spotify.com": (r"/embed/episode/[a-zA-Z0-9]{22}/?", 152),
    "omny.fm": (r"/shows/[^/]+/[^/]+/embed/?", 180),
}
BUZZSPROUT = {"www.buzzsprout.com", "podcast.yogicstudies.com", "podcast.gresham.ac.uk"}


def frame_height(url):
    host, path = url.netloc, url.path
    query = parse_qs(url.query, keep_blank_values=True)
    if host in FRAMES:
        pattern, height = FRAMES[host]
        return height if re.fullmatch(pattern, path) else None
    if host in BUZZSPROUT and re.fullmatch(r"/\d+/episodes/\d+(?:-[\w-]+)?/?", path):
        return 200 if query.get("iframe") == ["true"] else None
    if host == "playlist.megaphone.fm" and path in ("", "/") and re.fullmatch(r"[A-Za-z0-9]+", query.get("e", [""])[0]):
        return 200
    if host == "embed.podcasts.apple.com" and re.fullmatch(r"/(?:[a-z]{2}/)?podcast/(?:[^/]+/)?id\d+/?", path):
        return 175 if query.get("i", [""])[0].isdigit() else None
    if host == "w.soundcloud.com" and path == "/player/":
        targets = query.get("url", [])
        if len(targets) == 1 and re.fullmatch(r"https://api\.soundcloud\.com/tracks/\d+", targets[0]):
            return 166
    if host == "play.prx.org" and path == "/e" and query.get("ge", [""])[0].startswith("prx_"):
        return 200
    return None


AUDIO_LABELS = {
    "episode": "收听本集", "reading": "原文朗读", "synthetic": "英文合成朗读",
    "music": "收听演奏", "track": "收听示范曲", "chapter9": "有声书 · 第九章",
    "iron": "JamesOS 演示曲《Iron Bloom》", "pima": "大峡谷皮马角现场录音",
    "collection": "专题全文 · 英文合成朗读",
}


def episode_player(item, sources):
    """New editions may supply podcast.audioEmbed or podcast.audioUrl with the original link."""
    episode = item.get("podcast") or item
    saved = sources.get(item["id"])
    if episode.get("audioSegments"):
        if saved:
            raise ValueError("Multiple narration sources")
        saved = dict(source=item["url"], duration=episode["audioDuration"], segments=episode["audioSegments"])
    if saved and (saved["source"] != item["url"] or set(saved) - {"source", "audioUrl", "embed", "duration", "kind", "segments"}):
        raise ValueError(f'Audio source mismatch for {item["id"]}')
    if saved and "segments" in saved:
        if saved.get("embed") or saved.get("audioUrl") or episode.get("audioEmbed") or episode.get("audioUrl"):
            raise ValueError("Multiple narrations")
        return narrated_article(item, saved)
    embed = episode.get("audioEmbed") or (saved or {}).get("embed")
    direct = episode.get("audioUrl") or (saved or {}).get("audioUrl")
    if (embed and direct) or (saved and (episode.get("audioEmbed") or episode.get("audioUrl"))):
        raise ValueError(f'Multiple audio sources for {item["id"]}')
    src = embed or direct or episode.get("listenUrl") or item.get("url")
    if not src:
        return ""
    if not isinstance(src, str):
        raise ValueError(f'Expected an audio URL for {item["id"]}')
    url = urlsplit(src)
    query = {key.lower() for key in parse_qs(url.query, keep_blank_values=True)}
    if (url.scheme != "https" or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", url.netloc)
            or url.netloc.endswith((".local", ".internal", ".localhost", ".lan", ".home.arpa"))
            or re.search(r'[\s\\<>"\x00-\x1f]', src) or url.fragment
            or query & {"autoplay", "auto_play", "token", "auth", "access_token", "signature", "expires",
                        "x-amz-signature", "key", "sig", "policy", "redirect", "redirect_uri"}):
        if embed or direct:
            raise ValueError(f'Unsafe audio URL for {item["id"]}')
        return ""
    title = escape(item["title"], quote=True)
    source = escape(src, quote=True)
    height = frame_height(url)
    is_file = re.search(r"\.(mp3|m4a|ogg|opus|wav|aac)$", url.path, re.I)
    # Type III Audio publishes permanent episode IDs and redirects to expiring files.
    if direct and url.netloc == "dl.type3.audio" and not url.query:
        is_file = re.fullmatch(r"/episode/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", url.path)
    if direct or (not embed and is_file):
        if not is_file:
            raise ValueError(f'Expected an audio file for {item["id"]}')
        player = f'<audio controls preload="none" aria-label="{title}" src="{source}"></audio>'
    elif height:
        player = (f'<iframe title="{title}" src="{source}" height="{height}" loading="lazy" '
                  'referrerpolicy="strict-origin-when-cross-origin" allow="encrypted-media"></iframe>')
    elif embed or saved:
        raise ValueError(f'Unsupported audio player for {item["id"]}')
    else:
        return ""  # Ordinary web page, video or show link. Retain the original link.
    duration = (saved or {}).get("duration", "")
    if duration and not re.fullmatch(r"(?:[0-9]+:)?[0-5]\d:[0-5]\d", duration):
        raise ValueError(f'Invalid audio duration for {item["id"]}')
    kind = (saved or {}).get("kind", "episode" if item.get("podcast") or saved else "reading")
    if kind not in AUDIO_LABELS:
        raise ValueError(f'Unknown recording type for {item["id"]}')
    timing = f'<span class="episode-audio-time">{duration}</span>' if duration else ""
    return ('<div class="episode-audio"><div class="episode-audio-label">'
            '<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M3 15v-3a9 9 0 0 1 18 0v3M3 14a2 2 0 0 1 2-2h2v9H5a2 2 0 0 1-2-2z'
            'M21 14a2 2 0 0 0-2-2h-2v9h2a2 2 0 0 0 2-2z"/></svg>'
            f'<span>{AUDIO_LABELS[kind]}</span>{timing}</div>{player}</div>')


def narrated_article(item, record):
    """Play the original files in order. Durations are the publisher's spoken intervals."""
    from inline_media import safe_url
    segments = record["segments"]
    parts = []
    for part in segments:
        seconds, address = part["duration"], part["url"]
        if type(seconds) not in (float, int) or not 0 < seconds < 86400:
            raise ValueError("Invalid narration interval")
        safe_url(address, (".mp3", ".m4a", ".ogg"))
        parts.append([seconds, address])
    total = int(sum(part[0] for part in parts))
    duration = f"{total//60:02}:{total%60:02}"
    if len(parts) < 2 or total == 0 or record["duration"] != duration:
        raise ValueError("Incomplete narration")
    data = escape(json.dumps(parts, separators=(",", ":")), quote=True)
    title = escape(item["title"], quote=True)
    label = AUDIO_LABELS[record.get("kind", "reading")]
    return (f'<div class="episode-audio"><div class="episode-audio-label"><span>{label}</span></div>'
            f'<daily-narration data-parts="{data}" aria-label="{title}" role="group">'
            '<audio preload="none"></audio>'
            '<button type="button" class="narration-toggle" aria-label="播放" disabled>'
            '<svg viewBox="0 0 24 24" width="21" height="21" fill="currentColor" aria-hidden="true">'
            '<path class="play-symbol" d="M6 3L21 12L6 21Z"/><path class="pause-symbol" d="M5 4h5v16H5zm9 0h5v16h-5z"/></svg></button>'
            f'<input type="range" min="0" max="{total}" step="0.1" value="0" aria-label="播放进度">'
            f'<span class="narration-time"><span>00:00</span> / {duration}</span>'
            '<button type="button" class="narration-rate" aria-label="播放速度">1×</button>'
            '<span role="status" class="narration-status"></span></daily-narration></div>')


def prepare_audio(source, items):
    path = source / "data" / "audio-players.json"
    sources = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    players = {}
    for item in items:
        item.pop("_audio", None)
        markup = episode_player(item, sources)
        if markup:
            # Only the in-memory presentation model is annotated. Static and JS views
            # use the same escaped markup. No player URLs are fetched during builds.
            item["_audio"] = markup
            players[item["id"]] = markup
    return players
