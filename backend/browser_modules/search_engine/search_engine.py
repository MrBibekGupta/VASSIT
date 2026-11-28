
"""
Universal Search Engine
===================================

Features:
- Searches the web for general queries and any website.
- Extracts results from Bing, with DuckDuckGo and Google fallbacks.
- Opens results by number or by website/title.
- Opens URLs in the current browser tab when desktop control is available.
- Stores search results for browser_control.py.
- Provides compatibility aliases for existing VA Assist modules.

File:
backend/browser_modules/search_engine/search_engine.py
"""

import base64
import re
import time
from difflib import SequenceMatcher
from urllib.parse import (
    parse_qs,
    quote_plus,
    unquote,
    urlparse,
)

import requests
from bs4 import BeautifulSoup

try:
    import pyautogui
except ImportError:
    pyautogui = None

try:
    import pyperclip
except ImportError:
    pyperclip = None


# ---------------------------------------------------------
# Configuration and state
# ---------------------------------------------------------

REQUEST_TIMEOUT = 15
MAX_RESULTS = 20

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

_open_url_callback = None

SEARCH_SESSION = {
    "query": "",
    "session_id": "",
    "timestamp": 0.0,
    "provider": "",
    "results": [],
}

def set_open_url_callback(callback):
    """Set the callback used to open URLs in the existing Chrome profile."""
    global _open_url_callback
    _open_url_callback = callback


SESSION_TTL_SECONDS = 600.0

def get_latest_search_session():
    """Return the active search session containing query, timestamp, and ranked results."""
    return dict(SEARCH_SESSION)


def get_active_search_session(max_age_seconds: float = SESSION_TTL_SECONDS) -> dict:
    """Return the active search session if not expired, otherwise return an empty session structure."""
    ts = SEARCH_SESSION.get("timestamp", 0.0)
    if SEARCH_SESSION.get("results") and (time.time() - ts <= max_age_seconds):
        return dict(SEARCH_SESSION)
    return {"query": "", "session_id": "", "timestamp": 0.0, "provider": "", "results": []}


def clear_search_session():
    """Clear active search session results and reset state."""
    global SEARCH_SESSION, CURRENT_RESULTS, CURRENT_QUERY
    SEARCH_SESSION = {
        "query": "",
        "session_id": "",
        "timestamp": 0.0,
        "provider": "",
        "results": [],
    }
    CURRENT_RESULTS = []
    CURRENT_QUERY = ""


MULTI_PART_SUFFIXES = {
    # Nepal
    "edu.np", "gov.np", "org.np", "com.np", "net.np", "mil.np", "aero.np",
    # UK
    "co.uk", "ac.uk", "gov.uk", "org.uk", "ltd.uk", "me.uk", "net.uk", "sch.uk",
    # India
    "co.in", "ac.in", "gov.in", "org.in", "net.in", "res.in", "gen.in",
    # Australia
    "com.au", "edu.au", "gov.au", "org.au", "net.au", "id.au",
    # Japan
    "co.jp", "ac.jp", "go.jp", "or.jp", "ne.jp",
    # Brazil, NZ, SA, Singapore, Malaysia, China, Canada
    "com.br", "gov.br", "edu.br", "org.br",
    "co.nz", "ac.nz", "govt.nz", "org.nz",
    "co.za", "ac.za", "gov.za", "org.za",
    "com.sg", "edu.sg", "gov.sg",
    "com.my", "edu.my", "gov.my",
    "com.cn", "edu.cn", "gov.cn",
    "gc.ca",
}

THIRD_PARTY_AGGREGATORS = {
    "wikipedia", "wikimedia", "wikidata", "facebook", "youtube", "instagram",
    "tiktok", "twitter", "x", "linkedin", "reddit", "tripadvisor", "yelp",
    "quora", "medium", "github", "collegenp", "edusanjal", "shiksha",
    "techradar", "capterra", "g2", "trustpilot", "amazon", "ebay", "coursera",
    "udemy", "khanacademy", "britannica", "investopedia", "fandom", "pinterest",
    "snapchat", "imdb", "rottentomatoes", "healthline", "webmd", "mayoclinic",
}

def parse_registrable_domain(netloc: str) -> tuple:
    """
    Proper registrable-domain parsing, including multi-part public suffixes
    such as .edu.np, .co.uk, .ac.uk, .gov.np, etc.
    Returns: (subdomain, sld, suffix)
    Examples:
      'www.pcps.edu.np' -> ('www', 'pcps', 'edu.np')
      'onlinekhabar.com' -> ('', 'onlinekhabar', 'com')
      'en.wikipedia.org' -> ('en', 'wikipedia', 'org')
      'bedfordshire.ac.uk' -> ('', 'bedfordshire', 'ac.uk')
      'adobe.com' -> ('', 'adobe', 'com')
    """
    clean_host = netloc.lower().split(":")[0].strip()
    parts = clean_host.split(".")
    if len(parts) <= 1:
        return ("", clean_host, "")

    # Check for multi-part suffix
    if len(parts) >= 3:
        two_part_suffix = f"{parts[-2]}.{parts[-1]}"
        if two_part_suffix in MULTI_PART_SUFFIXES:
            suffix = two_part_suffix
            sld = parts[-3]
            subdomain = ".".join(parts[:-3])
            return (subdomain, sld, suffix)

    # Standard single-part suffix
    suffix = parts[-1]
    sld = parts[-2]
    subdomain = ".".join(parts[:-2])
    return (subdomain, sld, suffix)


def is_informational_query(q_clean: str) -> bool:
    """
    Check if the search is an informational query, question, research, or tutorial
    where an 'official website' should NOT be forced.
    """
    if any(phrase in q_clean for phrase in ("official site", "official website", "official portal", "official page")):
        return False

    q_words = set(re.findall(r"\b[a-z0-9]+\b", q_clean))

    question_starters = (
        "how", "why", "what", "when", "where", "who", "which", "whose", "whom",
        "can", "could", "should", "would", "is", "are", "do", "does", "did",
    )
    if any(q_clean.startswith(s + " ") for s in question_starters):
        return True

    informational_tokens = {
        "how", "why", "what", "when", "where", "who", "which", "whose", "whom",
        "tutorial", "tutorials", "guide", "guides", "tips", "tricks", "learn",
        "best", "top", "cheap", "budget", "review", "reviews", "vs", "versus", "comparison",
        "error", "errors", "issue", "issues", "problem", "problems", "bug", "bugs",
        "exception", "traceback", "fix", "fixing", "solution", "solve",
        "places", "tourist", "tourism", "visit", "attractions", "things",
        "research", "paper", "papers", "article", "articles", "journal", "journals",
        "information", "info", "facts", "history", "biography",
        "difference", "meaning", "definition", "define", "explain", "explanation",
        "example", "examples", "code", "syntax", "sample",
        "options", "treatment", "symptoms", "causes", "recipe", "price", "cost", "salary",
        "jobs", "vacancy", "careers", "course", "courses", "syllabus", "exam", "questions",
        "climate", "change", "global", "warming", "environment",
    }
    return bool(q_words & informational_tokens)


