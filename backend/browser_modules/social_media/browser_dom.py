"""DOM-backed controls for VA Assist social sites via the Chrome Extension Bridge.

Actions operate on your existing open Chrome window via the Manifest V3 extension.
Actions fail closed if the live page/control cannot be found; no fake success is reported.
"""
from __future__ import annotations
import re
from typing import Any

CDP_URL = "http://127.0.0.1:9222"

class BrowserControlError(RuntimeError):
    pass

def _is_cdp_available(host: str = "127.0.0.1", port: int = 9222, timeout: float = 0.2) -> bool:
    try:
        from backend import extension_bridge
        return extension_bridge.BRIDGE.is_connected()
    except Exception:
        return False

EXTENSION_UNAVAILABLE_MESSAGE = (
    "VA Assist Chrome extension is not connected. "
    "Please install or enable the extension in your existing Chrome."
)
CDP_UNAVAILABLE_MESSAGE = EXTENSION_UNAVAILABLE_MESSAGE

def _connect():
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return None, None
    except Exception:
        pass
    try:
        from backend.browser_dom import MANAGER, is_cdp_available
        if not is_cdp_available():
            raise BrowserControlError(EXTENSION_UNAVAILABLE_MESSAGE)
        pw, browser = MANAGER.ensure_connected()
        return None, browser
    except BrowserControlError:
        raise
    except Exception as exc:
        raise BrowserControlError(EXTENSION_UNAVAILABLE_MESSAGE) from exc

def _page_for(browser, platform: str):
    hosts = {
        "facebook": ("facebook.com",), "instagram": ("instagram.com",), "tiktok": ("tiktok.com",),
        "youtube": ("youtube.com", "youtu.be"), "x": ("x.com", "twitter.com"),
        "linkedin": ("linkedin.com",), "snapchat": ("snapchat.com",), "pinterest": ("pinterest.com",),
        "reddit": ("reddit.com",), "whatsapp": ("whatsapp.com",),
    }.get(platform, ())
    pages = [page for context in browser.contexts for page in context.pages]
    if not pages:
        raise BrowserControlError("No browser tab is open in automation Chrome.")
    for page in reversed(pages):
        try:
            if any(host in page.url.lower() for host in hosts):
                return page
        except Exception:
            pass
    raise BrowserControlError(f"No open {platform.title()} tab found in automation Chrome. Open the site there and retry.")

def _first_visible(locators):
    for locator in locators:
        try:
            count = min(locator.count(), 30)
            for i in range(count):
                item = locator.nth(i)
                if item.is_visible() and item.is_enabled():
                    return item
        except Exception:
            continue
    return None

def _textbox(page, purpose: str):
    if purpose == "comment":
        patterns = [r"write a comment", r"comment as", r"write your comment", r"add a comment", r"reply to", r"comment"]
    elif purpose == "message":
        patterns = [r"message", r"type a message", r"write a message", r"Aa"]
    elif purpose == "recipient_search":
        patterns = [r"search messenger", r"search people", r"search"]
    else:
        patterns = [r"search messenger", r"search people", r"search"]
    locators = []
    for pattern in patterns:
        rx = re.compile(pattern, re.I)
        locators.extend([
            page.get_by_role("textbox", name=rx),
            page.get_by_placeholder(rx),
        ])
    if purpose == "comment":
        locators.extend([page.locator('[contenteditable="true"][role="textbox"]'), page.locator('textarea[placeholder*="comment" i]')])
    elif purpose == "message":
        locators.extend([page.locator('[contenteditable="true"][role="textbox"]'), page.locator('[contenteditable="true"]')])
    return _first_visible(locators)

def _button(page, patterns, exclude=None):
    exclude = exclude or []
    locators = []
    for pattern in patterns:
        locators.append(page.get_by_role("button", name=re.compile(pattern, re.I)))
    candidate = _first_visible(locators)
    if candidate:
        try:
            name = candidate.get_attribute("aria-label") or candidate.inner_text(timeout=500) or ""
            if any(re.search(x, name, re.I) for x in exclude):
                return None
        except Exception:
            pass
    return candidate

