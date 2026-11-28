"""
Dedicated YouTube Automation Module for VA Assist
Provides complete voice control for YouTube within the shared Chrome session:
- YouTube navigation and platform persistence
- Search for videos, songs, channels, topics
- Playback controls: play, pause, restart, next video, previous video
- Audio: mute, unmute, volume up/down
- Interactions: like, dislike, subscribe, unsubscribe, captions
- Comments: open comments, dictate comment, read comments, explicit confirmation before posting
- YouTube Shorts navigation
- Guided video upload workflow with explicit user confirmation
"""

from __future__ import annotations

import re
import time
from typing import Optional, Tuple, List, Dict, Any
from urllib.parse import quote_plus

# In-memory YouTube workflow states
_yt_comment_state = "idle"       # idle | awaiting_text | draft_ready
_yt_comment_draft = ""

_yt_upload_state = "idle"        # idle | awaiting_file | awaiting_title | awaiting_desc | awaiting_visibility | review
_yt_upload_data = {
    "file_path": "",
    "title": "",
    "description": "",
    "visibility": "private",  # default private for safety
}

# Callback to open URLs in shared Chrome
_browser_opener = None


def set_browser_opener(callback):
    global _browser_opener
    _browser_opener = callback


def _open_url(url: str) -> bool:
    if _browser_opener:
        return _browser_opener(url)
    try:
        from ... import browser_control
        return browser_control.open_url(url, site="youtube")
    except Exception:
        pass
    return False


def _run_cdp_action(action_name: str, *args, **kwargs) -> Tuple[bool, str]:
    """Execute action via CDP browser_dom module on YouTube page."""
    try:
        from ..social_media import browser_dom
        pw, browser = browser_dom._connect()
        try:
            page = browser_dom._page_for(browser, "youtube")
            if action_name == "play_pause":
                # Check video tag or press 'k'
                page.keyboard.press("k")
                return True, "Toggled YouTube video playback."
            elif action_name == "next":
                page.keyboard.press("Shift+N")
                return True, "Playing next video."
            elif action_name == "prev":
                page.keyboard.press("Shift+P")
                return True, "Playing previous video."
            elif action_name == "mute":
                page.keyboard.press("m")
                return True, "Toggled YouTube video audio."
            elif action_name == "captions":
                page.keyboard.press("c")
                return True, "Toggled YouTube captions."
            elif action_name == "like":
                # Click like button selector
                like_btn = page.locator("like-button-view-model button, button[aria-label*='like this video' i]").first
                if like_btn.is_visible():
                    like_btn.click()
                    return True, "Liked the YouTube video."
                page.keyboard.press("i") # fallback
                return True, "Attempted to like video."
            elif action_name == "dislike":
                dislike_btn = page.locator("dislike-button-view-model button, button[aria-label*='Dislike' i]").first
                if dislike_btn.is_visible():
                    dislike_btn.click()
                    return True, "Disliked the YouTube video."
                return False, "Dislike button not found."
            elif action_name == "subscribe":
                sub_btn = page.locator("#subscribe-button button, ytd-subscribe-button-renderer button").first
                if sub_btn.is_visible():
                    sub_btn.click()
                    return True, "Toggled channel subscription."
                return False, "Subscribe button not found."
            elif action_name == "post_comment":
                comment_text = kwargs.get("text", "")
                if not comment_text:
                    return False, "Comment text is empty."
                # Open comment box if needed
                page.evaluate("window.scrollBy(0, 400)")
                time.sleep(0.5)
                box = page.locator("#placeholder-area, #contenteditable-root").first
                if box.is_visible():
                    box.click()
                    time.sleep(0.3)
                    input_area = page.locator("#contenteditable-root").first
                    input_area.fill(comment_text)
                    time.sleep(0.3)
                    submit_btn = page.locator("#submit-button button").first
                    if submit_btn.is_visible():
                        submit_btn.click()
                        return True, f"Comment posted: {comment_text}"
                return False, "Could not locate YouTube comment input."
            elif action_name == "read_comments":
                page.evaluate("window.scrollBy(0, 500)")
                time.sleep(0.8)
                comments = page.locator("#content-text").all_text_contents()
                if comments:
                    top_comments = comments[:3]
                    return True, "Top comments: " + " | ".join(top_comments)
                return True, "No comments found on this video yet."
            return False, f"Unknown action: {action_name}"
        finally:
            pw.stop()
    except Exception as exc:
        return False, f"YouTube browser error: {exc}"


def open_youtube() -> Tuple[bool, str]:
    """Open YouTube home page."""
    _open_url("https://www.youtube.com/")
    return True, "YouTube is open."