def detect_official_source(query: str, title: str, domain: str, snippet: str, is_info: bool, url: str = "") -> bool:
    """
    Universally determine if a domain/result is the verified official site for an entity query,
    WITHOUT using any hardcoded list of entities or domains.
    Strictly prevents marking general queries (e.g. 'cancer treatment options') as official.
    Uses proper registrable-domain parsing, including multi-part public suffixes (.edu.np, .ac.uk, etc.)
    and excludes third-party aggregators and directories.
    """
    if is_info:
        return False

    q_clean = query.lower().strip()
    entity_text = re.sub(
        r"\b(?:find|search|google|look up|the|of|for|official|website|site|portal|page|homepage)\b",
        " ",
        q_clean,
    ).strip()
    entity_words = [w for w in re.findall(r"\b[a-z0-9]+\b", entity_text) if len(w) > 1]
    if not entity_words:
        return False

    subdomain, sld, suffix = parse_registrable_domain(domain)
    if not sld:
        return False

    entity_compact = "".join(entity_words)
    lower_title = title.lower()
    lower_snippet = snippet.lower()

    # Never treat a third-party aggregator / directory as an official entity site
    # unless the query entity itself IS that aggregator
    if sld in THIRD_PARTY_AGGREGATORS:
        if entity_compact != sld and not (len(entity_words) == 1 and entity_words[0] == sld):
            return False

    # Deep URL check: official homepage should not be a deep article/blog path
    # E.g. /news/2023/how-to-... is an article, not the official homepage
    parsed_path = urlparse(url).path.rstrip("/")
    path_segments = [p for p in parsed_path.split("/") if p]
    is_deep_page = len(path_segments) > 2

    # 1. Exact entity name matches registrable domain SLD
    # E.g. 'python' matches 'python.org' (sld='python')
    # 'online khabar' matches 'onlinekhabar.com' (sld='onlinekhabar')
    # 'adobe' matches 'adobe.com' (sld='adobe')
    if len(entity_words) == 1 and entity_words[0] == sld:
        if not is_deep_page:
            return True
    if len(entity_words) > 1 and entity_compact == sld:
        if not is_deep_page:
            return True

    # 2. Institutional domain (.edu, .edu.np, .ac.uk, .gov, .gov.np) matching institution entity
    institution_words = {"college", "university", "school", "campus", "institute", "academy", "gov", "government", "ministry"}
    is_institutional_suffix = any(
        suffix == sfx or suffix.startswith(sfx) or suffix.endswith(sfx)
        for sfx in ("edu", "edu.np", "ac.uk", "gov", "gov.np", "ac.in", "gov.in", "edu.au", "gov.au")
    )
    if is_institutional_suffix and any(iw in entity_words for iw in institution_words):
        distinctive = [w for w in entity_words if w not in institution_words]
        if distinctive:
            dist_compact = "".join(distinctive)
            acronym = "".join(w[0] for w in distinctive)
            # Match distinctive word or acronym exactly with SLD, institutional abbreviation prefix, or county contraction
            if (
                dist_compact == sld
                or any(w == sld for w in distinctive)
                or (len(acronym) >= 2 and acronym == sld)
                or any(len(sld) >= 3 and w.startswith(sld) for w in distinctive)
                or any(w.endswith("shire") and sld.endswith("s") and w.startswith(sld[:-1]) for w in distinctive)
                or (len(sld) >= 3 and (sld in lower_title or any(w.startswith(sld[:3]) for w in distinctive)))
            ):
                if not is_deep_page:
                    return True

    # 3. Explicit official badges in title / snippet from non-aggregator
    official_badges = (
        "official site", "official website", "official portal", "official home page",
        "the official website of", "welcome to the official",
    )
    has_badge = any(b in lower_title for b in official_badges) or any(b in lower_snippet for b in official_badges)
    if has_badge and all(w in lower_title for w in entity_words):
        # Distinctive entity word must also be present in sld or domain, or SLD present in title
        distinctive = [w for w in entity_words if w not in institution_words]
        target_words = distinctive if distinctive else entity_words
        if any(w in sld or sld in lower_title for w in target_words):
            if not is_deep_page:
                return True

    return False


def extract_publisher(title: str, domain: str) -> str:
    """Extract clean publisher or organization name from title and domain."""
    subdomain, sld, suffix = parse_registrable_domain(domain)
    clean_sld = sld.capitalize() if sld else "Website"

    parts = re.split(r"\s+[-–|:]\s+", title)
    if len(parts) > 1:
        last = parts[-1].strip()
        first = parts[0].strip()
        if 2 <= len(last) <= 30 and not any(w in last.lower() for w in ("how", "tutorial", "guide", "overview", "home")):
            return last
        if 2 <= len(first) <= 30 and not any(w in first.lower() for w in ("how", "why", "what", "find", "search")):
            return first
    return clean_sld


def rank_and_tag_results(query: str, results: list) -> list:
    """
    Universal result ranking and official source detection.
    - Zero hardcoded entity whitelists.
    - Preserves relevance order; for entity queries verifies official authority dynamically.
    - Enforces source diversity: at most 1 result per unique registrable domain.
    - Suppresses near-duplicate pages and unrequested narrow geographical niches.
    - Caps output at 5 high-quality, deduplicated results.
    """
    q_clean = query.lower().strip()
    is_info = is_informational_query(q_clean)

    q_words = set(re.findall(r"\b[a-z0-9]+\b", q_clean)) - {
        "the", "of", "in", "for", "website", "official", "site", "page",
        "search", "find", "google", "a", "an", "to", "on", "and", "or",
    }

    scored = []
    for idx, item in enumerate(results):
        title = item.get("title", "")
        url = item.get("url", "")
        snippet = item.get("snippet", "")
        domain = urlparse(url).netloc.lower().replace("www.", "")

        is_official = detect_official_source(query, title, domain, snippet, is_info, url=url)

        # Baseline score preserves search engine's organic ranking:
        base_score = max(0, 30 - (idx * 2))

        # Title keyword overlap
        lower_title = title.lower()
        title_words = set(re.findall(r"\b[a-z0-9]+\b", lower_title))
        overlap_title = len(q_words & title_words)

        # Snippet keyword overlap
        lower_snippet = snippet.lower()
        snippet_words = set(re.findall(r"\b[a-z0-9]+\b", lower_snippet))
        overlap_snippet = len(q_words & snippet_words)

        # Query coverage ratio
        coverage = (overlap_title / len(q_words)) if q_words else 1.0
        score = base_score + (overlap_title * 10) + (overlap_snippet * 3) + int(coverage * 15)

        # Exact multi-word query match in title
        if len(q_words) >= 2 and any(w in lower_title for w in q_words):
            score += 5

        # Penalize narrow local geographical niches when not requested in query
        # (e.g. climate change query vs climate change in France)
        common_locations = {"france", "utah", "california", "texas", "ohio", "florida", "germany", "spain", "italy", "japan"}
        unrequested_locs = common_locations - q_words
        if any(f"in {loc}" in lower_title or f"of {loc}" in lower_title for loc in unrequested_locs):
            score -= 15

        # Authority bonus for genuine verified official sources for entity searches
        if is_official:
            score += 60

        publisher = extract_publisher(title, domain)

        scored.append((score, is_official, {
            "title": title,
            "publisher": publisher,
            "url": url,
            "domain": domain,
            "snippet": snippet,
            "is_official": is_official,
        }))

    # Sort descending by overall relevance score (relevance is strictly prioritized)
    scored.sort(key=lambda x: x[0], reverse=True)

    final_results = []
    seen_urls = set()
    seen_domains = set()
    seen_titles = []

    # First pass: enforce domain diversity (at most 1 result per unique registrable domain)
    # and suppress near-duplicate titles
    for _, is_off, r in scored:
        u_norm = r["url"].rstrip("/").lower()
        if u_norm in seen_urls:
            continue

        domain = r.get("domain", "")
        _, sld, suffix = parse_registrable_domain(domain)
        reg_domain = f"{sld}.{suffix}" if sld and suffix else domain

        if reg_domain in seen_domains:
            continue

        cur_title = r.get("title", "").lower()
        if any(SequenceMatcher(None, cur_title, prev_t).ratio() > 0.85 for prev_t in seen_titles):
            continue

        seen_urls.add(u_norm)
        seen_domains.add(reg_domain)
        seen_titles.append(cur_title)
        r["number"] = len(final_results) + 1
        final_results.append(r)
        if len(final_results) == 5:
            break

    # Second pass: if fewer than 5 results, fill remaining slots from remaining distinct URLs
    if len(final_results) < 5:
        for _, is_off, r in scored:
            u_norm = r["url"].rstrip("/").lower()
            if u_norm in seen_urls:
                continue
            cur_title = r.get("title", "").lower()
            if any(SequenceMatcher(None, cur_title, prev_t).ratio() > 0.90 for prev_t in seen_titles):
                continue
            seen_urls.add(u_norm)
            seen_titles.append(cur_title)
            r["number"] = len(final_results) + 1
            final_results.append(r)
            if len(final_results) == 5:
                break

    return final_results