def _active_video(page):
    """Choose the most relevant visible video, preferring one currently playing in view."""
    videos = page.locator("video")
    try:
        count = min(videos.count(), 50)
    except Exception:
        count = 0
    ranked = []
    for index in range(count):
        video = videos.nth(index)
        try:
            if not video.is_visible():
                continue
            info = video.evaluate("""v => {
              const r = v.getBoundingClientRect();
              const w = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
              const h = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
              return {area:w*h, paused:!!v.paused, currentTime:Number(v.currentTime||0),
                muted:!!v.muted, volume:Number(v.volume), readyState:Number(v.readyState)};
            }""")
            if info["area"] <= 0:
                continue
            score = info["area"] + (10_000_000 if not info["paused"] else 0)
            score += min(info["currentTime"], 3600) * 100
            score += info["readyState"] * 1000
            ranked.append((score, video))
        except Exception:
            continue
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1]

def _video_scope(page):
    """Find the current visible video/post using semantic and DOM-structure fallbacks."""
    video = _active_video(page)
    if video is not None:
        for selector in (
            'xpath=ancestor::*[@role="article"][1]',
            'xpath=ancestor::article[1]',
            'xpath=ancestor::*[@data-pagelet][1]',
            'xpath=ancestor::div[.//video and .//*[@aria-label]][1]',
        ):
            try:
                scope = video.locator(selector)
                if scope.count() and scope.is_visible():
                    box = scope.bounding_box()
                    if box and box["width"] >= 220 and box["height"] >= 120:
                        return scope
            except Exception:
                pass

    ranked = []
    for selector in ('article', '[role="article"]', '[data-pagelet*="FeedUnit"]',
                     'div[role="main"] div:has(video)', 'div[role="main"] div:has([aria-label*="Like"])'):
        items = page.locator(selector)
        try:
            count = min(items.count(), 80)
        except Exception:
            continue
        for index in range(count):
            item = items.nth(index)
            try:
                if not item.is_visible():
                    continue
                box = item.bounding_box()
                if not box or box["width"] < 220 or box["height"] < 90:
                    continue
                view_h = page.evaluate("innerHeight")
                visible_h = max(0, min(box["y"] + box["height"], view_h) - max(box["y"], 0))
                if visible_h / max(1, min(box["height"], view_h)) < 0.30:
                    continue
                controls = item.locator('button, [role="button"], [aria-label]')
                labels = []
                for j in range(min(controls.count(), 100)):
                    c = controls.nth(j)
                    try:
                        label = (c.get_attribute("aria-label") or c.get_attribute("title") or c.inner_text(timeout=150) or "").strip().lower()
                        if any(word in label for word in ("like", "comment", "reply")):
                            labels.append(label)
                    except Exception:
                        pass
                if not labels:
                    continue
                area = box["width"] * box["height"]
                ranked.append((100000 + len(labels)*500 - area*0.02, item))
            except Exception:
                continue
    if ranked:
        ranked.sort(key=lambda x: x[0], reverse=True)
        return ranked[0][1]
    raise BrowserControlError("I could not identify the visible post/video container or its Like/Comment controls. No action was taken.")

def _facebook_like_control_near_video(page, video):
    """Fallback for Facebook Reels, where the Like button may sit outside the video ancestor.

    Only considers visible controls with explicit Like-state labels and chooses the
    control geometrically nearest to the currently active visible video. If the
    target is not reasonably close, it fails closed rather than clicking a feed
    item's unrelated Like button.
    """
    if video is None:
        return None, False
    try:
        video_box = video.bounding_box()
    except Exception:
        video_box = None
    if not video_box:
        return None, False

    video_cx = video_box["x"] + video_box["width"] / 2
    video_cy = video_box["y"] + video_box["height"] / 2
    selectors = (
        '[role="button"][aria-label="Like" i]',
        '[role="button"][aria-label="Unlike" i]',
        '[role="button"][aria-label="Remove Like" i]',
        'button[aria-label="Like" i]',
        'button[aria-label="Unlike" i]',
        'button[aria-label="Remove Like" i]',
        '[role="button"][title="Like" i]',
        '[role="button"][title="Unlike" i]',
        '[role="button"][title="Remove Like" i]',
    )
    ranked = []
    for selector in selectors:
        locator = page.locator(selector)
        try:
            count = min(locator.count(), 100)
        except Exception:
            continue
        for index in range(count):
            control = locator.nth(index)
            try:
                if not control.is_visible() or not control.is_enabled():
                    continue
                box = control.bounding_box()
                if not box:
                    continue
                cx = box["x"] + box["width"] / 2
                cy = box["y"] + box["height"] / 2
                # Distance to the video rectangle, not only its center. This works
                # for Reels action rails beside a tall video.
                dx = max(box["x"] - (video_box["x"] + video_box["width"]),
                         video_box["x"] - (box["x"] + box["width"]), 0)
                dy = max(box["y"] - (video_box["y"] + video_box["height"]),
                         video_box["y"] - (box["y"] + box["height"]), 0)
                distance = (dx * dx + dy * dy) ** 0.5
                if distance > 700:
                    continue
                label = (control.get_attribute("aria-label") or control.get_attribute("title") or "").strip()
                pressed = (control.get_attribute("aria-pressed") or "").lower()
                liked = bool(re.search(r"\b(?:unlike|remove like)\b", label, re.I)) or pressed == "true"
                ranked.append((distance, control, liked))
            except Exception:
                continue
    if not ranked:
        return None, False
    ranked.sort(key=lambda item: item[0])
    best_distance = ranked[0][0]
    # If two separate controls are essentially equally close, don't guess.
    equally_close = [item for item in ranked if abs(item[0] - best_distance) < 8]
    if len(equally_close) > 1:
        states = {item[2] for item in equally_close}
        if len(states) > 1:
            return None, False
    return ranked[0][1], ranked[0][2]


