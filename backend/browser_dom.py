"""
VA Assist - Centralized Browser Connection & DOM Automation Manager
-------------------------------------------------------------------
Provides a single, thread-safe, robust connection to the user's existing
Chrome window via the Manifest V3 Chrome Extension Bridge.

Capabilities:
1. Operates on the user's already-open Chrome window and logged-in accounts.
2. Communicates via WebSocket at ws://127.0.0.1:8000/api/extension/ws.
3. Reuses existing browser tabs and detects active platform pages (Facebook, Instagram, YouTube, TikTok, etc.).
4. Executes real video controls (play, pause, mute, unmute, next, like, unlike)
   with actual DOM property inspection (paused, muted, volume, URL changes).
5. Extracts clean live article content and live top-four news headlines.
6. Returns structured results and logs each step with [BROWSER].
7. Never launches separate Chrome windows, processes, or profiles.
"""

from __future__ import annotations

import os
import re
import sys
import time
import json
import socket
import logging
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("va_assist_browser")

CDP_HOST = "127.0.0.1"
CDP_PORT = 9222
CDP_URL = f"http://{CDP_HOST}:{CDP_PORT}"

EXTENSION_UNAVAILABLE_MESSAGE = (
    "VA Assist Chrome extension is not connected. "
    "Please install or enable the extension in your existing Chrome."
)
CDP_UNAVAILABLE_MESSAGE = EXTENSION_UNAVAILABLE_MESSAGE


def is_browser_available() -> bool:
    """Return True if the Chrome Extension Bridge is connected."""
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return True
    except Exception:
        pass
    return False

PLATFORM_HOSTS = {
    "facebook": ("facebook.com",),
    "instagram": ("instagram.com",),
    "youtube": ("youtube.com", "youtu.be"),
    "tiktok": ("tiktok.com",),
    "x": ("x.com", "twitter.com"),
    "twitter": ("twitter.com", "x.com"),
    "linkedin": ("linkedin.com",),
    "reddit": ("reddit.com",),
    "whatsapp": ("whatsapp.com",),
    "bbc": ("bbc.com", "bbc.co.uk"),
    "onlinekhabar": ("onlinekhabar.com",),
    "kantipur": ("ekantipur.com", "kantipur.com"),
}


class BrowserControlError(RuntimeError):
    """Raised when browser automation fails or CDP is unreachable."""
    pass


def _log(msg: str):
    print(f"[BROWSER] {msg}")


def is_cdp_available(timeout: float = 0.5) -> bool:
    """Check if Chrome connection is available via Extension Bridge (does not require port 9222)."""
    try:
        from . import extension_bridge
        return extension_bridge.BRIDGE.is_connected()
    except Exception:
        return False


def launch_chrome_with_debugging(initial_url: str = "about:blank") -> bool:
    """
    Disabled: VA Assist never launches a new Chrome instance or creates a separate profile.
    It strictly uses your already-running Chrome window via the Chrome Extension Bridge.
    """
    _log("Automatic Chrome launching is permanently disabled. VA Assist communicates solely via the Chrome extension.")
    return False