def format_search_speech(query: str, count: int) -> str:
    """Generate precise voice response per user specification."""
    if count == 5:
        return (
            "I found 5 results. Which result would you like to open? "
            "You can say open the first result, open the second result, "
            "or choose any result from 1 to 5."
        )
    elif count > 1:
        return (
            f"I found {count} results. Which result would you like to open? "
            "You can say open the first result, open the second result, "
            f"or choose any result from 1 to {count}."
        )
    elif count == 1:
        return "I found 1 result. Would you like me to open it?"
    else:
        return f"I searched for {query}, but could not find any reliable results. Please try another search."


CURRENT_QUERY = ""
CURRENT_URL = ""
CURRENT_PROVIDER = ""
CURRENT_RESULTS = []

LAST_SEARCH_TIME = 0.0
LAST_MESSAGE = ""

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ---------------------------------------------------------
# URL helpers
# ---------------------------------------------------------

def _normalize_url(url):
    """Normalize a search-result URL and remove common redirects."""
    if not url:
        return ""

    url = unquote(str(url).strip())

    if url.startswith("//"):
        url = "https:" + url

    if not url.startswith(("http://", "https://")):
        return ""

    parsed = urlparse(url)
    host = parsed.netloc.lower()

    # DuckDuckGo redirect URLs.
    if "duckduckgo.com" in host:
        values = parse_qs(parsed.query)
        target = values.get("uddg", [""])[0]
        if target.startswith(("http://", "https://")):
            return unquote(target)

    # Google redirect URLs.
    if "google." in host and parsed.path == "/url":
        values = parse_qs(parsed.query)
        target = values.get("q", values.get("url", [""]))[0]
        if target.startswith(("http://", "https://")):
            return unquote(target)

    # Bing redirect URLs, usually containing u=a1 + Base64 URL or standard encoded URL.
    if "bing.com" in host and parsed.path.startswith("/ck/a"):
        values = parse_qs(parsed.query)
        encoded = values.get("u", [""])[0]

        if encoded:
            raw = encoded[2:] if encoded.startswith("a1") else encoded
            try:
                pad = "=" * (-len(raw) % 4)
                decoded = base64.urlsafe_b64decode(
                    (raw + pad).encode("ascii")
                ).decode("utf-8", errors="ignore")

                if decoded.startswith(("http://", "https://")):
                    return decoded
            except Exception:
                pass
            try:
                pad = "=" * (-len(raw) % 4)
                decoded = base64.b64decode(
                    (raw + pad).encode("ascii")
                ).decode("utf-8", errors="ignore")

                if decoded.startswith(("http://", "https://")):
                    return decoded
            except Exception:
                pass
            try:
                uq = unquote(encoded)
                if uq.startswith(("http://", "https://")):
                    return uq
            except Exception:
                pass

    return url


def _clean_text(value):
    """Remove unnecessary whitespace from extracted text."""
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _make_result(title, url, snippet=""):
    """Create a consistent result dictionary."""
    title = _clean_text(title)
    url = _normalize_url(url)
    snippet = _clean_text(snippet)

    if not title or not url:
        return None

    if title.lower() in {"cached", "translate this page"}:
        return None

    return {
        "title": title,
        "url": url,
        "snippet": snippet,
    }


def _unique_results(results):
    """Remove duplicate URLs while preserving their order."""
    output = []
    seen = set()

    for result in results:
        if not result:
            continue

        url = result.get("url", "").rstrip("/").lower()

        if not url or url in seen:
            continue

        seen.add(url)
        output.append(result)

        if len(output) >= MAX_RESULTS:
            break

    return output


# ---------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------

def _get_page(url, params=None, timeout=None):
    """Fetch a page. Background calls use a stateless request with their own timeout."""
    try:
        request_timeout = REQUEST_TIMEOUT if timeout is None else max(0.1, float(timeout))
        if timeout is None:
            response = SESSION.get(
                url,
                params=params,
                timeout=request_timeout,
                allow_redirects=True,
            )
        else:
            response = requests.get(
                url,
                params=params,
                headers=HEADERS,
                timeout=request_timeout,
                allow_redirects=True,
            )
        response.raise_for_status()
        return response.text
    except requests.RequestException as exc:
        print(f"[Search Engine] Request failed: {exc}")
        return ""


# ---------------------------------------------------------
# Bing extraction
# ---------------------------------------------------------

