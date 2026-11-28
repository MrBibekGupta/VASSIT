"""VA Assist live page-reading module.

Every headline command reads the URL currently in the browser, makes a fresh
HTTP request with cache-bypass headers, prefers main-content headline markup,
and clears the previous list before extraction. Structured metadata is retained
before script cleanup and used only as a final article-page fallback. Maximum:
four headlines. Arbitrary downloaded paragraphs are never treated as headlines.
Internal dashboard text, localhost URLs, assistant messages, and TTS commands
are strictly rejected from headline candidates.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

REQUEST_TIMEOUT = 18
MAX_HEADLINES = 4
MAX_HEADLINE_CANDIDATES = 40

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ne-NP,ne;q=0.95,en-US;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache, no-store, max-age=0, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}

_CURRENT_HEADLINES: list[str] = []
_CURRENT_HEADLINE_ITEMS: list[dict[str, Any]] = []
_CURRENT_HEADLINE_URL: str = ""
_CURRENT_HEADLINE_SITE: str = ""
_HEADLINE_INDEX = 0

_GET_CURRENT_URL = None
_GET_VISIBLE_PAGE_TEXT = None
_GET_DOWNLOADED_PAGE_TEXT = None
_CLEAN_TEXT = None
_FORMAT_SPEECH_TEXT = None
_DETECT_NEPALI = None


# Register browser-control callbacks so this module can access the active page without duplicating browser logic.
def configure(*, get_current_url=None, get_visible_page_text=None,
              get_downloaded_page_text=None, clean_text=None,
              format_speech_text=None, detect_nepali=None):
    """Inject browser_control callbacks without circular imports."""
    global _GET_CURRENT_URL, _GET_VISIBLE_PAGE_TEXT, _GET_DOWNLOADED_PAGE_TEXT
    global _CLEAN_TEXT, _FORMAT_SPEECH_TEXT, _DETECT_NEPALI
    _GET_CURRENT_URL = get_current_url
    _GET_VISIBLE_PAGE_TEXT = get_visible_page_text
    _GET_DOWNLOADED_PAGE_TEXT = get_downloaded_page_text
    _CLEAN_TEXT = clean_text
    _FORMAT_SPEECH_TEXT = format_speech_text
    _DETECT_NEPALI = detect_nepali


def _clean(value):
    if callable(_CLEAN_TEXT):
        try:
            return _CLEAN_TEXT(value)
        except Exception:
            pass
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _speech(value):
    if callable(_FORMAT_SPEECH_TEXT):
        try:
            return _FORMAT_SPEECH_TEXT(value)
        except Exception:
            pass
    return _clean(value)


def _is_local_or_internal_url(url: str) -> bool:
    """Return True if the URL is empty, localhost, internal app port, or browser-internal scheme."""
    if not url or not isinstance(url, str):
        return True
    clean_url = url.strip().lower()
    if not clean_url.startswith(("http://", "https://")):
        return True
    try:
        parsed = urlparse(clean_url)
        host = (parsed.hostname or "").lower()
        port = parsed.port
        if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1"}:
            return True
        if port in {5173, 8000, 3000, 8080, 5000} and ("localhost" in host or "127.0.0.1" in host):
            return True
        if host.endswith(".local") or host.endswith(".internal"):
            return True
        if parsed.scheme in {"chrome", "chrome-extension", "about", "edge", "brave"}:
            return True
    except Exception:
        return True
    return False


def _site_name_from_url(url: str, title: str = "") -> str:
    """Format a clean site name from domain or page title."""
    if not url:
        return title or "News"
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    known_sites = {
        "onlinekhabar.com": "OnlineKhabar",
        "ekantipur.com": "Kantipur",
        "kantipurtv.com": "Kantipur TV",
        "ratopati.com": "Ratopati",
        "setopati.com": "Setopati",
        "nagariknetwork.com": "Nagarik",
        "annapurnapost.com": "Annapurna Post",
        "thehimalayantimes.com": "The Himalayan Times",
        "myrepublica.nagariknetwork.com": "MyRepublica",
        "bbc.com": "BBC News",
        "bbc.co.uk": "BBC News",
        "cnn.com": "CNN",
        "reuters.com": "Reuters",
        "theguardian.com": "The Guardian",
        "nytimes.com": "The New York Times",
        "aljazeera.com": "Al Jazeera",
        "google.com": "Google Search",
        "bing.com": "Bing Search",
    }
    for domain, name in known_sites.items():
        if host == domain or host.endswith("." + domain):
            return name
    if title:
        clean_t = re.sub(r"\s*[-–|].*$", "", title).strip()
        if clean_t and clean_t.lower() not in {"va assist", "localhost", "home", "untitled"}:
            return clean_t
    parts = host.split(".")
    if len(parts) >= 2:
        return parts[-2].capitalize()
    return host or "News"


# Resolve the URL of the external website currently active in the browser.
def _active_url() -> str:
    """Resolve the URL of the currently active external web page.

    Strictly prevents stale-page reuse. Checks the live Chrome tab first.
    Never accepts localhost or dashboard tabs as news sources.
    Only uses recent search-result context when there is reliable evidence.
    """
    # 1. Primary: Check extension_bridge live tab directly (real active tab in Chrome)
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ext_tab = extension_bridge.BRIDGE.send_command_sync("get_active_tab_url", timeout=1.5)
            if ext_tab.get("success"):
                ext_url = str(ext_tab.get("url") or "").strip()
                if ext_url and not _is_local_or_internal_url(ext_url):
                    return ext_url
    except Exception as e:
        print(f"[ACTIVE_URL] Extension bridge check notice: {e}")

    # 2. Check the injected _GET_CURRENT_URL callback
    if callable(_GET_CURRENT_URL):
        try:
            value = str(_GET_CURRENT_URL() or "").strip()
            if value and not _is_local_or_internal_url(value):
                return value
        except Exception as e:
            print(f"[ACTIVE_URL] _GET_CURRENT_URL notice: {e}")

    # 3. Check live CDP browser context pages for the VISIBLE page (do not assume last page)
    try:
        from backend import browser_dom
        if hasattr(browser_dom, "MANAGER") and browser_dom.is_cdp_available(timeout=0.3):
            ctx = browser_dom.MANAGER.get_context()
            if ctx and hasattr(ctx, "pages"):
                for page in ctx.pages:
                    try:
                        p_url = str(getattr(page, "url", "") or "").strip()
                        if p_url and not _is_local_or_internal_url(p_url):
                            is_visible = page.evaluate("() => document.visibilityState === 'visible' && !document.hidden")
                            if is_visible:
                                return p_url
                    except Exception:
                        continue
    except Exception as e:
        print(f"[ACTIVE_URL] CDP visibility check notice: {e}")

    # 4. Reliable Evidence Check for selected_result_url:
    # Use selected_result_url ONLY if it corresponds to an open tab in Chrome or a very recent navigation (<45s)
    try:
        from backend.intent_engine import GLOBAL_CONTEXT
        sel_url = str(getattr(GLOBAL_CONTEXT, "selected_result_url", "") or "").strip()
        if sel_url and not _is_local_or_internal_url(sel_url):
            evidence_found = False
            # Check if CDP has an open page matching this domain
            try:
                from backend import browser_dom
                if hasattr(browser_dom, "MANAGER") and browser_dom.is_cdp_available(timeout=0.2):
                    ctx = browser_dom.MANAGER.get_context()
                    sel_domain = urlparse(sel_url).netloc.lower().removeprefix("www.")
                    for page in ctx.pages:
                        p_url = str(getattr(page, "url", "") or "").strip().lower()
                        if sel_domain in p_url:
                            evidence_found = True
                            break
            except Exception:
                pass

            # Check if recent search session exists (< 45s)
            try:
                from backend.browser_modules.search_engine import search_engine
                session = search_engine.get_latest_search_session()
                session_time = session.get("timestamp", 0)
                if session_time and (time.time() - session_time < 45):
                    evidence_found = True
            except Exception:
                pass

            if evidence_found:
                return sel_url
            else:
                print(f"[ACTIVE_URL] Stale selected_result_url '{sel_url}' ignored (no matching tab or recent session).")
    except Exception as e:
        print(f"[ACTIVE_URL] Selected result check notice: {e}")

    # 5. Check browser_control CURRENT_URL ONLY if matching an active external navigation
    try:
        from backend import browser_control
        cur = str(getattr(browser_control, "CURRENT_URL", "") or "").strip()
        last_action = str(getattr(browser_control, "LAST_ACTION", "") or "")
        if cur and not _is_local_or_internal_url(cur) and last_action in ("open", "open_result"):
            return cur
    except Exception:
        pass

    return ""


def _visible_text():
    if callable(_GET_VISIBLE_PAGE_TEXT):
        try:
            return str(_GET_VISIBLE_PAGE_TEXT() or "")
        except Exception:
            pass
    return ""


def _downloaded_text(url):
    if callable(_GET_DOWNLOADED_PAGE_TEXT):
        try:
            return str(_GET_DOWNLOADED_PAGE_TEXT(url) or "")
        except Exception:
            pass
    return ""


# Fetch current page HTML with cache-bypass headers and a bounded timeout.
def _request_html(url):
    """Fetch the current page with explicit no-cache headers."""
    if _is_local_or_internal_url(url):
        return "", url
    try:
        with requests.Session() as session:
            session.headers.update(HEADERS)
            response = session.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding
            return response.text, response.url
    except Exception as exc:
        return "", url


def _normal_title(value):
    title = _clean(value).strip(" -|•·\t\r\n\u200b\ufeff")
    title = re.sub(r"\s+", " ", title)
    if not 15 <= len(title) <= 260:
        return ""

    low = title.casefold().strip(" .:|-_")

    # Strict rejection of internal assistant tags, localhost, and system prompts
    if re.search(r"^(?:read_aloud(?:_ne)?:|va\s*assist\s*:|maya\s*:)", low):
        return ""
    if re.search(r"\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)(?::\d+)?\b", low):
        return ""
    if re.search(r"^here are the (?:top )?headlines\b", low):
        return ""
    if re.search(r"\b(?:i could not find|try asking for|open the news page|what news site would you like)\b", low):
        return ""
    if re.search(r"\b(?:system status|wake word detected|listening for your command|check browser_modules)\b", low):
        return ""
    if re.search(r"^status\s*:\s*(?:success|failed|error|connected|disconnected)\b", low):
        return ""
    if re.search(r"^result \d+ from\b", low):
        return ""

    excluded_exact = {
        "home", "news", "latest news", "world", "politics", "business",
        "sports", "sport", "technology", "entertainment", "health", "video",
        "photos", "live", "trending", "read more", "view all", "see all",
        "subscribe", "sign in", "log in", "register", "advertisement",
        "dashboard", "settings", "social media", "quick actions",
        "मुख्य पृष्ठ", "गृहपृष्ठ", "समाचार", "ताजा समाचार", "विज्ञापन",
        "थप समाचार", "सबै समाचार", "लगइन", "रजिस्टर", "पढ्नुहोस्", "सम्पर्क", "प्रतिक्रिया",
    }
    if low in excluded_exact:
        return ""

    if any(x in low for x in (
        "privacy policy", "terms of service", "cookie policy", "all rights reserved",
        "skip to content", "enable javascript", "accept all cookies",
        "विज्ञापनका लागि", "गोपनीयता नीति", "प्रयोगका सर्तहरू",
    )):
        return ""

    # Reject site branding/page titles: these are not news headlines.
    branding = (
        "leading online news paper", "online news paper", "nepal khabar",
        "nepal's leading", "नेपाल खबर", "नेपालखबर", "onlinekhabar",
        "online khabar", "home page", "homepage",
        "bbc news - breaking news",
        "breaking news, video and the latest top stories",
        "bbc news -",
    )
    if any(term in low for term in branding):
        return ""

    if not re.search(r"[A-Za-z\u0900-\u097F]", title):
        return ""

    return title


def _key(value):
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", "", value.casefold())


def _is_article_url(url):
    """Identify story-detail URLs without mistaking section/home URLs for stories."""
    parsed = urlparse(url)
    path = (parsed.path or "").lower().strip("/")
    if not path:
        return False

    segments = [segment for segment in path.split("/") if segment]
    section_names = {
        "news", "latest", "world", "politics", "business", "sports",
        "technology", "entertainment", "samachar", "समाचार", "ताजा-समाचार",
    }
    if len(segments) == 1 and segments[0] in section_names:
        return False

    if any(re.fullmatch(r"20\d{2}", segment) for segment in segments):
        return True
    if re.search(r"-\d{5,}(?:\.html?)?$", path):
        return True

    if len(segments) >= 2:
        last = segments[-1]
        if len(last) >= 24 and ("-" in last or "_" in last):
            return True
        if len(segments) >= 3 and len(last) >= 12:
            return True
    return False


def _same_site_link(link, base_url):
    target = urljoin(base_url, link.get("href", ""))
    parsed = urlparse(target)
    base_host = (urlparse(base_url).hostname or "").lower().removeprefix("www.")
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if parsed.scheme not in ("http", "https") or not host:
        return ""
    if host != base_host and not host.endswith("." + base_host):
        return ""
    if target.split("#", 1)[0].rstrip("/") == base_url.split("?", 1)[0].rstrip("/"):
        return ""
    return target


# Extract headline candidates from the current page, prioritizing page/story headings over article metadata.
def extract_headlines(url):
    """Return current page headlines, prioritizing page markup over stale metadata."""
    if not isinstance(url, str) or _is_local_or_internal_url(url):
        return []

    # Check if live DOM extraction is available via extension bridge
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            live_res = extension_bridge.BRIDGE.extract_live_headlines()
            if live_res.get("success") and live_res.get("headlines"):
                validated_live = []
                for h in live_res["headlines"]:
                    nt = _normal_title(h)
                    if nt and nt not in validated_live:
                        validated_live.append(nt)
                if len(validated_live) >= 2:
                    return validated_live[:MAX_HEADLINE_CANDIDATES]
    except Exception:
        pass

    html, final_url = _request_html(url)
    if not html:
        return []

    try:
        soup = BeautifulSoup(html, "html.parser")
        json_ld_payloads = []
        for json_script in soup.find_all(
            "script", attrs={"type": re.compile(r"ld\+json", re.I)}
        ):
            payload = json_script.string or json_script.get_text(" ", strip=True)
            if payload:
                json_ld_payloads.append(payload)

        article_metadata = False
        og_type = soup.find("meta", attrs={"property": "og:type"})
        if og_type and "article" in str(og_type.get("content", "")).lower():
            article_metadata = True

        for node in soup(["script", "style", "noscript", "svg", "footer", "nav"]):
            node.decompose()

        # For a detail page, the first real H1 is the current article title.
        if _is_article_url(final_url) or article_metadata:
            main = soup.find("main")
            article = soup.find("article")
            roots = [root for root in (main, article, soup) if root is not None]
            for root in roots:
                heading = root.find("h1")
                if heading:
                    title = _normal_title(heading.get_text(" ", strip=True))
                    if title:
                        return [title]
            og_title = soup.find("meta", attrs={"property": "og:title"})
            if og_title:
                title = _normal_title(og_title.get("content", ""))
                if title:
                    return [title]

            def find_article_title(node):
                if isinstance(node, dict):
                    kind = node.get("@type", "")
                    if isinstance(kind, list):
                        kind = " ".join(map(str, kind))
                    if any(term in str(kind).lower() for term in (
                        "newsarticle", "article", "reportagenewsarticle",
                    )):
                        title = _normal_title(node.get("headline") or node.get("name") or "")
                        if title:
                            return title
                    for value in node.values():
                        result = find_article_title(value)
                        if result:
                            return result
                elif isinstance(node, list):
                    for value in node:
                        result = find_article_title(value)
                        if result:
                            return result
                return ""

            for raw in json_ld_payloads:
                try:
                    title = find_article_title(json.loads(raw))
                except Exception:
                    title = ""
                if title:
                    return [title]

        found = []
        seen = set()

        def add(value):
            title = _normal_title(value)
            if not title:
                return
            key = _key(title)
            if key and key not in seen:
                seen.add(key)
                found.append(title)

        # 1. OnlineKhabar and news-card specific elements first
        for card_sel in (".ok-news-post h2", ".ok-news-post h1", ".ok-news-post a",
                         ".title a", ".headline a", ".story-heading a", "article h2 a", "article h1 a"):
            for elem in soup.select(card_sel):
                add(elem.get_text(" ", strip=True))

        # 2. Headings in main content
        main_roots = soup.find_all(["main"])
        content_roots = main_roots or [soup]
        for root in content_roots:
            for article in root.find_all(["article"]):
                for heading in article.find_all(["h1", "h2", "h3", "h4"]):
                    add(heading.get_text(" ", strip=True))

        # 3. Headings across page
        heading_roots = main_roots or [soup]
        for root in heading_roots:
            for heading in root.find_all(["h1", "h2", "h3", "h4"]):
                add(heading.get_text(" ", strip=True))

        # 4. Linked story titles
        for link in soup.find_all("a", href=True):
            target = _same_site_link(link, final_url)
            if not target:
                continue
            text = link.get_text(" ", strip=True)
            path = urlparse(target).path.lower()
            story_like = (
                _is_article_url(target)
                or any(token in path for token in (
                    "/news", "/article", "/samachar", "/story", "/world",
                    "/business", "/sports", "/technology", "/politics",
                ))
            )
            if story_like:
                add(text)

        # 5. Structured article metadata as fallback for article URLs
        if _is_article_url(final_url) and len(found) < MAX_HEADLINE_CANDIDATES:
            for raw in json_ld_payloads:
                try:
                    data = json.loads(raw)
                except Exception:
                    continue

                def walk(node):
                    if isinstance(node, dict):
                        kind = node.get("@type", "")
                        if isinstance(kind, list):
                            kind = " ".join(map(str, kind))
                        if any(term in str(kind).lower() for term in (
                            "newsarticle", "article", "reportagenewsarticle",
                        )):
                            add(node.get("headline") or node.get("name") or "")
                        for child in node.values():
                            if isinstance(child, (dict, list)):
                                walk(child)
                    elif isinstance(node, list):
                        for child in node:
                            walk(child)
                walk(data)

        return found[:MAX_HEADLINE_CANDIDATES]
    except Exception as exc:
        return []


# Use visible page text only as a cautious fallback when structured page extraction finds too little.
def _visible_headline_candidates(text):
    """Extract headline candidates from the active tab's copied visible text."""
    candidates, seen = [], set()
    skip_terms = (
        "skip to content", "sign in", "log in", "register", "subscribe",
        "advertisement", "privacy policy", "terms of service", "all rights reserved",
        "मुख्य पृष्ठ", "लगइन", "रजिस्टर", "विज्ञापन", "सबै समाचार", "सम्पर्क",
        "bbc news - breaking news", "breaking news, video and the latest top stories",
        "गोपनीयता नीति", "प्रतिक्रिया", "menu", "search", "read more",
        "read_aloud", "localhost", "127.0.0.1", "va assist", "maya",
    )
    metadata_markers = (
        "minutes ago", "minute ago", "read time", "comments", "एजेन्सी",
        "संवाददाता", "मिनेट अगाडि", "मिनेट अघि", "प्रकाशित", "अपडेट",
        "लेखक", "समाचारदाता",
    )
    ad_markers = (
        "admission open", "bachelor", "mba", "mcs", "bcs", "bit |", "texas",
        "american degree", "scholarship", "college", "university",
    )

    raw_lines = [re.sub(r"\s+", " ", line).strip() for line in re.split(r"[\r\n]+", str(text or ""))]
    usable = []
    for line in raw_lines:
        if not line:
            continue
        low = line.casefold()
        if any(marker in low for marker in metadata_markers):
            usable.append("__METADATA_BOUNDARY__")
            continue
        if any(term in low for term in skip_terms) or any(term in low for term in ad_markers):
            usable.append("__SKIP_BOUNDARY__")
            continue
        if len(line) < 18:
            continue
        usable.append(line)

    merged = []
    for line in usable:
        if line.startswith("__") and line.endswith("__"):
            merged.append(line)
            continue
        if merged and not (merged[-1].startswith("__") and merged[-1].endswith("__")):
            previous = merged[-1]
            if (len(previous) < 170 and len(line) < 110 and not re.search(r"[.!?।:]$", previous)):
                merged[-1] = previous + " " + line
                continue
        merged.append(line)

    for raw in merged:
        if raw.startswith("__") and raw.endswith("__"):
            continue
        title = _normal_title(raw)
        if not title or any(term in title.casefold() for term in skip_terms):
            continue
        key = _key(title)
        if key and key not in seen:
            seen.add(key)
            candidates.append(title)
        if len(candidates) >= MAX_HEADLINE_CANDIDATES:
            break
    return candidates


