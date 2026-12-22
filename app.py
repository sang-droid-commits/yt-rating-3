"""Streamlit UI for the YouTube age-rating tool.

This UI supports YouTube caption lookup plus manual transcript input. It does
not download or inspect video/audio. Ratings are guidance, not official
classification decisions.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, is_dataclass
from typing import Any

import streamlit as st

from combine import DO_NOT_RATE, NEEDS_REVIEW, RATED
from fetch import extract_video_id, fetch_transcript, fetch_video_details
from rate_video import rate_transcript
from rubric import AREAS, LABELS
from transcript_inputs import MAX_TRANSCRIPT_CHARS, TranscriptInputError, parse_transcript

LOGGER = logging.getLogger(__name__)

st.set_page_config(
    page_title="Video Age-Rating Guide",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Keep network retrieval cached briefly, but never cache AI ratings: a user
# should consciously initiate each paid model analysis.
@st.cache_data(ttl=900, show_spinner=False)
def cached_youtube_transcript(video_id: str):
    return fetch_transcript(video_id)

def get_secret(name: str) -> str | None:
    """Read Streamlit Secrets first, then environment variables."""
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    value = value or os.environ.get(name)
    return str(value).strip() if value else None

def serialise_rating(rating: Any) -> dict[str, Any]:
    result = asdict(rating) if is_dataclass(rating) else dict(rating)
    for key, value in list(result.items()):
        if hasattr(value, "model_dump"):
            result[key] = value.model_dump()
        elif isinstance(value, dict):
            result[key] = {
                k: (v.model_dump() if hasattr(v, "model_dump") else v)
                for k, v in value.items()
            }
    return result

def save_result(rating, *, source: str, transcript, details=None, video_id=None):
    st.session_state["last_result"] = {
        "rating": rating,
        "source": source,
        "transcript": transcript,
        "details": details,
        "video_id": video_id,
    }

def run_youtube_rating(url: str):
    video_id = extract_video_id(url)
    yt_key = get_secret("YOUTUBE_API_KEY")
    details, metadata_problem = (None, None)
    if yt_key:
        details, metadata_problem = fetch_video_details(video_id, yt_key)

    transcript, transcript_problem = cached_youtube_transcript(video_id)
    if transcript_problem or transcript is None:
        raise TranscriptInputError(
            transcript_problem
            or "Captions could not be retrieved. Paste or upload a transcript instead."
        )
    if not transcript.lines:
        raise TranscriptInputError("The retrieved captions are empty.")

    rating = rate_transcript(transcript, details)
    save_result(
        rating,
        source="YouTube captions",
        transcript=transcript,
        details=details,
        video_id=video_id,
    )
    if metadata_problem:
        st.session_state["metadata_problem"] = metadata_problem

def run_manual_rating(text: str, language_code: str, source_name: str):
    transcript = parse_transcript(text, language_code=language_code)
    rating = rate_transcript(transcript, None)
    save_result(
        rating,
        source=source_name,
        transcript=transcript,
        details=None,
        video_id=None,
    )

def render_result():
    result = st.session_state.get("last_result")
    if not result:
        return

    rating = result["rating"]
    details = result["details"]
    transcript = result["transcript"]

    st.divider()
    st.header("Rating result")

    if details:
        st.subheader(details.title or "YouTube video")
        st.caption(details.channel or "Channel unavailable")
        if details.age_restricted:
            st.warning("YouTube itself marks this video as age-restricted (18+).")
        if details.made_for_kids is True:
            st.info("The creator has marked this video as made for kids.")

    left, right = st.columns([1, 3])
    left.metric("Guidance rating", rating.label or "Not rated")
    if rating.status == DO_NOT_RATE:
        right.error(rating.reason_line)
    elif rating.status == NEEDS_REVIEW:
        right.warning(rating.reason_line)
    else:
        right.success(rating.reason_line)

    st.caption(
        f"Input: {result['source']} · "
        f"Transcript language: {transcript.language} ({transcript.language_code}) · "
        f"{'Automatic captions' if transcript.is_generated else 'Provided transcript'}"
    )

    if rating.content_warnings:
        st.markdown("**Content warnings**")
        st.write(", ".join(rating.content_warnings))

    if rating.areas:
        st.subheader("Category breakdown")
        rows = []
        for key in AREAS:
            score = rating.areas.get(key)
            if score is None:
                continue
            rows.append({
                "Category": AREAS[key].title(),
                "Rating": score.label,
                "Strength": score.strength,
                "Strongest moment": score.timestamp or "Not timestamped",
                "Confidence": score.confidence,
                "Reason": score.reason,
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)

        # Simple visual summary, ordered according to the rubric.
        scores = {
            AREAS[key].title(): LABELS.index(rating.areas[key].label)
            for key in AREAS if key in rating.areas
        }
        if scores:
            st.caption("Relative category levels (0 = G, 5 = R18)")
            st.bar_chart(scores)

    if rating.review_reasons:
        st.subheader("Human review recommended")
        for reason in rating.review_reasons:
            st.write(f"- {reason}")

    if rating.notes:
        with st.expander("Limitations and notes", expanded=True):
            for note in rating.notes:
                st.write(f"- {note}")

    metadata_problem = st.session_state.pop("metadata_problem", None)
    if metadata_problem:
        st.info(f"Video metadata was unavailable: {metadata_problem}")

    if result["video_id"]:
        st.link_button(
            "Open video on YouTube",
            f"https://www.youtube.com/watch?v={result['video_id']}",
        )

    with st.expander("Review the transcript used"):
        st.text(transcript.as_text())

    report = {
        "video_id": result["video_id"],
        "source": result["source"],
        "video_title": getattr(details, "title", None),
        "rating": serialise_rating(rating),
        "transcript_language": transcript.language_code,
        "transcript_is_generated": transcript.is_generated,
        "disclaimer": "Automated guidance only; not an official classification.",
    }
    st.download_button(
        "Download rating report (JSON)",
        data=json.dumps(report, indent=2, ensure_ascii=False),
        file_name="video-age-rating-report.json",
        mime="application/json",
    )

st.title("🎬 Video Age-Rating Guide")
st.caption(
    "New Zealand-style G–R18 guidance based on transcript text. "
    "This is not an official classification and does not inspect video images or audio."
)

with st.sidebar:
    st.header("About this tool")
    st.write(
        "The strongest content category determines the overall label. "
        "Unclear, non-English, or sensitive cases may be sent for human review."
    )
    st.warning(
        "Transcript-only analysis can miss visual content, music-only sections, "
        "unspoken events, and caption errors."
    )
    st.markdown("**Configured services**")
    st.write(
        "Claude API: " + ("available" if get_secret("ANTHROPIC_API_KEY") else "not configured")
    )
    st.write(
        "YouTube Data API: " + ("available" if get_secret("YOUTUBE_API_KEY") else "optional / not configured")
    )
    st.caption("API keys belong in Streamlit → App settings → Secrets, not in source code.")

source_tab, paste_tab, upload_tab = st.tabs([
    "YouTube link",
    "Paste transcript",
    "Upload transcript",
])

with source_tab:
    st.markdown("#### Rate a public YouTube video")
    youtube_url = st.text_input(
        "YouTube URL",
        placeholder="https://www.youtube.com/watch?v=XXXXXXXXXXX",
        key="youtube_url",
    )
    st.caption(
        "Streamlit Community Cloud may be blocked by YouTube when requesting captions. "
        "If that happens, use the paste or upload tabs."
    )
    if st.button("Analyse YouTube video", type="primary", disabled=not youtube_url.strip()):
        try:
            with st.spinner("Retrieving captions and analysing content…"):
                run_youtube_rating(youtube_url.strip())
        except ValueError as exc:
            st.error(str(exc))
        except TranscriptInputError as exc:
            st.warning(str(exc))
        except Exception:
            LOGGER.exception("Unexpected failure while rating YouTube video")
            st.error(
                "Something went wrong while processing this video. "
                "Check the app logs for details, or try providing the transcript manually."
            )

with paste_tab:
    st.markdown("#### Paste captions or a transcript")
    language = st.selectbox(
        "Transcript language",
        options=[
            ("English", "en"),
            ("Hindi", "hi"),
            ("Tamil", "ta"),
            ("French", "fr"),
            ("Spanish", "es"),
            ("Other / unknown", "und"),
        ],
        format_func=lambda item: item[0],
        key="paste_language",
    )
    pasted = st.text_area(
        "Transcript text",
        height=240,
        placeholder="Paste transcript text here. Timestamps such as [1:23] are supported.",
        key="pasted_transcript",
    )
    st.caption(f"Maximum transcript length: {MAX_TRANSCRIPT_CHARS:,} characters.")
    if st.button("Analyse pasted transcript", type="primary", disabled=not pasted.strip()):
        try:
            with st.spinner("Analysing transcript…"):
                run_manual_rating(pasted, language[1], "Pasted transcript")
        except TranscriptInputError as exc:
            st.error(str(exc))
        except Exception:
            LOGGER.exception("Unexpected failure while rating pasted transcript")
            st.error("The transcript could not be analysed. Check the app logs.")

with upload_tab:
    st.markdown("#### Upload a transcript file")
    language_upload = st.selectbox(
        "Transcript language",
        options=[
            ("English", "en"),
            ("Hindi", "hi"),
            ("Tamil", "ta"),
            ("French", "fr"),
            ("Spanish", "es"),
            ("Other / unknown", "und"),
        ],
        format_func=lambda item: item[0],
        key="upload_language",
    )
    uploaded = st.file_uploader(
        "Choose a .txt, .srt or .vtt file",
        type=["txt", "srt", "vtt"],
        help="SubRip and WebVTT timestamps are retained where possible.",
    )
    if uploaded:
        if uploaded.size > 2_000_000:
            st.error("File is too large. Please upload a transcript under 2 MB.")
        else:
            try:
                uploaded_text = uploaded.getvalue().decode("utf-8-sig")
                st.caption(f"{uploaded.name} · {uploaded.size:,} bytes")
                if st.button("Analyse uploaded transcript", type="primary"):
                    with st.spinner("Analysing uploaded transcript…"):
                        run_manual_rating(
                            uploaded_text,
                            language_upload[1],
                            f"Uploaded file: {uploaded.name}",
                        )
            except UnicodeDecodeError:
                st.error("The file must be UTF-8 encoded.")
            except TranscriptInputError as exc:
                st.error(str(exc))
            except Exception:
                LOGGER.exception("Unexpected failure while rating uploaded transcript")
                st.error("The transcript could not be analysed. Check the app logs.")

render_result()