def _extract_bing_results(query, offset=0, timeout=None):
    """Extract search results from Bing's English search page."""
    url = "https://www.bing.com/search"

    params = {
        "q": query,
        "setlang": "en-US",
        "cc": "US",
        "count": str(MAX_RESULTS),
    }
    if offset > 0:
        params["first"] = str(offset + 1)

    html = _get_page(url, params=params, timeout=timeout)

    if not html:
        return []

    # Detect bot protection or human challenge
    lower_html = html.lower()
    if (
        "our systems have detected unusual traffic" in lower_html
        or "verify that you are human" in lower_html
        or "solve the puzzle" in lower_html
    ):
        print("[Search Engine] Bing returned bot challenge or rate limit.")
        return []

    soup = BeautifulSoup(html, "html.parser")
    results = []

    # Bing's standard organic search-result containers.
    for item in soup.select("li.b_algo"):
        heading = item.select_one("h2 a")

        if not heading:
            continue

        title = heading.get_text(" ", strip=True)
        result_url = heading.get("href", "")

        snippet_element = (
            item.select_one(".b_caption p")
            or item.select_one(".b_snippet")
            or item.select_one("p")
        )

        snippet = (
            snippet_element.get_text(" ", strip=True)
            if snippet_element
            else ""
        )

        result = _make_result(title, result_url, snippet)

        if result:
            results.append(result)

    # Additional selectors for minor Bing layout variations.
    if not results:
        for heading in soup.select("h2 a"):
            title = heading.get_text(" ", strip=True)
            result_url = heading.get("href", "")

            result = _make_result(title, result_url)

            if result:
                results.append(result)

    return _unique_results(results)


# ---------------------------------------------------------
# DuckDuckGo extraction
# ---------------------------------------------------------

def _extract_duckduckgo_results(query, offset=0, timeout=None):
    """Extract results from DuckDuckGo's HTML search page using stateless GET."""
    url = "https://duckduckgo.com/html/"

    ddg_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    html = ""
    params = {"q": query}
    if offset > 0:
        params["s"] = str(offset)

    try:
        resp = requests.get(
            url,
            params=params,
            headers=ddg_headers,
            timeout=REQUEST_TIMEOUT if timeout is None else max(0.1, float(timeout)),
        )
        if resp.status_code == 200:
            html = resp.text
    except Exception as exc:
        print(f"[Search Engine] DDG GET failed: {exc}")

    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")

    # A bot challenge does not contain usable search results.
    page_text = soup.get_text(" ", strip=True).lower()

    if (
        "complete the following challenge" in page_text
        or "select all squares containing" in page_text
        or "anomaly-detection" in page_text
        or "cf-challenge" in page_text
        or "captcha" in page_text
    ):
        print("[Search Engine] DuckDuckGo returned bot challenge, skipping provider.")
        return []

    results = []

    for item in soup.select(".result"):
        heading = item.select_one("a.result__a")

        if not heading:
            continue

        title = heading.get_text(" ", strip=True)
        result_url = heading.get("href", "")

        snippet_element = (
            item.select_one(".result__snippet")
            or item.select_one(".result__body")
        )

        snippet = (
            snippet_element.get_text(" ", strip=True)
            if snippet_element
            else ""
        )

        result = _make_result(title, result_url, snippet)

        if result:
            results.append(result)

    return _unique_results(results)


# ---------------------------------------------------------
# Google extraction
# ---------------------------------------------------------

def _extract_google_results(query, offset=0, timeout=None):
    """Try extracting organic results from Google."""
    url = "https://www.google.com/search"

    params = {
        "q": query,
        "num": str(MAX_RESULTS),
        "hl": "en",
    }
    if offset > 0:
        params["start"] = str(offset)

    html = _get_page(url, params=params, timeout=timeout)

    if not html:
        return []

    lower_html = html.lower()
    if (
        "unusual traffic from your computer network" in lower_html
        or "recaptcha" in lower_html
        or "sorry/index" in lower_html
        or "our systems have detected unusual traffic" in lower_html
    ):
        print("[Search Engine] Google returned bot challenge or captcha, skipping provider.")
        return []

    soup = BeautifulSoup(html, "html.parser")
    results = []

    containers = (
        soup.select("div.MjjYud")
        or soup.select("div.g")
        or soup.select("div[data-sokoban-container]")
    )

    for item in containers:
        heading = item.select_one("a h3")

        if not heading:
            continue

        anchor = heading.find_parent("a")

        if not anchor:
            continue

        title = heading.get_text(" ", strip=True)
        result_url = anchor.get("href", "")

        snippet_element = (
            item.select_one("div.VwiC3b")
            or item.select_one("[data-sncf]")
            or item.select_one(".aCOpRe")
        )

        snippet = (
            snippet_element.get_text(" ", strip=True)
            if snippet_element
            else ""
        )

        result = _make_result(title, result_url, snippet)

        if result:
            results.append(result)

    return _unique_results(results)


# ---------------------------------------------------------
# Wikipedia OpenSearch & Infobox extraction
# ---------------------------------------------------------

def _extract_wikipedia_results(query, offset=0, timeout=None):
    """Extractor using Wikipedia's public search API for topics, entities, and official links."""
    clean_q = re.sub(r"\b(?:official|website|site|portal)\b", "", query, flags=re.I).strip()
    target_q = clean_q or query

    params = {
        "action": "query",
        "list": "search",
        "srsearch": target_q,
        "srlimit": str(MAX_RESULTS),
        "format": "json",
    }
    if offset > 0:
        params["sroffset"] = str(offset)

    try:
        wiki_headers = {"User-Agent": "VA-Assist/1.0 (contact@va-assist.local)"}
        request_timeout = REQUEST_TIMEOUT if timeout is None else max(0.1, float(timeout))
        if timeout is None:
            resp = SESSION.get(
                "https://en.wikipedia.org/w/api.php",
                params=params,
                headers=wiki_headers,
                timeout=request_timeout,
            )
        else:
            resp = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params=params,
                headers=wiki_headers,
                timeout=request_timeout,
            )
        if resp.status_code == 200:
            items = resp.json().get("query", {}).get("search", [])
            results = []
            for idx, it in enumerate(items):
                t = it.get("title", "")
                raw_snip = it.get("snippet", "")
                snip = BeautifulSoup(raw_snip, "html.parser").get_text() if raw_snip else ""
                wiki_url = "https://en.wikipedia.org/wiki/" + quote_plus(t.replace(" ", "_"))

                # Check top 2 matching Wikipedia pages for an official external homepage link in the infobox
                if idx < 2:
                    try:
                        page_timeout = 3 if timeout is None else min(3.0, max(0.1, float(timeout)))
                        if timeout is None:
                            p_resp = SESSION.get(
                                wiki_url,
                                headers=wiki_headers,
                                timeout=page_timeout,
                            )
                        else:
                            p_resp = requests.get(
                                wiki_url,
                                headers=wiki_headers,
                                timeout=page_timeout,
                            )
                        if p_resp.status_code == 200:
                            p_soup = BeautifulSoup(p_resp.text, "html.parser")
                            for a in p_soup.select("table.infobox a"):
                                href = a.get("href", "")
                                if href.startswith("http") and not any(
                                    x in href.lower()
                                    for x in ["wikipedia", "wikidata", "geohack", "wikimedia", "archive.org", "google"]
                                ):
                                    off_res = _make_result(
                                        f"{t} - Official Website",
                                        href,
                                        f"Official homepage of {t}.",
                                    )
                                    if off_res:
                                        results.append(off_res)
                                    break
                    except Exception:
                        pass

                res = _make_result(t, wiki_url, snip)
                if res:
                    results.append(res)
            return _unique_results(results)
    except Exception as exc:
        print(f"[Search Engine] Wikipedia extraction error: {exc}")
    return []


