"""
VA Assist - Browser Control
---------------------------
Main browser command router for VA Assist.

Features:
- Google searches through browser_modules.search_engine.search_engine
- Google result reading and opening
- YouTube search and video opening
- Facebook, Instagram, Reddit, LinkedIn and other website searches
- Search within Nepali and international news websites
- Read page text, headlines and search results
- Open websites and direct URLs
- Type prompts into ChatGPT without automatically submitting them
- Supports the existing handle_browser_command(command) interface
"""

import os
import json
import base64
import re
import time
from datetime import datetime, timedelta

from urllib.parse import quote_plus, urlparse, parse_qs
from difflib import SequenceMatcher

import requests
from bs4 import BeautifulSoup

# ------------------------------------------------------------
# BROWSER FEATURE MODULES
# ------------------------------------------------------------

from .browser_modules.search_engine import search_engine

try:
    from .browser_modules.social_media import social_media
except Exception:
    social_media = None

try:
    from .browser_modules.youtube import youtube
except Exception:
    youtube = None

try:
    from .browser_modules.reading import reading
except Exception:
    reading = None

try:
    import pyautogui
except Exception:
    pyautogui = None

try:
    import pyperclip
except Exception:
    pyperclip = None

try:
    import pygetwindow
except Exception:
    pygetwindow = None


# ------------------------------------------------------------
# GLOBAL STATE
# ------------------------------------------------------------

CURRENT_URL = ""
CURRENT_SITE = ""
CURRENT_QUERY = ""

# Keep all VA Assist navigation in the browser explicitly selected by the user.
SELECTED_BROWSER = "chrome"
BROWSER_TAB_READY = False

# Result format:
# [(title, url, snippet), ...]
CURRENT_RESULTS = []

CURRENT_HEADLINES = []
HEADLINE_INDEX = 0
LAST_ACTION = ""

REQUEST_TIMEOUT = 10

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    )
}


# At least 50 natural alternatives for the same top-four headline-reading action.
# Keep these as command aliases, not separate behaviours: all route to the same
# current-page extraction, language filter, terminal printout and sequential TTS.
HEADLINE_READ_KEYWORDS = frozenset(
    ('read headline', 'read the headline', 'read headlines', 'read the headlines', 'read news headline', 'read the news headline', 'read news headlines', 'read the news headlines', 'read top headline', 'read top headlines', 'read the top headlines', 'read top four headlines', 'read the top four headlines', 'read latest headline', 'read latest headlines', 'read the latest headlines', "read today's headline", "read today's headlines", 'read today headlines', 'read current headline', 'read current headlines', 'read main headline', 'read main headlines', 'read all headline', 'read all headlines', 'read four headline', 'read four headlines', 'read first four headlines', 'read the first four headlines', 'read news', 'read the news', 'read latest news', "read today's news", 'read today news', 'read current news', 'read top news', 'read the top news', 'read breaking news', 'read latest breaking news', 'speak headline', 'speak the headline', 'speak headlines', 'speak the headlines', 'speak news headlines', 'speak the news headlines', 'say headline', 'say headlines', 'say the headlines', 'tell me the headlines', 'tell me headlines', 'tell me the news headlines', 'announce headlines', 'announce the headlines', 'give me headlines', 'give me the headlines', 'show headlines', 'show the headlines', 'start headline reading', 'start reading headlines', 'begin headline reading', 'begin reading headlines', 'headline reading', 'news headline reading', 'headlines please', 'read headlines please', 'please read headlines', 'please read the headlines', 'can you read headlines', 'can you read the headlines', 'i want to hear headlines', 'let me hear the headlines', 'read out headlines', 'read out the headlines', 'read out the news', 'read the news stories', 'read top stories', 'read the top stories', "read today's top stories", 'read latest stories', 'read the latest stories', 'read news titles', 'read the news titles', 'read story headlines', 'read the story headlines', 'read headlines aloud', 'read the headlines aloud', 'read news aloud', 'read the news aloud', 'शीर्षक पढ', 'शीर्षकहरू पढ', 'समाचार शीर्षक पढ', 'समाचारका शीर्षक पढ', 'मुख्य समाचार पढ', 'ताजा समाचार पढ', 'आजका समाचार पढ', 'आजका शीर्षक पढ', 'हेडलाइन पढ', 'हेडलाइनहरू पढ', 'समाचारका हेडलाइन पढ', 'मुख्य हेडलाइन पढ', 'ताजा हेडलाइन सुनाउ', 'समाचार शीर्षक सुनाउ', 'शीर्षक सुनाउ', 'शीर्षकहरू सुनाउ', 'समाचार पढेर सुनाउ', 'मुख्य समाचार सुनाउ', 'आजका समाचार सुनाउ', 'ताजा समाचार सुनाउ')
)


# ------------------------------------------------------------
# SUPPORTED WEBSITES
# ------------------------------------------------------------

SITES = {
    "google": "https://www.google.com/",
    "google news": "https://news.google.com/",
    "youtube": "https://www.youtube.com/",
    "facebook": "https://www.facebook.com/",
    "instagram": "https://www.instagram.com/",
    "chatgpt": "https://chatgpt.com/",

    "online khabar": "https://www.onlinekhabar.com/",
    "onlinekhabar": "https://www.onlinekhabar.com/",
    "kantipur": "https://ekantipur.com/",
    "kantipur news": "https://ekantipur.com/",
    "ekantipur": "https://ekantipur.com/",
    "e kantipur": "https://ekantipur.com/",
    "setopati": "https://www.setopati.com/",
    "ratopati": "https://www.ratopati.com/",
    "bbc": "https://www.bbc.com/news",
    "bbc news": "https://www.bbc.com/news",
    "cnn": "https://www.cnn.com/",
    "kathmandu post": "https://kathmandupost.com/",
    "the kathmandu post": "https://kathmandupost.com/",
    "nepali times": "https://nepalitimes.com/",

    "wikipedia": "https://www.wikipedia.org/",
    "reddit": "https://www.reddit.com/",
    "linkedin": "https://www.linkedin.com/",
    "gmail": "https://mail.google.com/",
    "whatsapp": "https://web.whatsapp.com/",
    "telegram": "https://web.telegram.org/",
    "spotify": "https://open.spotify.com/",
    "amazon": "https://www.amazon.com/",
    "daraz": "https://www.daraz.com.np/",
    "github": "https://github.com/",
    "google maps": "https://maps.google.com/",
    "google drive": "https://drive.google.com/",
    "google docs": "https://docs.google.com/",
    "google translate": "https://translate.google.com/",
}


ALIASES = {
    "onlinekhabar": "online khabar",
    "online cover": "online khabar",
    "kantipur news": "kantipur",
    "ekantipur": "kantipur",
    "e kantipur": "kantipur",
    "bbc news": "bbc",
    "the kathmandu post": "kathmandu post",
    "chat gpt": "chatgpt",
    "you tube": "youtube",
    "you toob": "youtube",
}


SOCIAL_SEARCH = {
    "google": lambda q: (
        "https://www.google.com/search?q=" + quote_plus(q)
    ),
    "youtube": lambda q: (
        "https://www.youtube.com/results?search_query="
        + quote_plus(q)
    ),
    "facebook": lambda q: (
        "https://www.facebook.com/search/top/?q="
        + quote_plus(q)
    ),
    "instagram": lambda q: (
        "https://www.instagram.com/explore/search/keyword/?q="
        + quote_plus(q)
    ),
    "tiktok": lambda q: (
        "https://www.tiktok.com/search?q=" + quote_plus(q)
    ),
    "reddit": lambda q: (
        "https://www.reddit.com/search/?q=" + quote_plus(q)
    ),
    "wikipedia": lambda q: (
        "https://en.wikipedia.org/w/index.php?search="
        + quote_plus(q)
    ),
    "linkedin": lambda q: (
        "https://www.linkedin.com/search/results/all/?keywords="
        + quote_plus(q)
    ),
    "google news": lambda q: (
        "https://news.google.com/search?q=" + quote_plus(q)
    ),
    "spotify": lambda q: (
        "https://open.spotify.com/search/" + quote_plus(q)
    ),
}


SITE_DOMAINS = {
    "online khabar": "onlinekhabar.com",
    "kantipur": "ekantipur.com",
    "setopati": "setopati.com",
    "ratopati": "ratopati.com",
    "bbc": "bbc.com",
    "cnn": "cnn.com",
    "kathmandu post": "kathmandupost.com",
    "nepali times": "nepalitimes.com",
}


# ------------------------------------------------------------
# TEXT HELPERS
# ------------------------------------------------------------

def norm(text):
    """Normalize recognized voice commands."""
    text = (text or "").lower().strip()
    text = re.sub(r"[,.!?;:]+", " ", text)
    return " ".join(text.split())