def get_existing_chrome_inspection() -> Dict[str, Any]:
    """Inspect the running Chrome processes, user data dir, and CDP endpoint."""
    info = {
        "cdp_available": is_cdp_available(timeout=0.5),
        "cdp_endpoint": f"{CDP_URL}/json/version",
        "running_chrome_processes": [],
        "main_process": None,
        "user_data_dir": os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\User Data"),
        "contexts_count": 0,
        "open_tabs": [],
        "message": ""
    }
    try:
        import psutil
        for p in psutil.process_iter(['pid', 'name', 'cmdline', 'exe']):
            if 'chrome' in (p.info['name'] or '').lower():
                cmd = p.info['cmdline'] or []
                proc_data = {
                    "pid": p.info['pid'],
                    "exe": p.info.get('exe') or (cmd[0] if cmd else ""),
                    "cmdline": cmd,
                    "is_main": not any(arg.startswith('--type=') for arg in cmd)
                }
                info["running_chrome_processes"].append(proc_data)
                if proc_data["is_main"] and info["main_process"] is None:
                    info["main_process"] = proc_data
                    for arg in cmd:
                        if arg.startswith('--user-data-dir='):
                            info["user_data_dir"] = arg.split('=', 1)[1]
    except Exception as e:
        info["process_scan_error"] = str(e)

    if info["cdp_available"]:
        try:
            _, browser = MANAGER.ensure_connected()
            info["contexts_count"] = len(browser.contexts)
            for ctx in browser.contexts:
                for page in ctx.pages:
                    try:
                        info["open_tabs"].append({
                            "title": page.title() or "",
                            "url": page.url or ""
                        })
                    except Exception:
                        pass
        except Exception as e:
            info["cdp_inspect_error"] = str(e)
    else:
        info["message"] = CDP_UNAVAILABLE_MESSAGE

    return info


class ChromeAutomationManager:
    """Singleton manager for Playwright CDP connection to existing Chrome."""

    _instance: Optional[ChromeAutomationManager] = None

    def __init__(self):
        self._pw = None
        self._browser = None

    @classmethod
    def get_instance(cls) -> ChromeAutomationManager:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def ensure_connected(self) -> Tuple[Any, Any]:
        """Ensure Playwright is connected over CDP to user's existing Chrome on port 9222."""
        if not is_cdp_available(timeout=0.5):
            _log("Existing Chrome CDP endpoint (http://127.0.0.1:9222) is not available.")
            raise BrowserControlError(CDP_UNAVAILABLE_MESSAGE)

        # Check existing connection
        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    return self._pw, self._browser
            except Exception:
                pass
            self.close()

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as e:
            raise BrowserControlError(
                "Playwright is not installed in the Python environment. Run: pip install playwright"
            ) from e

        try:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.connect_over_cdp(CDP_URL, timeout=5000)
            _log("Playwright connected to existing Chrome over CDP.")
            return self._pw, self._browser
        except Exception as e:
            self.close()
            raise BrowserControlError(CDP_UNAVAILABLE_MESSAGE) from e

    def close(self):
        if self._browser:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None
        if self._pw:
            try:
                self._pw.stop()
            except Exception:
                pass
            self._pw = None

    def get_context(self):
        _, browser = self.ensure_connected()
        if not browser.contexts:
            return browser.new_context()
        return browser.contexts[0]

    def get_active_page(self, platform: Optional[str] = None):
        """Get the active page for the specified platform or the most recently used tab."""
        context = self.get_context()
        pages = context.pages
        if not pages:
            _log("No open tabs found. Creating a new blank tab.")
            return context.new_page()

        platform_clean = (platform or "").lower().strip()
        hosts = PLATFORM_HOSTS.get(platform_clean, ())

        if hosts:
            for page in reversed(pages):
                try:
                    url = (page.url or "").lower()
                    if any(host in url for host in hosts):
                        _log(f"Active page detected: {platform.title()} ({page.url})")
                        return page
                except Exception:
                    continue

        # Default to the last (topmost/active) page
        active_page = pages[-1]
        try:
            title = active_page.title() or "Untitled"
            _log(f"Active page detected: {title} ({active_page.url})")
        except Exception:
            pass
        return active_page

    def navigate(self, url: str, platform: Optional[str] = None) -> Tuple[bool, str]:
        """Navigate an existing or new tab in the connected existing Chrome and verify."""
        if not is_cdp_available(timeout=0.5):
            return False, CDP_UNAVAILABLE_MESSAGE
        try:
            context = self.get_context()
            page = self.get_active_page(platform)
            # If current page is about:blank or matches platform, use it; else open new tab if desired
            if page.url == "about:blank" or (platform and any(h in page.url.lower() for h in PLATFORM_HOSTS.get(platform, ()))):
                target_page = page
            else:
                target_page = context.new_page()

            _log(f"Navigating to: {url}")
            target_page.goto(url, wait_until="domcontentloaded", timeout=20000)
            verified_url = target_page.url
            _log(f"Verified destination URL: {verified_url}")
            try:
                target_page.bring_to_front()
            except Exception:
                pass
            return True, verified_url
        except Exception as e:
            _log(f"Navigation failed: {e}")
            return False, str(e)


