
"""
Unified Command Dispatcher for VA Assist
Routes classified intents to backend subsystems:
- Browser control, universal search & result navigation
- Live news headline & page reading
- Social media automation (Facebook, Instagram, TikTok, etc.)
- Dedicated YouTube automation
- Microsoft Word and Excel
- Gmail
- Conversational AI
- Spoken TTS output & MongoDB persistence
- Real-time broadcast to frontend
"""

from __future__ import annotations

import os
import re
import time
from typing import Dict, Any, Tuple, Optional, Callable

from .intent_engine import IntentEngine, GLOBAL_CONTEXT
from .excel_control import ExcelController
from .word_control import WordController
from . import gmail_control
from . import social_media
from .browser_modules.youtube import youtube_control
from .ai_assistant import ask_ai, is_ai_available
from . import app_launcher
from .service_manager import (
    SERVICE_MANAGER,
    GLOBAL_ROUTER,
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
    SERVICE_WHATSAPP,
    SERVICE_ACCESSIBILITY,
    SERVICE_AI_ASSISTANT,
    SERVICE_WEBSITE_INFO,
)
from .website_info_service import WEBSITE_INFO_SERVICE
from .conversation_context import CONVERSATION_CONTEXT
from .multi_step_planner import MULTI_STEP_PLANNER
from .response_generator import RESPONSE_GENERATOR
from .conversational_ai import (
    CONVERSATION_CONTROLLER,
    TYPE_A_CONVERSATION,
    TYPE_B_BACKGROUND_SEARCH,
    TYPE_C_EXPLICIT_OPERATION,
)
from .terminal_logger import TERMINAL_LOGGER
from .conversation_manager import CONVERSATION_MANAGER


# ---------------------------------------------------------
# Subsystem singletons and shared state
# ---------------------------------------------------------

_word_controller: Optional[WordController] = None
_excel_controller: Optional[ExcelController] = None
_tts_speaker: Optional[Callable[[str], bool]] = None
_broadcast_callback: Optional[Callable[[Dict[str, Any]], None]] = None
_db_saver: Optional[Callable[[str, str, str], Any]] = None
_latest_search_results: list = []


def get_latest_search_results() -> list:
    """Return the most recent search results list from background retrieval."""
    global _latest_search_results
    return list(_latest_search_results)

# Remember the active social website for follow-up commands.
_active_social_platform: str = ""

intent_engine = IntentEngine(GLOBAL_CONTEXT)


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

SOCIAL_PLATFORMS = {
    "facebook",
    "instagram",
    "tiktok",
    "twitter",
    "x",
    "linkedin",
    "reddit",
    "pinterest",
    "snapchat",
    "youtube",
}

KNOWN_SITES = {
    "youtube": "https://www.youtube.com",
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "tiktok": "https://www.tiktok.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "twitter": "https://www.twitter.com",
    "x": "https://www.x.com",
    "reddit": "https://www.reddit.com",
    "linkedin": "https://www.linkedin.com",
    "chatgpt": "https://chat.openai.com",
    "wikipedia": "https://www.wikipedia.org",
    "onlinekhabar": "https://www.onlinekhabar.com",
    "online khabar": "https://www.onlinekhabar.com",
    "kantipur": "https://ekantipur.com",
    "setopati": "https://www.setopati.com",
    "bbc": "https://www.bbc.com/news",
    "bbc news": "https://www.bbc.com/news",
    "google news": "https://news.google.com",
    "onlinekhabar": "https://www.onlinekhabar.com",
    "online khabar": "https://www.onlinekhabar.com",
    "kantipur": "https://ekantipur.com",
    "ekantipur": "https://ekantipur.com",
}

KNOWN_SOCIAL_URLS = {
    "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com",
    "tiktok": "https://www.tiktok.com",
    "youtube": "https://www.youtube.com",
    "twitter": "https://www.twitter.com",
    "x": "https://www.x.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "pinterest": "https://www.pinterest.com",
    "snapchat": "https://www.snapchat.com",
}


# ---------------------------------------------------------
# Callback registration
# ---------------------------------------------------------

def set_tts_speaker(speaker: Callable[[str], bool]):
    global _tts_speaker
    _tts_speaker = speaker


def set_broadcast_callback(callback: Callable[[Dict[str, Any]], None]):
    global _broadcast_callback
    _broadcast_callback = callback
    SERVICE_MANAGER.set_broadcast_callback(lambda event_type, data: broadcast_event(event_type, data))


def set_db_saver(saver: Callable[[str, str, str], Any]):
    global _db_saver
    _db_saver = saver


# ---------------------------------------------------------
# Controller access
# ---------------------------------------------------------

def get_word_controller() -> WordController:
    global _word_controller

    if _word_controller is None:
        _word_controller = WordController()

    return _word_controller


def get_excel_controller() -> ExcelController:
    global _excel_controller

    if _excel_controller is None:
        _excel_controller = ExcelController()

    return _excel_controller


# ---------------------------------------------------------
# Active platform management
# ---------------------------------------------------------

def set_active_social_platform(platform: str):
    """
    Set the active social platform.

    Used to route follow-up voice commands to the correct website.
    """
    global _active_social_platform

    platform = str(platform or "").strip().lower()

    if platform in SOCIAL_PLATFORMS:
        _active_social_platform = platform
        GLOBAL_CONTEXT.set_active_platform(platform)
        if hasattr(social_media, "set_active_platform"):
            social_media.set_active_platform(platform)
        SERVICE_MANAGER.switch_service(platform, reason=f"Active social platform set to {platform}")
    else:
        _active_social_platform = ""
        GLOBAL_CONTEXT.set_active_platform("")
        if hasattr(social_media, "set_active_platform"):
            social_media.set_active_platform("")

    broadcast_event("social_state", {
        "activeSocialPlatform": _active_social_platform,
        "socialState": social_media.get_social_state() if hasattr(social_media, "get_social_state") else {}
    })


def get_active_social_platform() -> str:
    return _active_social_platform


# ---------------------------------------------------------
# Frontend broadcasting
# ---------------------------------------------------------

def broadcast_event(event_type: str, data: Dict[str, Any]):
    """Broadcast state or event to connected frontend clients."""

    if _broadcast_callback:
        try:
            payload = {"type": event_type, **data}
            _broadcast_callback(payload)

        except Exception as err:
            print("Broadcast callback error:", err)


# ---------------------------------------------------------
# Speech and database persistence
# ---------------------------------------------------------

def speak_and_record(
    user_command: str,
    response: str,
    language: str = "en",
    extra: Optional[Dict[str, Any]] = None,
    spoken_response: Optional[str] = None,
    async_tts: bool = False,
) -> bool:
    """
    Output spoken response, update state, broadcast to frontend, and save to MongoDB.

    - response: Complete full response text (displayed in React frontend and saved in DB).
    - spoken_response: Optional concise spoken version (1-3 sentences) used for TTS speech.
      If spoken_response is None, response is spoken without modification.
    """

    # Stop any pending thinking announcements
    try:
        from .conversational_ai.thinking_announcer import THINKING_ANNOUNCER
        THINKING_ANNOUNCER.stop()
    except Exception:
        pass

    try:
        from .audio_interruption import INTERRUPTION_MANAGER
        if INTERRUPTION_MANAGER.stop_event.is_set():
            return False
    except Exception:
        pass

    response = str(response or "")

    # For general conversational answers, spoken_response may be a concise spoken summary
    # while response remains the full, complete display response.
    # If spoken_response is not provided, both speech and display receive the full response.
    text_to_speak = spoken_response if spoken_response is not None else response

    # Preserve complete previous response for conversational context, memory, and follow-ups
    GLOBAL_CONTEXT.last_spoken_response = response
    # Store concise spoken summary in a dedicated separate field
    setattr(GLOBAL_CONTEXT, "last_spoken_summary", text_to_speak)

    # Real-time backend terminal logging: VA Assist response
    TERMINAL_LOGGER.va_assist(response)

    # 1. Broadcast response to frontend (assistantResponse preserves full details and markdown)
    payload = {
        "status": "speaking",
        "userCommand": user_command,
        "assistantResponse": response,
        "spokenResponse": text_to_speak,
        "language": language,
    }
    if extra:
        payload.update(extra)

    broadcast_event("response", payload)

    # 2. Save conversation to MongoDB via CONVERSATION_MANAGER
    # Note: _db_saver previously called CONVERSATION_MANAGER.record_assistant_response a second time,
    # causing duplicate assistant messages in MongoDB and duplicate message_added WebSocket events.
    if CONVERSATION_MANAGER._collection is not None:
        try:
            CONVERSATION_MANAGER.record_assistant_response(response, language, extra=extra)
        except Exception as db_err:
            TERMINAL_LOGGER.error(f"Conversation assistant response error: {db_err}")
    elif _db_saver and user_command.strip() and response.strip():
        try:
            _db_saver(user_command, response, language)
        except Exception:
            pass

    # 3. Speak response.
    tts_result = True
    if _tts_speaker:
        def _run_tts():
            try:
                from .audio_interruption import INTERRUPTION_MANAGER
                if INTERRUPTION_MANAGER.stop_event.is_set():
                    return False
            except Exception:
                pass
            try:
                TERMINAL_LOGGER.tts("Speech generation and playback in progress...")
                res_t = bool(_tts_speaker(text_to_speak))
                TERMINAL_LOGGER.tts("Speech generation completed.")
                return res_t
            except Exception as tts_err:
                TERMINAL_LOGGER.error(f"TTS speaker error: {tts_err}")
                return False

        if async_tts:
            import threading
            try:
                from .audio_interruption import INTERRUPTION_MANAGER
                INTERRUPTION_MANAGER.clear()
            except Exception:
                pass
            threading.Thread(target=_run_tts, daemon=True).start()
            TERMINAL_LOGGER.status("Task completed successfully.")
            TERMINAL_LOGGER.activity_end()
            return True
        tts_result = bool(_run_tts())

    TERMINAL_LOGGER.status("Task completed successfully.")
    TERMINAL_LOGGER.activity_end()
    return tts_result


# ---------------------------------------------------------
# Social media routing
# ---------------------------------------------------------

def _handle_social_media(clean_cmd: str) -> Tuple[bool, str]:
    """
    Send commands to social_media.py using the active platform.

    This must run before generic Google search routing.
    """
    if _active_social_platform == "facebook" or "facebook" in clean_cmd or "messenger" in clean_cmd:
        print(f"[FACEBOOK][DISPATCH] clean_cmd={clean_cmd!r} active_platform={_active_social_platform!r}")
    print(f"[PIPELINE DIAGNOSTIC] 4. Dispatcher Function Called: _handle_social_media(clean_cmd={clean_cmd!r}, active_platform={_active_social_platform!r})")

    try:
        handled, msg = social_media.handle_social_media_command(
            clean_cmd,
            current_site=_active_social_platform
        )

        if handled:
            new_plat = getattr(social_media, "get_active_platform", lambda: "")()
            if new_plat and new_plat in SOCIAL_PLATFORMS and new_plat != _active_social_platform:
                set_active_social_platform(new_plat)

            broadcast_event("social_state", {
                "activeSocialPlatform": _active_social_platform,
                "socialState": social_media.get_social_state() if hasattr(social_media, "get_social_state") else {},
                "messengerState": social_media.get_messenger_dashboard_state() if hasattr(social_media, "get_messenger_dashboard_state") else {},
            })
            return True, msg
        else:
            return False, msg

    except Exception as err:
        print("Social media handler error:", err)
        return False, f"Social media command error: {err}"


