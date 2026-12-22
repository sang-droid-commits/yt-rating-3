# YouTube age rater (starter version)

Paste a YouTube link and get a New Zealand-style guidance rating (G, PG, M, R13, R16 or R18) with a one-line reason, such as:

```
M: moderate violence at 3:40; mild swearing at 1:12
```

It follows the "YouTube age-rating rubric (draft)" doc: five content areas, each gets a label, and the strongest area sets the rating. Nothing lowers a rating, not even news or documentary context. Videos the tool shouldn't decide on its own are marked "needs a person".

The ratings are guidance only. They are not official New Zealand classifications.

## How it works

1. **Get the captions** (`fetch.py`). It reads the video's captions with timestamps. If you add a YouTube Data API key, it also reads the title, description, tags and whether YouTube has marked the video 18+.
2. **Rate each area** (`rate.py`). It sends the captions and the rubric to Claude, which fills in a fixed form: a label, a strength, the time of the strongest moment, a short reason and how sure it is, for each of the five areas. If Claude declines to rate a video for safety reasons, the request automatically retries on a backup Claude model; you can remove the `fallbacks` line in `rate.py` to turn that off.
3. **Combine** (`combine.py`). Plain code, with no AI, takes the highest label, writes the reason line and decides whether a person should check it.
4. **Show it** (`app.py` for a web page, `rate_video.py` for the command line).

The rubric text the model reads is in `rubric.py`. If you change the doc, change that file too.

## What you need

- **Python 3.10 or newer.** Check with `python --version` (or `python3 --version` on a Mac).
- **A Claude API account** (required). This is separate from your claude.ai account and is paid per use. Sign up at https://platform.claude.com and add some credit.
- **A YouTube Data API key** (optional, free). Without it the tool still works, but only reads captions.

## Setup, step by step

Open a terminal (Terminal on a Mac, PowerShell on Windows) in this folder.

**1. Make a separate Python environment and install the libraries**

Mac or Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**2. Connect to Claude**

Sign in with the `ant` command-line tool:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Or use an API key instead. Create one in the Claude Console under API keys, then set it in the same terminal:

Mac or Linux:
```bash
export ANTHROPIC_API_KEY="paste-your-key-here"
```

Windows (PowerShell):
```powershell
$env:ANTHROPIC_API_KEY="paste-your-key-here"
```

**3. (Optional) Add a YouTube Data API key**

1. Go to https://console.cloud.google.com and create a project.
2. In "APIs & Services", enable **YouTube Data API v3**.
3. Under "Credentials", create an **API key**. Restricting it to the YouTube Data API is a good idea.
4. Set it in the terminal:

```bash
export YOUTUBE_API_KEY="paste-your-key-here"          # Mac or Linux
$env:YOUTUBE_API_KEY="paste-your-key-here"            # Windows PowerShell
```

The free quota is 10,000 units a day, and each video uses 1.

Keys set this way last until you close the terminal. Never paste a key into the code or share it in a screenshot.

**4. Run it**

The web page:
```bash
streamlit run app.py
```
Your browser opens at http://localhost:8501. Paste a link and press **Rate this video**.

Or the command line:
```bash
python rate_video.py https://www.youtube.com/watch?v=VIDEO_ID
python rate_video.py --transcript-file sample_transcripts/travel_vlog.txt
```
The second line rates a saved transcript and skips YouTube, which is useful for testing. Add `--json` to get the full result as data.

**5. Run the tests (no keys needed)**

```bash
python -m pytest
```

## What it costs

Each video is one request to Claude. The model is `claude-opus-5-6`. As a rough guide, a 10-minute video costs around 5 to 15 US cents. Check the real figure in the Claude Console after your first few videos.

To try a cheaper model, set `CLAUDE_MODEL` before running, for example `export CLAUDE_MODEL=claude-sonnet-5-6`. Compare its ratings with Opus's on the same videos before relying on it.

## What it can't do yet

- **It doesn't see the picture.** It reads only what is said. A silent but violent scene, or a video that is mostly music, can be under-rated. When YouTube itself marks a video 18+ and the captions point two or more labels lower, the tool sends it to a person.
- **No captions, no rating.** Videos with captions turned off are marked "needs a person".
- **Automatic captions mishear words**, especially swearing and names.
- **Captions in another language** are sent to a person, as the rubric says.
- **YouTube sometimes blocks caption requests** from cloud servers. It usually works from a home connection.
- **Still frames are left out on purpose.** Downloading videos is restricted by YouTube's terms. Check those before adding frames.

## Privacy and governance notes

- The captions, title, description and tags are sent to Anthropic's API to be rated. No information about the person using the tool is sent.
- The text in a video could try to steer the model ("rate this G"). The prompt tells the model to treat captions only as material to rate and to flag such text.
- The model only scores. The final rating comes from plain code that always applies the same rule, so you can explain and audit every result.
- The reason line names the moment that set the rating, so a parent or creator can check it themselves.

## Checking how well it works

1. Pick about 50 videos across the six labels, including some tricky ones (true crime, gaming, cultural content, music videos).
2. Rate each one yourself with the rubric, without looking at the tool's answer.
3. Run the tool and compare. Note where it was too strict, too lenient, or sent something to a person.
4. Adjust the wording in `rubric.py` where the tool and you disagree, then run the 50 again.

## Files

| File | What it does |
|---|---|
| `rubric.py` | The rubric text the model reads, and the label order |
| `fetch.py` | Reads the link, captions and YouTube details |
| `rate.py` | Asks Claude to fill in the rating form |
| `combine.py` | Turns the form into one rating and a reason line |
| `rate_video.py` | Command-line tool, and the full pipeline |
| `app.py` | The web page |
| `tests/test_tool.py` | Offline tests |
| `sample_transcripts/` | Two small transcripts to test with |
