"""
Nepali Text Normalization & Intent Recognition
==============================================
Detects Devanagari and common Romanized Nepali utterances, normalizes
punctuation and polite verb endings, extracts search queries, and maps
commands to existing VAssist intents.
"""

import re
from typing import Optional, Dict, Any
from .nepali_commands import NEPALI_COMMANDS

# Unicode range for Devanagari script
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

# Common Romanized Nepali tokens for mixed/Romanized detection
_ROMANIZED_NEPALI_WORDS = {
    "namaste", "sanchai", "kasto", "chha", "tapai", "malai", "dhanyabad",
    "kholnus", "kholidinu", "kholnu", "banda", "garnus", "garnuhos",
    "khojnus", "chalaunus", "roknus", "hajur", "thik", "ramro",
}

_PUNCT_RE = re.compile(r"[।?!.,;:\"'()\[\]{}]+")


def is_nepali_input(text: str) -> bool:
    """Return True if the text contains Devanagari characters or Romanized Nepali."""
    if not text:
        return False
    if _DEVANAGARI_RE.search(text):
        return True
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    return bool(tokens & _ROMANIZED_NEPALI_WORDS)


def normalize_nepali_text(text: str) -> str:
    """Normalize whitespace, punctuation, and common polite endings."""
    cleaned = _PUNCT_RE.sub(" ", str(text or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _extract_search_intent(norm_text: str) -> Optional[Dict[str, Any]]:
    """Extract dynamic search queries from Nepali search commands."""
    # e.g., "गुगलमा Bibek Gupta खोज्नुहोस्" or "गुगलमा Bibek Gupta सर्च गरिदिनुस्"
    m = re.match(
        r"^(?:गुगलमा|google\s+ma)\s+(.+?)\s+(?:खोज्नुहोस्|खोज्नुस्|खोजिदिनुस्|सर्च\s+गर्नुहोस्|सर्च\s+गरिदिनुस्)$",
        norm_text,
        re.IGNORECASE,
    )
    if m:
        query = m.group(1).strip()
        return {
            "intent": "google_search",
            "category": "C. Search Commands",
            "target": f"search google for {query}",
            "query": query,
        }

    # e.g., "युट्युबमा <query> खोज्नुहोस्"
    m_yt = re.match(
        r"^(?:युट्युबमा|youtube\s+ma)\s+(.+?)\s+(?:खोज्नुहोस्|खोज्नुस्|खोजिदिनुस्|सर्च\s+गर्नुहोस्)$",
        norm_text,
        re.IGNORECASE,
    )
    if m_yt:
        query = m_yt.group(1).strip()
        return {
            "intent": "youtube_search",
            "category": "C. Search Commands",
            "target": f"search youtube for {query}",
            "query": query,
        }

    return None


def recognize_nepali_intent(text: str) -> Optional[Dict[str, Any]]:
    """
    Match a Nepali utterance against the registered command inventory.
    Returns a dict with intent, category, target, and optional query, or None.
    """
    norm = normalize_nepali_text(text)
    if not norm:
        return None

    # 1. Dynamic search query extraction
    search_match = _extract_search_intent(norm)
    if search_match:
        return search_match

    norm_lower = norm.lower()

    # 2. Exact normalized match
    for entry in NEPALI_COMMANDS:
        phrase_norm = normalize_nepali_text(entry["phrase"]).lower()
        if "{query}" not in phrase_norm and norm_lower == phrase_norm:
            return dict(entry)

    # 3. Substring / polite-variation match (longest phrase first to avoid ambiguity)
    sorted_entries = sorted(
        [e for e in NEPALI_COMMANDS if "{query}" not in e["phrase"]],
        key=lambda e: len(e["phrase"]),
        reverse=True,
    )
    for entry in sorted_entries:
        phrase_norm = normalize_nepali_text(entry["phrase"]).lower()
        if phrase_norm and phrase_norm in norm_lower:
            return dict(entry)

    return None