# ---------------------------------------------------------
# Application shutdown trigger
# ---------------------------------------------------------

def _trigger_graceful_shutdown():
    """Trigger graceful shutdown of the application without aborting immediate response."""
    if os.environ.get("VA_ASSIST_TEST_MODE") == "1":
        print("[DISPATCHER] Test mode active: skipping application process termination.")
        return

    def _shutdown_worker():
        import signal
        time.sleep(1.5)
        print("[DISPATCHER] Executing graceful application shutdown...")
        os.kill(os.getpid(), signal.SIGINT)

    import threading
    threading.Thread(target=_shutdown_worker, daemon=True).start()


RECOVERY_GREETING = "What can I help you with now?"


def _reset_task_context(clear_social: bool = True, clear_service: bool = True) -> None:
    """Clear only temporary task/platform context while preserving conversation history."""
    global _active_social_platform
    if clear_social:
        _active_social_platform = ""
        try:
            social_media.SOCIAL_STATE_MANAGER.set_active_platform("")
        except Exception:
            pass
    try:
        GLOBAL_CONTEXT.set_active_platform("")
    except Exception:
        pass
    if clear_service:
        try:
            SERVICE_MANAGER.switch_service(SERVICE_AI_ASSISTANT, reason="Task closed; returned to idle.")
        except Exception:
            pass


def _execute_global_close(target: str, confirmed_unsaved: bool = False) -> Tuple[bool, str]:
    """Safely close a requested app, browser tab, media player, document, or active workflow."""
    global _active_social_platform
    t = (target or "contextual").strip().lower()

    # 1. Active Task / Workflow Cancellation ("stop what you're doing", "cancel this task")
    if t == "active_task":
        cancelled_any = False
        try:
            from .browser_modules.social_media import social_media as _sm_mod
            if getattr(_sm_mod, "_post_draft_state", "idle") != "idle":
                _sm_mod._post_draft_state = "idle"
                _sm_mod._post_draft_data = {"platform": "", "content": ""}
                cancelled_any = True
            if getattr(_sm_mod, "_reel_share_state", "idle") not in ("idle", "completed", "cancelled", "failed"):
                _sm_mod._reel_share_state = "cancelled"
                _sm_mod._reel_share_data["selected_recipient"] = None
                _sm_mod._reel_share_data["recipients"] = []
                cancelled_any = True
            if getattr(_sm_mod, "_comment_state", "idle") != "idle":
                _sm_mod._cancel_comment()
                cancelled_any = True
            if getattr(_sm_mod, "_message_state", "idle") != "idle":
                _sm_mod._cancel_message_flow()
                cancelled_any = True
            if getattr(_sm_mod, "_upload_state", "idle") != "idle":
                _sm_mod._upload_state = "idle"
                cancelled_any = True
            if getattr(_sm_mod, "_pending_social_confirm", None) is not None:
                _sm_mod._pending_social_confirm = None
                cancelled_any = True
        except Exception:
            pass

        try:
            if getattr(youtube_control, "_yt_comment_state", "idle") != "idle":
                youtube_control._yt_comment_state = "idle"
                youtube_control._yt_comment_draft = ""
                cancelled_any = True
            if getattr(youtube_control, "_yt_upload_state", "idle") != "idle":
                youtube_control._yt_upload_state = "idle"
                cancelled_any = True
        except Exception:
            pass

        try:
            if gmail_control.get_draft_state().get("state") not in ("idle", "paused", None):
                gmail_control.cancel_draft()
                cancelled_any = True
        except Exception:
            pass

        try:
            if GLOBAL_CONTEXT.pending_confirmation is not None:
                GLOBAL_CONTEXT.clear_confirmation()
                cancelled_any = True
        except Exception:
            pass

        _reset_task_context(clear_social=False, clear_service=True)
        label = "Cancelled the active task." if cancelled_any else "Stopped and cleared the current task."
        return True, f"{label} {RECOVERY_GREETING}"

    # 2. Contextual Resolution ("close it", "close this")
    if t == "contextual":
        try:
            from .browser_modules.social_media import social_media as _sm_mod
        except Exception:
            _sm_mod = social_media
        has_social_flow = any(
            getattr(_sm_mod, attr, "idle") not in ("idle", None)
            for attr in ("_post_draft_state", "_comment_state", "_message_state", "_upload_state", "_pending_social_confirm")
        )
        if has_social_flow:
            return _execute_global_close("active_task", confirmed_unsaved=confirmed_unsaved)

        active_plat = (_active_social_platform or GLOBAL_CONTEXT.active_platform or "").strip().lower()
        if active_plat in ("word", "excel", "gmail", "facebook", "instagram", "tiktok", "youtube", "whatsapp"):
            t = active_plat
        else:
            try:
                from . import extension_bridge
                if extension_bridge.BRIDGE.is_connected() and (extension_bridge.BRIDGE.get_current_url() or "").startswith("http"):
                    t = "browser_tab"
                else:
                    return False, "What would you like me to close? You can say close this tab, close Facebook, close Word, or cancel this task."
            except Exception:
                return False, "What would you like me to close? You can say close this tab, close Facebook, close Word, or cancel this task."

    # 3. Media Player ("close this video", "close this reel")
    if t == "media_player":
        plat = (_active_social_platform or GLOBAL_CONTEXT.active_platform or "").strip().lower()
        if plat not in ("facebook", "instagram", "tiktok", "youtube"):
            try:
                from . import extension_bridge
                if extension_bridge.BRIDGE.is_connected():
                    u = (extension_bridge.BRIDGE.get_current_url() or "").lower()
                    for cand in ("facebook", "instagram", "tiktok", "youtube"):
                        if f"{cand}.com" in u:
                            plat = cand
                            break
            except Exception:
                pass
        if not plat:
            return False, "I'm not sure which video or player to close. Please open or specify the platform first."
        ok_close, res = social_media.get_adapter(plat)._run_dom_social("close")
        if ok_close:
            return True, f"Closed the {plat.title()} video player. {RECOVERY_GREETING}"
        return False, res.get("message") or f"I could not find an open video overlay to close on {plat.title()}."

    # 4. Browser Tab / Website ("close this website", "close this page")
    if t == "browser_tab":
        from . import extension_bridge
        if not extension_bridge.BRIDGE.is_connected():
            return False, "Chrome extension is not connected, so I could not close the browser tab."
        ok, ext_msg = extension_bridge.BRIDGE.close_current_tab()
        if ok:
            _reset_task_context(clear_social=True, clear_service=True)
            return True, f"Closed the current browser tab. {RECOVERY_GREETING}"
        return False, ext_msg or "I could not close the current browser tab."

    # 5. Word ("close word", "close this document")
    if t == "word":
        from .word_controller import WORD_DIALOGUE_MANAGER, WORD_SESSION_MANAGER, DOCUMENT_AUTOSAVE, STATE_IDLE
        has_unsaved = (
            WORD_SESSION_MANAGER.state != STATE_IDLE
            or getattr(DOCUMENT_AUTOSAVE, "is_dirty", False)
            or getattr(WORD_DIALOGUE_MANAGER.wc, "document", None) is not None
        )
        if has_unsaved and not confirmed_unsaved:
            warn_msg = "Your Word document may have unsaved changes. Do you want to close Microsoft Word without saving? Say 'yes' to close or 'no' to keep it open."
            GLOBAL_CONTEXT.set_pending_confirmation("global_close_confirm", {"target": "word"}, warn_msg)
            return True, warn_msg
        ok, msg, extra = WORD_DIALOGUE_MANAGER.handle_user_input("close Microsoft Word")
        if ok:
            _reset_task_context(clear_social=False, clear_service=True)
            return True, f"Closed Microsoft Word. {RECOVERY_GREETING}"
        return False, msg

    # 6. Excel ("close excel", "close this spreadsheet")
    if t == "excel":
        from .excel_controller import EXCEL_SESSION_MANAGER, STATE_IDLE
        ec = get_excel_controller()
        has_unsaved = EXCEL_SESSION_MANAGER.state != STATE_IDLE or getattr(ec, "workbook", None) is not None
        if has_unsaved and not confirmed_unsaved:
            warn_msg = "Your Excel workbook may have unsaved changes. Do you want to close Microsoft Excel without saving? Say 'yes' to close or 'no' to keep it open."
            GLOBAL_CONTEXT.set_pending_confirmation("global_close_confirm", {"target": "excel"}, warn_msg)
            return True, warn_msg
        try:
            if hasattr(ec, "close_workbook"):
                ec.close_workbook(save_changes=False)
            if getattr(ec, "app", None) is not None and hasattr(ec.app, "Quit"):
                ec.app.Quit()
                ec.app = None
            EXCEL_SESSION_MANAGER.reset()
            _reset_task_context(clear_social=False, clear_service=True)
            return True, f"Closed Microsoft Excel. {RECOVERY_GREETING}"
        except Exception as exc:
            return False, f"I could not close Microsoft Excel: {exc}"

    # 7. Gmail ("close gmail")
    if t == "gmail":
        draft_state = gmail_control.get_draft_state()
        if draft_state.get("state") not in ("idle", "paused", None) and not confirmed_unsaved:
            warn_msg = "You have an active Gmail draft. Do you want to discard it and close Gmail? Say 'yes' to close or 'no' to keep it."
            GLOBAL_CONTEXT.set_pending_confirmation("global_close_confirm", {"target": "gmail"}, warn_msg)
            return True, warn_msg
        if draft_state.get("state") not in ("idle", "paused", None):
            gmail_control.cancel_draft()
        _reset_task_context(clear_social=False, clear_service=True)
        return True, f"Closed Gmail draft context. {RECOVERY_GREETING}"

    # 8. Named Social Platform / Website ("close facebook", "close youtube", "close instagram", "close tiktok", "close whatsapp")
    platform_domains = {
        "facebook": ("facebook.com", "fb.com"),
        "fb": ("facebook.com", "fb.com"),
        "youtube": ("youtube.com", "youtu.be"),
        "instagram": ("instagram.com",),
        "insta": ("instagram.com",),
        "tiktok": ("tiktok.com",),
        "whatsapp": ("web.whatsapp.com", "whatsapp.com"),
        "google": ("google.com",),
    }
    if t in platform_domains:
        canon = {"fb": "facebook", "insta": "instagram"}.get(t, t)
        # Always clear that platform's pending workflow/draft state when closing the platform
        try:
            from .browser_modules.social_media import social_media as _sm_mod
            if getattr(_sm_mod, "_post_draft_state", "idle") != "idle" and _sm_mod._post_draft_data.get("platform") in ("", canon):
                _sm_mod._post_draft_state = "idle"
                _sm_mod._post_draft_data = {"platform": "", "content": ""}
            if getattr(_sm_mod, "_pending_social_confirm", None) and _sm_mod._pending_social_confirm.get("platform") == canon:
                _sm_mod._pending_social_confirm = None
            if getattr(_sm_mod, "_comment_state", "idle") != "idle" and getattr(_sm_mod, "_comment_platform", "") == canon:
                _sm_mod._cancel_comment()
            if getattr(_sm_mod, "_message_state", "idle") != "idle" and getattr(_sm_mod, "_message_platform", "") == canon:
                _sm_mod._cancel_message_flow()
        except Exception:
            pass
        if _active_social_platform == canon or GLOBAL_CONTEXT.active_platform == canon:
            _reset_task_context(clear_social=True, clear_service=True)

        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            cur_url = (extension_bridge.BRIDGE.get_current_url() or "").lower()
            if any(dom in cur_url for dom in platform_domains[t]):
                ok_tab, ext_msg = extension_bridge.BRIDGE.close_current_tab()
                if ok_tab:
                    return True, f"Closed {canon.title()}. {RECOVERY_GREETING}"
                return False, ext_msg or f"I could not close the {canon.title()} tab."
            return True, f"Ended the {canon.title()} session and cleared pending tasks. {RECOVERY_GREETING}"
        return True, f"Ended the {canon.title()} session and cleared pending tasks. {RECOVERY_GREETING}"

    # 9. Current Window / Generic Application (never close VA Assist itself)
    if t in ("window", "application"):
        active_plat = (GLOBAL_CONTEXT.active_platform or "").strip().lower()
        if active_plat in ("word", "excel", "gmail"):
            return _execute_global_close(active_plat, confirmed_unsaved=confirmed_unsaved)
        try:
            import pygetwindow as gw
            win = gw.getActiveWindow()
            if win and win.title:
                title_l = win.title.lower()
                if "va assist" in title_l or "visual studio code" in title_l:
                    return False, "I will not close the VA Assist window unless you explicitly ask to shut down VA Assist."
                win.close()
                _reset_task_context(clear_social=True, clear_service=True)
                return True, f"Closed {win.title}. {RECOVERY_GREETING}"
        except Exception as exc:
            return False, f"I could not close the current window: {exc}"
        return False, "What would you like me to close? You can say close this tab, close Facebook, or close Word."

    # 10. Named Desktop Application (e.g. "close notepad", "close calculator")
    app_exes = {
        "notepad": "notepad.exe",
        "calculator": "CalculatorApp.exe",
        "calc": "CalculatorApp.exe",
        "paint": "mspaint.exe",
    }
    if t in app_exes:
        import subprocess
        try:
            res = subprocess.run(["taskkill", "/IM", app_exes[t]], capture_output=True, text=True, timeout=5)
            if res.returncode == 0:
                _reset_task_context(clear_social=False, clear_service=True)
                return True, f"Closed {t.title()}. {RECOVERY_GREETING}"
            return False, f"I could not find an open {t.title()} window to close."
        except Exception as exc:
            return False, f"Failed to close {t.title()}: {exc}"

    return False, f"I'm not sure how to close '{target}'. Could you specify whether it's a tab, website, app, or active task?"