def _is_search_page(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()
    return (
        (host.endswith("google.com") and path.startswith("/search"))
        or (host.endswith("bing.com") and path.startswith("/search"))
        or (host.endswith("duckduckgo.com") and path in {"/", "/html/"})
        or (host.endswith("search.yahoo.com"))
        or (host.endswith("search.brave.com"))
    )


def lines_from_page(text):
    output = []
    for part in re.split(r"[\r\n]+|(?<=[।!?])\s+", str(text or "")):
        item = _clean(part)
        if len(item) >= 18 and item not in output:
            output.append(item)
        if len(output) >= 20:
            break
    return output


def _headline_language(text):
    """Classify a headline by its dominant writing system."""
    value = str(text or "")
    nepali_count = sum(1 for char in value if "\u0900" <= char <= "\u097F")
    english_count = sum(1 for char in value if char.isascii() and char.isalpha())

    if nepali_count == 0 and english_count == 0:
        return "unknown"
    if nepali_count >= english_count and nepali_count > 0:
        return "nepali"
    return "english"


def filter_headlines_by_language(headlines, language):
    """Keep only headlines belonging to the requested language/script."""
    language = (language or "auto").strip().lower()
    if language not in {"nepali", "english", "auto"}:
        language = "auto"
    if language == "auto":
        language = detect_headline_language(headlines)
    return [
        headline for headline in headlines
        if _headline_language(headline) == language
    ]


def detect_headline_language(headlines, fallback_text=""):
    """Choose the language used by most extracted headlines on the page."""
    labels = [_headline_language(item) for item in headlines]
    nepali_titles = sum(label == "nepali" for label in labels)
    english_titles = sum(label == "english" for label in labels)
    if nepali_titles > english_titles:
        return "nepali"
    if english_titles > nepali_titles:
        return "english"
    for label in labels:
        if label in {"nepali", "english"}:
            return label

    value = str(fallback_text or "")
    nepali_chars = sum(1 for char in value if "\u0900" <= char <= "\u097F")
    english_chars = sum(1 for char in value if char.isascii() and char.isalpha())
    return "nepali" if nepali_chars > english_chars else "english"


# Start a new headline request, filter by requested language, then select up to four.
def read_headlines(first_only=False, language="auto"):
    """Read up to four headlines from the active external news page.

    Never uses localhost or assistant messages as headlines.
    Prints the required extraction report to the terminal.
    Broadcasts the headlines event to the frontend ChartBox.
    Returns newline-delimited headlines for sequential TTS.
    Returns empty string on failure (never an internal error string).
    """
    global _CURRENT_HEADLINES, _CURRENT_HEADLINE_ITEMS, _CURRENT_HEADLINE_URL, _CURRENT_HEADLINE_SITE, _HEADLINE_INDEX

    language = (language or "auto").strip().lower()
    if language not in {"nepali", "english", "auto"}:
        language = "auto"

    _CURRENT_HEADLINES = []
    _CURRENT_HEADLINE_ITEMS = []
    _CURRENT_HEADLINE_URL = ""
    _CURRENT_HEADLINE_SITE = ""
    _HEADLINE_INDEX = 0

    url = _active_url()
    try:
        from backend.terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.browser(f"Extracting headlines from active page: {url or 'None'}")
    except Exception:
        pass
    if not url or _is_local_or_internal_url(url):
        print("\n==================================================")
        print("VA ASSIST — HEADLINE EXTRACTION")
        print("Website: None")
        print(f"URL: {url or 'No active external URL'}")
        print("Total Valid Headlines: 0")
        print("Status: FAILED (No active external website)")
        print("==================================================\n")
        return ""

    site_name = _site_name_from_url(url)
    visible_text = _visible_text()
    visible_candidates = _visible_headline_candidates(visible_text)

    if _is_search_page(url):
        candidates = visible_candidates or extract_headlines(url)
    elif _is_article_url(url) and visible_candidates:
        candidates = [visible_candidates[0]]
    else:
        candidates = extract_headlines(url)
        if not candidates:
            candidates = visible_candidates

    # Filter out any non-headline strings
    valid_candidates = []
    seen = set()
    for c in candidates:
        nt = _normal_title(c)
        if nt:
            k = _key(nt)
            if k and k not in seen:
                seen.add(k)
                valid_candidates.append(nt)

    if language == "auto":
        language = detect_headline_language(valid_candidates, visible_text)
    language_headlines = filter_headlines_by_language(valid_candidates, language)
    selected = language_headlines[:MAX_HEADLINES] if language_headlines else valid_candidates[:MAX_HEADLINES]
    _CURRENT_HEADLINES = selected

    if not _CURRENT_HEADLINES:
        print("\n==================================================")
        print("VA ASSIST — HEADLINE EXTRACTION")
        print(f"Website: {site_name}")
        print(f"URL: {url}")
        print("Total Valid Headlines: 0")
        print("Status: FAILED (No valid headlines found)")
        print("==================================================\n")
        return ""

    _CURRENT_HEADLINE_URL = url
    _CURRENT_HEADLINE_SITE = site_name

    items = []
    for idx, headline in enumerate(_CURRENT_HEADLINES, start=1):
        is_nep = bool(re.search(r"[\u0900-\u097F]", headline))
        items.append({
            "number": idx,
            "title": headline,
            "url": url,
            "snippet": "",
            "language": "ne" if is_nep else "en"
        })
    _CURRENT_HEADLINE_ITEMS = items

    # Section 3 Step 4: Print clear terminal report
    print("\n==================================================")
    print("VA ASSIST — HEADLINE EXTRACTION")
    print()
    print(f"Website: {site_name}")
    print(f"URL: {url}")
    print()
    for idx, headline in enumerate(_CURRENT_HEADLINES, start=1):
        print(f"{idx}. {headline}")
    print()
    print(f"Total Valid Headlines: {len(_CURRENT_HEADLINES)}")
    print("Status: SUCCESS")
    print("==================================================\n")

    # Section 3 Step 3: Broadcast headlines event to frontend ChartBox
    try:
        from backend.dispatcher import broadcast_event
        broadcast_event("headlines", {
            "url": url,
            "title": site_name,
            "headlines": _CURRENT_HEADLINES,
            "items": items,
        })
        print(f"[HEADLINES] Broadcasted headlines event to frontend ChartBox for {site_name}")
    except Exception as exc:
        print(f"[HEADLINES] Error broadcasting headlines event to frontend ChartBox: {exc}")

    # Save to GLOBAL_CONTEXT for follow-up headline commands
    try:
        from backend.intent_engine import GLOBAL_CONTEXT
        GLOBAL_CONTEXT.set_headlines(items, url=url)
        GLOBAL_CONTEXT.set_active_page(url=url, title=site_name)
    except Exception as exc:
        print(f"[HEADLINES] Error updating GLOBAL_CONTEXT: {exc}")

    spoken_headlines = _CURRENT_HEADLINES[:1] if first_only else _CURRENT_HEADLINES
    _HEADLINE_INDEX = 1 if first_only else len(_CURRENT_HEADLINES)
    try:
        from backend.terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.browser(f"Extracted {len(_CURRENT_HEADLINES)} headlines from {site_name}.")
    except Exception:
        pass
    return "\n".join(spoken_headlines)


def get_current_headlines() -> list[str]:
    """Return the list of current active headlines."""
    return list(_CURRENT_HEADLINES)


# Advance through the current request’s headline list without repeating old content.
def read_next_headline():
    global _HEADLINE_INDEX
    if not _CURRENT_HEADLINES:
        return read_headlines()

    if _HEADLINE_INDEX >= len(_CURRENT_HEADLINES):
        return _speech("There are no more headlines in the current page's list.")

    headline = _CURRENT_HEADLINES[_HEADLINE_INDEX]
    _HEADLINE_INDEX += 1

    print("\n==================================================")
    print("VA ASSIST — NEXT HEADLINE")
    print(f"{_HEADLINE_INDEX}. {headline}")
    print("==================================================\n")
    return _speech(headline)


def read_headline_by_index(index: int) -> str:
    """Read a specific headline by 1-based index."""
    if not _CURRENT_HEADLINES:
        # Check GLOBAL_CONTEXT
        try:
            from backend.intent_engine import GLOBAL_CONTEXT
            item = GLOBAL_CONTEXT.get_headline(index)
            if item:
                return _speech(item.get("title", ""))
        except Exception:
            pass
        return _speech(f"Headline number {index} is not available. Please ask me to read the headlines first.")

    if 1 <= index <= len(_CURRENT_HEADLINES):
        headline = _CURRENT_HEADLINES[index - 1]
        print(f"\n[HEADLINE {index}] {headline}\n")
        return _speech(headline)
    return _speech(f"Headline number {index} is not available. There are {len(_CURRENT_HEADLINES)} headlines.")


def explain_headline(index: int) -> str:
    """Explain or provide details for a specific headline by index."""
    if not _CURRENT_HEADLINES:
        try:
            from backend.intent_engine import GLOBAL_CONTEXT
            item = GLOBAL_CONTEXT.get_headline(index)
            if item:
                title = item.get("title", "")
                snippet = item.get("snippet", "")
                return _speech(f"Headline {index}: {title}. {snippet}".strip())
        except Exception:
            pass
        return _speech(f"Headline {index} is not available.")

    if 1 <= index <= len(_CURRENT_HEADLINES):
        title = _CURRENT_HEADLINES[index - 1]
        snippet = ""
        if index <= len(_CURRENT_HEADLINE_ITEMS):
            snippet = _CURRENT_HEADLINE_ITEMS[index - 1].get("snippet", "")
        detail = f"Headline {index}: {title}." + (f" {snippet}" if snippet else "")
        return _speech(detail)
    return _speech(f"Headline {index} is not available.")


def open_headline(index: int) -> Tuple[bool, str]:
    """Open the article corresponding to a specific headline index."""
    target_url = ""
    title = ""
    if index <= len(_CURRENT_HEADLINE_ITEMS):
        target_url = _CURRENT_HEADLINE_ITEMS[index - 1].get("url", "")
        title = _CURRENT_HEADLINE_ITEMS[index - 1].get("title", "")
    elif not target_url:
        try:
            from backend.intent_engine import GLOBAL_CONTEXT
            item = GLOBAL_CONTEXT.get_headline(index)
            if item:
                target_url = item.get("url", "")
                title = item.get("title", "")
        except Exception:
            pass

    if not target_url or _is_local_or_internal_url(target_url):
        return False, f"Could not find a link for headline {index}."

    try:
        from backend import browser_dom
        return browser_dom.navigate_url(target_url, site=_CURRENT_HEADLINE_SITE)
    except Exception as e:
        return False, f"Failed to open headline {index}: {e}"


# Read the current article/page content rather than treating arbitrary paragraphs as headlines.
def read_article():
    url = _active_url()
    try:
        from backend.terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.browser(f"Extracting headlines from active page: {url or 'None'}")
    except Exception:
        pass
    if not url or _is_local_or_internal_url(url):
        return _speech("I could not identify an active external web page to read.")

    text = _visible_text()
    if len(text.strip()) < 40:
        text = _downloaded_text(url)

    if len(text.strip()) < 40:
        return _speech("I could not extract text from the current page. Open the article, wait for it to load, then try again.")

    return _speech(text[:25000])
