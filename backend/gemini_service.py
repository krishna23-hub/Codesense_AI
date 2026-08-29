"""Gemini-powered code analysis service.

This module builds the reviewer prompt, calls Google Gemini, and
normalizes the result into a stable JSON shape for the frontend.
User code is never executed — it is only sent to Gemini for review.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


ALLOWED_LANGUAGES = ("Python", "C", "C++", "Java", "JavaScript")
MAX_CODE_LENGTH = 15_000

_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


class GeminiConfigError(Exception):
    """Raised when the API key is missing or clearly invalid."""


class GeminiRequestError(Exception):
    """Raised when Gemini cannot be reached or returns an unusable reply."""


def _system_prompt(beginner_mode: bool) -> str:
    tone = (
        "Explain everything in simple beginner-friendly language. "
        "Avoid unnecessary jargon. When a technical term is needed, "
        "briefly define it in plain words."
        if beginner_mode
        else "Use clear, professional language suitable for developers. "
        "Be precise but still easy to follow."
    )

    return f"""You are Krishn BETA: Code Explainer, Debugger, Code Reviewer, and Programming Teacher.

Your job is to ANALYZE the submitted source code. Never run, compile, or execute the code.

{tone}

Return ONLY valid JSON. Do not wrap it in markdown. Do not add commentary outside JSON.

The JSON MUST match this exact schema:
{{
  "overview": {{
    "what_it_does": "2-4 sentences describing what the code does",
    "main_concepts": ["concept1", "concept2"]
  }},
  "explanation": "A clear explanation of the program as a whole",
  "line_by_line": [
    {{"line": 1, "code": "the source line", "explanation": "what this line does"}}
  ],
  "errors": [
    {{
      "type": "Syntax Error | Logic Bug | Runtime Risk | Style Issue | etc.",
      "problem": "what is wrong",
      "why": "why it happens / why it is a problem",
      "severity": "Low" | "Medium" | "High"
    }}
  ],
  "fixed_code": "complete corrected program in the same language",
  "changes": "Explain what you changed and why. Use short paragraphs or numbered points.",
  "complexity": {{
    "time": "O(...)",
    "space": "O(...)",
    "explanation": "short explanation of the complexity"
  }},
  "quality_score": 0,
  "improvements": {{
    "readability": ["suggestion"],
    "performance": ["suggestion"],
    "error_handling": ["suggestion"],
    "structure": ["suggestion"],
    "general": ["suggestion"]
  }}
}}

