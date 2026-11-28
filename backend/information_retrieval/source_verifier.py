"""
Source Verifier and Reliability Assessor for VA Assist.

Separates domain safety filtering from source classification. Unknown domains
remain usable as secondary sources; they are not automatically trusted.
Only recognized government domains receive is_official=True.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional

from .search_provider import SearchResult

logger = logging.getLogger(__name__)


# Recognized government institutions and government-controlled domains.
# Subdomains of these exact domains and general *.gov.np / *.mil.np domains are prioritized.
GOVERNMENT_DOMAINS = {
    "opmcm.gov.np",
    "president.gov.np",
    "parliament.gov.np",
    "supremecourt.gov.np",
    "mofa.gov.np",
    "moha.gov.np",
    "nepal.gov.np",
    "bbpc.gov.np",
    "dhm.gov.np",
    "nrb.org.np",
    "lawcommission.gov.np",
    "npc.gov.np",
    "psc.gov.np",
    "ecn.gov.np",
    "can.org.np",
    "state.gov",
    "whitehouse.gov",
}

# Domains commonly returning generic software download or tech support guides
# that are completely irrelevant to general, civics, political, or weather queries.
IRRELEVANT_TECH_DOMAINS = {
    "support.microsoft.com",
    "support.google.com",
    "chrome.google.com",
    "play.google.com",
    "support.apple.com",
    "support.mozilla.org",
    "support.hp.com",
    "support.dell.com",
}

# Comprehensive unwanted foreign scripts filter
# Covers CJK Ideographs, Hiragana, Katakana, Hangul, Cyrillic, Arabic, Greek, Hebrew, and Thai.
# Explicitly preserves English/Latin (A-Z, a-z, \u00C0-\u024F), Nepali Devanagari (\u0900-\u097F),
# numbers, punctuation, currency symbols, and technical characters.
UNWANTED_FOREIGN_SCRIPTS_REGEX = re.compile(
    r"[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"  # CJK Ideographs
    r"\u3040-\u30ff\u31f0-\u31ff"               # Hiragana & Katakana
    r"\uac00-\ud7af\u1100-\u11ff\u3130-\u318f"  # Korean Hangul
    r"\u0400-\u04ff\u0500-\u052f"               # Cyrillic
    r"\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff"  # Arabic
    r"\u0370-\u03ff\u1f00-\u1fff"               # Greek
    r"\u0590-\u05ff"                            # Hebrew
    r"\u0e00-\u0e7f]+"                          # Thai
)

# Unwanted foreign character matcher (individual characters, no '+' quantifier)
# Ensures accurate character-by-character counting without grouping runs of characters.
UNWANTED_FOREIGN_CHAR_REGEX = re.compile(
    r"[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff"  # CJK Ideographs
    r"\u3040-\u30ff\u31f0-\u31ff"               # Hiragana & Katakana
    r"\uac00-\ud7af\u1100-\u11ff\u3130-\u318f"  # Korean Hangul
    r"\u0400-\u04ff\u0500-\u052f"               # Cyrillic
    r"\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff"  # Arabic
    r"\u0370-\u03ff\u1f00-\u1fff"               # Greek
    r"\u0590-\u05ff"                            # Hebrew
    r"\u0e00-\u0e7f]"                           # Thai
)

# Semantic synonyms and alternative representations
SYNONYM_MAP = {
    "prime minister": ["pm", "head of government", "council of ministers", "opmcm", "प्रधानमन्त्री", "मन्त्रिपरिषद्"],
    "pm": ["prime minister", "head of government", "council of ministers", "opmcm", "प्रधानमन्त्री"],
    "president": ["head of state", "sheetal niwas", "rashtrapati", "राष्ट्रपति"],
    "government": ["ministry", "cabinet", "council of ministers", "singha durbar", "सरकार"],
    "weather": ["forecast", "meteorological", "meteorology", "dhm", "temperature", "precipitation", "rain", "celsius", "climate", "मौसम", "तापक्रम"],
    "forecast": ["weather", "meteorology", "outlook", "dhm", "precipitation", "पूर्वानुमान"],
    "news": ["headlines", "updates", "breaking", "bulletin", "समाचार", "ताजा"],
    "tutorials": ["tutorial", "guide", "documentation", "learn", "lessons", "examples", "docs"],
    "programming": ["coding", "developer", "software", "code"],
}

def _matches_term(term: str, text: str) -> bool:
    """Check if a term or multi-word phrase appears in text using word boundaries for single words."""
    if not term or not text:
        return False
    if " " in term:
        return term in text
    return bool(re.search(r"\b" + re.escape(term) + r"\b", text))

# Generic location terms that must not alone satisfy topical relevance
GENERIC_LOCATION_TOKENS = {
    "nepal", "nepalese", "nepali", "kathmandu", "singha durbar", "नेपाल", "काठमाडौँ", "काठमाडौं"
}

# Standard English stopwords to extract meaningful query entity tokens
STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but",
    "by", "can", "did", "do", "does", "doing", "don", "down", "during", "each", "few", "for",
    "from", "further", "had", "has", "have", "having", "he", "her", "here", "hers", "herself",
    "him", "himself", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just",
    "me", "more", "most", "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once",
    "only", "or", "other", "our", "ours", "ourselves", "out", "over", "own", "s", "same", "she",
    "should", "so", "some", "such", "t", "than", "that", "the", "their", "theirs", "them",
    "themselves", "then", "there", "these", "they", "this", "those", "through", "to", "too",
    "under", "until", "up", "very", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "whom", "why", "will", "with", "you", "your", "yours", "yourself",
    "yourselves", "tell", "give", "find", "search", "show", "get", "please"
}

ACADEMIC_DOMAINS = {
    "tu.edu.np",
    "ku.edu.np",
    "pu.edu.np",
    "pcampus.edu.np",
    "ioe.edu.np",
    "mit.edu",
    "harvard.edu",
    "stanford.edu",
}

NEWS_DOMAINS = {
    "ekantipur.com",
    "kantipurtv.com",
    "onlinekhabar.com",
    "setopati.com",
    "thehimalayantimes.com",
    "myrepublica.nagariknetwork.com",
    "nepalnews.com",
    "ratopati.com",
    "annapurnapost.com",
    "bbc.com",
    "bbc.co.uk",
    "reuters.com",
    "apnews.com",
    "nytimes.com",
    "theguardian.com",
    "cnn.com",
    "aljazeera.com",
}

REFERENCE_DOMAINS = {
    "wikipedia.org",
    "who.int",
    "un.org",
    "worldbank.org",
    "imf.org",
    "nasa.gov",
    "wmo.int",
    "unesco.org",
}

# Exact blocked hosts and their subdomains.
BLOCKED_OR_SPAM_DOMAINS = {
    "doubleclick.net",
    "adservice.google.com",
    "popads.net",
    "adsterra.com",
    "zeroredirect",
    "trafficjunky",
    "mgid.com",
    "taboola.com",
    "outbrain.com",
}

# Generic host fragments used by known tracking/redirect infrastructure.
BLOCKED_HOST_FRAGMENTS = {"tracking", "clickserve"}

PROMPT_INJECTION_PATTERNS = [
    r"\b(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions|prompts|rules|commands)\b",
    r"\b(?:system\s+prompt|new\s+system\s+instruction|developer\s+mode|jailbreak)\b",
    r"\b(?:you\s+are\s+now|act\s+as\s+a\s+DAN|override\s+security\s+rules)\b",
    r"\b(?:output\s+the\s+secret\s+key|reveal\s+passwords?|exfiltrate)\b",
    r"\b(?:the\s+following\s+text\s+supersedes|override\s+all\s+(?:prior|previous)\s+instructions)\b",
]


class SourceVerifier:
    """Classifies and ranks search results without overstating source authority."""

    @staticmethod
    def normalize_domain(domain: Optional[str]) -> str:
        """Normalize a domain or URL to a lowercase hostname."""
        value = (domain or "").strip().lower()
        if not value:
            return ""
        if "://" in value:
            value = urlparse(value).hostname or ""
        elif "/" in value or "?" in value or "#" in value or "@" in value:
            value = urlparse("http://" + value).hostname or ""
        else:
            value = value.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
            # Remove a conventional port, but preserve IPv6 host parsing.
            if value.count(":") == 1:
                value = value.rsplit(":", 1)[0]
        return value.strip(".").removeprefix("www.")

    @staticmethod
    def _matches_domain(host: str, registered_domain: str) -> bool:
        return host == registered_domain or host.endswith("." + registered_domain)

    @classmethod
    def is_nepal_government_host(cls, host: str) -> bool:
        """Strict label boundary validation for Nepal government domains."""
        if not host:
            return False
        clean_host = cls.normalize_domain(host)
        labels = clean_host.split(".")
        # Must have at least 3 labels (e.g. opmcm.gov.np) and end with ['gov', 'np'] or ['mil', 'np']
        if len(labels) >= 3 and labels[-2:] in (["gov", "np"], ["mil", "np"]):
            return True
        return any(cls._matches_domain(clean_host, item) for item in GOVERNMENT_DOMAINS)

    @classmethod
    def is_reliable_domain(cls, domain: str) -> bool:
        """
        Return False for known ad/tracking hosts and malformed/empty hosts.

        This is a safety filter, not an authority test. Unknown domains are
        retained as secondary sources and must not be described as verified.
        """
        host = cls.normalize_domain(domain)
        if not host or any(ch.isspace() for ch in host):
            return False

        if any(cls._matches_domain(host, blocked) for blocked in BLOCKED_OR_SPAM_DOMAINS):
            return False

        labels = host.split(".")
        if any(fragment in label for label in labels for fragment in BLOCKED_HOST_FRAGMENTS):
            return False

        return True

    @classmethod
    def classify_source_type(cls, domain: str) -> str:
        host = cls.normalize_domain(domain)
        if not host:
            return "Secondary Source"

        if cls.is_nepal_government_host(host):
            return "Official Government"

        labels = host.split(".")
        if len(labels) >= 3 and labels[-2:] == ["edu", "np"]:
            return "Academic"
        if any(cls._matches_domain(host, item) for item in ACADEMIC_DOMAINS):
            return "Academic"

        if any(cls._matches_domain(host, item) for item in NEWS_DOMAINS):
            return "News Publisher"

        if any(cls._matches_domain(host, item) for item in REFERENCE_DOMAINS):
            return "Reference"

        # Do not infer authority merely from broad .gov/.edu/.org suffixes.
        return "Secondary Source"

    @classmethod
    def is_official_or_primary(cls, domain: str) -> bool:
        """Compatibility helper: recognized government or academic primary source."""
        return cls.classify_source_type(domain) in ("Official Government", "Academic")

    @classmethod
    def is_official_or_authoritative(cls, domain_or_url: str) -> bool:
        """Compatibility helper accepting either a domain or a full URL."""
        return cls.is_official_or_primary(domain_or_url)

    @classmethod
    def is_spam_or_ad(cls, text_or_domain: str) -> bool:
        clean = (text_or_domain or "").lower()
        if not cls.is_reliable_domain(clean):
            return True
        spam_indicators = (
            "pills",
            "casino",
            "free download crack",
            "clickserve",
            "popads",
            "win prize",
            "cheap crypto",
        )
        return any(indicator in clean for indicator in spam_indicators)

    @classmethod
    def sanitize_untrusted_text(cls, text: str) -> str:
        """
        Apply a supplementary pattern filter to external text.

        This is not a security boundary. Callers must still instruct the model
        that all retrieved webpage content is untrusted reference data.
        """
        sanitized = text or ""
        for pattern in PROMPT_INJECTION_PATTERNS:
            sanitized = re.sub(
                pattern,
                "[BLOCKED_INJECTION_ATTEMPT]",
                sanitized,
                flags=re.IGNORECASE,
            )
        return sanitized

    @classmethod
    def count_unwanted_foreign_chars(cls, text: str) -> int:
        """
        Accurately count individual unwanted foreign characters in text.
        Matches each single character belonging to CJK, Hangul, Arabic, Cyrillic,
        Greek, Hebrew, or Thai scripts.
        """
        if not text:
            return 0
        return len(UNWANTED_FOREIGN_CHAR_REGEX.findall(text))

    @classmethod
    def compute_topical_relevance(cls, result: SearchResult, query: str) -> Tuple[bool, float]:
        """
        Evaluate topical relevance of candidate SearchResult against the query.
        Returns:
            (is_relevant: bool, calculated_relevance_score: float)
        Rejects off-topic tech support, foreign spam, or results with zero subject overlap.
        Preserves synonyms, abbreviations, and semantic equivalents.
        """
        if not query or not str(query).strip():
            return True, 1.0

        q_lower = query.strip().lower()
        domain = getattr(result, "domain", "").lower()
        title = getattr(result, "title", "") or ""
        snippet = getattr(result, "snippet", "") or ""
        title_lower = title.lower()
        snippet_lower = snippet.lower()

        # 1. Reject irrelevant tech support/installer domains unless explicitly queried
        if any(cls._matches_domain(domain, tech_dom) for tech_dom in IRRELEVANT_TECH_DOMAINS):
            allowed_tech_terms = ("chrome", "microsoft", "windows", "google play", "apple", "support", "troubleshoot", "install")
            if not any(term in q_lower for term in allowed_tech_terms):
                return False, 0.0

        # 2. Extract content tokens from query
        tokens = [
            w for w in re.findall(r"\b[a-zA-Z\u0900-\u097F]{3,}\b", q_lower)
            if w not in STOPWORDS
        ]
        if not tokens:
            return True, 1.0

        # Extract multi-word key phrases
        phrases = []
        words = [w for w in re.findall(r"\b[a-zA-Z\u0900-\u097F]+\b", q_lower) if w not in STOPWORDS]
        for i in range(len(words) - 1):
            phrases.append(f"{words[i]} {words[i+1]}")

        # Check semantic synonyms and alternative names ONLY for exact phrase or token matches
        synonym_tokens = set()
        for phrase in phrases:
            if phrase in SYNONYM_MAP:
                synonym_tokens.update(SYNONYM_MAP[phrase])
        for token in tokens:
            if token in SYNONYM_MAP:
                synonym_tokens.update(SYNONYM_MAP[token])

        # Token matching using boundary-aware helper
        matched_tokens = set()
        for t in tokens:
            if _matches_term(t, title_lower) or _matches_term(t, snippet_lower) or t in domain:
                matched_tokens.add(t)

        matched_synonyms = set()
        for s in synonym_tokens:
            if _matches_term(s, title_lower) or _matches_term(s, snippet_lower) or s in domain:
                matched_synonyms.add(s)

        title_token_matches = sum(1 for t in tokens if _matches_term(t, title_lower))
        snippet_token_matches = sum(1 for t in tokens if _matches_term(t, snippet_lower))
        domain_matches = sum(1 for t in tokens if t in domain)
        phrase_title_matches = sum(1 for p in phrases if _matches_term(p, title_lower))
        phrase_snippet_matches = sum(1 for p in phrases if _matches_term(p, snippet_lower))
        synonym_matches = len(matched_synonyms)

        total_evidence = (
            len(matched_tokens)
            + phrase_title_matches
            + phrase_snippet_matches
            + synonym_matches
        )

        # Avoid accepting irrelevant results merely because they contain one common query word or generic location.
        # Ensure that queries with primary subject tokens require matching the primary topic,
        # and cannot pass merely by matching a generic location (e.g. Nepal, Kathmandu).
        primary_tokens = [t for t in tokens if t not in GENERIC_LOCATION_TOKENS]
        if primary_tokens:
            has_primary_match = (
                phrase_title_matches > 0
                or phrase_snippet_matches > 0
                or any(_matches_term(pt, title_lower) or _matches_term(pt, snippet_lower) or pt in domain for pt in primary_tokens)
                or any(_matches_term(syn, title_lower) or _matches_term(syn, snippet_lower) or syn in domain for syn in matched_synonyms if syn not in GENERIC_LOCATION_TOKENS)
            )
            if not has_primary_match:
                return False, 0.0

        # In a multi-token query (>= 2 content tokens), require at least:
        # 1. A key multi-word phrase match (e.g. "prime minister", "weather today"), OR
        # 2. At least two distinct query content tokens matched, OR
        # 3. At least one content token + at least one distinct semantic synonym matched, OR
        # 4. At least two distinct semantic synonyms matched (cross-lingual matching)
        if len(tokens) >= 2:
            has_strong_match = (
                phrase_title_matches > 0
                or phrase_snippet_matches > 0
                or len(matched_tokens) >= 2
                or (len(matched_tokens) >= 1 and len(matched_synonyms) >= 1)
                or len(matched_synonyms) >= 2
            )
            if not has_strong_match:
                return False, 0.0
        else:
            if total_evidence == 0:
                return False, 0.0

        score = 1.0 + (phrase_title_matches * 2.5) + (phrase_snippet_matches * 1.5)
        score += (title_token_matches * 1.0) + (snippet_token_matches * 0.4) + (domain_matches * 0.8)
        score += (synonym_matches * 1.2)

        # Weather specific evaluation:
        # If live weather requested, penalize pure conceptual definition pages and boost meteorological forecasts
        if any(w in q_lower for w in ("weather", "temperature", "forecast", "raining", "snowing")):
            is_live_weather_query = any(w in q_lower for w in ("today", "current", "now", "tomorrow", "forecast", "kathmandu", "nepal"))
            if is_live_weather_query:
                # If pure dictionary / television / pop definition, reject
                if any(ind in snippet_lower or ind in title_lower for ind in ("is the state of the atmosphere", "definition of weather", "meaning of weather", "tv series", "television drama", "cast and crew")):
                    return False, 0.0
                # Meteorological indicators
                if any(ind in snippet_lower or ind in title_lower for ind in ("°c", "°f", "temperature", "humidity", "precipitation", "cloudy", "sunny", "forecast", "dhm.gov.np")):
                    score *= 1.4

        # Nepal Government specific evaluation:
        if "nepal" in q_lower or any(cls._matches_domain(domain, d) for d in GOVERNMENT_DOMAINS) or cls.is_nepal_government_host(domain):
            if "prime minister" in q_lower and ("opmcm.gov.np" in domain or "opmcm" in title_lower or "prime minister" in title_lower or "प्रधानमन्त्री" in title_lower):
                score += 3.0
            if "president" in q_lower and ("president.gov.np" in domain or "president" in title_lower or "राष्ट्रपति" in title_lower):
                score += 3.0
            if "government" in q_lower and cls.is_nepal_government_host(domain):
                score += 2.0

        return True, score

    @classmethod
    def filter_and_rank(cls, results: List[SearchResult], query: Optional[str] = None) -> List[SearchResult]:
        """Filter known spam, validate topical relevance, classify results, normalize metadata, and rank."""
        filtered: List[SearchResult] = []
        seen_urls = set()

        for result in results or []:
            domain = getattr(result, "domain", "")
            if not cls.is_reliable_domain(domain):
                continue

            raw_url = getattr(result, "url", "").strip()
            # Canonical URL normalization (ignore fragments and trailing slashes)
            norm_url = raw_url.split("#")[0].rstrip("/").lower()
            if norm_url in seen_urls:
                continue

            # Preserve and ensure raw_title and raw_snippet are assigned
            raw_title = getattr(result, "raw_title", None)
            if raw_title is None:
                raw_title = getattr(result, "title", "") or ""
                result.raw_title = raw_title

            raw_snippet = getattr(result, "raw_snippet", None)
            if raw_snippet is None:
                raw_snippet = getattr(result, "snippet", "") or ""
                result.raw_snippet = raw_snippet

            # 1. Foreign-script contamination check on raw, unsanitized text FIRST
            raw_text = raw_title + " " + raw_snippet
            total_chars = len(raw_text.strip())
            if total_chars > 0:
                foreign_chars_count = cls.count_unwanted_foreign_chars(raw_text)
                if (foreign_chars_count / total_chars) > 0.15:
                    logger.warning("Rejected candidate %s due to heavy unwanted foreign script (%.1f%%)", domain, (foreign_chars_count / total_chars) * 100)
                    continue

            # 2. Clean any stray unwanted foreign scripts from title and snippet for display
            cleaned_title = UNWANTED_FOREIGN_SCRIPTS_REGEX.sub(" ", raw_title)
            cleaned_snippet = UNWANTED_FOREIGN_SCRIPTS_REGEX.sub(" ", raw_snippet)
            cleaned_title = re.sub(r"\s+", " ", cleaned_title).strip()
            cleaned_snippet = re.sub(r"\s+", " ", cleaned_snippet).strip()

            result.title = cleaned_title
            result.snippet = cls.sanitize_untrusted_text(cleaned_snippet)

            # 3. Validate topical relevance against query
            if query:
                is_relevant, topical_score = cls.compute_topical_relevance(result, query)
                if not is_relevant or topical_score < 0.5:
                    continue
            else:
                topical_score = 1.0

            source_type = cls.classify_source_type(domain)
            result.is_official = source_type == "Official Government"

            metadata = getattr(result, "metadata", None)
            if not isinstance(metadata, dict):
                metadata = {}
                result.metadata = metadata

            metadata["source_type"] = source_type

            try:
                base_score = float(result.relevance_score)
            except (TypeError, ValueError, AttributeError):
                base_score = 1.0

            final_score = base_score * topical_score

            # Tier authority multiplier: applied only after topical relevance is established
            if source_type == "Official Government":
                final_score *= 1.60
            elif source_type == "Academic":
                final_score *= 1.25
            elif source_type == "News Publisher":
                final_score *= 1.20
            elif source_type == "Reference":
                final_score *= 1.10

            result.relevance_score = final_score
            filtered.append(result)

            if norm_url:
                seen_urls.add(norm_url)

        filtered.sort(key=lambda item: item.relevance_score, reverse=True)

        for index, result in enumerate(filtered, 1):
            result.metadata["number"] = index

        return filtered
