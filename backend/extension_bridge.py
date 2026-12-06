"""
VA Assist - Chrome Extension Bridge
-----------------------------------
Provides a direct, secure WebSocket bridge between the FastAPI backend
and the VA Assist Chrome Extension running inside the user's existing Chrome.

Features:
1. Reuses user's already-open Chrome window and logged-in profiles.
2. Supports tab opening, tab switching, and tab reuse without launching new Chrome processes.
3. Performs real DOM video actions (play, pause, mute, unmute, next, previous, like, unlike).
4. Extracts live news headlines and webpage article content.
5. Heartbeat ping/pong and connection status tracking.
6. Robust session replacement and cleanup protection.
"""

from __future__ import annotations

import os
import sys
import time
import json
import uuid
import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger("va_assist_extension")

EXTENSION_UNAVAILABLE_MESSAGE = (
    "VA Assist Chrome extension is not connected. "
    "Please install or enable the extension in your existing Chrome."
)


@dataclass
class ExtensionSession:
    """Represents an active, verified Chrome Extension connection session."""
    session_id: str
    websocket: WebSocket
    connected_at: float
    last_heartbeat: float
    is_registered: bool = False
    client_info: Dict[str, Any] = field(default_factory=dict)
    commands_executed: int = 0


class ExtensionBridgeManager:
    """Manages WebSocket connection and command dispatching to the Chrome Extension."""

    def __init__(self):
        self._active_session: Optional[ExtensionSession] = None
        self._pending_requests: Dict[str, asyncio.Future] = {}
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._lock: Optional[asyncio.Lock] = None
        self._lock_loop: Optional[asyncio.AbstractEventLoop] = None
        self._last_disconnect_reason: str = ""
        self._last_disconnect_time: float = 0.0
        self._last_connection_error: str = ""
        self._last_command_action: str = ""
        self._last_command_result: Dict[str, Any] = {}

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    def _get_lock(self) -> asyncio.Lock:
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None
        if self._lock is None or self._lock_loop != current_loop:
            self._lock = asyncio.Lock()
            self._lock_loop = current_loop
        return self._lock

    def is_connected(self) -> bool:
        """Return True ONLY if an active, registered, and non-expired extension session is alive."""
        if self._active_session is None:
            return False
        if not self._active_session.is_registered:
            return False
        # Heartbeat check: must have received ping/pong within the last 25 seconds
        if time.time() - self._active_session.last_heartbeat > 25.0:
            return False
        return True

    def record_heartbeat(self, session_id: str = "", info: Optional[Dict[str, Any]] = None):
        """Record an HTTP heartbeat fallback from the extension."""
        now = time.time()
        print("[EXTENSION] Heartbeat received")
        if self._active_session:
            self._active_session.last_heartbeat = now
            if session_id:
                self._active_session.session_id = session_id
            if info:
                self._active_session.client_info.update(info)

    def get_status(self) -> Dict[str, Any]:
        """Return diagnostic status of the extension bridge."""
        sess = self._active_session
        is_conn = self.is_connected()
        now = time.time()

        if sess is None:
            state_category = "extension_not_installed" if not self._last_disconnect_time else "disconnected"
            status_text = "DISCONNECTED (Extension not attached)"
        elif not sess.is_registered:
            state_category = "registration_failed"
            status_text = "CONNECTING (Handshake pending)"
        elif now - sess.last_heartbeat > 25.0:
            state_category = "heartbeat_expired"
            status_text = "DEGRADED (Heartbeat expired)"
        else:
            state_category = "extension_connected_and_ready"
            status_text = "CONNECTED (Existing Chrome Active & Ready)"

        return {
            "connected": is_conn,
            "state_category": state_category,
            "status_text": status_text,
            "registration": "verified" if (sess and sess.is_registered) else ("pending" if sess else "none"),
            "session_id": sess.session_id if sess else "",
            "version": (sess.client_info.get("extensionVersion") or "1.0.0") if sess else "none",
            "connected_at": sess.connected_at if sess else 0.0,
            "connection_duration_seconds": round(now - sess.connected_at, 1) if sess else 0.0,
            "last_heartbeat": sess.last_heartbeat if sess else 0.0,
            "seconds_since_heartbeat": round(now - sess.last_heartbeat, 1) if sess else None,
            "client_info": sess.client_info if sess else {},
            "total_commands_executed": sess.commands_executed if sess else 0,
            "pending_requests_count": len(self._pending_requests),
            "last_disconnect_reason": self._last_disconnect_reason,
            "last_disconnect_time": self._last_disconnect_time,
            "last_connection_error": self._last_connection_error,
            "last_command_action": self._last_command_action,
            "last_command_result": self._last_command_result,
        }

    async def handle_websocket(self, websocket: WebSocket):
        """Handle incoming WebSocket connection from the Chrome extension background worker."""
        client_host = "unknown"
        client_port = "unknown"
        headers_info = {}
        try:
            if hasattr(websocket, "client") and websocket.client:
                client_host = getattr(websocket.client, "host", "unknown")
                client_port = getattr(websocket.client, "port", "unknown")
            if hasattr(websocket, "headers") and websocket.headers:
                headers_info = {
                    "origin": websocket.headers.get("origin", "none"),
                    "user-agent": websocket.headers.get("user-agent", "none"),
                }
        except Exception:
            pass

        print(f"[EXTENSION] Incoming WebSocket from {client_host}:{client_port} (origin: {headers_info.get('origin', 'none')}). Accepting...")
        await websocket.accept()

        temp_id = f"conn-{uuid.uuid4().hex[:8]}"
        session = ExtensionSession(
            session_id=temp_id,
            websocket=websocket,
            connected_at=time.time(),
            last_heartbeat=time.time(),
            is_registered=False,
        )

        # Safely bind the new session and close previous connection if present
        async with self._get_lock():
            old_session = self._active_session
            if old_session and old_session.websocket != websocket:
                print(f"[EXTENSION] Replacing previous session '{old_session.session_id}' with new connection.")
                try:
                    await old_session.websocket.close(code=1000, reason="Replaced by new connection")
                except Exception:
                    pass
            self._active_session = session
            if self._loop is None:
                self._loop = asyncio.get_running_loop()

        print(f"[EXTENSION] WebSocket accepted (session: {temp_id}). Awaiting registration handshake...")

        try:
            while True:
                data_text = await websocket.receive_text()
                session.last_heartbeat = time.time()

                try:
                    msg = json.loads(data_text)
                except Exception as parse_err:
                    print(f"[EXTENSION] Failed to parse received JSON frame: {parse_err}")
                    continue

                msg_type = msg.get("type", "")
                msg_id = msg.get("id", "")

                # 1. Registration Handshake
                if msg_type == "handshake":
                    client_session_id = msg.get("sessionId") or temp_id
                    session.session_id = client_session_id
                    session.client_info = msg.get("info", {})
                    session.is_registered = True
                    ext_ver = session.client_info.get("extensionVersion", "1.0.0")
                    platform = session.client_info.get("platform", "existing-chrome")
                    print(f"[EXTENSION] Handshake received from sessionId='{client_session_id}' (ver={ext_ver}, platform={platform}).")
                    print(f"[EXTENSION] Session registered: {client_session_id} is active and verified.")

                    ack_payload = {
                        "type": "handshake_ack",
                        "sessionId": client_session_id,
                        "status": "ready",
                        "timestamp": time.time()
                    }
                    await websocket.send_text(json.dumps(ack_payload))
                    print(f"[EXTENSION] Handshake ACK sent to sessionId='{client_session_id}'. Bridge is READY.")
                    continue

                # 2. Ping / Pong Heartbeats
                if msg_type == "ping":
                    print(f"[EXTENSION] Heartbeat ping received from sessionId='{session.session_id}'. Responding with pong.")
                    session.last_heartbeat = time.time()
                    await websocket.send_text(json.dumps({
                        "type": "pong",
                        "sessionId": session.session_id,
                        "timestamp": time.time()
                    }))
                    continue

                if msg_type == "pong":
                    print(f"[EXTENSION] Heartbeat pong received from sessionId='{session.session_id}'.")
                    session.last_heartbeat = time.time()
                    continue

                # 3. Response to a Pending Request
                if msg_id and msg_id in self._pending_requests:
                    session.commands_executed += 1
                    self._last_command_result = msg
                    print(f"[EXTENSION] Command executed: id={msg_id}, success={msg.get('success', False)}")
                    future = self._pending_requests.pop(msg_id)
                    if not future.done():
                        future.set_result(msg)

        except (WebSocketDisconnect, asyncio.CancelledError) as e:
            code = getattr(e, "code", 1000)
            reason = getattr(e, "reason", "") or "normal client disconnect"
            self._last_disconnect_reason = f"Client disconnected (code={code}, reason='{reason}'): {e}"
            self._last_disconnect_time = time.time()
            print(f"[EXTENSION] Disconnected (session '{session.session_id}', code={code}, reason='{reason}')")
        except Exception as e:
            self._last_disconnect_reason = f"Connection error: {e}"
            self._last_connection_error = str(e)
            self._last_disconnect_time = time.time()
            print(f"[EXTENSION] Disconnected with error in '{session.session_id}': {type(e).__name__}: {e}")
        finally:
            # Safe cleanup: only clear if this session is STILL the active one
            async with self._get_lock():
                if self._active_session and self._active_session.websocket == websocket:
                    self._active_session = None
                    print(f"[EXTENSION] Session cleared: {session.session_id}")
                    for req_id, future in list(self._pending_requests.items()):
                        if not future.done():
                            future.set_exception(RuntimeError("Extension disconnected while waiting for response."))
                    self._pending_requests.clear()
                else:
                    print(f"[EXTENSION] Stale socket cleanup for {session.session_id}; active session preserved.")

    async def send_command_async(self, action: str, params: Optional[Dict[str, Any]] = None, timeout: float = 8.0) -> Dict[str, Any]:
        """Send a command asynchronously to the Chrome extension and await verified response."""
        if not self.is_connected() or self._active_session is None:
            return {"success": False, "error": EXTENSION_UNAVAILABLE_MESSAGE, "message": EXTENSION_UNAVAILABLE_MESSAGE}

        cmd_id = str(uuid.uuid4())
        loop = self._loop or asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        self._pending_requests[cmd_id] = future
        self._last_command_action = action

        payload = {
            "id": cmd_id,
            "action": action,
            "params": params or {},
            "timestamp": time.time()
        }

        print(f"[EXTENSION] Command received: dispatching '{action}' to Chrome (id={cmd_id})...")

        try:
            await self._active_session.websocket.send_text(json.dumps(payload))
            response = await asyncio.wait_for(future, timeout=timeout)
            return response
        except asyncio.TimeoutError:
            self._pending_requests.pop(cmd_id, None)
            err_msg = f"Timeout waiting for Chrome extension action '{action}'."
            print(f"[EXTENSION] Command timeout for '{action}'")
            return {"success": False, "error": err_msg, "timeout": True}
        except Exception as e:
            self._pending_requests.pop(cmd_id, None)
            return {"success": False, "error": str(e)}

    def send_command_sync(self, action: str, params: Optional[Dict[str, Any]] = None, timeout: float = 8.0) -> Dict[str, Any]:
        """Synchronously send a command from worker threads (VoiceService, Dispatcher) to the extension."""
        # Grace period: If extension is briefly reconnecting, give it up to 1.5s to establish handshake
        if not self.is_connected():
            for _ in range(15):
                time.sleep(0.1)
                if self.is_connected():
                    break

        if not self.is_connected():
            return {"success": False, "error": EXTENSION_UNAVAILABLE_MESSAGE, "message": EXTENSION_UNAVAILABLE_MESSAGE}

        if self._loop is None or not self._loop.is_running():
            return {"success": False, "error": "Backend event loop is not active."}

        coro = self.send_command_async(action, params=params, timeout=timeout)
        try:
            future = asyncio.run_coroutine_threadsafe(coro, self._loop)
            return future.result(timeout=timeout + 1.0)
        except Exception as e:
            return {"success": False, "error": str(e), "message": EXTENSION_UNAVAILABLE_MESSAGE if not self.is_connected() else str(e)}

    # -----------------------------------------------------------------------
    # HIGH-LEVEL BROWSER & TAB OPERATIONS
    # -----------------------------------------------------------------------

    def open_or_switch_tab(self, url: str, site: str = "") -> Tuple[bool, str]:
        """Open a URL in an existing tab (if open) or create a new tab in the existing Chrome window."""
        res = self.send_command_sync("open_or_switch_tab", {"url": url, "site": site})
        if res.get("success"):
            verified_url = res.get("url") or url
            return True, verified_url
        return False, res.get("message") or res.get("error") or EXTENSION_UNAVAILABLE_MESSAGE

    def get_current_url(self) -> str:
        """Get live URL of the active tab in existing Chrome."""
        res = self.send_command_sync("get_active_tab_url")
        if res.get("success"):
            return res.get("url") or ""
        return ""

    def reload_extension(self) -> Tuple[bool, str]:
        """Trigger an in-place reload of the extension in existing Chrome without browser restart."""
        res = self.send_command_sync("reload_extension")
        if res.get("success"):
            return True, res.get("message") or "Extension reloaded."
        return False, res.get("error") or "Failed to reload extension."

    def close_current_tab(self) -> Tuple[bool, str]:
        """Close the currently active tab in existing Chrome."""
        res = self.send_command_sync("close_tab")
        if res.get("success"):
            return True, res.get("message") or "Closed current browser tab."
        return False, res.get("message") or res.get("error") or "Could not close browser tab."

    # -----------------------------------------------------------------------
    # VIDEO DOM CONTROLS (Verified against DOM properties)
    # -----------------------------------------------------------------------

    def video_action(self, platform: str, action: str) -> Tuple[bool, str]:
        """Execute and verify a video control (play, pause, mute, unmute, like, unlike) via the extension."""
        print(f"[PIPELINE DIAGNOSTIC] 5. WebSocket Command Sent: video_action -> platform={platform}, command={action}")
        res = self.send_command_sync("video_action", {"platform": platform, "command": action})
        verified = bool(res.get("state_verified") or (res.get("success") and res.get("verified")))
        print(f"[PIPELINE DIAGNOSTIC] 5b. WebSocket Response Received: {res}")

        # Strict response mapping based on verified state
        if action == "unmute":
            before_paused = False
            actual_paused = False
            if isinstance(res.get("before_state"), dict):
                before_paused = bool(res["before_state"].get("paused"))
            if isinstance(res.get("actual_state"), dict):
                actual_paused = bool(res["actual_state"].get("paused"))

            # An unexpected pause occurs ONLY if it was playing before and paused afterwards
            unexpected_pause = (not before_paused and actual_paused) or res.get("result_type") == "unmute_paused"
            if unexpected_pause:
                if res.get("error_code") == "autoplay_gesture_required":
                    return False, "Chrome blocked unmuting without a direct click on the Instagram tab, so the video paused."
                return False, "I couldn't turn on the sound. The video paused."

            if verified:
                return True, res.get("message") or "Video sound is on."
            if res.get("already") and res.get("success"):
                return True, res.get("message") or "Video sound is on."
            return False, res.get("message") or "I couldn't confirm that action worked."

        if action == "mute":
            actual_muted = True
            if isinstance(res.get("actual_state"), dict):
                actual_muted = bool(res["actual_state"].get("muted", True))
            if verified and actual_muted:
                return True, res.get("message") or "Video sound is off."
            if res.get("already") and res.get("success"):
                return True, res.get("message") or "Video sound is off."
            return False, "I couldn't mute the video."

        if action in {"pause", "stop"}:
            if verified or (res.get("already") and res.get("success")):
                return True, res.get("message") or "Video paused."
            return False, "I couldn't confirm that action worked."

        if action == "play":
            if verified or (res.get("already") and res.get("success")):
                return True, res.get("message") or "Playing video."
            return False, "I couldn't confirm that action worked."

        if action in {"like", "unlike"}:
            if verified or (res.get("already") and res.get("success")):
                return True, res.get("message") or f"{action.title()} action completed."
            return False, res.get("message") or res.get("error") or f"Could not {action} the video."

        if verified or (res.get("already") and res.get("success")):
            return True, res.get("message") or f"Executed {action} on {platform.title()}."
        return False, res.get("message") or "I couldn't confirm that action worked."

    def next_video(self, platform: str) -> Tuple[bool, str]:
        """Navigate to the next video/reel in feed via the extension with verified state."""
        res = self.send_command_sync("next_video", {"platform": platform})
        print(f"[NAV DIAGNOSTIC] next_video response from extension: {res}")
        verified = bool(res.get("state_verified") or (res.get("success") and res.get("verified")))
        if verified:
            return True, res.get("message") or "Moved to the next video."
        return False, res.get("message") or "I couldn't confirm that action worked."

    def previous_video(self, platform: str) -> Tuple[bool, str]:
        """Navigate to previous video/reel in feed via the extension with verified state."""
        res = self.send_command_sync("previous_video", {"platform": platform})
        print(f"[NAV DIAGNOSTIC] previous_video response from extension: {res}")
        verified = bool(res.get("state_verified") or (res.get("success") and res.get("verified")))
        if verified:
            return True, res.get("message") or "Moved to the previous video."
        return False, res.get("message") or "I couldn't confirm that action worked."

    def social_action(
        self,
        platform: str,
        action: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: float = 12.0,
    ) -> Dict[str, Any]:
        """Execute a state-aware, verified social media DOM action via the extension."""
        if (platform or "").lower() == "facebook":
            print(f"[FACEBOOK][EXTENSION] Sending social_action={action!r} connected={self.is_connected()}")
        res = self.send_command_sync(
            "social_action",
            {
                "platform": platform,
                "action": action,
                "payload": payload or {},
            },
            timeout=timeout,
        )
        if (platform or "").lower() == "facebook":
            print(f"[FACEBOOK][EXTENSION] Response action={action!r} success={res.get('success')} verified={res.get('state_verified')}")
        return res

    def navigate_history(self, platform: str, direction: str = "back") -> Dict[str, Any]:
        """Navigate browser tab history back or forward."""
        return self.send_command_sync(
            "navigate_history",
            {"platform": platform, "direction": direction},
            timeout=6.0,
        )

    def extract_live_search_results(self, query: str, engine: str = "google", timeout: float = 6.0) -> Dict[str, Any]:
        """Extract top 5 organic search results directly from the active search tab in Chrome."""
        res = self.send_command_sync("extract_search_results", {"query": query, "engine": engine}, timeout=timeout)
        if res.get("success"):
            return res
        return {"success": False, "results": [], "error": res.get("error") or EXTENSION_UNAVAILABLE_MESSAGE}

    # -----------------------------------------------------------------------
    # LIVE HEADLINES & ARTICLE READING
    # -----------------------------------------------------------------------

    def extract_live_headlines(self) -> Dict[str, Any]:
        """Extract top 4 headlines from active news tab via the extension."""
        res = self.send_command_sync("extract_headlines")
        if res.get("success"):
            return res
        return {"success": False, "headlines": [], "error": res.get("error") or EXTENSION_UNAVAILABLE_MESSAGE}

    def extract_live_page_content(self) -> Dict[str, Any]:
        """Extract clean readable page content from active tab via the extension."""
        res = self.send_command_sync("extract_page_content")
        if res.get("success"):
            return res
        return {"success": False, "text": "", "error": res.get("error") or EXTENSION_UNAVAILABLE_MESSAGE}


# Global singleton instance
BRIDGE = ExtensionBridgeManager()
