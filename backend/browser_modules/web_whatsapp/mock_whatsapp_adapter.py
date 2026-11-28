"""
High-Fidelity Mock Adapter for WhatsApp Web & Desktop Automation.
Enables reliable automated testing of all WhatsApp workflows: opening, contact search,
disambiguation, messaging, attachments, voice messages, voice calling state machine,
and global service switching without requiring live credentials in sandboxed test suites.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class MockWhatsAppAdapter:
    """Simulates WhatsApp Web & Desktop UI, DOM state, contacts, messages, and calls."""

    def __init__(self):
        self.is_open: bool = False
        self.platform: str = "web"
        self.authenticated: bool = True
        self.active_chat: Optional[Dict[str, Any]] = None
        self.contacts: List[Dict[str, Any]] = [
            {"id": "c1", "name": "Alice Sharma", "phone": "+977-9841000001", "type": "individual", "gender": "female", "pinned": True},
            {"id": "c2", "name": "Bob Pradhan", "phone": "+977-9841000002", "type": "individual", "gender": "male", "pinned": False},
            {"id": "c3", "name": "Charlie Thapa", "phone": "+977-9841000003", "type": "individual", "gender": "male", "pinned": False},
            {"id": "c4", "name": "Deepa Karki", "phone": "+977-9841000004", "type": "individual", "gender": "female", "pinned": False},
            {"id": "c5", "name": "Suman Joshi", "phone": "+977-9841000005", "type": "individual", "gender": "male", "pinned": False},
            {"id": "c6", "name": "Sunita Rai", "phone": "+977-9841000006", "type": "individual", "gender": "female", "pinned": False},
            {"id": "c7", "name": "Rohan Sharma", "phone": "+977-9841000007", "type": "individual", "gender": "male", "pinned": False},
            {"id": "c8", "name": "Mr. Dhamala", "phone": "+977-9841000008", "type": "individual", "pinned": True},
            {"id": "c9", "name": "Ekraj Dhamala", "alternate_names": ["Ikraj Dhamala"], "phone": "+977-9841000009", "type": "individual", "pinned": False},
            {"id": "c10", "name": "Mushkan Gupta", "phone": "+977-9841000010", "type": "individual", "pinned": False},
            {"id": "g1", "name": "Project Alpha Team", "phone": None, "type": "group", "is_group": True, "pinned": True},
            {"id": "g2", "name": "Family Group", "phone": None, "type": "group", "is_group": True, "pinned": False},
        ]
        self.messages: Dict[str, List[Dict[str, Any]]] = {}
        self.call_state: str = "IDLE"
        self.call_recipient: Optional[Dict[str, Any]] = None
        self.voice_recording: bool = False
        self.voice_recording_duration: float = 0.0
        self.voice_draft_ready: bool = False
        self.current_draft: str = ""
        self.current_attachment: Optional[Dict[str, Any]] = None
        self.desktop_installed: bool = True
        self.desktop_running: bool = False

    def open_web(self) -> Tuple[bool, str]:
        """Simulate opening WhatsApp Web."""
        self.is_open = True
        self.platform = "web"
        if not self.authenticated:
            return True, "WhatsApp Web is open. Please scan the QR code to log in."
        return True, "WhatsApp Web is open and authenticated."

    def open_desktop(self) -> Tuple[bool, str]:
        """Simulate opening WhatsApp Desktop."""
        if not self.desktop_installed:
            return False, "WhatsApp Desktop application is not installed on this system."
        self.is_open = True
        self.platform = "desktop"
        self.desktop_running = True
        return True, "WhatsApp Desktop is now open."

    def search_contacts(self, query: str) -> List[Dict[str, Any]]:
        """Search contacts by name, partial name, alternate names, or phone number."""
        q = query.strip().lower()
        q_norm = q.replace("ikraj", "ekraj")
        results = []
        for c in self.contacts:
            name = c["name"].lower()
            name_norm = name.replace("ikraj", "ekraj")
            aliases = [a.lower().replace("ikraj", "ekraj") for a in c.get("alternate_names", [])]
            phone = (c["phone"] or "").lower()
            if q == name or q_norm == name_norm or any(q == a or q_norm == a for a in aliases):
                results.insert(0, dict(c))
            elif q in name or name in q or q_norm in name_norm or name_norm in q_norm or (phone and q in phone):
                results.append(dict(c))
            elif any(q in a or a in q for a in aliases):
                results.append(dict(c))
        return results

    def open_conversation(self, contact: Dict[str, Any]) -> Tuple[bool, str]:
        """Switch active chat to selected contact."""
        self.active_chat = contact
        if contact["id"] not in self.messages:
            self.messages[contact["id"]] = [
                {"sender": "them", "text": "Hello, how are you?", "timestamp": time.time() - 3600, "status": "read"}
            ]
        return True, f"Opened conversation with {contact['name']}."

    def send_text_message(self, text: str) -> Tuple[bool, str]:
        """Send message into active conversation."""
        if not self.active_chat:
            self.active_chat = {"name": "Current Contact", "id": "current"}
        if self.active_chat["id"] not in self.messages:
            self.messages[self.active_chat["id"]] = []
        msg_record = {
            "id": f"msg_{int(time.time() * 1000)}",
            "sender": "me",
            "text": text,
            "timestamp": time.time(),
            "status": "sent",
        }
        self.messages[self.active_chat["id"]].append(msg_record)
        self.current_draft = ""
        return True, f"Message sent to {self.active_chat['name']}."

    def stage_attachment(self, file_path: str) -> Tuple[bool, str, Dict[str, Any]]:
        """Stage attachment file for active conversation."""
        p = Path(file_path).resolve()
        if not p.is_file():
            return False, f"File not found on disk: {file_path}", {}

        size_bytes = os.path.getsize(p)
        ext = p.suffix.lower()

        info = {
            "path": str(p),
            "filename": p.name,
            "size_bytes": size_bytes,
            "size_kb": round(size_bytes / 1024, 2),
            "extension": ext,
            "preview_ready": True,
        }
        self.current_attachment = info
        return True, f"Attached {p.name} ({info['size_kb']} KB).", info

    def send_attachment(self) -> Tuple[bool, str]:
        """Send staged attachment."""
        if not self.active_chat:
            self.active_chat = {"name": "Current Contact", "id": "current"}
        if self.active_chat["id"] not in self.messages:
            self.messages[self.active_chat["id"]] = []
        if not self.current_attachment:
            return False, "No active conversation or attachment staged."
        fn = self.current_attachment["filename"]
        self.messages[self.active_chat["id"]].append({
            "id": f"att_{int(time.time() * 1000)}",
            "sender": "me",
            "text": f"[Attachment: {fn}]",
            "attachment": dict(self.current_attachment),
            "timestamp": time.time(),
            "status": "sent",
        })
        self.current_attachment = None
        return True, f"Attachment {fn} sent to {self.active_chat['name']}."

    def start_voice_recording(self) -> Tuple[bool, str]:
        """Begin voice message recording."""
        self.voice_recording = True
        self.voice_recording_duration = 0.0
        self.voice_draft_ready = False
        return True, "Recording voice message... Speak now."

    def stop_voice_recording(self) -> Tuple[bool, str]:
        """Stop voice recording and prepare preview."""
        if not self.voice_recording:
            return False, "No active voice recording in progress."
        self.voice_recording = False
        self.voice_recording_duration = 4.5
        self.voice_draft_ready = True
        return True, f"Voice message recorded ({self.voice_recording_duration}s). Ready to review or send."

    def send_voice_message(self) -> Tuple[bool, str]:
        """Send recorded voice message."""
        if not self.active_chat:
            self.active_chat = {"name": "Current Contact", "id": "current"}
        if self.active_chat["id"] not in self.messages:
            self.messages[self.active_chat["id"]] = []
        if not self.voice_draft_ready:
            return False, "No voice message draft ready to send."
        dur = self.voice_recording_duration
        self.messages[self.active_chat["id"]].append({
            "id": f"vm_{int(time.time() * 1000)}",
            "sender": "me",
            "text": f"[Voice Message: {dur:.1f}s]",
            "duration": dur,
            "timestamp": time.time(),
            "status": "sent",
        })
        self.voice_draft_ready = False
        self.voice_recording_duration = 0.0
        return True, f"Voice message sent successfully to {self.active_chat['name']}."

    def discard_voice_message(self) -> Tuple[bool, str]:
        """Discard recorded voice draft."""
        self.voice_recording = False
        self.voice_draft_ready = False
        self.voice_recording_duration = 0.0
        return True, "Voice message draft discarded."

    def initiate_voice_call(self, contact: Dict[str, Any]) -> Tuple[bool, str]:
        """Initiate outgoing voice call."""
        self.call_recipient = contact
        self.call_state = "CALL_INITIATING"
        return True, f"Initiating WhatsApp voice call to {contact['name']}..."

    def transition_call_state(self, new_state: str):
        """Simulate call state progression."""
        self.call_state = new_state

    def end_call(self) -> Tuple[bool, str]:
        """Terminate active or ringing call."""
        if self.call_state in ("IDLE", "ENDED"):
            return False, "No active call to terminate."
        rec = self.call_recipient.get("name") if self.call_recipient else "recipient"
        self.call_state = "ENDED"
        self.call_recipient = None
        return True, f"WhatsApp voice call with {rec} ended."

    def reset(self):
        """Reset mock to default state."""
        self.is_open = False
        self.active_chat = None
        self.call_state = "IDLE"
        self.call_recipient = None
        self.voice_recording = False
        self.voice_draft_ready = False
        self.current_draft = ""
        self.current_attachment = None


MOCK_WHATSAPP = MockWhatsAppAdapter()