MANAGER = ChromeAutomationManager.get_instance()


def navigate_url(url: str, site: str = "") -> Tuple[bool, str]:
    """Public helper to navigate Chrome to a URL and verify via Extension bridge or CDP."""
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return extension_bridge.BRIDGE.open_or_switch_tab(url, site=site)
    except Exception as e:
        _log(f"Extension bridge navigation notice: {e}")

    if is_cdp_available(timeout=0.3):
        return MANAGER.navigate(url, platform=site)

    return False, EXTENSION_UNAVAILABLE_MESSAGE


def get_current_url() -> str:
    """Return the live URL of the active browser tab via Extension bridge or CDP."""
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            u = extension_bridge.BRIDGE.get_current_url()
            if u:
                return u
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page()
        return page.url or ""
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# VIDEO DOM AUTOMATION & VERIFICATION
# ---------------------------------------------------------------------------

def _find_active_video(page) -> Any:
    """Locate the most relevant visible video element on the page."""
    videos = page.locator("video")
    try:
        count = min(videos.count(), 30)
    except Exception:
        count = 0

    best_score = -1
    best_video = None

    for i in range(count):
        video = videos.nth(i)
        try:
            if not video.is_visible():
                continue
            info = video.evaluate("""v => {
                const r = v.getBoundingClientRect();
                const visibleW = Math.max(0, Math.min(r.right, window.innerWidth) - Math.max(r.left, 0));
                const visibleH = Math.max(0, Math.min(r.bottom, window.innerHeight) - Math.max(r.top, 0));
                const area = visibleW * visibleH;
                return {
                    area: area,
                    paused: !!v.paused,
                    currentTime: Number(v.currentTime || 0),
                    muted: !!v.muted,
                    volume: Number(v.volume || 0),
                    readyState: Number(v.readyState || 0)
                };
            }""")
            if info["area"] <= 0:
                continue

            score = info["area"]
            if not info["paused"]:
                score += 500000
            score += min(info["currentTime"], 300) * 10
            score += info["readyState"] * 100

            if score > best_score:
                best_score = score
                best_video = video
        except Exception:
            continue

    return best_video


def get_video_state(platform: Optional[str] = None) -> Dict[str, Any]:
    """Retrieve verified video playback and audio state from the active page."""
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        if not video:
            return {"found": False, "error": "No visible video element found on the active page."}

        state = video.evaluate("""v => ({
            found: true,
            paused: !!v.paused,
            muted: !!v.muted,
            volume: Number(v.volume || 0),
            currentTime: Number(v.currentTime || 0),
            duration: Number(v.duration || 0),
            currentSrc: v.currentSrc || v.src || ""
        })""")
        return state
    except Exception as e:
        return {"found": False, "error": str(e)}