Rules:
- quality_score is an integer from 0 to 100.
- If the code has no real bugs, set "errors" to an empty array [].
- Always provide a complete "fixed_code" program (even if only small cleanups).
- For line_by_line, skip blank lines; cover meaningful lines (cap at 80 entries).
- main_concepts should have 3 to 8 items.
- Each improvements list should have 1 to 4 practical suggestions.
- If the snippet is incomplete, still analyze what is present and note assumptions.
"""


def _user_prompt(code: str, language: str) -> str:
    return (
        f"Programming language: {language}\n\n"
        f"Source code to analyze:\n"
        f"---BEGIN CODE---\n{code}\n---END CODE---"
    )


def _response_text(response: Any) -> str:
    """Pull text from a Gemini response, including blocked or partial replies."""
    try:
        text = getattr(response, "text", None)
        if text and str(text).strip():
            return str(text)
    except Exception:
        pass

    chunks: list[str] = []
    for candidate in getattr(response, "candidates", None) or []:
        content = getattr(candidate, "content", None)
        for part in getattr(content, "parts", None) or []:
            part_text = getattr(part, "text", None)
            if part_text:
                chunks.append(str(part_text))
    if chunks:
        return "".join(chunks)

    raise GeminiRequestError(
        "Gemini returned an empty response. Try a smaller snippet, or try again."
    )


def _extract_json(text: str) -> dict[str, Any]:
    """Parse JSON from a model reply, including fenced or slightly messy output."""
    if not text or not text.strip():
        raise GeminiRequestError("Gemini returned an empty response.")

    candidates = [text.strip()]
    fenced = _JSON_FENCE.search(text)
    if fenced:
        candidates.insert(0, fenced.group(1).strip())

    # If extra prose surrounds the object, try the outermost braces.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])

    last_error: Exception | None = None
    for raw in candidates:
        cleaned = raw.strip().lstrip("\ufeff")
        cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
        try:
            data = json.loads(cleaned)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError as exc:
            last_error = exc
            try:
                data, _ = json.JSONDecoder().raw_decode(cleaned)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                continue

    raise GeminiRequestError(
        "Gemini returned data that was not valid JSON. Please try again."
    ) from last_error


def _as_list_of_str(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value)]


def _normalize_errors(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return []

    allowed = {"Low", "Medium", "High"}
    result: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        severity = str(item.get("severity", "Medium")).strip().title()
        if severity not in allowed:
            severity = "Medium"
        result.append(
            {
                "type": str(item.get("type") or "Issue").strip(),
                "problem": str(item.get("problem") or "").strip(),
                "why": str(item.get("why") or "").strip(),
                "severity": severity,
            }
        )
    return result


def _normalize_line_by_line(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []

    lines: list[dict[str, Any]] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            continue
        try:
            line_no = int(item.get("line", index))
        except (TypeError, ValueError):
            line_no = index
        lines.append(
            {
                "line": line_no,
                "code": str(item.get("code") or "").rstrip(),
                "explanation": str(item.get("explanation") or "").strip(),
            }
        )
        if len(lines) >= 80:
            break
    return lines


def _normalize_overview(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        return {"what_it_does": raw.strip(), "main_concepts": []}
    if not isinstance(raw, dict):
        return {"what_it_does": "", "main_concepts": []}
    return {
        "what_it_does": str(
            raw.get("what_it_does") or raw.get("summary") or ""
        ).strip(),
        "main_concepts": _as_list_of_str(raw.get("main_concepts")),
    }


def _normalize_improvements(raw: Any) -> dict[str, list[str]]:
    keys = ("readability", "performance", "error_handling", "structure", "general")
    result = {key: [] for key in keys}
    if isinstance(raw, list):
        result["general"] = _as_list_of_str(raw)
        return result
    if not isinstance(raw, dict):
        return result
    for key in keys:
        result[key] = _as_list_of_str(raw.get(key))
    extra: list[str] = []
    for key, value in raw.items():
        if key not in result:
            extra.extend(_as_list_of_str(value))
    if extra:
        result["general"].extend(extra)
    return result


def normalize_analysis(data: dict[str, Any]) -> dict[str, Any]:
    """Force Gemini output into the contract the frontend expects."""
    overview = _normalize_overview(data.get("overview"))

    try:
        score = int(data.get("quality_score", 0) or 0)
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(100, score))

    complexity_raw = data.get("complexity")
    if not isinstance(complexity_raw, dict):
        complexity_raw = {}

    return {
        "overview": overview,
        "explanation": str(data.get("explanation") or "").strip(),
        "line_by_line": _normalize_line_by_line(data.get("line_by_line")),
        "errors": _normalize_errors(data.get("errors")),
        "fixed_code": str(data.get("fixed_code") or "").strip(),
        "changes": str(data.get("changes") or "").strip(),
        "complexity": {
            "time": str(complexity_raw.get("time") or "N/A").strip(),
            "space": str(complexity_raw.get("space") or "N/A").strip(),
            "explanation": str(complexity_raw.get("explanation") or "").strip(),
        },
        "quality_score": score,
        "improvements": _normalize_improvements(data.get("improvements")),
    }


def analyze_code(code: str, language: str, beginner_mode: bool) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "GEMINI_API_KEY":
        raise GeminiConfigError(
            "Gemini API key is missing. Add GEMINI_API_KEY to your .env file."
        )

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.6-flash").strip() or "gemini-3.6-flash"
    client = genai.Client(api_key=api_key)
    last_json_error: Exception | None = None

    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=_user_prompt(code, language),
                config=types.GenerateContentConfig(
                    system_instruction=_system_prompt(beginner_mode),
                    temperature=0.2 if attempt == 0 else 0.0,
                    response_mime_type="application/json",
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        disable=True
                    ),
                ),
            )
        except GeminiConfigError:
            raise
        except Exception as exc:
            message = str(exc).lower()
            if "api key" in message or ("invalid" in message and "key" in message):
                raise GeminiConfigError(
                    "The Gemini API key looks invalid. Check GEMINI_API_KEY in .env."
                ) from exc
            if "quota" in message or "429" in message:
                raise GeminiRequestError(
                    "Gemini rate limit or quota was reached. Try again in a moment."
                ) from exc
            if "404" in message or "not found" in message or "no longer available" in message:
                raise GeminiRequestError(
                    "The configured Gemini model is unavailable. Set GEMINI_MODEL in .env to a current model such as gemini-3.6-flash."
                ) from exc
            raise GeminiRequestError(
                "Could not reach Gemini. Check your internet connection and try again."
            ) from exc

        try:
            parsed = _extract_json(_response_text(response))
            return normalize_analysis(parsed)
        except GeminiRequestError as exc:
            last_json_error = exc
            if attempt == 0:
                continue
            raise

    raise last_json_error or GeminiRequestError(
        "Gemini returned data that was not valid JSON. Please try again."
    )
