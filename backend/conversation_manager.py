"""
VA Assist — Automatic Conversation History Manager.

Manages persistent conversation sessions, auto-creates conversations on first
user interaction, generates meaningful discussion titles, preserves multi-turn
session context, and saves all user & assistant messages to MongoDB in real time.
"""

import re
import sys
import uuid
import threading
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Callable

from .terminal_logger import TERMINAL_LOGGER

# Technology names that should retain exact capitalization
TECH_ACRONYMS = {
    "mongodb": "MongoDB",
    "ai": "AI",
    "api": "API",
    "youtube": "YouTube",
    "whatsapp": "WhatsApp",
    "facebook": "Facebook",
    "tiktok": "TikTok",
    "instagram": "Instagram",
    "python": "Python",
    "chrome": "Chrome",
    "github": "GitHub",
    "react": "React",
    "fastapi": "FastAPI",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
}


def _capitalize_known_terms(title: str) -> str:
    """Ensure technical acronyms and product names maintain correct casing."""
    words = title.split()
    fixed_words = []
    for w in words:
        clean_w = re.sub(r"[^\w]", "", w).lower()
        if clean_w in TECH_ACRONYMS:
            # Replace while preserving any attached punctuation
            pattern = re.compile(re.escape(clean_w), re.IGNORECASE)
            fixed_words.append(pattern.sub(TECH_ACRONYMS[clean_w], w))
        else:
            fixed_words.append(w)
    return " ".join(fixed_words)


def generate_conversation_title(text: str) -> str:
    """
    Generate a concise, meaningful title based on the first user message.
    Produces clean 2-4 word titles describing the actual discussion.
    """
    t = str(text or "").strip()
    if not t:
        return "New Conversation"

    lower = t.lower()

    # 1. YouTube + Search: "Open YouTube and search for Python tutorials"
    if "youtube" in lower and any(w in lower for w in ("search", "find", "play", "watch")):
        m_yt = re.search(r"(?:search\s+for|search|play|watch)\s+(?:the\s+)?(.+?)[.?!]*$", t, re.IGNORECASE)
        if m_yt:
            topic = m_yt.group(1).strip()
            topic = re.sub(r"\b(?:on\s+youtube|in\s+youtube)\b", "", topic, flags=re.IGNORECASE).strip()
            if topic:
                raw_title = f"YouTube {topic.title()}"
                return _capitalize_known_terms(raw_title)
        return "YouTube Search"

    # 2. General Questions: "What is artificial intelligence?" -> "Understanding Artificial Intelligence"
    m_what_is = re.match(
        r"^(?:what\s+is|what's|what\s+are|who\s+is|who\s+are|how\s+does|how\s+do)\s+(?:a\s+|an\s+|the\s+)?(.+?)[.?!]*$",
        t,
        re.IGNORECASE,
    )
    if m_what_is:
        subject = m_what_is.group(1).strip()
        raw_title = f"Understanding {subject.title()}"
        return _capitalize_known_terms(raw_title)

    # 3. Learning & Explanations: "Explain MongoDB" -> "MongoDB Learning"
    m_explain = re.match(
        r"^(?:explain|tell\s+me\s+about|teach\s+me\s+about|learn\s+about|describe)\s+(?:a\s+|an\s+|the\s+)?(.+?)[.?!]*$",
        t,
        re.IGNORECASE,
    )
    if m_explain:
        subject = m_explain.group(1).strip()
        raw_title = f"{subject.title()} Learning"
        return _capitalize_known_terms(raw_title)

    # 4. Word Document: "Create a Word document" -> "Word Document Creation"
    if re.search(r"\b(?:create|make|write|open|start|new)\s+(?:a\s+)?(?:word\s+document|document|ms\s+word)\b", lower):
        return "Word Document Creation"

    # 5. Excel Spreadsheet: "Create a spreadsheet" -> "Excel Spreadsheet"
    if re.search(r"\b(?:create|make|open|start|new)\s+(?:a\s+)?(?:excel|spreadsheet|workbook)\b", lower):
        return "Excel Spreadsheet"

    # 6. WhatsApp: "Open WhatsApp and find Ekraj" -> "WhatsApp Contact Search"
    if "whatsapp" in lower or (any(w in lower for w in ("contact", "chat", "message")) and "whatsapp" in lower):
        if any(w in lower for w in ("find", "search", "who", "look for", "open chat")):
            m_contact = re.search(r"(?:contact|chat|for|with)\s+([A-Za-z\s]+?)(?:$|\s+on\s+whatsapp)", t, re.IGNORECASE)
            if m_contact and len(m_contact.group(1).strip().split()) <= 3:
                return f"WhatsApp: {m_contact.group(1).strip().title()}"
            return "WhatsApp Contact Search"
        elif any(w in lower for w in ("call", "voice call")):
            return "WhatsApp Voice Call"
        elif any(w in lower for w in ("message", "send")):
            return "WhatsApp Message Workflow"
        return "WhatsApp Interaction"

    # 7. Web Search: "Search for Kantipur news" -> "Kantipur News Search"
    #    "Search for Python tutorials" -> "Python Tutorials"
    m_search = re.match(
        r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?|google)\s+(?:the\s+)?(.+?)[.?!]*$",
        t,
        re.IGNORECASE,
    )
    if m_search:
        query = m_search.group(1).strip()
        q_lower = query.lower()
        if "tutorial" in q_lower:
            raw_title = query.title()
        elif "news" in q_lower and not q_lower.endswith("search"):
            raw_title = f"{query.title()} Search"
        else:
            raw_title = f"{query.title()} Search"
        return _capitalize_known_terms(raw_title)

    # 8. Headline & News reading: "Read the headlines" -> "News & Headline Reading"
    if any(w in lower for w in ("headline", "headlines")):
        return "News & Headline Reading"

    # 9. Generic clean fallback: strip conversational fillers and title-case
    cleaned = re.sub(
        r"^(?:can\s+you\s+|please\s+|i\s+want\s+to\s+|help\s+me\s+to\s+|show\s+me\s+|let's\s+|open\s+)",
        "",
        t,
        flags=re.IGNORECASE,
    ).strip()
    cleaned = re.sub(r"[.?!,;:]+$", "", cleaned).strip()
    words = cleaned.split()
    if 1 <= len(words) <= 4:
        raw_title = cleaned.title()
    elif len(words) > 4:
        raw_title = " ".join(words[:4]).title()
    else:
        raw_title = "Conversation"

    return _capitalize_known_terms(raw_title)