# ---------------------------------------------------------
# Browser navigation
# ---------------------------------------------------------

def open_in_same_tab(url):
    """
    Open a URL in the user's existing Chrome window via the Chrome Extension Bridge.
    """
    if not url or not url.startswith(("http://", "https://")):
        return False

    try:
        from backend.browser_control import open_url
        if open_url(url, site="search"):
            return True
    except Exception as exc:
        print(f"[Search Engine] CDP navigation failed: {exc}")

    if pyautogui is not None:
        try:
            pyautogui.hotkey("ctrl", "l")
            time.sleep(0.2)

            if pyperclip is not None:
                pyperclip.copy(url)
                pyautogui.hotkey("ctrl", "v")
            else:
                pyautogui.write(url, interval=0.001)

            pyautogui.press("enter")
            time.sleep(0.2)
            return True

        except Exception as exc:
            print(f"[Search Engine] Same-tab navigation failed: {exc}")

    return False


def _search_page_url(provider, query):
    """Return the matching visible search page URL."""
    encoded_query = quote_plus(query)

    if provider == "Bing":
        return (
            "https://www.bing.com/search"
            f"?q={encoded_query}&setlang=en-US&cc=US"
        )

    if provider == "DuckDuckGo":
        return (
            "https://duckduckgo.com/"
            f"?q={encoded_query}"
        )

    if provider == "Wikipedia":
        return (
            "https://en.wikipedia.org/wiki/Special:Search"
            f"?search={encoded_query}"
        )

    return (
        "https://www.google.com/search"
        f"?q={encoded_query}"
    )


# ---------------------------------------------------------
# Main search API
# ---------------------------------------------------------

def clean_search_query(raw_query: str) -> str:
    """Clean conversational command prefixes while preserving exact user intent and query words."""
    q = _clean_text(raw_query).rstrip(".,?!;:'\"")
    # If the query begins with "find the official website of X"
    m_off = re.match(
        r"^(?:please\s+)?(?:find|search(?:\s+for)?)\s+(?:the\s+)?official\s+website\s+(?:of|for)\s+(.+)$",
        q,
        re.I,
    )
    if m_off:
        return f"{m_off.group(1).strip()} official website"
    # If the query begins with conversational search prefixes ("Search how ...", "Find ...")
    m_prefix = re.match(
        r"^(?:please\s+)?(?:search\s+online\s+for|search(?:\s+(?:the\s+)?(?:web|internet|google))?(?:\s+for)?|google|look\s+up|find|browse(?:\s+for)?)\s+(.+)$",
        q,
        re.I,
    )
    if m_prefix:
        return m_prefix.group(1).strip()
    return q


def search_background(query, offset: int = 0, timeout: float = 12.0) -> dict:
    """
    Run a headless search and return an isolated result session.

    Unlike search_google(), this function does not read or write CURRENT_*,
    LAST_MESSAGE, or SEARCH_SESSION. It therefore cannot replace the active
    interactive browser search when a background request runs concurrently.

    timeout is applied to each individual HTTP request. Since providers are
    tried sequentially, total elapsed time can exceed this value if several
    providers each time out.
    """
    clean_q = clean_search_query(query)
    empty = {
        "query": clean_q,
        "session_id": "",
        "timestamp": time.time(),
        "provider": "",
        "results": [],
        "offset": offset,
    }
    if not clean_q or clean_q.lower() in {
        "search", "find", "google", "look up", "search the web",
        "search for me", "search for something",
    }:
        return empty

    try:
        request_timeout = max(0.1, float(timeout))
    except (TypeError, ValueError):
        request_timeout = 12.0

    providers = [
        ("DuckDuckGo", lambda: _extract_duckduckgo_results(clean_q, offset=offset, timeout=request_timeout)),
        ("Bing", lambda: _extract_bing_results(clean_q, offset=offset, timeout=request_timeout)),
        ("Google", lambda: _extract_google_results(clean_q, offset=offset, timeout=request_timeout)),
        ("Wikipedia", lambda: _extract_wikipedia_results(clean_q, offset=offset, timeout=request_timeout)),
    ]

    raw_results = []
    selected_provider = ""
    for provider_name, extractor in providers:
        try:
            results = extractor()
        except Exception as exc:
            print(f"[Search Engine] Background {provider_name} extraction error: {exc}")
            results = []

        if not results:
            continue

        q_words = set(re.findall(r"\\b[a-z0-9]+\\b", clean_q.lower())) - {
            "the", "of", "in", "for", "a", "an", "to", "on", "and", "or",
            "is", "how", "what", "why", "website", "official", "site",
            "portal", "online", "free", "best", "top",
        }
        if q_words:
            combined_text = " ".join(
                (item.get("title", "") + " " + item.get("snippet", "")).lower()
                for item in results[:4]
            )
            if not any(word in combined_text for word in q_words if len(word) > 2):
                continue

        raw_results = results
        selected_provider = provider_name
        break

    ranked = rank_and_tag_results(clean_q, raw_results) if raw_results else []
    return {
        "query": clean_q,
        "session_id": f"background_{time.time_ns()}",
        "timestamp": time.time(),
        "provider": selected_provider or "Web",
        "results": [dict(item) for item in ranked],
        "offset": offset,
    }


