"""
WhatsApp Communication Service Configuration & Constants.
Defines service identifiers, workflow states, call states, audio states,
DOM selectors, supported attachment formats, and timeouts.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Set

SERVICE_WHATSAPP = "whatsapp"
SERVICE_WHATSAPP_SHORT = "WhatsApp"
SERVICE_WHATSAPP_NAME = "WhatsApp Communication Service"

# URLs
WHATSAPP_WEB_URL = "https://web.whatsapp.com"

# Target Platforms
PLATFORM_WEB = "web"
PLATFORM_DESKTOP = "desktop"
PLATFORM_CHOICES = {PLATFORM_WEB, PLATFORM_DESKTOP}

# User-Specified Workflow States (Section 8)
STATE_WHATSAPP_NOT_OPEN = "WHATSAPP_NOT_OPEN"
STATE_WHATSAPP_OPEN = "WHATSAPP_OPEN"
STATE_WAITING_FOR_CONTACT = "WAITING_FOR_CONTACT"
STATE_SEARCHING_CONTACT = "SEARCHING_CONTACT"
STATE_CONTACT_SELECTED = "CONTACT_SELECTED"
STATE_WAITING_FOR_MESSAGE = "WAITING_FOR_MESSAGE"
STATE_DICTATING_MESSAGE = "DICTATING_MESSAGE"
STATE_MESSAGE_COMPOSED = "MESSAGE_COMPOSED"
STATE_WAITING_FOR_ATTACHMENT_DECISION = "WAITING_FOR_ATTACHMENT_DECISION"
STATE_WAITING_FOR_FILE_LOCATION = "WAITING_FOR_FILE_LOCATION"
STATE_LISTING_RECENT_FILES = "LISTING_RECENT_FILES"
STATE_WAITING_FOR_FILE_SELECTION = "WAITING_FOR_FILE_SELECTION"
STATE_ATTACHING_FILE = "ATTACHING_FILE"
STATE_ATTACHMENT_READY = "ATTACHMENT_READY"
STATE_WAITING_FOR_FINAL_CONFIRMATION = "WAITING_FOR_FINAL_CONFIRMATION"
STATE_SENDING_MESSAGE = "SENDING_MESSAGE"
STATE_MESSAGE_SENT = "MESSAGE_SENT"
STATE_MESSAGE_CANCELLED = "MESSAGE_CANCELLED"

# Workflow States (FSM & Backward Compatibility Aliases)
STATE_IDLE = "IDLE"
STATE_WHATSAPP_OPENING = "WHATSAPP_OPENING"
STATE_PLATFORM_SELECTION = "PLATFORM_SELECTION"
STATE_AUTHENTICATION_CHECK = "AUTHENTICATION_CHECK"
STATE_CONTACT_SELECTION = STATE_WAITING_FOR_CONTACT
STATE_CONTACT_SEARCHING = STATE_SEARCHING_CONTACT
STATE_CONTACT_VERIFICATION = "CONTACT_VERIFICATION"
STATE_CHAT_OPENING = "CHAT_OPENING"
STATE_CHAT_VERIFICATION = "CHAT_VERIFICATION"
STATE_MESSAGE_COMPOSITION = STATE_WAITING_FOR_MESSAGE
STATE_DATA_ENTRY = "DATA_ENTRY"
STATE_MESSAGE_REVIEW = "MESSAGE_REVIEW"
STATE_ATTACHMENT_SELECTION = STATE_WAITING_FOR_FILE_LOCATION
STATE_ATTACHMENT_VERIFICATION = "ATTACHMENT_VERIFICATION"
STATE_SEND_CONFIRMATION = STATE_WAITING_FOR_FINAL_CONFIRMATION
STATE_MESSAGE_SENDING = STATE_SENDING_MESSAGE
STATE_MESSAGE_VERIFICATION = "MESSAGE_VERIFICATION"
STATE_VOICE_MESSAGE_PREPARATION = "VOICE_MESSAGE_PREPARATION"
STATE_VOICE_MESSAGE_RECORDING = "VOICE_MESSAGE_RECORDING"
STATE_VOICE_MESSAGE_REVIEW = "VOICE_MESSAGE_REVIEW"
STATE_VOICE_MESSAGE_CONFIRMATION = "VOICE_MESSAGE_CONFIRMATION"
STATE_VOICE_MESSAGE_SENDING = "VOICE_MESSAGE_SENDING"
STATE_CALL_RECIPIENT_SELECTION = "CALL_RECIPIENT_SELECTION"
STATE_CALL_RECIPIENT_VERIFICATION = "CALL_RECIPIENT_VERIFICATION"
STATE_CALL_CONFIRMATION = "CALL_CONFIRMATION"
STATE_CALL_INITIATING = "CALL_INITIATING"
STATE_CALL_RINGING = "CALL_RINGING"
STATE_CALL_CONNECTING = "CALL_CONNECTING"
STATE_CALL_ACTIVE = "CALL_ACTIVE"
STATE_CALL_ENDING = "CALL_ENDING"
STATE_CALL_ENDED = "CALL_ENDED"
STATE_CONVERSATION_MANAGEMENT = "CONVERSATION_MANAGEMENT"
STATE_TASK_PAUSED = "TASK_PAUSED"
STATE_TASK_RESUMING = "TASK_RESUMING"
STATE_ERROR_RECOVERY = "ERROR_RECOVERY"

# Call States
CALL_STATE_IDLE = "IDLE"
CALL_STATE_RECIPIENT_SELECTION = "RECIPIENT_SELECTION"
CALL_STATE_RECIPIENT_VERIFICATION = "RECIPIENT_VERIFICATION"
CALL_STATE_CONFIRMATION = "CALL_CONFIRMATION"
CALL_STATE_INITIATING = "CALL_INITIATING"
CALL_STATE_RINGING = "RINGING"
CALL_STATE_CONNECTING = "CONNECTING"
CALL_STATE_CONNECTED = "CONNECTED"
CALL_STATE_ACTIVE = "ACTIVE"
CALL_STATE_BUSY = "BUSY"
CALL_STATE_REJECTED = "REJECTED"
CALL_STATE_UNANSWERED = "UNANSWERED"
CALL_STATE_FAILED = "FAILED"
CALL_STATE_ENDING = "ENDING"
CALL_STATE_ENDED = "ENDED"
CALL_STATE_UNKNOWN = "UNKNOWN"

# Audio & Microphone Lifecycle States
AUDIO_NORMAL_LISTENING = "NORMAL_LISTENING"
AUDIO_COMMAND_CAPTURE = "COMMAND_CAPTURE"
AUDIO_RECORDING_PREPARATION = "WHATSAPP_RECORDING_PREPARATION"
AUDIO_VOICE_RECORDING = "WHATSAPP_VOICE_RECORDING"
AUDIO_CALL_PREPARATION = "WHATSAPP_CALL_PREPARATION"
AUDIO_CALL_ACTIVE = "WHATSAPP_CALL_ACTIVE"
AUDIO_CALL_ENDING = "WHATSAPP_CALL_ENDING"
AUDIO_RECOVERY = "AUDIO_RECOVERY"

# WhatsApp Web Selectors (Accessible roles, stable attributes, and data-testids)
SELECTORS = {
    # Search & Navigation
    "search_box": [
        "div[contenteditable='true'][data-tab='3']",
        "div[role='textbox'][aria-label*='Search' i]",
        "div[title*='Search' i]",
        "div[data-testid='chat-list-search']",
    ],
    "clear_search": [
        "button[aria-label='Cancel search']",
        "span[data-icon='x-alt']",
    ],
    "chat_list_items": [
        "div[data-testid='cell-frame-container']",
        "div[role='listitem']",
        "div[data-testid='chat-list'] > div",
    ],
    # Active Conversation Header
    "active_chat_header": [
        "header div[role='button'] span[title]",
        "header span[title]",
        "div[data-testid='conversation-info-header'] span[title]",
    ],
    "chat_header_container": [
        "header",
        "div[data-testid='conversation-header']",
    ],
    # Compose Box
    "compose_box": [
        "footer div[contenteditable='true'][data-tab='10']",
        "footer div[role='textbox']",
        "div[data-testid='conversation-compose-box-input']",
    ],
    "send_button": [
        "button[data-testid='compose-btn-send']",
        "button span[data-icon='send']",
        "button[aria-label='Send']",
        "span[data-icon='send']",
    ],
    # Attachments
    "attach_button": [
        "div[data-testid='clip']",
        "button[aria-label='Attach']",
        "span[data-icon='plus']",
        "span[data-icon='attach-menu-plus']",
    ],
    "attach_document": [
        "input[type='file'][accept*='*']",
        "button[aria-label='Document']",
    ],
    "attach_image": [
        "input[type='file'][accept*='image']",
        "button[aria-label='Photos & videos']",
    ],
    "attachment_preview": [
        "div[data-testid='media-preview']",
        "div[data-testid='image-preview']",
        "div[data-testid='drawer-middle']",
    ],
    # Voice Messages (Push-to-talk)
    "voice_record_button": [
        "button[data-testid='ptt']",
        "button[aria-label='Voice message']",
        "span[data-icon='ptt']",
    ],
    "voice_stop_button": [
        "button[data-testid='ptt-stop']",
        "button[aria-label='Stop recording']",
    ],
    "voice_send_button": [
        "button[data-testid='ptt-send']",
        "button[aria-label='Send voice message']",
    ],
    "voice_cancel_button": [
        "button[data-testid='ptt-cancel']",
        "button[aria-label='Cancel recording']",
    ],
    "voice_preview": [
        "div[data-testid='ptt-draft']",
        "div[data-testid='voice-note-preview']",
    ],
    # Voice & Video Calls
    "voice_call_button": [
        "button[aria-label='Voice call']",
        "button[title='Voice call']",
        "div[role='button'][aria-label*='Voice call' i]",
        "div[role='button'][title*='Voice call' i]",
        "span[data-icon='audio-call']",
    ],
    "video_call_button": [
        "button[aria-label='Video call']",
        "button[title='Video call']",
        "div[role='button'][aria-label*='Video call' i]",
        "span[data-icon='video-call']",
    ],
    "end_call_button": [
        "button[aria-label='End call']",
        "button[title='End call']",
        "button[data-testid='call-end']",
        "span[data-icon='call-end']",
    ],
    "call_status_badge": [
        "div[data-testid='call-status']",
        "div[role='dialog'] span",
        "div[aria-label*='call' i]",
    ],
    # Authentication & Progress
    "qr_canvas": [
        "canvas[aria-label*='Scan' i]",
        "canvas",
        "div[data-testid='qrcode']",
    ],
    "startup_progress": [
        "div[data-testid='startup-progress']",
        "div[role='progressbar']",
    ],
}

# Supported Attachment Extensions & Max Size
SUPPORTED_ATTACHMENT_EXTENSIONS: Set[str] = {
    ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv",
    ".jpg", ".jpeg", ".png", ".gif", ".webp",
    ".mp4", ".mov", ".avi", ".mkv",
    ".mp3", ".wav", ".m4a", ".ogg",
    ".zip", ".rar", ".txt"
}
MAX_ATTACHMENT_SIZE_BYTES: int = 100 * 1024 * 1024  # 100 MB

# Timeouts (seconds)
TIMEOUT_PAGE_LOAD = 15.0
TIMEOUT_CONTACT_SEARCH = 8.0
TIMEOUT_MESSAGE_SEND = 10.0
TIMEOUT_CALL_CONNECT = 25.0
TIMEOUT_VOICE_RECORDING_MAX = 120.0
