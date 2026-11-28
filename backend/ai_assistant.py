"""
Conversational AI Integration for VA Assist
Provides natural, context-aware question answering powered by OpenAI API.
Handles general queries, technology, education, science, and everyday conversation.
Securely reads OPENAI_API_KEY from environment variables and falls back gracefully.
"""

from __future__ import annotations

import os
import re
from typing import Optional, Tuple
from dotenv import load_dotenv
import requests

_backend_env = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_backend_env):
    load_dotenv(_backend_env, override=False)
else:
    load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"

# System persona for VA Assist voice interactions
SYSTEM_PROMPT = (
    "You are VA Assist, an AI voice assistant designed to assist users hands-free. "
    "Keep answers concise, conversational, and direct (1 to 3 sentences maximum) "
    "because your response will be spoken aloud to the user. "
    "Do not output markdown tables, asterisks, bullet points, or complex formatting."
)


def is_ai_available() -> bool:
    """Check if OpenAI API key is configured."""
    return bool(OPENAI_API_KEY)


def ask_ai(question: str) -> Tuple[bool, str]:
    """
    Query the OpenAI API for general knowledge, technical answers, or conversational QA.
    Returns (success, response_text).
    """
    global OPENAI_API_KEY
    if not OPENAI_API_KEY:
        # Re-check environment in case .env was modified
        OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

    if not OPENAI_API_KEY:
        return False, (
            "OpenAI API key is not configured. Please set the OPENAI_API_KEY in your .env file "
            "to enable conversational AI responses."
        )

    try:
        payload = {
            "model": OPENAI_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question.strip()},
            ],
            "max_tokens": 150,
            "temperature": 0.7,
        }
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        res = requests.post(OPENAI_ENDPOINT, json=payload, headers=headers, timeout=12)
        if res.status_code == 200:
            data = res.json()
            content = data["choices"][0]["message"]["content"].strip()
            # Clean spoken speech
            cleaned = re.sub(r"[\*#_`]", "", content)
            return True, cleaned
        elif res.status_code == 401:
            return False, "Your OpenAI API key appears to be invalid or unauthorized."
        elif res.status_code == 429:
            return False, "OpenAI rate limit or quota exceeded. Please check your billing settings."
        else:
            return False, f"OpenAI request failed with status code {res.status_code}."
    except requests.exceptions.Timeout:
        return False, "OpenAI request timed out. Please check your internet connection."
    except Exception as exc:
        return False, f"Conversational AI service error: {exc}"
