"""
Context-Aware Intent Engine for VA Assist
Translates natural-language commands (English, Nepali, mixed) into structured intents and actions.
Maintains state for the shared Chrome session, active applications, search results, and pending confirmations.
"""

from __future__ import annotations

import difflib
import re
import time
from typing import Dict, Any, Optional, Tuple, List

from .command_library import ALL_FEATURE_VARIATIONS
from .conversation_context import CONVERSATION_CONTEXT
from .audio_interruption import is_interruption_command


def detect_negation(command: str) -> Optional[str]:
    """Detect if command is a negation/prohibition and extract the negated action."""
    clean = (command or "").strip().lower()

    # English negation patterns
    m_eng = re.match(
        r"^(?:please\s+)?(?:i\s+do\s*n['’]?t\s+want\s+(?:you\s+)?to|do\s*n['’]?t|do\s+not|never|please\s+do\s*n['’]?t|i\s+don['’]?t\s+want)\s+(.+)$",
        clean,
        re.I,
    )
    if m_eng:
        action = m_eng.group(1).strip()
        action = re.sub(r"^to\s+", "", action)
        return action

    # Nepali negation patterns
    m_nep = re.search(
        r"(?:मलाई\s+)?(.+?)\s*(?:खोल्नु\s+छैन|खोल्न\s+मन\s+छैन|बजाउनु\s+छैन|नबजाउनुहोस्|नबजाउ|नखोल|नखोज|नपढ|नहेर|गर्दिन|गर्दिनँ|नगर्नुहोस्)",
        clean,
    )
    if m_nep:
        action = m_nep.group(1).strip()
        return action

    return None


def extract_org_query(command: str) -> Optional[Dict[str, Any]]:
    """Identify queries relating to educational, medical, or corporate organizations."""
    cmd = command.strip().lower()

    # Never intercept Gmail / Email workflows, app launches, or media controls
    if any(k in cmd for k in ("compose", "draft", "send", "inbox", "gmail", "subject", "body is", "recipient", "mail to", "email to", "send to")):
        return None

    KNOWN_ORGS = ("pcps", "kathmandu university", "tribhuvan university", "pulchowk", "islington", "apex", "nepal police hospital", "police hospital")
    INSTITUTION_TERMS = ("college", "university", "campus", "hospital", "institute", "school", "academy", "कलेज", "विश्वविद्यालय", "अस्पताल", "क्याम्पस")

    has_explicit_org = any(k in cmd for k in KNOWN_ORGS) or any(k in cmd for k in INSTITUTION_TERMS)
    has_active_org = bool(CONVERSATION_CONTEXT.current_organization)

    # If there is neither an explicit organization nor an active context organization, this is not an org query
    if not (has_explicit_org or has_active_org):
        return None

    active_name = CONVERSATION_CONTEXT.current_organization or ""

    # 1. Contact / Phone / Email
    m_contact = re.search(
        r"\b(?:contact(?:\s+details)?|phone(?:\s+number)?|email(?:\s+address)?|telephone|सम्पर्क(?:\s+नम्बर)?|फोन\s+नम्बर|इमेल)\b",
        cmd,
    )
    if m_contact:
        org = re.sub(
            r"\b(?:find|what\s+is|get|check|tell\s+me|show|the|its|of|for|को|सम्पर्क|फोन|नम्बर|इमेल|details|phone|contact|number|email)\b",
            "",
            cmd,
        ).strip()
        final_org = org or active_name
        if final_org:
            return {"intent": "org_contact", "module": "website_info", "org": final_org, "confidence": 0.98}

    # 2. Location / Address
    m_loc = re.search(
        r"\b(?:where\s+is|location(?:\s+of)?|address(?:\s+of)?|located|कहाँ\s+छ|ठेगाना)\b",
        cmd,
    )
    if m_loc:
        org = re.sub(
            r"\b(?:find|tell\s+me|where\s+is|what\s+is\s+the|location|address|located|of|at|its|कहाँ|छ|ठेगाना|को)\b",
            "",
            cmd,
        ).strip()
        final_org = org or active_name
        if final_org:
            return {"intent": "org_location", "module": "website_info", "org": final_org, "confidence": 0.98}

    # 3. Courses / Programs / Degrees
    m_courses = re.search(
        r"\b(?:courses?|programs?|degrees?|degrees\s+offered|what\s+does\s+.+?\s+offer|पढाइ|कोर्ष)\b",
        cmd,
    )
    if m_courses:
        org = re.sub(
            r"\b(?:find|check|tell\s+me|what|courses?|programs?|degrees?|does|offer|available|at|in|of|its|पढाइ|कोर्ष|को)\b",
            "",
            cmd,
        ).strip()
        final_org = org or active_name
        if final_org:
            return {"intent": "org_courses", "module": "website_info", "org": final_org, "confidence": 0.98}

    # 4. Official Website
    m_web = re.search(
        r"\b(?:official\s+website|website\s+of|वेबसाइट)\b",
        cmd,
    )
    if m_web:
        org = re.sub(
            r"\b(?:find|search(?:\s+for)?|open|what\s+is\s+the|the|official|website|of|for|its|वेबसाइट|को)\b",
            "",
            cmd,
        ).strip()
        final_org = org or active_name
        if final_org:
            return {"intent": "org_website", "module": "website_info", "org": final_org, "confidence": 0.98}

    # 5. Search Organization / College / Hospital
    # Only intercept explicit organization-info / detail queries (e.g. "tell me about PCPS College",
    # "information about Kathmandu University"), NOT generic web searches like "Search for PCPS College".
    if has_explicit_org:
        is_explicit_org_info = (
            any(w in cmd for w in ("tell me about", "information about", "details about", "college details", "hospital details", "organization details", "बारेमा", "बारे"))
            or cmd.startswith("about ")
        )
        if is_explicit_org_info:
            org = re.sub(
                r"^(?:please\s+)?(?:tell\s+me\s+about|information\s+about|details\s+about|about)\s+",
                "",
                cmd,
            ).strip()
            org = re.sub(r"\s*(?:खोज्नुहोस्|को\s+बारेमा|बारेमा\s+बताउनुहोस्|details)$", "", org).strip()
            return {"intent": "org_search", "module": "website_info", "org": org or cmd, "confidence": 0.98}

    return None


class ContextManager:
    """Tracks the active session context across platforms, applications, and workflows."""

    def __init__(self):
        self.active_platform: str = "web"     # web | youtube | facebook | instagram | tiktok | word | excel | gmail
        self.last_search_query: str = ""
        self.last_search_results: List[Dict[str, Any]] = []
        self.selected_result_number: Optional[int] = None
        self.selected_result_title: str = ""
        self.selected_result_url: str = ""
        self.active_tab_id: Optional[int] = None
        self.active_page_url: str = ""
        self.active_page_title: str = ""
        self.last_headline_url: str = ""
        self.last_headlines: List[Dict[str, Any]] = []
        self.last_spoken_response: str = ""
        self.pending_confirmation: Optional[Dict[str, Any]] = None
        self.pending_clarification: Optional[Dict[str, Any]] = None
        self.workflow_state: Optional[Dict[str, Any]] = None

    def set_active_platform(self, platform: str):
        self.active_platform = platform.lower().strip()

    def set_search_results(self, query: str, results: List[Dict[str, Any]]):
        self.last_search_query = query
        self.last_search_results = results

    def set_selected_result(self, number: int, title: str = "", url: str = ""):
        self.selected_result_number = number
        self.selected_result_title = title
        if url:
            self.selected_result_url = url
            self.active_page_url = url
        if title:
            self.active_page_title = title

    def set_active_page(self, url: str, title: str = "", tab_id: Optional[int] = None):
        self.active_page_url = url
        if title:
            self.active_page_title = title
        if tab_id is not None:
            self.active_tab_id = tab_id

    def set_headlines(self, headlines: List[Dict[str, Any]], url: str = ""):
        self.last_headlines = headlines
        if url:
            self.last_headline_url = url

    def get_headline(self, index: int) -> Optional[Dict[str, Any]]:
        """1-based headline lookup."""
        if not self.last_headlines:
            return None
        if 1 <= index <= len(self.last_headlines):
            return self.last_headlines[index - 1]
        return None

    def set_pending_confirmation(self, action: str, data: Any, prompt: str):
        self.pending_confirmation = {
            "action": action,
            "data": data,
            "prompt": prompt,
        }

    def clear_confirmation(self):
        self.pending_confirmation = None

    def set_pending_clarification(self, clarification_type: str, data: Any = None):
        self.pending_clarification = {
            "type": clarification_type,
            "data": data,
            "timestamp": time.time(),
        }

    def clear_pending_clarification(self):
        self.pending_clarification = None


GLOBAL_CONTEXT = ContextManager()


def normalize_text(text: str) -> str:
    """Normalize whitespace and punctuation while preserving Devanagari and Latin characters."""
    t = str(text or "").lower().strip()
    t = re.sub(r"[\s\t\n]+", " ", t)
    t = re.sub(r"^[.,!?:;'\"]+|[.,!?:;'\"]+$", "", t)
    return t


def is_confirmation_phrase(text: str) -> Optional[bool]:
    """Check if command is an explicit confirmation (yes/send/confirm) or rejection (no/cancel)."""
    t = normalize_text(text)
    yes_patterns = {
        "yes", "yeah", "yep", "sure", "proceed", "confirm", "send", "send it", "send now",
        "post", "post it", "submit", "upload", "go ahead", "do it", "हो", "पठाउ", "कन्फर्म",
        "हुन्छ", "अगाडि बढ", "पोस्ट गर", "अपलोड गर",
    }
    no_patterns = {
        "no", "nope", "cancel", "stop", "abort", "don't send", "do not send", "discard",
        "never mind", "forget it", "होइन", "रद्द गर", "नपठाउ", "बन्द गर", "पर्दैन",
    }
    if t in yes_patterns:
        return True
    if t in no_patterns:
        return False
    return None