def is_headline_read_command(text):
    """Recognize 100+ English/Nepali variants of the top-four headline command."""
    value = norm(text)
    if not value:
        return False
    if value in HEADLINE_READ_KEYWORDS:
        return True
    return any(keyword in value for keyword in HEADLINE_READ_KEYWORDS if len(keyword) >= 10)


def clean(text):
    """Remove unwanted whitespace and null characters."""
    return re.sub(
        r"\s+",
        " ",
        (text or "").replace("\x00", " ")
    ).strip()


def is_nepali(text):
    """Return True if the text contains Devanagari characters."""
    return any(
        "\u0900" <= char <= "\u097F"
        for char in (text or "")
    )


def speech_text(text):
    """Format read-aloud text without destroying headline line boundaries.

    Each headline is kept on its own line so the speech engine can synthesize
    and play headlines one at a time, in their original page order.
    """
    raw_text = str(text or "").replace("\x00", " ")
    lines = [clean(line) for line in raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    text = "\n".join(line for line in lines if line)

    if is_nepali(text):
        return "READ_ALOUD_NE:" + text

    return "READ_ALOUD:" + text


def canonical(site):
    site = norm(site)
    return ALIASES.get(site, site)


def find_site(text):
    """Identify a supported website mentioned in a voice command."""
    text = norm(text)

    if not text:
        return None

    names = sorted(
        set(SITES) | set(ALIASES),
        key=len,
        reverse=True
    )

    for name in names:
        pattern = r"(?<!\w)" + re.escape(name) + r"(?!\w)"

        if re.search(pattern, text):
            return canonical(name)

    speech_aliases = {
        "online khabar": (
            "online cover",
            "online khabar",
            "onlinekhabar",
        ),
        "kantipur": (
            "kanti pur",
            "ekantipur",
            "e kantipur",
        ),
        "youtube": (
            "you tube",
            "you toob",
            "you-tube",
        ),
        "chatgpt": (
            "chat gpt",
            "chat g p t",
        ),
        "bbc": ("b b c",),
    }

    for site, aliases in speech_aliases.items():
        for alias in aliases:
            if text == alias or text.startswith(alias + " "):
                return site

    return None


# ------------------------------------------------------------
# BROWSER NAVIGATION
# ------------------------------------------------------------

def select_browser(browser):
    """Set the persistent browser preference to Chrome or Edge."""
    global SELECTED_BROWSER, BROWSER_TAB_READY
    browser = (browser or "").strip().lower()
    if browser not in {"chrome", "edge"}:
        return False
    SELECTED_BROWSER = browser
    # Switching browsers starts a tab session in the newly selected browser.
    BROWSER_TAB_READY = False
    print(f"VA Assist selected browser: {SELECTED_BROWSER.title()}")
    return True


def _search_engine_url(query):
    """Return the results page matching the search module's extracted provider."""
    provider = ""
    for name in ("get_current_provider", "current_provider", "get_provider"):
        value = getattr(search_engine, name, None)
        try:
            provider = str(value() if callable(value) else value or "").lower()
        except Exception:
            provider = ""
        if provider:
            break

    encoded = quote_plus(query)
    if "bing" in provider:
        return "https://www.bing.com/search?q=" + encoded
    if "duck" in provider:
        return "https://duckduckgo.com/?q=" + encoded
    return SOCIAL_SEARCH["google"](query)


def open_url(url, site="", query=""):
    """Open external websites and search results in the automation Chrome browser via CDP."""
    global CURRENT_URL, CURRENT_SITE, CURRENT_QUERY, LAST_ACTION, BROWSER_TAB_READY

    if not url or not (url.startswith(("http://", "https://")) or url == "about:blank"):
        print("Invalid browser URL:", url)
        return False

    CURRENT_URL = url
    CURRENT_SITE = canonical(site) if site else ""
    CURRENT_QUERY = query or ""
    LAST_ACTION = "open"

    try:
        from .terminal_logger import TERMINAL_LOGGER
        TERMINAL_LOGGER.browser(f"Opening browser URL: {url} (site: {site or 'web'})")
    except Exception:
        pass

    # 1. Prefer Chrome Extension Bridge (controls user's existing Chrome window & profile)
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, verified_url = extension_bridge.BRIDGE.open_or_switch_tab(url, site=CURRENT_SITE)
            if ok:
                CURRENT_URL = verified_url or url
                BROWSER_TAB_READY = True
                return True
    except Exception as ext_err:
        print("[BROWSER] Extension bridge navigation notice:", ext_err)

    # 2. Centralized CDP / Browser DOM fallback
    try:
        from . import browser_dom
        if browser_dom.is_browser_available():
            ok, verified_url = browser_dom.navigate_url(url, site=CURRENT_SITE)
            if ok and verified_url:
                CURRENT_URL = verified_url
                BROWSER_TAB_READY = True
                return True
    except Exception as cdp_err:
        print("[BROWSER] Navigation error:", cdp_err)

    return False


def close_current_tab() -> Tuple[bool, str]:
    """Close the currently active tab in existing Chrome via extension bridge."""
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return extension_bridge.BRIDGE.close_current_tab()
    except Exception as ext_err:
        print("[BROWSER] Extension bridge close tab notice:", ext_err)
    return False, "VA Assist Chrome extension is not connected."


# ------------------------------------------------------------
# SOCIAL MEDIA MODULE INTEGRATION
# ------------------------------------------------------------

# Synchronize browser_control's command context with the automation Chrome tab.
def _set_social_browser_state(platform, url, query=""):
    global CURRENT_URL, CURRENT_SITE, CURRENT_QUERY, LAST_ACTION
    CURRENT_URL = url or CURRENT_URL
    CURRENT_SITE = canonical(platform) if platform else CURRENT_SITE
    CURRENT_QUERY = query or ""
    LAST_ACTION = "social_media_dom_navigation"


# Social actions use the DOM-connected automation Chrome. Keep the browser
# router's current-site state in sync so follow-up voice commands target the
# site the user actually opened, rather than falling through to Google.
if social_media is not None:
    try:
        configure_social_media = getattr(social_media, "configure", None)
        if callable(configure_social_media):
            try:
                configure_social_media(open_url, _set_social_browser_state)
            except TypeError:
                configure_social_media(open_url)
    except Exception as error:
        print("Social media module setup error:", repr(error))


def open_site(site):
    global CURRENT_RESULTS, CURRENT_HEADLINES, HEADLINE_INDEX

    site = canonical(site)
    url = SITES.get(site)

    if not url:
        return False, f"I could not identify the website {site}."

    CURRENT_RESULTS = []
    CURRENT_HEADLINES = []
    HEADLINE_INDEX = 0

    if not open_url(url, site, query=""):
        return False, f"I could not open {site}."

    return True, f"Opening {site}."


def open_target(target):
    """Open a known website, domain or the first Google result."""
    global CURRENT_RESULTS

    target = clean(target)
    site = find_site(target)

    if site:
        return open_site(site)

    domain = (
        target.lower()
        .strip()
        .removeprefix("https://")
        .removeprefix("http://")
        .strip("/")
    )

    if "." in domain and " " not in domain:
        url = "https://" + domain
        open_url(url, domain.split(".")[0])
        return True, f"Opening {domain}."

    results = google_results(target)

    if results:
        CURRENT_RESULTS = results
        open_url(results[0][1], "google", target)
        return True, f"Opening {results[0][0]}."

    url = SOCIAL_SEARCH["google"](target)
    open_url(url, "google", target)

    return True, (
        f"I could not identify an exact website, "
        f"so I searched Google for {target}."
    )


# ------------------------------------------------------------
# GOOGLE SEARCH MODULE INTEGRATION
# ------------------------------------------------------------

def _normalize_module_results(items):
    """
    Convert module results into:
    [(title, url, snippet), ...]

    Supports common result formats:
    - (title, url, snippet)
    - (title, url)
    - dictionaries containing title/url/snippet
    """
    normalized = []

    if not items:
        return normalized

    if isinstance(items, dict):
        items = items.get(
            "results",
            items.get("items", [])
        )

    if not isinstance(items, (list, tuple)):
        return normalized

    for item in items:
        try:
            if isinstance(item, dict):
                title = clean(
                    item.get("title")
                    or item.get("name")
                    or ""
                )
                url = clean(
                    item.get("url")
                    or item.get("link")
                    or ""
                )
                snippet = clean(
                    item.get("snippet")
                    or item.get("description")
                    or ""
                )

            elif isinstance(item, (list, tuple)):
                title = clean(item[0]) if len(item) > 0 else ""
                url = clean(item[1]) if len(item) > 1 else ""
                snippet = clean(item[2]) if len(item) > 2 else ""

            else:
                continue

            if (
                title
                and url.startswith(("http://", "https://"))
            ):
                normalized.append((title, url, snippet))

        except Exception as error:
            print("Could not normalize a search result:", repr(error))

    return normalized[:10]


def _call_module_function(function_names, *args, **kwargs):
    """
    Try supported function names in the search_engine module.

    Returns:
        (function_was_found, function_result)

    This prevents an unavailable optional method from breaking
    the rest of browser_control.py.
    """
    for name in function_names:
        function = getattr(search_engine, name, None)

        if not callable(function):
            continue

        try:
            return True, function(*args, **kwargs)

        except TypeError:
            # Try the function with positional arguments only.
            if kwargs:
                try:
                    return True, function(*args)
                except Exception as error:
                    print(
                        f"Search module function {name} failed:",
                        repr(error)
                    )
            else:
                print(
                    f"Search module function {name} failed "
                    "because of incompatible arguments."
                )

        except Exception as error:
            print(
                f"Search module function {name} failed:",
                repr(error)
            )

    return False, None


def _module_current_results():
    """Retrieve cached results from the Google search module if available."""
    found, value = _call_module_function(
        (
            "get_results",
            "get_current_results",
            "get_search_results",
        )
    )

    if found:
        return _normalize_module_results(value)

    for attribute in (
        "CURRENT_RESULTS",
        "current_results",
        "results",
        "search_results",
    ):
        value = getattr(search_engine, attribute, None)

        if value:
            results = _normalize_module_results(value)

            if results:
                return results

    return []


def _select_most_relevant_result(query: str, results: list):
    """
    Find the most relevant result for a user query.
    Returns (index, title, url, snippet) or (None, None, None, None).
    """
    if not results:
        return None, None, None, None

    query_lower = query.lower().strip()
    query_tokens = set(re.findall(r"\w+", query_lower))

    best_idx = 0
    best_score = -1.0

    for i, item in enumerate(results):
        if not item or len(item) < 2:
            continue
        title = item[0] or ""
        url = item[1] or ""
        snippet = item[2] if len(item) > 2 else ""

        # Ignore search engine internal links or tracking loops
        netloc = urlparse(url).netloc.lower()
        if any(bad in netloc for bad in ("bing.com", "google.com", "duckduckgo.com", "yahoo.com")):
            continue

        score = 0.0
        title_lower = title.lower()
        snippet_lower = snippet.lower()
        url_lower = url.lower()

        # Token overlap with title (highest weight)
        title_tokens = set(re.findall(r"\w+", title_lower))
        if query_tokens:
            overlap = len(query_tokens.intersection(title_tokens)) / len(query_tokens)
            score += overlap * 4.0

        # Exact substring matches
        if query_lower in title_lower:
            score += 3.0
        if query_lower in url_lower:
            score += 2.0
        if query_lower in snippet_lower:
            score += 1.0

        # Sequence matcher ratio for fuzzy similarity
        sim = SequenceMatcher(None, query_lower, title_lower).ratio()
        score += sim * 2.0

        # Penalize if it's much lower in rank
        score -= i * 0.1

        if score > best_score:
            best_score = score
            best_idx = i

    if best_idx is not None and best_idx < len(results):
        chosen = results[best_idx]
        return best_idx, chosen[0], chosen[1], (chosen[2] if len(chosen) > 2 else "")

    return 0, results[0][0], results[0][1], (results[0][2] if len(results[0]) > 2 else "")


def _module_google_search(query):
    """
    Universal Visible Web Search:
    Performs real Google web search visibly in user's existing Chrome window,
    extracts top 5 destination results directly from the live Chrome page via
    the extension bridge, remembers results in the active search session, and
    prompts the user to select a result by voice or click.
    """
    global CURRENT_RESULTS, CURRENT_QUERY, CURRENT_URL
    global CURRENT_SITE, LAST_ACTION

    from .terminal_logger import TERMINAL_LOGGER

    query = clean(query)
    if not query:
        return True, "Please say what you want to search for."

    # Clear any previous search results to avoid stale data reuse
    if hasattr(search_engine, "clear_search_session"):
        search_engine.clear_search_session()
    CURRENT_RESULTS = []
    CURRENT_QUERY = query
    CURRENT_SITE = "google"
    LAST_ACTION = "search"

    TERMINAL_LOGGER.search(f"User query: {query}")
    TERMINAL_LOGGER.search("Search engine: Google")
    TERMINAL_LOGGER.search("Navigating to search page...")

    # Wire search_engine callback to open URLs in user's existing Chrome profile
    if hasattr(search_engine, "set_open_url_callback"):
        search_engine.set_open_url_callback(open_url)

    # 1. Open Google search visibly in the existing Chrome window
    search_url = f"https://www.google.com/search?q={quote_plus(query)}"
    CURRENT_URL = search_url
    opened = open_url(search_url, site="google", query=query)

    TERMINAL_LOGGER.search("Waiting for search results...")

    ranked_results = []
    extraction_error = ""

    # 2. Extract live organic search results from the visible Google tab via the extension bridge
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            for attempt in range(4):
                time.sleep(1.0)
                live_extract = extension_bridge.BRIDGE.extract_live_search_results(query, engine="google", timeout=8.0)
                if live_extract.get("success") and live_extract.get("results"):
                    ranked_results = live_extract.get("results")
                    break
    except Exception as e:
        extraction_error = str(e)
        print("[BROWSER] Live extension search extraction notice:", e)

    # 3. Fallback extraction: If Google live extraction returned empty, try Bing in the visible browser
    if not ranked_results:
        try:
            from backend import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                TERMINAL_LOGGER.search("Google live extraction returned 0 elements. Trying Bing fallback in browser...")
                TERMINAL_LOGGER.search("Search engine: Bing")
                TERMINAL_LOGGER.search("Navigating to search page...")
                bing_url = f"https://www.bing.com/search?q={quote_plus(query)}"
                CURRENT_URL = bing_url
                open_url(bing_url, site="bing", query=query)
                TERMINAL_LOGGER.search("Waiting for search results...")
                for attempt in range(3):
                    time.sleep(1.0)
                    live_extract = extension_bridge.BRIDGE.extract_live_search_results(query, engine="bing", timeout=8.0)
                    if live_extract.get("success") and live_extract.get("results"):
                        ranked_results = live_extract.get("results")
                        break
        except Exception as e:
            if not extraction_error:
                extraction_error = str(e)

    # 4. Fallback extraction if browser extraction returned empty (ensures quality results from headless provider)
    if not ranked_results:
        try:
            search_function = getattr(search_engine, "search_google", None)
            if not callable(search_function):
                search_function = getattr(search_engine, "search_web", None)

            if callable(search_function):
                search_function(query, open_browser=False)
                session = getattr(search_engine, "get_latest_search_session", lambda: {})()
                ranked_results = session.get("results", [])

            if not ranked_results:
                b_res = bing_results(query)
                if not b_res:
                    b_res = google_results(query)
                ranked_results = [
                    {
                        "number": idx,
                        "title": r[0],
                        "url": r[1],
                        "snippet": r[2] if len(r) > 2 else "",
                        "domain": urlparse(r[1]).netloc.replace("www.", ""),
                        "is_official": False,
                    }
                    for idx, r in enumerate(b_res[:5], 1)
                ]
        except Exception as error:
            if not extraction_error:
                extraction_error = str(error)
            print("Search engine fallback notice:", repr(error))

    if ranked_results:
        TERMINAL_LOGGER.search("Search result elements detected.")
        count = min(5, len(ranked_results))
        ranked_results = ranked_results[:count]
        for idx, r in enumerate(ranked_results, 1):
            r["number"] = idx

        CURRENT_RESULTS = [
            (r.get("title", ""), r.get("url", ""), r.get("snippet", ""))
            for r in ranked_results
        ]

        if hasattr(search_engine, "SEARCH_SESSION"):
            search_engine.SEARCH_SESSION["query"] = query
            search_engine.SEARCH_SESSION["session_id"] = f"search_{int(time.time()*1000)}"
            search_engine.SEARCH_SESSION["timestamp"] = time.time()
            search_engine.SEARCH_SESSION["provider"] = "Google"
            search_engine.SEARCH_SESSION["results"] = ranked_results
            search_engine.SEARCH_SESSION["offset"] = 0
            search_engine.CURRENT_RESULTS = CURRENT_RESULTS

        # Also record the primary result in GLOBAL_CONTEXT for follow-up navigation
        try:
            from .intent_engine import GLOBAL_CONTEXT
            GLOBAL_CONTEXT.selected_result_url = ranked_results[0].get("url", "")
            GLOBAL_CONTEXT.selected_result_title = ranked_results[0].get("title", "")
        except Exception:
            pass

        TERMINAL_LOGGER.search(f"Extracted {count} valid results.")
        TERMINAL_LOGGER.search("Stored current search context.")
        TERMINAL_LOGGER.search("Search completed successfully.")

        msg = (
            f"I found the top {count} search results for {query}. "
            "Which one would you like me to open? You can say open the first result, "
            "open the second result, or choose any result from 1 to 5."
        )
        return True, msg

    TERMINAL_LOGGER.search_error("Search page opened but no valid result links were extracted.")
    TERMINAL_LOGGER.search_error(f"Actual reason: {extraction_error or 'Neither Google nor fallback engines yielded extractable result elements within the timeout.'}")

    return False, f"The search page for {query} is open, but I could not extract result links. Please wait for the page to finish loading and try again."
    if count == 5:
        msg = (
            "I found 5 results. Which result would you like to open? "
            "You can say open the first result, open the second result, "
            "or choose any result from 1 to 5."
        )
    elif count > 1:
        msg = (
            f"I found {count} results. Which result would you like to open? "
            "You can say open the first result, open the second result, "
            f"or choose any result from 1 to {count}."
        )
    else:
        msg = "I found 1 result. Would you like me to open it?"

    return True, msg


# ------------------------------------------------------------
# GOOGLE SEARCH RESULT EXTRACTION FALLBACK
# ------------------------------------------------------------

def google_api_search(query, site_domain=None):
    """
    Optional Google Custom Search API.

    Requires GOOGLE_API_KEY and GOOGLE_CSE_ID environment variables.
    Returns an empty list when credentials are missing.
    """
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    engine_id = os.getenv("GOOGLE_CSE_ID", "").strip()

    placeholders = {
        "YOUR_API_KEY",
        "YOUR_SEARCH_ENGINE_ID",
        "YOUR_GOOGLE_API_KEY",
        "YOUR_GOOGLE_CSE_ID",
    }

    if (
        not api_key
        or not engine_id
        or api_key.upper() in placeholders
        or engine_id.upper() in placeholders
    ):
        return []

    search_query = (
        f"site:{site_domain} {query}"
        if site_domain else query
    )

    try:
        response = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params={
                "key": api_key,
                "cx": engine_id,
                "q": search_query,
                "num": 10,
            },
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()
        data = response.json()

        results = []

        for item in data.get("items", []):
            results.append((
                clean(item.get("title", "")),
                item.get("link", ""),
                clean(item.get("snippet", "")),
            ))

        return _normalize_module_results(results)

    except Exception as error:
        print("Google API search failed:", repr(error))
        return []


def google_results(query, site_domain=None):
    """
    Retrieve search result records for fallback reading/opening.

    Google Custom Search API is attempted first when configured.
    Google HTML and DuckDuckGo HTML are fallback methods.
    """
    query = clean(query)

    if not query:
        return []

    api_results = google_api_search(query, site_domain)

    if api_results:
        return api_results

    search_query = (
        f"site:{site_domain} {query}"
        if site_domain else query
    )

    url = (
        "https://www.google.com/search?q="
        + quote_plus(search_query)
    )

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        seen = set()

        for item in soup.select("div.MjjYud"):
            anchor = item.select_one("a[href]")
            heading = item.select_one("h3")
            snippet = item.select_one(".VwiC3b")

            if not anchor or not heading:
                continue

            href = anchor.get("href", "").strip()

            if not href.startswith(("http://", "https://")):
                continue

            host = urlparse(href).netloc.lower()

            if "google.com" in host or href in seen:
                continue

            title = clean(heading.get_text(" ", strip=True))

            if not title:
                continue

            seen.add(href)

            results.append((
                title,
                href,
                clean(snippet.get_text(" ", strip=True))
                if snippet else "",
            ))

        if results:
            return results[:10]

    except Exception as error:
        print("Google result extraction failed:", repr(error))

    # DuckDuckGo HTML fallback.
    try:
        ddg_url = (
            "https://html.duckduckgo.com/html/?q="
            + quote_plus(search_query)
        )

        response = requests.get(
            ddg_url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        seen = set()

        for anchor in soup.select("a.result__a[href]"):
            title = clean(anchor.get_text(" ", strip=True))
            href = anchor.get("href", "").strip()

            if href.startswith("//"):
                href = "https:" + href

            if (
                not title
                or not href.startswith(("http://", "https://"))
                or "duckduckgo.com" in urlparse(href).netloc
                or href in seen
            ):
                continue

            seen.add(href)

            parent = anchor.find_parent(
                class_=re.compile("result")
            )

            snippet_node = (
                parent.select_one(".result__snippet")
                if parent else None
            )

            results.append((
                title,
                href,
                clean(snippet_node.get_text(" ", strip=True))
                if snippet_node else "",
            ))

            if len(results) >= 10:
                break

        return results

    except Exception as error:
        print("DuckDuckGo result extraction failed:", repr(error))
        return []


def _decode_bing_href(href):
    """Resolve Bing tracking links such as /ck/a?...&u=a1<base64-url> or standard encoded URLs."""
    href = (href or "").strip()
    if href.startswith("//"):
        href = "https:" + href
    try:
        parsed = urlparse(href)
        if "bing.com" in parsed.netloc.lower() and parsed.path.startswith("/ck/a"):
            encoded = (parse_qs(parsed.query).get("u") or [""])[0]
            if encoded:
                raw = encoded[2:] if encoded.startswith("a1") else encoded
                try:
                    pad = "=" * (-len(raw) % 4)
                    decoded = base64.urlsafe_b64decode((raw + pad).encode("ascii")).decode("utf-8", errors="ignore")
                    if decoded.startswith(("http://", "https://")):
                        return decoded
                except Exception:
                    pass
                try:
                    pad = "=" * (-len(raw) % 4)
                    decoded = base64.b64decode((raw + pad).encode("ascii")).decode("utf-8", errors="ignore")
                    if decoded.startswith(("http://", "https://")):
                        return decoded
                except Exception:
                    pass
                from urllib.parse import unquote
                uq = unquote(encoded)
                if uq.startswith(("http://", "https://")):
                    return uq
        return href
    except Exception:
        return href


def bing_results(query, site_domain=None):
    """Extract external result links from Bing and resolve tracking URLs."""
    query = clean(query)
    if not query:
        return []

    search_query = f"site:{site_domain} {query}" if site_domain else query
    url = "https://www.bing.com/search?setlang=en-US&cc=US&q=" + quote_plus(search_query)

    try:
        response = requests.get(
            url,
            headers={**HEADERS, "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.bing.com/"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        results, seen = [], set()
        candidates = soup.select("li.b_algo, .b_algo, .b_tpcn, .b_ans")
        if not candidates:
            candidates = soup.select("main li, main article, ol#b_results > li")

        for item in candidates:
            heading = item.select_one("h2, h3")
            anchor = (heading.select_one("a[href]") if heading else None) or item.select_one("a[href]")
            if not anchor:
                continue
            title = clean(anchor.get_text(" ", strip=True))
            href = _decode_bing_href(anchor.get("href", ""))
            if not title or not href.startswith(("http://", "https://")):
                continue
            host = urlparse(href).netloc.lower()
            if not host or any(x in host for x in ("bing.com", "microsoft.com", "msn.com")) or href in seen:
                continue
            if site_domain:
                target = site_domain.lower().removeprefix("www.")
                result_host = host.removeprefix("www.")
                matched = (result_host == target or result_host.endswith("." + target) or target.endswith("." + result_host))
                if not matched:
                    # SLD alias matching (e.g. bbc.co.uk vs bbc.com)
                    h_sld = [p for p in result_host.split(".") if p not in ("com", "co", "uk", "org", "net", "gov", "edu", "np")]
                    t_sld = [p for p in target.split(".") if p not in ("com", "co", "uk", "org", "net", "gov", "edu", "np")]
                    if h_sld and t_sld and h_sld[0] == t_sld[0]:
                        matched = True
                if not matched:
                    continue
            snippet_node = item.select_one(".b_caption p, .b_caption, .b_snippet, .b_lineclamp2, p")
            snippet = clean(snippet_node.get_text(" ", strip=True)) if snippet_node else ""
            seen.add(href)
            results.append((title, href, snippet))
            if len(results) >= 10:
                break
        if not results:
            print(f"Bing returned no parseable external links. HTTP={response.status_code}; HTML length={len(response.text)}. Attempting Google/DuckDuckGo fallback...")
            fallback = google_results(query, site_domain=site_domain)
            if fallback:
                return fallback
        return results
    except Exception as error:
        print("Bing result extraction failed:", repr(error), "Attempting Google/DuckDuckGo fallback...")
        return google_results(query, site_domain=site_domain)


# ------------------------------------------------------------
# YOUTUBE SEARCH
# ------------------------------------------------------------

def youtube_results(query):
    """Extract YouTube video titles and URLs from the results page."""
    url = (
        "https://www.youtube.com/results?search_query="
        + quote_plus(query)
    )

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        match = re.search(
            r"var ytInitialData\s*=\s*(\{.*?\});</script>",
            response.text,
            re.DOTALL,
        )

        if not match:
            match = re.search(
                r"ytInitialData\s*=\s*(\{.*?\});",
                response.text,
                re.DOTALL,
            )

        if not match:
            return []

        data = json.loads(match.group(1))
        results = []
        seen = set()

        def walk(node):
            if isinstance(node, dict):
                video = node.get("videoRenderer")

                if isinstance(video, dict):
                    video_id = video.get("videoId", "")
                    title_data = video.get("title", {})

                    title = clean(" ".join(
                        run.get("text", "")
                        for run in title_data.get("runs", [])
                    ))

                    if (
                        video_id
                        and title
                        and video_id not in seen
                    ):
                        seen.add(video_id)

                        results.append((
                            title,
                            "https://www.youtube.com/watch?v="
                            + video_id,
                            "",
                        ))

                for value in node.values():
                    walk(value)

            elif isinstance(node, list):
                for value in node:
                    walk(value)

        walk(data)
        return results[:10]

    except Exception as error:
        print("YouTube result extraction failed:", repr(error))
        return []


# ------------------------------------------------------------
# SEARCH ROUTER
# ------------------------------------------------------------

def search_site(site, query):
    global CURRENT_RESULTS, CURRENT_QUERY, LAST_ACTION
    global CURRENT_SITE, CURRENT_URL

    site = canonical(site)
    query = clean(query)

    if not query or query.lower() in {"for", "about"}:
        return True, "Please say what you want to search for."

    # Google searches are handled by the separate search module.
    if site == "google":
        return _module_google_search(query)

    CURRENT_SITE = site
    CURRENT_QUERY = query
    CURRENT_RESULTS = []

    # YouTube search.
    if site == "youtube":
        CURRENT_RESULTS = youtube_results(query)
        url = SOCIAL_SEARCH["youtube"](query)

        # Populate search_engine.SEARCH_SESSION with YouTube results so result selection succeeds
        if hasattr(search_engine, "SEARCH_SESSION"):
            search_engine.SEARCH_SESSION["query"] = query
            search_engine.SEARCH_SESSION["session_id"] = f"yt_{int(time.time()*1000)}"
            search_engine.SEARCH_SESSION["timestamp"] = time.time()
            search_engine.SEARCH_SESSION["provider"] = "YouTube"
            search_engine.SEARCH_SESSION["results"] = [
                {
                    "number": idx,
                    "title": r[0],
                    "url": r[1],
                    "snippet": r[2] if len(r) > 2 else "",
                    "domain": "youtube.com",
                    "is_official": False,
                }
                for idx, r in enumerate(CURRENT_RESULTS, 1)
            ]
            search_engine.SEARCH_SESSION["offset"] = 0
            search_engine.CURRENT_RESULTS = CURRENT_RESULTS

        if not open_url(url, "youtube", query):
            from . import browser_dom
            return False, browser_dom.CDP_UNAVAILABLE_MESSAGE
        LAST_ACTION = "search"

        if CURRENT_RESULTS:
            return True, (
                f"Searching YouTube for {query}. "
                f"I found {len(CURRENT_RESULTS)} videos. "
                "Say play the first video or open the second video."
            )

        return True, (
            f"Searching YouTube for {query}. "
            "The results page is open. "
            "Say play the first video to try retrieving a video link."
        )

    # Facebook, Instagram, Reddit, Wikipedia, LinkedIn,
    # Google News and Spotify.
    if site in SOCIAL_SEARCH:
        url = SOCIAL_SEARCH[site](query)

        if not open_url(url, site, query):
            from . import browser_dom
            return False, browser_dom.CDP_UNAVAILABLE_MESSAGE
        LAST_ACTION = "search"

        return True, (
            f"Searching {site.title()} for {query}. "
            "The search page is open."
        )

    # Search inside a specific site or domain
    domain = SITE_DOMAINS.get(site)

    if domain:
        search_target = f"{query} {site}" if query not in {"news", ""} else f"{site} news"
        return _module_google_search(search_target)

    # Fallback to Google for an unknown search target.
    return _module_google_search(query)


# ------------------------------------------------------------
# READ THE ACTIVE BROWSER URL
# ------------------------------------------------------------

def browser_url():
    """Read the URL from the active browser address bar when possible."""
    global CURRENT_URL, CURRENT_SITE

    try:
        from . import browser_dom
        live_url = browser_dom.get_current_url()
        if live_url and live_url.startswith(("https://", "http://")):
            CURRENT_URL = live_url
            host = (
                urlparse(live_url)
                .netloc.lower()
                .replace("www.", "")
            )
            host_map = {
                "youtube.com": "youtube",
                "facebook.com": "facebook",
                "instagram.com": "instagram",
                "tiktok.com": "tiktok",
                "onlinekhabar.com": "online khabar",
                "ekantipur.com": "kantipur",
                "setopati.com": "setopati",
                "ratopati.com": "ratopati",
                "bbc.com": "bbc",
                "bbc.co.uk": "bbc",
                "news.google.com": "google news",
                "google.com": "google",
                "chatgpt.com": "chatgpt",
            }
            CURRENT_SITE = host_map.get(host, host)
            return CURRENT_URL
    except Exception:
        pass

    if not pyautogui or not pyperclip:
        return CURRENT_URL or ""

    try:
        pyautogui.hotkey("ctrl", "l")
        time.sleep(0.12)

        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.2)

        url = clean(pyperclip.paste())
        pyautogui.press("esc")

        if url.startswith(("https://", "http://")):
            CURRENT_URL = url

            host = (
                urlparse(url)
                .netloc.lower()
                .replace("www.", "")
            )

            host_map = {
                "youtube.com": "youtube",
                "facebook.com": "facebook",
                "instagram.com": "instagram",
                "onlinekhabar.com": "online khabar",
                "ekantipur.com": "kantipur",
                "setopati.com": "setopati",
                "ratopati.com": "ratopati",
                "bbc.com": "bbc",
                "bbc.co.uk": "bbc",
                "news.google.com": "google news",
                "google.com": "google",
                "chatgpt.com": "chatgpt",
                "reddit.com": "reddit",
                "linkedin.com": "linkedin",
            }

            for domain, site in host_map.items():
                if host == domain or host.endswith("." + domain):
                    CURRENT_SITE = site
                    break

        return url if url.startswith(("https://", "http://")) else ""

    except Exception as error:
        print("Address-bar read error:", repr(error))
        return ""


# ------------------------------------------------------------
# READ-ALONG HIGHLIGHTING
# ------------------------------------------------------------

_HIGHLIGHT_FIND_OPEN = False


def highlight_reading_text(text):
    """Use Chrome's built-in Find highlighting for the sentence being spoken.

    This deliberately does not inject scripts or alter page content. The Find
    bar stays open while reading so Chrome keeps the current match highlighted;
    the next sentence replaces the previous search phrase.
    """
    global _HIGHLIGHT_FIND_OPEN

    phrase = clean(str(text or "")).strip()
    if not phrase:
        return False

    if pyautogui is None or pyperclip is None:
        print("Read-along highlighting requires pyautogui and pyperclip.")
        return False

    # Chrome's Find field has a practical search-length limit. A short prefix
    # is more reliable than pasting a very long sentence.
    phrase = phrase[:240]

    try:
        # Ensure Chrome is the foreground window when pygetwindow is available.
        if pygetwindow is not None:
            try:
                windows = pygetwindow.getWindowsWithTitle("Chrome")
                if windows:
                    window = windows[0]
                    if getattr(window, "isMinimized", False):
                        window.restore()
                    window.activate()
                    time.sleep(0.15)
            except Exception as window_error:
                print("Could not activate Chrome for highlighting:", repr(window_error))

        # Ctrl+F focuses the existing Find bar or opens it the first time.
        pyautogui.hotkey("ctrl", "f")
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "a")
        pyperclip.copy(phrase)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.12)
        _HIGHLIGHT_FIND_OPEN = True
        return True
    except Exception as error:
        print("Read-along highlighting failed:", repr(error))
        return False


def clear_reading_highlight():
    """Close Chrome Find after narration finishes, if it was opened for reading."""
    global _HIGHLIGHT_FIND_OPEN
    if not _HIGHLIGHT_FIND_OPEN or pyautogui is None:
        return
    try:
        pyautogui.press("esc")
    except Exception as error:
        print("Could not clear reading highlight:", repr(error))
    finally:
        _HIGHLIGHT_FIND_OPEN = False


# ------------------------------------------------------------
# PAGE TEXT EXTRACTION
# ------------------------------------------------------------

def visible_page_text():
    """Copy visible text from the active browser page."""
    # 1. Prefer Chrome Extension Bridge direct DOM extraction
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            res = extension_bridge.BRIDGE.extract_live_page_content()
            if res.get("success") and res.get("text"):
                return clean(res.get("text"))[:25000]
    except Exception as ext_err:
        print("[BROWSER] Extension page text notice:", ext_err)

    if not pyautogui or not pyperclip:
        return ""

    try:
        pyautogui.press("esc")
        time.sleep(0.1)

        pyautogui.hotkey("ctrl", "a")
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.25)

        text = clean(pyperclip.paste())

        if (
            len(text) > 80
            and not text.startswith(("https://", "http://"))
        ):
            return text[:25000]

    except Exception as error:
        print("Page copy error:", repr(error))

    return ""