class ConversationManager:
    """Manages active conversation session, message persistence, and title generation."""

    def __init__(self):
        self._lock = threading.Lock()
        self._active_conversation_id: Optional[str] = None
        self._active_title: str = ""
        self._broadcast_fn: Optional[Callable[[str, Dict[str, Any]], None]] = None
        self._collection = None

    def set_collection(self, collection):
        """Set the MongoDB conversations collection."""
        self._collection = collection

    def set_broadcast_callback(self, fn: Callable[[str, Dict[str, Any]], None]):
        """Set frontend event broadcast callback."""
        self._broadcast_fn = fn

    def _broadcast(self, event_type: str, payload: Dict[str, Any]):
        if self._broadcast_fn:
            try:
                try:
                    self._broadcast_fn(event_type, payload)
                except TypeError:
                    self._broadcast_fn({"type": event_type, **payload})
            except Exception as e:
                TERMINAL_LOGGER.error(f"Conversation broadcast error: {e}")

    @property
    def active_conversation_id(self) -> Optional[str]:
        return self._active_conversation_id

    def get_or_create_active_conversation(self, first_user_command: str = "", language: str = "en") -> Dict[str, Any]:
        """
        Retrieve the current active conversation, or automatically create a new one
        if none exists or the active session has ended.
        """
        with self._lock:
            now = datetime.now(timezone.utc)

            # Check if active conversation exists in database
            if self._active_conversation_id and self._collection is not None:
                existing = self._collection.find_one({"conversationId": self._active_conversation_id})
                if existing:
                    return existing

            # No active conversation — create a brand new conversation automatically
            conv_id = f"conv-{uuid.uuid4().hex[:12]}"
            title = generate_conversation_title(first_user_command) if first_user_command else "New Conversation"

            doc = {
                "conversationId": conv_id,
                "title": title,
                "messages": [],
                "userCommand": first_user_command,
                "assistantResponse": "",
                "language": "ne" if language == "ne" else "en",
                "createdAt": now,
                "updatedAt": now,
            }

            if self._collection is not None:
                try:
                    res = self._collection.insert_one(doc)
                    doc["_id"] = res.inserted_id
                    TERMINAL_LOGGER.mongodb(f"Created new conversation [{conv_id}]: '{title}'")
                except Exception as err:
                    TERMINAL_LOGGER.error(f"Failed to insert conversation into MongoDB: {err}")

            self._active_conversation_id = conv_id
            self._active_title = title

            serialized = self.serialize_conversation(doc)
            self._broadcast("conversation_created", {"conversation": serialized})
            return doc

    def record_user_message(self, user_command: str, language: str = "en") -> Dict[str, Any]:
        """Record an incoming user voice or typed message into the active conversation."""
        text = str(user_command or "").strip()
        if not text:
            return {}

        now = datetime.now(timezone.utc)
        conv = self.get_or_create_active_conversation(first_user_command=text, language=language)
        conv_id = conv["conversationId"]

        msg_item = {
            "id": f"msg-{uuid.uuid4().hex[:10]}",
            "sender": "user",
            "text": text,
            "timestamp": now,
        }

        # Update title if initial title was generic and user command provides better context
        title = conv.get("title", "")
        if title in ("New Conversation", "Conversation", "Untitled") or not title:
            title = generate_conversation_title(text)
            self._active_title = title

        if self._collection is not None:
            try:
                self._collection.update_one(
                    {"conversationId": conv_id},
                    {
                        "$push": {"messages": msg_item},
                        "$set": {
                            "userCommand": text,
                            "title": title,
                            "updatedAt": now,
                        },
                    },
                )
                TERMINAL_LOGGER.mongodb(f"Appended user message to conversation [{conv_id}] ('{title}')")
            except Exception as err:
                TERMINAL_LOGGER.error(f"Failed to record user message to MongoDB: {err}")

        # Broadcast update to frontend
        msg_serialized = {
            "id": msg_item["id"],
            "sender": "user",
            "text": text,
            "timestamp": now.isoformat(),
        }
        self._broadcast("message_added", {
            "conversationId": conv_id,
            "title": title,
            "message": msg_serialized,
        })

        return msg_item

    def record_assistant_response(
        self,
        response: str,
        language: str = "en",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record a generated assistant response into the active conversation."""
        text = str(response or "").strip()
        if not text:
            return {}

        now = datetime.now(timezone.utc)
        conv = self.get_or_create_active_conversation(language=language)
        conv_id = conv["conversationId"]

        msg_item = {
            "id": f"msg-{uuid.uuid4().hex[:10]}",
            "sender": "assistant",
            "text": text,
            "timestamp": now,
            "extra": extra or {},
        }

        if self._collection is not None:
            try:
                self._collection.update_one(
                    {"conversationId": conv_id},
                    {
                        "$push": {"messages": msg_item},
                        "$set": {
                            "assistantResponse": text,
                            "updatedAt": now,
                        },
                    },
                )
                TERMINAL_LOGGER.mongodb(f"Appended assistant response to conversation [{conv_id}]")
            except Exception as err:
                TERMINAL_LOGGER.error(f"Failed to record assistant response to MongoDB: {err}")

        msg_serialized = {
            "id": msg_item["id"],
            "sender": "assistant",
            "text": text,
            "timestamp": now.isoformat(),
            "extra": extra or {},
        }
        self._broadcast("message_added", {
            "conversationId": conv_id,
            "title": conv.get("title", self._active_title),
            "message": msg_serialized,
        })

        return msg_item

    def start_new_conversation(self) -> Dict[str, Any]:
        """
        Explicitly close the current active conversation session so the next user command
        starts a fresh conversation with a new ID and title.
        """
        with self._lock:
            old_id = self._active_conversation_id
            self._active_conversation_id = None
            self._active_title = ""
            TERMINAL_LOGGER.voice("User requested new conversation. Session reset.")
            self._broadcast("new_conversation_ready", {"previousConversationId": old_id})
            return {"success": True, "message": "Ready for new conversation."}

    def select_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Switch active conversation context to an existing conversation."""
        with self._lock:
            if self._collection is None:
                return None

            doc = self._collection.find_one({"conversationId": conversation_id})
            if not doc:
                # Also try matching by string _id for legacy documents
                try:
                    from bson import ObjectId
                    doc = self._collection.find_one({"_id": ObjectId(conversation_id)})
                except Exception:
                    pass

            if doc:
                self._active_conversation_id = doc.get("conversationId") or str(doc["_id"])
                self._active_title = doc.get("title") or "Conversation"
                serialized = self.serialize_conversation(doc)
                TERMINAL_LOGGER.mongodb(f"Selected conversation [{self._active_conversation_id}]: '{self._active_title}'")
                self._broadcast("conversation_selected", {"conversation": serialized})
                return serialized

            return None

    def list_conversations(self, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """List all conversations ordered newest-first."""
        if self._collection is None:
            return []

        try:
            # Sort newest first by updatedAt, falling back to createdAt
            docs = list(
                self._collection.find()
                .sort("updatedAt", -1)
                .skip(skip)
                .limit(limit)
            )
            return [self.serialize_conversation(d) for d in docs]
        except Exception as err:
            TERMINAL_LOGGER.error(f"Failed to list conversations: {err}")
            return []

    def get_conversation_by_id(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get a single conversation with all its messages in chronological order."""
        if self._collection is None:
            return None

        doc = self._collection.find_one({"conversationId": conversation_id})
        if not doc:
            try:
                from bson import ObjectId
                doc = self._collection.find_one({"_id": ObjectId(conversation_id)})
            except Exception:
                pass

        if doc:
            return self.serialize_conversation(doc)
        return None

    @staticmethod
    def serialize_conversation(doc: Dict[str, Any]) -> Dict[str, Any]:
        """Serialize MongoDB conversation document to JSON-safe dictionary."""
        d = dict(doc)
        mongo_id = str(d.pop("_id", ""))
        conv_id = d.get("conversationId") or mongo_id
        d["id"] = conv_id
        d["conversationId"] = conv_id

        # Title fallback
        if not d.get("title"):
            cmd = d.get("userCommand", "")
            d["title"] = generate_conversation_title(cmd) if cmd else "Conversation"

        # Date serialization
        if isinstance(d.get("createdAt"), datetime):
            d["createdAt"] = d["createdAt"].isoformat()
        if isinstance(d.get("updatedAt"), datetime):
            d["updatedAt"] = d["updatedAt"].isoformat()

        # Messages serialization
        raw_msgs = d.get("messages", [])
        serialized_msgs = []

        if raw_msgs:
            for m in raw_msgs:
                m_copy = dict(m)
                if isinstance(m_copy.get("timestamp"), datetime):
                    m_copy["timestamp"] = m_copy["timestamp"].isoformat()
                serialized_msgs.append(m_copy)
        else:
            # Legacy document migration on-the-fly: create messages from userCommand and assistantResponse
            user_cmd = d.get("userCommand", "").strip()
            assist_resp = d.get("assistantResponse", "").strip()
            c_time = d.get("createdAt", datetime.now(timezone.utc).isoformat())

            if user_cmd:
                serialized_msgs.append({
                    "id": f"msg-{conv_id}-u",
                    "sender": "user",
                    "text": user_cmd,
                    "timestamp": c_time,
                })
            if assist_resp:
                serialized_msgs.append({
                    "id": f"msg-{conv_id}-a",
                    "sender": "assistant",
                    "text": assist_resp,
                    "timestamp": d.get("updatedAt", c_time),
                })

        d["messages"] = serialized_msgs
        d["messageCount"] = len(serialized_msgs)
        return d


# Global singleton instance
CONVERSATION_MANAGER = ConversationManager()
