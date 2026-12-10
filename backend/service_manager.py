"""
Global Service Management System for VA Assist
-----------------------------------------------
Provides centralized:
1. Service Registry (identifying and registering all VA Assist services)
2. Active Service Manager (tracking and switching active service with real-time notifications)
3. Task / Session Preservation (pausing, preserving, and resuming unfinished workflows like email drafts)
4. Global Intent Router (determining service ownership, continuation vs switch, and ambiguity handling)
"""

from __future__ import annotations

import logging
import re
import time
from typing import Dict, Any, Optional, Tuple, List, Callable

logger = logging.getLogger("va_assist.service_manager")

# Standard Service Identifiers
SERVICE_EMAIL = "email"
SERVICE_BROWSER = "browser"
SERVICE_COMPUTER_CONTROL = "computer_control"
SERVICE_INSTAGRAM = "instagram"
SERVICE_FACEBOOK = "facebook"
SERVICE_TIKTOK = "tiktok"
SERVICE_YOUTUBE = "youtube"
SERVICE_DOCUMENTS = "documents"
SERVICE_WORD = "microsoft_word"
SERVICE_NOTEPAD = "microsoft_notepad"
SERVICE_EXCEL = "microsoft_excel"
SERVICE_ACCESSIBILITY = "accessibility"
SERVICE_AI_ASSISTANT = "ai_assistant"
SERVICE_WEBSITE_INFO = "website_info"
SERVICE_WHATSAPP = "whatsapp"

ALL_SERVICES = [
    SERVICE_AI_ASSISTANT,
    SERVICE_EMAIL,
    SERVICE_BROWSER,
    SERVICE_COMPUTER_CONTROL,
    SERVICE_INSTAGRAM,
    SERVICE_FACEBOOK,
    SERVICE_TIKTOK,
    SERVICE_YOUTUBE,
    SERVICE_DOCUMENTS,
    SERVICE_WORD,
    SERVICE_NOTEPAD,
    SERVICE_EXCEL,
    SERVICE_ACCESSIBILITY,
    SERVICE_WEBSITE_INFO,
    SERVICE_WHATSAPP,
]

SERVICE_METADATA = {
    SERVICE_WORD: {
        "id": SERVICE_WORD,
        "name": "Microsoft Word Writing Assistant",
        "short_name": "Microsoft Word",
        "icon": "📝",
        "category": "productivity",
        "description": "Conversational writing assistant: create, dictate, format, edit, review, and save Word documents."
    },
    SERVICE_NOTEPAD: {
        "id": SERVICE_NOTEPAD,
        "name": "Microsoft Notepad Assistant",
        "short_name": "Microsoft Notepad",
        "icon": "🗒️",
        "category": "productivity",
        "description": "Voice-controlled Windows Notepad: open tabs, dictate text, and save .txt files."
    },
    SERVICE_EXCEL: {
        "id": SERVICE_EXCEL,
        "name": "Microsoft Excel Assistant",
        "short_name": "Microsoft Excel",
        "icon": "📊",
        "category": "productivity",
        "description": "Conversational spreadsheet assistant: create, populate, calculate, format, analyse, visualise, edit, and save Excel workbooks."
    },
    SERVICE_EMAIL: {
        "id": SERVICE_EMAIL,
        "name": "Gmail / Email Service",
        "short_name": "Gmail",
        "icon": "✉️",
        "category": "communication",
        "description": "Compose, read inbox, search messages, and manage email drafts."
    },
    SERVICE_BROWSER: {
        "id": SERVICE_BROWSER,
        "name": "Browser Search & Navigation",
        "short_name": "Browser Search",
        "icon": "🌐",
        "category": "web",
        "description": "Google & Bing search, organic search result opening, and web navigation."
    },
    SERVICE_WEBSITE_INFO: {
        "id": SERVICE_WEBSITE_INFO,
        "name": "Website & Organization Information Service",
        "short_name": "Website Information",
        "icon": "🏛️",
        "category": "information",
        "description": "Comprehensive details for colleges, universities, companies, and organizations: official website, phone contacts, location, and courses."
    },
    SERVICE_COMPUTER_CONTROL: {
        "id": SERVICE_COMPUTER_CONTROL,
        "name": "Computer & Application Control",
        "short_name": "Computer Control",
        "icon": "💻",
        "category": "system",
        "description": "Open installed Windows apps like Notepad, Calculator, Terminal, and manage window state."
    },
    SERVICE_INSTAGRAM: {
        "id": SERVICE_INSTAGRAM,
        "name": "Instagram",
        "short_name": "Instagram",
        "icon": "📸",
        "category": "social",
        "description": "Reels navigation, audio mute/unmute, play/pause, and video likes."
    },
    SERVICE_FACEBOOK: {
        "id": SERVICE_FACEBOOK,
        "name": "Facebook",
        "short_name": "Facebook",
        "icon": "👥",
        "category": "social",
        "description": "Video playback, feed navigation, and Facebook social interactions."
    },
    SERVICE_TIKTOK: {
        "id": SERVICE_TIKTOK,
        "name": "TikTok",
        "short_name": "TikTok",
        "icon": "🎵",
        "category": "social",
        "description": "For You feed navigation, video audio toggle, and video playback."
    },
    SERVICE_YOUTUBE: {
        "id": SERVICE_YOUTUBE,
        "name": "YouTube",
        "short_name": "YouTube",
        "icon": "▶️",
        "category": "media",
        "description": "Video search, ordinal video selection, playback, captions, and Shorts."
    },
    SERVICE_DOCUMENTS: {
        "id": SERVICE_DOCUMENTS,
        "name": "File & Document Management",
        "short_name": "Documents",
        "icon": "📄",
        "category": "productivity",
        "description": "Microsoft Word documents, Excel spreadsheets, and document handling."
    },
    SERVICE_ACCESSIBILITY: {
        "id": SERVICE_ACCESSIBILITY,
        "name": "Screen Reading & Accessibility",
        "short_name": "Accessibility",
        "icon": "👁️",
        "category": "accessibility",
        "description": "Live article extraction, reading aloud, and news headlines navigation."
    },
    SERVICE_AI_ASSISTANT: {
        "id": SERVICE_AI_ASSISTANT,
        "name": "AI Assistant & General Knowledge",
        "short_name": "AI Assistant",
        "icon": "🤖",
        "category": "ai",
        "description": "Conversational explanations, general knowledge answers, and definitions."
    },
    SERVICE_WHATSAPP: {
        "id": SERVICE_WHATSAPP,
        "name": "WhatsApp Web",
        "short_name": "WhatsApp",
        "icon": "💬",
        "category": "communication",
        "description": "WhatsApp web messaging, contacts, and voice calling."
    },
}

