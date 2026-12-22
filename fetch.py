"""Step 1: get what the tool reads about a video.

- The captions (transcript), with a timestamp on each line. No API key needed.
- The video's details from the YouTube Data API (title, description, tags and
  whether YouTube itself has age-restricted it). Only if you give an API key.

Nothing here downloads the video itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlparse

import requests
from youtube_transcript_api import (
    AgeRestricted,
    CouldNotRetrieveTranscript,
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
)

# English first; any other language is used only if no English captions exist.
PREFERRED_LANGUAGES = ("en", "en-GB", "en-NZ", "en-AU", "en-US", "en-IN")

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
    "youtube-nocookie.com", "www.youtube-nocookie.com",
}


def extract_video_id(link: str) -> str:
    """Turn any common YouTube link (or a bare 11-character id) into the video id.

    >>> extract_video_id("https://youtu.be/dQw4w9WgXcQ?t=42")
    'dQw4w9WgXcQ'
    """
    link = link.strip()
    if _VIDEO_ID.match(link):
        return link

    if "://" not in link:
        link = "https://" + link
    parsed = urlparse(link)
    host = (parsed.hostname or "").lower()
    parts = [p for p in parsed.path.split("/") if p]

    candidate = None
    if host in ("youtu.be", "www.youtu.be") and parts:
        candidate = parts[0]
    elif host in _YOUTUBE_HOSTS:
        if parts[:1] == ["watch"]:
            candidate = parse_qs(parsed.query).get("v", [None])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
            candidate = parts[1]

    if candidate and _VIDEO_ID.match(candidate):
        return candidate
    raise ValueError(f"That doesn't look like a YouTube video link: {link}")


def format_time(seconds: float) -> str:
    """3725.2 -> '1:02:05', 220 -> '3:40'."""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


@dataclass
class Transcript:
    language_code: str
    language: str
    is_generated: bool  # True means YouTube's automatic captions
    lines: list[tuple[float, str]] = field(default_factory=list)  # (start seconds, text)

    @property
    def is_english(self) -> bool:
        return self.language_code.lower().startswith("en")

    def as_text(self) -> str:
        """One caption per line, each with its timestamp, like '[3:40] text'."""
        return "\n".join(f"[{format_time(start)}] {text}" for start, text in self.lines)

    @classmethod
    def from_text(cls, text: str, language_code: str = "en") -> "Transcript":
        """Build a transcript from pasted text, for testing without YouTube.

        Lines like '[3:40] some words' keep their time; other lines get 0:00.
        """
        lines = []
        stamp = re.compile(r"^\[(?:(\d+):)?(\d+):(\d{2})\]\s*(.*)$")
        for raw in text.splitlines():
            raw = raw.strip()
            if not raw:
                continue
            m = stamp.match(raw)
            if m:
                h, mnt, s, words = m.groups()
                start = int(h or 0) * 3600 + int(mnt) * 60 + int(s)
                lines.append((float(start), words))
            else:
                lines.append((0.0, raw))
        return cls(language_code, language_code, False, lines)


def fetch_transcript(video_id: str) -> tuple[Transcript | None, str | None]:
    """Return (transcript, None) or (None, a plain-language problem)."""
    api = YouTubeTranscriptApi()
    try:
        available = api.list(video_id)
        try:
            chosen = available.find_transcript(PREFERRED_LANGUAGES)
        except NoTranscriptFound:
            chosen = next(iter(available))  # first caption track in any language
        fetched = chosen.fetch()
    except StopIteration:
        return None, "This video has no captions, so there is nothing to read."
    except TranscriptsDisabled:
        return None, "Captions are turned off for this video."
    except NoTranscriptFound:
        return None, "This video has no captions, so there is nothing to read."
    except AgeRestricted:
        return None, "YouTube has age-restricted this video, so its captions can't be read without signing in."
    except VideoUnavailable:
        return None, "YouTube says this video is unavailable (private, deleted or blocked)."
    except (IpBlocked, RequestBlocked):
        return None, ("YouTube blocked the caption request from this computer. This often happens "
                      "on cloud servers; it usually works from a home connection.")
    except CouldNotRetrieveTranscript as exc:
        return None, f"Couldn't get the captions: {type(exc).__name__}."
    except requests.RequestException:
        return None, "Couldn't reach YouTube to get the captions. Check your internet connection."

    lines = [(snippet.start, snippet.text.replace("\n", " ").strip()) for snippet in fetched]
    lines = [(start, text) for start, text in lines if text]
    return Transcript(chosen.language_code, chosen.language, chosen.is_generated, lines), None


@dataclass
class VideoDetails:
    title: str
    channel: str
    description: str
    tags: list[str]
    duration: str  # YouTube's own format, e.g. 'PT12M5S'
    age_restricted: bool  # YouTube has marked it 18+
    made_for_kids: bool | None


def fetch_video_details(video_id: str, api_key: str) -> tuple[VideoDetails | None, str | None]:
    """Ask the YouTube Data API for the video's details.

    Uses 1 unit of the free daily quota (10,000 units) per video.
    """
    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "snippet,contentDetails,status", "id": video_id, "key": api_key},
            timeout=15,
        )
    except requests.RequestException:
        # Don't print the exception: its message can contain the URL, and the URL holds your key.
        return None, "Couldn't reach the YouTube Data API."

    if resp.status_code != 200:
        try:
            reason = resp.json()["error"]["errors"][0]["reason"]
        except (ValueError, KeyError, IndexError, TypeError):
            reason = f"HTTP {resp.status_code}"
        return None, f"The YouTube Data API said no ({reason}). Check your YOUTUBE_API_KEY."

    items = resp.json().get("items", [])
    if not items:
        return None, "The YouTube Data API found no video with that id."

    item = items[0]
    snippet = item.get("snippet", {})
    content = item.get("contentDetails", {})
    status = item.get("status", {})
    return VideoDetails(
        title=snippet.get("title", ""),
        channel=snippet.get("channelTitle", ""),
        description=snippet.get("description", ""),
        tags=snippet.get("tags", []),
        duration=content.get("duration", ""),
        age_restricted=content.get("contentRating", {}).get("ytRating") == "ytAgeRestricted",
        made_for_kids=status.get("madeForKids"),
    ), None