def downloaded_page_text(url):
    """Download a page and extract its main text using BeautifulSoup."""
    if not url:
        return ""

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        response.encoding = (
            response.apparent_encoding or response.encoding
        )

        soup = BeautifulSoup(response.text, "html.parser")

        for node in soup([
            "script",
            "style",
            "nav",
            "footer",
            "header",
            "noscript",
            "svg",
            "form",
            "button",
        ]):
            node.decompose()

        article = (
            soup.find("article")
            or soup.find("main")
            or soup.body
            or soup
        )

        return clean(article.get_text(" ", strip=True))[:25000]

    except Exception as error:
        print("Page download error:", repr(error))
        return ""


def current_page_text():
    url = browser_url() or CURRENT_URL

    text = visible_page_text()

    if text:
        return text

    return downloaded_page_text(url)


# ------------------------------------------------------------
# HEADLINE EXTRACTION
# ------------------------------------------------------------

# ------------------------------------------------------------
# READING MODULE DELEGATION
# ------------------------------------------------------------

def _reading_module_ready():
    """Provide current-browser callbacks to the dedicated reading module."""
    if reading is None:
        return False
    try:
        reading.configure(
            get_current_url=browser_url,
            get_visible_page_text=visible_page_text,
            get_downloaded_page_text=downloaded_page_text,
            clean_text=clean,
            format_speech_text=speech_text,
            detect_nepali=is_nepali,
        )
        return True
    except Exception as error:
        print("Reading module setup error:", repr(error))
        return False


