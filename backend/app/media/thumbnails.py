import json
from pathlib import Path

import yt_dlp

_CACHE_FILE = Path("/tmp/tikpulse_thumb_cache.json")
_MEM_CACHE: dict[str, str] = {}


def _load_cache() -> dict[str, str]:
    global _MEM_CACHE
    if _MEM_CACHE:
        return _MEM_CACHE
    if _CACHE_FILE.exists():
        try:
            _MEM_CACHE = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        except Exception:
            _MEM_CACHE = {}
    return _MEM_CACHE


def _save_cache(cache: dict[str, str]) -> None:
    try:
        _CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _CACHE_FILE.write_text(json.dumps(cache), encoding="utf-8")
    except Exception:
        pass


def get_video_thumbnail(url: str) -> str | None:
    """Fetch real TikTok video thumbnail via metadata-only yt-dlp (no download, no ASR), cached."""
    if not url:
        return None
    cache = _load_cache()
    if url in cache:
        return cache[url] or None

    thumb: str | None = None
    try:
        with yt_dlp.YoutubeDL({
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "socket_timeout": 8,
        }) as ydl:
            info = ydl.extract_info(url, download=False) or {}
            thumb = info.get("thumbnail") or None
    except Exception:
        thumb = None

    cache[url] = thumb or ""
    _save_cache(cache)
    return thumb
