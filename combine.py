"""Step 3: turn the five area scores into one rating, a reason line, and a decision
on whether a person should check it.

This part is plain code with no AI in it, so it always follows the rubric's rule:
the strongest area sets the rating, and nothing (not even news or documentary
context) lowers it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fetch import Transcript, VideoDetails
from rate import AreaScore, ModelRating
from rubric import AREAS, LABELS

# Plain wording for each review flag, used in the "Sent for review" line.
FLAG_WORDS = {
    "real_world_violence": "possible real-world violence",
    "self_harm": "self-harm or suicide content",
    "child_safety": "possible harm to a child",
    "hate_or_extremism": "possible slurs, hate speech or extremism",
    "may_break_rules": "may break YouTube's rules or the law",
    "unclear_audio": "captions unclear, in another language, or mostly lyrics",
    "satire_or_parody": "satire or parody could change the meaning",
    "cultural_or_religious": "cultural or religious content the model may misread",
    "title_mismatch": "title or description doesn't match the captions",
    "other": "other concern",
}

RATED = "rated"
NEEDS_REVIEW = "needs a person"
DO_NOT_RATE = "not rated: report it"


def rank(label: str) -> int:
    return LABELS.index(label)


@dataclass
class FinalRating:
    label: str | None  # None when the tool won't rate at all
    status: str  # RATED, NEEDS_REVIEW or DO_NOT_RATE
    reason_line: str
    review_reasons: list[str] = field(default_factory=list)
    content_warnings: list[str] = field(default_factory=list)
    areas: dict[str, AreaScore] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)  # things the viewer should know
    model: str | None = None


def _describe(area_key: str, score: AreaScore) -> str:
    text = f"{score.strength} {AREAS[area_key]}"
    if score.timestamp:
        text += f" at {score.timestamp}"
    if score.borderline:
        text += " (borderline, rounded up)"
    return text


def make_reason_line(areas: dict[str, AreaScore]) -> tuple[str, str]:
    """Return (overall label, reason line), e.g. ('M', 'M: moderate violence at 3:40; mild swearing at 1:12')."""
    # Sort strongest first. Ties keep the rubric's area order.
    ordered = sorted(areas.items(), key=lambda kv: rank(kv[1].label), reverse=True)
    top_key, top = ordered[0]
    label = top.label
    if label == "G":
        return label, "G: no concerns found"
    # The area that set the rating, then up to two other areas above G.
    others = [(k, s) for k, s in ordered[1:] if s.label != "G"][:2]
    parts = [_describe(top_key, top)] + [_describe(k, s) for k, s in others]
    return label, f"{label}: " + "; ".join(parts)


def combine(
    rating: ModelRating,
    transcript: Transcript | None = None,
    details: VideoDetails | None = None,
    model: str | None = None,
) -> FinalRating:
    areas = {key: getattr(rating, key) for key in AREAS}
    label, reason_line = make_reason_line(areas)
    review: list[str] = []
    notes = ["Based on the captions only. The tool doesn't see the picture."]

    # 1. Flags the model raised.
    for flag in rating.review_flags:
        words = FLAG_WORDS.get(flag.kind, flag.kind)
        when = f" at {flag.timestamp}" if flag.timestamp else ""
        review.append(f"{words}{when}: {flag.detail}")

    # 2. Areas the model wasn't sure about.
    for key, score in areas.items():
        if score.confidence == "low":
            review.append(f"low confidence on {AREAS[key]}")

    # 3. Self-harm or suicide above PG always goes to a person (rubric rule),
    #    even if the model forgot to flag it.
    if rank(areas["scary_themes"].label) > rank("PG") and not any(
        f.kind == "self_harm" for f in rating.review_flags
    ):
        reason = areas["scary_themes"].reason.lower()
        if any(word in reason for word in ("suicide", "self-harm", "self harm")):
            review.append("self-harm or suicide content above PG")

    # 4. Captions in another language (rubric: send to a person).
    if transcript and not transcript.is_english:
        review.append(f"captions are in {transcript.language}, not English")

    # 5. YouTube's own 18+ flag vs. our rating. Two or more labels apart usually
    #    means something on screen that the captions don't show.
    if details and details.age_restricted and rank("R18") - rank(label) >= 2:
        review.append(f"YouTube marks this video 18+, but the captions point to {label}")
    if details and details.made_for_kids and rank(label) >= rank("M"):
        review.append(f"the creator marked this video as made for kids, but the captions point to {label}")

    if transcript and transcript.is_generated:
        notes.append("These are YouTube's automatic captions, which can mishear words.")

    # Anything that may involve harm to a child is never rated.
    if any(f.kind == "child_safety" for f in rating.review_flags):
        return FinalRating(
            label=None,
            status=DO_NOT_RATE,
            reason_line="Not rated: possible harm to a child. A person should review and report it.",
            review_reasons=review,
            areas=areas,
            notes=notes,
            model=model,
        )

    return FinalRating(
        label=label,
        status=NEEDS_REVIEW if review else RATED,
        reason_line=reason_line,
        review_reasons=review,
        content_warnings=rating.content_warnings,
        areas=areas,
        notes=notes,
        model=model,
    )


def not_rated(reason: str, notes: list[str] | None = None) -> FinalRating:
    """Used when there was nothing to rate, e.g. no captions."""
    return FinalRating(
        label=None,
        status=NEEDS_REVIEW,
        reason_line=f"Not rated: {reason}",
        review_reasons=[reason],
        notes=notes or [],
    )