def search_google(query, open_browser=False, offset: int = 0):
    """
    Search for a query, rank top 5 results (prioritizing verified official sites),
    store search session, and generate voice selection prompt.
    Supports offset for pagination and follow-up result batches.
    """
    global CURRENT_QUERY
    global CURRENT_URL
    global CURRENT_PROVIDER
    global CURRENT_RESULTS
    global LAST_SEARCH_TIME
    global LAST_MESSAGE
    global SEARCH_SESSION

    clean_q = clean_search_query(query)

    if not clean_q or clean_q.lower() in {"search", "find", "google", "look up", "search the web", "search for me", "search for something"}:
        LAST_MESSAGE = "What would you like to search for? Please tell me the topic or question."
        return False, LAST_MESSAGE

    query = clean_q
    try:
        from backend.terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.search(f"Starting web search for '{query}'...")
    except Exception:
        pass

    CURRENT_QUERY = query
    CURRENT_URL = ""
    CURRENT_PROVIDER = ""
    CURRENT_RESULTS = []
    LAST_SEARCH_TIME = time.time()

    providers = [
        (
            "DuckDuckGo",
            lambda: _extract_duckduckgo_results(query, offset=offset),
        ),
        (
            "Bing",
            lambda: _extract_bing_results(query, offset=offset),
        ),
        (
            "Google",
            lambda: _extract_google_results(query, offset=offset),
        ),
        (
            "Wikipedia",
            lambda: _extract_wikipedia_results(query, offset=offset),
        ),
    ]

    raw_results = []
    for provider_name, extractor in providers:
        try:
            results = extractor()
        except Exception as exc:
            print(
                f"[Search Engine] {provider_name} extraction error: {exc}"
            )
            results = []

        if results:
            # Check relevance: Ensure at least one significant query word appears in the extracted titles
            q_words = set(re.findall(r"\b[a-z0-9]+\b", query.lower())) - {
                "the", "of", "in", "for", "a", "an", "to", "on", "and", "or", "is", "how", "what", "why", "website", "official", "site", "portal", "online", "free", "best", "top"
            }
            if q_words:
                combined_text = " ".join([r.get("title", "").lower() + " " + r.get("snippet", "").lower() for r in results[:4]])
                if not any(w in combined_text for w in q_words if len(w) > 2):
                    # Provider returned unrelated content (e.g. localized default/ad page)
                    continue

            raw_results = results
            CURRENT_PROVIDER = provider_name
            CURRENT_URL = _search_page_url(provider_name, query)
            break

    # Prioritize official websites, remove duplicates, and limit to top 5
    ranked = rank_and_tag_results(query, raw_results) if raw_results else []

    CURRENT_RESULTS = [
        (item["title"], item["url"], item.get("snippet", ""))
        for item in ranked
    ]

    SEARCH_SESSION["query"] = query
    SEARCH_SESSION["session_id"] = f"search_{int(time.time()*1000)}"
    SEARCH_SESSION["timestamp"] = time.time()
    SEARCH_SESSION["provider"] = CURRENT_PROVIDER or "Bing"
    SEARCH_SESSION["results"] = ranked
    SEARCH_SESSION["offset"] = offset

    # If extraction fails, still prepare fallback URL
    if not CURRENT_URL:
        CURRENT_PROVIDER = "Bing"
        CURRENT_URL = _search_page_url("Bing", query)

    if open_browser:
        opened = open_in_same_tab(CURRENT_URL)
        if not opened:
            try:
                from backend.browser_control import open_url
                opened = open_url(CURRENT_URL, site="search")
            except Exception:
                pass

    LAST_MESSAGE = format_search_speech(query, len(ranked))
    try:
        from backend.terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.search(f"Search request completed. Found {len(ranked)} results.")
    except Exception:
        pass
    return bool(ranked), LAST_MESSAGE


# ---------------------------------------------------------
# Result access
# ---------------------------------------------------------

def get_results():
    """
    Return cached results as tuples:
    (title, URL, snippet).

    This preserves compatibility with existing VA Assist code.
    """
    return [
        (
            item.get("title", ""),
            item.get("url", ""),
            item.get("snippet", ""),
        )
        for item in CURRENT_RESULTS
    ]


def get_current_results():
    return get_results()


def get_search_results():
    return get_results()


def get_results_dict():
    return [dict(item) for item in CURRENT_RESULTS]


def get_current_query():
    return CURRENT_QUERY


def get_current_url():
    return CURRENT_URL


def get_current_provider():
    return CURRENT_PROVIDER


def get_result_count():
    return len(CURRENT_RESULTS)


def read_search_results(limit=10):
    """Return readable text for the current cached results."""
    if not CURRENT_RESULTS:
        return "There are no extracted search results available."

    try:
        limit = max(1, min(int(limit), len(CURRENT_RESULTS)))
    except (TypeError, ValueError):
        limit = min(10, len(CURRENT_RESULTS))

    lines = [f"Search results for {CURRENT_QUERY}:"]

    for index, item in enumerate(CURRENT_RESULTS[:limit], start=1):
        title = item.get("title", "Untitled result")
        snippet = item.get("snippet", "")

        line = f"Result {index}: {title}."

        if snippet:
            line += f" {snippet}"

        lines.append(line)

    return " ".join(lines)


# ---------------------------------------------------------
# Open results by number
# ---------------------------------------------------------

def _get_result(number):
    try:
        number = int(number)
    except (TypeError, ValueError):
        return None

    if number < 1 or number > len(CURRENT_RESULTS):
        return None

    return CURRENT_RESULTS[number - 1]


def open_result(number):
    """Open a stored search result from the active session using its 1-based number."""
    global SEARCH_SESSION, CURRENT_RESULTS

    try:
        number = int(number)
    except (TypeError, ValueError):
        return False, "Please specify a valid result number to open."

    ts = SEARCH_SESSION.get("timestamp", 0.0)
    if SEARCH_SESSION.get("results") and (time.time() - ts > SESSION_TTL_SECONDS):
        CURRENT_RESULTS = []
        return (
            False,
            "Your previous search results have expired. Please search for a topic first."
        )

    session = get_active_search_session()
    results = session.get("results", [])
    query = session.get("query", "")

    if not results and CURRENT_RESULTS and (time.time() - LAST_SEARCH_TIME <= SESSION_TTL_SECONDS):
        results = [
            {
                "number": idx,
                "title": r[0],
                "url": r[1],
                "snippet": (r[2] if len(r) > 2 else ""),
                "domain": urlparse(r[1]).netloc.replace("www.", ""),
                "is_official": False,
            }
            for idx, r in enumerate(CURRENT_RESULTS, 1)
        ]

    if not results:
        if SEARCH_SESSION.get("results") and (time.time() - ts > SESSION_TTL_SECONDS):
            return (
                False,
                "Your previous search results have expired. Please search for a topic first."
            )
        return (
            False,
            "There are no active search results to select from. Please search for something first."
        )

    if number < 1 or number > len(results):
        query_suffix = f" for '{query}'" if query else ""
        return (
            False,
            f"I found only {len(results)} results{query_suffix}. Please choose a result from 1 to {len(results)}."
        )

    item = results[number - 1]
    title = item.get("title", f"Result {number}")
    url = item.get("url", "")
    domain = item.get("domain", "") or urlparse(url).netloc.replace("www.", "")
    target_site = "youtube" if ("youtube.com" in url or "youtu.be" in url) else domain

    if not url or not url.startswith(("http://", "https://")):
        return False, f"The destination URL for result {number} is invalid."

    clean_title = re.sub(r"\s*[-–|].*$", "", title).strip() or title
    ordinal_names = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
    ord_word = ordinal_names.get(number, str(number))

    opened = False
    if _open_url_callback is not None:
        try:
            opened = bool(_open_url_callback(url, target_site, query))
        except Exception as e:
            print("[Search Engine] open_url_callback failed:", e)

    if not opened:
        try:
            from backend.browser_control import open_url
            opened = bool(open_url(url, site=target_site, query=query))
        except Exception as e:
            print("[Search Engine] open_url fallback failed:", e)

    if opened:
        try:
            from backend.intent_engine import GLOBAL_CONTEXT
            GLOBAL_CONTEXT.set_selected_result(number=number, title=clean_title, url=url)
        except Exception:
            pass
        return True, f"Opening the {ord_word} result, {clean_title}."

    try:
        from backend import browser_dom
        if not browser_dom.is_cdp_available():
            return False, browser_dom.CDP_UNAVAILABLE_MESSAGE
    except Exception:
        pass

    return False, f"I found {clean_title}, but could not open the browser tab."


def open_first_result():
    return open_result(1)


def open_second_result():
    return open_result(2)


def open_third_result():
    return open_result(3)


def open_fourth_result():
    return open_result(4)


def open_fifth_result():
    return open_result(5)


# ---------------------------------------------------------
# Open results by name and contextual reference
# ---------------------------------------------------------