class IntentEngine:
    """Recognizes intent from natural language commands and context."""

    def __init__(self, context: ContextManager = GLOBAL_CONTEXT):
        self.context = context

    def classify_intent(self, raw_command: str) -> Dict[str, Any]:
        """Classify command into intent, target module, and extracted parameters."""
        command = normalize_text(raw_command)
        if not command:
            return {"intent": "empty", "confidence": 1.0, "params": {}}

        # Negation detection (Commands instructing the assistant NOT to execute an action)
        negated_action = detect_negation(command)
        if negated_action:
            return {
                "intent": "negated_command",
                "module": "system",
                "negated_action": negated_action,
                "confidence": 1.0,
            }

        # Resolve contextual references & pronouns (e.g., "its phone number", "where is it located")
        resolved_cmd, was_modified = CONVERSATION_CONTEXT.resolve_contextual_references(command)
        if was_modified:
            command = resolved_cmd

        # 0. Pending Clarification handling (e.g. news site selection for headlines)
        if self.context.pending_clarification is not None:
            clar_type = self.context.pending_clarification.get("type")
            if clar_type == "news_site":
                news_map = {
                    "bbc news": ("bbc news", "https://www.bbc.com/news"),
                    "bbc": ("bbc news", "https://www.bbc.com/news"),
                    "online khabar": ("online khabar", "https://www.onlinekhabar.com"),
                    "onlinekhabar": ("online khabar", "https://www.onlinekhabar.com"),
                    "kantipur": ("kantipur", "https://ekantipur.com"),
                    "ekantipur": ("kantipur", "https://ekantipur.com"),
                    "setopati": ("setopati", "https://www.setopati.com"),
                    "ratopati": ("ratopati", "https://www.ratopati.com"),
                    "the himalayan times": ("the himalayan times", "https://thehimalayantimes.com"),
                    "himalayan times": ("the himalayan times", "https://thehimalayantimes.com"),
                    "cnn": ("cnn", "https://www.cnn.com"),
                    "reuters": ("reuters", "https://www.reuters.com"),
                    "the guardian": ("the guardian", "https://www.theguardian.com"),
                    "guardian": ("the guardian", "https://www.theguardian.com"),
                }
                for key, (canonical_name, news_url) in news_map.items():
                    if key in command:
                        return {
                            "intent": "answer_news_site_clarification",
                            "module": "reading",
                            "site_name": canonical_name,
                            "url": news_url,
                            "confidence": 1.0,
                        }

        # 1. Check pending confirmation first
        if self.context.pending_confirmation is not None:
            confirm = is_confirmation_phrase(command)
            if confirm is not None:
                pending = self.context.pending_confirmation
                return {
                    "intent": "confirm_action",
                    "module": "confirmation",
                    "confirmed": confirm,
                    "pending": pending,
                    "confidence": 1.0,
                }

        # 2. Wake Greeting – "hey maya", "hi maya", "hello maya", "maya", etc.
        wake_phrases = {
            "hey maya", "hi maya", "hello maya", "maya", "hey va assist",
            "hello va assist", "hi va assist", "hey assistant", "namaste maya",
            "हे माया", "नमस्ते माया", "माया",
        }
        if command in wake_phrases or command.startswith("hey maya") or command.startswith("hi maya"):
            return {"intent": "wake_greeting", "module": "system", "confidence": 1.0}

        # 2a. Explicit Application Shutdown (Unambiguous commands explicitly directed at closing VA Assist application)
        SHUTDOWN_EXPLICIT_PHRASES = {
            "shut down va assist", "shutdown va assist",
            "exit the application", "exit application",
            "close va assist completely", "close va assist",
            "stop the va assist application", "stop va assist application", "stop va assist",
            "quit va assist", "quit the application", "quit application",
            "shut down the application", "shutdown the application",
            "close the application", "close the application completely",
            "भीए असिस्ट बन्द गर्नुहोस्", "एप्लिकेसन बन्द गर्नुहोस्",
        }
        m_shutdown = re.match(
            r"^(?:please\s+)?(?:shut\s*down|exit|close|stop|quit)\s+(?:the\s+)?(?:va\s*assist(?:\s+application)?|application)(?:\s+completely)?$",
            command,
            re.I
        )
        if command in SHUTDOWN_EXPLICIT_PHRASES or m_shutdown:
            return {"intent": "application_shutdown", "module": "system", "confidence": 1.0}

        # 2b. Conversational Farewell (Conversational phrases must NEVER shut down, sleep, or interrupt work)
        FAREWELL_PATTERNS = {
            "goodbye", "good bye", "good-bye",
            "bye", "bye bye", "bye-bye", "byebye",
            "okay goodbye", "okay, goodbye", "ok goodbye", "ok, goodbye", "alright goodbye", "alright, goodbye",
            "see you", "see you later", "see ya", "see you soon",
            "take care",
            "have a good day", "have a great day", "have a nice day", "have a good night",
            "talk to you later", "catch you later",
            "बिदा पाउँ", "फेरि भेटौँला", "शुभ दिन", "टाटा", "बाई", "बाई बाई"
        }
        m_farewell = re.match(
            r"^(?:okay\s*,?\s*|ok\s*,?\s*|alright\s*,?\s*)?(?:good\s*bye|bye(?:\s+bye)?|see\s+you(?:\s+later|\s+soon)?|see\s+ya|take\s+care|talk\s+to\s+you\s+later|catch\s+you\s+later|have\s+a\s+(?:good|great|nice)\s+(?:day|night|evening))\b",
            command,
            re.I
        )
        if command in FAREWELL_PATTERNS or m_farewell:
            return {"intent": "conversational_farewell", "module": "system", "confidence": 1.0}

        # 2c. Close Browser Tab (Explicitly closes only the active browser tab via extension bridge)
        TAB_CLOSE_PHRASES = {
            "close this tab", "close the tab", "close tab", "close current tab",
            "close the current tab", "shut this tab", "shut the tab", "shut tab",
            "exit tab", "exit this tab", "exit current tab",
            "यो ट्याब बन्द गर्नुहोस्", "ट्याब बन्द गर", "यो ट्याब बन्द गरिदेउ", "ट्याब बन्द गरिदिनुहोस्"
        }
        m_close_tab = re.match(
            r"^(?:please\s+)?(?:close|shut|exit)\s+(?:this\s+|the\s+|the\s+current\s+|current\s+)?tab$",
            command,
            re.I
        )
        if command in TAB_CLOSE_PHRASES or m_close_tab:
            return {"intent": "close_browser_tab", "module": "browser", "confidence": 1.0}

        # 2c-bis. Global Close & Task Cancellation (Works across all platforms, apps & workflows)
        if command in {
            "stop what you're doing", "stop what you are doing",
            "cancel this task", "cancel the task", "cancel current task",
            "cancel active task", "abort task",
        }:
            return {"intent": "global_close", "module": "system", "target": "active_task", "confidence": 1.0}

        if command in {"close it", "close this"}:
            return {"intent": "global_close", "module": "system", "target": "contextual", "confidence": 0.99}

        if command in {
            "exit word mode", "leave word mode", "stop working in word",
            "i don't want to work in word anymore", "i dont want to work in word anymore",
        }:
            return {"intent": "word_exit_mode", "module": "word", "confidence": 0.99}

        if command in {
            "exit notepad mode", "leave notepad mode", "stop working in notepad",
            "finish notepad", "back to normal assistant",
            "i'm done", "im done", "no more", "that's all", "thats all",
            "i don't want to continue", "i dont want to continue", "let's do something else",
        } and (getattr(self.context, "active_platform", "") or "").lower() == "notepad":
            return {"intent": "notepad_exit_mode", "module": "notepad", "confidence": 0.99}

        if command in {
            "exit notepad mode", "leave notepad mode", "stop working in notepad",
            "finish notepad",
        }:
            return {"intent": "notepad_exit_mode", "module": "notepad", "confidence": 0.99}

        if re.fullmatch(
            r"(?:please\s+)?(?:open|launch|start)\s+(?:microsoft\s+)?notepad(?:\s+session)?",
            command,
        ) or command in {"start a new notepad session", "नोटप्याड खोल्नुहोस्"}:
            self.context.set_active_platform("notepad")
            return {"intent": "notepad_open", "module": "notepad", "confidence": 0.99}

        m_global_close = re.match(
            r"^(?:please\s+)?(?:close|exit|quit)\s+(?:the\s+|this\s+|my\s+|current\s+)?(.+?)$",
            command,
            re.I,
        )
        if m_global_close:
            raw_close_target = re.sub(r"\s+completely$", "", m_global_close.group(1).strip().rstrip(".,?!;:'\"")).strip()
            # Never hijack reading/speech stop, comment closing, or VA Assist shutdown
            if raw_close_target not in {"reading", "speech", "comments", "comment", "comment box", "comment section"} and "va assist" not in raw_close_target:
                if raw_close_target in {"video", "reel", "reels", "short", "shorts", "player", "media player"}:
                    return {"intent": "global_close", "module": "system", "target": "media_player", "confidence": 0.99}
                if raw_close_target in {"website", "site", "page", "webpage"}:
                    return {"intent": "global_close", "module": "system", "target": "browser_tab", "confidence": 0.99}
                if raw_close_target in {"word", "microsoft word", "ms word", "document", "word document"}:
                    return {"intent": "global_close", "module": "system", "target": "word", "confidence": 0.99}
                if raw_close_target in {"excel", "microsoft excel", "ms excel", "spreadsheet", "workbook"}:
                    return {"intent": "global_close", "module": "system", "target": "excel", "confidence": 0.99}
                if raw_close_target in {"current window", "window"}:
                    return {"intent": "global_close", "module": "system", "target": "window", "confidence": 0.99}
                if raw_close_target in {"application", "app", "program"}:
                    return {"intent": "global_close", "module": "system", "target": "application", "confidence": 0.99}
                return {"intent": "global_close", "module": "system", "target": raw_close_target, "confidence": 0.98}

        # 2d. Reading Flow Controls (Must precede generic interruption check)
        if command in {"pause reading", "pause read"}:
            return {"intent": "control_reading", "module": "reading", "action": "pause", "confidence": 1.0}
        if command in {"resume reading", "continue reading", "continue read"}:
            return {"intent": "control_reading", "module": "reading", "action": "resume", "confidence": 1.0}

        # 3. Global Stop / Interrupt (Priority #1 Voice Interruption)
        if is_interruption_command(command) or is_interruption_command(raw_command):
            return {"intent": "stop_speech", "module": "system", "confidence": 1.0}

        # 3. Repeat Last Spoken Answer
        if command in {"repeat", "repeat that", "say that again", "what did you say", "repeat last response", "फेरि भन", "दोहोर्याउ"}:
            return {"intent": "repeat_response", "module": "system", "confidence": 1.0}

        # 3b. Time, Date, and Help queries
        if any(w in command for w in ("what time", "what is the time", "current time", "tell me the time", "time now", "what's the time", "समय कति")):
            return {"intent": "get_time", "module": "system", "confidence": 1.0}

        if any(w in command for w in ("what date", "today's date", "current date", "what is the date", "what is today's date", "what's the date", "मिति")):
            return {"intent": "get_date", "module": "system", "confidence": 1.0}

        if command in {"help", "what can you do", "help me", "show help", "list features", "मद्दत", "सहायता"} or any(w in command for w in ("what can you do", "help me", "show help", "list features", "मद्दत", "सहायता")):
            return {"intent": "get_help", "module": "system", "confidence": 1.0}

        # ------------------------------------------------------------------
        # PRIORITY 1 — Explicit Browser or Chrome Intent
        # ------------------------------------------------------------------
        # 1a. Bare word clarification (prevent "Chrome" from becoming an Instagram search)
        if command in {"chrome", "browser", "google chrome", "क्रोम", "ब्राउजर"}:
            return {
                "intent": "clarify_command",
                "module": "system",
                "target": "chrome",
                "prompt": "What would you like to do in Chrome? You can say search Netflix in Chrome, open a new tab, or go to browser.",
                "confidence": 1.0,
            }

        # 1b. Switch to / Open Chrome or Browser
        if command in {"open chrome", "open google chrome"}:
            return {
                "intent": "open_app_or_site",
                "module": "launcher",
                "target": "chrome",
                "confidence": 1.0,
            }

        if command in {
            "go to browser", "switch to browser", "open browser", "launch browser",
            "go to chrome", "switch to chrome", "launch chrome",
            "open a new browser tab", "open a new chrome tab", "open new tab", "new tab",
            "open new chrome tab", "open new browser tab", "focus browser", "focus chrome",
            "क्रोम खोल्नुहोस्", "ब्राउजर खोल्नुहोस्",
        }:
            return {
                "intent": "switch_to_browser",
                "module": "browser",
                "target": "chrome",
                "confidence": 1.0,
            }

        # 1b-org. Website & Organization Information Queries
        org_q = extract_org_query(command)
        if org_q:
            return org_q

        # 1c. Search in Chrome / Browser / Google
        # Patterns: "search Netflix in browser", "search NPL in Chrome", "search Netflix on browser",
        # "search Netflix using browser", "search NPL in a new Chrome tab", "find information about Kathmandu in browser",
        # "look up BBC News in browser"
        m_b_search1 = re.match(
            r"^(?:please\s+)?(?:search(?:\s+for)?|find(?:\s+information\s+(?:about)?)?|look\s+up)\s+(.+?)\s+(?:in|on|using|via)\s+(?:a\s+new\s+)?(?:chrome\s+tab|browser\s+tab|browser|chrome)(?:\s+tab)?$",
            command,
            re.I
        )
        m_b_search2 = re.match(
            r"^(?:please\s+)?use\s+(?:chrome|browser)\s+to\s+(?:search\s+(?:for\s+)?|find\s+|look\s+up\s+)(.+)$",
            command,
            re.I
        )
        m_b_search3 = re.match(
            r"^(?:please\s+)?(?:search\s+(?:on\s+)?google\s+(?:for\s+)?|google\s+|look\s+up\s+on\s+google\s+)(.+)$",
            command,
            re.I
        )
        m_b_search4 = re.match(
            r"^(?:please\s+)?(?:search(?:\s+for)?|find|look\s+up)\s+(.+?)\s+(?:in|on)\s+google$",
            command,
            re.I
        )
        if m_b_search1 or m_b_search2:
            raw_q = (m_b_search1.group(1) if m_b_search1 else m_b_search2.group(1)).strip()
            clean_q = re.sub(r"^(?:for|about)\s+", "", raw_q).strip().rstrip(".,?!;:'\"")
            return {
                "intent": "browser_search",
                "module": "browser",
                "query": clean_q,
                "explicit_web": True,
                "confidence": 1.0,
            }
        if m_b_search3 or m_b_search4:
            raw_q = (m_b_search3.group(1) if m_b_search3 else m_b_search4.group(1)).strip()
            clean_q = re.sub(r"^(?:for|about)\s+", "", raw_q).strip().rstrip(".,?!;:'\"")
            return {
                "intent": "web_search",
                "module": "search",
                "query": clean_q,
                "explicit_web": True,
                "confidence": 1.0,
            }

        # ------------------------------------------------------------------
        # PRIORITY 2 — Explicit Web or Internet Search Intent
        # ------------------------------------------------------------------
        m_web_search1 = re.match(
            r"^(?:please\s+)?(?:search(?:\s+(?:on|in|the|on\s+the|in\s+the))?\s+(?:web|internet)|search\s+online\s+(?:for)?|browse\s+(?:the\s+)?internet\s+(?:for)?|universal\s+web\s+search(?:\s+for)?)\s+(?:for\s+)?(.+)$",
            command,
            re.I
        )
        m_web_search2 = re.match(
            r"^(?:please\s+)?(?:search(?:\s+for)?|find|look\s+up)\s+(.+?)\s+on\s+(?:the\s+)?(?:web|internet)$",
            command,
            re.I
        )
        m_web_ne = re.match(
            r"^(?:कृपया\s+)?(?:इन्टरनेटमा|वेबमा|अनलाइनमा)\s+(.+?)\s*(?:खोज्नुहोस्|खोज)?$",
            raw_command.strip()
        )
        if m_web_search1 or m_web_search2 or m_web_ne:
            raw_q = (m_web_search1.group(1) if m_web_search1 else (m_web_search2.group(1) if m_web_search2 else m_web_ne.group(1))).strip()
            clean_q = re.sub(r"^(?:for|about)\s+", "", raw_q).strip().rstrip(".,?!;:'\"")
            return {
                "intent": "web_search",
                "module": "search",
                "query": clean_q,
                "explicit_web": True,
                "confidence": 1.0,
            }

        # ------------------------------------------------------------------
        # PRIORITY 3 — Universal Social Media Platform Opening & Switching
        # ------------------------------------------------------------------
        m_switch = re.match(
            r"^(?:please\s+)?(?:switch\s+(?:to\s+)?(?:platform\s+)?|change\s+(?:platform\s+to\s+|to\s+)|move\s+to\s+)(facebook|instagram|youtube|tiktok|twitter|x|linkedin|snapchat|pinterest|reddit)$",
            command,
            re.I
        )
        if m_switch:
            plat = m_switch.group(1).lower().strip()
            self.context.set_active_platform(plat)
            return {"intent": "open_social", "module": "social", "platform": plat, "confidence": 1.0}

        m_open_social_home = re.match(
            r"^(?:please\s+)?(?:(?:facebook|fb|instagram|insta|tiktok|youtube)\s+)?(?:open|launch|go\s+to|visit|return\s+to|go\s+back\s+to)\s+(?:the\s+|my\s+)?(facebook|fb|instagram|insta|tiktok|youtube)(?:\s+(?:home\s*page|homepage|home|feed))?$",
            command,
            re.I,
        )
        if m_open_social_home:
            raw_p = m_open_social_home.group(1).lower().strip()
            plat = {"fb": "facebook", "insta": "instagram"}.get(raw_p, raw_p)
            self.context.set_active_platform(plat)
            return {"intent": "open_social", "module": "social", "platform": plat, "confidence": 1.0}

        if command in {
            "show my facebook feed", "open facebook home", "go to facebook homepage",
            "return to facebook home", "go back to facebook homepage",
            "go to homepage", "open home", "open homepage", "open home feed", "open facebook feed",
        } and (
            "facebook" in command or self.context.active_platform == "facebook"
        ):
            self.context.set_active_platform("facebook")
            return {"intent": "open_social", "module": "social", "platform": "facebook", "confidence": 1.0}

        if command in {
            "open friends", "open facebook friends", "go to friends", "open my friends",
            "open marketplace", "open facebook marketplace", "go to marketplace",
        } and (
            "facebook" in command or self.context.active_platform == "facebook"
        ):
            self.context.set_active_platform("facebook")
            return {"intent": "social_video_control", "module": "social", "platform": "facebook", "command": raw_command, "confidence": 0.99}

        # Facebook Notifications, Profile & Previous Posts (must precede web_search / AI fallback)
        if re.match(
            r"^(?:please\s+)?(?:(?:check|open|read|show|view|what\s+are)\s+(?:my\s+)?(?:latest\s+)?(?:facebook\s+|fb\s+)?(?:notifications?|alerts?))$",
            command,
            re.I,
        ) or command in {
            "check notifications", "open notifications", "open facebook notifications",
            "read notifications", "show my notifications", "what are my latest notifications",
            "check my facebook alerts", "check my notifications", "open my notifications",
            "show notifications",
        }:
            self.context.set_active_platform("facebook")
            return {"intent": "social_video_control", "module": "social", "platform": "facebook", "command": raw_command, "confidence": 0.99}

        if command in {
            "open my profile", "go to my profile", "show my facebook profile",
            "view my posts", "open profile", "open the profile",
            "read my previous post", "check my previous post", "read my latest post",
            "what did i post last", "show my recent posts",
            "close comment box", "close the comment box", "close the comment section",
            "close comments", "close the comments", "exit comments", "exit comment box",
            "hide comments", "hide the comment box", "go back from comments",
            "leave the comment section", "finish commenting", "i'm done commenting",
            "im done commenting", "close this comment window", "dismiss comments",
            "return to the video", "done with comments",
        }:
            plat_cb = self.context.active_platform if self.context.active_platform in {"facebook", "instagram", "tiktok", "youtube"} else "facebook"
            return {"intent": "social_video_control", "module": "social", "platform": plat_cb, "command": raw_command, "confidence": 0.99}

        if command in {"open facebook", "फेसबुक खोल्नुहोस्", "open fb", "launch facebook", "go to facebook"}:
            self.context.set_active_platform("facebook")
            return {"intent": "open_social", "module": "social", "platform": "facebook", "confidence": 1.0}
        if command in {"open instagram", "इन्स्टाग्राम खोल्नुहोस्", "open insta", "launch instagram", "go to instagram"}:
            self.context.set_active_platform("instagram")
            return {"intent": "open_social", "module": "social", "platform": "instagram", "confidence": 1.0}
        if command in {"open tiktok", "टिकटक खोल्नुहोस्", "launch tiktok", "go to tiktok"}:
            self.context.set_active_platform("tiktok")
            return {"intent": "open_social", "module": "social", "platform": "tiktok", "confidence": 1.0}
        if command in {"open youtube", "युट्युब खोल्नुहोस्", "launch youtube", "go to youtube"}:
            self.context.set_active_platform("youtube")
            return {"intent": "open_social", "module": "social", "platform": "youtube", "confidence": 1.0}

        # ------------------------------------------------------------------
        # 3c-bis. Active Social Media Multi-Turn Workflow (Comment / DM / Upload / Confirm)
        # ------------------------------------------------------------------
        try:
            from .browser_modules.social_media import social_media as _sm_mod
            has_active_social_flow = (
                getattr(_sm_mod, "_comment_state", "idle") != "idle"
                or getattr(_sm_mod, "_message_state", "idle") != "idle"
                or getattr(_sm_mod, "_upload_state", "idle") != "idle"
                or getattr(_sm_mod, "_post_draft_state", "idle") != "idle"
                or getattr(_sm_mod, "_reel_share_state", "idle") not in ("idle", "completed", "cancelled", "failed")
                or getattr(_sm_mod, "_msg_platform_pending", {}).get("active", False)
                or getattr(_sm_mod, "_pending_social_confirm", None) is not None
            )
            is_explicit_escape_or_nav = (
                bool(re.match(
                    r"^(?:please\s+)?(?:open|go\s+to|go\s+back|return\s+to|switch\s+to|launch|visit|play|pause|stop|resume|mute|unmute|next|previous|prev|skip|like|unlike|close|exit|quit|search|cancel|discard|hide|leave|finish|dismiss|abort|check|read|show|view)\b",
                    command,
                ))
                or command in {
                    "sound on", "sound off", "don't publish", "dont publish",
                    "forget this draft", "forget the draft", "forget this",
                    "never mind", "i changed my mind", "i'm done commenting",
                    "im done commenting", "done with comments", "don't send it",
                    "dont send it", "do not send", "don't post that", "dont post that",
                    "keep it as a draft",
                }
                or bool(re.search(r"\b(?:write|create|make|compose|draft)\s+(?:a|an|one|new|some)?\s*post\b", command))
                or bool(re.match(r"^(?:facebook|fb|instagram|insta|tiktok|youtube)\s+(?:open|launch|go\s+to)\b", command))
            )
            if has_active_social_flow and not is_explicit_escape_or_nav and not any(w in command for w in ("whatsapp", "word", "excel", "gmail")):
                return {
                    "intent": "social_video_control",
                    "module": "social",
                    "platform": self.context.active_platform,
                    "command": raw_command,
                    "confidence": 0.99,
                }
        except Exception:
            pass

        # ------------------------------------------------------------------
        # 3d. Universal Video Voice Controls across all social media platforms
        # ------------------------------------------------------------------
        VIDEO_PATTERNS = {
            "play video", "play the video", "pause video", "pause the video", "resume video", "resume the video",
            "stop video", "stop the video", "stop playback", "freeze video", "hold video", "play", "pause", "resume", "stop",
            "stop playing this video", "stop playing the video", "stop playing video", "stop playing",
            "mute video", "mute the video", "mute", "mute current video",
            "unmute video", "unmute the video", "unmute", "unmute current video",
            "turn off sound", "turn off the sound", "turn sound off", "turn the sound off",
            "turn on sound", "turn on the sound", "turn sound on", "turn the sound on",
            "silence video", "silence the video", "turn off audio", "turn off the audio", "turn audio off",
            "enable sound", "enable the sound", "enable audio", "enable the audio", "enable video audio",
            "turn on audio", "turn on the audio", "turn audio on", "unmute audio", "mute audio",
            "i want to hear the video", "hear the video", "let me hear the video", "hear video",
            "sound on", "sound off", "audio on", "audio off",
            "audio status", "sound status", "check sound status", "is video muted", "video still unmuted", "is the video still unmuted",
            "volume up", "increase volume", "volume down", "decrease volume", "louder", "quieter", "toggle sound", "toggle mute",
            "next video", "previous video", "next reel", "previous reel", "next shorts", "next short", "previous short", "previous shorts",
            "go to next reel", "go to next video", "go back to previous reel", "go back to previous video",
            "go to previous reel", "go to previous video",
            "skip video", "swipe up", "swipe down", "next tiktok", "previous tiktok",
            "like video", "like this video", "like the video", "unlike video", "unlike the video", "remove like",
            "check like status", "is this video liked", "did i like this video", "like status", "is this liked",
            "check if i liked this", "did i like this",
            "read video title", "what is the video title", "video title", "tell me the video title",
            "open video", "play video", "watch video", "open reels", "watch reels", "show reels", "start reels",
            "open shorts", "watch shorts", "show shorts", "tiktok for you", "tiktok for you page",
            "open comments", "open the comments", "show comments", "view comments", "comment box",
            "open comment box", "open the comment box", "open comment section", "open the comment section",
            "close video", "close player",
            "भिडियो चलाउनुहोस्", "भिडियो रोक्नुहोस्", "अर्को भिडियो देखाउनुहोस्", "अघिल्लो भिडियो चलाउ",
            "भिडियो लाइक गर्नुहोस्", "लाइक गर", "आवाज बन्द गर्नुहोस्", "आवाज खोल्नुहोस्", "म्यूट गर", "अनम्यूट गर",
            "रिल्स खोल्नुहोस्", "सर्ट्स खोल्नुहोस्", "भिडियो खोल्नुहोस्",
        }
        if (
            ("reading" not in command and "headline" not in command)
            and (
                command in VIDEO_PATTERNS
                or re.search(r"\b(next|previous|prev|skip)\s+(?:video|reel|shorts?|tiktok|one)\b", command)
                or re.search(r"\bgo\s+(?:to|back\s+to)\s+(?:the\s+)?(?:next|previous|prev)\s+(?:video|reel|short|one)\b", command)
                or re.search(r"\b(?:like|unlike)(?:\s+(?:this|the)?)?\s+(?:video|reel|short|post|one)\b", command)
                or re.search(r"\b(?:mute|unmute)(?:\s+(?:the|this|current)?)?(?:\s+video|\s+audio)?\b", command)
                or re.search(r"\b(?:turn\s+on|turn\s+off|enable|disable|silence)\s+(?:the\s+)?(?:sound|audio)(?:\s+(?:on|for)?\s*(?:the\s+)?video)?\b", command)
                or re.search(r"\bturn\s+(?:the\s+)?(?:sound|audio)\s+(?:on|off)\b", command)
                or re.search(r"\b(?:hear|listen\s+to)\s+(?:the\s+)?(?:video|audio|sound)\b", command)
                or re.search(r"\b(?:sound|audio)\s+(?:on|off)\b", command)
                or re.search(r"\b(?:play|pause|resume|freeze|stop)(?!\s+(?:the\s+|this\s+|current\s+)?(?:first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b)(?:\s+(?:the|this|playing)?)?(?:\s+video)?\b", command)
                or re.search(r"\b(?:open|watch|show)(?!\s+(?:the\s+|this\s+|current\s+)?(?:first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b)\s+(?:the\s+)?(?:reels?|shorts?|video|videos)\b", command)
                or re.search(r"\b(?:open|show|view)\s+(?:the\s+)?comment(?:\s*box|\s*section|s)?\b", command)
            )
        ):
            return {
                "intent": "social_video_control",
                "module": "social",
                "platform": self.context.active_platform,
                "command": raw_command,
                "confidence": 0.98,
            }

        # ------------------------------------------------------------------
        # 3e. Extended Social Media Automation (Facebook, Instagram, TikTok)
        # ------------------------------------------------------------------
        SOCIAL_EXTENDED_PHRASES = {
            "like this", "give it a like", "i like this one", "double tap this", "double tap", "like this one",
            "unlike this", "is this already liked", "like status",
            "skip", "skip this one", "another video", "show me the next one", "this is boring next", "next one",
            "show me the previous video", "previous one",
            "increase the volume", "lower the volume",
            "follow this creator", "follow them", "let's follow this person", "lets follow this person", "follow this account",
            "unfollow this account", "unfollow this creator", "unfollow them",
            "save this video", "save this one too", "save this post", "save this", "remove this from saved videos", "remove this video from saved items", "unsave this",
            "share this video", "share this post", "copy the link", "copy link",
            "repost this", "repost this video", "repost this post", "repost this one", "undo my repost", "remove my repost",
            "undo repost", "has this already been reposted", "check whether i reposted this", "did i repost this",
            "share this to my feed", "share this to my story",
            "put this on my story", "share this with my followers", "send this video to someone",
            "read the caption", "what is the caption", "read caption", "read video caption", "read the video caption", "video caption", "read what they wrote", "read the description",
            "tell me what this video is about", "read the hashtags", "read the comments", "what are people saying",
            "reply to that comment", "cancel my comment", "write something nice",
            "find this creator", "open their profile", "open the account", "show me more from them",
            "go to my instagram feed", "open facebook reels", "open tiktok for you", "scroll down", "scroll up",
            "stop scrolling", "go back", "go forward",
            "open my messages", "open my instagram inbox", "read my latest messages", "cancel that message",
            "reply to this message", "show me videos",
            "upload a video", "add a caption", "change the caption", "add hashtags", "add these hashtags",
            "preview my post", "publish this video", "cancel uploading", "cancel the post",
            "do the same on the next one", "read that again", "don't post it", "dont post it",
            "what did you just do", "did it work", "undo that if possible", "undo that", "i changed my mind", "cancel it",
        }
        is_social_plat_active = self.context.active_platform in {"facebook", "instagram", "tiktok"}
        has_social_plat_word = any(re.search(r"\b" + p + r"\b", command) for p in ("facebook", "instagram", "tiktok", "insta", "fb"))
        # Strip leading conversational greeting prefixes so actionable intents like
        # "Hey how are I want to post this" or "Hello, write one post" are not swallowed as greetings.
        cmd_no_greet = re.sub(
            r"^(?:(?:hey|hi|hello|namaste|ok|okay|alright|so|well)\b[\s,]*)*(?:how\s+are(?:\s+you)?(?:\s+doing)?\b[\s,?!]*)?",
            "",
            command,
        ).strip()
        is_post_creation_cmd = bool(re.search(
            r"\b(?:write|create|make|compose|draft)\s+(?:a|an|one|new|some)?\s*post\b|\b(?:i\s+want\s+to\s+(?:write|create|make|compose\s+a\s+)?post(?:\s+this)?|post\s+this)\b",
            cmd_no_greet or command,
        ))
        is_reel_share_cmd = bool(re.search(
            r"\b(?:share|send)\s+(?:this|the\s+current|current|the)?\s*(?:facebook|instagram|tiktok|whatsapp)?\s*(?:reels?|video|post|this)?(?:\s+(?:on|in)\s+(?:facebook|instagram|tiktok|whatsapp|(?:the\s+)?(?:message\s*box|messenger|messages|chat|inbox)))?(?:\s+(?:with|to)\s+.+)?$",
            cmd_no_greet or command,
        )) and any(w in (cmd_no_greet or command) for w in ("reel", "reels", "video", "post", "friend", "someone", "share this", "send this", "message box", "messenger"))
        is_recipient_select_cmd = bool(re.search(
            r"^(?:send\s+(?:it\s+)?to|select|choose)\s+(?:the\s+)?(?:number\s+)?(?:\d+|first|second|third|1st|2nd|3rd|[a-z][a-z0-9_\s]{1,25})(?:\s+(?:person|conversation|chat|one))?$",
            command,
        ))
        is_unified_msg_cmd = (
            command in {
                "open messenger", "open instagram messages", "open tiktok messages",
                "open message box", "open the message box", "i want to message someone",
                "show my recent conversations", "show recent conversations",
                "read my recent conversations", "read recent conversations",
                "list my recent conversations", "list recent conversations",
                "which platform am i using", "change the recipient", "change the message",
                "read the message before sending", "confirm and send", "start a new message",
                "reply to the latest message", "reply to the latest instagram message",
            }
            or bool(re.search(r"^(?:open\s+messenger\s+and\s+message|dm\s+|find\s+.+\s+in\s+messenger|reply\s+to\s+)", command))
            or (
                bool(re.search(r"^(?:send\s+(?:a\s+)?message\s+to|message)\s+", command))
                and not any(w in command for w in ("whatsapp", "facebook", "instagram", "tiktok", "messenger"))
                and self.context.active_platform not in ("whatsapp", "facebook", "instagram", "tiktok")
            )
        )
        is_post_discovery_cmd = (
            bool(re.search(
                r"\b(?:find|locate|show(?:\s+me)?|read|open|get|check)\s+(?:my\s+|the\s+)?"
                r"(?:(?:first|second|third|latest|last|previous|next|current|recent|visible|1st|2nd|3rd|that)\s+)*"
                r"(?:(?:vassist|va\s*assist|regression|test|testing|facebook)\s+)*posts?\b",
                command,
            ))
            or command in {
                "open that post", "read that post", "show that post",
                "read a visible post", "read the next post", "read next post",
                "read the previous post", "read previous post", "read the current post",
                "open the profile", "open my profile",
                "open notifications", "open my notifications", "show notifications",
                "check notifications", "open facebook notifications",
                "cancel comment", "cancel the comment", "cancel my comment",
                "discard comment", "discard the comment", "cancel commenting",
                "cancel sharing", "cancel share",
            }
        )
        is_social_ext = (
            command in SOCIAL_EXTENDED_PHRASES
            or is_post_creation_cmd
            or is_post_discovery_cmd
            or is_reel_share_cmd
            or is_recipient_select_cmd
            or is_unified_msg_cmd
            or (is_social_plat_active and command == "cancel")
            or bool(re.search(r"\b(?:repost|reposted|unrepost|follow|unfollow)\b", command))
            or bool(re.search(r"\breply\s+to\s+(?:the\s+)?(?:first|second|third|1st|2nd|3rd|\d+)\s+comment\b", command))
            or bool(re.search(r"^(?:comment|write\s+(?:a\s+)?comment(?:\s+saying)?|add\s+(?:a\s+)?comment(?:\s+saying)?|post\s+(?:a\s+)?comment(?:\s+saying)?|tell\s+them)\b", command))
            or bool(re.search(r"\b(?:upload|post)\s+(?:a\s+video|this(?:\s+video)?)\s+(?:on|to|in)\s+(?:facebook|instagram|tiktok)\b", command))
            or bool(re.search(r"\b(?:open|go to)\s+(?:my\s+)?(?:facebook|instagram|tiktok)\s+(?:feed|reels|for you|inbox|messages)\b", command))
            or (has_social_plat_word and any(w in command for w in ("search", "message", "dm", "inbox", "upload", "post", "profile", "reels", "for you")))
            or (is_social_plat_active and bool(re.match(r"^(?:search|find)\s+(?!google\b|the web\b|web\b|more results\b|similar websites\b)", command)))
            or (is_social_plat_active and bool(re.match(r"^(?:i\s+want\s+to\s+)?(?:message|send\s+(?:a\s+)?message\s+to|tell)\s+", command)))
        )
        if is_social_ext and "whatsapp" not in command:
            if self.context.active_platform == "facebook" or "facebook" in command or "messenger" in command:
                print(f"[FACEBOOK][INTENT] command={command!r} -> module=social intent=social_video_control platform={self.context.active_platform}")
            return {
                "intent": "social_video_control",
                "module": "social",
                "platform": self.context.active_platform,
                "command": raw_command,
                "confidence": 0.96,
            }

        # 4. Result Navigation, Named Website Opening, and Follow-up Queries
        c_clean = re.sub(r"^(?:can you|please|could you|let's|i want to|just)\s+", "", command)
        c_clean = re.sub(r"\s+for me$", "", c_clean).strip()

        # 4a. More Search Results / Next Batch
        if re.search(r"\b(?:show|give me|find|search for|look for)?\s*(?:more|additional|other|another|different|trustworthy)\s+(?:search\s+)?(?:results|sources|websites|articles)\b", command) or any(
            phrase in command for phrase in (
                "show more results", "search for more results", "give me more search results", "find additional websites",
                "show other sources", "find another source", "search different sources", "find more reliable sources",
                "show me other results about this", "find other results about this topic", "find other results on this topic",
                "find other results about topic", "find more articles", "find trustworthy sources", "look for other perspectives",
                "थप नतिजा", "अरु नतिजा देखाउनुहोस्", "थप खोज", "अरु देखाउ",
            )
        ):
            return {"intent": "search_more_results", "module": "search", "confidence": 0.98}

        # 4b. Similar / Alternative Websites
        if re.search(r"\b(?:find|show|search for|look for|give me)\s+(?:similar|alternative|related)\s+(?:websites|results|articles|news|organizations|institutions|colleges|universities|courses|products|portals|sources|information)\b", command) or any(
            phrase in command for phrase in (
                "similar websites", "find similar websites", "similar results", "related websites", "more websites like this",
                "show me alternatives", "alternative websites", "find alternative sources", "alternative sources",
                "search for related information", "find related information", "related information",
                "similar articles", "related news",
                "compare other websites", "related organizations",
                "similar institutions", "similar colleges", "other universities", "related courses",
                "similar products", "alternative products", "other news portals",
                "उस्तै वेबसाइटहरू खोज्नुहोस्", "सम्बन्धित वेबसाइट",
            )
        ):
            return {"intent": "search_similar_websites", "module": "search", "confidence": 0.98}

        # 4c. Topic Refinement Follow-ups
        if any(phrase in command for phrase in (
            "search this topic again", "search for the same topic", "search for the latest updates", "search latest updates",
            "recent information", "more recent sources", "detailed information", "different explanation",
            "more specific", "narrow down", "broaden", "different keywords", "find additional information",
            "find related information", "find more articles about this", "look for official information",
            "find official information", "official information",
            "search the official website", "find the original source", "find more information about this",
            "look for more news on this topic", "search for another article",
        )):
            return {"intent": "search_refine_topic", "module": "search", "refinement": command, "confidence": 0.95}

        # 4d. Numbered / Ordinal Result Navigation (e.g. "open the first result", "open result three", "open website number two")
        num_map = {
            "first": 1, "1st": 1, "1": 1, "#1": 1, "one": 1, "top": 1, "पहिलो": 1, "१": 1,
            "second": 2, "2nd": 2, "2": 2, "#2": 2, "two": 2, "दोस्रो": 2, "२": 2,
            "third": 3, "3rd": 3, "3": 3, "#3": 3, "three": 3, "तेस्रो": 3, "३": 3,
            "fourth": 4, "4th": 4, "4": 4, "#4": 4, "four": 4, "चौथो": 4, "४": 4,
            "fifth": 5, "5th": 5, "5": 5, "#5": 5, "five": 5, "पाँचौ": 5, "पाँचौं": 5, "५": 5,
            "sixth": 6, "6th": 6, "6": 6, "#6": 6, "six": 6,
            "seventh": 7, "7th": 7, "7": 7, "#7": 7, "seven": 7,
            "eighth": 8, "8th": 8, "8": 8, "#8": 8, "eight": 8,
            "ninth": 9, "9th": 9, "9": 9, "#9": 9, "nine": 9,
            "tenth": 10, "10th": 10, "10": 10, "#10": 10, "ten": 10,
        }

        m_res1 = re.search(r"\b(?:open|play|watch|click|go to|select|visit|choose|take me to|show)\s+(?:the\s+)?(?:search\s+)?(?:result|link|video|reel|short|website|site)\s+(?:number\s+)?([a-z0-9#]+)\b", c_clean)
        m_res2 = re.search(r"\b(?:open|play|watch|click|go to|select|visit|choose|take me to|show)\s+(?:the\s+)?number\s+([a-z0-9#]+)\b", c_clean)
        m_res3 = re.search(r"\b(?:open|play|watch|click|go to|select|visit|choose|take me to|show)\s+(?:the\s+)?([a-z0-9#]+)\s+(?:search\s+)?(?:result|link|website|site|page|college|entry|video|reel|short)\b", c_clean)
        m_res4 = re.search(r"\b(?:open|play|watch|click|go to|select|visit|choose|take me to|show)\s+(?:the\s+)?(?:website|site|video|reel|short)\s+(?:number\s+)?([a-z0-9#]+)\b", c_clean)
        m_res5 = re.search(r"\b(?:play|open|watch)\s+(?:the\s+)?([a-z0-9#]+)\s+(?:video|reel|short)\b", c_clean)
        m_res6 = re.search(r"^(?:the\s+)?(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|1st|2nd|3rd|4th|5th|one|two|three|four|five)\s+(?:video|reel|short)$", c_clean)
        m_res_ne = re.search(r"\b(पहिलो|दोस्रो|तेस्रो|चौथो|पाँचौ|पाँचौं|[१२३४५])\s+(?:नतिजा|लिंक|वेबसाइट|रिजल्ट|भिडियो|रिल)\s*(?:खोल|खोल्नुहोस्|मा जाउ|चलाउ|चलाउनुहोस्)?\b", command)

        target_num = None
        if m_res1 and m_res1.group(1) in num_map:
            target_num = num_map[m_res1.group(1)]
        elif m_res2 and m_res2.group(1) in num_map:
            target_num = num_map[m_res2.group(1)]
        elif m_res3 and m_res3.group(1) in num_map:
            target_num = num_map[m_res3.group(1)]
        elif m_res4 and m_res4.group(1) in num_map:
            target_num = num_map[m_res4.group(1)]
        elif m_res5 and m_res5.group(1) in num_map:
            target_num = num_map[m_res5.group(1)]
        elif m_res6 and m_res6.group(1) in num_map:
            target_num = num_map[m_res6.group(1)]
        elif m_res_ne and m_res_ne.group(1) in num_map:
            target_num = num_map[m_res_ne.group(1)]
        elif command in {"open the first result", "open first result", "click the first result", "पहिलो नतिजा खोल्नुहोस्", "पहिलो वेबसाइट खोल्नुहोस्"}:
            target_num = 1

        if target_num is not None:
            return {"intent": "open_search_result", "module": "browser", "result_number": target_num, "confidence": 0.98}

        # Check named result pattern: e.g. "open the YouTube result", "open the Wikipedia result"
        m_named_res = re.search(r"\b(?:open|click|go to|select|visit|choose|take me to|show)\s+(?:the\s+)?([a-z0-9\s]+?)\s+(?:search\s+)?(?:result|link)\b", c_clean)
        if m_named_res:
            cand = m_named_res.group(1).strip()
            if cand in num_map:
                return {"intent": "open_search_result", "module": "browser", "result_number": num_map[cand], "confidence": 0.98}
            if cand and cand.lower() not in {"video", "videos", "reel", "reels", "short", "shorts"}:
                return {
                    "intent": "open_named_website",
                    "module": "browser",
                    "name": cand,
                    "prefer_official": ("official" in cand),
                    "confidence": 0.98
                }

        # 4e. Contextual Website Opening (referring to current search results / entity)
        contextual_phrases = {
            "open that website", "open the website", "open that site", "open the site directly",
            "open the website from the search results", "visit the site i searched for",
            "open the website i just searched", "go to the website i mentioned",
            "open that result's website", "open the site belonging to this result",
            "open the website associated with that name", "visit the selected website",
            "take me to that site", "i want to visit this website", "show me that website",
            "launch that website", "take me to the official page", "go to the organization's website",
            "open its main website", "visit the company's official page", "open the website of the institution",
            "go to that publisher's homepage", "i want to visit that site", "open the site with this name",
            "find its website and open it", "take me to the actual website", "open the original website",
            "go directly to its site", "open the website from my search", "open the official website",
            "open its official site", "visit its homepage", "take me to its homepage",
            "open the publisher's website", "visit the company's website", "open the college website",
            "open the university website", "visit the institution's website", "open the news website",
            "go to the news portal", "त्यो वेबसाइट खोल्नुहोस्", "अफिसियल वेबसाइट खोल्नुहोस्", "कलेजको वेबसाइट खोल्नुहोस्",
        }

        if c_clean in contextual_phrases or command in contextual_phrases:
            is_off = any(w in c_clean for w in ("official", "homepage", "main website", "actual", "original"))
            cat = None
            for c_word in ("college", "university", "news", "company", "publisher", "institution", "organization"):
                if c_word in c_clean:
                    cat = c_word
                    break
            return {"intent": "open_contextual_website", "module": "browser", "prefer_official": is_off, "category": cat, "confidence": 0.98}

        m_ctx = re.match(r"^(?:open|visit|go to|take me to|launch|show me)\s+(?:that|the|its|this)\s+(?:official\s+)?(?:website|site|homepage|page|portal)(?:\s+(?:directly|associated\s+with\s+that\s+name|belonging\s+to\s+this\s+result|from\s+(?:the\s+)?search(?:\s+results)?|i\s+(?:just\s+)?searched(?:\s+for)?|i\s+mentioned|with\s+this\s+name))?$", c_clean)
        if m_ctx:
            is_off = any(w in c_clean for w in ("official", "homepage", "main website", "actual", "original"))
            return {"intent": "open_contextual_website", "module": "browser", "prefer_official": is_off, "confidence": 0.98}

        # 4f. Named Website Opening (e.g. "open the site of Online Khabar", "open Online Khabar", "open the Python website")
        # Pattern 1: "open the site/homepage/website of <name>" or "open the official website of <name>"
        m_named1 = re.match(r"^(?:open|visit|go to|take me to|navigate to)\s+(?:the\s+)?(?:official\s+)?(?:site|homepage|website|page|portal)\s+(?:of|for|named)\s+(.+)$", c_clean, re.I)
        # Pattern 2: "open [the] [official] <name> website/site/homepage/portal"
        m_named2 = re.match(r"^(?:open|visit|go to|take me to|navigate to)\s+(?:the\s+)?(?:official\s+)?(.+?)\s+(?:website|site|homepage|portal)$", c_clean, re.I)
        # Pattern 3: "visit <name>" (e.g. "visit University of Bedfordshire", "visit Online Khabar")
        m_named3 = re.match(r"^(?:visit|navigate to)\s+(?:the\s+)?(.+)$", c_clean, re.I)
        # Pattern 4: Nepali: "<name> को (वेबसाइट|साइट) खोल्नुहोस्"
        m_named_ne = re.match(r"^(.+?)\s*को\s+(?:वेबसाइट|साइट|होमपेज)\s*(?:खोल्नुहोस्|खोल)?$", raw_command.strip())

        named_target = None
        prefer_off_named = False
        if m_named1:
            named_target = m_named1.group(1).strip()
            prefer_off_named = any(w in c_clean for w in ("official", "homepage"))
        elif m_named2:
            named_target = m_named2.group(1).strip()
            prefer_off_named = any(w in c_clean for w in ("official", "homepage"))
        elif m_named3:
            named_target = m_named3.group(1).strip()
            prefer_off_named = any(w in c_clean for w in ("official", "homepage"))
        elif m_named_ne:
            named_target = m_named_ne.group(1).strip()
            prefer_off_named = "अफिसियल" in raw_command
        elif c_clean.startswith("open ") and not any(w in c_clean for w in ("word", "excel", "gmail", "whatsapp", "chat", "message", "file", "document", "spreadsheet", "result", "headline", "video", "reel", "short", "comment")):
            # e.g. "open Online Khabar", "visit Online Khabar"
            cand_name = re.sub(r"^(?:open|visit|go to|take me to|navigate to)\s+(?:the\s+)?", "", c_clean).strip()
            EXCLUDED_CANDIDATES = {
                "facebook", "instagram", "youtube", "tiktok", "twitter", "x", "linkedin",
                "snapchat", "pinterest", "reddit", "whatsapp", "whatsapp web", "web whatsapp",
                "video", "videos", "reel", "reels", "short", "shorts", "first video", "first reel",
                "player", "comments",
                "notepad", "calculator", "calc", "paint", "chrome", "google chrome", "edge",
                "microsoft edge", "vs code", "vscode", "explorer", "file explorer", "powerpoint",
                "terminal", "command prompt", "word", "excel", "gmail", "outlook", "camera", "settings"
            }
            if (
                len(cand_name) > 1
                and cand_name.lower() not in EXCLUDED_CANDIDATES
                and not cand_name.lower().startswith("chat")
                and not cand_name.lower().startswith("message")
                and not cand_name.lower().endswith("video")
                and not cand_name.lower().endswith("reel")
                and not cand_name.lower().endswith("shorts")
            ):
                named_target = cand_name

        if named_target:
            clean_named = named_target.rstrip(".,?!;:'\"")
            if clean_named.lower() in {"bbc news", "bbc", "google news", "onlinekhabar", "online khabar", "kantipur", "ekantipur"}:
                return {
                    "intent": "open_app_or_site",
                    "module": "browser",
                    "target": clean_named.lower(),
                    "confidence": 0.99,
                }
            return {
                "intent": "open_named_website",
                "module": "browser",
                "name": clean_named,
                "prefer_official": prefer_off_named,
                "confidence": 0.98,
            }

        if command in {
            "go back to the previous page", "go back to previous page",
            "previous page", "navigate back", "go back",
        } and self.context.active_platform not in {"facebook", "instagram", "tiktok", "youtube"}:
            return {"intent": "browser_back", "module": "browser", "confidence": 0.98}

        # 4g. Search Result Reading Requests (B26-B40)
        res_read_patterns = (
            "read the search result", "read search result", "read search results", "read the search results",
            "read the results", "read results", "read all results", "read the top results",
            "show me the top five results", "show me the top 5 results", "show top five results", "show top 5 results",
            "read this result", "read the result", "read result", "read the selected result", "read selected result",
            "tell me what the result says", "read the information from that result", "read the answer shown in the search",
            "read the description below the result", "read the relevant information", "tell me the answer from the live search",
            "read the answer", "read answer", "what does the result say", "what does this result say",
            "explain what is written here", "read the content of that website"
        )
        m_num_res = re.search(r"\b(?:read|explain|summarize|summary of)\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|#?1|#?2|#?3|#?4|#?5|one|two|three|four|five)\s+(?:search\s+)?result\b", command)
        m_res_num = re.search(r"\b(?:read|explain|summarize)\s+(?:search\s+)?result\s+(?:number\s+)?([0-9#a-z]+)\b", command)
        if m_num_res or m_res_num or any(command == p or command.startswith(p + " ") for p in res_read_patterns):
            target_r = 1
            num_key = m_num_res.group(1) if m_num_res else (m_res_num.group(1) if m_res_num else "")
            num_lookup = {"first": 1, "1st": 1, "1": 1, "#1": 1, "one": 1, "second": 2, "2nd": 2, "2": 2, "#2": 2, "two": 2, "third": 3, "3rd": 3, "3": 3, "#3": 3, "three": 3, "fourth": 4, "4th": 4, "4": 4, "#4": 4, "four": 4, "fifth": 5, "5th": 5, "5": 5, "#5": 5, "five": 5}
            if num_key in num_lookup:
                target_r = num_lookup[num_key]
            read_all = any(command == p for p in ("read the results", "read results", "read search results", "read the search results", "read all results", "read the top results"))
            is_summary = "summarize" in command or "summary" in command
            return {"intent": "read_search_result", "module": "reading", "result_number": target_r, "read_all": read_all, "summarize": is_summary, "confidence": 0.95}

        # 5. Headline Reading Commands (C41-C60)
        headline_phrases = {
            "read headline", "read the headline", "read top headline", "read top headlines", "read today's headline", "read todays headline",
            "tell me the headline", "tell me today's headline", "tell me todays headline", "what is the headline", "what's the headline",
            "read headlines", "read the headlines", "read latest headlines", "read the latest headlines",
            "read today's news headlines", "read todays news headlines", "tell me the top headlines", "tell me top headlines",
            "tell me today's headlines", "tell me todays headlines",
            "read the top four headlines", "read top four headlines", "what are the headlines on this page", "what are the headlines here",
            "read the news titles", "read news titles", "tell me the latest news", "read the latest news from this website",
            "read the main news stories", "what are the important news stories", "give me the top news headlines",
            "read the news articles' titles", "read news article titles", "tell me what's happening in the news",
            "read the latest four news stories", "find the main headlines and read them", "read the current headlines from this news site",
            "read current headlines from this news site", "what are the four important headlines here", "read the news section",
            "give me the top news", "give me the news", "read the news",
            "read page headlines", "read headlines on this page", "read the headlines here",
            "read headlines from this page", "read current headlines",
            "read current page headlines", "read current page headline",
            "read the headline of this page", "read headline of this page", "read the headlines of this page", "read headlines of this page",
            "read headline on this page", "read the headline on this page", "read the headline here",
            "read all headlines", "read all the headlines",
            "समाचार पढ्नुहोस्", "मुख्य समाचार सुनाउनुहोस्", "ताजा समाचार के छ", "हेडलाइन पढ्नुहोस्", "हेडलाइनहरू पढ्नुहोस्", "यस पृष्ठका हेडलाइनहरू पढ्नुहोस्"
        }
        if (
            command in headline_phrases
            or re.search(r"\b(?:read|tell me|give me|what are|show|find)\s+(?:the\s+)?(?:top\s+|latest\s+|today\S*\s+|current\s+|main\s+|current\s+page\s+)?(?:four\s+|4\s+)?(?:news\s+)?(?:headlines?|stories|articles? titles?|titles?|news)(?:\s+(?:on|of|from|in)\s+(?:this|the|current)\s+page)?\b", command)
            or any(command == p or command.startswith(p + " ") for p in ("read headline", "read the headline", "read headlines", "read the headlines", "read current page headlines", "read the headline of this page", "tell me the headline", "tell me today's headline", "tell me the top headlines", "read the top four headlines", "read all headlines"))
        ):
            if command in {"read all headlines", "read all the headlines"}:
                return {"intent": "read_all_headlines", "module": "reading", "confidence": 0.98}
            return {"intent": "read_headlines", "module": "reading", "confidence": 0.95}

        # 5b. Live Page / Article Reading & Summarization Commands (A1-A25)
        page_read_phrases = {
            "read this page", "read the page", "read page", "read current page", "read the current page",
            "read this website", "read the website", "read this webpage", "read the webpage",
            "read the whole page", "read whole page", "read everything on this page", "read everything on the page",
            "read the content here", "read content here", "read what's written here", "read whats written here",
            "tell me what this page says", "what does this page say", "what is written on this website", "what is written on this page",
            "go through this page", "read the information on this page", "read the article", "read this article",
            "read the full article", "read full article", "read the content of this article", "read this for me",
            "can you read this", "please read this page aloud", "read the website aloud", "read this page aloud",
            "start reading this page", "continue reading the page", "continue reading this page", "read the remaining content",
            "read from the beginning", "read the important information on this page", "give me the information written here",
            "summarize this page", "summarize the page", "summarize page",
            "summarize this article", "summarize the article", "summarize article",
            "what is on this page", "give me the summary",
            "यो पृष्ठ पढ्नुहोस्", "यो समाचार विस्तृतमा पढ्नुहोस्", "यो लेख पढ्नुहोस्", "यसमा के लेखिएको छ"
        }
        if (
            command in page_read_phrases
            or any(command == p or command.startswith(p + " ") for p in ("read this page", "read the current page", "read current page", "summarize this page", "read this article", "summarize this article", "tell me what this page says", "what does this page say", "read the page", "read the article", "read this website", "read the website"))
        ):
            is_summary = "summarize" in command or "summary" in command
            return {"intent": "read_current_page", "module": "reading", "summarize": is_summary, "confidence": 0.95}

        # 5c. Follow-up & Specific Headline Commands
        if command in {
            "read the next headline", "read next headline", "next headline",
            "read the following headline", "अर्को हेडलाइन पढ्नुहोस्",
        }:
            return {"intent": "next_headline", "module": "reading", "confidence": 0.98}

        ORDINAL_HEADLINE_MAP = {
            "first": 1, "1st": 1, "one": 1, "1": 1, "#1": 1, "पहिलो": 1,
            "second": 2, "2nd": 2, "two": 2, "2": 2, "#2": 2, "दोस्रो": 2,
            "third": 3, "3rd": 3, "three": 3, "3": 3, "#3": 3, "तेस्रो": 3,
            "fourth": 4, "4th": 4, "four": 4, "4": 4, "#4": 4, "चौथो": 4,
            "fifth": 5, "5th": 5, "five": 5, "5": 5, "#5": 5, "पाँचौँ": 5,
        }
        # A. Read specific headline (e.g. "read the second headline", "read the first headline again", "read headline 2")
        m_hl = re.search(
            r"\b(?:read|speak|tell me)\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\s+(?:headline|one)(?:\s+again)?\b",
            command,
        )
        m_hl_num = re.search(
            r"\b(?:read|speak|tell me)\s+headline\s+(?:number\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)(?:\s+again)?\b",
            command,
        )
        m_hl_ne = re.search(
            r"\b(पहिलो|दोस्रो|तेस्रो|चौथो|पाँचौँ)\s+(?:हेडलाइन|समाचार)\s*(?:पढ्नुहोस्|सुनाउनुहोस्|फेरि\s*सुनाउनुहोस्|फेरि\s*पढ्नुहोस्)?\b",
            command,
        )
        if m_hl or m_hl_num or m_hl_ne:
            h_str = m_hl.group(1) if m_hl else (m_hl_num.group(1) if m_hl_num else m_hl_ne.group(1))
            return {
                "intent": "read_specific_headline",
                "module": "reading",
                "headline_number": ORDINAL_HEADLINE_MAP.get(h_str, 1),
                "confidence": 0.98,
            }

        # B. Open specific headline (e.g. "open the third headline", "open headline 3")
        m_open_hl = re.search(
            r"\bopen\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\s+(?:headline|article|news|story)\b",
            command,
        )
        m_open_hl2 = re.search(
            r"\bopen\s+headline\s+(?:number\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\b",
            command,
        )
        m_open_hl_ne = re.search(
            r"\b(पहिलो|दोस्रो|तेस्रो|चौथो|पाँचौँ)\s+(?:हेडलाइन|समाचार)\s*(?:खोल्नुहोस्|खोल)\b",
            command,
        )
        if m_open_hl or m_open_hl2 or m_open_hl_ne:
            h_str = m_open_hl.group(1) if m_open_hl else (m_open_hl2.group(1) if m_open_hl2 else m_open_hl_ne.group(1))
            return {
                "intent": "open_specific_headline",
                "module": "reading",
                "headline_number": ORDINAL_HEADLINE_MAP.get(h_str, 1),
                "confidence": 0.98,
            }

        # C. Headline details & summarization (e.g. "give me more details about the first headline", "summarize the first headline", "tell me more about headline 2")
        m_hl_det = re.search(
            r"\b(?:give me\s+)?(?:more\s+)?details\s+(?:about|on)\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\s+headline\b",
            command,
        )
        m_hl_det2 = re.search(
            r"\btell me\s+more\s+(?:about|on)\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\s+headline\b",
            command,
        )
        m_hl_det3 = re.search(
            r"\b(?:more\s+)?details\s+(?:about|on)\s+headline\s+(?:number\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\b",
            command,
        )
        m_hl_sum = re.search(
            r"\b(?:summarize|summary\s+of)\s+(?:the\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\s+headline\b",
            command,
        )
        m_hl_sum2 = re.search(
            r"\b(?:summarize|summary\s+of)\s+headline\s+(?:number\s+)?(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|four|five|1|2|3|4|5)\b",
            command,
        )
        m_hl_det_ne = re.search(
            r"\b(पहिलो|दोस्रो|तेस्रो|चौथो|पाँचौँ)\s+(?:हेडलाइन|समाचार)\s*(?:को\s+बारेमा\s+बताउनुहोस्|विस्तृतमा\s+बताउनुहोस्|को\s+सारांश\s+दिनुहोस्)\b",
            command,
        )
        if m_hl_det or m_hl_det2 or m_hl_det3 or m_hl_sum or m_hl_sum2 or m_hl_det_ne:
            h_str = (
                m_hl_det.group(1) if m_hl_det
                else (m_hl_det2.group(1) if m_hl_det2
                else (m_hl_det3.group(1) if m_hl_det3
                else (m_hl_sum.group(1) if m_hl_sum
                else (m_hl_sum2.group(1) if m_hl_sum2
                else m_hl_det_ne.group(1)))))
            )
            return {
                "intent": "headline_details",
                "module": "reading",
                "headline_number": ORDINAL_HEADLINE_MAP.get(h_str, 1),
                "is_summary": bool(m_hl_sum or m_hl_sum2 or "सारांश" in command),
                "confidence": 0.98,
            }

        if command in {"open first news article", "open the first news article", "read full article", "read the full article", "यो समाचार विस्तृतमा पढ्नुहोस्"}:
            return {"intent": "open_news_article", "module": "reading", "confidence": 0.95}

        # 6. Specific Site News Navigation (e.g. "open Kantipur News")
        KNOWN_NEWS_SITES = {"kantipur", "ekantipur", "onlinekhabar", "online khabar", "setopati", "ratopati", "bbc", "cnn", "himalayan times", "nagorik", "annapurna"}
        m_news_open = re.search(r"^(?:open|launch|go to)\s+(.+?)\s+news$", command)
        m_news_ne = re.search(r"^(.+?)\s+समाचार\s*(?:खोल्नुहोस्|हेर)?$", command)
        if m_news_open or m_news_ne:
            site_raw = (m_news_open.group(1) if m_news_open else m_news_ne.group(1)).strip().lower()
            site_name = re.sub(r"^(?:in|on|at|for)\s+", "", site_raw).strip()
            if site_name in KNOWN_NEWS_SITES:
                return {"intent": "open_news_site", "module": "reading", "site": site_name, "confidence": 0.9}

        # 7. Dedicated YouTube Automation Intent Routing (when YouTube is explicit or exclusively active)
        if self.context.active_platform == "youtube" or any(w in command for w in ("youtube", "युट्युब")):
            # If user explicitly requested Google search while on YouTube, let it fall through
            is_explicit_google = "on google" in command or "in google" in command
            if not is_explicit_google:
                m_yt_s = re.search(r"^(?:search\s+(?:on\s+)?youtube\s+for|search\s+youtube(?:\s+for)?|play\s+on\s+youtube|search\s+for|search)\s+(.+)", command)
                m_yt_s2 = re.search(r"^search\s+(.+?)\s+(?:on|in)\s+youtube$", command)
                if (m_yt_s or m_yt_s2) and "word" not in command and "excel" not in command and not any(command == p for p in ("play", "pause", "play video", "pause video", "next video", "previous video")):
                    q_yt = (m_yt_s.group(1) if m_yt_s else m_yt_s2.group(1)).strip()
                    return {"intent": "youtube_search", "module": "youtube", "query": q_yt, "confidence": 0.95}

            if command in {"open youtube", "launch youtube", "go to youtube", "open youtube homepage", "open youtube home page", "go to youtube homepage", "go to youtube home", "युट्युब खोल्नुहोस्"}:
                self.context.set_active_platform("youtube")
                return {"intent": "open_youtube", "module": "youtube", "confidence": 1.0}

            if command in {"open youtube shorts", "open shorts", "watch shorts", "युट्युब सर्ट्स खोल"}:
                self.context.set_active_platform("youtube")
                return {"intent": "open_youtube_shorts", "module": "youtube", "confidence": 0.95}

            if command in {"play video", "pause video", "toggle playback", "play", "pause", "resume video", "भिडियो चलाउनुहोस्", "भिडियो रोक्नुहोस्"}:
                return {"intent": "youtube_play_pause", "module": "youtube", "confidence": 0.95}

            if command in {"next video", "play next video", "skip video", "अर्को भिडियो चलाउनुहोस्"}:
                return {"intent": "youtube_next", "module": "youtube", "confidence": 0.95}

            if command in {"previous video", "play previous video", "अघिल्लो भिडियो लगाउ"}:
                return {"intent": "youtube_previous", "module": "youtube", "confidence": 0.95}

            if command in {"like this video", "like video", "thumbs up", "भिडियो लाइक गर्नुहोस्"}:
                return {"intent": "youtube_like", "module": "youtube", "confidence": 0.95}

            if command in {"dislike video", "thumbs down"}:
                return {"intent": "youtube_dislike", "module": "youtube", "confidence": 0.95}

            if command in {"subscribe", "subscribe to channel", "hit subscribe", "च्यानल सब्सक्राइब गर्नुहोस्"}:
                return {"intent": "youtube_subscribe", "module": "youtube", "confidence": 0.95}

            if command in {"captions", "toggle captions", "turn on captions", "turn off captions", "subtitles", "क्याप्सन खोल्नुहोस्"}:
                return {"intent": "youtube_captions", "module": "youtube", "confidence": 0.95}

            if command in {"mute video", "mute youtube", "mute", "आवाज बन्द गर्नुहोस्"}:
                return {"intent": "youtube_mute", "module": "youtube", "confidence": 0.95}

            if command in {"unmute video", "unmute youtube", "unmute", "आवाज खोल्नुहोस्"}:
                return {"intent": "youtube_unmute", "module": "youtube", "confidence": 0.95}

            if command in {"comment on this video", "leave a comment", "कमेन्ट लेख्नुहोस्"}:
                return {"intent": "youtube_start_comment", "module": "youtube", "confidence": 0.95}

            if command.startswith("my comment is ") or command.startswith("type comment "):
                c_text = re.sub(r"^(?:my comment is|type comment)\s+", "", command).strip()
                return {"intent": "youtube_set_comment", "module": "youtube", "text": c_text, "confidence": 0.9}

            if command in {"upload video", "upload a video to youtube", "start video upload"}:
                return {"intent": "youtube_start_upload", "module": "youtube", "confidence": 0.95}

        # 8. Microsoft Word Intent Routing
        # Global File Explorer & Close Word commands must never be swallowed by Word dictation
        if command in {
            "open file explorer", "open file folders", "open file folder",
            "open files", "open folders", "open explorer", "launch file explorer",
        }:
            return {"intent": "open_app_or_site", "module": "launcher", "target": "file explorer", "confidence": 0.99}

        if command in {
            "close word", "close microsoft word", "close ms word",
            "exit word", "exit microsoft word", "quit word", "quit microsoft word",
        }:
            return {"intent": "word_close", "module": "word", "confidence": 0.99}

        is_word_active = (self.context.active_platform == "word")
        try:
            from .service_manager import SERVICE_MANAGER, SERVICE_WORD
            if SERVICE_MANAGER.active_service == SERVICE_WORD:
                is_word_active = True
        except Exception:
            pass

        # -----------------------------------------------------
        # 1b. Microsoft Notepad Active Workflow (isolated from Word & Search)
        # -----------------------------------------------------
        if (getattr(self.context, "active_platform", "") or "").lower() == "notepad":
            is_explicit_switch = bool(re.match(
                r"^(?:please\s+)?(?:open|launch|go\s+to|switch\s+to|visit)\s+(?:word|microsoft\s+word|excel|youtube|facebook|instagram|tiktok|gmail|google|calculator|calc|chrome)\b",
                command,
            ))
            if not is_explicit_switch:
                return {"intent": "notepad_command", "module": "notepad", "confidence": 0.96}

        word_keywords = (
            "word", "document", "डकुमेन्ट", "असाइनमेन्ट", "type my assignment",
            "dictate", "dictation", "paragraph", "heading", "bold", "italic",
            "underline", "proofread", "paraphrase", "write something", "report",
            "polished mode", "professional mode", "verbatim mode"
        )
        is_non_word_app_cmd = bool(re.match(
            r"^(?:please\s+)?(?:open|launch|go\s+to|switch\s+to|search|close\s+(?:tab|browser))\b",
            command,
        )) and not any(w in command for w in ("word", "document", "existing", "new document", "blank document"))
        if any(w in command for w in word_keywords) or (is_word_active and not is_non_word_app_cmd):
            if any(command == p for p in (
                "open word", "launch word", "open microsoft word", "start microsoft word",
                "start word", "open ms word", "launch microsoft word", "launch ms word", "start ms word",
                "वर्ड खोल्नुहोस्",
                "create new word document", "open a new word document", "open new word document",
                "open a word document", "new word file", "create document",
                "i want to write something", "let's create a document", "let us create a document",
                "i need to work on my report", "open my writing application"
            )):
                self.context.set_active_platform("word")
                return {"intent": "word_open_new", "module": "word", "confidence": 0.95}

            if any(command == p for p in (
                "continue my document", "continue document", "resume my document", "resume document",
                "continue dictation", "resume dictation", "back to word", "back to my document",
                "return to word", "go back to my report", "resume my report", "continue my report"
            )):
                self.context.set_active_platform("word")
                return {"intent": "resume_word_document", "module": "word", "confidence": 0.95}

            m_wsave = re.search(r"^(?:save\s+(?:word\s+)?(?:document|file)\s+as|save\s+file\s+as|save\s+as)\s+(.+)", command)
            if m_wsave:
                return {"intent": "word_save_as", "module": "word", "filename": m_wsave.group(1).strip(), "confidence": 0.95}

            if any(command == p for p in ("save document", "save my file", "save word file", "save this document", "डकुमेन्ट सेभ गर्नुहोस्")):
                return {"intent": "word_save", "module": "word", "confidence": 0.95}

            if any(command == p for p in ("read document", "read document aloud", "read my document", "डकुमेन्ट पढेर सुनाउनुहोस्")):
                return {"intent": "word_read", "module": "word", "confidence": 0.95}

            m_wtype = re.search(r"^(?:type|write|dictate|type the following)\s+(.+)", command)
            if m_wtype:
                return {"intent": "word_type", "module": "word", "text": m_wtype.group(1).strip(), "confidence": 0.9}

            if any(fmt in command for fmt in (
                "make it bold", "bold text", "make it italic", "underline text",
                "make it a heading", "make this a heading", "heading 1", "heading 2",
                "add bullet points", "bulleted list", "clear formatting"
            )):
                return {"intent": "word_format", "module": "word", "format": command, "confidence": 0.9}

            if is_word_active:
                return {"intent": "word_turn", "module": "word", "text": command, "confidence": 0.9}

        # 9. Microsoft Excel Intent Routing
        is_excel_active = False
        try:
            from .service_manager import SERVICE_MANAGER, SERVICE_EXCEL
            if SERVICE_MANAGER.active_service == SERVICE_EXCEL:
                is_excel_active = True
        except Exception:
            pass

        if any(w in command for w in ("excel", "spreadsheet", "workbook", "cell", "sheet", "एक्सेल", "स्प्रेडसिट")) or self.context.active_platform == "excel" or is_excel_active:
            if command in {"open excel", "launch excel", "open microsoft excel", "एक्सेल खोल्नुहोस्", "create new spreadsheet", "create spreadsheet"}:
                self.context.set_active_platform("excel")
                return {"intent": "excel_open_new", "module": "excel", "confidence": 0.95}

            m_set_cell = re.search(r"^(?:set\s+cell|put|enter|write)\s+(?:cell\s+)?([a-z]{1,3}\d{1,7})\s+(?:to|with|value)?\s*(.+)", command, re.I)
            m_set_val = re.search(r"^(?:put|enter|write)\s+(.+?)\s+in(?:to)?\s+cell\s+([a-z]{1,3}\d{1,7})", command, re.I)
            if m_set_cell:
                return {"intent": "excel_set_cell", "module": "excel", "cell": m_set_cell.group(1).upper(), "value": m_set_cell.group(2).strip(), "confidence": 0.95}
            if m_set_val:
                return {"intent": "excel_set_cell", "module": "excel", "cell": m_set_val.group(2).upper(), "value": m_set_val.group(1).strip(), "confidence": 0.95}

            m_read_cell = re.search(r"^(?:read\s+cell|what\s+is\s+in\s+cell|get\s+cell)\s+([a-z]{1,3}\d{1,7})", command, re.I)
            if m_read_cell:
                return {"intent": "excel_get_cell", "module": "excel", "cell": m_read_cell.group(1).upper(), "confidence": 0.95}

            if command in {"read selected cells", "what is selected in excel", "सेलेक्ट भएको सेल पढ्नुहोस्"}:
                return {"intent": "excel_read_selected", "module": "excel", "confidence": 0.95}

            m_formula = re.search(r"^(?:insert\s+formula|calculate|add\s+formula)\s+(.+?)(?:\s+in\s+cell\s+([a-z]{1,3}\d{1,7}))?$", command, re.I)
            if m_formula:
                f_text = m_formula.group(1).strip()
                c_target = m_formula.group(2).upper() if m_formula.group(2) else "A1"
                return {"intent": "excel_insert_formula", "module": "excel", "formula": f_text, "cell": c_target, "confidence": 0.9}

            m_esave = re.search(r"^(?:save\s+(?:excel|spreadsheet)\s+as|save\s+workbook\s+as)\s+(.+)", command)
            if m_esave:
                return {"intent": "excel_save_as", "module": "excel", "filename": m_esave.group(1).strip(), "confidence": 0.95}

            if command in {"save spreadsheet", "save excel file", "save workbook", "स्प्रेडसिट सेभ गर्नुहोस्"}:
                return {"intent": "excel_save", "module": "excel", "confidence": 0.95}

            if is_excel_active or self.context.active_platform == "excel":
                return {"intent": "excel_turn", "module": "excel", "text": command, "confidence": 0.9}

        # 10. Gmail Intent Routing
        is_email_edit = any(command.startswith(p) for p in (
            "change recipient", "update recipient", "set recipient", "recipient is", "send to ",
            "change subject", "update subject", "set subject", "subject is", "the subject is", "email subject is",
            "change body", "update body", "change message", "update message", "email body is", "the body is", "body is", "write body",
            "add attachment", "attach file", "remove attachment", "delete attachment",
            "continue my email", "continue email", "resume email", "resume my email",
            "continue draft", "resume draft", "review draft", "read draft", "read it again",
            "cancel email", "discard email", "discard draft", "cancel draft",
        ))
        if is_email_edit or any(w in command for w in ("gmail", "email", "mail", "जिमेल", "इमेल")) or self.context.active_platform == "gmail":
            # Resumption of draft
            if any(p in command for p in (
                "continue my email", "continue email", "resume email", "resume my email",
                "resume my email draft", "continue my draft", "continue draft", "resume draft",
                "go back to my email", "go back to email", "continue drafting",
                "इमेल जारी राख्नुहोस्", "ड्राफ्ट जारी राख्नुहोस्"
            )):
                self.context.set_active_platform("gmail")
                return {"intent": "resume_email_draft", "module": "gmail", "confidence": 0.98}

            # Cancel / Discard
            if command in {"cancel email", "discard email", "discard draft", "cancel draft", "delete draft", "इमेल रद्द गर्नुहोस्"}:
                return {"intent": "gmail_cancel_draft", "module": "gmail", "confidence": 0.95}

            # Review draft
            if command in {"read draft", "review draft", "read it again", "read the email", "review email", "what is my draft", "read email draft", "ड्राफ्ट पढ्नुहोस्"}:
                return {"intent": "gmail_review_draft", "module": "gmail", "confidence": 0.95}

            # Send email
            if command in {"send email", "send the email", "send it", "send now", "confirm and send", "इमेल पठाउनुहोस्"}:
                return {"intent": "gmail_request_send", "module": "gmail", "confidence": 0.95}

            # Open / Inbox
            if command in {"open gmail", "launch gmail", "go to gmail", "जिमेल खोल्नुहोस्"}:
                self.context.set_active_platform("gmail")
                return {"intent": "gmail_open", "module": "gmail", "confidence": 0.95}

            if command in {"check my emails", "read incoming emails", "open inbox", "इमेलहरू चेक गर"}:
                return {"intent": "gmail_read_inbox", "module": "gmail", "confidence": 0.95}

            # Search emails
            m_mail_search = re.search(r"^(?:search|find)\s+(?:emails?|messages?)\s+(?:for\s+)?(.+)", command)
            if m_mail_search:
                return {"intent": "gmail_search", "module": "gmail", "query": m_mail_search.group(1).strip(), "confidence": 0.95}

            # Compose
            m_mail_to = re.search(r"^(?:compose\s+(?:an?\s+)?email(?:\s+to)?|send\s+(?:an?\s+)?email\s+to|write\s+(?:an?\s+)?email\s+to)\s+(.+)", command)
            if m_mail_to:
                self.context.set_active_platform("gmail")
                rec_val = re.sub(r"^to\s+", "", m_mail_to.group(1)).strip()
                return {"intent": "gmail_start_compose", "module": "gmail", "recipient": rec_val, "confidence": 0.9}

            if command in {"compose an email", "send an email", "write an email", "नयाँ इमेल लेख्नुहोस्"}:
                self.context.set_active_platform("gmail")
                return {"intent": "gmail_start_compose", "module": "gmail", "recipient": "", "confidence": 0.9}

            # Recipient
            m_change_rec = re.search(r"^(?:change|update|set|modify)\s+recipient\s+(?:to\s+)?(.+)", command)
            if m_change_rec:
                return {"intent": "gmail_change_recipient", "module": "gmail", "recipient": m_change_rec.group(1).strip(), "confidence": 0.95}

            if command.startswith("recipient is ") or command.startswith("send to "):
                rec = re.sub(r"^(?:recipient is|send to)\s+", "", command).strip()
                return {"intent": "gmail_set_recipient", "module": "gmail", "recipient": rec, "confidence": 0.9}

            # Subject
            m_change_subj = re.search(r"^(?:change|update|set|modify)\s+subject\s+(?:to\s+)?(.+)", command)
            if m_change_subj:
                return {"intent": "gmail_change_subject", "module": "gmail", "subject": m_change_subj.group(1).strip(), "confidence": 0.95}

            if re.search(r"^(?:the\s+)?(?:email\s+)?subject\s+is\s+", command):
                subj = re.sub(r"^(?:the\s+)?(?:email\s+)?subject\s+is\s+", "", command).strip()
                return {"intent": "gmail_set_subject", "module": "gmail", "subject": subj, "confidence": 0.9}

            # Body
            m_change_bdy = re.search(r"^(?:change|update|set|modify)\s+(?:body|message|content)\s+(?:to\s+)?(.+)", command)
            if m_change_bdy:
                return {"intent": "gmail_change_body", "module": "gmail", "body": m_change_bdy.group(1).strip(), "confidence": 0.95}

            if re.search(r"^(?:the\s+)?(?:email\s+)?body\s+is\s+|^write\s+body\s+", command):
                body = re.sub(r"^(?:the\s+)?(?:email\s+)?body\s+is\s+|^write\s+body\s+", "", command).strip()
                return {"intent": "gmail_set_body", "module": "gmail", "body": body, "confidence": 0.9}

            # Attachment
            if command in {"remove attachment", "delete attachment", "clear attachment", "no attachment"}:
                return {"intent": "gmail_remove_attachment", "module": "gmail", "confidence": 0.95}

            m_add_att = re.search(r"^(?:add\s+attachment|attach\s+file|attach)\s+(.+)", command)
            if m_add_att:
                return {"intent": "gmail_add_attachment", "module": "gmail", "attachment": m_add_att.group(1).strip(), "confidence": 0.95}

            if command.startswith("attach file ") or command.startswith("add attachment "):
                att = re.sub(r"^(?:attach file|add attachment)\s+", "", command).strip()
                return {"intent": "gmail_set_attachment", "module": "gmail", "attachment": att, "confidence": 0.9}

        # 11. WhatsApp Web & Desktop Intent Routing
        is_whatsapp_active = False
        try:
            from .service_manager import SERVICE_MANAGER, SERVICE_WHATSAPP
            if SERVICE_MANAGER.active_service == SERVICE_WHATSAPP:
                is_whatsapp_active = True
        except Exception:
            pass

        # Guard: general search commands should NEVER trigger WhatsApp
        is_search_query = (
            bool(re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?)\s*", command))
            and not any(command.startswith(p) for p in ("find contact", "search contact", "search whatsapp", "search in whatsapp", "search chat"))
            and not bool(re.match(r"^(?:find|search)\s+.+\s+on\s+whatsapp$", command))
        )

        whatsapp_keywords = ("whatsapp", "ह्वाट्सएप")
        has_whatsapp_word = any(w in command for w in whatsapp_keywords)
        whatsapp_trigger = (
            not is_search_query
            and (
                has_whatsapp_word
                or self.context.active_platform == "whatsapp"
                or is_whatsapp_active
                or bool(re.search(r"^open\s+.+\s+(?:message\s*box|chat)$", command))
                or bool(re.search(r"^open\s+(?:chat|message\s*box)\s+with\s+", command))
            )
        )

        if whatsapp_trigger:
            # Resumption
            if any(p in command for p in (
                "continue whatsapp", "resume whatsapp", "back to whatsapp", "continue my whatsapp",
                "resume my whatsapp", "back to my chat", "return to whatsapp", "continue chat"
            )):
                self.context.set_active_platform("whatsapp")
                return {"intent": "resume_whatsapp_conversation", "module": "whatsapp", "confidence": 0.98}

            # Open WhatsApp
            if command in {
                "open whatsapp", "launch whatsapp", "start whatsapp", "open web whatsapp",
                "open whatsapp web", "open whatsapp desktop", "whatsapp desktop",
                "launch whatsapp desktop", "ह्वाट्सएप खोल्नुहोस्", "ह्वाट्सएप वेब खोल्नुहोस्"
            }:
                self.context.set_active_platform("whatsapp")
                is_desktop = "desktop" in command
                return {"intent": "whatsapp_open", "module": "whatsapp", "desktop": is_desktop, "confidence": 0.95}

            # Call controls (end call / hang up)
            if command in {"end call", "hang up", "terminate call", "disconnect call", "cut call", "stop call", "कल काट्नुहोस्"}:
                return {"intent": "whatsapp_end_call", "module": "whatsapp", "confidence": 0.95}

            # Voice calls
            if any(p in command for p in ("voice call", "call on whatsapp", "whatsapp call", "start call", "make a call")) or (command.startswith("call ") and (has_whatsapp_word or is_whatsapp_active)):
                m_call = re.search(r"^(?:make\s+a\s+)?(?:voice\s+)?call(?:\s+to)?\s+(.+?)(?:\s+on\s+whatsapp)?$", command)
                contact = m_call.group(1).strip() if m_call else ""
                contact = re.sub(r"\s+on\s+whatsapp$", "", contact).strip()
                return {"intent": "whatsapp_call", "module": "whatsapp", "contact": contact, "confidence": 0.95}

            # Send voice message
            if any(p in command for p in ("send voice message", "record voice message", "send audio message", "voice message to", "voice note")):
                m_vm = re.search(r"^(?:send\s+)?(?:a\s+)?voice\s+(?:message|note)(?:\s+to\s+)?(.+)?", command)
                contact = m_vm.group(1).strip() if m_vm and m_vm.group(1) else ""
                contact = re.sub(r"\s+on\s+whatsapp$", "", contact).strip()
                return {"intent": "whatsapp_voice_message", "module": "whatsapp", "contact": contact, "confidence": 0.95}

            # Send attachment
            m_wa_att = re.search(r"^(?:send\s+attachment|attach\s+file|send\s+file|attach)\s+(.+?)(?:\s+to\s+(.+))?$", command)
            if m_wa_att and (has_whatsapp_word or is_whatsapp_active or command.startswith("send attachment") or command.startswith("attach file")):
                filepath = m_wa_att.group(1).strip()
                contact = m_wa_att.group(2).strip() if m_wa_att.group(2) else ""
                return {"intent": "whatsapp_attach", "module": "whatsapp", "filepath": filepath, "contact": contact, "confidence": 0.92}

            # Send text message to contact
            m_send_wa = re.search(
                r"^(?:(?:i\s+want\s+to\s+)?send\s+(?:a\s+)?(?:whatsapp\s+)?message\s+to|message|text)\s+([a-zA-Z0-9_\s]+?)(?:\s+(?:saying|that|:|\s+message\s+is\s+)\s*(.*))?$",
                command,
            )
            if m_send_wa and (has_whatsapp_word or command.startswith("send message to") or command.startswith("send a message to") or command.startswith("i want to send message to") or command.startswith("i want to send a message to") or command.startswith("message ") or is_whatsapp_active):
                contact = m_send_wa.group(1).strip()
                msg_body = m_send_wa.group(2).strip() if m_send_wa.group(2) else ""
                return {"intent": "whatsapp_send_message", "module": "whatsapp", "contact": contact, "message": msg_body, "confidence": 0.95}

            # Search contact or open chat / message box
            m_wa_contact = re.search(
                r"^(?:find\s+contact|search\s+contact|open\s+chat\s+with|chat\s+with|open\s+(?:the\s+)?(?:chat|message\s*box)\s+(?:with|for)\s+|find\s+([a-zA-Z0-9_\s]+?)\s+on\s+whatsapp$|open\s+([a-zA-Z0-9_\s]+?)\s+(?:message\s*box|chat)$)\s*(.*)",
                command,
            )
            if m_wa_contact:
                target_contact = m_wa_contact.group(1) or m_wa_contact.group(2) or ""
                target_contact = re.sub(r"\s+(?:message\s*box|chat)$", "", target_contact, flags=re.I).strip()
                if target_contact:
                    return {"intent": "whatsapp_search_contact", "module": "whatsapp", "contact": target_contact, "confidence": 0.95}

            # If WhatsApp is currently active, all contextual follow-ups route to whatsapp_turn (only if not a general search)
            if not is_search_query and (is_whatsapp_active or self.context.active_platform == "whatsapp"):
                return {"intent": "whatsapp_turn", "module": "whatsapp", "text": command, "confidence": 0.9}

        # 12. Generic "open ..." → app or website routing
        m_open_generic = re.search(r"^(?:open|launch|start|run)\s+(?:the\s+)?(.+)", command)
        if m_open_generic and not any(w in command for w in ("result", "link", "search", "headline", "comment", "video", "reel", "short")):
            target = m_open_generic.group(1).strip()
            # Known web domains → open as website
            if re.search(r"\.(com|org|edu|np|net|io|gov|co)\b", target) or target.startswith("http"):
                return {"intent": "open_website", "module": "browser", "site": target, "confidence": 0.9}
            # Otherwise route to the smart app/site dispatcher
            return {"intent": "open_app_or_site", "module": "launcher", "target": target, "confidence": 0.9}

        # 12b. Specific Site / Platform Search (e.g. "search for Vivek Gupta in Facebook", "search Instagram for photos")
        m_site_search1 = re.match(
            r"^(?:please\s+)?(?:search|find|look\s+up)\s+(?:for\s+)?(.+?)\s+(?:on|in|inside)\s+(facebook|instagram|youtube|tiktok|linkedin|reddit|wikipedia|twitter|x)$",
            command,
        )
        if m_site_search1:
            q_clean = m_site_search1.group(1).strip()
            p_clean = m_site_search1.group(2).strip().lower()
            return {"intent": "site_search", "module": "browser", "site": p_clean, "query": q_clean, "confidence": 0.98}

        m_site_search2 = re.match(
            r"^(?:please\s+)?(?:search|find|look\s+up)\s+(facebook|instagram|youtube|tiktok|linkedin|reddit|wikipedia|twitter|x)\s+(?:for\s+)?(.+)$",
            command,
        )
        if m_site_search2:
            p_clean = m_site_search2.group(1).strip().lower()
            q_clean = m_site_search2.group(2).strip()
            return {"intent": "site_search", "module": "browser", "site": p_clean, "query": q_clean, "confidence": 0.98}

        # 13. Universal Web Search
        raw_trimmed = raw_command.strip()

        # Check explicit "find the official website of X" first
        m_official = re.match(
            r"^(?:please\s+)?(?:find|search(?:\s+for)?)\s+(?:the\s+)?official\s+website\s+(?:of|for)\s+(.+)$",
            raw_trimmed,
            re.IGNORECASE,
        )
        if m_official:
            entity = m_official.group(1).strip().rstrip(".,?!;:'\"")
            return {"intent": "web_search", "module": "search", "query": f"{entity} official website", "explicit_web": True, "confidence": 0.98}

        # Explicit instructions to search the web, search Google, or Google something
        m_explicit_web = re.match(
            r"^(?:please\s+)?(?:search(?:\s+(?:on|in|the))?\s+(?:web|internet|google)\s+(?:for)?|search\s+online\s+for|google|universal\s+web\s+search(?:\s+for)?|look\s+up\s+on\s+google)\s+(.+)$",
            raw_trimmed,
            re.IGNORECASE,
        )
        if m_explicit_web:
            q = m_explicit_web.group(1).strip().rstrip(".,?!;:'\"")
            return {"intent": "web_search", "module": "search", "query": q, "explicit_web": True, "confidence": 0.98}

        m_explicit_ne = re.search(r"^(.+?)\s*(?:गुगलमा खोज्नुहोस्|इन्टरनेटमा खोज्नुहोस्)$", raw_trimmed)
        if m_explicit_ne:
            q = m_explicit_ne.group(1).strip().rstrip(".,?!;:'\"")
            return {"intent": "web_search", "module": "search", "query": q, "explicit_web": True, "confidence": 0.98}

        # Incomplete search command (e.g. "search", "search for", "please search", "look up", "browse for")
        if re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|find|browse(?:\s+for)?|look\s+up)\s*$", raw_trimmed, re.IGNORECASE):
            return {"intent": "web_search", "module": "search", "query": "", "incomplete": True, "confidence": 0.99}

        # Generic search commands (e.g. "search Balen Shah", "search Python", "find travel videos")
        m_search = re.match(
            r"^(?:please\s+)?(?:search(?:\s+for)?|find|browse(?:\s+for)?|look\s+up)\s+(.+)$",
            raw_trimmed,
            re.IGNORECASE,
        )
        m_search_ne = re.search(r"^(.+?)\s*(?:खोज्नुहोस्|सर्च गर्नुहोस्|बारे खोज्नुहोस्)$", raw_trimmed)
        if m_search:
            q = m_search.group(1).strip().rstrip(".,?!;:'\"")
            if not q or q.lower() in ("for", "about"):
                return {"intent": "web_search", "module": "search", "query": "", "incomplete": True, "confidence": 0.99}
            return {"intent": "web_search", "module": "search", "query": q, "explicit_web": False, "confidence": 0.95}
        if m_search_ne:
            q = m_search_ne.group(1).strip().rstrip(".,?!;:'\"")
            return {"intent": "web_search", "module": "search", "query": q, "explicit_web": False, "confidence": 0.95}

        # 14. Conversational AI / General Knowledge (Questions: what, who, how, why, explain, compare, help, etc.)
        if any(command.startswith(prefix) for prefix in (
            "what is", "who is", "explain", "tell me about", "how does", "why is",
            "can you explain", "what do you know", "define", "give me an example",
            "compare", "summarize", "summarise", "translate", "help me", "can you help",
            "what are", "why does", "how can", "is it", "difference between",
        )):
            return {"intent": "conversational_ai", "module": "ai", "question": raw_command, "confidence": 0.95}
        if any(w in command for w in ("भनेको के हो", "व्याख्या गर्नुहोस्", "कस्तो हुन्छ", "किन हुन्छ", "उदाहरण", "बताउनुहोस्")):
            return {"intent": "conversational_ai", "module": "ai", "question": raw_command, "confidence": 0.95}

        # Fallback: Conversational AI / Open Query (greetings, jokes, open questions)
        return {"intent": "conversational_ai", "module": "ai", "question": raw_command.strip().rstrip(".,?!;:'\""), "confidence": 0.9}

    classify = classify_intent