# Task Time-To-Live (seconds) before stale drafts are cleaned up (1 hour)
TASK_TTL_SECONDS = 3600.0


class PreservedTask:
    """Represents a paused/preserved workflow task (such as an email draft or website search)."""

    def __init__(self, service_id: str, task_type: str, data: Dict[str, Any], prompt: str = ""):
        self.service_id = service_id
        self.task_type = task_type
        self.data = data
        self.prompt = prompt
        self.task_name = prompt or task_type
        self.created_at = time.time()
        self.updated_at = time.time()

    @property
    def state(self) -> Dict[str, Any]:
        return self.data

    def touch(self):
        self.updated_at = time.time()

    def is_expired(self, ttl: float = TASK_TTL_SECONDS) -> bool:
        return (time.time() - self.updated_at) > ttl

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service_id": self.service_id,
            "task_type": self.task_type,
            "task_name": self.task_name,
            "state": self.data,
            "data": self.data,
            "prompt": self.prompt,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "age_seconds": round(time.time() - self.updated_at, 1),
        }


class ActiveServiceManager:
    """
    Central coordinator for active service tracking, service switching,
    task preservation, and frontend status broadcasting.
    """

    def __init__(self):
        self._active_service: str = SERVICE_AI_ASSISTANT
        self._previous_service: Optional[str] = None
        self._preserved_tasks: Dict[str, PreservedTask] = {}
        self._broadcast_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None
        self._pending_clarification: Optional[Dict[str, Any]] = None
        self._last_switch_time: float = time.time()
        self._last_switch_reason: str = "initial"

    @property
    def active_service(self) -> str:
        return self._active_service

    @property
    def previous_service(self) -> Optional[str]:
        return self._previous_service

    def reset_state(self):
        """Reset service manager state for fresh testing or initialization."""
        self._active_service = SERVICE_AI_ASSISTANT
        self._previous_service = None
        self._preserved_tasks.clear()
        self._pending_clarification = None
        self._last_switch_time = time.time()
        self._last_switch_reason = "reset"

    def set_broadcast_callback(self, callback: Callable[[str, Dict[str, Any]], None]):
        """Register the dispatcher's event broadcast callback."""
        self._broadcast_callback = callback

    def broadcast_service_state(self, reason: str = ""):
        """Broadcast current active service and preserved tasks to connected frontend clients."""
        if not self._broadcast_callback:
            return

        active_meta = SERVICE_METADATA.get(self._active_service, {
            "id": self._active_service,
            "name": self._active_service.title(),
            "short_name": self._active_service.title(),
            "icon": "⚡"
        })

        paused_list = [
            task.to_dict() for task in self._preserved_tasks.values()
            if not task.is_expired()
        ]

        payload = {
            "type": "active_service",
            "activeService": self._active_service,
            "previousService": self._previous_service,
            "displayName": active_meta["name"],
            "shortName": active_meta["short_name"],
            "icon": active_meta["icon"],
            "pausedTasks": paused_list,
            "reason": reason,
            "timestamp": time.time(),
        }

        try:
            self._broadcast_callback("active_service", payload)
        except Exception as e:
            logger.warning(f"Failed to broadcast active service state: {e}")

    # -------------------------------------------------------------------------
    # Active Service State Operations
    # -------------------------------------------------------------------------

    def get_active_service_id(self) -> str:
        return self._active_service

    def get_previous_service(self) -> Optional[str]:
        return self._previous_service

    def get_all_services(self) -> List[Dict[str, Any]]:
        """Return metadata list of all registered services."""
        return [SERVICE_METADATA[s] for s in ALL_SERVICES if s in SERVICE_METADATA]

    def get_service_info(self, service_id: str) -> Optional[Dict[str, Any]]:
        """Return metadata dictionary for a specific service."""
        return SERVICE_METADATA.get(service_id)

    def get_active_service(self) -> Dict[str, Any]:
        """Return full active service descriptor dict for API and UI."""
        meta = SERVICE_METADATA.get(self._active_service, {
            "id": self._active_service,
            "name": self._active_service.title(),
            "short_name": self._active_service.title(),
            "icon": "⚡",
            "category": "general",
            "description": "",
        })
        return {
            "active_service_id": self._active_service,
            "active_service_name": meta.get("name", self._active_service.title()),
            "active_service_short_name": meta.get("short_name", self._active_service.title()),
            "active_service_icon": meta.get("icon", "🎯"),
            "active_service_category": meta.get("category", "general"),
            "active_service_description": meta.get("description", ""),
            "previous_service": self._previous_service,
            "last_switch_time": self._last_switch_time,
            "switch_reason": self._last_switch_reason,
            "preserved_tasks": {k: t.to_dict() for k, t in self._preserved_tasks.items() if not t.is_expired()},
        }

    def switch_service(self, new_service: str, reason: str = "") -> bool:
        """
        Switch active service. If the current service has an active unfinished task,
        it will remain preserved in preserved_tasks.
        """
        clean_new = str(new_service or "").strip().lower()
        if clean_new not in ALL_SERVICES:
            # Map aliases
            alias_map = {
                "gmail": SERVICE_EMAIL,
                "mail": SERVICE_EMAIL,
                "google": SERVICE_BROWSER,
                "chrome": SERVICE_BROWSER,
                "web": SERVICE_BROWSER,
                "word": SERVICE_WORD,
                "microsoft_word": SERVICE_WORD,
                "doc": SERVICE_WORD,
                "document": SERVICE_WORD,
                "excel": SERVICE_EXCEL,
                "microsoft_excel": SERVICE_EXCEL,
                "spreadsheet": SERVICE_EXCEL,
                "workbook": SERVICE_EXCEL,
                "whatsapp": SERVICE_WHATSAPP,
                "web_whatsapp": SERVICE_WHATSAPP,
                "whatsapp_web": SERVICE_WHATSAPP,
                "reading": SERVICE_ACCESSIBILITY,
                "screen": SERVICE_ACCESSIBILITY,
                "ai": SERVICE_AI_ASSISTANT,
                "assistant": SERVICE_AI_ASSISTANT,
                "notepad": SERVICE_NOTEPAD,
                "microsoft_notepad": SERVICE_NOTEPAD,
                "calc": SERVICE_COMPUTER_CONTROL,
                "calculator": SERVICE_COMPUTER_CONTROL,
                "website_info": SERVICE_WEBSITE_INFO,
                "college": SERVICE_WEBSITE_INFO,
                "university": SERVICE_WEBSITE_INFO,
            }
            clean_new = alias_map.get(clean_new, clean_new)

        if clean_new not in ALL_SERVICES:
            logger.warning(f"Unknown service '{new_service}' requested for switch.")
            return False

        if clean_new == self._active_service:
            return True

        old_service = self._active_service
        self._previous_service = old_service
        self._active_service = clean_new
        self._last_switch_time = time.time()
        self._last_switch_reason = reason or f"Switched to {clean_new}"

        logger.info(f"[SERVICE SWITCH] Switched from '{old_service}' to '{clean_new}'. Reason: {reason or 'user command'}")
        self.broadcast_service_state(reason=reason or f"Switched to {clean_new}")
        return True

    # -------------------------------------------------------------------------
    # Task Preservation & Resumption (Email, Reading, etc.)
    # -------------------------------------------------------------------------

    def preserve_task(
        self,
        service_id: str,
        task_name: str = "",
        task_type: str = "general",
        state: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        prompt: str = ""
    ):
        """Save an unfinished task when switching away from a service."""
        task_data = state if state is not None else (data or {})
        task = PreservedTask(service_id=service_id, task_type=task_type, data=task_data, prompt=prompt or task_name)
        task.task_name = task_name or task_type
        self._preserved_tasks[service_id] = task
        logger.info(f"[TASK PRESERVED] Saved task '{task_type}' for service '{service_id}'. Data keys: {list(task_data.keys())}")
        self.broadcast_service_state(reason=f"Preserved {task_type} for {service_id}")

    def get_preserved_tasks(self) -> Dict[str, PreservedTask]:
        """Return all non-expired preserved tasks."""
        return {k: t for k, t in self._preserved_tasks.items() if not t.is_expired()}

    def get_preserved_task(self, service_id: str) -> Optional[PreservedTask]:
        """Get preserved task if present and not expired."""
        task = self._preserved_tasks.get(service_id)
        if not task:
            return None
        if task.is_expired():
            logger.info(f"[TASK EXPIRED] Preserved task for '{service_id}' expired. Removing.")
            self._preserved_tasks.pop(service_id, None)
            return None
        return task

    def has_preserved_task(self, service_id: str) -> bool:
        """Check if a non-expired preserved task exists for the given service."""
        return self.get_preserved_task(service_id) is not None

    def resume_task(self, service_id: str) -> Optional[PreservedTask]:
        """Retrieve and consume a preserved task for resumption."""
        task = self.get_preserved_task(service_id)
        if task:
            self._preserved_tasks.pop(service_id, None)
            logger.info(f"[TASK RESUMED] Resumed task '{task.task_type}' for service '{service_id}'.")
            self.broadcast_service_state(reason=f"Resumed {task.task_type} for {service_id}")
            return task
        return None

    def clear_preserved_task(self, service_id: str):
        """Discard a preserved task."""
        if service_id in self._preserved_tasks:
            self._preserved_tasks.pop(service_id, None)
            logger.info(f"[TASK CLEARED] Cleared task for service '{service_id}'.")
            self.broadcast_service_state(reason=f"Cleared task for {service_id}")

    def has_resumable_task(self, service_id: str) -> bool:
        return self.get_preserved_task(service_id) is not None

    # -------------------------------------------------------------------------
    # Ambiguity & Clarification Management
    # -------------------------------------------------------------------------

    def set_pending_clarification(self, prompt: str, candidates: List[str], data: Any = None):
        self._pending_clarification = {
            "prompt": prompt,
            "candidates": candidates,
            "data": data,
            "timestamp": time.time(),
        }

    def clear_pending_clarification(self):
        self._pending_clarification = None

    def get_pending_clarification(self) -> Optional[Dict[str, Any]]:
        if not self._pending_clarification:
            return None
        # Expire after 30 seconds
        if time.time() - self._pending_clarification.get("timestamp", 0) > 30.0:
            self._pending_clarification = None
            return None
        return self._pending_clarification

    # -------------------------------------------------------------------------
    # Snapshot Status
    # -------------------------------------------------------------------------

    def get_status(self) -> Dict[str, Any]:
        active_meta = SERVICE_METADATA.get(self._active_service, {
            "id": self._active_service,
            "name": self._active_service.title(),
            "short_name": self._active_service.title(),
            "icon": "⚡"
        })
        paused_list = [
            task.to_dict() for task in self._preserved_tasks.values()
            if not task.is_expired()
        ]
        return {
            "active_service": self._active_service,
            "previous_service": self._previous_service,
            "display_name": active_meta["name"],
            "short_name": active_meta["short_name"],
            "icon": active_meta["icon"],
            "paused_tasks": paused_list,
            "has_paused_email": self.has_resumable_task(SERVICE_EMAIL),
            "pending_clarification": bool(self.get_pending_clarification()),
        }


