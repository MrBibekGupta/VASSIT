
from datetime import datetime, timezone
from typing import Literal, Optional, List, Dict, Any
import uuid

from pydantic import BaseModel, Field
from .conversation_manager import generate_conversation_title, CONVERSATION_MANAGER


class MessageItem(BaseModel):
    id: str = Field(default_factory=lambda: f"msg-{uuid.uuid4().hex[:10]}")
    sender: Literal["user", "assistant", "system"]
    text: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    extra: Optional[Dict[str, Any]] = None


class ConversationCreate(BaseModel):
    userCommand: str = Field(min_length=1, max_length=5000)
    assistantResponse: str = Field(min_length=1, max_length=5000)
    language: Literal["en", "ne"] = "en"
    title: Optional[str] = None
    conversationId: Optional[str] = None


class ConversationRecord(BaseModel):
    id: str
    conversationId: str
    title: str = "Conversation"
    userCommand: str = ""
    assistantResponse: str = ""
    language: Literal["en", "ne"] = "en"
    messages: List[MessageItem] = []
    createdAt: datetime
    updatedAt: datetime


def create_conversation_document(
    conversation: ConversationCreate,
) -> dict:
    now = datetime.now(timezone.utc)
    conv_id = conversation.conversationId or f"conv-{uuid.uuid4().hex[:12]}"
    title = conversation.title or generate_conversation_title(conversation.userCommand)

    user_msg = {
        "id": f"msg-{uuid.uuid4().hex[:10]}",
        "sender": "user",
        "text": conversation.userCommand.strip(),
        "timestamp": now,
    }
    assist_msg = {
        "id": f"msg-{uuid.uuid4().hex[:10]}",
        "sender": "assistant",
        "text": conversation.assistantResponse.strip(),
        "timestamp": now,
    }

    return {
        "conversationId": conv_id,
        "title": title,
        "messages": [user_msg, assist_msg],
        "userCommand": conversation.userCommand.strip(),
        "assistantResponse": conversation.assistantResponse.strip(),
        "language": conversation.language,
        "createdAt": now,
        "updatedAt": now,
    }