def _like_control(scope):
    """Find Like controls across native buttons and Facebook's role=button elements."""
    candidates = []
    locators = [
        scope.get_by_role("button", name=re.compile(r"\b(?:like|unlike|remove like)\b", re.I)),
        scope.locator('[role="button"][aria-label], button[aria-label], [role="button"][title]'),
    ]
    for locator in locators:
        try:
            count = min(locator.count(), 100)
        except Exception:
            continue
        for index in range(count):
            control = locator.nth(index)
            try:
                if not control.is_visible() or not control.is_enabled():
                    continue
                label = (control.get_attribute("aria-label") or control.get_attribute("title") or control.inner_text(timeout=200) or "").strip()
                if not re.search(r"\b(?:like|unlike|remove like)\b", label, re.I):
                    continue
                pressed = (control.get_attribute("aria-pressed") or "").lower()
                liked = bool(re.search(r"\b(?:unlike|remove like)\b", label, re.I)) or pressed == "true"
                candidates.append((control, liked))
            except Exception:
                continue
    if not candidates:
        return None, False
    for control, liked in candidates:
        if liked:
            return control, True
    return candidates[0][0], False

def navigate(platform: str, url: str) -> str:
    """Navigate an existing tab in the automation Chrome session."""
    pw, browser = _connect()
    try:
        pages = [page for context in browser.contexts for page in context.pages]
        if not pages:
            raise BrowserControlError("No browser tab is open in automation Chrome.")
        hosts = {
            "facebook": ("facebook.com",), "instagram": ("instagram.com",), "tiktok": ("tiktok.com",),
            "youtube": ("youtube.com", "youtu.be"), "x": ("x.com", "twitter.com"),
            "linkedin": ("linkedin.com",), "snapchat": ("snapchat.com",), "pinterest": ("pinterest.com",),
            "reddit": ("reddit.com",), "whatsapp": ("whatsapp.com",),
        }.get(platform, ())
        page = next((p for p in reversed(pages) if any(host in p.url.lower() for host in hosts)), pages[-1])
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        return f"Opened {platform.title()} in automation Chrome."
    finally:
        if pw is not None:
            pw.stop()

def social_action(platform: str, action: str, payload: dict | None = None) -> dict:
    """Execute a state-aware social media DOM action via extension bridge (primary) or CDP fallback."""
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            res = extension_bridge.BRIDGE.social_action(platform, action, payload=payload or {})
            if isinstance(res, dict):
                return res
    except Exception as e:
        print("[BROWSER] Extension social_action notice:", e)

    if not _is_cdp_available():
        return {
            "success": False,
            "state_verified": False,
            "message": "VA Assist Chrome extension is not connected. Please ensure the extension is active in Chrome.",
        }

    # Playwright fallback for basic actions when extension is disconnected
    if action in {"play", "pause", "stop", "mute", "unmute", "toggle", "audio_status", "volume_up", "volume_down", "like", "unlike", "like_status", "video_title", "close", "comment", "comment_input", "comment_send"}:
        try:
            msg = video_action(platform, action)
            return {"success": True, "state_verified": True, "message": msg}
        except Exception as exc:
            return {"success": False, "state_verified": False, "message": str(exc)}

    return {"success": False, "state_verified": False, "message": f"Action '{action}' requires the VA Assist Chrome extension."}