# ---------------------------------------------------------
# Main command dispatcher
# ---------------------------------------------------------

def execute_command(command: str, is_sub_step: bool = False) -> Tuple[bool, str]:
    """Execute a user command and return (handled, response)."""

    global _active_social_platform, _latest_search_results
    _latest_search_results = []

    clean_cmd = str(command or "").strip()

    if not clean_cmd:
        return False, "Command was empty."

    if not is_sub_step:
        TERMINAL_LOGGER.activity_start()
        TERMINAL_LOGGER.voice_input(clean_cmd)

        # Record user message in active conversation in MongoDB
        try:
            CONVERSATION_MANAGER.record_user_message(clean_cmd)
        except Exception as conv_err:
            TERMINAL_LOGGER.error(f"Failed to record user message: {conv_err}")

        # Isolated Nepali-language conversational & command interaction hook
        try:
            from .interactions.nepali_interaction import handle_nepali_interaction
            np_handled, np_resp = handle_nepali_interaction(
                clean_cmd,
                execute_english_fn=lambda eng_cmd: execute_command(eng_cmd, is_sub_step=True),
            )
            if np_handled and np_resp:
                speak_and_record(clean_cmd, np_resp)
                return True, np_resp
        except Exception as np_err:
            TERMINAL_LOGGER.error(f"Nepali interaction error: {np_err}")

    # Central state-aware router: active social workflows take priority over generic negation/multi-step/AI fallback
    from .browser_modules.social_media import social_media as _sm_active
    for _sm_mod in (social_media, _sm_active):
        _has_active_social = (
            getattr(_sm_mod, "_post_draft_state", "idle") != "idle"
            or getattr(_sm_mod, "_comment_state", "idle") != "idle"
            or getattr(_sm_mod, "_reel_share_state", "idle") not in ("idle", "completed", "cancelled", "failed")
            or getattr(_sm_mod, "_message_state", "idle") != "idle"
            or getattr(_sm_mod, "_upload_state", "idle") != "idle"
        )
        if _has_active_social:
            _sm_handled, _sm_msg = _sm_mod.handle_social_media_command(
                clean_cmd,
                current_site=_active_social_platform,
            )
            if _sm_handled or _sm_msg:
                speak_and_record(clean_cmd, _sm_msg)
                return _sm_handled, _sm_msg

    # Multi-step compound instruction planning
    if not is_sub_step and MULTI_STEP_PLANNER.is_compound_command(clean_cmd):
        ok, resp = MULTI_STEP_PLANNER.execute_plan(
            clean_cmd,
            lambda sub_c, is_sub: execute_command(sub_c, is_sub_step=is_sub)
        )
        speak_and_record(clean_cmd, resp)
        return ok, resp

    broadcast_event("status", {
        "status": "processing",
        "userCommand": clean_cmd
    })

    classified = intent_engine.classify_intent(clean_cmd)

    intent = classified.get("intent", "unknown")
    module = classified.get("module", "unknown")
    TERMINAL_LOGGER.intent(intent, classified.get("confidence"))

    # Priority #1: Immediate Voice Interruption (unless completing an active post dictation)
    if intent in {"stop_speech", "stop_reading"}:
        from .browser_modules.social_media import social_media as _sm_impl
        if getattr(_sm_impl, "_post_draft_state", "idle") == "awaiting_content" and getattr(_sm_impl, "_post_draft_data", {}).get("dictating"):
            ok_fin, fin_msg = _sm_impl.finalize_post_dictation_on_speech_end()
            if ok_fin:
                speak_and_record(clean_cmd, fin_msg)
                return True, fin_msg
            empty_msg = "Your Facebook post draft is empty. What would you like to post, or say 'cancel' to discard?"
            speak_and_record(clean_cmd, empty_msg)
            return True, empty_msg
        from .audio_interruption import INTERRUPTION_MANAGER
        INTERRUPTION_MANAGER.interrupt(reason="stop_speech")
        msg = "Stopping speech."
        broadcast_event("status", {
            "status": "idle",
        })
        return True, msg

    # Negation handling (e.g. "I don't want to open Facebook")
    if intent == "negated_command":
        action_desc = classified.get("negated_action", "")
        is_ne = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in clean_cmd)
        resp = RESPONSE_GENERATOR.format_negation_response(action_desc, is_nepali=is_ne)
        speak_and_record(clean_cmd, resp)
        CONVERSATION_CONTEXT.update_turn(
            user_utterance=clean_cmd,
            recognized_intent="negated_command",
            active_entity=action_desc,
            assistant_response=resp,
        )
        return True, resp

    # -----------------------------------------------------
    # 1. Confirmation handling
    # -----------------------------------------------------

    if intent == "confirm_action":

        confirmed = classified.get("confirmed", False)
        pending = classified.get("pending", {})
        action_type = pending.get("action", "")

        if action_type == "gmail_send":
            ok, msg = gmail_control.confirm_and_send(confirmed)
            speak_and_record(clean_cmd, msg)
            GLOBAL_CONTEXT.clear_confirmation()
            return ok, msg

        elif action_type == "yt_comment":
            ok, msg = youtube_control.confirm_and_submit_comment(
                confirmed
            )
            speak_and_record(clean_cmd, msg)
            GLOBAL_CONTEXT.clear_confirmation()
            return ok, msg

        elif action_type == "yt_upload":
            ok, msg = youtube_control.confirm_upload(confirmed)
            speak_and_record(clean_cmd, msg)
            GLOBAL_CONTEXT.clear_confirmation()
            return ok, msg

        elif action_type == "global_close_confirm":
            GLOBAL_CONTEXT.clear_confirmation()
            if not confirmed:
                msg = "Kept it open. What can I help you with now?"
                speak_and_record(clean_cmd, msg)
                return True, msg
            close_target = pending.get("data", {}).get("target", "contextual")
            ok, msg = _execute_global_close(close_target, confirmed_unsaved=True)
            speak_and_record(clean_cmd, msg)
            return ok, msg

        GLOBAL_CONTEXT.clear_confirmation()

        msg = (
            "Action confirmed."
            if confirmed
            else "Action cancelled."
        )

        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # Global Service Routing & Task Management
    # -----------------------------------------------------
    routing = GLOBAL_ROUTER.route_command(clean_cmd, classified)
    target_svc = routing.get("target_service")
    action_type = routing.get("action_type")
    TERMINAL_LOGGER.router(target_svc or module, action_type or "")

    # 1. Ambiguous command resolution
    if action_type == "ambiguous" and routing.get("clarification_prompt"):
        clarif_msg = routing["clarification_prompt"]
        speak_and_record(clean_cmd, clarif_msg)
        return True, clarif_msg

    # 2. Preserve active task when switching services
    if routing.get("preserve_current"):
        if SERVICE_MANAGER.active_service == SERVICE_EMAIL:
            paused = gmail_control.pause_draft()
            if paused:
                rec_label = paused.get("recipient") or "recipient"
                SERVICE_MANAGER.preserve_task(
                    service_id=SERVICE_EMAIL,
                    task_name=f"Email Draft to {rec_label}",
                    task_type="email_draft",
                    state=paused,
                )
        elif SERVICE_MANAGER.active_service in (SERVICE_WORD, SERVICE_DOCUMENTS):
            wc = get_word_controller()
            from .word_controller import WORD_SESSION_MANAGER, STATE_IDLE
            if WORD_SESSION_MANAGER.state != STATE_IDLE:
                snapshot = WORD_SESSION_MANAGER.pause_session(wc)
                doc_title = snapshot.get("document_topic") or snapshot.get("document_title") or "Document"
                SERVICE_MANAGER.preserve_task(
                    service_id=SERVICE_WORD,
                    task_name=f"Word: {doc_title}",
                    task_type="word_document",
                    state=snapshot,
                )
        elif SERVICE_MANAGER.active_service == SERVICE_EXCEL:
            ec = get_excel_controller()
            from .excel_controller import EXCEL_SESSION_MANAGER, STATE_IDLE
            if EXCEL_SESSION_MANAGER.state != STATE_IDLE:
                snapshot = EXCEL_SESSION_MANAGER.pause_session(ec)
                sheet_title = snapshot.get("spreadsheet_topic") or snapshot.get("workbook_name") or "Spreadsheet"
                SERVICE_MANAGER.preserve_task(
                    service_id=SERVICE_EXCEL,
                    task_name=f"Excel: {sheet_title}",
                    task_type="excel_workbook",
                    state=snapshot,
                )
        elif SERVICE_MANAGER.active_service == SERVICE_WHATSAPP:
            try:
                from .browser_modules.web_whatsapp import WHATSAPP_STATE_MANAGER, STATE_IDLE
                if WHATSAPP_STATE_MANAGER.state != STATE_IDLE:
                    snapshot = WHATSAPP_STATE_MANAGER.pause_session()
                    contact_name = snapshot.get("contact") or "Conversation"
                    SERVICE_MANAGER.preserve_task(
                        service_id=SERVICE_WHATSAPP,
                        task_name=f"WhatsApp: {contact_name}",
                        task_type="whatsapp_conversation",
                        state=snapshot,
                    )
            except Exception:
                pass

    # 3. Resumption of preserved workflow
    if action_type == "resume" or intent in ("resume_email_draft", "resume_word_document", "resume_excel_spreadsheet", "resume_whatsapp_conversation", "resume_whatsapp_workflow"):
        if target_svc == SERVICE_WORD or intent == "resume_word_document":
            preserved = SERVICE_MANAGER.resume_task(SERVICE_WORD)
            wc = get_word_controller()
            from .word_controller import WORD_SESSION_MANAGER
            if preserved and preserved.state:
                ok, msg = WORD_SESSION_MANAGER.resume_session(preserved.state, wc)
            else:
                ok, msg = WORD_SESSION_MANAGER.resume_session({}, wc)
            SERVICE_MANAGER.switch_service(SERVICE_WORD, reason="Resumed preserved Word document.")
            GLOBAL_CONTEXT.set_active_platform("word")
            _active_social_platform = ""
            speak_and_record(clean_cmd, msg)
            return ok, msg
        elif target_svc == SERVICE_WHATSAPP or intent in ("resume_whatsapp_conversation", "resume_whatsapp_workflow"):
            preserved = SERVICE_MANAGER.resume_task(SERVICE_WHATSAPP)
            from .browser_modules.web_whatsapp import WHATSAPP_STATE_MANAGER
            if preserved and preserved.state:
                ok, msg = WHATSAPP_STATE_MANAGER.resume_session(preserved.state)
            else:
                ok, msg = WHATSAPP_STATE_MANAGER.resume_session({})
            SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="Resumed preserved WhatsApp workflow.")
            GLOBAL_CONTEXT.set_active_platform("whatsapp")
            _active_social_platform = ""
            speak_and_record(clean_cmd, msg)
            return ok, msg
        elif target_svc == SERVICE_EXCEL or intent == "resume_excel_spreadsheet":
            preserved = SERVICE_MANAGER.resume_task(SERVICE_EXCEL)
            ec = get_excel_controller()
            from .excel_controller import EXCEL_SESSION_MANAGER
            if preserved and preserved.state:
                ok, msg = EXCEL_SESSION_MANAGER.resume_session(preserved.state, ec)
            else:
                ok, msg = EXCEL_SESSION_MANAGER.resume_session({}, ec)
            SERVICE_MANAGER.switch_service(SERVICE_EXCEL, reason="Resumed preserved Excel spreadsheet.")
            GLOBAL_CONTEXT.set_active_platform("excel")
            _active_social_platform = ""
            speak_and_record(clean_cmd, msg)
            return ok, msg
        elif target_svc == SERVICE_EMAIL or intent == "resume_email_draft":
            preserved = SERVICE_MANAGER.resume_task(SERVICE_EMAIL)
            if preserved and preserved.state:
                ok, msg = gmail_control.resume_draft(preserved.state)
            else:
                st = gmail_control.get_draft_state()
                if st.get("state") not in ("idle", "paused") and any(st.get("draft", {}).values()):
                    ok, msg = gmail_control.review_draft()
                else:
                    ok, msg = False, "There is no paused email draft to continue."
            SERVICE_MANAGER.switch_service(SERVICE_EMAIL, reason="Resumed preserved email draft.")
            GLOBAL_CONTEXT.set_active_platform("gmail")
            _active_social_platform = ""
            if ok and gmail_control.get_draft_state().get("state") == "review":
                GLOBAL_CONTEXT.set_pending_confirmation("gmail_send", gmail_control.get_draft_state(), msg)
            speak_and_record(clean_cmd, msg)
            return ok, msg

    # 4. Service switching
    if action_type == "switch" and target_svc:
        SERVICE_MANAGER.switch_service(target_svc, reason=routing.get("reason", "Service switch requested."))
        if target_svc in SOCIAL_PLATFORMS:
            _active_social_platform = target_svc
            GLOBAL_CONTEXT.set_active_platform(target_svc)
        elif target_svc == SERVICE_EMAIL:
            GLOBAL_CONTEXT.set_active_platform("gmail")
            _active_social_platform = ""
        elif target_svc == SERVICE_BROWSER:
            GLOBAL_CONTEXT.set_active_platform("web")
        elif target_svc == SERVICE_EXCEL:
            GLOBAL_CONTEXT.set_active_platform("excel")
            _active_social_platform = ""
        elif target_svc == SERVICE_WHATSAPP:
            GLOBAL_CONTEXT.set_active_platform("whatsapp")
            _active_social_platform = ""
        elif target_svc == SERVICE_NOTEPAD:
            GLOBAL_CONTEXT.set_active_platform("notepad")
        elif target_svc in (SERVICE_WORD, SERVICE_COMPUTER_CONTROL, SERVICE_DOCUMENTS, SERVICE_ACCESSIBILITY, SERVICE_WEBSITE_INFO):
            GLOBAL_CONTEXT.set_active_platform("word" if target_svc in (SERVICE_WORD, SERVICE_DOCUMENTS) else "")
            _active_social_platform = ""
        # For SERVICE_AI_ASSISTANT: do NOT clear _active_social_platform so media sessions remain preserved!

    # 5. Website & Organization Information Service
    if module == "website_info" or intent.startswith("org_"):
        org_target = classified.get("org") or CONVERSATION_CONTEXT.current_organization or ""
        is_ne = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in clean_cmd)

        if intent == "org_contact":
            ok, msg, data = WEBSITE_INFO_SERVICE.get_contact_details(org_target)
            attr_type = "contact"
        elif intent == "org_location":
            ok, msg, data = WEBSITE_INFO_SERVICE.get_location(org_target)
            attr_type = "location"
        elif intent == "org_courses":
            ok, msg, data = WEBSITE_INFO_SERVICE.get_courses(org_target)
            attr_type = "courses"
        elif intent == "org_website":
            ok, msg, data = WEBSITE_INFO_SERVICE.get_website(org_target)
            attr_type = "website"
        else:
            ok, msg, data = WEBSITE_INFO_SERVICE.search_organization(org_target)
            attr_type = "general"

        formatted_resp = RESPONSE_GENERATOR.format_organization_response(
            org_name=org_target,
            attr_type=attr_type,
            data=data,
            is_nepali=is_ne,
        )
        SERVICE_MANAGER.switch_service(SERVICE_WEBSITE_INFO, reason=f"Website info for {org_target}")
        speak_and_record(clean_cmd, formatted_resp)
        CONVERSATION_CONTEXT.update_turn(
            user_utterance=clean_cmd,
            recognized_intent=intent,
            active_entity=org_target,
            assistant_response=formatted_resp,
        )
        return ok, formatted_resp

    # -----------------------------------------------------
    # 2. System controls
    # -----------------------------------------------------

    if intent in {"stop_speech", "stop_reading"}:
        try:
            from .voice_assistant_test import stop_windows_audio
            stop_windows_audio()
        except Exception:
            pass

        msg = "Stopping speech."

        broadcast_event("status", {
            "status": "idle",
            "assistantResponse": msg
        })

        return True, msg

    if intent == "repeat_response":

        last_resp = (
            GLOBAL_CONTEXT.last_spoken_response
            or "I haven't said anything yet."
        )

        speak_and_record(clean_cmd, last_resp)
        return True, last_resp

    if intent == "get_time":

        from datetime import datetime

        now_str = datetime.now().strftime("%I:%M %p")
        msg = f"The current time is {now_str}."

        speak_and_record(clean_cmd, msg)
        return True, msg

    if intent == "get_date":

        from datetime import datetime

        date_str = datetime.now().strftime("%A, %B %d, %Y")
        msg = f"Today is {date_str}."

        speak_and_record(clean_cmd, msg)
        return True, msg

    if intent == "get_help":

        msg = (
            "You can ask me to search Google, read the latest news, "
            "open Facebook or YouTube, control social media videos, "
            "use Microsoft Word and Excel, compose Gmail messages, "
            "or ask general questions."
        )

        speak_and_record(clean_cmd, msg)
        return True, msg

    if intent == "wake_greeting":

        msg = "Hello! I am VA Assist. How can I help you today?"

        speak_and_record(clean_cmd, msg)
        return True, msg

    if intent == "clarify_command":

        msg = str(classified.get("prompt", "What would you like to do in Chrome?"))
        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 2a. Conversational farewell and shutdown controls
    # -----------------------------------------------------

    if intent == "conversational_farewell":
        msg = "Goodbye! Let me know if you need anything else."
        speak_and_record(clean_cmd, msg)
        return True, msg

    if intent == "application_shutdown":
        msg = "Shutting down VA Assist. Goodbye!"
        speak_and_record(clean_cmd, msg)
        _trigger_graceful_shutdown()
        return True, msg

    if intent == "close_browser_tab":
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, ext_msg = extension_bridge.BRIDGE.close_current_tab()
            if ok:
                _active_social_platform = ""
                GLOBAL_CONTEXT.set_active_platform("")
                msg = "Closed the current browser tab. What can I help you with now?"
            else:
                msg = ext_msg or "I could not close the current browser tab."
        else:
            ok = False
            msg = "VA Assist Chrome extension is not connected. Please ensure the extension is enabled in Chrome."

        speak_and_record(clean_cmd, msg)
        return ok, msg

    if intent == "global_close":
        close_target = str(classified.get("target", "contextual")).strip().lower()
        ok, msg = _execute_global_close(close_target, confirmed_unsaved=False)
        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 2b. Conversational AI & Background Information Search
    # -----------------------------------------------------

    if module == "ai" or intent == "conversational_ai":
        SERVICE_MANAGER.switch_service(
            SERVICE_AI_ASSISTANT,
            reason="Conversational AI query"
        )
        ok, ai_answer, search_cards = CONVERSATION_CONTROLLER.handle_user_input(
            clean_cmd, broadcast_fn=broadcast_event
        )
        _latest_search_results = search_cards or []
        extra_data = {}
        if search_cards:
            extra_data["searchResults"] = search_cards

        is_ne = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in clean_cmd)
        lang = "ne" if is_ne else "en"

        speak_and_record(clean_cmd, ai_answer, language=lang, extra=extra_data if extra_data else None)
        return ok, ai_answer

    # -----------------------------------------------------
    # 2c. Open application or website
    # -----------------------------------------------------

    if intent == "open_app_or_site":

        target = str(classified.get("target", "")).strip()
        target_lower = target.lower()

        if target_lower in KNOWN_SITES:

            from .browser_control import open_url

            url = KNOWN_SITES[target_lower]

            ok = open_url(url, site=target_lower)
            if not ok:
                from . import browser_dom
                msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
                speak_and_record(clean_cmd, msg)
                return False, msg

            if target_lower in SOCIAL_PLATFORMS:
                set_active_social_platform(target_lower)
            else:
                _active_social_platform = ""

            GLOBAL_CONTEXT.set_active_platform(target_lower)

            msg = (
                f"{target.title()} is open. "
                "What would you like to do?"
            )

            speak_and_record(clean_cmd, msg)
            return True, msg

        # Try launching a local application.
        ok, app_msg = app_launcher.launch_application(target)

        if ok:
            _active_social_platform = ""
            speak_and_record(clean_cmd, app_msg)
            return True, app_msg

        # Application not found: Check if the user is referring to a website from the active search session or by name
        from .browser_modules.search_engine import search_engine
        match, ambig, score = search_engine.find_result_by_name(target)
        if match:
            ok_open, open_msg = search_engine.open_result_by_name(target)
            speak_and_record(clean_cmd, open_msg)
            return ok_open, open_msg
        if ambig:
            r1, r2 = ambig[0], ambig[1]
            ambig_msg = f"I found multiple websites for '{target}': {r1['title']} and {r2['title']}. Which one would you like to open?"
            speak_and_record(clean_cmd, ambig_msg)
            return False, ambig_msg

        # Application not found and no active search match: search Google.
        from .browser_control import open_url
        from urllib.parse import quote_plus

        search_url = (
            "https://www.google.com/search?q="
            + quote_plus(target)
        )

        ok = open_url(search_url, site="google", query=target)
        if not ok:
            from . import browser_dom
            msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
            speak_and_record(clean_cmd, msg)
            return False, msg

        _active_social_platform = ""
        GLOBAL_CONTEXT.set_active_platform("google")

        msg = (
            f"I could not find {target} on your system, "
            "so I searched for it on Google."
        )

        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 3. Dedicated YouTube automation
    # -----------------------------------------------------

    if module == "youtube":

        set_active_social_platform("youtube")

        if intent == "open_youtube":
            ok, msg = youtube_control.open_youtube()

        elif intent == "open_youtube_shorts":
            ok, msg = youtube_control.open_youtube_shorts()

        elif intent == "youtube_search":
            query = classified.get("query", "")
            ok, msg = youtube_control.search_youtube(query)

        elif intent == "youtube_play_pause":
            if "stop" in clean_cmd:
                ok, msg = social_media.get_adapter("youtube").stop()
            elif "pause" in clean_cmd:
                ok, msg = social_media.get_adapter("youtube").pause()
            elif "play" in clean_cmd or "resume" in clean_cmd:
                ok, msg = social_media.get_adapter("youtube").play()
            else:
                ok, msg = youtube_control.play_pause_video()

        elif intent == "youtube_next":
            ok, msg = social_media.get_adapter("youtube").next_video()

        elif intent == "youtube_previous":
            ok, msg = social_media.get_adapter("youtube").previous_video()

        elif intent == "youtube_like":
            from . import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                ok, msg = social_media.get_adapter("youtube").like()
            else:
                ok, msg = youtube_control.like_video()

        elif intent == "youtube_dislike":
            ok, msg = youtube_control.dislike_video()

        elif intent == "youtube_subscribe":
            ok, msg = youtube_control.toggle_subscription()

        elif intent == "youtube_captions":
            ok, msg = youtube_control.toggle_captions()

        elif intent == "youtube_mute":
            ok, msg = social_media.get_adapter("youtube").mute()

        elif intent == "youtube_unmute":
            ok, msg = social_media.get_adapter("youtube").unmute()

        elif intent == "youtube_start_comment":
            from . import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                ok, msg = social_media.get_adapter("youtube").open_comments()
                if ok:
                    youtube_control._yt_comment_state = "awaiting_text"
            else:
                ok, msg = youtube_control.start_comment_workflow()

        elif intent == "youtube_set_comment":

            text = classified.get("text", "")

            ok, msg = youtube_control.set_comment_draft(text)

            if ok:
                GLOBAL_CONTEXT.set_pending_confirmation(
                    "yt_comment",
                    text,
                    msg
                )

        elif intent == "youtube_start_upload":
            ok, msg = youtube_control.start_upload_workflow()

        else:
            ok, msg = False, "Unknown YouTube action."

        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 4. Microsoft Word
    # -----------------------------------------------------

    if (
        module == "word"
        or target_svc == SERVICE_WORD
        or (
            SERVICE_MANAGER.active_service == SERVICE_WORD
            and not intent.startswith("social_")
            and intent not in ("open_app_or_site", "open_website", "open_youtube", "open_social", "close_browser_tab")
            and module not in ("ai", "search", "launcher", "browser", "youtube")
        )
    ) and target_svc not in (SERVICE_EXCEL, SERVICE_WHATSAPP, SERVICE_EMAIL):

        GLOBAL_CONTEXT.set_active_platform("word")
        _active_social_platform = ""
        SERVICE_MANAGER.switch_service(SERVICE_WORD, reason="Microsoft Word Assistant active")

        from .word_controller import WORD_DIALOGUE_MANAGER

        try:
            ok, msg, extra_data = WORD_DIALOGUE_MANAGER.handle_user_input(clean_cmd, broadcast_fn=broadcast_event)
            if intent == "word_close" or extra_data.get("word_closed") or extra_data.get("word_exited"):
                GLOBAL_CONTEXT.set_active_platform("")
                SERVICE_MANAGER.switch_service(SERVICE_AI_ASSISTANT, reason="Microsoft Word closed or exited")
            speak_and_record(clean_cmd, msg, extra=extra_data if extra_data else None)
            return ok, msg

        except Exception as err:
            err_msg = f"Microsoft Word error: {err}"
            speak_and_record(clean_cmd, err_msg)
            return False, err_msg

    # -----------------------------------------------------
    # 4b. Microsoft Notepad
    # -----------------------------------------------------

    if (
        module == "notepad"
        or target_svc == SERVICE_NOTEPAD
        or (
            SERVICE_MANAGER.active_service == SERVICE_NOTEPAD
            and not intent.startswith("social_")
            and intent not in ("open_app_or_site", "open_website", "open_youtube", "open_social", "close_browser_tab")
            and module not in ("ai", "search", "launcher", "browser", "youtube", "word", "excel")
        )
    ) and target_svc not in (SERVICE_WORD, SERVICE_EXCEL, SERVICE_WHATSAPP, SERVICE_EMAIL):

        GLOBAL_CONTEXT.set_active_platform("notepad")
        _active_social_platform = ""
        SERVICE_MANAGER.switch_service(SERVICE_NOTEPAD, reason="Microsoft Notepad Assistant active")

        from .notepad_controller import NOTEPAD_DIALOGUE_MANAGER

        try:
            ok, msg, extra_data = NOTEPAD_DIALOGUE_MANAGER.handle_user_input(clean_cmd, broadcast_fn=broadcast_event)
            if extra_data.get("notepad_closed") or extra_data.get("notepad_exited"):
                GLOBAL_CONTEXT.set_active_platform("")
                SERVICE_MANAGER.switch_service(SERVICE_AI_ASSISTANT, reason="Microsoft Notepad closed or exited")
            if msg:
                speak_and_record(clean_cmd, msg, extra=extra_data if extra_data else None)
            return ok, msg

        except Exception as err:
            err_msg = f"Microsoft Notepad error: {err}"
            speak_and_record(clean_cmd, err_msg)
            return False, err_msg

    # -----------------------------------------------------
    # 5. Microsoft Excel
    # -----------------------------------------------------

    if (module == "excel" or target_svc == SERVICE_EXCEL or (SERVICE_MANAGER.active_service == SERVICE_EXCEL and not intent.startswith("social_") and module not in ("ai", "search"))) and target_svc not in (SERVICE_WORD, SERVICE_WHATSAPP, SERVICE_EMAIL):

        SERVICE_MANAGER.switch_service(SERVICE_EXCEL, reason="Microsoft Excel Assistant active")
        GLOBAL_CONTEXT.set_active_platform("excel")
        _active_social_platform = ""

        ec = get_excel_controller()
        from .excel_controller import EXCEL_DIALOGUE_MANAGER

        try:
            ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input(clean_cmd, broadcast_fn=broadcast_event)
            speak_and_record(clean_cmd, msg)
            return ok, msg

        except Exception as err:
            err_msg = f"Microsoft Excel error: {err}"
            speak_and_record(clean_cmd, err_msg)
            return False, err_msg

    # -----------------------------------------------------
    # 5c. WhatsApp Web & Desktop Communication Service
    # -----------------------------------------------------

    is_general_search = (
        module == "search"
        or intent in ("web_search", "search_news_site", "open_search_result", "search_more_results", "open_named_website", "open_contextual_website", "search_similar_websites", "search_refine_topic", "browser_search")
        or re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|look\s+up|browse(?:\s+for)?)\s*", clean_cmd, re.I)
    ) and not any(clean_cmd.startswith(p) for p in ("find contact", "search contact", "search whatsapp", "search in whatsapp", "search chat"))

    if (
        not is_general_search
        and (
            module == "whatsapp"
            or target_svc == SERVICE_WHATSAPP
            or (SERVICE_MANAGER.active_service == SERVICE_WHATSAPP and not intent.startswith("social_") and module not in ("ai", "search"))
        )
        and target_svc not in (SERVICE_WORD, SERVICE_EXCEL, SERVICE_EMAIL, SERVICE_BROWSER)
    ):
        from .browser_modules.web_whatsapp import WHATSAPP_DIALOGUE_MANAGER

        try:
            ok, msg = WHATSAPP_DIALOGUE_MANAGER.handle_user_input(clean_cmd, broadcast_fn=broadcast_event)
            if ok or "active WhatsApp voice call" in msg or "Call is currently active" in msg:
                if ok:
                    SERVICE_MANAGER.switch_service(SERVICE_WHATSAPP, reason="WhatsApp Communication Service active")
                    GLOBAL_CONTEXT.set_active_platform("whatsapp")
                    _active_social_platform = ""
                speak_and_record(clean_cmd, msg)
                return ok, msg
            else:
                # Command not handled by WhatsApp dialogue manager; allow fallthrough
                pass
        except Exception as err:
            err_msg = f"WhatsApp Service error: {err}"
            speak_and_record(clean_cmd, err_msg)
            return False, err_msg

    # -----------------------------------------------------
    # 6. Gmail
    # -----------------------------------------------------

    if module == "gmail":

        GLOBAL_CONTEXT.set_active_platform("gmail")
        _active_social_platform = ""
        SERVICE_MANAGER.switch_service(SERVICE_EMAIL, reason="Gmail command executed.")

        if intent == "gmail_open":
            ok, msg = gmail_control.open_gmail()

        elif intent == "gmail_read_inbox":
            ok, msg = gmail_control.read_incoming_emails()

        elif intent == "gmail_start_compose":
            recipient = classified.get("recipient", "")
            ok, msg = gmail_control.start_compose(recipient)

        elif intent == "gmail_set_recipient":
            recipient = classified.get("recipient", "")
            ok, msg = gmail_control.set_recipient(recipient)

        elif intent == "gmail_change_recipient":
            recipient = classified.get("recipient", "")
            ok, msg = gmail_control.edit_field("recipient", recipient)

        elif intent == "gmail_set_subject":
            subject = classified.get("subject", "")
            ok, msg = gmail_control.set_subject(subject)

        elif intent == "gmail_change_subject":
            subject = classified.get("subject", "")
            ok, msg = gmail_control.edit_field("subject", subject)

        elif intent == "gmail_set_body":
            body = classified.get("body", "")
            ok, msg = gmail_control.set_body(body)

        elif intent == "gmail_change_body":
            body = classified.get("body", "")
            ok, msg = gmail_control.edit_field("body", body)

        elif intent == "gmail_set_attachment":
            attachment = classified.get("attachment", "")
            ok, msg = gmail_control.set_attachment(attachment)

        elif intent == "gmail_add_attachment":
            attachment = classified.get("attachment", "")
            ok, msg = gmail_control.edit_field("attachment", attachment)

        elif intent == "gmail_remove_attachment":
            ok, msg = gmail_control.edit_field("attachment", "none")

        elif intent == "gmail_review_draft":
            ok, msg = gmail_control.review_draft()

        elif intent == "gmail_cancel_draft":
            ok, msg = gmail_control.cancel_draft()
            GLOBAL_CONTEXT.clear_confirmation()
            SERVICE_MANAGER.clear_preserved_task(SERVICE_EMAIL)

        elif intent == "gmail_search":
            query = classified.get("query", "")
            ok, msg = gmail_control.search_emails(query)

        elif intent == "gmail_request_send":
            ok, msg = gmail_control.prepare_for_send()

        else:
            ok, msg = False, "Unknown Gmail action."

        # If draft is in review state, arm the confirmation safety guard
        if ok and gmail_control.get_draft_state().get("state") == "review":
            GLOBAL_CONTEXT.set_pending_confirmation("gmail_send", gmail_control.get_draft_state(), msg)

        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 7. Browser utilities
    # -----------------------------------------------------

    from .browser_control import (
        handle_browser_command,
        open_first_result,
        search_site,
        open_url,
        read_headlines,
    )

    # -----------------------------------------------------
    # 7a. Open a social media platform
    # -----------------------------------------------------

    if intent == "open_social":

        platform = str(
            classified.get("platform", "facebook")
        ).strip().lower()

        url = KNOWN_SOCIAL_URLS.get(
            platform,
            f"https://www.{platform}.com"
        )

        ok = open_url(url, site=platform)
        if not ok:
            from . import browser_dom
            msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
            speak_and_record(clean_cmd, msg)
            return False, msg

        if platform in SOCIAL_PLATFORMS:
            set_active_social_platform(platform)

        msg = (
            f"{platform.title()} is open. "
            "What would you like to do?"
        )

        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 7a-1. Switch to browser (without clearing social context)
    # -----------------------------------------------------

    if intent == "switch_to_browser":
        from . import browser_dom
        if not browser_dom.is_browser_available():
            msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
            speak_and_record(clean_cmd, msg)
            return False, msg

        from .browser_control import open_url
        try:
            open_url("about:blank", site="browser")
        except Exception as e:
            print("[DISPATCHER] Browser switch error:", e)

        msg = "Switched to Chrome browser. What would you like to search or open?"
        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 7b. Social media command handling
    # -----------------------------------------------------

    # Run for active social media commands, but never intercept explicit web searches or result selection.
    SEARCH_INTENTS = {
        "web_search",
        "browser_search",
        "open_search_result",
        "open_named_website",
        "open_contextual_website",
        "search_similar_websites",
        "search_more_results",
        "search_refine_topic",
        "read_headlines",
        "read_all_headlines",
        "read_specific_headline",
        "next_headline",
        "open_specific_headline",
        "browser_back",
        "headline_details",
        "open_news_article",
        "read_current_page",
        "read_search_result",
        "control_reading",
        "stop_reading",
        "answer_news_site_clarification",
        "clarify_command",
        "switch_to_browser",
    }

    # Check if this command explicitly mentions a social media platform
    mentions_social = any(
        re.search(r"\b" + re.escape(p) + r"\b", clean_cmd, re.IGNORECASE)
        for p in SOCIAL_PLATFORMS
    )

    if intent in {"social_video_control", "open_social"} or (
        intent not in SEARCH_INTENTS
        and module != "ai"
        and intent != "conversational_ai"
        and (_active_social_platform or mentions_social)
    ):
        print(f"[PIPELINE DIAGNOSTIC] 1. Transcription: {clean_cmd}")
        print(f"[PIPELINE DIAGNOSTIC] 2. Classified Intent: {intent} (Confidence: {classified.get('confidence')})")
        social_handled, social_msg = _handle_social_media(clean_cmd)

        if social_handled or intent in {"social_video_control", "open_social"}:
            extra_data = None
            try:
                extra_data = {
                    "activeSocialPlatform": _active_social_platform,
                    "socialState": social_media.get_social_state() if hasattr(social_media, "get_social_state") else {},
                }
            except Exception:
                pass
            speak_and_record(clean_cmd, social_msg, extra=extra_data)
            return True, social_msg

    # -----------------------------------------------------
    # 7c. Site search
    # -----------------------------------------------------

    if intent == "site_search":

        site = str(
            classified.get("site", "") or ""
        ).strip().lower()

        query = str(
            classified.get("query", "") or ""
        ).strip()

        # If the classifier defaults to Google but Facebook is
        # active, keep the search on the active social platform.
        if (
            _active_social_platform
            and (not site or site == "google")
        ):
            site = _active_social_platform

        if not site:
            site = "google"

        ok, msg = search_site(site, query)

        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 7d. Open search result
    # -----------------------------------------------------

    if intent == "open_search_result":

        result_number = classified.get("result_number", 1)

        ok, msg = open_first_result(result_number)

        extra_data = None
        try:
            from .browser_modules.search_engine import search_engine
            session = search_engine.get_latest_search_session()
            results = session.get("results", [])
            if results and 1 <= result_number <= len(results):
                opened_item = results[result_number - 1]
                target_url = opened_item.get("url", "")
                target_title = opened_item.get("title", "")
                GLOBAL_CONTEXT.set_active_page(url=target_url, title=target_title)
                GLOBAL_CONTEXT.set_selected_result(number=result_number, title=target_title, url=target_url)
                extra_data = {
                    "openedPage": opened_item,
                    "activeUrl": target_url,
                    "activeTitle": target_title,
                    "clearSearchResults": True,
                }
                broadcast_event("page_opened", {
                    "url": target_url,
                    "title": target_title,
                    "number": result_number,
                })
        except Exception as e:
            print("[DISPATCHER] open_search_result context update notice:", e)

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    if intent == "browser_back":
        from .browser_modules.social_media import browser_dom as _sm_dom
        res = _sm_dom.navigate_history("", direction="back")
        ok = bool(isinstance(res, dict) and res.get("success"))
        msg = (res.get("message") if isinstance(res, dict) else None) or ("Navigated back to the previous page." if ok else "Could not navigate back to the previous page.")
        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 7d-1. Open named website (by publisher/entity/name)
    # -----------------------------------------------------

    if intent == "open_named_website":

        name = str(classified.get("name", "")).strip()
        prefer_official = bool(classified.get("prefer_official", False))

        from .browser_modules.search_engine import search_engine
        ok, msg = search_engine.open_result_by_name(name, prefer_official=prefer_official)

        extra_data = None
        try:
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", ""),
                }
        except Exception:
            pass

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7d-2. Open contextual website ("open that website", "open its official site")
    # -----------------------------------------------------

    if intent == "open_contextual_website":

        prefer_official = bool(classified.get("prefer_official", False))
        category = classified.get("category", None)

        from .browser_modules.search_engine import search_engine
        ok, msg = search_engine.open_contextual_result(prefer_official=prefer_official, category=category)

        speak_and_record(clean_cmd, msg)
        return ok, msg

    # -----------------------------------------------------
    # 7d-3. Search similar websites / alternatives
    # -----------------------------------------------------

    if intent == "search_similar_websites":

        query = classified.get("query", None)

        from .browser_modules.search_engine import search_engine
        ok, msg = search_engine.search_similar_websites(query=query)

        extra_data = None
        try:
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", ""),
                }
        except Exception:
            pass

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7d-4. Show more results (pagination)
    # -----------------------------------------------------

    if intent == "search_more_results":

        from .browser_modules.search_engine import search_engine
        ok, msg = search_engine.search_more_results()

        extra_data = None
        try:
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", ""),
                }
        except Exception:
            pass

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7d-5. Refine search topic (latest updates, news, guide)
    # -----------------------------------------------------

    if intent == "search_refine_topic":

        refinement = str(classified.get("refinement", "latest updates"))

        from .browser_modules.search_engine import search_engine
        ok, msg = search_engine.refine_search_topic(refinement)

        extra_data = None
        try:
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", ""),
                }
        except Exception:
            pass

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7e-0. Browser / Chrome search (without clearing social context)
    # -----------------------------------------------------

    if intent == "browser_search":

        query = str(
            classified.get("query", "") or ""
        ).strip()

        ok, msg = search_site("google", query)

        extra_data = None
        try:
            from .browser_modules.search_engine import search_engine
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", query),
                }
        except Exception as e:
            print("Search session retrieval warning:", e)

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7e. General web search
    # -----------------------------------------------------

    if intent == "web_search":

        query = str(
            classified.get("query", "") or ""
        ).strip()
        explicit_web = bool(classified.get("explicit_web", False))

        # Check if search request is incomplete ("search for", "search", etc.)
        if classified.get("incomplete") or not query or query.lower() in ("for", "about"):
            SERVICE_MANAGER.switch_service(SERVICE_BROWSER, reason="Incomplete search query")
            GLOBAL_CONTEXT.set_active_platform("google")
            msg = "What would you like to search for?"
            speak_and_record(clean_cmd, msg)
            return True, msg

        # Explicit platform search:
        # "Search Bibek Gupta on Facebook"
        match = re.match(
            r"^(.+?)\s+(?:in|on)\s+"
            r"(facebook|instagram|youtube|tiktok|linkedin|"
            r"reddit|wikipedia|twitter|x)$",
            query,
            re.IGNORECASE
        )

        if match:

            clean_query = match.group(1).strip()
            site_target = match.group(2).strip().lower()

            ok, msg = search_site(site_target, clean_query)

            if site_target in SOCIAL_PLATFORMS:
                set_active_social_platform(site_target)

            speak_and_record(clean_cmd, msg)
            return ok, msg

        # Context-aware active social platform routing:
        # If a social platform is active (e.g. Facebook, Instagram, YouTube, TikTok)
        # and the user did NOT explicitly instruct a web/Google search,
        # preserve context and search inside that active platform.
        if _active_social_platform and not explicit_web:
            ok, msg = search_site(_active_social_platform, query)
            speak_and_record(clean_cmd, msg)
            return ok, msg

        # General web search: update active service to Browser
        SERVICE_MANAGER.switch_service(SERVICE_BROWSER, reason=f"Universal web search for {query}")
        GLOBAL_CONTEXT.set_active_platform("google")

        # When the user explicitly requests web search (explicit_web=True),
        # execute universal web search for this command WITHOUT destroying the active social platform state.
        # This preserves the active social context (e.g. Facebook) for subsequent generic commands.
        ok, msg = search_site("google", query)

        # Retrieve structured search session results for frontend display
        extra_data = None
        try:
            from .browser_modules.search_engine import search_engine
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", query),
                }
        except Exception as e:
            print("Search session retrieval warning:", e)

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7f. Search news website
    # -----------------------------------------------------

    if intent in {"search_news_site", "open_news_site"}:

        site = classified.get("site", "kantipur")
        q = classified.get("query") or f"{site} news"

        SERVICE_MANAGER.switch_service(SERVICE_BROWSER, reason=f"Search news site {site}")
        GLOBAL_CONTEXT.set_active_platform("google")

        ok, msg = search_site("google", q)

        extra_data = None
        try:
            from .browser_modules.search_engine import search_engine
            session = search_engine.get_latest_search_session()
            if session.get("results"):
                extra_data = {
                    "searchResults": session.get("results", []),
                    "searchQuery": session.get("query", q),
                }
        except Exception:
            pass

        speak_and_record(clean_cmd, msg, extra=extra_data)
        return ok, msg

    # -----------------------------------------------------
    # 7f-2. Answer news site clarification
    # -----------------------------------------------------

    if intent == "answer_news_site_clarification":

        GLOBAL_CONTEXT.clear_pending_clarification()
        site_name = str(classified.get("site_name", "BBC News")).strip()
        news_url = str(classified.get("url", "https://www.bbc.com/news")).strip()

        from .browser_control import open_url
        ok = open_url(news_url, site=site_name)
        if not ok:
            from . import browser_dom
            msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
            speak_and_record(clean_cmd, msg)
            return False, msg
        time.sleep(1.0)

        # Extract top 4 live headlines
        from .browser_modules.reading import reading
        hl_result = reading.read_headlines() if hasattr(reading, "read_headlines") else ""
        if not hl_result or "could not" in hl_result.lower():
            msg = f"Opening {site_name.title()} at {news_url}. You can ask me to read the headlines once the page loads."
        else:
            msg = f"Opening {site_name.title()} and retrieving its current headlines:\n{hl_result}"

        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 7f-3. Read Search Result from active search session
    # -----------------------------------------------------

    if intent == "read_search_result":

        target_num = int(classified.get("result_number", 1))
        read_all = bool(classified.get("read_all", False))
        is_summary = bool(classified.get("summarize", False))

        from .browser_modules.search_engine import search_engine
        session = search_engine.get_latest_search_session()
        results = session.get("results", [])
        if not results:
            msg = "I do not have active search results available. Please search first, then ask me to read a result."
            speak_and_record(clean_cmd, msg)
            return False, msg

        if read_all:
            items = []
            for r in results[:5]:
                items.append(f"{r.get('number', len(items)+1)}. {r.get('title', '')} from {r.get('domain', 'web')}")
            spoken_res = f"Here are the top {len(items)} results for {session.get('query', '')}: " + "; ".join(items) + "."
            speak_and_record(clean_cmd, spoken_res, async_tts=True)
            return True, spoken_res

        if target_num < 1 or target_num > len(results):
            msg = f"Result number {target_num} is not available. There are {len(results)} results."
            speak_and_record(clean_cmd, msg)
            return False, msg

        res_item = results[target_num - 1]
        title = res_item.get("title", "")
        snippet = res_item.get("snippet", "")
        domain = res_item.get("domain", "")

        if is_summary:
            spoken_res = f"Summary of result {target_num} from {domain or 'search'}: {title}. {snippet}"
        else:
            spoken_res = f"Result {target_num} from {domain or 'search'}: {title}. {snippet}"
        speak_and_record(clean_cmd, spoken_res)
        return True, spoken_res

    # -----------------------------------------------------
    # 7g. Read headlines
    # -----------------------------------------------------

    if intent in {"read_headlines", "read_all_headlines"}:

        from .browser_modules.reading import reading
        active_url = ""
        active_title = ""

        def _is_invalid_news_url(u: str) -> bool:
            if not u:
                return True
            u_low = str(u).lower().strip()
            if any(local in u_low for local in ("localhost", "127.0.0.1", "about:blank", "chrome://", "chrome-extension://", "edge://")):
                return True
            if hasattr(reading, "_is_local_or_internal_url") and reading._is_local_or_internal_url(u):
                return True
            return False

        print(f"[VOICE INPUT] {clean_cmd}")
        print("[INTENT] Detected: READ_CURRENT_PAGE_HEADLINES")
        print("[BROWSER] Getting active Chrome tab...")

        # Priority 1: Check if an active browser tab is accessible via extension bridge
        try:
            from . import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                tab_info = extension_bridge.BRIDGE.send_command_sync("get_active_tab_url")
                if tab_info.get("success"):
                    cand_url = tab_info.get("url") or ""
                    if not _is_invalid_news_url(cand_url):
                        active_url = cand_url
                        active_title = tab_info.get("title") or ""
        except Exception:
            pass

        # Priority 1b: Fallback to CDP
        if not active_url:
            try:
                from . import browser_dom
                cand_url = browser_dom.get_current_url()
                if not _is_invalid_news_url(cand_url):
                    active_url = cand_url
            except Exception:
                pass

        # Priority 2: Opened result context from previous search
        if not active_url and GLOBAL_CONTEXT.selected_result_url:
            if not _is_invalid_news_url(GLOBAL_CONTEXT.selected_result_url):
                active_url = GLOBAL_CONTEXT.selected_result_url
                active_title = GLOBAL_CONTEXT.selected_result_title

        if not active_url and GLOBAL_CONTEXT.active_page_url:
            if not _is_invalid_news_url(GLOBAL_CONTEXT.active_page_url):
                active_url = GLOBAL_CONTEXT.active_page_url
                active_title = GLOBAL_CONTEXT.active_page_title

        if not active_url and hasattr(reading, "_active_url"):
            cand_url = str(reading._active_url() or "")
            if not _is_invalid_news_url(cand_url):
                active_url = cand_url

        # Priority 5: If no browser page is available, explain and offer news sites
        if not active_url or _is_invalid_news_url(active_url):
            GLOBAL_CONTEXT.set_pending_clarification("news_site")
            msg = "I cannot access an active browser page. Would you like me to open a news website like BBC News, Online Khabar, or Kantipur?"
            speak_and_record(clean_cmd, msg)
            return True, msg

        # Clear any old news site clarification since we have an active page
        GLOBAL_CONTEXT.clear_pending_clarification()

        site_name = reading._site_name_from_url(active_url, active_title) if hasattr(reading, "_site_name_from_url") else (active_title or "News")
        print(f"[BROWSER] Active URL: {active_url}")
        print(f"[BROWSER] Active page title: {active_title or site_name}")
        print("[HEADLINES] Extracting current page headlines...")

        # Extract live headlines from active page (News site, search results, or article)
        hl_data = {}
        try:
            from . import browser_dom
            hl_data = browser_dom.extract_live_headlines()
            if hl_data.get("url") and _is_invalid_news_url(hl_data.get("url")):
                hl_data = {}
        except Exception as e:
            print(f"[HEADLINES] DOM extraction error: {e}")

        headlines = hl_data.get("headlines", [])
        items = hl_data.get("items", [])
        page_url = hl_data.get("url") or active_url
        page_title = hl_data.get("title") or active_title

        if not headlines:
            result = reading.read_headlines() if hasattr(reading, "read_headlines") else read_headlines()
            if result:
                lines = [l.strip() for l in result.splitlines() if l.strip()]
                headlines = [re.sub(r"^\d+[\.\)]\s*", "", l) for l in lines]
                items = [{"number": i, "title": h, "url": page_url, "snippet": "", "language": "en"} for i, h in enumerate(headlines, 1)]

        if not headlines and page_title and not _is_invalid_news_url(page_url):
            headlines = [page_title]
            items = [{"number": 1, "title": page_title, "url": page_url, "snippet": "", "language": "en"}]

        # Clean and filter headlines
        cleaned_headlines = []
        cleaned_items = []
        for idx, h in enumerate(headlines):
            h_clean = h.strip()
            if not h_clean or len(h_clean) < 8:
                continue
            if h_clean.lower() in {"voice-controlled assistant", "va assist", "bbc news", "bbc"}:
                continue
            cleaned_headlines.append(h_clean)
            if idx < len(items):
                cleaned_items.append(items[idx])
            else:
                cleaned_items.append({"number": len(cleaned_headlines), "title": h_clean, "url": page_url, "snippet": "", "language": "en"})

        headlines = cleaned_headlines
        items = cleaned_items

        if not headlines:
            msg = "I could not find readable headlines on the current page."
            speak_and_record(clean_cmd, msg)
            return True, msg

        # Limit to top 4 headlines unless read_all_headlines was requested
        max_h = len(headlines) if intent == "read_all_headlines" else min(4, len(headlines))
        selected_headlines = headlines[:max_h]
        selected_items = items[:max_h] if items else [
            {"number": i, "title": h, "url": page_url, "snippet": "", "language": "en"}
            for i, h in enumerate(selected_headlines, 1)
        ]

        print(f"[HEADLINES] Found {len(selected_headlines)} valid headlines.")
        print("[HEADLINES] Updated frontend ChartBox.")
        print("[TTS] Reading the four extracted headlines...")

        # Log extracted headlines clearly to terminal for verification
        print("\n=======================================================")
        print(f"========== EXTRACTED HEADLINES ({len(selected_headlines)}) ==========")
        print(f"Source URL: {page_url}")
        print(f"Page Title: {page_title}")
        for idx, h in enumerate(selected_headlines, start=1):
            print(f"[{idx}] {h}")
        print("=======================================================\n")

        # Save to context for follow-up commands
        GLOBAL_CONTEXT.set_headlines(selected_items, url=page_url)
        GLOBAL_CONTEXT.set_active_page(url=page_url, title=page_title)

        # Language detection (Kala TTS for Nepali, Piper/system for English)
        is_nepali = any(re.search(r"[\u0900-\u097F]", h) for h in selected_headlines)
        lang = "ne" if is_nepali else "en"

        # Site / source label
        site_label = site_name or "this page"
        for d in ("BBC", "Online Khabar", "Kantipur", "Setopati", "Ratopati", "The Himalayan Times", "CNN", "Reuters", "The Guardian"):
            if d.lower().replace(" ", "") in page_url.lower():
                site_label = "BBC News" if "bbc" in d.lower() else d
                break
        else:
            if any(engine in page_url.lower() for engine in ("google.com", "bing.com", "duckduckgo.com")):
                site_label = "the search results"
            elif page_title:
                clean_title = re.sub(r"\s*[-–|].*$", "", page_title).strip()
                if clean_title:
                    site_label = clean_title

        if is_nepali:
            resp_lines = [f"{site_label} बाट मुख्य समाचारहरू:"]
        else:
            resp_lines = [f"Here are the top headlines from {site_label}:"]

        for i, h in enumerate(selected_headlines, start=1):
            resp_lines.append(f"{i}. {h}")

        response = "\n".join(resp_lines)

        # Build clean sequential spoken version: "Here are the top four headlines from BBC News. First: ... Second: ... Third: ... Fourth: ..."
        ordinals = ["First", "Second", "Third", "Fourth", "Fifth"]
        spoken_parts = [f"Here are the top {'four ' if len(selected_headlines) == 4 else ''}headlines from {site_label}."]
        for i, h in enumerate(selected_headlines):
            prefix = ordinals[i] if i < len(ordinals) else f"Number {i+1}"
            spoken_parts.append(f"{prefix}: {h}.")
        spoken_response = " ".join(spoken_parts)

        # Broadcast event to frontend
        broadcast_event("headlines", {
            "url": page_url,
            "title": page_title,
            "headlines": selected_headlines,
            "items": selected_items,
        })

        speak_and_record(
            clean_cmd,
            response,
            language=lang,
            spoken_response=spoken_response,
            extra={
                "headlines": selected_items,
                "site": site_label,
                "url": page_url,
                "pageTitle": page_title,
            }
        )
        print("[STATUS] Headline reading completed.")
        return True, response

    if intent == "next_headline":
        from .browser_modules.reading import reading
        msg = reading.read_next_headline()
        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 7h. Read a specific headline (Follow-up)
    # -----------------------------------------------------

    if intent == "read_specific_headline":

        headline_num = classified.get("headline_number", 1)
        item = GLOBAL_CONTEXT.get_headline(headline_num)

        if not item:
            # If not in context, try extracting live headlines first
            try:
                from . import browser_dom
                hl_data = browser_dom.extract_live_headlines()
                if hl_data.get("headlines"):
                    items = hl_data.get("items") or [
                        {"number": i, "title": h, "url": hl_data.get("url", "")}
                        for i, h in enumerate(hl_data["headlines"], 1)
                    ]
                    GLOBAL_CONTEXT.set_headlines(items, url=hl_data.get("url", ""))
                    item = GLOBAL_CONTEXT.get_headline(headline_num)
            except Exception:
                pass

        if item:
            title = item.get("title", "")
            is_nepali = bool(re.search(r"[\u0900-\u097F]", title))
            lang = "ne" if is_nepali else "en"

            print(f"\n[SPECIFIC HEADLINE {headline_num}] {title}\n")

            if is_nepali:
                nep_ord = {1: "पहिलो", 2: "दोस्रो", 3: "तेस्रो", 4: "चौथो", 5: "पाँचौँ"}.get(headline_num, str(headline_num))
                response = f"{nep_ord} हेडलाइन: {title}"
            else:
                response = f"Headline {headline_num}: {title}."

            speak_and_record(clean_cmd, response, language=lang)
            return True, response

        response = f"I don't have headline {headline_num} recorded. Please ask me to read the headlines first."
        speak_and_record(clean_cmd, response)
        return False, response

    # -----------------------------------------------------
    # 7h-2. Open specific headline
    # -----------------------------------------------------

    if intent == "open_specific_headline":

        headline_num = classified.get("headline_number", 1)
        item = GLOBAL_CONTEXT.get_headline(headline_num)

        if item and item.get("url"):
            target_url = item["url"]
            title = item.get("title", f"Headline {headline_num}")
            from .browser_control import open_url
            opened = open_url(target_url, site="news")
            if opened:
                GLOBAL_CONTEXT.set_selected_result(number=headline_num, title=title, url=target_url)
                msg = f"Opening headline {headline_num}, {title}."
                speak_and_record(clean_cmd, msg)
                return True, msg

        response = f"Could not find a link for headline {headline_num} to open."
        speak_and_record(clean_cmd, response)
        return False, response

    # -----------------------------------------------------
    # 7h-3. Headline details
    # -----------------------------------------------------

    if intent == "headline_details":

        headline_num = classified.get("headline_number", 1)
        item = GLOBAL_CONTEXT.get_headline(headline_num)

        if item:
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            is_nepali = bool(re.search(r"[\u0900-\u097F]", title + snippet))
            lang = "ne" if is_nepali else "en"
            if snippet:
                response = f"Details for headline {headline_num}, {title}: {snippet}"
            else:
                response = f"Headline {headline_num} is titled: {title}. You can say open the headline to view the complete article."
            speak_and_record(clean_cmd, response, language=lang)
            return True, response

        response = f"I do not have details for headline {headline_num}."
        speak_and_record(clean_cmd, response)
        return False, response

    # -----------------------------------------------------
    # 7i. Read current page / live article content
    # -----------------------------------------------------

    if intent == "read_current_page":

        broadcast_event("status", {
            "status": "reading",
            "message": "Reading live webpage..."
        })
        is_summary = bool(classified.get("summarize", False))

        content_data = None
        try:
            from . import browser_dom
            if not browser_dom.is_browser_available():
                msg = browser_dom.CDP_UNAVAILABLE_MESSAGE
                speak_and_record(clean_cmd, msg)
                return False, msg
            content_data = browser_dom.extract_live_page_content()
        except Exception:
            pass

        if content_data and content_data.get("success") and content_data.get("text"):
            article_text = content_data["text"]
            active_url = content_data.get("url", "")
        else:
            from .browser_modules.reading import reading
            active_url = ""
            if hasattr(reading, "_active_url"):
                active_url = str(reading._active_url() or "")

            if not active_url or active_url.startswith(("chrome://", "about:")):
                msg = "There is no active web page open in the browser to read."
                speak_and_record(clean_cmd, msg)
                return False, msg

            article_text = reading.read_article()

        if not article_text or "could not" in article_text.lower():
            broadcast_event("status", {
                "status": "error",
                "message": "Unable to retrieve live page content."
            })
            msg = "I could not extract readable content from the current page. Please wait for the page to finish loading and try again."
            speak_and_record(clean_cmd, msg)
            return False, msg

        # Extract top 3-4 clean sentences
        sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", article_text) if len(s.strip()) > 15]
        cleaned_sentences = []
        for s in sentences:
            if not any(w in s.lower() for w in ("cookie", "privacy policy", "all rights reserved", "terms of use", "subscribe", "sign in")):
                cleaned_sentences.append(s)
            if len(cleaned_sentences) >= 4:
                break

        summary_text = " ".join(cleaned_sentences) if cleaned_sentences else article_text[:350]
        prefix = "Here is a summary of the current page: " if is_summary else "Here is what this page says: "
        response_msg = prefix + summary_text

        broadcast_event("status", {
            "status": "reading_completed",
            "message": "Reading completed."
        })
        speak_and_record(clean_cmd, response_msg)
        return True, response_msg

    # -----------------------------------------------------
    # 7j. Reading Flow Control (pause, resume)
    # -----------------------------------------------------

    if intent == "control_reading":
        action = classified.get("action", "pause")
        try:
            from .voice_assistant_test import pause_windows_audio, resume_windows_audio
            if action == "pause":
                pause_windows_audio()
            elif action == "resume":
                resume_windows_audio()
        except Exception:
            pass

        msg = "Paused reading." if action == "pause" else "Resuming reading."
        speak_and_record(clean_cmd, msg)
        return True, msg

    # -----------------------------------------------------
    # 8. Browser command handler
    # -----------------------------------------------------

    try:

        handled, msg = handle_browser_command(clean_cmd)

        if handled:

            speak_and_record(clean_cmd, msg)
            return True, msg

    except Exception as browser_err:

        print("browser_control error:", browser_err)

    # -----------------------------------------------------
    # 9. Conversational AI fallback
    # -----------------------------------------------------

    SERVICE_MANAGER.switch_service(
        SERVICE_AI_ASSISTANT,
        reason="Conversational AI fallback"
    )
    ok, ai_answer, search_cards = CONVERSATION_CONTROLLER.handle_user_input(
        clean_cmd, broadcast_fn=broadcast_event
    )
    _latest_search_results = search_cards or []
    extra_data = {}
    if search_cards:
        extra_data["searchResults"] = search_cards

    is_ne = any(ord(c) >= 0x0900 and ord(c) <= 0x097F for c in clean_cmd)
    lang = "ne" if is_ne else "en"

    # Stage 2: Separate complete frontend display from concise spoken response.
    # Check if user explicitly requested full / entire content reading.
    is_explicit_full_reading = bool(re.search(
        r"\b(?:read\s+(?:the\s+)?(?:full|entire|whole|complete|all)|in\s+full|completely|word\s+for\s+word|don'?t\s+shorten)\b",
        clean_cmd,
        re.IGNORECASE,
    ))

    if is_explicit_full_reading:
        spoken_ai_answer = ai_answer
    else:
        from .conversational_ai.ai_provider import extract_concise_spoken_response
        spoken_ai_answer = extract_concise_spoken_response(ai_answer, is_nepali=is_ne)

    speak_and_record(
        clean_cmd,
        ai_answer,
        language=lang,
        extra=extra_data if extra_data else None,
        spoken_response=spoken_ai_answer,
    )
    return ok, ai_answer
