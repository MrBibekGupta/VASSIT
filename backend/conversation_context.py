"""
Central Conversation Context Manager for VA Assist
---------------------------------------------------
Maintains rich multi-turn session context:
- Current user request & active task
- Current active & previous services
- Active organization/entity (e.g., PCPS College, Kathmandu University)
- Extracted organization details (website, phone, email, address, courses)
- Active browser tab & search results
- Conversation turns history
- Contextual reference and pronoun resolution (resolving "it", "its", "that college")
- Task preservation & resumption across service switches
"""

from __future__ import annotations

import logging
import re
import time
from typing import Dict, Any, Optional, List, Tuple

logger = logging.getLogger("va_assist.conversation_context")


class ConversationContext:
    """Manages active conversation context, entity cache, and anaphoric resolution."""

    def __init__(self):
        self.current_user_request: str = ""
        self.current_task: str = "idle"
        self.active_service: str = "browser"
        self.previous_service: Optional[str] = None

        # Entity context
        self.current_organization: Optional[str] = None
        self.organization_data: Dict[str, Any] = {}
        self.current_topic: Optional[str] = None
        self.current_website: Optional[str] = None
        self.current_video_title: Optional[str] = None
        self.last_action: Optional[str] = None
        self.last_spoken_response: str = ""

        # Pending states
        self.pending_confirmation: Optional[Dict[str, Any]] = None
        self.pending_clarification: Optional[Dict[str, Any]] = None

        # History
        self.turns: List[Dict[str, Any]] = []

        # Preserved tasks across service switching (service_id -> task_data)
        self.preserved_tasks: Dict[str, Dict[str, Any]] = {}

    def reset(self):
        """Reset conversation context."""
        self.current_user_request = ""
        self.current_task = "idle"
        self.active_service = "browser"
        self.previous_service = None
        self.current_organization = None
        self.organization_data.clear()
        self.current_topic = None
        self.current_website = None
        self.current_video_title = None
        self.last_action = None
        self.last_spoken_response = ""
        self.pending_confirmation = None
        self.pending_clarification = None
        self.turns.clear()
        self.preserved_tasks.clear()

    # -------------------------------------------------------------------------
    # Entity Management
    # -------------------------------------------------------------------------

    def set_organization(self, org_name: str, data: Optional[Dict[str, Any]] = None):
        """Set active organization/institution context."""
        clean_name = str(org_name or "").strip()
        if not clean_name:
            return
        self.current_organization = clean_name
        self.current_topic = clean_name
        if data:
            self.organization_data = dict(data)
        else:
            self.organization_data.setdefault("name", clean_name)
        logger.info(f"[CONTEXT] Active organization set to: {clean_name}")

    def update_organization_data(self, key: str, value: Any):
        """Update specific field in the active organization data."""
        if self.current_organization:
            self.organization_data[key] = value

    def get_organization(self) -> Optional[str]:
        return self.current_organization

    def get_organization_data(self) -> Dict[str, Any]:
        return dict(self.organization_data)

    # -------------------------------------------------------------------------
    # Pronoun & Contextual Reference Resolution
    # -------------------------------------------------------------------------

    def resolve_contextual_references(self, text: str) -> Tuple[str, bool]:
        """
        Resolve anaphoric pronouns ("it", "its", "that college", "this university")
        to the currently active organization or entity.
        Returns (resolved_text, was_modified).
        """
        raw = str(text or "").strip()
        lower = raw.lower()
        active_org = self.current_organization

        if not active_org:
            return raw, False

        modified = False
        resolved = raw

        # Pattern 1: "its phone number", "its contact details", "its website", "its location", "its courses", "its address"
        m_its = re.search(r"\b(?:its|the)\s+(phone(?:\s+number)?|contacts?|contact\s+details?|website|official\s+website|location|address|courses?|faculties|programs?|admission(?:\s+requirements?)?)\b", lower)
        if m_its and active_org.lower() not in lower:
            attr = m_its.group(1)
            resolved = re.sub(r"\b(?:its|the)\s+" + re.escape(attr) + r"\b", f"{active_org} {attr}", raw, flags=re.IGNORECASE)
            modified = True

        # Pattern 2: "find its ...", "check its ...", "tell me its ..."
        if not modified and re.search(r"\b(?:find|check|show|get|tell me|where is|what is)\s+(?:its|it)\b", lower):
            resolved = re.sub(r"\b(?:its|it)\b", f"{active_org}'s", raw, count=1, flags=re.IGNORECASE)
            modified = True

        # Pattern 3: "where is it located", "where is it", "is it located in ..."
        if not modified and re.search(r"\bwhere\s+is\s+it\b", lower):
            resolved = re.sub(r"\bwhere\s+is\s+it\b", f"where is {active_org}", raw, flags=re.IGNORECASE)
            modified = True

        # Pattern 4: "what courses does it offer", "what does it offer"
        if not modified and re.search(r"\bdoes\s+it\s+(?:offer|have|provide)\b", lower):
            resolved = re.sub(r"\bdoes\s+it\s+", f"does {active_org} ", raw, flags=re.IGNORECASE)
            modified = True

        # Pattern 5: "open its website", "visit its website"
        if not modified and re.search(r"\b(?:open|visit|go to)\s+(?:its|the)\s+(?:official\s+)?(?:website|site)\b", lower):
            resolved = re.sub(r"\b(?:its|the)\s+(?:official\s+)?(?:website|site)\b", f"{active_org} official website", raw, flags=re.IGNORECASE)
            modified = True

        # Pattern 6: Nepali pronoun references: "यसको फोन नम्बर", "यसको ठेगाना", "यसको वेबसाइट"
        if any(w in raw for w in ("यसको", "त्यसको", "यो कलेज", "त्यो कलेज")):
            resolved = raw.replace("यसको", f"{active_org} को").replace("त्यसको", f"{active_org} को")
            resolved = resolved.replace("यो कलेज", active_org).replace("त्यो कलेज", active_org)
            modified = True

        if modified:
            logger.info(f"[CONTEXT RESOLVED] '{raw}' -> '{resolved}' (Entity: {active_org})")

        return resolved, modified

    # -------------------------------------------------------------------------
    # Turn Recording
    # -------------------------------------------------------------------------

    def record_turn(self, user_command: str, assistant_response: str, service: str, intent: str = ""):
        """Record conversation turn."""
        turn = {
            "turn_index": len(self.turns) + 1,
            "timestamp": time.time(),
            "user_command": user_command,
            "assistant_response": assistant_response,
            "service": service,
            "intent": intent,
            "organization": self.current_organization,
        }
        self.turns.append(turn)
        if len(self.turns) > 50:
            self.turns = self.turns[-50:]
        self.current_user_request = user_command
        self.last_spoken_response = assistant_response
        self.last_action = intent or service

    def update_turn(
        self,
        user_utterance: str,
        recognized_intent: str,
        active_entity: str = "",
        assistant_response: str = "",
    ):
        """Convenience alias for recording conversation turn and entity context."""
        self.record_turn(user_utterance, assistant_response, service=self.active_service, intent=recognized_intent)
        if active_entity and not self.current_organization:
            self.set_organization(active_entity)

    # -------------------------------------------------------------------------
    # Task Preservation for Services
    # -------------------------------------------------------------------------

    def preserve_service_task(self, service_id: str, task_name: str, task_state: Dict[str, Any]):
        """Save a pending service task (e.g. email draft, website research)."""
        self.preserved_tasks[service_id] = {
            "service_id": service_id,
            "task_name": task_name,
            "task_state": dict(task_state),
            "timestamp": time.time(),
        }
        logger.info(f"[CONTEXT] Preserved task for '{service_id}': {task_name}")

    def get_preserved_service_task(self, service_id: str) -> Optional[Dict[str, Any]]:
        return self.preserved_tasks.get(service_id)

    def consume_preserved_service_task(self, service_id: str) -> Optional[Dict[str, Any]]:
        return self.preserved_tasks.pop(service_id, None)


# Global singleton instance
CONVERSATION_CONTEXT = ConversationContext()
ConversationContextManager = ConversationContext