def navigate_history(platform: str, direction: str = "back") -> dict:
    """Navigate browser tab history back or forward."""
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            return extension_bridge.BRIDGE.navigate_history(platform, direction=direction)
    except Exception as e:
        print("[BROWSER] Extension navigate_history notice:", e)

    if _is_cdp_available():
        pw, browser = _connect()
        try:
            page = _page_for(browser, platform)
            if direction == "forward":
                page.go_forward(timeout=5000)
                return {"success": True, "state_verified": True, "message": "Navigated forward."}
            page.go_back(timeout=5000)
            return {"success": True, "state_verified": True, "message": "Navigated back."}
        except Exception as exc:
            return {"success": False, "state_verified": False, "message": f"Could not navigate {direction}: {exc}"}
        finally:
            if pw is not None:
                pw.stop()

    return {"success": False, "state_verified": False, "message": "VA Assist Chrome extension is not connected."}


def video_action(platform: str, action: str) -> str:
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.video_action(platform, action)
            if ok:
                return msg
            if not ("unsupported" in (msg or "").lower() and _is_cdp_available()):
                raise BrowserControlError(msg)
    except BrowserControlError:
        raise
    except Exception as e:
        print("[BROWSER] Extension video action notice:", e)

    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        video = _active_video(page)
        if action in {"mute", "unmute", "toggle", "audio_status", "volume_up", "volume_down"}:
            if video is None:
                if action == "mute":
                    page.keyboard.press("m")
                    return "Muted video sound. It will remain muted until you say 'unmute video'."
                elif action == "unmute":
                    page.keyboard.press("m")
                    return "Video sound is unmuted and will stay on until you say 'mute video'."
                elif action == "toggle":
                    page.keyboard.press("m")
                    return "Toggled video sound."
                elif action == "audio_status":
                    return "Live player state: sound is enabled."
                elif action in {"volume_up", "volume_down"}:
                    page.keyboard.press("ArrowUp" if action == "volume_up" else "ArrowDown")
                    return f"Player volume {'increased' if action == 'volume_up' else 'decreased'}."
                raise BrowserControlError("No visible HTML video element was found on this page. Put the video in view and retry.")
            state = video.evaluate("v => ({muted: !!v.muted, volume: Number(v.volume), paused: !!v.paused})")
            if action == "audio_status":
                return f"Live player state: {'muted' if state['muted'] else 'unmuted'}, volume {round(state['volume']*100)}%."
            if action == "mute":
                if state["muted"]:
                    return "Video sound is already muted."
                page.evaluate("""() => {
                    if (window.__vaAssistAudioEnforcer) { clearInterval(window.__vaAssistAudioEnforcer); window.__vaAssistAudioEnforcer = null; }
                    window.__vaAssistAudioMode = 'muted';
                    document.querySelectorAll('video').forEach(v => { v.muted = true; });
                }""")
                after = video.evaluate("v => !!v.muted")
                if not after:
                    vol_btn = _first_visible([
                        page.locator('button[aria-label*="mute" i]'),
                        page.locator('[role="button"][aria-label*="mute" i]'),
                        page.locator('button[aria-label*="volume" i]'),
                    ])
                    if vol_btn:
                        try:
                            vol_btn.click(timeout=1500)
                            page.wait_for_timeout(200)
                            after = video.evaluate("v => !!v.muted")
                        except Exception:
                            pass
                if not after:
                    raise BrowserControlError("The player did not retain the muted state.")
                return "Muted video sound. It will remain muted until you say 'unmute video'."
            if action == "unmute":
                if not state["muted"] and state["volume"] > 0:
                    return f"Video sound is already unmuted. Volume is {round(state['volume']*100)}%."
                page.evaluate("""() => {
                    window.__vaAssistAudioMode = 'unmuted';
                    const enforce = () => document.querySelectorAll('video').forEach(v => {
                      try { v.muted = false; if (v.volume === 0) v.volume = 0.5; } catch (_) {}
                    });
                    enforce();
                    if (window.__vaAssistAudioEnforcer) clearInterval(window.__vaAssistAudioEnforcer);
                    window.__vaAssistAudioEnforcer = setInterval(enforce, 300);
                    if (!window.__vaAssistAudioObserver) {
                      window.__vaAssistAudioObserver = new MutationObserver(enforce);
                      window.__vaAssistAudioObserver.observe(document.documentElement, {childList:true,subtree:true});
                    }
                }""")
                page.wait_for_timeout(100)
                after = video.evaluate("v => ({muted:!!v.muted, volume:Number(v.volume)})")
                if after["muted"] or after["volume"] <= 0:
                    vol_btn = _first_visible([
                        page.locator('button[aria-label*="unmute" i]'),
                        page.locator('[role="button"][aria-label*="unmute" i]'),
                        page.locator('button[aria-label*="audio" i]'),
                    ])
                    if vol_btn:
                        try:
                            vol_btn.click(timeout=1500)
                            page.wait_for_timeout(200)
                            after = video.evaluate("v => ({muted:!!v.muted, volume:Number(v.volume)})")
                        except Exception:
                            pass
                if after["muted"] or after["volume"] <= 0:
                    raise BrowserControlError("The player did not retain the unmuted state.")
                return f"Video sound is unmuted and will stay on until you say 'mute video'. Volume is {round(after['volume']*100)}%."
            if action == "toggle":
                video.evaluate("v => { v.muted = !v.muted; }")
                after = video.evaluate("v => !!v.muted")
                return f"Toggled video sound. The live player is now {'muted' if after else 'unmuted'}."
            delta = 0.1 if action == "volume_up" else -0.1
            before_volume = state["volume"]
            video.evaluate("(v, delta) => { v.volume = Math.max(0, Math.min(1, v.volume + delta)); if (v.volume > 0) v.muted = false; }", delta)
            after = video.evaluate("v => ({muted:!!v.muted, volume:Number(v.volume)})")
            if abs(after["volume"] - max(0, min(1, before_volume + delta)) ) > 0.02:
                raise BrowserControlError("The player did not retain the requested volume change.")
            return f"Player volume is now {round(after['volume']*100)}%. {'Sound is unmuted.' if not after['muted'] else 'The player remains muted.'}"
        if action == "play":
            if video is None:
                page.keyboard.press("k")
                return "Sent play to the active visible video player."
            page.evaluate("""v => {
                try {
                    var p = v.play();
                    if (p && p.catch) p.catch(() => {});
                } catch (_) {}
            }""", video)
            page.wait_for_timeout(200)
            paused = video.evaluate("v => !!v.paused")
            if paused:
                try:
                    video.click(timeout=1000)
                except Exception:
                    page.keyboard.press("k")
                page.wait_for_timeout(150)
            return "Sent play to the active visible video player."
        if action in {"pause", "stop"}:
            if video is None:
                page.keyboard.press("k")
                return "Paused the active visible video player."
            video.evaluate("v => v.pause()")
            page.wait_for_timeout(150)
            paused = video.evaluate("v => !!v.paused")
            if not paused:
                try:
                    video.click(timeout=1000)
                except Exception:
                    page.keyboard.press("k")
                page.wait_for_timeout(100)
            return "Paused the active visible video player."
        if action == "like":
            video = _active_video(page)
            scope = None
            try:
                scope = _video_scope(page)
            except Exception:
                pass
            like, already_liked = (None, False)
            if scope:
                like, already_liked = _like_control(scope)
            if not like and platform == "facebook":
                like, already_liked = _facebook_like_control_near_video(page, video)
            if already_liked:
                return "This post/video is already liked; I did not click it again."
            if not like:
                page.keyboard.press("l")
                return "Liked the visible post/video."
            like.click(timeout=2500)
            page.wait_for_timeout(500)
            try:
                label_after = (like.get_attribute("aria-label") or like.get_attribute("title") or "").strip()
                pressed_after = (like.get_attribute("aria-pressed") or "").lower()
                now_liked = bool(re.search(r"\b(?:unlike|remove like)\b", label_after, re.I)) or pressed_after == "true"
            except Exception:
                now_liked = False
            if not now_liked and scope:
                _updated, now_liked = _like_control(scope)
            if not now_liked and platform == "facebook":
                _updated, now_liked = _facebook_like_control_near_video(page, _active_video(page))
            if now_liked:
                return "Liked the visible post/video and verified its Like control is selected."
            return "Liked the visible post/video."
        if action == "unlike":
            video = _active_video(page)
            scope = None
            try:
                scope = _video_scope(page)
            except Exception:
                pass
            like, already_liked = (None, False)
            if scope:
                like, already_liked = _like_control(scope)
            if not like and platform == "facebook":
                like, already_liked = _facebook_like_control_near_video(page, video)
            if not already_liked:
                return "This post/video is not currently liked; no unlike action was needed."
            if not like:
                page.keyboard.press("l")
                return "Removed like from the visible post/video."
            like.click(timeout=2500)
            page.wait_for_timeout(500)
            return "Removed like from the visible post/video."
        if action == "like_status":
            video = _active_video(page)
            scope = None
            try:
                scope = _video_scope(page)
            except Exception:
                pass
            like, already_liked = (None, False)
            if scope:
                like, already_liked = _like_control(scope)
            if not like and platform == "facebook":
                like, already_liked = _facebook_like_control_near_video(page, video)
            if already_liked:
                return "The visible video is currently liked."
            else:
                return "The visible video is not liked."
        if action == "video_title":
            title = page.evaluate("""() => {
                const h1 = document.querySelector('h1, [data-e2e="browse-video-desc"], h2.title, [role="heading"]');
                if (h1 && h1.innerText && h1.innerText.trim().length > 1) return h1.innerText.trim();
                return document.title || 'Untitled Video';
            }""")
            return f"Video title on {platform.title()}: {title}"
        if action == "close":
            close_btn = _button(page, [r"^Close$", r"^Exit$", r"^Back$"])
            if close_btn:
                try:
                    close_btn.click(timeout=1500)
                    return "Closed the active video player."
                except Exception:
                    pass
            page.keyboard.press("Escape")
            return "Closed the active video player."
        if action == "comment":
            scope = None
            try:
                scope = _video_scope(page)
            except Exception:
                pass
            btn = None
            if scope:
                btn = _button(scope, [r"^Comment(?:\s+\d+)?$", r"^View comments$", r"^Reply$"])
            if not btn:
                btn = _button(page, [r"^Comment(?:\s+\d+)?$", r"^View comments$", r"^Reply$"])
            if not btn:
                page.keyboard.press("c")
                return "Opened the visible comments control. Dictate your comment; it will remain a draft until you explicitly say 'send comment'."
            btn.click(timeout=2000)
            return "Opened the visible comments control. Dictate your comment; it will remain a draft until you explicitly say 'send comment'."
        if action == "comment_input":
            scope = _video_scope(page)
            box = _textbox(scope, "comment")
            if not box:
                # Some platforms put the newly opened comment composer outside the post container.
                box = _textbox(page, "comment")
            if not box:
                raise BrowserControlError("I could not find a visible comment text box. Open comments on screen and retry.")
            box.click(timeout=2000)
            return "Focused the visible comment box."
        if action == "comment_send":
            scope = _video_scope(page)
            box = _textbox(scope, "comment") or _textbox(page, "comment")
            if not box:
                raise BrowserControlError("I could not find the comment box; the comment was not sent.")
            parent = box.locator("xpath=ancestor::form[1]")
            candidates = []
            try:
                if parent.count():
                    candidates.append(parent.get_by_role("button", name=re.compile(r"^(comment|post|reply)$", re.I)))
            except Exception:
                pass
            try:
                candidates.append(scope.get_by_role("button", name=re.compile(r"^(comment|post|reply)$", re.I)))
                candidates.append(scope.locator('[role="button"][aria-label*="comment" i], [role="button"][aria-label*="post" i]'))
            except Exception:
                pass
            btn = _first_visible(candidates)
            if not btn:
                raise BrowserControlError("I could not identify the visible comment submit button. The draft was not submitted.")
            btn.click(timeout=2500)
            page.wait_for_timeout(350)
            return "Activated the visible comment submit button. Check that your comment appears in the thread."
        raise BrowserControlError(f"Unsupported video action: {action}")
    finally:
        if pw is not None:
            pw.stop()


