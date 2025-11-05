"""
LLM provider helpers for meeting analysis.

Supports:
- Ollama local models via HTTP API
- OpenAI API (optional)

All functions return a Python dict with keys:
  meeting_notes: list[str]
  action_items: list[{task, assignee, deadline}]
  summary: str
"""

from __future__ import annotations

import json
import re
from typing import Dict, Any

import requests

from config import settings


STRICT_PROMPT_HEADER = (
    "You are an expert meeting minutes analyst.\n"
    "Return STRICT JSON ONLY with keys: meeting_notes, action_items, summary.\n\n"
    "Formatting requirements:\n"
    "- meeting_notes: STRING (not array). Write a multi-line outline with numbered sections like:\n"
    "  '1. Section Title:\n"
    "   • concise detail\n"
    "   • concise detail\n"
    "  2. Next Section: …'\n"
    "  Include 4–10 sections covering welcomes, decisions, risks/issues, reminders, initiatives. No filler, no timestamps.\n"
    "- action_items: array of objects with {task, assignee, deadline}.\n"
    "  - task MUST be an imperative, impersonal command (no 'we/I/you').\n"
    "  - Normalize commitments to commands: e.g., 'We need to schedule a follow-up meeting next week' -> 'Schedule follow-up meeting next week'.\n"
    "  - Keep task 5–12 words, specific; prefer verbs: schedule, send, review, prepare, create, update, finalize, confirm, set up, follow up, attend, track.\n"
    "  - EXCLUDE policy/guidance or vague commentary (e.g., 'meetings won't move automatically', 'friendly reminder', 'it's worth', 'we should be thinking').\n"
    "  - Use 'TBD' for assignee/deadline if not stated.\n"
    "- summary: 1–3 neutral sentences capturing the core topics and outcomes.\n"
    "- Do not include timestamps or extraneous prose. Output JSON ONLY, no markdown fences.\n"
    "Summary must reflect major themes and decisions, not greetings or social talk.\n"
    "Action items must be clear, imperative, and relevant to decisions or tasks mentioned.\n"
    "Meeting notes should be concise, bulleted, and informative—no filler or timestamps.\n" 
    "\nExamples of action item phrasing (style to mimic):\n"
    "- 'Review and share feedback on the issue weighting tool'\n"
    "- 'Contact John or Darby for issue header tool access/demo'\n"
    "- 'Update daylight savings dates in the agenda'\n"
    "- 'Review and comment on infra escalation (weekend on-call) proposal'\n"
    "- 'Track progress on the Composer community contribution'\n"
    "- 'Attend or review notes from backend weekly calls; propose improvements'\n"
    "- 'Consider introducing themed or social team calls'\n"
)


def _strip_code_fences(text: str) -> str:
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text)
    return text.strip()


def analyze_with_ollama(transcription: str) -> Dict[str, Any]:
    """Call Ollama chat API and parse a strict JSON response."""
    url = "http://localhost:11434/api/chat"
    model = settings.ollama_model
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": STRICT_PROMPT_HEADER},
            {"role": "user", "content": transcription},
        ],
        "options": {"temperature": 0.2},
    }

    r = requests.post(url, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    content = data.get("message", {}).get("content", "").strip()
    content = _strip_code_fences(content)
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        raise ValueError("Ollama returned non-dict JSON")
    parsed.setdefault("meeting_notes", [])
    parsed.setdefault("action_items", [])
    parsed.setdefault("summary", "")
    return parsed


def analyze_with_openai(transcription: str) -> Dict[str, Any]:
    """Use OpenAI chat completion and parse strict JSON."""
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": STRICT_PROMPT_HEADER},
            {"role": "user", "content": transcription},
        ],
        temperature=0.2,
        max_tokens=800,
    )
    content = resp.choices[0].message.content.strip()
    content = _strip_code_fences(content)
    parsed = json.loads(content)
    if not isinstance(parsed, dict):
        raise ValueError("OpenAI returned non-dict JSON")
    parsed.setdefault("meeting_notes", [])
    parsed.setdefault("action_items", [])
    parsed.setdefault("summary", "")
    return parsed


