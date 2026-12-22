# Deploying the upgraded age-rating app on Streamlit Community Cloud

## What this upgrade adds

- Three input routes: YouTube URL, pasted transcript, and TXT/SRT/VTT upload.
- SRT and WebVTT timestamp parsing.
- A category-by-category rating table and simple comparison chart.
- JSON report export.
- Short-lived caching for YouTube caption retrieval (15 minutes).
- Better user-facing error messages and server-side exception logging.
- No AI-result caching: each analysis remains an intentional API call.

## Files to copy into your repository

Copy these files/folders from this upgrade bundle into the root of your existing
repository, replacing `app.py` and adding the new files:

- `app.py`
- `transcript_inputs.py`
- `tests/test_transcript_inputs.py`
- `.streamlit/config.toml`

Keep the existing `fetch.py`, `rate.py`, `combine.py`, `rubric.py`,
`rate_video.py`, and `requirements.txt`.

## Streamlit Community Cloud secrets

In the Streamlit app dashboard, open **Settings → Secrets** and add:

```toml
ANTHROPIC_API_KEY = "your-anthropic-api-key"
YOUTUBE_API_KEY = "your-youtube-data-api-key"
```

`YOUTUBE_API_KEY` is optional. `ANTHROPIC_API_KEY` is required to run AI analysis.
Do not commit real secrets to GitHub. If a key was ever committed, revoke it and
create a new one.

## Deploy

1. Commit the files to the branch configured in Streamlit Community Cloud.
2. Confirm the app's main file is `app.py`.
3. Reboot the app from the Streamlit Community Cloud dashboard.
4. Test with a short transcript first, then a YouTube URL.
5. If YouTube blocks caption retrieval from the cloud runtime, use the paste or
   upload transcript option. This is a source-side restriction; the app does
   not attempt to bypass it.

## Test locally

```bash
pip install -r requirements.txt
python -m pytest tests/test_transcript_inputs.py
streamlit run app.py
```

## Important limitations

This application analyses transcript text and optional YouTube metadata. It does
not watch the video, listen to audio, inspect frames, or independently verify
the transcript. Automatic captions may be wrong or incomplete. A rating is
guidance only, not an official New Zealand classification or a substitute for
human review.