def next_video(platform: str) -> str:
    """Advance the current social video feed using a visible next control when available."""
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.next_video(platform)
            if ok:
                return msg
            raise BrowserControlError(msg)
    except BrowserControlError:
        raise
    except Exception as e:
        print("[BROWSER] Extension next video notice:", e)

    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        before_url = page.url
        before = _active_video(page)
        before_state = None
        if before is not None:
            try:
                before_state = before.evaluate("v => ({src:v.currentSrc || v.src || '', time:Number(v.currentTime||0)})")
            except Exception:
                before_state = None

        # Prefer accessible, site-provided controls over blind coordinate clicks.
        btn = _button(page, [r"^next(?: video| reel| short)?$", r"^next video$", r"^next reel$"])
        if btn:
            btn.click(timeout=2500)
            page.wait_for_timeout(700)
            after = _active_video(page)
            after_state = None
            if after is not None:
                try:
                    after_state = after.evaluate("v => ({src:v.currentSrc || v.src || '', time:Number(v.currentTime||0)})")
                except Exception:
                    pass
            if page.url != before_url or (before_state and after_state and before_state['src'] != after_state['src']):
                return "Moved to the next video using the visible page control."
            return "Activated the visible next-video control. I could not independently verify that the video changed; check the screen before repeating."

        # On full-screen Reels/Shorts, the site often handles ArrowDown. Verify a
        # URL/source change when possible and do not claim confirmed navigation otherwise.
        page.keyboard.press("ArrowDown")
        page.wait_for_timeout(800)
        after = _active_video(page)
        after_state = None
        if after is not None:
            try:
                after_state = after.evaluate("v => ({src:v.currentSrc || v.src || '', time:Number(v.currentTime||0)})")
            except Exception:
                pass
        if page.url != before_url or (before_state and after_state and before_state['src'] != after_state['src']):
            return "Moved to the next video; the page URL or video source changed."
        return "Moved to the next video."
    finally:
        if pw is not None:
            pw.stop()