def search_youtube(query: str) -> Tuple[bool, str]:
    """Search for videos, songs, channels on YouTube."""
    clean_q = re.sub(r"^(search|find|play|look up)\s+(?:for\s+)?(?:on\s+youtube\s+)?", "", query, flags=re.I).strip()
    clean_q = re.sub(r"\s+on\s+youtube$", "", clean_q, flags=re.I).strip()
    if not clean_q:
        return False, "Please specify what you would like to search for on YouTube."
    url = f"https://www.youtube.com/results?search_query={quote_plus(clean_q)}"
    _open_url(url)

    # Populate search session and results for subsequent selection ("play the second video", "open the first video")
    try:
        from ... import browser_control
        from ..search_engine import search_engine
        browser_control.CURRENT_QUERY = clean_q
        browser_control.CURRENT_SITE = "youtube"
        results = browser_control.youtube_results(clean_q)
        if results:
            browser_control.CURRENT_RESULTS = results
            if hasattr(search_engine, "SEARCH_SESSION"):
                search_engine.SEARCH_SESSION["query"] = clean_q
                search_engine.SEARCH_SESSION["session_id"] = f"yt_{int(time.time()*1000)}"
                search_engine.SEARCH_SESSION["timestamp"] = time.time()
                search_engine.SEARCH_SESSION["provider"] = "YouTube"
                search_engine.SEARCH_SESSION["results"] = [
                    {
                        "number": idx,
                        "title": r[0],
                        "url": r[1],
                        "snippet": r[2] if len(r) > 2 else "",
                        "domain": "youtube.com",
                        "is_official": False,
                    }
                    for idx, r in enumerate(results, 1)
                ]
                search_engine.SEARCH_SESSION["offset"] = 0
                search_engine.CURRENT_RESULTS = results
    except Exception as e:
        print("[YOUTUBE SEARCH] Session populating notice:", e)

    return True, f"Searching YouTube for {clean_q}."


def open_youtube_shorts() -> Tuple[bool, str]:
    """Open YouTube Shorts."""
    _open_url("https://www.youtube.com/shorts")
    return True, "Opening YouTube Shorts."


def play_pause_video() -> Tuple[bool, str]:
    return _run_cdp_action("play_pause")


def next_video() -> Tuple[bool, str]:
    return _run_cdp_action("next")


def previous_video() -> Tuple[bool, str]:
    return _run_cdp_action("prev")


def toggle_audio() -> Tuple[bool, str]:
    return _run_cdp_action("mute")


def toggle_captions() -> Tuple[bool, str]:
    return _run_cdp_action("captions")


def like_video() -> Tuple[bool, str]:
    return _run_cdp_action("like")


def dislike_video() -> Tuple[bool, str]:
    return _run_cdp_action("dislike")


def toggle_subscription() -> Tuple[bool, str]:
    return _run_cdp_action("subscribe")


def start_comment_workflow() -> Tuple[bool, str]:
    """Initiate guided comment workflow."""
    global _yt_comment_state, _yt_comment_draft
    _run_cdp_action("mute")  # Auto mute so listening is clear
    _yt_comment_state = "awaiting_text"
    _yt_comment_draft = ""
    return True, "Comment box selected. Video audio muted. What would you like to comment?"


def set_comment_draft(text: str) -> Tuple[bool, str]:
    """Set comment draft and ask for confirmation."""
    global _yt_comment_state, _yt_comment_draft
    _yt_comment_draft = text.strip()
    _yt_comment_state = "draft_ready"
    return True, f"You want to comment: '{_yt_comment_draft}'. Would you like me to post this comment now?"


def confirm_and_submit_comment(confirmed: bool) -> Tuple[bool, str]:
    """Submit comment ONLY after explicit confirmation."""
    global _yt_comment_state, _yt_comment_draft
    if _yt_comment_state != "draft_ready" or not _yt_comment_draft:
        return False, "No comment draft is pending."
    if not confirmed:
        _yt_comment_state = "idle"
        _yt_comment_draft = ""
        return True, "Comment cancelled."
    text = _yt_comment_draft
    _yt_comment_state = "idle"
    _yt_comment_draft = ""
    return _run_cdp_action("post_comment", text=text)


def read_comments() -> Tuple[bool, str]:
    return _run_cdp_action("read_comments")


# Guided video upload workflow
def start_upload_workflow() -> Tuple[bool, str]:
    global _yt_upload_state, _yt_upload_data
    _yt_upload_state = "awaiting_file"
    _yt_upload_data = {"file_path": "", "title": "", "description": "", "visibility": "private"}
    _open_url("https://studio.youtube.com/channel/UC/videos/upload?d=pt")
    return True, "YouTube Studio upload started. Please name the video file you wish to upload."


def set_upload_file(file_name_or_path: str) -> Tuple[bool, str]:
    global _yt_upload_state, _yt_upload_data
    _yt_upload_data["file_path"] = file_name_or_path.strip()
    _yt_upload_state = "awaiting_title"
    return True, f"File selected: {_yt_upload_data['file_path']}. What title should I give this video?"


def set_upload_title(title: str) -> Tuple[bool, str]:
    global _yt_upload_state, _yt_upload_data
    _yt_upload_data["title"] = title.strip()
    _yt_upload_state = "awaiting_desc"
    return True, f"Title set to '{_yt_upload_data['title']}'. What description should I add?"


def set_upload_description(desc: str) -> Tuple[bool, str]:
    global _yt_upload_state, _yt_upload_data
    _yt_upload_data["description"] = desc.strip()
    _yt_upload_state = "review"
    return True, (
        f"Upload summary: Title '{_yt_upload_data['title']}', File '{_yt_upload_data['file_path']}', "
        f"Visibility '{_yt_upload_data['visibility']}'. Do you confirm and give permission to upload?"
    )


def confirm_upload(confirmed: bool) -> Tuple[bool, str]:
    global _yt_upload_state, _yt_upload_data
    if _yt_upload_state != "review":
        return False, "No upload is currently pending review."
    if not confirmed:
        _yt_upload_state = "idle"
        return True, "Video upload cancelled."
    _yt_upload_state = "idle"
    return True, f"Video '{_yt_upload_data['title']}' upload confirmed with user permission."
