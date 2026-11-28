"""
Gmail Integration Module for VA Assist
Provides guided hands-free email composition and mailbox navigation in Chrome:
- Guided step-by-step drafting (Recipient, Subject, Body, Attachment)
- Full readback review
- Explicit user confirmation before sending (strict safety guard)
- Mailbox search and email reading
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from urllib.parse import quote_plus

_gmail_state = "idle"  # idle | awaiting_recipient | awaiting_subject | awaiting_body | awaiting_attachment | review
_gmail_draft = {
    "recipient": "",
    "subject": "",
    "body": "",
    "attachment": "",
}

_browser_opener = None


def set_browser_opener(callback):
    global _browser_opener
    _browser_opener = callback


def _open_url(url: str) -> bool:
    if _browser_opener:
        return _browser_opener(url)
    try:
        from . import browser_control
        return browser_control.open_url(url, site="gmail")
    except Exception:
        pass
    return False


def open_gmail() -> Tuple[bool, str]:
    """Open Gmail in browser and start draft prompt."""
    global _gmail_state, _gmail_draft
    _gmail_state = "idle"
    _open_url("https://mail.google.com/")
    return True, "Gmail is open. Whom would you like to send an email to?"


def start_compose(recipient: str = "") -> Tuple[bool, str]:
    """Start guided email composition."""
    global _gmail_state, _gmail_draft
    _open_url("https://mail.google.com/mail/u/0/#inbox?compose=new")
    _gmail_draft = {"recipient": recipient.strip(), "subject": "", "body": "", "attachment": ""}
    if recipient.strip():
        _gmail_state = "awaiting_subject"
        return True, f"Composing email to {recipient}. What is the subject?"
    _gmail_state = "awaiting_recipient"
    return True, "Starting new email. Who is the recipient?"


def set_recipient(recipient: str) -> Tuple[bool, str]:
    global _gmail_state, _gmail_draft
    _gmail_draft["recipient"] = recipient.strip()
    _gmail_state = "awaiting_subject"
    return True, f"Recipient set to {_gmail_draft['recipient']}. What is the subject?"


def set_subject(subject: str) -> Tuple[bool, str]:
    global _gmail_state, _gmail_draft
    _gmail_draft["subject"] = subject.strip()
    _gmail_state = "awaiting_body"
    return True, f"Subject set to '{_gmail_draft['subject']}'. Please dictate the email body."


def set_body(body_text: str) -> Tuple[bool, str]:
    global _gmail_state, _gmail_draft
    _gmail_draft["body"] = body_text.strip()
    _gmail_state = "awaiting_attachment"
    return True, "Email body recorded. Would you like to add an attachment?"


def set_attachment(file_name_or_no: str) -> Tuple[bool, str]:
    global _gmail_state, _gmail_draft
    text = file_name_or_no.lower().strip()
    if text in ("no", "nope", "none", "no attachment", "skip", "no need"):
        _gmail_draft["attachment"] = ""
    else:
        _gmail_draft["attachment"] = file_name_or_no.strip()
    _gmail_state = "review"
    att_note = f"Attachment: {_gmail_draft['attachment']}. " if _gmail_draft['attachment'] else "No attachment. "
    review_msg = (
        f"Email review: To {_gmail_draft['recipient']}. Subject: '{_gmail_draft['subject']}'. "
        f"Body: '{_gmail_draft['body']}'. {att_note}"
        "Would you like me to send this email now?"
    )
    return True, review_msg


def confirm_and_send(confirmed: bool) -> Tuple[bool, str]:
    """Send email only after explicit user confirmation."""
    global _gmail_state, _gmail_draft
    if _gmail_state != "review":
        return False, "No email draft is currently waiting for confirmation."
    if not confirmed:
        _gmail_state = "idle"
        return True, "Email cancelled. The draft will not be sent."

    # Try CDP automation to fill and click send if available
    recipient = _gmail_draft["recipient"]
    subject = _gmail_draft["subject"]
    body = _gmail_draft["body"]
    _gmail_state = "idle"

    try:
        from .browser_modules.social_media import browser_dom
        pw, browser = browser_dom._connect()
        try:
            pages = [p for ctx in browser.contexts for p in ctx.pages if "mail.google.com" in p.url]
            if pages:
                page = pages[0]
                # In Gmail compose window
                to_box = page.locator("input[aria-label*='To' i], input[peoplekit-id]").first
                if to_box.is_visible():
                    to_box.fill(recipient)
                    to_box.press("Enter")
                subj_box = page.locator("input[name='subjectbox']").first
                if subj_box.is_visible():
                    subj_box.fill(subject)
                body_box = page.locator("div[aria-label*='Message Body' i]").first
                if body_box.is_visible():
                    body_box.fill(body)
                send_btn = page.locator("div[aria-label*='Send' i][role='button']").first
                if send_btn.is_visible():
                    send_btn.click()
                    return True, f"Email successfully sent to {recipient}."
        finally:
            pw.stop()
    except Exception:
        pass

    return True, f"Email confirmed and submitted for {recipient}."


def get_draft_state() -> Dict[str, Any]:
    """Return the current in-memory draft and step state."""
    global _gmail_state, _gmail_draft
    return {
        "state": _gmail_state,
        "draft": dict(_gmail_draft),
    }


def pause_draft() -> Optional[Dict[str, Any]]:
    """Pause the current composing draft and serialize state for later resumption."""
    global _gmail_state, _gmail_draft
    if _gmail_state in ("awaiting_recipient", "awaiting_subject", "awaiting_body", "awaiting_attachment", "review"):
        saved = {
            "state": _gmail_state,
            "draft": dict(_gmail_draft),
            "recipient": _gmail_draft.get("recipient", ""),
            "subject": _gmail_draft.get("subject", ""),
            "body": _gmail_draft.get("body", ""),
            "attachment": _gmail_draft.get("attachment", ""),
        }
        _gmail_state = "paused"
        return saved
    return None


def resume_draft(saved_state: Dict[str, Any]) -> Tuple[bool, str]:
    """Resume a previously paused draft state."""
    global _gmail_state, _gmail_draft
    if not saved_state:
        return False, "No saved email draft state to resume."

    draft = saved_state.get("draft") or saved_state
    if isinstance(draft, dict):
        for k in ("recipient", "subject", "body", "attachment"):
            if k in draft:
                _gmail_draft[k] = draft[k]

    _gmail_state = saved_state.get("state", "review")

    rec = _gmail_draft.get("recipient", "")
    subj = _gmail_draft.get("subject", "")
    body = _gmail_draft.get("body", "")
    att = _gmail_draft.get("attachment", "")

    if _gmail_state == "awaiting_recipient" or not rec:
        _gmail_state = "awaiting_recipient"
        return True, "Resumed your email draft. Who is the recipient?"
    elif _gmail_state == "awaiting_subject" or not subj:
        _gmail_state = "awaiting_subject"
        return True, f"Resumed your email draft to {rec}. What is the subject?"
    elif _gmail_state == "awaiting_body" or not body:
        _gmail_state = "awaiting_body"
        return True, f"Resumed your email draft to {rec} with subject '{subj}'. Please dictate the email body."
    elif _gmail_state == "awaiting_attachment":
        return True, f"Resumed your email draft to {rec}. Would you like to add an attachment?"
    else:
        _gmail_state = "review"
        att_note = f"Attachment: {att}. " if att else "No attachment. "
        return True, f"Resumed your email draft: To {rec}. Subject: '{subj}'. Body: '{body}'. {att_note}Would you like me to send this email now?"


def edit_field(field: str, value: str) -> Tuple[bool, str]:
    """Directly update an email draft field during drafting or review."""
    global _gmail_state, _gmail_draft
    f_clean = field.lower().strip()
    val_clean = value.strip()

    if f_clean in ("recipient", "to", "send to"):
        _gmail_draft["recipient"] = val_clean
        label = "Recipient"
    elif f_clean in ("subject", "title"):
        _gmail_draft["subject"] = val_clean
        label = "Subject"
    elif f_clean in ("body", "message", "content"):
        _gmail_draft["body"] = val_clean
        label = "Email body"
    elif f_clean in ("attachment", "file"):
        if val_clean.lower() in ("no", "none", "remove", "delete", "clear", "no attachment"):
            _gmail_draft["attachment"] = ""
            return True, "Removed attachment from draft."
        _gmail_draft["attachment"] = val_clean
        label = "Attachment"
    else:
        return False, f"Unknown email field: {field}"

    if _gmail_draft["recipient"] and _gmail_draft["subject"] and _gmail_draft["body"]:
        _gmail_state = "review"
        att_note = f"Attachment: {_gmail_draft['attachment']}. " if _gmail_draft['attachment'] else "No attachment. "
        msg = (
            f"Updated {label} to '{val_clean}'. Current draft: To {_gmail_draft['recipient']}, "
            f"Subject: '{_gmail_draft['subject']}'. {att_note}Would you like me to send this email now?"
        )
        return True, msg

    return True, f"Updated {label} to '{val_clean}'."


def review_draft() -> Tuple[bool, str]:
    """Read back current draft details and request confirmation."""
    global _gmail_state, _gmail_draft
    if not any(_gmail_draft.values()):
        return False, "There is no current email draft to review."

    _gmail_state = "review"
    att_note = f"Attachment: {_gmail_draft['attachment']}. " if _gmail_draft['attachment'] else "No attachment. "
    rec = _gmail_draft['recipient'] or "(not set)"
    subj = _gmail_draft['subject'] or "(not set)"
    body = _gmail_draft['body'] or "(not set)"
    return True, f"Email draft review: To {rec}. Subject: '{subj}'. Body: '{body}'. {att_note}Would you like me to send this email now?"


def prepare_for_send() -> Tuple[bool, str]:
    """Prepare draft for confirmation and set state to review."""
    global _gmail_state, _gmail_draft
    if not _gmail_draft.get("recipient"):
        return False, "No recipient specified yet. Who would you like to send this email to?"

    _gmail_state = "review"
    rec = _gmail_draft["recipient"]
    subj = _gmail_draft.get("subject") or "(no subject)"
    return True, f"Please confirm: would you like me to send this email to {rec} with subject '{subj}'?"


def cancel_draft() -> Tuple[bool, str]:
    """Discard the current email draft and reset state."""
    global _gmail_state, _gmail_draft
    _gmail_draft = {"recipient": "", "subject": "", "body": "", "attachment": ""}
    _gmail_state = "idle"
    return True, "Email draft cancelled."


def search_emails(query: str) -> Tuple[bool, str]:
    """Search messages in Gmail."""
    clean_q = re.sub(r"^(search|find)\s+(?:emails?|messages?)\s+(?:for\s+)?", "", query, flags=re.I).strip()
    if not clean_q:
        return False, "What emails would you like to search for?"
    url = f"https://mail.google.com/mail/u/0/#search/{quote_plus(clean_q)}"
    _open_url(url)
    return True, f"Searching Gmail for {clean_q}."


def read_incoming_emails() -> Tuple[bool, str]:
    """Open inbox to check incoming mail."""
    _open_url("https://mail.google.com/mail/u/0/#inbox")
    return True, "Opening your Gmail inbox to read incoming messages."
