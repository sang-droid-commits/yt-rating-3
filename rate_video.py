"""Rate one YouTube video from the command line.

    python rate_video.py https://www.youtube.com/watch?v=VIDEO_ID
    python rate_video.py --transcript-file sample_transcripts/travel_vlog.txt

The second form skips YouTube and rates a transcript you saved yourself, which
is handy for testing the rating step on its own.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict

import anthropic

from combine import FinalRating, combine, not_rated
from fetch import Transcript, extract_video_id, fetch_transcript, fetch_video_details
from rate import RatingError, rate_with_claude
from rubric import AREAS


def rate_video(link: str, youtube_api_key: str | None = None) -> tuple[FinalRating, dict]:
    """The whole pipeline for one link. Returns (rating, extra info for display)."""
    video_id = extract_video_id(link)
    info: dict = {"video_id": video_id, "details": None, "transcript": None, "problems": []}

    details = None
    if youtube_api_key:
        details, problem = fetch_video_details(video_id, youtube_api_key)
        if problem:
            info["problems"].append(problem)
        info["details"] = details

    transcript, problem = fetch_transcript(video_id)
    info["transcript"] = transcript
    if problem:
        info["problems"].append(problem)
        notes = []
        if details and details.age_restricted:
            notes.append("YouTube itself marks this video 18+.")
        return not_rated(problem, notes), info

    return rate_transcript(transcript, details), info


def rate_transcript(transcript: Transcript, details=None) -> FinalRating:
    if not transcript.lines:
        return not_rated("the captions are empty")
    try:
        model_rating, model = rate_with_claude(transcript, details)
    except RatingError as exc:
        return not_rated(str(exc))
    except anthropic.AuthenticationError:
        return not_rated("the Claude API key is missing or wrong (check ANTHROPIC_API_KEY)")
    except anthropic.RateLimitError:
        return not_rated("the Claude API is busy or your usage limit was reached; try again shortly")
    except anthropic.APIStatusError as exc:
        return not_rated(f"the Claude API returned an error ({exc.status_code})")
    except anthropic.APIConnectionError:
        return not_rated("couldn't reach the Claude API; check your internet connection")
    except anthropic.AnthropicError as exc:
        return not_rated(f"couldn't call Claude: {exc}")
    except TypeError as exc:
        if "authentication" not in str(exc):
            raise
        return not_rated("no Claude API key found (set ANTHROPIC_API_KEY, see the README)")
    return combine(model_rating, transcript, details, model)


def print_rating(rating: FinalRating) -> None:
    print()
    print(f"  Rating: {rating.label or '-'}   ({rating.status})")
    print(f"  {rating.reason_line}")
    if rating.content_warnings:
        print(f"  Warnings: {', '.join(rating.content_warnings)}")
    if rating.areas:
        print()
        for key, score in rating.areas.items():
            when = f" at {score.timestamp}" if score.timestamp else ""
            print(f"  {AREAS[key]:<28} {score.label:<4} {score.strength}{when} ({score.confidence} confidence)")
            print(f"  {'':<28} {score.reason}")
    if rating.review_reasons:
        print("\n  Sent for review:")
        for reason in rating.review_reasons:
            print(f"   - {reason}")
    for note in rating.notes:
        print(f"\n  Note: {note}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="Give a YouTube video a G to R18 guidance rating.")
    parser.add_argument("link", nargs="?", help="YouTube link or video id")
    parser.add_argument("--transcript-file", help="rate a saved transcript instead of fetching one")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args()

    if args.transcript_file:
        with open(args.transcript_file, encoding="utf-8") as f:
            rating = rate_transcript(Transcript.from_text(f.read()))
    elif args.link:
        try:
            rating, info = rate_video(args.link, os.environ.get("YOUTUBE_API_KEY"))
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 2
        if info["details"]:
            print(f"\n  {info['details'].title}  ({info['details'].channel})")
    else:
        parser.print_help()
        return 2

    if args.json:
        to_plain = lambda o: o.model_dump() if hasattr(o, "model_dump") else str(o)
        print(json.dumps(asdict(rating), indent=2, default=to_plain))
    else:
        print_rating(rating)
    return 0


if __name__ == "__main__":
    sys.exit(main())
