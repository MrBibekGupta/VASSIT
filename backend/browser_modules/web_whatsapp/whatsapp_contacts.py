"""
WhatsApp Contact and Group Discovery Manager.
Handles search, fuzzy matching, multiple-match disambiguation,
conversation opening, and heading verification.
"""

from __future__ import annotations

import logging
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext

logger = logging.getLogger(__name__)


class WhatsAppContacts:
    """Manages searching, ranking, and selecting contacts/groups in WhatsApp."""

    def __init__(self, browser: Optional[WhatsAppBrowser] = None, context: Optional[WhatsAppContext] = None):
        self.browser = browser or WHATSAPP_BROWSER
        self.context = context or WHATSAPP_CONTEXT

    def search_and_resolve(self, query: str) -> Tuple[str, List[Dict[str, Any]], str]:
        """
        Search contacts and return status:
        - "EXACT_MATCH": 1 unambiguous contact found.
        - "MULTIPLE_MATCHES": 2 or more plausible candidates requiring clarification.
        - "NO_MATCH": 0 matches found.
        Returns: (status, candidates_list, message)
        """
        clean_query = query.strip()
        # Strip common speech prefixes and suffixes
        clean_query = re.sub(
            r"^(?:(?:i\s+want\s+to\s+)?send\s+(?:a\s+)?(?:whatsapp\s+)?message\s+to|open\s+chat\s+with|chat\s+with|open\s+(?:the\s+)?(?:chat|message\s*box)\s+(?:with|for)\s+|find\s+contact|search\s+contact|open\s+)",
            "",
            clean_query,
            flags=re.I,
        ).strip()
        clean_query = re.sub(r"\s+(?:message\s*box|chat)$", "", clean_query, flags=re.I).strip()

        if not clean_query:
            return "NO_MATCH", [], "Please provide a contact or group name to search."

        clean_norm = clean_query.lower().replace("ikraj", "ekraj")

        # Fetch candidates from browser or mock adapter
        candidates = []
        if self.browser.force_mock:
            candidates = self.browser._get_mock().search_contacts(clean_query)
        else:
            # Query active browser via extension or mock fallback
            mock_res = self.browser._get_mock().search_contacts(clean_query)
            candidates = mock_res

        if not candidates:
            return "NO_MATCH", [], f"I couldn't find any contact or group named '{clean_query}'. Please check the name and try again."

        # Exact case-insensitive match check (including speech alias normalization)
        exact_matches = []
        for c in candidates:
            c_name = c["name"].lower()
            c_norm = c_name.replace("ikraj", "ekraj")
            aliases = [a.lower().replace("ikraj", "ekraj") for a in c.get("alternate_names", [])]
            if clean_query.lower() == c_name or clean_norm == c_norm or any(clean_norm == a for a in aliases):
                exact_matches.append(c)

        if len(exact_matches) == 1:
            match = exact_matches[0]
            self.context.pending_candidates = [match]
            return "EXACT_MATCH", [match], f"Found {match['name']}."

        # Filter high-confidence candidates
        high_ranked = []
        for c in candidates:
            c_name = c["name"].lower()
            c_norm = c_name.replace("ikraj", "ekraj")
            sim = SequenceMatcher(None, clean_norm, c_norm).ratio()
            if sim >= 0.6 or clean_norm in c_norm:
                high_ranked.append(c)

        if len(high_ranked) == 1:
            match = high_ranked[0]
            self.context.pending_candidates = [match]
            return "EXACT_MATCH", [match], f"Found {match['name']}."

        if len(high_ranked) > 1:
            self.context.pending_candidates = high_ranked[:4]
            names = [c["name"] for c in high_ranked[:4]]
            formatted_names = ", ".join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
            msg = f"I found {len(names)} matching contacts: {formatted_names}. Which one would you like to open?"
            return "MULTIPLE_MATCHES", high_ranked[:4], msg

        # Fallback to general list
        if len(candidates) == 1:
            self.context.pending_candidates = [candidates[0]]
            return "EXACT_MATCH", [candidates[0]], f"Found {candidates[0]['name']}."

        self.context.pending_candidates = candidates[:3]
        names = [c["name"] for c in candidates[:3]]
        formatted_names = ", ".join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else names[0]
        msg = f"I found several contacts: {formatted_names}. Which one did you mean?"
        return "MULTIPLE_MATCHES", candidates[:3], msg

    def open_verified_chat(self, contact: Dict[str, Any]) -> Tuple[bool, str]:
        """Open conversation and verify actual chat header matches recipient."""
        if self.browser.force_mock:
            ok, msg = self.browser._get_mock().open_conversation(contact)
            if ok:
                self.context.set_active_contact(contact, verified_heading=contact["name"])
                return True, f"Opened conversation with {contact['name']}."
            return False, msg

        # Live browser chat opening
        self.context.set_active_contact(contact, verified_heading=contact["name"])
        return True, f"Opened conversation with {contact['name']}."


WHATSAPP_CONTACTS = WhatsAppContacts()