# Global singleton instance
SERVICE_MANAGER = ActiveServiceManager()


class GlobalIntentRouter:
    """
    Central intelligence router that evaluates user commands in light of:
    1. Active service context
    2. Pending preserved tasks (e.g. email draft)
    3. Continuation commands vs explicit service switch requests
    4. Ambiguity resolution
    """

    def __init__(self, service_manager: ActiveServiceManager = SERVICE_MANAGER):
        self.mgr = service_manager

    def route_command(self, raw_command: str, classified_intent: Dict[str, Any]) -> Dict[str, Any]:
        """
        Determine which service should process this command, whether a service switch
        is necessary, and whether a preserved task should be resumed or paused.

        Returns a routing decision dictionary:
        {
            "target_service": str,
            "action_type": "continuation" | "switch" | "resume" | "clarify" | "normal",
            "preserve_current": bool,
            "reason": str,
            "clarification_prompt": Optional[str],
            "modified_intent": Optional[str],
        }
        """
        cmd_clean = str(raw_command or "").strip().lower()
        intent = classified_intent.get("intent", "unknown")
        module = classified_intent.get("module", "unknown")
        current_service = self.mgr.active_service

        # ---------------------------------------------------------------------
        # 0. ACTIVE WHATSAPP CALL PROTECTION
        # ---------------------------------------------------------------------
        try:
            from .browser_modules.web_whatsapp import WHATSAPP_CALLING
            if WHATSAPP_CALLING.is_call_active():
                return {
                    "target_service": SERVICE_WHATSAPP,
                    "action_type": "continuation",
                    "preserve_current": False,
                    "reason": "Active WhatsApp voice call in progress.",
                    "clarification_prompt": None,
                }
        except Exception:
            pass

        # ---------------------------------------------------------------------
        # 1. TASK RESUMPTION CHECK ("continue my email", "resume email")
        # ---------------------------------------------------------------------
        resumption_match = self._match_task_resumption(cmd_clean)
        if resumption_match:
            target_svc = resumption_match
            if self.mgr.has_resumable_task(target_svc):
                return {
                    "target_service": target_svc,
                    "action_type": "resume",
                    "preserve_current": False,
                    "reason": f"User explicitly asked to resume {target_svc} task.",
                    "clarification_prompt": None,
                }
            else:
                return {
                    "target_service": target_svc,
                    "action_type": "switch",
                    "preserve_current": False,
                    "reason": f"No active draft found to resume for {target_svc}; switching to service.",
                    "clarification_prompt": None,
                }

        # ---------------------------------------------------------------------
        # 2. CONFIRMATION CHECK (yes / no / confirm / cancel)
        # ---------------------------------------------------------------------
        if intent == "confirm_action":
            # Direct continuation of whatever requested confirmation
            return {
                "target_service": current_service,
                "action_type": "continuation",
                "preserve_current": False,
                "reason": "Confirmation response to active service prompt.",
                "clarification_prompt": None,
            }

        # ---------------------------------------------------------------------
        # 3. EXPLICIT SERVICE SWITCH REQUESTS
        # ---------------------------------------------------------------------
        explicit_svc = self._detect_explicit_service_request(cmd_clean, classified_intent)
        if explicit_svc and explicit_svc != current_service:
            # Check if current service has an active task that must be preserved
            preserve = (
                (current_service == SERVICE_EMAIL and self._is_email_composing())
                or (current_service in (SERVICE_WORD, SERVICE_DOCUMENTS) and self._is_word_active())
                or (current_service == SERVICE_NOTEPAD and self._is_notepad_active())
                or (current_service in (SERVICE_EXCEL, SERVICE_DOCUMENTS) and self._is_excel_active())
                or (current_service == SERVICE_WHATSAPP and self._is_whatsapp_active())
            )
            return {
                "target_service": explicit_svc,
                "action_type": "switch",
                "preserve_current": preserve,
                "reason": f"User explicitly requested {explicit_svc} while in {current_service}.",
                "clarification_prompt": None,
            }

        # ---------------------------------------------------------------------
        # 4. CURRENT SERVICE CONTINUATION COMMANDS
        # ---------------------------------------------------------------------
        if self._is_service_continuation(current_service, cmd_clean, classified_intent):
            return {
                "target_service": current_service,
                "action_type": "continuation",
                "preserve_current": False,
                "reason": f"Command is a natural continuation of active {current_service} task.",
                "clarification_prompt": None,
            }

        # ---------------------------------------------------------------------
        # 5. AMBIGUITY EVALUATION
        # ---------------------------------------------------------------------
        ambig_decision = self._resolve_ambiguity(cmd_clean, current_service, classified_intent)
        if ambig_decision:
            return ambig_decision

        # ---------------------------------------------------------------------
        # 6. INFERRED MODULE MAPPING
        # ---------------------------------------------------------------------
        inferred_svc = self._map_module_to_service(module, intent, classified_intent)
        if inferred_svc and inferred_svc != current_service:
            preserve = (
                (current_service == SERVICE_EMAIL and self._is_email_composing())
                or (current_service in (SERVICE_WORD, SERVICE_DOCUMENTS) and self._is_word_active())
                or (current_service == SERVICE_NOTEPAD and self._is_notepad_active())
                or (current_service in (SERVICE_EXCEL, SERVICE_DOCUMENTS) and self._is_excel_active())
                or (current_service == SERVICE_WHATSAPP and self._is_whatsapp_active())
            )
            return {
                "target_service": inferred_svc,
                "action_type": "switch",
                "preserve_current": preserve,
                "reason": f"Command intent '{intent}' maps to service '{inferred_svc}'.",
                "clarification_prompt": None,
            }

        # Default: route within current service
        return {
            "target_service": current_service,
            "action_type": "normal",
            "preserve_current": False,
            "reason": f"Routing under current active service '{current_service}'.",
            "clarification_prompt": None,
        }

    # -------------------------------------------------------------------------
    # Helper Detection Methods
    # -------------------------------------------------------------------------

    def _match_task_resumption(self, cmd: str) -> Optional[str]:
        """Detect phrases like 'continue my email', 'resume my email', 'continue my document'."""
        email_resumption = {
            "continue my email", "resume my email", "continue email", "resume email",
            "back to my email", "back to email", "finish my email", "finish email",
            "continue drafting", "resume draft", "continue draft", "return to email",
            "इमेल जारी राख्नुहोस्", "इमेलमा फर्कनुहोस्", "इमेल सुरु गर"
        }
        if cmd in email_resumption or re.search(r"\b(?:continue|resume|finish|back to|return to)\s+(?:my\s+)?(?:email|draft|gmail)\b", cmd):
            return SERVICE_EMAIL

        word_resumption = {
            "continue my document", "continue document", "resume my document", "resume document",
            "continue dictation", "resume dictation", "back to word", "back to my document",
            "return to word", "go back to my report", "resume my report", "continue my report",
            "go back to word", "back to report", "resume report", "continue report",
            "डकुमेन्ट जारी राख्नुहोस्", "वर्डमा फर्कनुहोस्", "डकुमेन्टमा फर्कनुहोस्", "रिपोर्टमा फर्कनुहोस्"
        }
        if cmd in word_resumption or re.search(r"\b(?:continue|resume|back to|return to|go back to)\s+(?:my\s+)?(?:document|report|word|dictation)\b", cmd):
            return SERVICE_WORD

        excel_resumption = {
            "continue my spreadsheet", "resume spreadsheet", "back to excel", "back to my spreadsheet",
            "return to excel", "go back to my spreadsheet", "resume my spreadsheet", "continue my spreadsheet",
            "go back to excel", "back to spreadsheet", "resume spreadsheet", "continue spreadsheet",
            "continue workbook", "resume workbook", "go back to workbook",
            "स्प्रेडसिट जारी राख्नुहोस्", "एक्सेलमा फर्कनुहोस्", "स्प्रेडसिटमा फर्कनुहोस्", "वर्कबुकमा फर्कनुहोस्"
        }
        if cmd in excel_resumption or re.search(r"\b(?:continue|resume|back to|return to|go back to)\s+(?:my\s+)?(?:spreadsheet|workbook|excel)\b", cmd):
            return SERVICE_EXCEL

        whatsapp_resumption = {
            "continue whatsapp", "resume whatsapp", "back to whatsapp", "back to my whatsapp",
            "return to whatsapp", "continue my whatsapp message", "resume my whatsapp message",
            "continue whatsapp message", "resume whatsapp conversation", "back to my chat",
            "go back to whatsapp", "return to my whatsapp", "resume my whatsapp",
            "ह्वाट्सएप जारी राख्नुहोस्", "ह्वाट्सएपमा फर्कनुहोस्", "च्याट जारी राख्नुहोस्",
        }
        if cmd in whatsapp_resumption or re.search(r"\b(?:continue|resume|back to|return to|go back to)\s+(?:my\s+)?(?:whatsapp|whatsapp\s+message|chat)\b", cmd):
            return SERVICE_WHATSAPP

        return None

    def _detect_explicit_service_request(self, cmd: str, classified: Dict[str, Any]) -> Optional[str]:
        """Detect explicit user requests to open, switch to, or launch a different service."""
        # 0. Microsoft Notepad
        notepad_patterns = [
            "open notepad", "launch notepad", "start notepad",
            "open microsoft notepad", "start a new notepad session",
            "नोटप्याड खोल्नुहोस्",
        ]
        if any(cmd.startswith(p) or cmd == p for p in notepad_patterns) or re.search(
            r"\b(?:open|launch|start|run)\s+(?:microsoft\s+)?notepad\b", cmd
        ):
            return SERVICE_NOTEPAD

        # 1. Computer Control (Local Windows Apps)
        app_patterns = [
            "open calculator", "launch calculator", "open calc",
            "open terminal", "open command prompt", "open cmd",
            "open paint", "open explorer", "open file explorer",
            "क्यालकुलेटर खोल्नुहोस्",
        ]
        if any(cmd.startswith(p) or cmd == p for p in app_patterns) or re.search(r"\b(?:open|launch|start|run)\s+(?:calculator|calc|terminal|paint|cmd)\b", cmd):
            return SERVICE_COMPUTER_CONTROL

        # 2. Email / Gmail
        email_patterns = [
            "open gmail", "launch gmail", "go to gmail", "open email", "check my email",
            "check my emails", "check my latest email", "compose an email", "send an email",
            "write an email", "read incoming emails", "open inbox", "जिमेल खोल्नुहोस्", "इमेल चेक गर",
        ]
        if any(cmd.startswith(p) or cmd == p for p in email_patterns):
            return SERVICE_EMAIL

        # 3. Social Media Platforms
        if re.search(r"\b(?:open|launch|go to|take me to)\s+facebook\b", cmd) or cmd in {"facebook", "open facebook", "फेसबुक खोल्नुहोस्"}:
            return SERVICE_FACEBOOK
        if re.search(r"\b(?:open|launch|go to|take me to)\s+instagram\b", cmd) or cmd in {"instagram", "open instagram", "इन्स्टाग्राम खोल्नुहोस्"}:
            return SERVICE_INSTAGRAM
        if re.search(r"\b(?:open|launch|go to|take me to)\s+tiktok\b", cmd) or cmd in {"tiktok", "open tiktok", "टिकटक खोल्नुहोस्"}:
            return SERVICE_TIKTOK
        if re.search(r"\b(?:open|launch|go to|take me to)\s+youtube\b", cmd) or cmd in {"youtube", "open youtube", "युट्युब खोल्नुहोस्"}:
            return SERVICE_YOUTUBE

        # 4. Explicit Google / Web Search & General Search
        if classified.get("module") == "search" or classified.get("intent") in ("web_search", "search_news_site"):
            if not any(cmd.startswith(p) for p in ("find contact", "search contact", "search whatsapp")):
                if not re.search(r"\b(?:on|in)\s+(?:youtube|facebook|instagram|tiktok)\b", cmd):
                    return SERVICE_BROWSER
        if re.search(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?)\s*", cmd) and not any(cmd.startswith(p) for p in ("find contact", "search contact", "search whatsapp")):
            if not re.search(r"\b(?:on|in)\s+(?:youtube|facebook|instagram|tiktok)\b", cmd):
                return SERVICE_BROWSER
        if re.search(r"\b(?:search\s+(?:for\s+)?|look\s+up\s+).+?\s+(?:on\s+google|in\s+google|with\s+google)\b", cmd):
            return SERVICE_BROWSER
        if re.search(r"\bgoogle\s+search\b", cmd) or cmd.startswith("search on google ") or cmd.startswith("search google for "):
            return SERVICE_BROWSER
        if cmd in {"open google", "go to google", "switch to browser", "open browser", "गुगल सर्च", "ब्राउजर खोल्नुहोस्"}:
            return SERVICE_BROWSER

        # 5. Microsoft Word
        word_patterns = [
            "open word", "launch word", "start word", "open microsoft word",
            "i want to write something", "let's create a document", "let us create a document",
            "i need to work on my report", "open my writing application",
            "create word document", "create new word document", "new word document",
            "वर्ड खोल्नुहोस्", "माइक्रोसफ्ट वर्ड खोल्नुहोस्", "डकुमेन्ट खोल्नुहोस्",
        ]
        if any(cmd.startswith(p) or cmd == p for p in word_patterns) or re.search(r"\b(?:open|launch|start)\s+(?:ms\s+|microsoft\s+)?word\b", cmd):
            return SERVICE_WORD

        # 5b. Microsoft Excel
        excel_patterns = [
            "open excel", "launch excel", "start excel", "open microsoft excel",
            "create spreadsheet", "create new spreadsheet", "new spreadsheet",
            "create excel file", "create new excel file", "open spreadsheet",
            "work on a spreadsheet", "create a spreadsheet", "open workbook",
            "एक्सेल खोल्नुहोस्", "नयाँ स्प्रेडसिट", "स्प्रेडसिट खोल्नुहोस्",
        ]
        if any(cmd.startswith(p) or cmd == p for p in excel_patterns) or re.search(r"\b(?:open|launch|start|create)\s+(?:ms\s+|microsoft\s+)?(?:excel|spreadsheet|workbook)\b", cmd):
            return SERVICE_EXCEL

        # 5c. WhatsApp Web & Desktop
        whatsapp_patterns = [
            "open whatsapp", "launch whatsapp", "start whatsapp", "open web whatsapp",
            "open whatsapp web", "open whatsapp desktop", "go to whatsapp",
            "send whatsapp message", "call on whatsapp", "whatsapp call",
            "ह्वाट्सएप खोल्नुहोस्", "ह्वाट्सएप वेब खोल्नुहोस्",
        ]
        if (
            any(cmd.startswith(p) or cmd == p for p in whatsapp_patterns)
            or re.search(r"\b(?:open|launch|start|go to)\s+(?:web\s+)?whatsapp(?:\s+web|\s+desktop)?\b", cmd)
            or cmd.startswith("send message to")
            or cmd.startswith("send a message to")
            or cmd.startswith("i want to send message to")
            or cmd.startswith("i want to send a message to")
            or bool(re.search(r"^open\s+.+\s+(?:message\s*box|chat)$", cmd))
            or bool(re.search(r"^open\s+(?:chat|message\s*box)\s+with\s+", cmd))
        ):
            return SERVICE_WHATSAPP

        # 6. Reading / Accessibility
        if cmd in {"read this page", "read the page", "read article", "read headlines", "समाचार पढ्नुहोस्"}:
            return SERVICE_ACCESSIBILITY

        return None

    def _is_service_continuation(self, service: str, cmd: str, classified: Dict[str, Any]) -> bool:
        """Determine if a command is a continuation of the currently active service."""
        # Email continuations
        if service == SERVICE_EMAIL:
            email_continuations = [
                "change recipient", "recipient is", "send to",
                "change subject", "subject is", "email subject is",
                "change message", "change body", "write body", "email body is",
                "add attachment", "attach file", "remove attachment", "delete attachment",
                "read it again", "review email", "review draft", "read draft",
                "send email", "send it", "send now", "confirm and send",
                "cancel email", "discard email", "discard draft",
            ]
            if any(cmd.startswith(p) for p in email_continuations):
                return True
            # In compose review step, yes/no is handled by confirm_action
            if classified.get("module") == "gmail":
                return True

        # Social media video continuations
        if service in {SERVICE_FACEBOOK, SERVICE_INSTAGRAM, SERVICE_TIKTOK, SERVICE_YOUTUBE}:
            video_controls = {
                "play", "pause", "resume", "stop", "freeze",
                "play video", "pause video", "resume video", "stop video",
                "next video", "previous video", "next reel", "previous reel", "next shorts", "previous shorts",
                "mute", "unmute", "sound on", "sound off", "turn on sound", "turn off sound",
                "mute video", "unmute video", "silence video",
                "like", "like video", "like this video", "unlike", "unlike video", "unlike this video",
                "भिडियो चलाउनुहोस्", "भिडियो रोक्नुहोस्", "अर्को भिडियो", "अघिल्लो भिडियो",
            }
            if cmd in video_controls:
                return True

        # Browser search result continuations
        if service == SERVICE_BROWSER:
            browser_continuations = {
                "scroll down", "scroll up", "go back", "go forward", "reload", "refresh",
                "open the first result", "open the second result", "open second result",
                "open third result", "open fourth result", "open fifth result",
                "next page", "previous page", "more results", "search again",
            }
            if cmd in browser_continuations or classified.get("intent") in {"open_search_result", "search_more_results"}:
                return True

        # Notepad continuation
        if service == SERVICE_NOTEPAD:
            if classified.get("module") == "notepad" or self._is_notepad_active():
                return True

        # Documents / Word / Excel continuation
        if service in (SERVICE_WORD, SERVICE_EXCEL, SERVICE_DOCUMENTS):
            doc_continuations = {
                "add paragraph", "save document", "save spreadsheet", "add row", "sum column", "clear sheet",
                "save my file", "save as", "review document", "make it bold", "make it italic", "heading 1",
                "heading 2", "new paragraph", "new line", "i have finished", "i'm done", "that's all",
                "correct grammar", "proofread", "academic style", "professional style",
                "autofit columns", "freeze pane", "create table", "create chart", "add sheet",
            }
            if cmd in doc_continuations or classified.get("module") in {"word", "excel"} or service in (SERVICE_WORD, SERVICE_EXCEL):
                return True

        # WhatsApp continuation
        if service == SERVICE_WHATSAPP:
            # General web search is NEVER a continuation of WhatsApp
            if classified.get("module") == "search" or classified.get("intent") in ("web_search", "search_news_site"):
                return False
            if re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?)\s*", cmd) and not any(cmd.startswith(p) for p in ("find contact", "search contact", "search whatsapp")):
                return False

            whatsapp_continuations = [
                "send message", "send it", "send now", "confirm and send", "cancel message",
                "discard message", "change message", "edit message", "add to message",
                "append to message", "call", "voice call", "end call", "hang up",
                "disconnect", "send voice message", "record voice message", "stop recording",
                "attach file", "send attachment", "select contact", "choose contact",
                "first one", "second one", "third one", "the first one", "the second one",
                "the third one", "yes", "no", "confirm", "cancel", "documents", "desktop",
                "read draft", "read message", "more professional", "shorter",
            ]
            if any(cmd.startswith(p) or cmd == p for p in whatsapp_continuations) or classified.get("module") == "whatsapp":
                return True
            if self._is_whatsapp_active():
                try:
                    from .browser_modules.web_whatsapp import (
                        WHATSAPP_STATE_MANAGER,
                        STATE_WAITING_FOR_MESSAGE,
                        STATE_DICTATING_MESSAGE,
                        STATE_MESSAGE_COMPOSITION,
                        STATE_WAITING_FOR_FILE_LOCATION,
                        STATE_WAITING_FOR_FILE_SELECTION,
                        STATE_WAITING_FOR_CONTACT,
                        STATE_CONTACT_SELECTION,
                    )
                    if WHATSAPP_STATE_MANAGER.state in (
                        STATE_WAITING_FOR_MESSAGE,
                        STATE_DICTATING_MESSAGE,
                        STATE_MESSAGE_COMPOSITION,
                        STATE_WAITING_FOR_FILE_LOCATION,
                        STATE_WAITING_FOR_FILE_SELECTION,
                    ):
                        return True
                    # In WAITING_FOR_CONTACT, only continuation if it looks like a contact name or selection, not search
                    if WHATSAPP_STATE_MANAGER.state in (STATE_WAITING_FOR_CONTACT, STATE_CONTACT_SELECTION):
                        if not re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|find)\s+", cmd):
                            return True
                except Exception:
                    pass
            return False

        # Accessibility continuation
        if service == SERVICE_ACCESSIBILITY:
            if classified.get("intent") in {"read_headlines", "read_specific_headline", "read_current_page", "control_reading", "stop_reading"}:
                return True

        return False

    def _resolve_ambiguity(self, cmd: str, current_service: str, classified: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Handle ambiguous commands like 'search for X'.
        - If on YouTube and user says 'search for X', prefer YouTube unless user explicitly specified Google.
        - If user says 'search on Google', always route to Browser.
        - If genuinely ambiguous, ask for clarification.
        """
        m_generic_search = re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|find|look\s+up)\s+(.+)$", cmd)
        if m_generic_search:
            query = m_generic_search.group(1).strip()

            # Explicit Google request
            if "on google" in query or "in google" in query:
                return {
                    "target_service": SERVICE_BROWSER,
                    "action_type": "switch" if current_service != SERVICE_BROWSER else "continuation",
                    "preserve_current": (current_service == SERVICE_EMAIL and self._is_email_composing()),
                    "reason": "Explicit Google search requested.",
                    "clarification_prompt": None,
                }

            # If user is in YouTube and query has music/video phrasing or no explicit search engine
            if current_service == SERVICE_YOUTUBE:
                return {
                    "target_service": SERVICE_YOUTUBE,
                    "action_type": "continuation",
                    "preserve_current": False,
                    "reason": "Active service is YouTube; routing contextual search to YouTube.",
                    "clarification_prompt": None,
                }

            # If user is in Gmail and says "search emails for X" -> stay in Gmail
            if current_service == SERVICE_EMAIL and ("email" in query or "message" in query or "mail" in query):
                return {
                    "target_service": SERVICE_EMAIL,
                    "action_type": "continuation",
                    "preserve_current": False,
                    "reason": "Email search requested in Gmail.",
                    "clarification_prompt": None,
                }

            # Otherwise default general search to Browser
            return {
                "target_service": SERVICE_BROWSER,
                "action_type": "switch" if current_service != SERVICE_BROWSER else "continuation",
                "preserve_current": (current_service == SERVICE_EMAIL and self._is_email_composing()),
                "reason": "General search routed to Browser Search Service.",
                "clarification_prompt": None,
            }

        return None

    def _map_module_to_service(self, module: str, intent: str, classified: Dict[str, Any]) -> Optional[str]:
        """Map standard classified modules to service IDs."""
        mapping = {
            "gmail": SERVICE_EMAIL,
            "browser": SERVICE_BROWSER,
            "search": SERVICE_BROWSER,
            "youtube": SERVICE_YOUTUBE,
            "word": SERVICE_WORD,
            "microsoft_word": SERVICE_WORD,
            "notepad": SERVICE_NOTEPAD,
            "microsoft_notepad": SERVICE_NOTEPAD,
            "excel": SERVICE_EXCEL,
            "microsoft_excel": SERVICE_EXCEL,
            "whatsapp": SERVICE_WHATSAPP,
            "web_whatsapp": SERVICE_WHATSAPP,
            "whatsapp_web": SERVICE_WHATSAPP,
            "reading": SERVICE_ACCESSIBILITY,
            "ai": SERVICE_AI_ASSISTANT,
            "website_info": SERVICE_WEBSITE_INFO,
        }
        if module in mapping:
            return mapping[module]

        if module == "social":
            plat = classified.get("platform")
            if plat in {SERVICE_FACEBOOK, SERVICE_INSTAGRAM, SERVICE_TIKTOK, SERVICE_YOUTUBE}:
                return plat
            return SERVICE_FACEBOOK

        return None

    def _is_word_active(self) -> bool:
        """Check if Microsoft Word has an active document workflow."""
        try:
            from .word_controller import WORD_SESSION_MANAGER, STATE_IDLE
            return WORD_SESSION_MANAGER.state != STATE_IDLE
        except Exception:
            return False

    def _is_notepad_active(self) -> bool:
        """Check if Microsoft Notepad has an active workflow."""
        try:
            from .notepad_controller import NOTEPAD_DIALOGUE_MANAGER, STATE_IDLE
            return NOTEPAD_DIALOGUE_MANAGER.state != STATE_IDLE
        except Exception:
            return False

    def _is_excel_active(self) -> bool:
        """Check if Microsoft Excel has an active spreadsheet workflow."""
        try:
            from .excel_controller import EXCEL_SESSION_MANAGER, STATE_IDLE
            return EXCEL_SESSION_MANAGER.state != STATE_IDLE
        except Exception:
            return False

    def _is_whatsapp_active(self) -> bool:
        """Check if WhatsApp has an active messaging/calling workflow."""
        try:
            from .browser_modules.web_whatsapp import WHATSAPP_STATE_MANAGER, STATE_IDLE
            return WHATSAPP_STATE_MANAGER.state != STATE_IDLE
        except Exception:
            return False

    def _is_email_composing(self) -> bool:
        """Check if Gmail is currently in an active composition workflow."""
        try:
            from . import gmail_control
            state = getattr(gmail_control, "_gmail_state", "idle")
            return state in {"awaiting_recipient", "awaiting_subject", "awaiting_body", "awaiting_attachment", "review"}
        except Exception:
            return False


# Global singleton router instance
GLOBAL_ROUTER = GlobalIntentRouter(SERVICE_MANAGER)