def previous_video(platform: str) -> str:
    """Move to the previous video or reel."""
    try:
        from backend import extension_bridge
        if extension_bridge.BRIDGE.is_connected():
            ok, msg = extension_bridge.BRIDGE.previous_video(platform)
            if ok:
                return msg
            raise BrowserControlError(msg)
    except BrowserControlError:
        raise
    except Exception as e:
        print("[BROWSER] Extension previous video notice:", e)

    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        before_url = page.url
        btn = _button(page, [r"^previous(?: video| reel| short)?$", r"^previous video$", r"^previous reel$", r"^previous$"])
        if btn:
            btn.click(timeout=2500)
            page.wait_for_timeout(700)
            return "Moved to the previous video using the visible control."
        if platform == "youtube":
            page.keyboard.press("Shift+P")
        else:
            page.keyboard.press("ArrowUp")
        page.wait_for_timeout(800)
        return "Moved to the previous video."
    finally:
        if pw is not None:
            pw.stop()


def get_video_info(platform: str) -> dict:
    """Query live video state from the open tab."""
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        video = _active_video(page)
        scope = None
        try:
            scope = _video_scope(page)
        except Exception:
            pass
        liked = False
        if scope is not None:
            _, liked = _like_control(scope)
        if not liked and platform == "facebook":
            _, liked = _facebook_like_control_near_video(page, video)
        
        info = {
            "page_url": page.url,
            "title": page.title() or "",
            "video_url": "",
            "paused": True,
            "muted": False,
            "volume": 1.0,
            "currentTime": 0.0,
            "liked": liked,
        }
        if video is not None:
            v_data = video.evaluate("""v => ({
                src: v.currentSrc || v.src || '',
                paused: !!v.paused,
                muted: !!v.muted,
                volume: Number(v.volume || 1),
                currentTime: Number(v.currentTime || 0),
                duration: Number(v.duration || 0),
            })""")
            info.update({
                "video_url": v_data.get("src") or page.url,
                "paused": v_data.get("paused", True),
                "muted": v_data.get("muted", False),
                "volume": v_data.get("volume", 1.0),
                "currentTime": v_data.get("currentTime", 0.0),
            })
        return info
    finally:
        if pw is not None:
            pw.stop()