# Extract headline candidates from the current page, prioritizing page/story headings over article metadata.
def extract_headlines(url):
    """Delegate headline extraction to browser_modules.reading.reading."""
    if not _reading_module_ready():
        return []
    return reading.extract_headlines(url)


def lines_from_page(text):
    """Compatibility wrapper; the actual implementation lives in reading.py."""
    if not _reading_module_ready():
        return []
    return reading.lines_from_page(text)


# Start a new headline request, clear prior state, extract current-page candidates, and return at most four.
def read_headlines(language="auto"):
    """Read the top four headlines in one requested language only."""
    if not _reading_module_ready():
        return "The reading module is not available. Check browser_modules\reading\reading.py."
    return reading.read_headlines(language=language)


def read_first_headline(language="auto"):
    """Read only the first headline in the requested language."""
    if not _reading_module_ready():
        return "The reading module is not available."
    return reading.read_headlines(first_only=True, language=language)


# Advance through the current request’s headline list without fetching or repeating unrelated old content.
def read_next_headline():
    if not _reading_module_ready():
        return "The reading module is not available."
    return reading.read_next_headline()


# Read the current article/page content rather than treating arbitrary paragraphs as headlines.
def read_article():
    if not _reading_module_ready():
        return "The reading module is not available."
    return reading.read_article()