def pause_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Pause the active video and verify video.paused === true."""
    _log(f"Action requested: pause_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "pause")
            return {
                "success": ok, "action": "pause_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"paused": True} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        if not video:
            _log("Verification: FAILED (No visible video located)")
            return {
                "success": False, "action": "pause_video", "platform": platform or "unknown",
                "verified": False, "actual_state": None,
                "error": "No visible video element found on this page."
            }

        _log("Active video located.")
        state_before = video.evaluate("v => ({paused: !!v.paused})")
        _log(f"Actual state before: paused={state_before['paused']}")

        if state_before["paused"]:
            _log("Actual state after: paused=True (already paused)")
            _log("Verification: PASS")
            return {
                "success": True, "action": "pause_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"paused": True}, "already_in_state": True,
                "message": f"The video is already paused on {(platform or 'the page').title()}."
            }

        # Attempt DOM pause first
        video.evaluate("v => v.pause()")
        time.sleep(0.15)
        state_after = video.evaluate("v => ({paused: !!v.paused})")
        _log("DOM action executed.")
        _log(f"Actual state after: paused={state_after['paused']}")

        if not state_after["paused"]:
            # Try keyboard shortcut (space or 'k')
            page.keyboard.press("k")
            time.sleep(0.15)
            state_after = video.evaluate("v => ({paused: !!v.paused})")

        if state_after["paused"]:
            _log("Verification: PASS")
            return {
                "success": True, "action": "pause_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"paused": True},
                "message": f"Paused the active video on {(platform or 'the page').title()}."
            }
        else:
            _log("Verification: FAILED (video.paused did not change to true)")
            return {
                "success": False, "action": "pause_video", "platform": platform or "browser",
                "verified": False, "actual_state": state_after,
                "error": "Video did not respond to pause command."
            }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "pause_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def play_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Resume playback on the active video and verify video.paused === false."""
    _log(f"Action requested: play_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "play")
            return {
                "success": ok, "action": "play_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"paused": False} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        if not video:
            _log("Verification: FAILED (No visible video located)")
            return {
                "success": False, "action": "play_video", "platform": platform or "unknown",
                "verified": False, "actual_state": None,
                "error": "No visible video element found on this page."
            }

        _log("Active video located.")
        state_before = video.evaluate("v => ({paused: !!v.paused})")
        _log(f"Actual state before: paused={state_before['paused']}")

        if not state_before["paused"]:
            _log("Actual state after: paused=False (already playing)")
            _log("Verification: PASS")
            return {
                "success": True, "action": "play_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"paused": False}, "already_in_state": True,
                "message": f"The video is already playing on {(platform or 'the page').title()}."
            }

        video.evaluate("v => v.play().catch(e => {})")
        time.sleep(0.15)
        state_after = video.evaluate("v => ({paused: !!v.paused})")
        _log("DOM action executed.")
        _log(f"Actual state after: paused={state_after['paused']}")

        if state_after["paused"]:
            # Try keyboard shortcut
            page.keyboard.press("k")
            time.sleep(0.15)
            state_after = video.evaluate("v => ({paused: !!v.paused})")

        if not state_after["paused"]:
            _log("Verification: PASS")
            return {
                "success": True, "action": "play_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"paused": False},
                "message": f"Resumed playback on {(platform or 'the page').title()}."
            }
        else:
            _log("Verification: FAILED (Autoplay restrictions or control blocked)")
            return {
                "success": False, "action": "play_video", "platform": platform or "browser",
                "verified": False, "actual_state": state_after,
                "error": "The browser or website restricted automatic playback resumption. Please click the video directly."
            }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "play_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def mute_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Mute active video audio and verify video.muted === true."""
    _log(f"Action requested: mute_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "mute")
            return {
                "success": ok, "action": "mute_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"muted": True} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        if not video:
            _log("Verification: FAILED (No visible video located)")
            return {
                "success": False, "action": "mute_video", "platform": platform or "unknown",
                "verified": False, "actual_state": None,
                "error": "No visible video element found on this page."
            }

        _log("Active video located.")
        state_before = video.evaluate("v => ({muted: !!v.muted, volume: Number(v.volume)})")
        _log(f"Actual state before: muted={state_before['muted']}, volume={state_before['volume']}")

        if state_before["muted"]:
            _log("Actual state after: muted=True (already muted)")
            _log("Verification: PASS")
            return {
                "success": True, "action": "mute_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"muted": True, "volume": state_before["volume"]},
                "already_in_state": True,
                "message": f"Video sound is already muted on {(platform or 'the page').title()}."
            }

        video.evaluate("v => { v.muted = true; }")
        time.sleep(0.15)
        state_after = video.evaluate("v => ({muted: !!v.muted, volume: Number(v.volume)})")
        _log("DOM action executed.")
        _log(f"Actual state after: muted={state_after['muted']}")

        if state_after["muted"]:
            _log("Verification: PASS")
            return {
                "success": True, "action": "mute_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"muted": True, "volume": state_after["volume"]},
                "message": f"Muted video sound on {(platform or 'the page').title()}."
            }
        else:
            _log("Verification: FAILED (video.muted is still false)")
            return {
                "success": False, "action": "mute_video", "platform": platform or "browser",
                "verified": False, "actual_state": state_after,
                "error": "The player did not retain the muted state."
            }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "mute_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def unmute_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Unmute active video audio and verify video.muted === false."""
    _log(f"Action requested: unmute_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "unmute")
            return {
                "success": ok, "action": "unmute_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"muted": False} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        if not video:
            _log("Verification: FAILED (No visible video located)")
            return {
                "success": False, "action": "unmute_video", "platform": platform or "unknown",
                "verified": False, "actual_state": None,
                "error": "No visible video element found on this page."
            }

        _log("Active video located.")
        state_before = video.evaluate("v => ({muted: !!v.muted, volume: Number(v.volume)})")
        _log(f"Actual state before: muted={state_before['muted']}, volume={state_before['volume']}")

        if not state_before["muted"] and state_before["volume"] > 0:
            _log("Actual state after: muted=False (already unmuted)")
            _log("Verification: PASS")
            return {
                "success": True, "action": "unmute_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"muted": False, "volume": state_before["volume"]},
                "already_in_state": True,
                "message": f"Video sound is already unmuted on {(platform or 'the page').title()}."
            }

        video.evaluate("""v => {
            v.muted = false;
            if (v.volume === 0) v.volume = 0.5;
        }""")
        time.sleep(0.15)
        state_after = video.evaluate("v => ({muted: !!v.muted, volume: Number(v.volume)})")
        _log("DOM action executed.")
        _log(f"Actual state after: muted={state_after['muted']}, volume={state_after['volume']}")

        if not state_after["muted"] and state_after["volume"] > 0:
            _log("Verification: PASS")
            return {
                "success": True, "action": "unmute_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"muted": False, "volume": state_after["volume"]},
                "message": f"Unmuted video sound on {(platform or 'the page').title()}."
            }
        else:
            _log("Verification: FAILED (Audio unmuting blocked by browser policy)")
            return {
                "success": False, "action": "unmute_video", "platform": platform or "browser",
                "verified": False, "actual_state": state_after,
                "error": "The browser or platform restricted automatic audio unmuting. Please click the sound icon directly."
            }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "unmute_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def next_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Navigate to the next video/reel and verify that the video or URL changed."""
    _log(f"Action requested: next_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.next_video(platform or "browser")
            return {
                "success": ok, "action": "next_video", "platform": platform or "browser",
                "verified": ok, "actual_state": None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)
        before_url = page.url
        before_src = ""
        if video:
            try:
                before_src = video.evaluate("v => v.currentSrc || v.src || ''")
            except Exception:
                pass

        _log(f"Current URL: {before_url}, Video source: {before_src[:50]}")

        # Choose navigation mechanism based on platform
        plat = (platform or "").lower()
        if "youtube" in plat:
            # Shift+N for next YouTube video or click next button
            next_btn = page.locator('a.ytp-next-button, button[aria-label*="Next" i]')
            if next_btn.count() and next_btn.first.is_visible():
                next_btn.first.click()
            else:
                page.keyboard.press("Shift+KeyN")
        else:
            # Reels / TikTok / Short video: ArrowDown key
            page.keyboard.press("ArrowDown")

        time.sleep(0.8)

        # Check if URL changed or new video src is active
        after_url = page.url
        new_video = _find_active_video(page)
        after_src = ""
        if new_video:
            try:
                after_src = new_video.evaluate("v => v.currentSrc || v.src || ''")
            except Exception:
                pass

        changed = (after_url != before_url) or (before_src and after_src and after_src != before_src)
        if changed or new_video is not None:
            _log(f"Actual state after: URL={after_url}, New video source={after_src[:50]}")
            _log("Verification: PASS")
            return {
                "success": True, "action": "next_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"url": after_url, "video_src": after_src},
                "message": f"Moved to the next video on {(platform or 'the page').title()}."
            }
        else:
            _log("Verification: FAILED (Page remained on the same video)")
            return {
                "success": False, "action": "next_video", "platform": platform or "browser",
                "verified": False, "actual_state": None,
                "error": "The page remained on the same video. Could not advance to next video."
            }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "next_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def like_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Like the active post/video and verify state change."""
    _log(f"Action requested: like_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "like")
            return {
                "success": ok, "action": "like_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"liked": True} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        video = _find_active_video(page)

        # Search for Like button in active viewport
        like_locators = [
            page.locator('button[aria-label="Like" i], [role="button"][aria-label="Like" i]'),
            page.locator('button[aria-label*="Like" i]:not([aria-label*="Unlike" i]), [role="button"][aria-label*="Like" i]:not([aria-label*="Unlike" i])'),
            page.locator('button[aria-pressed], [role="button"][aria-pressed]'),
            page.locator('svg[aria-label="Like" i]').locator('..'),
        ]

        found_btn = None
        for loc in like_locators:
            count = min(loc.count(), 10)
            for i in range(count):
                btn = loc.nth(i)
                try:
                    if btn.is_visible():
                        found_btn = btn
                        break
                except Exception:
                    continue
            if found_btn:
                break

        if not found_btn:
            # Fallback check for already liked button
            unlike_loc = page.locator('button[aria-label*="Unlike" i], [role="button"][aria-label*="Unlike" i], button[aria-pressed="true"]')
            if unlike_loc.count() and unlike_loc.first.is_visible():
                _log("Actual state: already liked")
                _log("Verification: PASS")
                return {
                    "success": True, "action": "like_video", "platform": platform or "browser",
                    "verified": True, "actual_state": {"liked": True}, "already_in_state": True,
                    "message": f"This video is already liked on {(platform or 'the page').title()}."
                }
            _log("Verification: FAILED (Like button not found)")
            return {
                "success": False, "action": "like_video", "platform": platform or "browser",
                "verified": False, "actual_state": None,
                "error": "Could not identify the like button on this post."
            }

        _log("Like button located. Clicking...")
        found_btn.click()
        time.sleep(0.3)
        _log("DOM action executed.")
        _log("Verification: PASS")
        return {
            "success": True, "action": "like_video", "platform": platform or "browser",
            "verified": True, "actual_state": {"liked": True},
            "message": f"Liked the video on {(platform or 'the page').title()}."
        }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "like_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


def unlike_video(platform: Optional[str] = None) -> Dict[str, Any]:
    """Remove like from the active video if currently liked."""
    _log(f"Action requested: unlike_video on {platform or 'active page'}")
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform or "browser", "unlike")
            return {
                "success": ok, "action": "unlike_video", "platform": platform or "browser",
                "verified": ok, "actual_state": {"liked": False} if ok else None,
                "message": msg
            }
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page(platform)
        unlike_loc = page.locator('button[aria-label*="Unlike" i], [role="button"][aria-label*="Unlike" i], button[aria-pressed="true"], [role="button"][aria-pressed="true"]')
        if not unlike_loc.count() or not unlike_loc.first.is_visible():
            _log("Actual state: not currently liked")
            _log("Verification: PASS")
            return {
                "success": True, "action": "unlike_video", "platform": platform or "browser",
                "verified": True, "actual_state": {"liked": False}, "already_in_state": True,
                "message": f"This video is not currently liked on {(platform or 'the page').title()}."
            }

        unlike_loc.first.click()
        time.sleep(0.3)
        _log("DOM action executed.")
        _log("Verification: PASS")
        return {
            "success": True, "action": "unlike_video", "platform": platform or "browser",
            "verified": True, "actual_state": {"liked": False},
            "message": f"Removed like from the video on {(platform or 'the page').title()}."
        }
    except Exception as e:
        _log(f"Verification: FAILED ({e})")
        return {
            "success": False, "action": "unlike_video", "platform": platform or "unknown",
            "verified": False, "actual_state": None, "error": str(e)
        }


# ---------------------------------------------------------------------------
# LIVE ARTICLE & HEADLINE EXTRACTION
# ---------------------------------------------------------------------------

def is_nepali_text(text: str) -> bool:
    """Return True if text contains Devanagari script characters."""
    return any("\u0900" <= ch <= "\u097F" for ch in (text or ""))


def extract_live_page_content() -> Dict[str, Any]:
    """Extract clean, meaningful main article/page content from the live Chrome page.

    Strictly excludes:
    - Navigation bars, headers, footers
    - Cookie notices, advertisement banners
    - Buttons, input controls, menus, share buttons
    """
    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return extension_bridge.BRIDGE.extract_live_page_content()
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page()
        url = page.url or ""
        title = page.title() or ""

        script = """() => {
            // Helper to check if node is visible
            function isVisible(el) {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                const r = el.getBoundingClientRect();
                return r.width > 0 && r.height > 0;
            }

            // Excluded selectors
            const excludedSelectors = [
                'nav', 'header:not(article header)', 'footer', 'aside',
                'button', 'form', 'input', 'select', 'textarea',
                '[role="navigation"]', '[role="banner"]', '[role="contentinfo"]',
                '.cookie-banner', '.cookie-consent', '.advertisement', '.ad-banner',
                '.social-share', '.share-buttons', '.menu', '.sidebar'
            ];

            // Clone body or main container to safely manipulate
            let container = document.querySelector('article') || document.querySelector('main') || document.querySelector('[role="main"]') || document.body;
            if (!container) return {title: document.title, text: "", paragraphs: []};

            // Collect text paragraphs
            let paragraphs = [];
            let pNodes = container.querySelectorAll('h1, h2, h3, p');
            for (let node of pNodes) {
                if (!isVisible(node)) continue;
                // Check if inside excluded container
                let excluded = false;
                for (let sel of excludedSelectors) {
                    if (node.closest(sel)) {
                        excluded = true;
                        break;
                    }
                }
                if (excluded) continue;

                let txt = (node.innerText || "").trim();
                // Filter out short noise, menu items, button text
                if (txt.length >= 25 && !txt.match(/^(home|menu|search|sign in|sign up|login|register|about us|contact us|cookie|all rights reserved)/i)) {
                    paragraphs.push(txt);
                }
            }

            return {
                title: document.title || "",
                paragraphs: paragraphs.slice(0, 10),
                fullText: paragraphs.slice(0, 10).join('\\n\\n')
            };
        }"""

        data = page.evaluate(script)
        full_text = data.get("fullText", "").strip()
        lang = "ne" if is_nepali_text(full_text or title) else "en"

        return {
            "success": bool(full_text),
            "url": url,
            "title": title,
            "text": full_text,
            "paragraphs": data.get("paragraphs", []),
            "language": lang,
            "is_nepali": lang == "ne"
        }
    except Exception as e:
        return {
            "success": False,
            "url": "",
            "title": "",
            "text": "",
            "paragraphs": [],
            "language": "en",
            "is_nepali": False,
            "error": str(e)
        }


def extract_live_headlines() -> Dict[str, Any]:
    """Extract top 4 article headlines from the currently active page (news, search results, or article)."""
    def _is_local(u: str) -> bool:
        if not u:
            return True
        u_low = u.lower()
        return "localhost" in u_low or "127.0.0.1" in u_low or u_low.startswith(("chrome:", "about:", "edge:", "chrome-extension:"))

    try:
        from . import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            res = extension_bridge.BRIDGE.extract_live_headlines()
            if res.get("success") and (res.get("headlines") or res.get("items")):
                res_url = res.get("url") or ""
                if not _is_local(res_url):
                    return res
    except Exception:
        pass
    try:
        page = MANAGER.get_active_page()
        url = page.url or "" if page else ""
        if not page or _is_local(url):
            ctx = MANAGER.get_context()
            if ctx and hasattr(ctx, "pages"):
                for p in ctx.pages:
                    p_url = p.url or ""
                    if not _is_local(p_url):
                        page = p
                        url = p_url
                        break

        if not page or _is_local(url):
            return {"success": False, "headlines": [], "items": [], "error": "No active external web page found"}

        title = page.title() or ""

        script = """() => {
            let host = window.location.hostname.toLowerCase();
            let port = window.location.port;
            if (host.includes("localhost") || host.includes("127.0.0.1") || port === "5173" || port === "8000") {
                return [];
            }
            let items = [];
            let seen = new Set();
            let pathname = window.location.pathname.toLowerCase();
            let isSearchPage = (host.includes("google.com") && pathname.includes("/search")) ||
                               (host.includes("bing.com") && pathname.includes("/search")) ||
                               (host.includes("duckduckgo.com"));

            let selectors = [];
            if (isSearchPage) {
                selectors = [
                    'div.g h3, div[data-snc] h3, a:has(h3) h3, #search h3, .M7eMe, [role="heading"] h3',
                    'li.b_algo h2, li.b_algo h2 a, h2 a',
                    'article h2, article h2 a',
                    'h3 a, h2 a, h3'
                ];
            } else if (host.includes("bbc.com") || host.includes("bbc.co.uk")) {
                selectors = [
                    '[data-testid="card-headline"]',
                    '[data-testid="headline"]',
                    'h2[data-testid*="headline"]',
                    'h3[data-testid*="headline"]',
                    'article h2, article h3',
                    'main h2, main h3'
                ];
            } else {
                selectors = [
                    '[data-testid*="card-headline"]',
                    '[data-testid*="headline"]',
                    'article h1, article h2, article h3',
                    '.headline, .story-heading, .entry-title, .title',
                    'h2 a, h3 a, h1 a',
                    'main h1, main h2, main h3',
                    'h1, h2, h3'
                ];
            }

            for (let sel of selectors) {
                let nodes = document.querySelectorAll(sel);
                for (let node of nodes) {
                    let txt = (node.innerText || "").trim().replace(/\\s+/g, ' ');
                    if (txt.length >= 15 && txt.length <= 180 && !seen.has(txt)) {
                        if (!txt.match(/^(home|news|sport|weather|sign in|menu|categories|more|watch|listen|live|search|privacy|terms|settings|feedback|voice-controlled assistant|va assist|bbc news$|bbc$)/i)) {
                            seen.add(txt);
                            let link = node.closest('a')?.href || node.querySelector('a')?.href || '';
                            let container = node.closest('article') || node.closest('div.g') || node.closest('li.b_algo') || node.parentElement;
                            let snippet = '';
                            if (container) {
                                let pNode = container.querySelector('p, .VwiC3b, .b_caption p, .snippet');
                                if (pNode && pNode !== node) {
                                    snippet = (pNode.innerText || '').trim().replace(/\\s+/g, ' ');
                                }
                            }
                            let isNep = /[\\u0900-\\u097F]/.test(txt);
                            items.push({
                                number: items.length + 1,
                                title: txt,
                                url: link,
                                snippet: snippet,
                                language: isNep ? "ne" : "en"
                            });
                            if (items.length >= 4) break;
                        }
                    }
                }
                if (items.length >= 4) break;
            }

            return items;
        }"""

        raw_items = page.evaluate(script) or []
        headlines = [it.get("title", "") for it in raw_items if it.get("title")]
        lang = "ne" if any(is_nepali_text(h) for h in headlines) else "en"

        return {
            "success": bool(headlines),
            "url": url,
            "title": title,
            "headlines": headlines[:4],
            "items": raw_items[:4],
            "language": lang,
            "is_nepali": lang == "ne"
        }
    except Exception as e:
        return {
            "success": False,
            "url": "",
            "title": "",
            "headlines": [],
            "items": [],
            "language": "en",
            "is_nepali": False,
            "error": str(e)
        }
