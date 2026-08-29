# Krishn BETA

AI-powered **code explainer**, **debugger**, and **code quality analyzer**.

Paste source code, choose a language, and Krishn BETA uses Google Gemini to explain the program, find bugs, suggest a fix, and score code quality.

User-submitted code is **never executed** on the server. It is sent to Gemini for analysis only.

## Features

- Explain what code does and the main concepts it uses
- Line-by-line walkthrough
- Bug and error report with severity badges (Low / Medium / High)
- Corrected code with a **Copy Code** button
- Explanation of changes
- Time and space complexity
- Quality score with a progress indicator
- Practical improvement suggestions
- Beginner Mode: “Explain like a beginner”
- Character counter, example snippets, download analysis as `.txt`
- Dark developer-tool interface (desktop two-column, mobile single-column)

## Tech stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **Backend:** Python, FastAPI, Uvicorn
- **AI:** Google Gemini API (`google-genai`)
- **Config:** `.env` via `python-dotenv`

No database. The frontend talks to the backend over REST (`POST /analyze`).

## Project structure

```
Krishn BETA/
├── backend/
│   ├── main.py
│   ├── gemini_service.py
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── .env
├── .env.example
├── .gitignore
└── README.md
```

## Setup

1. Install **Python 3.10+**.
2. Create a virtual environment (recommended):

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

macOS / Linux:

```bash
source .venv/bin/activate
```

3. Install backend dependencies:

```bash
pip install -r backend/requirements.txt
```

## Environment variables

Copy `.env.example` to `.env` (already present in this repo as a template) and set your key:

```
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.6-flash
```

| Variable         | Required | Description                                      |
|------------------|----------|--------------------------------------------------|
| `GEMINI_API_KEY` | Yes      | API key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `GEMINI_MODEL`   | No       | Model name. Default: `gemini-3.6-flash`         |

The API key is loaded on the **backend only**. It is never sent to the browser.

## How to run

From the project root:

```bash
python -m uvicorn main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

Or from the `backend` folder:

```bash
cd backend
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Then open:

- App UI: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- Health check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

The FastAPI server also serves the frontend files, so you do not need a separate frontend server.

## API

### `GET /health`

Returns `{ "status": "ok", "service": "Krishn BETA" }`.

### `POST /analyze`

Request body:

```json
{
  "code": "print('hello')",
  "language": "Python",
  "beginner_mode": true
}
```

Supported languages: `Python`, `C`, `C++`, `Java`, `JavaScript`.

Maximum code length: **15,000** characters.

Successful response (shape):

```json
{
  "overview": {
    "what_it_does": "...",
    "main_concepts": ["..."]
  },
  "explanation": "...",
  "line_by_line": [
    { "line": 1, "code": "...", "explanation": "..." }
  ],
  "errors": [
    {
      "type": "Runtime Risk",
      "problem": "...",
      "why": "...",
      "severity": "High"
    }
  ],
  "fixed_code": "...",
  "changes": "...",
  "complexity": {
    "time": "O(n)",
    "space": "O(1)",
    "explanation": "..."
  },
  "quality_score": 72,
  "improvements": {
    "readability": ["..."],
    "performance": ["..."],
    "error_handling": ["..."],
    "structure": ["..."]
  }
}
```

Common error responses:

| Status | When |
|--------|--------|
| 422 | Empty code, missing/unsupported language, or code too long |
| 401 | Missing or invalid Gemini API key |
| 502 | Gemini request failed or returned invalid JSON |

## Screenshots

Add screenshots of the editor and analysis panels here after you run the app locally.

- `docs/editor.png` — source editor
- `docs/analysis.png` — overview and quality score
- `docs/bugs.png` — bugs & errors tab

## Future improvements

- Syntax highlighting in the editor
- Save recent analyses in the browser (`localStorage`)
- More languages (Go, TypeScript, Rust)
- Diff view between original and fixed code
- Optional export as Markdown or PDF

## Security notes

- Keep `.env` out of version control (see `.gitignore`).
- Do not put `GEMINI_API_KEY` in frontend JavaScript.
- The backend validates language and code length.
- This app does **not** compile or run user code.