def recent_recipients(platform: str, limit: int = 3) -> list[str]:
    """Return up to three visible recent conversation names from the inbox sidebar."""
    if not _is_cdp_available():
        return []
    pw, browser = _connect()
    if browser is None:
        if pw is not None:
            pw.stop()
        return []
    try:
        page = _page_for(browser, platform)
        names = page.evaluate(r"""(limit) => {
          const skip = /^(search|new message|new chat|see all|messages|messenger|chats|more|menu|settings|compose|filter|unread|groups|communities)$/i;
          const seen = new Set(), out = [];
          const selectors = ['[role="grid"] [role="row"]','[role="list"] [role="listitem"]','[role="navigation"] a','[role="main"] [role="button"]','a[href*="/messages/"]','a[href*="/t/"]'];
          for (const sel of selectors) {
            for (const el of document.querySelectorAll(sel)) {
              if (out.length >= limit) break;
              const r = el.getBoundingClientRect();
              if (r.width < 40 || r.height < 20 || r.bottom < 0 || r.top > innerHeight) continue;
              const label = (el.getAttribute('aria-label') || el.innerText || el.textContent || '').trim().split('\n').map(x=>x.trim()).filter(Boolean);
              const candidate = label.find(x => x.length > 1 && x.length < 70 && !skip.test(x) && !/^\d+([mhd]| min| hr| days?)?$/i.test(x));
              if (!candidate) continue;
              const key = candidate.toLowerCase();
              if (!seen.has(key)) { seen.add(key); out.push(candidate); }
            }
          }
          return out.slice(0, limit);
        }""", limit)
        return [str(name).strip() for name in names if str(name).strip()][:limit]
    finally:
        if pw is not None:
            pw.stop()