def open_url_destination(url: str, domain: str = "", query: str = "") -> bool:
    """Open URL using registered Chrome profile callback or system browser in a new tab."""
    opened = False
    if _open_url_callback is not None:
        for args in [
            (url, domain, query),
            (url, domain),
            (url,),
        ]:
            try:
                opened = bool(_open_url_callback(*args))
                if opened:
                    break
            except TypeError:
                continue
            except Exception as e:
                print("[Search Engine] open_url_callback error:", e)
                break

    if not opened:
        try:
            from backend.browser_control import open_url
            opened = bool(open_url(url, site=domain, query=query))
        except Exception as e:
            print("[Search Engine] open_url fallback failed:", e)
    return opened


def find_result_by_name(name: str, prefer_official: bool = False):
    """
    Find the best matching search result in the active session by website or publisher name.
    Returns: (matched_result, ambiguity_list, confidence_score)
    """
    ts = SEARCH_SESSION.get("timestamp", 0.0)
    if SEARCH_SESSION.get("results") and (time.time() - ts > SESSION_TTL_SECONDS):
        return None, [], 0.0

    session = get_active_search_session()
    results = session.get("results", [])
    if not results and CURRENT_RESULTS:
        results = [
            {
                "number": idx,
                "title": r[0],
                "publisher": extract_publisher(r[0], urlparse(r[1]).netloc),
                "url": r[1],
                "snippet": (r[2] if len(r) > 2 else ""),
                "domain": urlparse(r[1]).netloc.replace("www.", ""),
                "is_official": False,
            }
            for idx, r in enumerate(CURRENT_RESULTS, 1)
        ]

    if not results:
        return None, [], 0.0

    clean_name = re.sub(
        r"\b(?:the|site\s+of|website\s+of|homepage\s+of|site|website|page|homepage|official|of|for|publisher|company|college|university|portal|news)\b",
        " ",
        name.lower(),
    ).strip()
    name_tokens = [w for w in re.findall(r"\b[a-z0-9]+\b", clean_name) if len(w) > 1]
    name_compact = "".join(name_tokens)

    scored = []
    for r in results:
        domain = r.get("domain", "").lower().replace("www.", "")
        _, sld, suffix = parse_registrable_domain(domain)
        title = r.get("title", "").lower()
        pub = r.get("publisher", "").lower().replace(" ", "")
        url = r.get("url", "").lower()
        is_off = r.get("is_official", False)

        score = 0
        # 1. Exact SLD match with compact name or tokens
        if name_compact == sld or sld == name_compact:
            score += 100
        elif name_compact in sld:
            score += 85
        elif any(t == sld for t in name_tokens if len(t) > 2):
            score += 80
        elif any(t in sld for t in name_tokens if len(t) > 2):
            score += 65

        # 2. Publisher match
        if name_compact and (name_compact == pub or pub in name_compact):
            score += 80
        elif any(t in pub for t in name_tokens if len(t) > 2):
            score += 60

        # 3. Title match
        if name_tokens:
            title_words = set(re.findall(r"\b[a-z0-9]+\b", title))
            overlap = len(set(name_tokens) & title_words)
            score += overlap * 20
            if title.startswith(clean_name):
                score += 30

        # 4. Official bonus
        if prefer_official and is_off:
            score += 50
        if prefer_official and url.count("/") <= 3:
            score += 20

        # 5. Penalize third-party aggregators if searching for a specific brand/org
        if sld in THIRD_PARTY_AGGREGATORS:
            if sld not in name_compact and name_compact not in sld:
                score -= 50

        scored.append((score, r))

    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored or scored[0][0] < 50:
        return None, [], 0.0

    top1 = scored[0]
    top2 = scored[1] if len(scored) > 1 else None

    # Ambiguity check: two distinct domains with very close high scores
    if top2 and top2[0] >= 60 and abs(top1[0] - top2[0]) <= 5 and top1[1]["domain"] != top2[1]["domain"]:
        return None, [top1[1], top2[1]], top1[0]

    return top1[1], [], top1[0]


def open_result_by_name(name: str, prefer_official: bool = False):
    """Open a website by its name or publisher from active results, or perform a fresh targeted search."""
    match, ambiguity, score = find_result_by_name(name, prefer_official=prefer_official)

    if ambiguity:
        r1, r2 = ambiguity[0], ambiguity[1]
        msg = (
            f"I found multiple websites for '{name}': {r1['title']} ({r1['domain']}) and "
            f"{r2['title']} ({r2['domain']}). Which website would you like to open?"
        )
        return False, msg

    if match:
        url = match.get("url", "")
        title = match.get("title", name)
        domain = match.get("domain", "")
        pub = match.get("publisher", "") or name
        if open_url_destination(url, domain=domain, query=SEARCH_SESSION.get("query", "")):
            clean_title = re.sub(r"\s*[-–|].*$", "", title).strip() or title
            return True, f"Opening the website for {pub}, {clean_title}."
        try:
            from backend import browser_dom
            if not browser_dom.is_cdp_available():
                return False, browser_dom.CDP_UNAVAILABLE_MESSAGE
        except Exception:
            pass
        return False, f"I found the website for {pub}, but could not open the browser tab."

    # If no match in current results, perform a fresh search specifically for the named website
    fresh_query = f"{name} official website" if prefer_official or "official" not in name.lower() else name
    ok, _ = search_google(fresh_query, open_browser=False)

    if ok:
        fresh_match, fresh_ambig, _ = find_result_by_name(name, prefer_official=True)
        if fresh_ambig:
            r1, r2 = fresh_ambig[0], fresh_ambig[1]
            return False, f"I found multiple websites for '{name}': {r1['title']} and {r2['title']}. Which one would you like to open?"
        if fresh_match:
            url = fresh_match.get("url", "")
            title = fresh_match.get("title", name)
            domain = fresh_match.get("domain", "")
            pub = fresh_match.get("publisher", "") or name
            if open_url_destination(url, domain=domain, query=fresh_query):
                clean_title = re.sub(r"\s*[-–|].*$", "", title).strip() or title
                return True, f"I searched for {name} and opened its website, {clean_title}."

    return False, f"I could not find a reliable website for '{name}'. Please try another search."


