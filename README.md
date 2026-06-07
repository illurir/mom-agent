# Meeting MOM Agent

A locally-running AI agent that auto-discovers Google Meet transcripts from your Gmail inbox and generates structured **Minutes of Meeting (MOM)** documents — powered by **Gemini 2.0 Flash**, built with **Pydantic AI** and **FastAPI**.

---

## What It Does

1. Connects to your Gmail and finds Gemini Notes / Google Meet transcript emails
2. Downloads the transcript from the linked Google Doc
3. Scans for financially sensitive content (flags before writing)
4. Shows a preview of meeting acts and action items for your review
5. Generates a full MOM with narrative acts, speaker quotes, and highlighted todos
6. Saves the MOM as a Markdown file and displays it in the browser

If Gmail is not available, it falls back to a Google Doc URL or a locally uploaded `.txt` file.

---

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | Gemini 2.0 Flash (Google AI Studio) |
| Agent framework | Pydantic AI |
| API server | FastAPI + Uvicorn |
| Google APIs | Gmail API + Google Docs API (OAuth 2.0) |
| Frontend | Plain HTML + JavaScript |
| Config | Pydantic Settings + `.env` |

---

## Prerequisites

- Python 3.11 or higher
- A **Google account** (the one whose Gmail you want to use)
- A free **Gemini API key** from [aistudio.google.com](https://aistudio.google.com)
- A **Google Cloud project** with Gmail and Docs APIs enabled (one-time setup — see below)

---

## Setup

### Step 1 — Clone and install dependencies

```bash
git clone <repo-url>
cd mom-agent
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Step 2 — Get your Gemini API key

1. Go to [aistudio.google.com](https://aistudio.google.com)
2. Click **Get API key** → **Create API key**
3. Copy the key — you will need it in Step 4

### Step 3 — Set up Google Cloud OAuth credentials

This gives the app permission to read your Gmail and Google Docs. You only do this once.

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Click **Select a project** → **New Project** → name it `mom-agent` → **Create**
3. In the left menu go to **APIs & Services → Library**
4. Search for and enable:
   - **Gmail API** → click Enable
   - **Google Docs API** → click Enable
5. Go to **APIs & Services → OAuth consent screen**
   - Choose **External** → **Create**
   - Fill in App name: `MOM Agent`, User support email: your email → **Save and Continue**
   - Skip Scopes → **Save and Continue**
   - Under **Test users** → Add your Google account email → **Save and Continue**
6. Go to **APIs & Services → Credentials**
   - Click **Create Credentials** → **OAuth 2.0 Client IDs**
   - Application type: **Desktop app** → Name: `mom-agent-desktop` → **Create**
7. Click the **download icon** (⬇) next to your new credential
8. Rename the downloaded file to `credentials.json`
9. Place `credentials.json` in the project root folder (same folder as `main.py`)

### Step 4 — Configure environment

```bash
cp .env.example .env
```

Open `.env` and fill in your Gemini API key:

```
GEMINI_API_KEY=your_key_here
OUTPUT_DIR=docs/conversations
DEFAULT_LOOKBACK_DAYS=1
MAX_LOOKBACK_DAYS=7
```

### Step 5 — Run the app

```bash
python run.py
```

Open your browser at [http://127.0.0.1:8000](http://127.0.0.1:8000)

The first time you click **Connect Gmail**, a browser window will open asking you to log in to Google and grant permission. After you approve, a `token.json` file is saved locally — you will not be prompted again.

---

## How to Use

### Generate a MOM from Gmail

1. Open [http://127.0.0.1:8000](http://127.0.0.1:8000)
2. Click **Connect Gmail** and approve in the browser
3. Set how many days back to search (default: 1)
4. Click **Fetch Transcripts** — a list of unprocessed meeting emails appears
5. Click **Generate MOM** next to the meeting you want
6. Review the preview (acts + todos) and any financial sensitivity warnings
7. Click **Looks good — Generate MOM**
8. The MOM is displayed with todos highlighted. Click **Download .md** to save it.

### Generate a MOM from a Google Doc URL (no Gmail needed)

1. Open the app — if Gmail is not connected, the URL input appears automatically
2. Paste your Google Doc transcript URL
3. Click **Download Transcript** and follow the same preview → confirm flow

### Generate a MOM from a local file

1. If you have a `.txt` transcript file saved locally, scroll to **Tier 3**
2. Click **Choose File**, select your `.txt` file
3. Click **Use This File** and follow the same preview → confirm flow

---

## Output

MOM files are saved to `docs/conversations/` in the project folder.

**File naming:**
- Transcript: `YYYYMMDD-<meeting-slug>-transcript.txt`
- MOM: `YYYYMMDD-<meeting-slug>-mom.md`

**MOM structure:**
```
# Meeting Title

## Participants
**YR** — Yeshwanth Reddy

## Act I - Topic (~00:00 - ~00:12)
Narrative summary of the first phase...

> *"Exact quote from the meeting"*
> — YR _(~00:04)_

## Todos
- [ ] Task description | author: Owner Name | deadline: YYYY-MM-DD
```

---

## API Reference

The FastAPI server also exposes a full REST API. Visit [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the interactive Swagger UI.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/auth/status` | Check if Gmail is authenticated |
| GET | `/auth/login` | Trigger OAuth browser flow |
| GET | `/transcripts?days=N` | List unprocessed Gmail transcript emails |
| POST | `/transcripts/from-email` | Download transcript from a Gmail email |
| POST | `/transcripts/from-url` | Download transcript from a Google Doc URL |
| POST | `/transcripts/upload` | Upload a local `.txt` transcript file |
| POST | `/transcripts/{id}/scan` | Run financial sensitivity scan |
| GET | `/transcripts/{id}/preview` | Get act/todo preview |
| POST | `/mom/generate` | Generate and save the MOM |
| GET | `/moms` | List all saved MOMs |
| GET | `/moms/{filename}` | Get a specific MOM |

---

## Project Structure

```
mom-agent/
├── main.py                      # FastAPI app
├── run.py                       # Start server: python run.py
├── requirements.txt
├── .env                         # Your API key (do not commit)
├── credentials.json             # Google OAuth secret (do not commit)
├── token.json                   # OAuth token — auto-created on first login
│
├── app/
│   ├── config.py                # App settings
│   ├── auth/google.py           # OAuth 2.0 flow
│   ├── services/
│   │   ├── gmail.py             # Gmail API: search, dedup, fetch
│   │   └── gdocs.py             # Docs API: download, alias map
│   ├── agents/
│   │   ├── extraction.py        # Gemini agent: extract acts, decisions, todos
│   │   ├── financial.py         # Gemini agent: financial sensitivity scan
│   │   └── writer.py            # Gemini agent: write MOM markdown
│   ├── models/
│   │   ├── transcript.py        # Pydantic models for transcript data
│   │   └── mom.py               # Pydantic models for MOM output
│   └── routers/
│       ├── auth.py              # /auth endpoints
│       ├── transcripts.py       # /transcripts endpoints
│       └── mom.py               # /mom endpoints
│
├── static/
│   ├── index.html               # Home page
│   ├── preview.html             # Preview + confirm page
│   ├── result.html              # MOM result page
│   ├── app.js                   # Frontend logic
│   └── style.css                # Styles
│
└── docs/conversations/          # Generated MOMs and transcripts saved here
```

---

## Security Notes

- `credentials.json` and `token.json` are in `.gitignore` — never commit them
- `.env` is in `.gitignore` — never commit your API key
- The app only requests **read-only** access to Gmail and Google Docs
- All data stays on your local machine — nothing is sent to any server other than Google APIs and the Gemini API

---

## Troubleshooting

**`credentials.json not found`**
→ Download it from Google Cloud Console → Credentials and place it in the project root.

**`Tab 'Transcript' not found`**
→ The Google Doc may use a different tab name. Open the Doc and check the tab title. The downloader looks for a tab named "Transcript" by default.

**`No unprocessed transcript emails found`**
→ Try increasing the lookback days. Or use **Tier 2** and paste the Google Doc URL directly from the email.

**Gemini API errors**
→ Check that `GEMINI_API_KEY` in your `.env` is correct and that the free quota is not exhausted.

**OAuth consent screen warning ("This app is not verified")**
→ This is normal for a development/test app. Click **Advanced → Go to mom-agent (unsafe)** to proceed. This warning only appears because the app has not been submitted to Google for verification.