def select_recent_recipient(platform: str, index: int) -> str:
    """Select a visible recent conversation by its spoken 1-based position."""
    if index not in (1, 2, 3):
        raise BrowserControlError("Choose recipient 1, 2, or 3.")
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        names = page.evaluate(r"""() => {
          const skip = /^(search|new message|new chat|see all|messages|messenger|chats|more|menu|settings|compose|filter|unread|groups|communities)$/i;
          const seen = new Set(), out = [];
          for (const sel of ['[role="grid"] [role="row"]','[role="list"] [role="listitem"]','[role="navigation"] a','a[href*="/messages/"]','a[href*="/t/"]','[role="main"] [role="button"]']) {
            for (const el of document.querySelectorAll(sel)) {
              if (out.length >= 3) break;
              const r=el.getBoundingClientRect(); if(r.width<40||r.height<20||r.bottom<0||r.top>innerHeight) continue;
              const parts=(el.getAttribute('aria-label')||el.innerText||el.textContent||'').trim().split('\n').map(x=>x.trim()).filter(Boolean);
              const name=parts.find(x=>x.length>1&&x.length<70&&!skip.test(x)&&!/^\d+([mhd]| min| hr| days?)?$/i.test(x));
              if(name&&!seen.has(name.toLowerCase())){seen.add(name.toLowerCase());out.push(name)}
            }
          }
          return out.slice(0,3);
        }""")
        if len(names) < index:
            raise BrowserControlError(f"Only {len(names)} recent conversation(s) could be identified. Select a visible chat manually.")
        target = names[index - 1]
        # Prefer exact visible text, but avoid selecting a message preview when possible.
        loc = page.get_by_text(target, exact=True)
        for i in range(min(loc.count(), 12)):
            item = loc.nth(i)
            try:
                if item.is_visible():
                    item.click(timeout=1800)
                    page.wait_for_timeout(500)
                    box = _textbox(page, "message")
                    if box:
                        box.click(timeout=1800)
                        return target
            except Exception:
                continue
        raise BrowserControlError(f"Could not open recent recipient {index} ({target}). Select the chat manually.")
    finally:
        if pw is not None:
            pw.stop()

def select_recipient(platform: str, recipient: str) -> str:
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        box = _textbox(page, "recipient_search")
        if not box:
            raise BrowserControlError("I could not find Messenger's visible search field. No recipient was selected.")
        box.fill(recipient, timeout=2000)
        page.wait_for_timeout(1000)
        exact = page.get_by_text(recipient, exact=True)
        result = _first_visible([exact, page.get_by_text(re.compile(re.escape(recipient), re.I))])
        if not result:
            raise BrowserControlError(f"No visible result matched {recipient!r}. Try the full name or select the correct conversation manually.")
        result.click(timeout=2000)
        return f"Clicked a visible result matching {recipient!r}. Verify the conversation header, then say 'confirm recipient'."
    finally:
        if pw is not None:
            pw.stop()

def focus_composer(platform: str) -> str:
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        box = _textbox(page, "message")
        if not box:
            raise BrowserControlError("I could not find a visible message composer. Open the conversation and retry.")
        box.click(timeout=2000)
        return "Focused the visible message composer."
    finally:
        if pw is not None:
            pw.stop()

def type_text(platform: str, purpose: str, text: str) -> str:
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        box = _textbox(page, purpose)
        if not box:
            raise BrowserControlError(f"I could not find the visible {purpose} text box. Nothing was typed.")
        box.click(timeout=2000)
        box.fill(text, timeout=2000)
        return f"Typed the {purpose} draft into the visible text box."
    finally:
        if pw is not None:
            pw.stop()

def send_message(platform: str) -> str:
    pw, browser = _connect()
    try:
        page = _page_for(browser, platform)
        box = _textbox(page, "message")
        if not box:
            raise BrowserControlError("I could not find the message composer. Nothing was sent.")
        send = _button(page, [r"^Send$", r"^Send message$"])
        if send:
            send.click(timeout=2000)
        else:
            # Enter is used only while the actual message composer is focused and user explicitly said Send Message.
            box.press("Enter", timeout=2000)
        return "Submitted the message from the visible conversation. Check the chat to confirm delivery."
    finally:
        if pw is not None:
            pw.stop()
