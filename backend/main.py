"""Krishn BETA — FastAPI backend.

Exposes POST /analyze for Gemini-powered code review.
Serves the static frontend so the app can be opened at one URL.
Never executes user-submitted code.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, field_validator

from gemini_service import (
    ALLOWED_LANGUAGES,
    MAX_CODE_LENGTH,
    GeminiConfigError,
    GeminiRequestError,
    analyze_code,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

load_dotenv(BASE_DIR / ".env")

app = FastAPI(
    title="Krishn BETA",
    description="AI-powered code explainer, debugger, and quality analyzer.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    code: str = Field(..., description="Source code to analyze")
    language: str = Field(..., description="Programming language")
    beginner_mode: bool = False

    @field_validator("code")
    @classmethod
    def code_must_not_be_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("Code cannot be empty.")
        if len(value) > MAX_CODE_LENGTH:
            raise ValueError(
                f"Code is too long. Maximum length is {MAX_CODE_LENGTH} characters."
            )
        return value

    @field_validator("language")
    @classmethod
    def language_must_be_supported(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Please select a programming language.")
        for option in ALLOWED_LANGUAGES:
            if option.lower() == cleaned.lower():
                return option
        raise ValueError(
            "Unsupported language. Choose Python, C, C++, Java, or JavaScript."
        )


@app.exception_handler(RequestValidationError)
async def validation_handler(_request, exc: RequestValidationError) -> JSONResponse:
    messages = []
    for error in exc.errors():
        msg = str(error.get("msg", "Invalid request"))
        messages.append(msg.replace("Value error, ", ""))
    detail = messages[0] if messages else "Invalid request. Check your code and language."
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "Krishn BETA"}


@app.post("/analyze")
def analyze(payload: AnalyzeRequest) -> dict:
    try:
        return analyze_code(
            code=payload.code,
            language=payload.language,
            beginner_mode=payload.beginner_mode,
        )
    except GeminiConfigError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while analyzing your code. Please try again.",
        )


@app.get("/")
def index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend files were not found.")
    return FileResponse(index_path)


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="frontend")
