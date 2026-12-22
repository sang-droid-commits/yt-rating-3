"""Safe parsers for user-provided TXT, SRT and WebVTT transcripts."""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Transcript:
    """Duck-compatible transcript model used by the existing rating pipeline."""
    language_code: str
    language: str
    is_generated: bool
    lines: list[tuple[float, str]] = field(default_factory=list)

    @property
    def is_english(self) -> bool:
        return self.language_code.lower().startswith("en")

    def as_text(self) -> str:
        def stamp(seconds: float) -> str:
            total = int(seconds)
            hours, remainder = divmod(total, 3600)
            minutes, secs = divmod(remainder, 60)
            return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"
        return "\\n".join(f"[{stamp(start)}] {text}" for start, text in self.lines)

MAX_TRANSCRIPT_CHARS = 120_000
_TIMESTAMP = re.compile(
    r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?$"
)
_CUE = re.compile(
    r"^\s*((?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?)\s*-->\s*"
    r"((?:\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{1,3})?).*$"
)
_TAGS = re.compile(r"<[^>]+>")
_BRACKET_TIMESTAMP = re.compile(r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)$")


class TranscriptInputError(ValueError):
    """Raised when a user-provided transcript cannot be safely parsed."""


def _seconds(value: str) -> float:
    match = _TIMESTAMP.match(value.strip())
    if not match:
        raise TranscriptInputError(f"Invalid transcript timestamp: {value}")
    hours, minutes, seconds, millis = match.groups()
    total = int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)
    if millis:
        total += int(millis.ljust(3, "0")) / 1000
    return float(total)


def parse_transcript(text: str, language_code: str = "en") -> Transcript:
    """Parse plain text, [mm:ss] lines, SRT, or WebVTT into a Transcript.

    Untimestamped lines are assigned 0 seconds rather than fabricated timings.
    """
    if not isinstance(text, str) or not text.strip():
        raise TranscriptInputError("The transcript is empty.")
    if len(text) > MAX_TRANSCRIPT_CHARS:
        raise TranscriptInputError(
            f"Transcript is too long ({len(text):,} characters). "
            f"Please keep it under {MAX_TRANSCRIPT_CHARS:,} characters."
        )

    raw_lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    parsed: list[tuple[float, str]] = []
    pending_start: float | None = None

    for raw in raw_lines:
        line = raw.strip().lstrip("\ufeff")
        if not line or line.upper().startswith("WEBVTT") or line.startswith("NOTE "):
            continue
        if line.isdigit():
            continue

        cue = _CUE.match(line)
        if cue:
            pending_start = _seconds(cue.group(1))
            continue

        bracketed = _BRACKET_TIMESTAMP.match(line)
        if bracketed:
            timestamp, words = bracketed.groups()
            words = _clean(words)
            if words:
                parsed.append((_seconds(timestamp), words))
            pending_start = None
            continue

        # SRT/VTT cue settings and metadata lines are not transcript text.
        if line.startswith(("Kind:", "Language:")):
            continue

        cleaned = _clean(line)
        if not cleaned:
            continue
        if pending_start is not None:
            parsed.append((pending_start, cleaned))
        else:
            parsed.append((0.0, cleaned))

    if not parsed:
        raise TranscriptInputError(
            "No readable transcript lines were found. Check the file format."
        )

    parsed.sort(key=lambda item: item[0])
    return Transcript(
        language_code=language_code,
        language=language_code,
        is_generated=False,
        lines=parsed,
    )


def _clean(value: str) -> str:
    value = _TAGS.sub(" ", value)
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"\s+([,.;:!?])", r"\1", value)
    return value.strip()