def open_contextual_result(prefer_official: bool = False, category: str = None):
    """
    Open the website from the current search session when referred to contextually
    (e.g. 'open that website', 'open its official site', 'visit the college website').
    """
    session = get_active_search_session()
    results = session.get("results", [])
    query = session.get("query", "")

    if not results:
        if SEARCH_SESSION.get("results"):
            return False, "Your previous search results have expired. Please search for a topic first."
        return False, "There are no active search results to select from. Please search for something first."

    # 1. Check ambiguity if multiple distinct official websites exist
    official_results = [r for r in results if r.get("is_official")]
    distinct_official_domains = set()
    distinct_officials = []
    for r in official_results:
        d = r.get("domain", "")
        if d not in distinct_official_domains:
            distinct_official_domains.add(d)
            distinct_officials.append(r)

    if len(distinct_officials) >= 2:
        r1, r2 = distinct_officials[0], distinct_officials[1]
        msg = (
            f"I found multiple official websites for '{query}': {r1['title']} ({r1.get('domain', '')}) and "
            f"{r2['title']} ({r2.get('domain', '')}). Which website would you like to open?"
        )
        return False, msg

    # 2. Category search (e.g. college, university, news portal)
    if category:
        cat_lower = category.lower()
        cat_matches = [
            r for r in results
            if cat_lower in r.get("domain", "").lower() or cat_lower in r.get("title", "").lower()
        ]
        if len(cat_matches) >= 2 and cat_matches[0].get("domain") != cat_matches[1].get("domain"):
            r1, r2 = cat_matches[0], cat_matches[1]
            return False, f"I found multiple {category} websites: {r1['title']} and {r2['title']}. Which one would you like to open?"
        if cat_matches:
            r = cat_matches[0]
            if open_url_destination(r["url"], domain=r.get("domain", ""), query=query):
                return True, f"Opening the {category} website, {r['title']}."

    # 3. Prefer official website if single unambiguous official site exists
    if prefer_official or len(distinct_officials) == 1:
        if distinct_officials:
            r = distinct_officials[0]
            if open_url_destination(r["url"], domain=r.get("domain", ""), query=query):
                return True, f"Opening the official website, {r['title']}."
        # If explicitly requested official and no is_official flag, try result 1
        if prefer_official:
            r1 = results[0]
            if open_url_destination(r1["url"], domain=r1.get("domain", ""), query=query):
                return True, f"Opening the official website, {r1['title']}."

    # 4. Default: open result 1
    return open_result(1)


def search_similar_websites(query: str = None):
    """Find websites, alternatives, or sources related to the previous or given query."""
    target_q = query or SEARCH_SESSION.get("query", "")
    if not target_q:
        return False, "Please search for a topic first so I can find similar websites."

    clean_target = clean_search_query(target_q)
    similar_q = f"websites similar to {clean_target} or alternatives"
    ok, _ = search_google(similar_q, open_browser=False, offset=0)

    results = SEARCH_SESSION.get("results", [])
    if ok and results:
        speech = (
            f"I found {len(results)} related results for websites similar to {clean_target}. "
            "Which result would you like to open? You can say open the first result, open the second result, "
            f"or choose any result from 1 to {len(results)}."
        )
        return True, speech
    return False, f"I could not find similar websites for '{clean_target}'. Please try a different search."


def search_more_results():
    """Fetch additional search results for the current active query using pagination."""
    target_q = SEARCH_SESSION.get("query", "")
    if not target_q:
        return False, "Please search for a topic first before asking for more results."

    existing_urls = {r.get("url", "").rstrip("/").lower() for r in SEARCH_SESSION.get("results", [])}
    current_offset = SEARCH_SESSION.get("offset", 0)
    next_offset = current_offset + 10

    # Query with next page offset
    ok, _ = search_google(target_q, open_browser=False, offset=next_offset)

    new_results = [
        r for r in SEARCH_SESSION.get("results", [])
        if r.get("url", "").rstrip("/").lower() not in existing_urls
    ]

    # If pagination with the same query returned overlapping or empty results, try an expanded query
    if not new_results:
        alt_q = f"{target_q} more sources"
        ok_alt, _ = search_google(alt_q, open_browser=False, offset=0)
        new_results = [
            r for r in SEARCH_SESSION.get("results", [])
            if r.get("url", "").rstrip("/").lower() not in existing_urls
        ]

    if not new_results:
        new_results = SEARCH_SESSION.get("results", [])

    for idx, r in enumerate(new_results, 1):
        r["number"] = idx
    SEARCH_SESSION["results"] = new_results[:5]
    SEARCH_SESSION["offset"] = next_offset

    count = len(SEARCH_SESSION["results"])
    speech = (
        f"Here are {count} more results for '{target_q}'. Which result would you like to open? "
        f"You can say open the first result, open the second result, or choose any result from 1 to {count}."
    )
    return True, speech


def refine_search_topic(refinement: str = None):
    """Refine or update the current search with specific criteria or recent updates."""
    target_q = SEARCH_SESSION.get("query", "")
    if not target_q:
        return False, "Please search for a topic first before refining the search."

    refinement_text = (refinement or "").lower()
    if any(w in refinement_text for w in ("news", "breaking", "articles")):
        new_q = f"{target_q} latest news articles"
    elif any(w in refinement_text for w in ("recent", "latest", "update", "updates")):
        new_q = f"{target_q} latest updates"
    elif any(w in refinement_text for w in ("official", "source", "original")):
        new_q = f"{target_q} official information"
    elif any(w in refinement_text for w in ("specific", "detailed", "explanation", "narrow")):
        new_q = f"{target_q} in depth guide"
    elif any(w in refinement_text for w in ("different", "alternative", "other")):
        new_q = f"{target_q} different sources"
    elif any(w in refinement_text for w in ("related", "about this")):
        new_q = f"{target_q} related information"
    else:
        new_q = f"{target_q} overview"

    ok, speech = search_google(new_q, open_browser=False, offset=0)
    return ok, speech


def open_named_result(name):
    return open_result_by_name(name)


def open_website(name):
    """Search for a website name and open the best matching result."""
    return open_result_by_name(name)


# ---------------------------------------------------------
# Convenience APIs and compatibility aliases
# ---------------------------------------------------------

def search(query, open_browser=True):
    return search_google(query, open_browser=open_browser)


def google_search(query, open_browser=True):
    return search_google(query, open_browser=open_browser)


def search_web(query, open_browser=True):
    return search_google(query, open_browser=open_browser)


def search_and_open(query, result_number=1):
    success, message = search_google(query, open_browser=True)

    if CURRENT_RESULTS:
        open_success, open_message = open_result(result_number)
        return open_success, open_message

    return success, message


def search_and_open_by_name(query, name):
    success, message = search_google(query, open_browser=True)

    if CURRENT_RESULTS:
        return open_result_by_name(name)

    return success, message


def clear_results():
    global CURRENT_RESULTS
    global CURRENT_QUERY
    global CURRENT_URL
    global CURRENT_PROVIDER

    CURRENT_RESULTS = []
    CURRENT_QUERY = ""
    CURRENT_URL = ""
    CURRENT_PROVIDER = ""


# Additional compatibility aliases.
get_search_results_text = read_search_results
read_results = read_search_results
open_search_result = open_result
open_result_number = open_result
open_stored_result = open_result
get_latest_search_context = get_latest_search_session
open_website_by_name = open_result_by_name


# ---------------------------------------------------------
# Manual test
# ---------------------------------------------------------

if __name__ == "__main__":
    query = input("Enter a search query: ").strip()

    success, message = search_google(query, open_browser=True)
    print(message)

    if CURRENT_RESULTS:
        print("\nExtracted results:")

        for index, item in enumerate(CURRENT_RESULTS, start=1):
            print(f"{index}. {item['title']}")
            print(f"   {item['url']}")

        selection = input(
            "\nEnter a result number to open, "
            "or press Enter to exit: "
        ).strip()

        if selection:
            result_success, result_message = open_result(selection)
            print(result_message)