def read_search_results():
    """Speak only cached search-result titles/snippets; never copy page text."""
    if not CURRENT_RESULTS:
        return speech_text(
            "I do not have search results available for the current search. "
            "Please repeat the search, then ask me to read the search results."
        )

    spoken = []
    for index, item in enumerate(CURRENT_RESULTS[:10], start=1):
        title, _url, snippet = item
        line = f"Result {index}. {title}."
        if snippet:
            line += f" {snippet}"
        spoken.append(line)

    return speech_text("Here are the search results. " + " ".join(spoken))


def read_first_result():
    """Speak only the first cached result title/snippet without opening it."""
    if not CURRENT_RESULTS:
        return speech_text(
            "I do not have a first result available. Please search first, then ask me to read the first result."
        )

    title, _url, snippet = CURRENT_RESULTS[0]
    text = f"The first result is {title}."
    if snippet:
        text += f" {snippet}"
    return speech_text(text)


def read_result_number(number=1):
    """Speak a single numbered result without navigating or selecting page text."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        number = 1

    if number < 1:
        return speech_text("Please choose a result number from 1 to 10.")

    if not CURRENT_RESULTS:
        return speech_text(
            "I do not have search results for the current search. Please search first."
        )

    if number > len(CURRENT_RESULTS):
        return speech_text(
            f"There are only {len(CURRENT_RESULTS)} available results. Please choose a number within that range."
        )

    title, url, snippet = CURRENT_RESULTS[number - 1]
    domain = urlparse(url).netloc.replace("www.", "")
    text = f"Result {number}. {title}. Website: {domain}."
    if snippet:
        text += f" {snippet}"
    return speech_text(text)


def prepare_search_query(query):
    """Convert a few common spoken search filters into search operators.

    Supported examples: 'AI as PDF', 'AI as Word document', 'AI as Excel',
    and 'AI from the last week'. Ordinary queries are returned unchanged.
    """
    query = clean(query)
    if not query:
        return query

    lower = query.lower().strip()
    file_filters = (
        (r"\s+(?:as|in)\s+(?:a\s+)?pdf(?:\s+file)?$", "filetype:pdf"),
        (r"\s+(?:as|in)\s+(?:a\s+)?(?:word|word document|docx?)$", "filetype:docx"),
        (r"\s+(?:as|in)\s+(?:an?\s+)?(?:excel|spreadsheet|xlsx?)$", "filetype:xlsx"),
        (r"\s+(?:as|in)\s+(?:a\s+)?powerpoint(?:\s+presentation)?$", "filetype:pptx"),
    )
    for pattern, operator in file_filters:
        match = re.search(pattern, lower, flags=re.IGNORECASE)
        if match:
            base = query[:match.start()].strip()
            return f'{base} {operator}'.strip()

    now = datetime.now().date()
    recent_filters = (
        (r"\s+(?:from|during)\s+(?:the\s+)?last\s+week$", 7),
        (r"\s+(?:from|during)\s+(?:the\s+)?last\s+month$", 30),
        (r"\s+(?:from|during)\s+(?:the\s+)?last\s+year$", 365),
    )
    for pattern, days in recent_filters:
        match = re.search(pattern, lower, flags=re.IGNORECASE)
        if match:
            base = query[:match.start()].strip()
            after_date = now - timedelta(days=days)
            return f'{base} after:{after_date.isoformat()}'.strip()

    return query



# Open a numbered result from the current search session.
def open_first_result(number=1):
    global CURRENT_RESULTS, LAST_ACTION, CURRENT_QUERY, CURRENT_SITE

    try:
        number = int(number)
    except (TypeError, ValueError):
        number = 1

    # Wire search_engine callback
    if hasattr(search_engine, "set_open_url_callback"):
        search_engine.set_open_url_callback(open_url)

    # 0. Check whether active context is YouTube
    is_yt = CURRENT_SITE == "youtube"
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            curr_url = extension_bridge.BRIDGE.get_current_url().lower()
            if "youtube.com" in curr_url or "youtu.be" in curr_url:
                is_yt = True
    except Exception:
        pass

    if is_yt:
        session = getattr(search_engine, "get_latest_search_session", lambda: {})()
        if session.get("results") and session.get("provider") == "YouTube":
            ok, msg = search_engine.open_result(number)
            if ok:
                LAST_ACTION = "open_result"
            return True, msg

        if CURRENT_RESULTS:
            if number < 1 or number > len(CURRENT_RESULTS):
                return True, f"I found only {len(CURRENT_RESULTS)} YouTube videos. Please choose a result from 1 to {len(CURRENT_RESULTS)}."
            item = CURRENT_RESULTS[number - 1]
            title, url, snippet = item[0], item[1], (item[2] if len(item) > 2 else "")
            if open_url(url, "youtube", CURRENT_QUERY):
                LAST_ACTION = "open_result"
                ordinal_names = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
                ord_word = ordinal_names.get(number, str(number))
                clean_title = re.sub(r"\s*[-–|].*$", "", title).strip() or title
                return True, f"Opening the {ord_word} video, {clean_title}."

        # Attempt live extraction from active YouTube tab
        try:
            from . import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                live = extension_bridge.BRIDGE.extract_live_search_results(CURRENT_QUERY or "video", engine="youtube", timeout=5.0)
                if live.get("success") and live.get("results"):
                    results = live.get("results")
                    CURRENT_RESULTS = [(r.get("title", ""), r.get("url", ""), r.get("snippet", "")) for r in results]
                    if number <= len(results):
                        target_url = results[number - 1]["url"]
                        target_title = results[number - 1]["title"]
                        if open_url(target_url, "youtube", CURRENT_QUERY):
                            LAST_ACTION = "open_result"
                            ordinal_names = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
                            ord_word = ordinal_names.get(number, str(number))
                            clean_title = re.sub(r"\s*[-–|].*$", "", target_title).strip() or target_title
                            return True, f"Opening the {ord_word} video, {clean_title}."
        except Exception as e:
            print("[YOUTUBE RESULT] Live extraction notice:", e)

        return True, "There are no active YouTube search results to select from. Please search YouTube first."

    # 1. Prefer the active search_engine session
    if hasattr(search_engine, "open_result"):
        session = getattr(search_engine, "get_latest_search_session", lambda: {})()
        if session.get("results"):
            ok, msg = search_engine.open_result(number)
            if ok:
                LAST_ACTION = "open_result"
            return True, msg

    # 2. Fallback to CURRENT_RESULTS
    if not CURRENT_RESULTS and CURRENT_QUERY:
        domain = SITE_DOMAINS.get(canonical(CURRENT_SITE))
        CURRENT_RESULTS = bing_results(CURRENT_QUERY, domain)
        if not CURRENT_RESULTS:
            CURRENT_RESULTS = google_results(CURRENT_QUERY, domain)

    if not CURRENT_RESULTS:
        return True, (
            "There are no active search results to select from. "
            "Please search for something first."
        )

    if number < 1 or number > len(CURRENT_RESULTS):
        query_suffix = f" for {CURRENT_QUERY}" if CURRENT_QUERY else ""
        return True, (
            f"I found only {len(CURRENT_RESULTS)} results{query_suffix}. "
            f"Please choose a result from 1 to {len(CURRENT_RESULTS)}."
        )

    index = number - 1
    title, url, snippet = CURRENT_RESULTS[index]

    target_site = (
        "youtube"
        if "youtube.com/watch" in url
        else urlparse(url).netloc.replace("www.", "")
    )

    if not open_url(url, target_site, CURRENT_QUERY):
        from . import browser_dom
        if not browser_dom.is_cdp_available():
            return False, browser_dom.CDP_UNAVAILABLE_MESSAGE
        return False, f"I found {title}, but could not open it."

    LAST_ACTION = "open_result"

    clean_title = re.sub(r"\s*[-–|].*$", "", title).strip() or title
    try:
        from .intent_engine import GLOBAL_CONTEXT
        GLOBAL_CONTEXT.set_selected_result(number=number, title=clean_title, url=url)
    except Exception:
        pass
    ordinal_names = {
        1: "first",
        2: "second",
        3: "third",
        4: "fourth",
        5: "fifth",
    }
    ordinal = ordinal_names.get(number, str(number))

    return True, f"Opening the {ordinal} result, {clean_title}."


# ------------------------------------------------------------
# CHATGPT PROMPT TYPING
# ------------------------------------------------------------

def type_into_chatgpt(prompt):
    """Open ChatGPT and type a prompt without automatically submitting it."""
    prompt = clean(prompt)

    if not prompt:
        return True, "Please say the prompt you want me to type."

    open_url("https://chatgpt.com/", "chatgpt", prompt)
    time.sleep(3)

    if pyautogui is None or pyperclip is None:
        return True, (
            "ChatGPT is open, but automatic typing needs "
            "pyautogui and pyperclip installed."
        )

    try:
        pyperclip.copy(prompt)

        # Focus the current page's prompt area if possible.
        # Clicking coordinates varies by screen size, so use
        # keyboard navigation only as a best-effort action.
        pyautogui.hotkey("ctrl", "v")

        return True, (
            "I typed your prompt into ChatGPT. "
            "Review it, then send it when ready."
        )

    except Exception as error:
        return True, (
            f"ChatGPT is open, but I could not type the prompt: {error}"
        )


# ------------------------------------------------------------
# COMMAND HANDLER
# ------------------------------------------------------------

# Route recognized voice commands to the relevant browser, search, or reading module.
def handle_browser_command(command):
    """
    Main entry point used by VA Assist.

    Returns:
        (handled: bool, response: str)

    Keep this function name and return format compatible with
    the existing voice-assistant command handler.
    """
    global CURRENT_QUERY, CURRENT_RESULTS, LAST_ACTION

    text = norm(command)

    if not text:
        return False, ""

    # --------------------------------------------------------
    # SOCIAL MEDIA COMMANDS
    # --------------------------------------------------------
    # Route supported social-media commands before the general search router,
    # so commands such as "search John Smith on Facebook" stay on Facebook.
    # Unrecognized commands continue through the existing browser handlers.
    # A plain "open Facebook/Instagram/..." is browser navigation via the Chrome Extension Bridge.
    simple_site_open = bool(re.fullmatch(
        r"(?:please\s+)?(?:open|go to|visit|launch)\s+(?:the\s+)?"
        r"(?:facebook|instagram|tiktok|youtube|whatsapp|linkedin|reddit|pinterest|snapchat|x|twitter)",
        text,
    ))

    if social_media is not None and not simple_site_open:
        try:
            social_handler = getattr(
                social_media,
                "handle_social_media_command",
                None,
            )

            if callable(social_handler):
                handled, response = social_handler(
                    command,
                    current_site=CURRENT_SITE,
                )

                if handled:
                    return True, response

        except Exception as error:
            print("Social media command error:", repr(error))
            return True, (
                "I could not complete that social media command. "
                "Please try again."
            )

    # Explicit browser choice controls all subsequent navigation/searches.
    if text in {"open chrome", "launch chrome", "start chrome", "use chrome", "switch to chrome"}:
        select_browser("chrome")
        if open_url("https://www.google.com/", "google", query=""):
            return True, "Chrome is selected. I opened Google in Chrome. All subsequent searches will use Chrome."
        return True, "Chrome is selected, but I could not open it. Please check the Chrome installation."

    if text in {"open edge", "launch edge", "start edge", "use edge", "switch to edge", "open microsoft edge", "launch microsoft edge"}:
        select_browser("edge")
        if open_url("https://www.google.com/", "google", query=""):
            return True, "Edge is selected. I opened Google in Edge. All subsequent searches will use Edge."
        return True, "Edge is selected, but I could not open it. Please check the Edge installation."

    # --------------------------------------------------------
    # Clear cached search results
    # --------------------------------------------------------

    if text in {"clear search results", "clear the search results", "forget search results"}:
        CURRENT_RESULTS = []
        CURRENT_QUERY = ""
        try:
            clear_function = getattr(search_engine, "clear_results", None)
            if callable(clear_function):
                clear_function()
        except Exception as error:
            print("Could not clear Universal Search cache:", repr(error))
        LAST_ACTION = ""
        return True, "The saved search results have been cleared. Please search again before opening a result."

    # --------------------------------------------------------
    # Read one search result (speak only; do not navigate)
    # --------------------------------------------------------

    if text in {
        "read first result", "read the first result", "read first search result",
        "read the first search result", "read result one", "read result number one",
        "read first", "read the first",
    }:
        return True, read_first_result()

    # --------------------------------------------------------
    # Read a specific numbered result, e.g. "read result 3"
    # --------------------------------------------------------

    read_match = re.fullmatch(
        r"read\s+(?:the\s+)?(?:(?:search\s+)?result\s+)?"
        r"(first|1|second|2|third|3|fourth|4|fifth|5|sixth|6|"
        r"seventh|7|eighth|8|ninth|9|tenth|10)"
        r"(?:\s+(?:result|search\s+result))?",
        text,
    )
    if read_match:
        result_numbers = {
            "first": 1, "1": 1, "second": 2, "2": 2,
            "third": 3, "3": 3, "fourth": 4, "4": 4,
            "fifth": 5, "5": 5, "sixth": 6, "6": 6,
            "seventh": 7, "7": 7, "eighth": 8, "8": 8,
            "ninth": 9, "9": 9, "tenth": 10, "10": 10,
        }
        return True, read_result_number(result_numbers[read_match.group(1)])

    # --------------------------------------------------------
    # Read search results (result list only; never Ctrl+A page text)
    # --------------------------------------------------------

    if any(phrase in text for phrase in (
        "read search results",
        "read the search results",
        "read the search result",
        "read search result",
        "read the result",
        "read the results",
        "read results",
        "result read",
        "read result",
        "results read",
    )):
        return True, read_search_results()

    # --------------------------------------------------------
    # Read the next headline
    # --------------------------------------------------------

    if text in {
        "read next headline",
        "read the next headline",
        "next headline",
        "next headlines",
        "read next",
    }:
        return True, read_next_headline()

    # --------------------------------------------------------
    # Headline language selection
    # --------------------------------------------------------

    # Explicit language wins. A generic headline command uses AUTO so the
    # reading module selects the dominant language of the CURRENT webpage,
    # not the language used to speak the command.
    if "nepali" in text or "नेपाली" in text:
        headline_language = "nepali"
    elif "english" in text or "अंग्रेजी" in text or "अङ्ग्रेजी" in text:
        headline_language = "english"
    else:
        headline_language = "auto"

    # --------------------------------------------------------
    # Explicit request for only the first headline
    # --------------------------------------------------------

    if text in {
        "read first headline",
        "read the first headline",
        "read headline number one",
        "read the first news headline",
        "पहिलो शीर्षक पढ",
        "पहिलो हेडलाइन पढ",
    }:
        return True, read_first_headline(language=headline_language)

    # --------------------------------------------------------
    # Read the top four headlines (50+ command aliases)
    # --------------------------------------------------------

    if is_headline_read_command(text) or (
        is_nepali(command)
        and any(word in command for word in ("शीर्षक", "हेडलाइन", "समाचार"))
        and any(word in command for word in ("पढ", "सुनाउ", "सुनाउनु", "सुनाइदेऊ"))
    ):
        return True, read_headlines(language=headline_language)

    # --------------------------------------------------------
    # Read page/article text
    # --------------------------------------------------------

    if any(phrase in text for phrase in (
        "read this page",
        "read the page",
        "read this",
        "read the article",
        "read article",
        "read the text",
        "read everything",
        "read all text",
        "read it",
    )):
        if LAST_ACTION == "search":
            return True, read_search_results()
        return True, read_article()

    # --------------------------------------------------------
    # Open or play the first result
    # --------------------------------------------------------

    if text in {
        "first result",
        "click on the first",
        "click the first",
        "click on first",
        "click first",
        "click on the first result",
        "click the first result",
        "select the first result",
        "open first result",
        "open the first result",
        "open the first search result",
        "open first search result",
        "open first article",
        "open the first article",
        "open first video",
        "play first video",
        "play the first video",
        "play the first song",
        "play the song",
        "play the video",
        "open the first video",
    }:
        return open_first_result(1)

    # Speech recognition may omit "result" or insert "on".
    if re.fullmatch(r"(?:click|open|select|choose)\s+(?:on\s+)?(?:the\s+)?first", text):
        return open_first_result(1)

    # --------------------------------------------------------
    # Open a numbered result, including "open result 3" / "click link 3"
    # --------------------------------------------------------

    numeric_result_match = re.fullmatch(
        r"(?:open|click|play|select|choose)\s+(?:(?:the\s+)?(?:search\s+)?(?:result|link|video|song|article)\s+)?"
        r"(1|2|3|4|5|6|7|8|9|10)",
        text,
    )
    if numeric_result_match:
        return open_first_result(int(numeric_result_match.group(1)))

    match = re.fullmatch(
        r"(?:open|click|play|select|choose)\s+(?:the\s+)?"
        r"(second|2|third|3|fourth|4|fifth|5|sixth|6|"
        r"seventh|7|eighth|8|ninth|9|tenth|10)"
        r"(?:\s+(?:result|video|song|link|article))?",
        text,
    )

    if match:
        numbers = {
            "second": 2,
            "2": 2,
            "third": 3,
            "3": 3,
            "fourth": 4,
            "4": 4,
            "fifth": 5,
            "5": 5,
            "sixth": 6,
            "6": 6,
            "seventh": 7,
            "7": 7,
            "eighth": 8,
            "8": 8,
            "ninth": 9,
            "9": 9,
            "tenth": 10,
            "10": 10,
        }

        return open_first_result(numbers[match.group(1)])

    # --------------------------------------------------------
    # ChatGPT prompt typing
    # --------------------------------------------------------

    match = re.match(
        r"^(?:open\s+chatgpt\s+and\s+)?"
        r"(?:write|type|enter|ask chatgpt)\s+(.+)$",
        text,
    )

    if match:
        return type_into_chatgpt(match.group(1))

    # --------------------------------------------------------
    # Combined command:
    # "open YouTube and search Nepali songs"
    # --------------------------------------------------------

    match = re.match(
        r"^(?:please\s+)?(?:open|go to|visit|launch)\s+(.+?)"
        r"\s+(?:and\s+)?search\s+(?:for\s+)?(.+)$",
        text,
    )

    if match:
        target = match.group(1).strip()
        query = match.group(2).strip()

        return search_site(
            find_site(target) or "google",
            query
        )

    # --------------------------------------------------------
    # Explicit site search:
    # "search YouTube for Nepali songs"
    # "search Facebook for Bibek Gupta"
    # --------------------------------------------------------

    match = re.match(
        r"^search\s+(.+?)\s+(?:for|about)\s+(.+)$",
        text,
    )

    if match:
        target = match.group(1).strip()
        query = match.group(2).strip()
        site = find_site(target)

        if site:
            return search_site(site, query)

        # If no supported platform was identified, search Google.
        return search_site("google", text[7:].strip())

    # --------------------------------------------------------
    # Site-first search:
    # "YouTube search Nepali songs"
    # --------------------------------------------------------

    match = re.match(
        r"^(youtube|facebook|instagram|reddit|wikipedia|linkedin|"
        r"spotify|google news)\s+search\s+(.+)$",
        text,
    )

    if match:
        return search_site(
            canonical(match.group(1)),
            match.group(2),
        )

    # --------------------------------------------------------
    # Flexible generic search:
    # Handles ASR variants such as "PCPS college search for PCPS college".
    # Explicit site-search patterns above take priority; this fallback uses Google.
    # --------------------------------------------------------

    flexible_search_match = re.search(r"\bsearch(?:\s+for)?\s+(.+)$", text)
    if flexible_search_match:
        query = prepare_search_query(flexible_search_match.group(1).strip())
        if query:
            return search_site("google", query)

    # --------------------------------------------------------
    # Generic search:
    # "search for artificial intelligence"
    # "find Nepal news"
    #
    # If a social/search website is currently selected, keep
    # using that platform. Otherwise use Google.
    # --------------------------------------------------------

    match = re.match(
        r"^(?:please\s+)?(?:search(?:\s+for)?|look up|find)\s+(.+)$",
        text,
    )

    if match:
        query = match.group(1).strip()
        query = prepare_search_query(query)

        if query in {"", "for", "about"}:
            return True, "Please say what you want to search for."

        site = canonical(CURRENT_SITE)

        if site in SOCIAL_SEARCH:
            # "Search YouTube" without a topic means open YouTube.
            if (
                find_site(query) == site
                and norm(query) in {
                    site,
                    site + " website",
                    "online khabar",
                    "onlinekhabar",
                    "youtube",
                    "facebook",
                    "google news",
                }
            ):
                return open_site(site)

            return search_site(site, query)

        return search_site("google", query)

    # --------------------------------------------------------
    # Open a named website before interpreting "website + topic" searches.
    # This prevents "open Online Khabar" from becoming a search for "open".
    # --------------------------------------------------------

    open_match = re.match(
        r"^(?:please\s+)?(?:open|go to|visit|launch)\s+(.+)$",
        text,
    )
    if open_match:
        requested_target = re.sub(
            r"\b(website|web site|site|page)$", "", open_match.group(1).strip()
        ).strip()
        requested_site = find_site(requested_target)
        if requested_site:
            return open_site(requested_site)

    # --------------------------------------------------------
    # Website plus topic:
    # "Online Khabar Nepal politics"
    # "BBC climate news"
    # --------------------------------------------------------

    site = find_site(text)

    if site:
        if text == "kantipur news":
            return search_site("kantipur", "news")

        site_only = {
            "online khabar",
            "onlinekhabar",
            "online cover",
            "youtube",
            "you tube",
            "bbc",
            "bbc news",
            "kantipur",
            "ekantipur",
            "e kantipur",
            "google news",
            "facebook",
            "instagram",
            "chatgpt",
            "chat gpt",
        }

        if text in site_only:
            return open_site(site)

        # Remove the website name and treat the remaining words
        # as the search topic.
        for site_name in sorted(SITES, key=len, reverse=True):
            pattern = r"(?<!\w)" + re.escape(site_name) + r"(?!\w)"

            if re.search(pattern, text):
                query = re.sub(
                    pattern,
                    " ",
                    text,
                    count=1,
                ).strip()

                if query:
                    return search_site(site, query)

        return open_site(site)

    # --------------------------------------------------------
    # Open a website, browser, or direct domain
    # --------------------------------------------------------

    match = re.match(
        r"^(?:please\s+)?(?:open|go to|visit|launch)\s+(.+)$",
        text,
    )

    if match:
        target = re.sub(
            r"\b(website|web site|site|page)$",
            "",
            match.group(1).strip(),
        ).strip()

        if target in {
            "browser",
            "chrome",
            "web browser",
            "my browser",
            "google chrome",
        }:
            return open_site("google")

        if target in {
            "first result",
            "the first result",
            "first article",
        }:
            return open_first_result(1)

        site = find_site(target)

        if site:
            return open_site(site)

        return open_target(target)

    # --------------------------------------------------------
    # No browser command matched
    # --------------------------------------------------------
    # If the user is already on a social platform and gave a social-action
    # command that no module recognized, provide the requested fallback.
    if canonical(CURRENT_SITE) in {
        "facebook", "instagram", "tiktok", "x", "youtube",
        "linkedin", "snapchat", "pinterest", "reddit",
    } and any(
        word in text.split()
        for word in ("reel", "reels", "video", "videos", "short", "shorts",
                     "message", "messages", "inbox", "dm", "like", "follow",
                     "save", "share", "comment", "post")
    ):
        return True, "I was not trained for this. Try another command."

    return False, ""
