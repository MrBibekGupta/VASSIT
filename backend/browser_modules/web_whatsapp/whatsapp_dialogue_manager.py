"""
WhatsApp Dialogue Manager for VA Assist.
Coordinates natural voice conversations across opening, platform selection,
contact resolution, message drafting, editing, attachments, voice messages,
live voice calls, and confirmations.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Callable, Dict, Optional, Tuple

from .whatsapp_attachments import WHATSAPP_ATTACHMENTS, WhatsAppAttachments
from .whatsapp_audio_manager import WHATSAPP_AUDIO_MANAGER, WhatsAppAudioManager
from .whatsapp_browser import WHATSAPP_BROWSER, WhatsAppBrowser
from .whatsapp_calling import WHATSAPP_CALLING, WhatsAppCalling
from .whatsapp_config import (
    CALL_STATE_ACTIVE,
    CALL_STATE_CONNECTED,
    CALL_STATE_RINGING,
    PLATFORM_DESKTOP,
    PLATFORM_WEB,
    STATE_ATTACHING_FILE,
    STATE_ATTACHMENT_READY,
    STATE_ATTACHMENT_SELECTION,
    STATE_CALL_ACTIVE,
    STATE_CALL_CONFIRMATION,
    STATE_CONTACT_SELECTION,
    STATE_DATA_ENTRY,
    STATE_DICTATING_MESSAGE,
    STATE_IDLE,
    STATE_LISTING_RECENT_FILES,
    STATE_MESSAGE_CANCELLED,
    STATE_MESSAGE_COMPOSED,
    STATE_MESSAGE_COMPOSITION,
    STATE_MESSAGE_REVIEW,
    STATE_MESSAGE_SENT,
    STATE_PLATFORM_SELECTION,
    STATE_SEARCHING_CONTACT,
    STATE_SEND_CONFIRMATION,
    STATE_SENDING_MESSAGE,
    STATE_TASK_PAUSED,
    STATE_VOICE_MESSAGE_CONFIRMATION,
    STATE_VOICE_MESSAGE_RECORDING,
    STATE_WAITING_FOR_ATTACHMENT_DECISION,
    STATE_WAITING_FOR_CONTACT,
    STATE_WAITING_FOR_FILE_LOCATION,
    STATE_WAITING_FOR_FILE_SELECTION,
    STATE_WAITING_FOR_FINAL_CONFIRMATION,
    STATE_WAITING_FOR_MESSAGE,
    STATE_WHATSAPP_OPEN,
    STATE_WHATSAPP_OPENING,
)
from .whatsapp_contacts import WHATSAPP_CONTACTS, WhatsAppContacts
from .whatsapp_context import WHATSAPP_CONTEXT, WhatsAppContext
from .whatsapp_desktop import WHATSAPP_DESKTOP, WhatsAppDesktop
from .whatsapp_messaging import WHATSAPP_MESSAGING, WhatsAppMessaging
from .whatsapp_response_manager import WHATSAPP_RESPONSE_MANAGER, WhatsAppResponseManager
from .whatsapp_state_manager import WHATSAPP_STATE_MANAGER, WhatsAppStateManager
from .whatsapp_voice_message import WHATSAPP_VOICE_MESSAGE, WhatsAppVoiceMessage

logger = logging.getLogger(__name__)


def log_whatsapp_event(message: str):
    """Structured terminal logging conforming to Section 11 specifications."""
    logger.info(f"[WHATSAPP] {message}")
    print(f"[WHATSAPP] {message}", flush=True)


class WhatsAppDialogueManager:
    """Orchestrates natural voice conversation for WhatsApp operations."""

    def __init__(
        self,
        browser: Optional[WhatsAppBrowser] = None,
        desktop: Optional[WhatsAppDesktop] = None,
        contacts: Optional[WhatsAppContacts] = None,
        messaging: Optional[WhatsAppMessaging] = None,
        attachments: Optional[WhatsAppAttachments] = None,
        voice_msg: Optional[WhatsAppVoiceMessage] = None,
        calling: Optional[WhatsAppCalling] = None,
        context: Optional[WhatsAppContext] = None,
        state_mgr: Optional[WhatsAppStateManager] = None,
        response_mgr: Optional[WhatsAppResponseManager] = None,
    ):
        self.browser = browser or WHATSAPP_BROWSER
        self.desktop = desktop or WHATSAPP_DESKTOP
        self.contacts = contacts or WHATSAPP_CONTACTS
        self.messaging = messaging or WHATSAPP_MESSAGING
        self.attachments = attachments or WHATSAPP_ATTACHMENTS
        self.voice_msg = voice_msg or WHATSAPP_VOICE_MESSAGE
        self.calling = calling or WHATSAPP_CALLING
        self.context = context or WHATSAPP_CONTEXT
        self.state_mgr = state_mgr or WHATSAPP_STATE_MANAGER
        self.response_mgr = response_mgr or WHATSAPP_RESPONSE_MANAGER

    def set_dialogue_state(self, new_state: str, pending_question: str = ""):
        """Helper to transition state and emit standard telemetry."""
        self.state_mgr.set_state(new_state, pending_question=pending_question)
        log_whatsapp_event(f"State changed: {new_state}")

    def handle_user_input(self, user_text: str, broadcast_fn: Optional[Callable] = None) -> Tuple[bool, str]:
        """Main conversational dispatcher for all WhatsApp turns."""
        clean_text = user_text.strip()
        cmd = clean_text.lower()
        state = self.state_mgr.state

        logger.info(f"[WhatsAppDialogue] Turn in state '{state}': '{clean_text}'")

        # ---------------------------------------------------------------------
        # 0. Live Call Active Controls (Highest Priority)
        # ---------------------------------------------------------------------
        if self.calling.is_call_active():
            if any(p in cmd for p in ("end call", "end the call", "hang up", "finish call", "disconnect whatsapp", "stop call")):
                ok, msg = self.calling.end_call()
                self.set_dialogue_state(STATE_IDLE)
                return ok, msg

            if any(cmd.startswith(p) for p in ("open ", "launch ", "switch to ", "search ")):
                return False, "You have an active WhatsApp voice call. Would you like to keep the call active while switching, or end the call first?"

            return True, "Call is currently active. You can say 'hang up' or 'end the call' when you're finished."

        # Guard: General search commands must NEVER be processed by WhatsApp
        if (
            re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?)\s*", cmd, re.I)
            and not any(cmd.startswith(p) for p in ("find contact", "search contact", "search whatsapp", "search in whatsapp", "search chat"))
        ):
            return False, "This command is a general search operation and does not belong to WhatsApp."

        # ---------------------------------------------------------------------
        # 1. Explicit Open Commands
        # ---------------------------------------------------------------------
        if any(cmd == p or cmd.startswith(p) for p in (
            "open whatsapp", "launch whatsapp", "start whatsapp",
            "open my whatsapp", "start whatsapp on my laptop", "whatsapp खोल्नुहोस्",
        )):
            if "web" in cmd:
                return self._open_platform(PLATFORM_WEB, broadcast_fn)
            if "desktop" in cmd:
                return self._open_platform(PLATFORM_DESKTOP, broadcast_fn)

            has_desktop = self.desktop.is_installed()
            if has_desktop:
                self.set_dialogue_state(
                    STATE_PLATFORM_SELECTION,
                    pending_question="Which would you like to open: WhatsApp Web in Chrome or the WhatsApp Desktop application?",
                )
                return True, "Which would you like to open: WhatsApp Web in Chrome or the WhatsApp Desktop application?"
            else:
                return self._open_platform(PLATFORM_WEB, broadcast_fn)

        if "open web whatsapp" in cmd or "open whatsapp web" in cmd:
            return self._open_platform(PLATFORM_WEB, broadcast_fn)

        if "open whatsapp desktop" in cmd:
            return self._open_platform(PLATFORM_DESKTOP, broadcast_fn)

        # ---------------------------------------------------------------------
        # 2. Platform Selection State (Web vs Desktop)
        # ---------------------------------------------------------------------
        if state == STATE_PLATFORM_SELECTION:
            if "desktop" in cmd or "app" in cmd or "application" in cmd:
                return self._open_platform(PLATFORM_DESKTOP, broadcast_fn)
            return self._open_platform(PLATFORM_WEB, broadcast_fn)

        # ---------------------------------------------------------------------
        # 3. Voice Calling Directives (Priority over message drafting)
        # ---------------------------------------------------------------------
        m_call = re.search(r"^(?:make\s+a\s+whatsapp\s+call\s+to|call\s+(?:on\s+whatsapp\s+)?|whatsapp\s+call\s+(?:to\s+)?|voice\s+call\s+)(.+)", cmd)
        if m_call and not any(w in cmd for w in ("video", "phone call")):
            raw_target = m_call.group(1).replace("on whatsapp", "").strip()
            pronoun_target = self.context.resolve_pronoun_reference(raw_target)
            if pronoun_target:
                self.context.pending_confirmation = {"action": "initiate_call", "contact": pronoun_target}
                self.set_dialogue_state(STATE_CALL_CONFIRMATION)
                prompt = self.calling.build_call_confirmation_prompt(pronoun_target)
                return True, prompt

            status, candidates, msg = self.contacts.search_and_resolve(raw_target)
            if status == "EXACT_MATCH":
                matched = candidates[0]
                self.contacts.open_verified_chat(matched)
                self.context.pending_confirmation = {"action": "initiate_call", "contact": matched}
                self.set_dialogue_state(STATE_CALL_CONFIRMATION)
                prompt = self.calling.build_call_confirmation_prompt(matched)
                return True, prompt
            elif status == "MULTIPLE_MATCHES":
                return True, msg
            else:
                return False, msg

        if any(cmd == p for p in ("end call", "end the call", "hang up", "finish call")):
            ok, msg = self.calling.end_call()
            self.set_dialogue_state(STATE_IDLE)
            return ok, msg

        # ---------------------------------------------------------------------
        # 4. Attachment Decision State (Yes/No to attaching a document)
        # ---------------------------------------------------------------------
        if state == STATE_WAITING_FOR_ATTACHMENT_DECISION:
            # Positive: User wants to attach a document
            if any(cmd == p or cmd.startswith(p) for p in (
                "yes", "yeah", "yep", "sure", "attach document", "attach a document",
                "attach file", "attach", "send document", "please", "yes please",
                "add file", "add document", "हजुर", "हुन्छ"
            )):
                log_whatsapp_event("Attachment requested")
                self.set_dialogue_state(
                    STATE_WAITING_FOR_FILE_LOCATION,
                    pending_question="Where would you like to select your document from: Documents or Desktop?",
                )
                return True, "Where would you like to select your document from: Documents or Desktop?"

            # Negative: User skips attachment -> go to final send confirmation
            if any(cmd == p or cmd.startswith(p) for p in (
                "no", "nope", "nah", "no attachment", "don't attach", "send without attachment",
                "no document", "skip", "no thanks", "no thank you"
            )):
                log_whatsapp_event("No attachment requested")
                self.context.pending_confirmation = {"action": "send_message"}
                self.set_dialogue_state(
                    STATE_WAITING_FOR_FINAL_CONFIRMATION,
                    pending_question="Your message is ready. Can I send it?",
                )
                rec = self.context.verified_recipient or "the recipient"
                return True, f"Your message to {rec} is ready. Can I send it?"

            # Cancellation: User cancels message sending
            if any(cmd == p or cmd.startswith(p) for p in (
                "cancel", "cancel message", "discard", "discard draft", "stop", "never mind", "रद्द गर्नुहोस्"
            )):
                log_whatsapp_event("Sending cancelled by user")
                self.context.pending_confirmation = None
                self.context.current_draft = ""
                self.context.current_attachment = None
                self.set_dialogue_state(STATE_IDLE)
                return True, "I've cancelled sending the message. Your message was not sent and the draft was discarded."

        # ---------------------------------------------------------------------
        # 5. File Location Selection State (Documents vs Desktop)
        # ---------------------------------------------------------------------
        if state == STATE_WAITING_FOR_FILE_LOCATION:
            # Cancellation check
            if any(cmd == p or cmd.startswith(p) for p in ("cancel", "don't attach", "skip", "no", "never mind", "none")):
                log_whatsapp_event("Attachment selection cancelled")
                self.context.current_attachment = None
                self.context.listed_recent_files.clear()
                self.context.pending_confirmation = {"action": "send_message"}
                self.set_dialogue_state(STATE_WAITING_FOR_FINAL_CONFIRMATION)
                rec = self.context.verified_recipient or "the recipient"
                return True, f"Attachment cancelled. Your message to {rec} is ready. Can I send it?"

            loc = ""
            if "desktop" in cmd:
                loc = "Desktop"
            elif "document" in cmd or "doc" in cmd:
                loc = "Documents"

            if loc:
                log_whatsapp_event(f"Scanning {loc} folder")
                ok, files, speech = self.attachments.get_recent_documents(loc, max_files=5)
                self.context.listed_recent_files = files
                self.context.recent_file_location = loc
                log_whatsapp_event(f"Found {len(files)} recent documents")

                if not files:
                    self.set_dialogue_state(STATE_WAITING_FOR_FINAL_CONFIRMATION)
                    self.context.pending_confirmation = {"action": "send_message"}
                    rec = self.context.verified_recipient or "the recipient"
                    return True, f"{speech} Your message to {rec} is ready. Can I send it without an attachment?"

                self.set_dialogue_state(
                    STATE_WAITING_FOR_FILE_SELECTION,
                    pending_question="Which document would you like to send?",
                )
                return True, speech
            else:
                return True, "Where would you like to select your document from: Documents or Desktop?"

        # ---------------------------------------------------------------------
        # 6. File Selection State (Choosing 1 of the 5 files)
        # ---------------------------------------------------------------------
        if state == STATE_WAITING_FOR_FILE_SELECTION:
            # Cancellation check
            if any(cmd == p or cmd.startswith(p) for p in ("cancel", "don't attach", "skip", "no", "never mind", "none")):
                log_whatsapp_event("Attachment selection cancelled")
                self.context.current_attachment = None
                self.context.listed_recent_files.clear()
                self.context.pending_confirmation = {"action": "send_message"}
                self.set_dialogue_state(STATE_WAITING_FOR_FINAL_CONFIRMATION)
                rec = self.context.verified_recipient or "the recipient"
                return True, f"Attachment cancelled. Your message to {rec} is ready. Can I send it?"

            matched_file, ambiguous, msg = self.attachments.resolve_file_selection(
                clean_text, self.context.listed_recent_files
            )
            if matched_file:
                log_whatsapp_event(f"Staging document attachment: {matched_file['name']}")
                self.attachments.stage_attachment(matched_file["path"])
                log_whatsapp_event(f"Document verified in composer: {matched_file['name']}")
                self.context.pending_confirmation = {"action": "send_message_with_attachment", "file": matched_file}
                self.set_dialogue_state(
                    STATE_WAITING_FOR_FINAL_CONFIRMATION,
                    pending_question=f"{matched_file['name']} is attached. Your message and document are ready. Would you like me to send them?",
                )
                return True, f"{matched_file['name']} is attached. Your message and document are ready. Would you like me to send them?"
            elif ambiguous:
                return True, msg
            else:
                return True, msg

        # ---------------------------------------------------------------------
        # 7. Draft Review & Editing Directives (Applicable whenever draft exists)
        # ---------------------------------------------------------------------
        if any(cmd == p for p in ("read my message again", "read message again", "read draft", "read message")):
            if not self.context.current_draft:
                return True, "Your message draft is currently empty."
            rec = self.context.verified_recipient or "the recipient"
            return True, f"Your draft to {rec} is: '{self.context.current_draft}'."

        if any(cmd == p for p in ("change message", "change the message", "edit message")):
            self.context.current_draft = ""
            return True, "What should the new message say?"

        if any(cmd == p for p in ("correct last sentence", "remove that sentence", "delete last sentence")):
            updated = self.messaging.remove_last_sentence()
            return True, f"Updated draft: '{updated}'."

        if "more professional" in cmd:
            updated = self.messaging.transform_tone("professional")
            return True, f"Refined draft: '{updated}'. Would you like to send it?"

        if "shorter" in cmd:
            updated = self.messaging.transform_tone("concise")
            return True, f"Shortened draft: '{updated}'. Would you like to send it?"

        if any(cmd == p for p in ("cancel", "cancel message", "cancel sending", "discard message", "discard draft", "cancel draft")):
            self.set_dialogue_state(STATE_IDLE)
            return True, self.messaging.discard_draft()

        # ---------------------------------------------------------------------
        # 8. Final Send / Action Confirmation State
        # ---------------------------------------------------------------------
        if state in (STATE_WAITING_FOR_FINAL_CONFIRMATION, STATE_SEND_CONFIRMATION, STATE_VOICE_MESSAGE_CONFIRMATION, STATE_CALL_CONFIRMATION):
            action_type = self.context.pending_confirmation.get("action") if self.context.pending_confirmation else ("send_message_with_attachment" if self.context.current_attachment else "send_message")

            # Positive confirmation to send
            if any(cmd == p or cmd.startswith(p) for p in ("yes", "send", "send it", "confirm", "sure", "go ahead", "do it", "please send", "हजुर", "हुन्छ")):
                rec = self.context.verified_recipient or "the recipient"

                if action_type in ("send_message_with_attachment", "send_attachment") and self.context.current_attachment:
                    log_whatsapp_event(f"Sending message and attachment to {rec}")
                    if self.context.current_draft:
                        self.messaging.send_message(confirmed=True)
                    self.attachments.send_attachment(confirmed=True)
                    log_whatsapp_event("Message and attachment sent successfully")
                    self.set_dialogue_state(STATE_IDLE)
                    self.context.current_draft = ""
                    self.context.current_attachment = None
                    self.context.pending_confirmation = None
                    return True, f"Your message and document have been sent successfully to {rec}."

                elif action_type == "send_message" or self.context.current_draft:
                    log_whatsapp_event(f"Sending message to {rec}")
                    self.messaging.send_message(confirmed=True)
                    log_whatsapp_event("Message sent successfully")
                    self.set_dialogue_state(STATE_IDLE)
                    self.context.current_draft = ""
                    self.context.pending_confirmation = None
                    return True, f"Your message has been sent successfully to {rec}."

                elif action_type == "send_voice_message":
                    self.context.pending_confirmation = None
                    ok, msg = self.voice_msg.send_voice_message(confirmed=True)
                    self.set_dialogue_state(STATE_IDLE)
                    return ok, msg

                elif action_type == "initiate_call":
                    target_contact = self.context.pending_confirmation.get("contact")
                    self.context.pending_confirmation = None
                    ok, msg = self.calling.initiate_voice_call(target_contact, confirmed=True)
                    self.set_dialogue_state(STATE_CALL_ACTIVE)
                    self.response_mgr.format_call_status(target_contact.get("name"), "RINGING", 0.0, broadcast_fn)
                    return ok, msg

            # Negative cancellation
            if any(cmd == p or cmd.startswith(p) for p in ("no", "cancel", "don't send", "discard", "stop", "never mind", "रद्द गर्नुहोस्")):
                log_whatsapp_event("Sending cancelled by user")
                self.context.pending_confirmation = None
                self.context.current_draft = ""
                self.context.current_attachment = None
                self.set_dialogue_state(STATE_IDLE)
                return True, "I've cancelled sending the message. Your message was not sent and the draft was discarded."

        # ---------------------------------------------------------------------
        # 8. Candidate Disambiguation (Multiple Matches)
        # ---------------------------------------------------------------------
        if self.context.pending_candidates and len(self.context.pending_candidates) > 1:
            candidate = self.context.resolve_ordinal_candidate(cmd)
            if not candidate:
                for c in self.context.pending_candidates:
                    if c["name"].lower() in cmd or cmd in c["name"].lower():
                        candidate = c
                        break
            if candidate:
                self.context.pending_candidates.clear()
                self.contacts.open_verified_chat(candidate)
                header = self.browser.verify_active_chat() or candidate["name"]
                log_whatsapp_event(f"Opening chat with {candidate['name']}")
                log_whatsapp_event(f"Verified chat header: {header}")
                self.response_mgr.format_contact_card(candidate, broadcast_fn)
                self.set_dialogue_state(
                    STATE_WAITING_FOR_MESSAGE,
                    pending_question=f"{candidate['name']}'s chat is open. What message would you like to send?",
                )
                return True, f"{candidate['name']}'s chat is open. What message would you like to send?"

        # ---------------------------------------------------------------------
        # 9. Contact Search & Selection
        # Triggers when in WAITING_FOR_CONTACT state, or via explicit phrases:
        # e.g. "Ekraj Dhamala", "Open Ekraj Dhamala message box", "I want to send message to Ekraj Dhamala"
        # ---------------------------------------------------------------------
        m_msg_to = re.search(r"^(?:(?:i\s+want\s+to\s+)?send\s+(?:a\s+)?(?:whatsapp\s+)?message\s+to|message\s+|tell\s+)(.+?)(?:\s+(?:that|saying|:)\s+(.+))?$", clean_text, re.I)
        m_open_box = re.search(r"^(?:find\s+contact|search\s+contact|open\s+chat\s+with|chat\s+with|open\s+(?:the\s+)?(?:chat|message\s*box)\s+(?:with|for)\s+|open\s+([a-zA-Z0-9_\s]+?)\s+(?:message\s*box|chat)$)\s*(.*)", clean_text, re.I)

        should_check_contact = (
            state in (STATE_WAITING_FOR_CONTACT, STATE_CONTACT_SELECTION)
            or bool(m_msg_to)
            or bool(m_open_box)
        )

        if should_check_contact and not any(w in cmd for w in ("voice message", "voice note", "voice call")):
            target_query = ""
            direct_body = ""

            if m_msg_to:
                target_query = m_msg_to.group(1).strip()
                direct_body = m_msg_to.group(2).strip() if m_msg_to.group(2) else ""
            elif m_open_box:
                target_query = (m_open_box.group(1) or m_open_box.group(2) or "").strip()
            else:
                target_query = clean_text

            # Clean query of boilerplate
            target_query = re.sub(
                r"^(?:(?:i\s+want\s+to\s+)?send\s+(?:a\s+)?(?:whatsapp\s+)?message\s+to|open\s+chat\s+with|chat\s+with|open\s+(?:the\s+)?(?:chat|message\s*box)\s+(?:with|for)\s+|find\s+contact|search\s+contact|open\s+)",
                "",
                target_query,
                flags=re.I,
            ).strip()
            target_query = re.sub(r"\s+(?:message\s*box|chat)$", "", target_query, flags=re.I).strip()

            if target_query:
                # Check pronoun
                pronoun_target = self.context.resolve_pronoun_reference(target_query)
                if pronoun_target:
                    self.contacts.open_verified_chat(pronoun_target)
                    header = self.browser.verify_active_chat() or pronoun_target["name"]
                    log_whatsapp_event(f"Opening chat with {pronoun_target['name']}")
                    log_whatsapp_event(f"Verified chat header: {header}")
                    if direct_body:
                        self.messaging.set_draft(direct_body)
                        self.context.pending_confirmation = {"action": "send_message"}
                        self.set_dialogue_state(STATE_SEND_CONFIRMATION)
                        return True, self.messaging.build_confirmation_prompt()
                    else:
                        self.set_dialogue_state(
                            STATE_WAITING_FOR_MESSAGE,
                            pending_question=f"{pronoun_target['name']}'s chat is open. What message would you like to send?",
                        )
                        return True, f"{pronoun_target['name']}'s chat is open. What message would you like to send?"

                status, candidates, s_msg = self.contacts.search_and_resolve(target_query)
                if status == "EXACT_MATCH":
                    matched = candidates[0]
                    log_whatsapp_event(f"Searching for contact: {matched['name']}")
                    self.contacts.open_verified_chat(matched)
                    header = self.browser.verify_active_chat() or matched["name"]
                    log_whatsapp_event(f"Opening chat with {matched['name']}")
                    log_whatsapp_event(f"Verified chat header: {header}")

                    if direct_body:
                        self.messaging.set_draft(direct_body)
                        self.context.pending_confirmation = {"action": "send_message"}
                        self.set_dialogue_state(STATE_SEND_CONFIRMATION)
                        return True, self.messaging.build_confirmation_prompt()
                    else:
                        self.set_dialogue_state(
                            STATE_WAITING_FOR_MESSAGE,
                            pending_question=f"{matched['name']}'s chat is open. What message would you like to send?",
                        )
                        return True, f"{matched['name']}'s chat is open. What message would you like to send?"

                elif status == "MULTIPLE_MATCHES":
                    log_whatsapp_event(f"Multiple matches found for: {target_query}")
                    return True, s_msg
                else:
                    log_whatsapp_event(f"No contact found for: {target_query}")
                    return True, s_msg

        # ---------------------------------------------------------------------
        # 10. Direct Attachment Commands (e.g. "attach file C:/path.pdf")
        # ---------------------------------------------------------------------
        m_attach = re.search(r"^(?:send\s+attachment|attach\s+file|send\s+file|attach)\b\s*(.+)?", cmd)
        if m_attach and state in (STATE_WAITING_FOR_MESSAGE, STATE_DICTATING_MESSAGE, STATE_MESSAGE_COMPOSITION):
            # In message drafting mode, only treat as attachment command if explicit file indicator is present
            if not any(indicator in cmd for indicator in (".pdf", ".docx", ".doc", ".xlsx", ".xls", ".txt", ".png", ".jpg", ":\\", ":/", "file ")):
                m_attach = None

        if m_attach:
            file_hint = m_attach.group(1).strip() if m_attach.group(1) else ""
            file_hint = re.sub(r"^file\s+", "", file_hint, flags=re.I).strip()
            if not file_hint:
                return False, "Please specify the file or document you would like to attach."
            ok, msg = self.attachments.stage_attachment(file_hint)
            if ok:
                self.context.pending_confirmation = {"action": "send_attachment"}
                self.set_dialogue_state(STATE_WAITING_FOR_FINAL_CONFIRMATION)
                prompt = self.attachments.build_confirmation_prompt()
                return True, f"{msg} {prompt}"
            return False, msg

        # ---------------------------------------------------------------------
        # 11. Voice Message Directives (Real Microphone)
        # ---------------------------------------------------------------------
        if any(cmd == p for p in ("send a voice message", "send voice message", "record voice message", "voice message")):
            ok, msg = self.voice_msg.start_recording()
            if ok:
                self.set_dialogue_state(STATE_VOICE_MESSAGE_RECORDING)
            return ok, msg

        if any(cmd == p for p in ("stop recording", "finish recording", "done recording")):
            ok, msg = self.voice_msg.stop_recording()
            if ok:
                self.context.pending_confirmation = {"action": "send_voice_message"}
                self.set_dialogue_state(STATE_VOICE_MESSAGE_CONFIRMATION)
            return ok, msg

        if any(cmd == p for p in ("discard recording", "cancel voice message", "discard voice message")):
            return self.voice_msg.discard_voice_message()

        # ---------------------------------------------------------------------
        # 13. Message Drafting & Completion
        # Handles completion phrases: "I am done", "I'm done", "That's all",
        # "Finish the message", "Complete".
        # ---------------------------------------------------------------------
        if state in (STATE_WAITING_FOR_MESSAGE, STATE_DICTATING_MESSAGE, STATE_MESSAGE_COMPOSITION):
            # Check completion phrases
            completion_regex = r"(?:[.,!?;\s]|^)(?:i\s+am\s+done|i'm\s+done|that's\s+all|that\s+is\s+all|finish\s+(?:the\s+)?message|complete|that's\s+it|all\s+done)[.!]?$"
            is_just_completion = bool(re.search(r"^(?:i\s+am\s+done|i'm\s+done|that's\s+all|that\s+is\s+all|finish\s+(?:the\s+)?message|complete|that's\s+it|all\s+done)[.!]?$", cmd))

            if is_just_completion:
                if self.context.current_draft:
                    composed_text = self.context.current_draft
                else:
                    return True, "What message would you like to send?"
            else:
                # Strip completion phrase if present at the end
                composed_text = re.sub(completion_regex, "", clean_text, flags=re.I).strip()
                if not composed_text:
                    return True, "What message would you like to send?"
                self.context.current_draft = composed_text

            if not self.context.current_draft or not self.context.current_draft.strip():
                return True, "What message would you like to send?"

            # Clean duplicate trailing punctuation from draft
            clean_draft = self.context.current_draft.strip()
            clean_draft = re.sub(r"\.{2,}$", ".", clean_draft)
            self.context.current_draft = clean_draft
            dot = "" if clean_draft.endswith((".", "!", "?")) else "."

            log_whatsapp_event(f"Message composed: {self.context.current_draft}")
            self.set_dialogue_state(
                STATE_WAITING_FOR_ATTACHMENT_DECISION,
                pending_question="Would you like to attach a document?",
            )
            rec = self.context.verified_recipient or "the recipient"
            return True, f"Your message to {rec} is: {clean_draft}{dot} Would you like to attach a document?"

        # The welcome message must ONLY appear when the user explicitly asks to open or activate WhatsApp,
        # or when a legitimate WhatsApp workflow requires it. It must NEVER appear as a generic fallback.
        is_explicit_open = any(cmd == p or cmd.startswith(p) for p in (
            "open whatsapp", "launch whatsapp", "start whatsapp", "whatsapp web", "open web whatsapp", "open whatsapp web", "whatsapp desktop"
        ))
        if is_explicit_open or state == STATE_PLATFORM_SELECTION:
            return True, "WhatsApp is ready. You can find contacts, compose messages, send attachments, or start a voice call."

        return False, "I didn't recognize that WhatsApp command. You can find contacts, compose messages, send attachments, or start a voice call."

    def _open_platform(self, platform: str, broadcast_fn: Optional[Callable]) -> Tuple[bool, str]:
        """Open either Web or Desktop platform."""
        self.context.active_platform = platform

        if platform == PLATFORM_DESKTOP:
            log_whatsapp_event("Opening WhatsApp Desktop")
            ok, msg = self.desktop.open_desktop()
            if ok:
                self.set_dialogue_state(
                    STATE_WAITING_FOR_CONTACT,
                    pending_question="Who would you like to communicate with?",
                )
                return True, "Opening WhatsApp Desktop. Who would you like to communicate with?"
            return False, msg

        log_whatsapp_event("Opening WhatsApp Web")
        ok, msg = self.browser.open_whatsapp_web()
        if ok:
            log_whatsapp_event("WhatsApp Web is open")
            auth_info = self.browser.check_auth_status()
            if auth_info.get("qr_required"):
                self.set_dialogue_state(STATE_IDLE)
                return True, "WhatsApp Web is open. Please scan the QR code in Chrome to log in."
            self.set_dialogue_state(
                STATE_WAITING_FOR_CONTACT,
                pending_question="Who would you like to message?",
            )
            return True, "WhatsApp Web is open. Who would you like to message?"
        return False, msg


WHATSAPP_DIALOGUE_MANAGER = WhatsAppDialogueManager()
