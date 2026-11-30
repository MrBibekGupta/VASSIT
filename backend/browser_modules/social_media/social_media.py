
"""
VA Assist - Social Media Assistant
----------------------------------
Social navigation, reels/video navigation, basic message drafting, and
explicit-send handling for supported social platforms.

Important:
- Uses browser_dom.py with Playwright over a localhost-only Chrome DevTools session.
- Likes, comments, video audio, and messages use visible DOM elements.
- The assistant never sends a draft unless the user explicitly says
  "send message" or "send comment".
- Login is performed by the user on the platform's official website.
- Social-site actions require the automation-enabled Chrome session.
"""

from __future__ import annotations

import re
import threading
import time
from urllib.parse import quote_plus
from typing import Callable, Optional, Tuple


OpenURLCallback = Callable[..., bool]
_open_url_callback: Optional[OpenURLCallback] = None
_site_state_callback: Optional[Callable[[str, str, str], None]] = None

_scroll_thread: Optional[threading.Thread] = None
_scroll_stop = threading.Event()
_scroll_lock = threading.RLock()
_scroll_interval = 10
_scroll_active = False

# In-memory message workflow.
_message_state = "idle"
_message_platform = ""
_message_recipient = ""
_message_recipient_confirmed = False
_message_draft_parts = []

_last_search_platform = ""
_last_search_query = ""

_comment_state = "idle"
_comment_platform = ""
_comment_draft = ""

_video_audio_state = {}
_video_volume_level = {}

# Pending confirmation state for public/irreversible social actions (repost, share_to_feed, share_to_story, send_to_someone, upload_publish)
_pending_social_confirm = None

# Video upload & publishing workflow state
_upload_state = "idle"  # idle | awaiting_file | awaiting_file_choice | awaiting_caption | awaiting_hashtags | awaiting_privacy | review
_upload_data = {
    "platform": "",
    "file_path": "",
    "file_name": "",
    "candidates": [],
    "caption": "",
    "hashtags": "",
    "privacy": "public",
}
_comment_reply_index = None


PLATFORMS = {
    "facebook": {
        "home": "https://www.facebook.com/",
        "search": "https://www.facebook.com/search/top/?q={query}",
        "login": "https://www.facebook.com/login/",
        "reels": "https://www.facebook.com/watch/reels/",
        "videos": "https://www.facebook.com/watch/",
        "messages": "https://www.facebook.com/messages/",
        "compose_shortcut": "ctrl+k",
    },
    "instagram": {
        "home": "https://www.instagram.com/",
        "search": "https://www.instagram.com/explore/search/keyword/?q={query}",
        "login": "https://www.instagram.com/accounts/login/",
        "reels": "https://www.instagram.com/reels/",
        "videos": "https://www.instagram.com/reels/",
        "messages": "https://www.instagram.com/direct/inbox/",
        "compose_shortcut": "ctrl+k",
    },
    "tiktok": {
        "home": "https://www.tiktok.com/",
        "search": "https://www.tiktok.com/search?q={query}",
        "login": "https://www.tiktok.com/login",
        "reels": "https://www.tiktok.com/foryou",
        "videos": "https://www.tiktok.com/foryou",
        "messages": "https://www.tiktok.com/messages",
        "compose_shortcut": "",
    },
    "x": {
        "home": "https://x.com/",
        "search": "https://x.com/search?q={query}",
        "login": "https://x.com/i/flow/login",
        "videos": "https://x.com/search?q={query}&f=video",
        "messages": "https://x.com/messages",
        "compose_shortcut": "ctrl+n",
    },
    "youtube": {
        "home": "https://www.youtube.com/",
        "search": "https://www.youtube.com/results?search_query={query}",
        "login": "https://accounts.google.com/ServiceLogin?service=youtube",
        "reels": "https://www.youtube.com/shorts/",
        "videos": "https://www.youtube.com/results?search_query={query}",
        "messages": "",
        "compose_shortcut": "",
    },
    "linkedin": {
        "home": "https://www.linkedin.com/",
        "search": "https://www.linkedin.com/search/results/all/?keywords={query}",
        "login": "https://www.linkedin.com/login",
        "videos": "https://www.linkedin.com/search/results/videos/?keywords={query}",
        "messages": "https://www.linkedin.com/messaging/",
        "compose_shortcut": "ctrl+n",
    },
    "snapchat": {
        "home": "https://www.snapchat.com/",
        "search": "https://www.snapchat.com/spotlight",
        "login": "https://accounts.snapchat.com/",
        "videos": "https://www.snapchat.com/spotlight",
        "messages": "https://web.snapchat.com/",
        "compose_shortcut": "",
    },
    "pinterest": {
        "home": "https://www.pinterest.com/",
        "search": "https://www.pinterest.com/search/pins/?q={query}",
        "login": "https://www.pinterest.com/login/",
        "videos": "https://www.pinterest.com/search/videos/?q={query}",
        "messages": "https://www.pinterest.com/messages/",
        "compose_shortcut": "",
    },
    "reddit": {
        "home": "https://www.reddit.com/",
        "search": "https://www.reddit.com/search/?q={query}",
        "login": "https://www.reddit.com/login/",
        "videos": "https://www.reddit.com/search/?q={query}&type=video",
        "messages": "https://www.reddit.com/message/compose/",
        "compose_shortcut": "",
    },
    "whatsapp": {
        "home": "https://web.whatsapp.com/",
        "search": "https://web.whatsapp.com/",
        "login": "https://web.whatsapp.com/",
        "messages": "https://web.whatsapp.com/",
        "compose_shortcut": "",
    },
}


ALIASES = {
    "twitter": "x",
    "x twitter": "x",
    "twitter x": "x",
    "you tube": "youtube",
    "you-tube": "youtube",
    "tik tok": "tiktok",
    "linked in": "linkedin",
    "insta": "instagram",
    "fb": "facebook",
    "web whatsapp": "whatsapp",
    "whatsapp web": "whatsapp",
    "wa": "whatsapp",
}

_PLATFORM_NAMES = sorted(
    set(PLATFORMS) | set(ALIASES),
    key=len,
    reverse=True,
)

SOCIAL_PLATFORMS = set(PLATFORMS)

AMBIGUITY_PROMPT = (
    "Which social media platform would you like to use? "
    "You can say open Facebook, Instagram, YouTube, or TikTok."
)


class SocialPlatformState:
    """Represents real-time status of the active social platform session."""

    def __init__(self):
        self.active_platform: str = ""
        self.canonical_host: str = ""
        self.current_url: str = ""
        self.page_type: str = "home"
        self.search_query: str = ""
        self.search_results: list = []
        self.video_url: str = ""
        self.video_player: dict = {}
        self.playback_state: str = "stopped"  # playing | paused | stopped | unknown
        self.audio_state: str = "unknown"     # muted | unmuted | unknown
        self.volume_level: float = 1.0
        self.like_state: str = "unknown"      # liked | unliked | unknown
        self.follow_state: str = "unknown"    # following | not_following | unknown
        self.save_state: str = "unknown"      # saved | unsaved | unknown
        self.repost_state: str = "unknown"    # reposted | not_reposted | unknown
        self.video_title: str = ""
        self.video_caption: str = ""
        self.video_hashtags: list = []
        self.current_creator: str = ""
        self.visible_comments: list = []
        self.last_action: str = ""
        self.last_action_verified: bool = False
        self.last_reversible_action: str = ""
        self.last_spoken_info: str = ""
        self.last_error: str = ""
        self.last_updated: float = time.time()

    def to_dict(self) -> dict:
        return {
            "activePlatform": self.active_platform,
            "canonicalHost": self.canonical_host,
            "currentUrl": self.current_url,
            "pageType": self.page_type,
            "searchQuery": self.search_query,
            "searchResults": self.search_results,
            "videoUrl": self.video_url,
            "videoPlayer": self.video_player,
            "playbackState": self.playback_state,
            "audioState": self.audio_state,
            "volumeLevel": self.volume_level,
            "likeState": self.like_state,
            "followState": self.follow_state,
            "saveState": self.save_state,
            "repostState": self.repost_state,
            "videoTitle": self.video_title,
            "videoCaption": self.video_caption,
            "videoHashtags": self.video_hashtags,
            "currentCreator": self.current_creator,
            "lastAction": self.last_action,
            "lastActionVerified": self.last_action_verified,
            "lastReversibleAction": self.last_reversible_action,
            "lastError": self.last_error,
            "lastUpdated": self.last_updated,
        }


class SocialPlatformStateManager:
    """Thread-safe centralized manager for social platform state and context."""

    def __init__(self):
        self._lock = threading.RLock()
        self.state = SocialPlatformState()

    @property
    def active_platform(self) -> str:
        with self._lock:
            return self.state.active_platform

    def set_active_platform(self, platform: str, url: str = "", page_type: str = "home"):
        with self._lock:
            canonical = _canonical(platform) if platform else ""
            if canonical in PLATFORMS:
                self.state.active_platform = canonical
                self.state.canonical_host = PLATFORMS[canonical].get("home", "").replace("https://", "").replace("http://", "").rstrip("/")
                if not url:
                    url = PLATFORMS[canonical].get("home", "")
                self.state.current_url = url
                self.state.page_type = page_type
                self.state.last_action = f"open_{canonical}"
                self.state.last_updated = time.time()
            else:
                self.state.active_platform = ""
                self.state.canonical_host = ""
                self.state.current_url = ""
                self.state.page_type = "home"
                self.state.playback_state = "stopped"
                self.state.like_state = "unknown"
                self.state.audio_state = "unknown"
                self.state.video_url = ""
                self.state.last_action = "clear_platform"
                self.state.last_updated = time.time()
            self._notify()

    def update_page(self, url: str, page_type: str = "", query: str = ""):
        with self._lock:
            if url:
                self.state.current_url = url
            if query:
                self.state.search_query = query
            if page_type:
                self.state.page_type = page_type
            elif query:
                self.state.page_type = "search"
            elif url and any(seg in url for seg in ("/watch", "/reel", "/shorts", "/video", "foryou")):
                self.state.page_type = "video"
            elif not self.state.page_type:
                self.state.page_type = "feed"
            self.state.last_updated = time.time()
            self._notify()

    def update_playback(self, playback: str, video_url: str = ""):
        with self._lock:
            self.state.playback_state = playback
            if video_url:
                self.state.video_url = video_url
            self.state.last_action = f"playback_{playback}"
            self.state.last_updated = time.time()
            self._notify()

    def update_audio(self, audio: str, volume: float = -1.0):
        with self._lock:
            self.state.audio_state = audio
            if volume >= 0.0:
                self.state.volume_level = volume
            self.state.last_action = f"audio_{audio}"
            self.state.last_updated = time.time()
            self._notify()

    def update_like(self, like_state: str):
        with self._lock:
            self.state.like_state = like_state
            self.state.last_action = f"like_{like_state}"
            self.state.last_updated = time.time()
            self._notify()

    def set_video_title(self, title: str):
        with self._lock:
            self.state.video_title = title
            self.state.last_updated = time.time()
            self._notify()

    def get_state(self) -> dict:
        with self._lock:
            return self.state.to_dict()

    def reset(self):
        with self._lock:
            self.state = SocialPlatformState()
            self._notify()

    def _notify(self):
        try:
            if _site_state_callback is not None:
                _site_state_callback(
                    self.state.active_platform,
                    self.state.current_url,
                    self.state.search_query,
                )
        except Exception as error:
            print("Social browser state notify error:", repr(error))


SOCIAL_STATE_MANAGER = SocialPlatformStateManager()
state_manager = SOCIAL_STATE_MANAGER


def get_active_platform() -> str:
    return SOCIAL_STATE_MANAGER.active_platform


def set_active_platform(platform: str, url: str = "") -> None:
    SOCIAL_STATE_MANAGER.set_active_platform(platform, url=url)


def get_social_state() -> dict:
    return SOCIAL_STATE_MANAGER.get_state()


class BasePlatformAdapter:
    def __init__(self, platform: str, manager: SocialPlatformStateManager):
        self.platform = platform
        self.manager = manager
        self.config = PLATFORMS.get(platform, {})

    @property
    def canonical_host(self) -> str:
        return self.config.get("home", "").replace("https://", "").replace("http://", "").rstrip("/")

    def open(self) -> Tuple[bool, str]:
        return self.open_home()

    def open_home(self) -> Tuple[bool, str]:
        global _message_state, _message_draft_parts, _message_recipient, _message_recipient_confirmed, _comment_state, _comment_draft, _upload_state, _pending_social_confirm
        _message_state = "idle"
        _message_draft_parts = []
        _message_recipient = ""
        _message_recipient_confirmed = False
        _comment_state = "idle"
        _comment_draft = ""
        _upload_state = "idle"
        _pending_social_confirm = None
        url = self.config.get("home", "")
        self.manager.set_active_platform(self.platform, url=url, page_type="home")
        handled, err = _open(self.platform, url)
        return handled, err or f"{self.platform.title()} is open. What would you like to do?"

    def search(self, query: str) -> Tuple[bool, str]:
        global _last_search_platform, _last_search_query
        clean_q = _clean(query)
        if not clean_q:
            return True, f"What would you like to search for on {self.platform.title()}?"
        tpl = self.config.get("search", "")
        if not tpl:
            return True, f"Search is not available for {self.platform.title()}."
        _last_search_platform = self.platform
        _last_search_query = clean_q
        search_url = tpl.format(query=quote_plus(clean_q))
        self.manager.update_page(search_url, page_type="search", query=clean_q)
        handled, err = _open(self.platform, search_url, query=clean_q)
        if err:
            return handled, err
        return True, f"Searching {self.platform.title()} for {clean_q}. The search page is open."

    def open_video(self, kind: str = "reels") -> Tuple[bool, str]:
        _video_audio_state.pop(self.platform, None)
        _video_volume_level.pop(self.platform, None)
        self.manager.update_audio("unknown")
        if kind == "videos":
            url = self.config.get("videos") or self.config.get("reels") or self.config.get("home", "")
            title_type = "videos"
        else:
            url = self.config.get("reels") or self.config.get("videos") or self.config.get("home", "")
            title_type = "Reels" if self.platform in {"facebook", "instagram"} else ("Shorts" if self.platform == "youtube" else "videos")
        url = url.format(query="")
        self.manager.update_page(url, page_type="video")
        self.manager.update_playback("playing", video_url=url)
        handled, err = _open(self.platform, url)
        return handled, err or f"Opening {self.platform.title()} {title_type}."

    def play(self) -> Tuple[bool, str]:
        self.manager.update_playback("playing")
        return _video_key_action("play", self.platform)

    def pause(self) -> Tuple[bool, str]:
        self.manager.update_playback("paused")
        return _video_key_action("pause", self.platform)

    def stop(self) -> Tuple[bool, str]:
        self.manager.update_playback("paused")
        return _video_key_action("stop", self.platform)

    def mute(self) -> Tuple[bool, str]:
        handled, msg = _video_key_action("mute", self.platform)
        if handled:
            self.manager.update_audio("muted")
        return handled, msg

    def unmute(self) -> Tuple[bool, str]:
        handled, msg = _video_key_action("unmute", self.platform)
        if handled:
            self.manager.update_audio("unmuted")
        return handled, msg

    def toggle_audio(self) -> Tuple[bool, str]:
        handled, msg = _video_key_action("toggle", self.platform)
        if handled:
            curr = self.manager.state.audio_state
            new_a = "unmuted" if curr == "muted" else "muted"
            self.manager.update_audio(new_a)
        return handled, msg

    def get_audio_status(self) -> Tuple[bool, str]:
        return _video_key_action("audio_status", self.platform)

    def volume_up(self) -> Tuple[bool, str]:
        return _video_key_action("volume_up", self.platform)

    def volume_down(self) -> Tuple[bool, str]:
        return _video_key_action("volume_down", self.platform)

    def next_video(self) -> Tuple[bool, str]:
        self.manager.update_like("unknown")
        self.manager.update_playback("playing")
        return _press_next_video(self.platform)

    def previous_video(self) -> Tuple[bool, str]:
        self.manager.update_like("unknown")
        self.manager.update_playback("playing")
        dom = _browser_dom()
        if dom is not None and hasattr(dom, "previous_video"):
            try:
                res = dom.previous_video(self.platform)
                return True, res
            except Exception as e:
                err_str = str(e)
                if "not available" in err_str.lower() or "not connected" in err_str.lower() or "remote debugging" in err_str.lower() or "extension" in err_str.lower():
                    return False, "The browser connection is unavailable."
                return False, str(e) or "I couldn't confirm that action worked."
        return _video_key_action("previous", self.platform)

    def like_video(self) -> Tuple[bool, str]:
        if self.manager.state.like_state == "liked":
            return True, f"This video is already liked on {self.platform.title()}; I did not click it again."
        handled, msg = _click_video_control(self.platform, "like")
        if "already liked" in msg.lower() or (handled and not any(w in msg.lower() for w in ("could not", "not completed", "error", "failed"))):
            self.manager.update_like("liked")
            self.manager.state.last_action = f"like on {self.platform}"
            self.manager.state.last_action_verified = True
            self.manager.state.last_reversible_action = "like"
        return handled, msg

    def unlike_video(self) -> Tuple[bool, str]:
        if self.manager.state.like_state == "unliked":
            return True, f"This video is not currently liked on {self.platform.title()}; no unlike action was needed."
        handled, msg = _click_video_control(self.platform, "unlike")
        if "not currently liked" in msg.lower() or (handled and not any(w in msg.lower() for w in ("could not", "not completed", "error", "failed"))):
            self.manager.update_like("unliked")
            self.manager.state.last_action = f"unlike on {self.platform}"
            self.manager.state.last_action_verified = True
            self.manager.state.last_reversible_action = "unlike"
        return handled, msg

    def get_like_status(self) -> Tuple[bool, str]:
        handled, msg = _click_video_control(self.platform, "like_status")
        return handled, msg

    def get_video_title(self) -> Tuple[bool, str]:
        dom = _browser_dom()
        if dom is not None and hasattr(dom, "video_action"):
            try:
                msg = dom.video_action(self.platform, "video_title")
                return True, msg
            except Exception:
                pass
        title = self.manager.state.video_title or self.manager.state.search_query or "Current Video"
        return True, f"The video title on {self.platform.title()} is: {title}."

    def open_comments(self) -> Tuple[bool, str]:
        return _begin_comment_flow(self.platform)

    def open_video_feed(self) -> Tuple[bool, str]:
        return self.open_video("reels")

    def mute_video(self) -> Tuple[bool, str]:
        return self.mute()

    def unmute_video(self) -> Tuple[bool, str]:
        return self.unmute()

    def get_playback_state(self) -> str:
        return self.manager.state.playback_state

    def get_audio_state(self) -> str:
        return self.manager.state.audio_state

    def get_active_video(self) -> dict:
        return {
            "platform": self.platform,
            "url": self.manager.state.video_url or self.manager.state.current_url,
            "playback_state": self.manager.state.playback_state,
            "audio_state": self.manager.state.audio_state,
            "like_state": self.manager.state.like_state,
            "title": self.manager.state.video_title,
        }

    def close_video(self) -> Tuple[bool, str]:
        self.manager.update_playback("stopped")
        dom = _browser_dom()
        if dom is not None and hasattr(dom, "video_action"):
            try:
                msg = dom.video_action(self.platform, "close")
                return True, msg
            except Exception:
                pass
        return True, f"Closed the video player on {self.platform.title()}."

    def _run_dom_social(self, action: str, payload: Optional[dict] = None) -> Tuple[bool, dict]:
        dom = _browser_dom()
        if dom is None or not hasattr(dom, "social_action"):
            return False, {"success": False, "state_verified": False, "message": "Browser automation helper is unavailable."}
        res = dom.social_action(self.platform, action, payload or {})
        ok = bool(res.get("success"))
        verified = bool(res.get("state_verified"))
        self.manager.state.last_action = f"{action} on {self.platform}"
        self.manager.state.last_action_verified = verified
        if not ok:
            self.manager.state.last_error = res.get("message") or res.get("error") or ""
        return ok, res

    def go_back(self) -> Tuple[bool, str]:
        dom = _browser_dom()
        if dom is not None and hasattr(dom, "navigate_history"):
            res = dom.navigate_history(self.platform, "back")
            return bool(res.get("success")), res.get("message") or "Navigated back."
        return False, "Could not navigate back."

    def go_forward(self) -> Tuple[bool, str]:
        dom = _browser_dom()
        if dom is not None and hasattr(dom, "navigate_history"):
            res = dom.navigate_history(self.platform, "forward")
            return bool(res.get("success")), res.get("message") or "Navigated forward."
        return False, "Could not navigate forward."

    def scroll(self, direction: str = "down") -> Tuple[bool, str]:
        act = "scroll_up" if direction == "up" else "scroll_down"
        ok, res = self._run_dom_social(act)
        return ok, res.get("message") or f"Scrolled {direction}."

    def open_profile(self, creator: str = "") -> Tuple[bool, str]:
        clean_creator = _clean(creator).lstrip("@")
        if clean_creator:
            if self.platform == "tiktok":
                url = f"https://www.tiktok.com/@{clean_creator}"
            elif self.platform == "instagram":
                url = f"https://www.instagram.com/{clean_creator}/"
            elif self.platform == "facebook":
                url = f"https://www.facebook.com/{clean_creator}"
            else:
                url = self.config.get("home", "")
            handled, err = _open(self.platform, url)
            if not err:
                self.manager.state.current_creator = clean_creator
                self.manager.state.last_action = f"open_profile:{clean_creator}"
                self.manager.state.last_action_verified = True
            return handled, err or f"Opening {clean_creator}'s profile on {self.platform.title()}."
        ok, res = self._run_dom_social("open_profile")
        if ok and res.get("creator"):
            self.manager.state.current_creator = res["creator"]
        return ok, res.get("message") or "Could not open the creator profile."

    def search_hashtags(self, tag: str) -> Tuple[bool, str]:
        clean_tag = _clean(tag).lstrip("#").replace(" ", "")
        if not clean_tag:
            return True, f"Which hashtag would you like to search on {self.platform.title()}?"
        if self.platform == "instagram":
            url = f"https://www.instagram.com/explore/tags/{quote_plus(clean_tag)}/"
        elif self.platform == "tiktok":
            url = f"https://www.tiktok.com/tag/{quote_plus(clean_tag)}"
        elif self.platform == "facebook":
            url = f"https://www.facebook.com/hashtag/{quote_plus(clean_tag)}"
        else:
            return self.search(f"#{clean_tag}")
        handled, err = _open(self.platform, url, query=f"#{clean_tag}")
        return handled, err or f"Searching #{clean_tag} on {self.platform.title()}."

    def read_video_info(self, mode: str = "caption") -> Tuple[bool, str]:
        ok, res = self._run_dom_social("read_video_info")
        if not ok:
            return False, res.get("message") or f"Could not read video details from {self.platform.title()}."
        caption = (res.get("caption") or "").strip()
        title = (res.get("title") or "").strip()
        creator = (res.get("creator") or "").strip()
        hashtags = res.get("hashtags") or []
        self.manager.state.video_caption = caption
        self.manager.state.video_title = title
        self.manager.state.current_creator = creator
        self.manager.state.video_hashtags = hashtags
        if mode == "hashtags":
            msg = f"Visible hashtags: {', '.join(hashtags)}." if hashtags else "No visible hashtags were found on this post."
        elif mode == "about":
            parts = []
            if creator:
                parts.append(f"Creator: {creator}")
            if caption:
                parts.append(f"Caption: {caption}")
            elif title:
                parts.append(f"Title: {title}")
            msg = ". ".join(parts) + "." if parts else "I could not extract details about this video."
        else:
            msg = f"Caption: {caption}" if caption else (f"Title: {title}" if title else "No readable caption or description was found.")
        self.manager.state.last_spoken_info = msg
        return True, msg

    def follow_creator(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("follow")
        if ok and res.get("state_verified"):
            self.manager.state.follow_state = "following"
            self.manager.state.last_reversible_action = "follow"
        return ok, res.get("message") or "Could not follow creator."

    def unfollow_creator(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("unfollow")
        if ok and res.get("state_verified"):
            self.manager.state.follow_state = "not_following"
            self.manager.state.last_reversible_action = "unfollow"
        return ok, res.get("message") or "Could not unfollow creator."

    def get_follow_status(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("follow_status")
        return ok, res.get("message") or "Could not determine follow status."

    def save_content(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("save")
        if ok and res.get("state_verified"):
            self.manager.state.save_state = "saved"
            self.manager.state.last_reversible_action = "save"
        return ok, res.get("message") or "Could not save content."

    def unsave_content(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("unsave")
        if ok and res.get("state_verified"):
            self.manager.state.save_state = "unsaved"
            self.manager.state.last_reversible_action = "unsave"
        return ok, res.get("message") or "Could not remove saved content."

    def copy_link(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("copy_link")
        return ok, res.get("message") or "Could not copy link."

    def check_repost_status(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("repost_status")
        if ok:
            self.manager.state.repost_state = "reposted" if res.get("reposted") else "not_reposted"
        return ok, res.get("message") or "Could not check repost status."

    def request_repost(self) -> Tuple[bool, str]:
        global _pending_social_confirm
        ok_st, res_st = self._run_dom_social("repost_status")
        if res_st.get("unsupported"):
            return True, res_st.get("message")
        if res_st.get("reposted"):
            self.manager.state.repost_state = "reposted"
            return True, res_st.get("message") or "This content is already reposted."
        _pending_social_confirm = {"action": "repost", "platform": self.platform}
        return True, f"This will repost the current {self.platform.title()} content to your followers. Should I repost it?"

    def confirm_repost(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("repost")
        if ok and res.get("state_verified"):
            self.manager.state.repost_state = "reposted"
            self.manager.state.last_reversible_action = "repost"
        return ok, res.get("message") or "Could not confirm repost."

    def undo_repost(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("undo_repost")
        if ok and res.get("state_verified"):
            self.manager.state.repost_state = "not_reposted"
            self.manager.state.last_reversible_action = ""
        return ok, res.get("message") or "Could not undo repost."

    def request_share(self, kind: str) -> Tuple[bool, str]:
        global _pending_social_confirm
        _pending_social_confirm = {"action": kind, "platform": self.platform}
        label = {"share_to_feed": "share this to your feed", "share_to_story": "share this to your story", "send_to_someone": "send this video to someone"}.get(kind, "share this content")
        return True, f"Would you like me to {label} on {self.platform.title()}?"

    def confirm_share(self, kind: str) -> Tuple[bool, str]:
        ok, res = self._run_dom_social(kind)
        return ok, res.get("message") or "Could not complete share action."

    def read_comments(self) -> Tuple[bool, str]:
        ok, res = self._run_dom_social("read_comments")
        if ok:
            self.manager.state.visible_comments = res.get("comments") or []
            self.manager.state.last_spoken_info = res.get("message") or ""
        return ok, res.get("message") or "Could not read comments."

    def reply_to_comment(self, index: int = 1) -> Tuple[bool, str]:
        global _comment_state, _comment_platform, _comment_draft, _comment_reply_index
        ok, res = self._run_dom_social("reply_to_comment", {"index": index})
        if not ok:
            return False, res.get("message") or f"Could not select comment {index} to reply to."
        _comment_platform = self.platform
        _comment_draft = ""
        _comment_reply_index = index
        _comment_state = "awaiting_text"
        return True, f"Selected comment {index} on {self.platform.title()}. What would you like to reply?"


class FacebookAdapter(BasePlatformAdapter):
    def __init__(self, manager: SocialPlatformStateManager):
        super().__init__("facebook", manager)


class InstagramAdapter(BasePlatformAdapter):
    def __init__(self, manager: SocialPlatformStateManager):
        super().__init__("instagram", manager)


class YouTubeAdapter(BasePlatformAdapter):
    def __init__(self, manager: SocialPlatformStateManager):
        super().__init__("youtube", manager)


class TikTokAdapter(BasePlatformAdapter):
    def __init__(self, manager: SocialPlatformStateManager):
        super().__init__("tiktok", manager)


class GenericSocialAdapter(BasePlatformAdapter):
    pass


def get_adapter(platform: str) -> BasePlatformAdapter:
    canonical = _canonical(platform)
    if canonical == "facebook":
        return FacebookAdapter(SOCIAL_STATE_MANAGER)
    elif canonical == "instagram":
        return InstagramAdapter(SOCIAL_STATE_MANAGER)
    elif canonical == "youtube":
        return YouTubeAdapter(SOCIAL_STATE_MANAGER)
    elif canonical == "tiktok":
        return TikTokAdapter(SOCIAL_STATE_MANAGER)
    return GenericSocialAdapter(canonical, SOCIAL_STATE_MANAGER)


get_platform_adapter = get_adapter


def _norm(value: str) -> str:
    value = (value or "").lower().strip()
    value = re.sub(r"[,.!?;:]+", " ", value)
    value = " ".join(value.split())

    value = re.sub(r"\brails\b", "reels", value)
    value = re.sub(r"\breelz\b", "reels", value)
    value = re.sub(r"\breel video\b", "reels video", value)

    return value


def _clean(value: str) -> str:
    return " ".join((value or "").replace("\x00", " ").split())


def _canonical(platform: str) -> str:
    platform = _norm(platform)
    return ALIASES.get(platform, platform)


def _find_platform(text: str) -> Optional[str]:
    normalized = _norm(text)

    for name in _PLATFORM_NAMES:
        if re.search(
            r"(?<!\w)" + re.escape(name) + r"(?!\w)",
            normalized,
        ):
            return _canonical(name)

    return None


def configure(
    open_url_callback: OpenURLCallback,
    site_state_callback=None,
) -> None:
    """Configure navigation and synchronize the active social platform."""

    global _open_url_callback, _site_state_callback

    _open_url_callback = open_url_callback
    _site_state_callback = site_state_callback


def _sync_site_state(platform: str, url: str, query: str = "") -> None:
    SOCIAL_STATE_MANAGER.update_page(url, query=query)
    if _site_state_callback is None:
        return

    try:
        _site_state_callback(platform, url, query or "")
    except Exception as error:
        print("Social browser state sync error:", repr(error))


def _open(
    platform: str,
    url: str,
    query: str = "",
) -> Tuple[bool, str]:

    platform = _canonical(platform)

    if platform not in PLATFORMS:
        return False, "I could not identify that social platform."

    if not url:
        return True, (
            f"This feature is not available for {platform.title()} "
            "in this module."
        )

    # Priority 1: Existing browser-control callback.
    if _open_url_callback is not None:
        try:
            ok = _open_url_callback(
                url,
                platform,
                query=query,
            )

            if ok:
                SOCIAL_STATE_MANAGER.set_active_platform(
                    platform,
                    url=url,
                    page_type="feed" if any(w in url for w in ("reel", "watch", "short", "foryou")) else ("search" if query else "home")
                )
                _sync_site_state(platform, url, query)
                return True, ""

        except Exception as error:
            print(
                "Social open_url_callback notice:",
                repr(error),
            )

    # Priority 2: Centralized browser_control (via Chrome Extension Bridge)
    try:
        from backend.browser_control import open_url as _bc_open_url
        if _bc_open_url(url, site=platform, query=query):
            SOCIAL_STATE_MANAGER.set_active_platform(
                platform,
                url=url,
                page_type="feed" if any(w in url for w in ("reel", "watch", "short", "foryou")) else ("search" if query else "home")
            )
            _sync_site_state(platform, url, query)
            return True, ""
    except Exception as error:
        print("Centralized browser open notice:", error)

    # Priority 3: Connected Playwright DOM session.
    dom = _browser_dom()

    if dom is not None:
        try:
            dom.navigate(platform, url)
            SOCIAL_STATE_MANAGER.set_active_platform(
                platform,
                url=url,
                page_type="feed" if any(w in url for w in ("reel", "watch", "short", "foryou")) else ("search" if query else "home")
            )
            _sync_site_state(platform, url, query)
            return True, ""

        except Exception as error:
            print(
                "Social DOM navigation notice:",
                repr(error),
            )

    return False, "VA Assist Chrome extension is not connected. Please install or enable the extension in your existing Chrome."


def _search(
    platform: str,
    query: str,
) -> Tuple[bool, str]:

    global _last_search_platform, _last_search_query

    platform = _canonical(platform)
    query = _clean(query)

    if platform not in PLATFORMS:
        return False, ""

    if not query:
        return True, (
            f"What would you like to search for on {platform.title()}?"
        )

    template = PLATFORMS[platform].get("search")

    if not template:
        return True, (
            f"Search is not available for {platform.title()}."
        )

    _last_search_platform = platform
    _last_search_query = query

    handled, error = _open(
        platform,
        template.format(query=quote_plus(query)),
        query=query,
    )

    if error:
        return handled, error

    return True, (
        f"Searching {platform.title()} for {query}. "
        "The search page is open."
    )


def _pyautogui():
    try:
        import pyautogui
        return pyautogui
    except Exception:
        return None


def _pyperclip():
    try:
        import pyperclip
        return pyperclip
    except Exception:
        return None


def _browser_dom():
    """Load DOM automation without a hard import-time dependency."""

    try:
        from . import browser_dom
        return browser_dom
    except Exception:
        try:
            import browser_dom
            return browser_dom
        except Exception:
            return None


def _start_auto_scroll(interval: int) -> Tuple[bool, str]:

    global _scroll_thread, _scroll_interval, _scroll_active

    interval = max(1, min(int(interval), 3600))

    pyautogui = _pyautogui()

    if pyautogui is None:
        return True, (
            "Auto-scroll needs pyautogui. "
            "Install it with: python -m pip install pyautogui"
        )

    with _scroll_lock:

        _scroll_interval = interval

        if (
            _scroll_active
            and _scroll_thread
            and _scroll_thread.is_alive()
        ):
            return True, (
                f"Auto-scroll is already running. "
                f"I changed its interval to {interval} seconds."
            )

        _scroll_stop.clear()
        _scroll_active = True

        def worker():

            global _scroll_active

            try:
                while not _scroll_stop.wait(_scroll_interval):
                    try:
                        pyautogui.press("pagedown")
                    except Exception as error:
                        print(
                            "Social media auto-scroll error:",
                            repr(error),
                        )
                        break

            finally:
                with _scroll_lock:
                    _scroll_active = False

        _scroll_thread = threading.Thread(
            target=worker,
            name="VAAssistSocialAutoScroll",
            daemon=True,
        )

        _scroll_thread.start()

    return True, (
        f"Auto-scroll started. "
        f"The page will scroll every {interval} seconds."
    )


def _stop_auto_scroll() -> Tuple[bool, str]:

    global _scroll_active

    _scroll_stop.set()

    with _scroll_lock:
        was_active = _scroll_active
        _scroll_active = False

    return True, (
        "Auto-scroll stopped."
        if was_active
        else "Auto-scroll is not currently running."
    )


def _press_next_video(platform: str) -> Tuple[bool, str]:

    platform = _canonical(platform)

    _video_audio_state.pop(platform, None)
    _video_volume_level.pop(platform, None)
    SOCIAL_STATE_MANAGER.update_playback("playing")
    SOCIAL_STATE_MANAGER.update_like("unknown")

    dom = _browser_dom()

    if dom is None:
        return False, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright."
        )

    try:
        return True, dom.next_video(platform)

    except Exception as error:
        err_str = str(error)
        if "Your existing Chrome is not available" in err_str or "not connected" in err_str.lower() or "remote debugging" in err_str.lower() or "extension" in err_str.lower():
            return False, "The browser connection is unavailable."
        return False, str(error) or "I couldn't confirm that action worked."


def _click_first_search_video(platform: str) -> Tuple[bool, str]:
    """
    Do not guess where a search result is positioned on screen.
    Ask the user to select a result rather than clicking coordinates.
    """

    platform = _canonical(platform)

    if platform not in PLATFORMS:
        return False, "I could not identify the video platform."

    suffix = (
        f" for {_last_search_query}"
        if _last_search_query
        else ""
    )

    return True, (
        f"The {platform.title()} search results{suffix} are open. "
        "Please select the video you want. Then say 'play video', "
        "'pause video', 'mute video', or 'next video'. "
        "I will not click an approximate screen position."
    )


def _video_key_action(
    action: str,
    platform: str,
) -> Tuple[bool, str]:

    platform = _canonical(platform)

    dom = _browser_dom()

    if dom is None:
        return False, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright."
        )

    try:
        response = dom.video_action(platform, action)

        if action == "mute":
            _video_audio_state[platform] = "muted"
            SOCIAL_STATE_MANAGER.update_audio("muted")

        elif action == "unmute":
            _video_audio_state[platform] = "unmuted"
            SOCIAL_STATE_MANAGER.update_audio("unmuted")

        elif action == "toggle":
            curr = SOCIAL_STATE_MANAGER.state.audio_state
            new_a = "unmuted" if curr == "muted" else "muted"
            _video_audio_state[platform] = new_a
            SOCIAL_STATE_MANAGER.update_audio(new_a)

        elif action in {"volume_up", "volume_down"}:
            _video_volume_level.pop(platform, None)

        elif action == "play":
            SOCIAL_STATE_MANAGER.update_playback("playing")

        elif action in {"pause", "stop"}:
            SOCIAL_STATE_MANAGER.update_playback("paused")

        return True, response

    except Exception as error:
        err_str = str(error)
        if "Your existing Chrome is not available" in err_str or "not connected" in err_str.lower() or "remote debugging" in err_str.lower() or "extension" in err_str.lower():
            return False, "The browser connection is unavailable."
        if action == "unmute":
            if "paused" in err_str.lower():
                return False, "I couldn't turn on the sound. The video paused."
            return False, str(error) or "I couldn't confirm that action worked."
        if action == "mute":
            return False, "I couldn't mute the video."
        return False, str(error) or "I couldn't confirm that action worked."


def _click_video_control(
    platform: str,
    action: str,
) -> Tuple[bool, str]:

    platform = _canonical(platform)

    dom = _browser_dom()

    if dom is None:
        return False, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright."
        )

    try:
        res = dom.video_action(
            _canonical(platform),
            action,
        )
        if action == "like":
            SOCIAL_STATE_MANAGER.update_like("liked")
        elif action == "unlike":
            SOCIAL_STATE_MANAGER.update_like("unliked")
        return True, res

    except Exception as error:
        err_str = str(error)
        if "Your existing Chrome is not available" in err_str or "not connected" in err_str.lower() or "remote debugging" in err_str.lower():
            return False, "VA Assist Chrome extension is not connected. Please install or enable the extension in your existing Chrome."
        return False, (
            f"I could not complete {action.replace('_', ' ')} on {platform.title()}: {error}"
        )


def _begin_comment_flow(platform: str) -> Tuple[bool, str]:

    global _comment_state, _comment_platform, _comment_draft

    platform = _canonical(platform)

    if platform == "whatsapp":
        return True, (
            "WhatsApp does not have public video comments."
        )

    handled, result = _click_video_control(
        platform,
        "comment",
    )

    if result and any(
        phrase in result.lower()
        for phrase in ("could not", "not completed", "not found")
    ):
        return handled, result

    _comment_platform = platform
    _comment_draft = ""
    _comment_state = "awaiting_text"

    return True, (
        f"Opened the comments control on the current visible "
        f"{platform.title()} post/video. "
        "Say the comment you want to write. "
        "I will not post it until you say 'send comment'. "
        "Say 'cancel comment' to stop."
    )


def _type_comment(text: str) -> Tuple[bool, str]:

    global _comment_state, _comment_draft

    text = _clean(text)

    if not text:
        return True, "Please say the comment text."

    dom = _browser_dom()

    if dom is None:
        return True, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright."
        )

    combined = (
        f"{_comment_draft} {text}".strip()
        if _comment_draft
        else text
    )

    if hasattr(dom, "social_action"):
        res = dom.social_action(_comment_platform, "write_comment", {"text": combined})
        if res.get("success"):
            _comment_draft = combined
            _comment_state = "draft_ready"
            return True, (
                f"Your comment is: {combined}. Should I post it? "
                "Say 'yes' or 'send comment' to submit, or 'cancel comment' to discard."
            )

    try:
        response = dom.type_text(
            _comment_platform,
            "comment",
            combined,
        )

        _comment_draft = combined
        _comment_state = "draft_ready"

        return True, (
            f"Your comment is: {combined}. Should I post it? "
            "Say 'yes' or 'send comment' to submit, or 'cancel comment' to discard."
        )

    except Exception as error:
        return True, (
            f"I could not type the comment: {error}. "
            "The comment was not posted."
        )


def _send_comment() -> Tuple[bool, str]:

    global _comment_state, _comment_draft, _comment_platform, _comment_reply_index

    if _comment_state != "draft_ready" or not _comment_draft:
        return True, (
            "There is no comment draft ready. "
            "Say 'open comment box' first, then dictate your comment."
        )

    platform = _comment_platform
    draft = _comment_draft
    dom = _browser_dom()

    if dom is not None and hasattr(dom, "social_action"):
        res = dom.social_action(platform, "submit_comment", {"text": draft})
        SOCIAL_STATE_MANAGER.state.last_action = f"comment on {platform}"
        SOCIAL_STATE_MANAGER.state.last_action_verified = bool(res.get("state_verified"))
        if res.get("success"):
            _comment_state = "idle"
            _comment_draft = ""
            _comment_platform = ""
            _comment_reply_index = None
            return True, res.get("message") or f"Posted your comment: '{draft}'."
        return True, (res.get("message") or "The comment may not have been submitted.") + " The draft remains available."

    handled, response = _click_video_control(
        platform,
        "comment_send",
    )

    if response and any(
        phrase in response.lower()
        for phrase in ("could not", "not completed", "not found")
    ):
        return handled, (
            response
            + " The draft remains available; "
            "nothing was confirmed posted."
        )

    _comment_state = "idle"
    _comment_draft = ""
    _comment_platform = ""
    _comment_reply_index = None

    return True, (
        response
        or "Submitted the comment using the visible submit control. "
        "Please verify it appears on the page."
    )


def _cancel_comment() -> Tuple[bool, str]:

    global _comment_state, _comment_draft, _comment_platform

    _comment_state = "idle"
    _comment_draft = ""
    _comment_platform = ""

    return True, (
        "Comment drafting cancelled. "
        "Nothing was posted by VA Assist."
    )


def _suggest_comment() -> Tuple[bool, str]:

    topic = _last_search_query.strip()

    if topic:
        return True, (
            f"I cannot view the video's actual content automatically. "
            f"For the current search topic '{topic}', you could say: "
            f"'Great content about {topic}!' or "
            "'Thanks for sharing this!' "
            "Choose or dictate the comment you want, "
            "then say 'send comment'."
        )

    return True, (
        "I cannot inspect the video's content automatically. "
        "You could use 'Great video, thanks for sharing!' "
        "or describe the video and I can help draft a more relevant comment."
    )


def _open_reels(platform: str) -> Tuple[bool, str]:

    platform = _canonical(platform)

    _video_audio_state.pop(platform, None)
    _video_volume_level.pop(platform, None)

    config = PLATFORMS.get(platform, {})

    url = config.get("reels") or config.get("videos") or ""

    if not url:
        return True, (
            f"Video feed is not available for {platform.title()}."
        )

    url = url.format(query="")

    handled, error = _open(platform, url)

    return handled, (
        error or f"Opening {platform.title()} Reels."
    )


def _open_videos(platform: str) -> Tuple[bool, str]:
    """Open the platform's general video destination, not its Reels page."""

    platform = _canonical(platform)

    _video_audio_state.pop(platform, None)
    _video_volume_level.pop(platform, None)

    config = PLATFORMS.get(platform, {})
    url = config.get("videos") or ""

    if not url:
        return True, (
            f"Video browsing is not available for {platform.title()}."
        )

    url = url.format(query="")

    handled, error = _open(platform, url)

    return handled, error or (
        f"Opening {platform.title()} videos."
    )


def _click_message_ui(
    platform: str,
    target: str,
) -> bool:

    if target == "search":
        return False

    dom = _browser_dom()

    if dom is None:
        return False

    try:
        dom.focus_composer(_canonical(platform))
        return True

    except Exception as error:
        print(
            "Message composer focus error:",
            repr(error),
        )
        return False


def _select_recipient_in_inbox(
    platform: str,
    recipient: str,
) -> bool:

    dom = _browser_dom()

    if dom is None:
        return False

    if hasattr(dom, "social_action"):
        res = dom.social_action(_canonical(platform), "inbox_open_chat", {"recipient": recipient})
        if res.get("success"):
            return True

    try:
        dom.select_recipient(
            _canonical(platform),
            recipient,
        )
        return True

    except Exception as error:
        print(
            "Recipient selection error:",
            repr(error),
        )
        return False


def _extract_recipient_name(value: str) -> str:

    result = _clean(value)

    patterns = (
        r"^(?:please\s+)?i\s+want\s+to\s+(?:send|write)\s+(?:a\s+)?message\s+to\s+",
        r"^(?:please\s+)?(?:send|write)\s+(?:a\s+)?message\s+to\s+",
        r"^(?:please\s+)?(?:message|dm)\s+",
        r"^(open|show)\s+(?:the\s+)?messages?\s+(?:of|for|with|from)\s+",
    )

    for pattern in patterns:
        result = re.sub(
            pattern,
            "",
            result,
            flags=re.IGNORECASE,
        ).strip()

    return result.strip(" .,!?:;")


def _begin_message_flow(
    platform: str,
    recipient: str = "",
) -> Tuple[bool, str]:

    global _message_state
    global _message_platform
    global _message_recipient
    global _message_recipient_confirmed
    global _message_draft_parts
    global _comment_state
    global _comment_draft

    platform = _canonical(platform)

    inbox_url = PLATFORMS.get(platform, {}).get("messages", "")

    if not inbox_url:
        return True, (
            f"Direct messages are not supported by this module "
            f"for {platform.title()}."
        )

    handled, error = _open(platform, inbox_url)

    if error:
        return handled, error

    _message_platform = platform
    _message_recipient = _clean(recipient)
    _message_recipient_confirmed = False
    _message_draft_parts = []

    if _message_recipient:

        time.sleep(1.5)

        selected = _select_recipient_in_inbox(
            platform,
            _message_recipient,
        )

        _message_state = (
            "awaiting_recipient_confirmation"
            if selected
            else "awaiting_recipient"
        )

        if selected:
            return True, (
                f"I searched the {platform.title()} message inbox "
                f"for {_message_recipient} and attempted to open "
                "the first result. "
                "I cannot verify the person's identity automatically. "
                "Check the visible conversation now. "
                "If it is correct, say 'confirm recipient'. "
                "If not, say 'no, choose again' or 'cancel message'."
            )

        return True, (
            f"I opened {platform.title()} messages, but could not "
            f"safely select a result for {_message_recipient}. "
            "Please select the correct conversation manually, "
            "then say 'confirm recipient'. "
            "Or say 'cancel message'."
        )

    _message_state = "awaiting_recipient_choice"

    dom = _browser_dom()

    recent = []
    if dom is not None and hasattr(dom, "social_action"):
        res = dom.social_action(platform, "inbox_list_chats", {})
        if res.get("success") and res.get("chats"):
            recent = res.get("chats")[:3]

    if not recent:
        try:
            recent = (
                dom.recent_recipients(platform, 3)
                if dom is not None
                else []
            )
        except Exception as error:
            print(
                "Recent recipient list error:",
                repr(error),
            )
            recent = []

    if recent:
        spoken = "; ".join(
            f"{index}: {name}"
            for index, name in enumerate(recent, 1)
        )

        return True, (
            f"I opened {platform.title()} messages. "
            f"Your three most recent visible conversations are: {spoken}. "
            "Say 'select 1', 'select 2', or 'select 3'. "
            "Or say a recipient's full name, or 'cancel message'."
        )

    _message_state = "awaiting_recipient"

    return True, (
        f"I opened {platform.title()} messages, but could not reliably "
        "read the recent conversation names. "
        "Say the recipient's full name, or select a conversation "
        "manually and say 'confirm recipient'."
    )


def _type_message_text(text: str) -> Tuple[bool, str]:

    global _message_state, _message_draft_parts

    text = _clean(text)

    if not text:
        return True, "Please say the message text again."

    dom = _browser_dom()

    if dom is None:
        return True, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright."
        )

    try:
        combined = " ".join(
            part
            for part in (_message_draft_parts + [text])
            if part
        ).strip()

        response = dom.type_text(
            _message_platform,
            "message",
            combined,
        )

        _message_draft_parts.append(text)
        _message_state = "draft_ready"

        return True, (
            response
            + " Say 'send message' only when you are ready to send, "
            "or 'cancel message' to discard."
        )

    except Exception as error:
        return True, (
            f"I could not type the message: {error}. Nothing was sent."
        )


def _send_draft() -> Tuple[bool, str]:

    global _message_state
    global _message_draft_parts
    global _message_recipient
    global _message_recipient_confirmed
    global _message_platform

    if (
        _message_state != "draft_ready"
        or not _message_draft_parts
    ):
        return True, (
            "There is no message draft ready to send. "
            "Say the message first."
        )

    if not _message_recipient_confirmed:
        return True, (
            "The recipient has not been confirmed. "
            "Check the visible conversation and say "
            "'confirm recipient' before sending."
        )

    dom = _browser_dom()

    if dom is None:
        return True, (
            "Browser automation helper is missing. "
            "Restore browser_dom.py and install Playwright. "
            "Nothing was sent."
        )

    combined = " ".join(p for p in _message_draft_parts if p).strip()
    recipient = _message_recipient

    if hasattr(dom, "social_action"):
        res = dom.social_action(_message_platform, "inbox_send_message", {"text": combined})
        SOCIAL_STATE_MANAGER.state.last_action = f"send_message on {_message_platform}"
        SOCIAL_STATE_MANAGER.state.last_action_verified = bool(res.get("state_verified"))
        if res.get("success"):
            _message_state = "idle"
            _message_draft_parts = []
            _message_recipient = ""
            _message_recipient_confirmed = False
            _message_platform = ""
            return True, (res.get("message") or f"Message sent to {recipient}: '{combined}'.")
        return True, (res.get("message") or "Failed to send message.") + " Draft was preserved."

    try:
        response = dom.send_message(_message_platform)

        _message_state = "idle"
        _message_draft_parts = []
        _message_recipient = ""
        _message_recipient_confirmed = False
        _message_platform = ""

        return True, (
            response
            + (f" Recipient: {recipient}." if recipient else "")
        )

    except Exception as error:
        return True, (
            f"I could not send the message: {error}. "
            "The draft was not confirmed sent."
        )


def _cancel_message_flow() -> Tuple[bool, str]:

    global _message_state
    global _message_draft_parts
    global _message_recipient
    global _message_platform
    global _message_recipient_confirmed

    _message_state = "idle"
    _message_draft_parts = []
    _message_recipient = ""
    _message_recipient_confirmed = False
    _message_platform = ""

    return True, (
        "Message drafting cancelled. Nothing was sent."
    )


def _extract_search_query_on_platform(text: str):

    normalized = _norm(text)

    # "Search John Smith on Facebook".
    match = re.match(
        r"^(?:please\s+)?(?:search|find|look\s+up)\s+"
        r"(.+?)\s+(?:on|in|inside)\s+(.+)$",
        normalized,
    )

    if match:
        platform = _find_platform(match.group(2).strip())

        if platform:
            query = re.sub(
                r"^(?:for|about)\s+",
                "",
                match.group(1).strip(),
            )
            return platform, query

    # "Facebook search John Smith".
    match = re.match(
        r"^(.+?)\s+search\s+(?:for\s+)?(.+)$",
        normalized,
    )

    if match:
        platform = _find_platform(match.group(1))

        if platform:
            return platform, match.group(2).strip()

    # "Search Facebook for John Smith".
    match = re.match(
        r"^(?:please\s+)?search\s+(.+?)\s+(?:for|about)\s+(.+)$",
        normalized,
    )

    if match:
        platform = _find_platform(match.group(1))

        if platform:
            return platform, match.group(2).strip()

    return None, None


def _find_video_files(query: str = "") -> list:
    """Scan Videos, Downloads, and Desktop folders for matching local video files."""
    import os
    from pathlib import Path

    video_exts = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
    home = Path.home()
    roots = [home / "Videos", home / "Downloads", home / "Desktop"]
    found = []
    q_low = (query or "").strip().lower()
    for r in roots:
        if not r.is_dir():
            continue
        try:
            for item in r.iterdir():
                if item.is_file() and item.suffix.lower() in video_exts:
                    if not q_low or q_low in item.name.lower():
                        found.append({"name": item.name, "path": str(item), "mtime": item.stat().st_mtime})
        except Exception:
            continue
    found.sort(key=lambda x: x["mtime"], reverse=True)
    return found[:10]


def _start_upload_flow(platform: str, filename: str = "") -> Tuple[bool, str]:
    """Begin the guided video upload and publishing workflow."""
    global _upload_state, _upload_data
    platform = _canonical(platform)
    if platform not in {"facebook", "instagram", "tiktok"}:
        return True, "Which platform would you like to upload to: Facebook, Instagram, or TikTok?"

    upload_urls = {
        "tiktok": "https://www.tiktok.com/tiktokstudio/upload",
        "instagram": "https://www.instagram.com/",
        "facebook": "https://www.facebook.com/reels/create",
    }
    _open(platform, upload_urls[platform])
    _upload_data = {
        "platform": platform,
        "file_path": "",
        "file_name": "",
        "candidates": [],
        "caption": "",
        "hashtags": "",
        "privacy": "public",
    }

    matches = _find_video_files(filename)
    if len(matches) == 1:
        _upload_data["file_path"] = matches[0]["path"]
        _upload_data["file_name"] = matches[0]["name"]
        _upload_state = "awaiting_caption"
        return True, (
            f"Opened {platform.title()} upload and selected '{matches[0]['name']}'. "
            "Please select or drop this file in the browser upload picker if prompted, and tell me what caption you would like to add."
        )
    if len(matches) > 1:
        _upload_data["candidates"] = matches[:5]
        _upload_state = "awaiting_file_choice"
        listing = "; ".join(f"{i}: {m['name']}" for i, m in enumerate(matches[:5], 1))
        return True, (
            f"Opened {platform.title()} upload. I found multiple video files: {listing}. "
            "Which number or filename would you like to upload, or say 'cancel uploading'?"
        )
    _upload_state = "awaiting_file"
    return True, (
        f"Opened {platform.title()} upload. I could not find a matching video file automatically in Videos, Downloads, or Desktop. "
        "Tell me the video filename, or select it in the browser and say 'add a caption'."
    )


def _handle_upload_turn(text: str, raw_command: str) -> Tuple[bool, str]:
    """Handle multi-turn video upload, caption, hashtag, privacy, preview, and publish confirmation."""
    global _upload_state, _upload_data

    if text in {"cancel", "cancel uploading", "cancel the post", "cancel post", "cancel upload", "don't post", "dont post", "don't post it", "stop"}:
        _upload_state = "idle"
        _upload_data = {"platform": "", "file_path": "", "file_name": "", "candidates": [], "caption": "", "hashtags": "", "privacy": "public"}
        return True, "Video upload and posting cancelled. Nothing was published."

    plat = _upload_data.get("platform") or "tiktok"
    adapter = get_adapter(plat)

    if _upload_state == "awaiting_file_choice":
        m_num = re.search(r"\b([1-5])\b", text)
        chosen = None
        cands = _upload_data.get("candidates", [])
        if m_num:
            idx = int(m_num.group(1))
            if 1 <= idx <= len(cands):
                chosen = cands[idx - 1]
        else:
            for c in cands:
                if text in c["name"].lower():
                    chosen = c
                    break
        if not chosen:
            return True, "Please say the number (1 to 5) or filename of the video you want to upload, or say 'cancel uploading'."
        _upload_data["file_path"] = chosen["path"]
        _upload_data["file_name"] = chosen["name"]
        _upload_state = "awaiting_caption"
        return True, f"Selected '{chosen['name']}'. What caption would you like for your {plat.title()} post?"

    if _upload_state == "awaiting_file":
        if "caption" in text:
            _upload_state = "awaiting_caption"
            return True, f"Okay. What caption would you like for your {plat.title()} post?"
        matches = _find_video_files(raw_command.strip())
        if not matches:
            return True, f"I couldn't find '{raw_command.strip()}' in Videos, Downloads, or Desktop. Try another filename or select the file in Chrome and say 'add a caption'."
        _upload_data["file_path"] = matches[0]["path"]
        _upload_data["file_name"] = matches[0]["name"]
        _upload_state = "awaiting_caption"
        return True, f"Found '{matches[0]['name']}'. What caption would you like to add?"

    if _upload_state == "awaiting_caption":
        cap = re.sub(r"^(?:add\s+a?\s*caption|change\s+(?:the\s+)?caption|caption\s+is)\s*[:,-]?\s*", "", raw_command, flags=re.I).strip()
        if not cap:
            return True, "Please say the caption text you want to use."
        _upload_data["caption"] = cap
        full_cap = f"{cap} {_upload_data['hashtags']}".strip()
        adapter._run_dom_social("upload_set_caption", {"caption": full_cap})
        _upload_state = "awaiting_hashtags"
        return True, f"Caption set to: '{cap}'. Would you like to add hashtags, or say 'preview my post'?"

    if _upload_state == "awaiting_hashtags":
        if any(p in text for p in ("no", "skip", "none", "preview")):
            _upload_state = "review"
        else:
            tags = re.sub(r"^(?:add\s+(?:these\s+)?hashtags?)\s*[:,-]?\s*", "", raw_command, flags=re.I).strip()
            formatted = " ".join(w if w.startswith("#") else f"#{w}" for w in tags.split() if w)
            _upload_data["hashtags"] = formatted
            full_cap = f"{_upload_data['caption']} {formatted}".strip()
            adapter._run_dom_social("upload_set_caption", {"caption": full_cap})
            _upload_state = "review"
        return True, (
            f"Post preview on {plat.title()}: File '{_upload_data['file_name'] or 'selected video'}', "
            f"Caption '{_upload_data['caption']}', Hashtags '{_upload_data['hashtags'] or 'none'}', "
            f"Privacy '{_upload_data['privacy']}'. Say 'publish this video' to publish, or 'cancel the post' to discard."
        )

    if _upload_state == "review":
        if any(p in text for p in ("publish", "yes", "post it", "confirm", "upload now", "share it")):
            _, st_res = adapter._run_dom_social("upload_check_status")
            if st_res.get("uploading"):
                return True, "The video upload is still in progress. Wait a moment and say 'publish this video' again."
            ok_pub, pub_res = adapter._run_dom_social("upload_publish")
            _upload_state = "idle"
            return ok_pub, pub_res.get("message") or ("Published and verified." if ok_pub else "I couldn't confirm the post was published.")
        if "caption" in text:
            _upload_state = "awaiting_caption"
            return True, "What should the new caption be?"
        if "hashtag" in text:
            _upload_state = "awaiting_hashtags"
            return True, "What hashtags would you like to set?"
        return True, "Say 'publish this video' to confirm publishing, 'change the caption', or 'cancel the post'."

    return False, ""


def handle_social_media_command(
    command: str,
    current_site: str = "",
) -> Tuple[bool, str]:
    """Return (handled, response) for social media commands."""

    global _message_state
    global _message_platform
    global _message_recipient
    global _message_recipient_confirmed
    global _message_draft_parts
    global _comment_state
    global _comment_draft
    global _pending_social_confirm
    global _upload_state

    raw_command = re.sub(
        r"\s+",
        " ",
        (command or "").strip(),
    )

    text = _norm(command)

    if not text:
        return False, ""

    active_platform = _canonical(current_site) or SOCIAL_STATE_MANAGER.active_platform
    if current_site and _canonical(current_site) in PLATFORMS:
        if SOCIAL_STATE_MANAGER.active_platform != _canonical(current_site):
            SOCIAL_STATE_MANAGER.set_active_platform(_canonical(current_site))
        active_platform = _canonical(current_site)

    # Helper to resolve active platform from command, state, or live Chrome tab
    def _resolve_plat() -> str:
        p = _find_platform(text) or active_platform
        if p:
            return p
        try:
            from backend import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                u = (extension_bridge.BRIDGE.get_current_url() or "").lower()
                for cand, hosts in {
                    "facebook": ("facebook.com",),
                    "instagram": ("instagram.com",),
                    "tiktok": ("tiktok.com",),
                    "youtube": ("youtube.com", "youtu.be"),
                }.items():
                    if any(h in u for h in hosts):
                        SOCIAL_STATE_MANAGER.set_active_platform(cand)
                        return cand
        except Exception:
            pass
        return ""

    # ---------------------------------------------------------
    # PENDING CONFIRMATION & GLOBAL CANCELLATION
    # ---------------------------------------------------------
    if _pending_social_confirm is not None:
        if text in {"yes", "yeah", "yep", "sure", "confirm", "do it", "go ahead", "ok", "okay", "repost it", "share it", "post it"}:
            conf = _pending_social_confirm
            _pending_social_confirm = None
            adapter = get_adapter(conf["platform"])
            if conf["action"] == "repost":
                return adapter.confirm_repost()
            return adapter.confirm_share(conf["action"])
        if text in {"no", "nope", "cancel", "cancel it", "don't post", "dont post", "don't post it", "i changed my mind", "stop", "never mind"}:
            _pending_social_confirm = None
            return True, "Cancelled. Nothing was reposted or shared."

    if text in {"cancel", "cancel it", "i changed my mind", "don't post it", "dont post it", "stop what you're doing", "stop what you are doing"}:
        did_cancel = False
        if _comment_state != "idle":
            _cancel_comment()
            did_cancel = True
        if _message_state != "idle":
            _cancel_message_flow()
            did_cancel = True
        if _upload_state != "idle":
            _upload_state = "idle"
            did_cancel = True
        if _pending_social_confirm is not None:
            _pending_social_confirm = None
            did_cancel = True
        if _scroll_active:
            _stop_auto_scroll()
            did_cancel = True
        if did_cancel:
            return True, "Cancelled the pending social media action."
        return True, "There is no pending social media action to cancel."

    # ---------------------------------------------------------
    # ACTIVE UPLOAD WORKFLOW TURN
    # ---------------------------------------------------------
    if _upload_state != "idle":
        return _handle_upload_turn(text, raw_command)

    # ---------------------------------------------------------
    # COMMENT WORKFLOW
    # ---------------------------------------------------------

    if text in {
        "cancel comment",
        "cancel the comment",
        "cancel my comment",
        "discard comment",
        "cancel commenting",
    }:
        if _comment_state != "idle":
            return _cancel_comment()

        return True, "There is no comment draft to cancel."

    if text in {
        "send comment",
        "post comment",
        "submit comment",
        "send the comment",
        "post the comment",
    } or (_comment_state == "draft_ready" and text in {"yes", "yeah", "yep", "sure", "post it", "confirm"}):
        return _send_comment()

    if text in {
        "suggest a comment",
        "suggest comment",
        "give me a comment",
        "recommend a comment",
    }:
        return _suggest_comment()

    if _comment_state in {"awaiting_text", "draft_ready"}:

        video_control_phrases = {
            "close video", "close the video", "exit video", "back to feed",
            "close player", "exit player", "close reels",
            "play", "play video", "resume", "resume video",
            "pause", "pause video", "stop video",
            "mute", "mute video", "unmute", "unmute video",
            "next", "next video", "previous", "previous video",
            "like", "like video", "unlike", "unlike video",
            "read comments", "read the comments", "what are people saying",
            "read the caption", "read the hashtags",
        }
        command_intent = (
            text in video_control_phrases
            or text.startswith((
                "open ",
                "show ",
                "go to ",
                "visit ",
                "launch ",
                "search ",
                "find ",
                "look up ",
                "close ",
                "exit ",
            ))
            or bool(re.search(
                r"\b(?:stop|disable|turn off|cancel)\s+"
                r"(?:the\s+)?(?:auto\s*[- ]?scroll|auto\s*[- ]?swipe)\b",
                text,
            ))
            or bool(re.search(
                r"\b(?:auto\s*[- ]?scroll|auto\s*[- ]?swipe|hands[- ]free mode)\b",
                text,
            ))
            or bool(re.fullmatch(
                r"(?:please\s+)?scroll\s+(?:the\s+page\s+)?"
                r"(?:every|each)\s+\d{1,4}\s*(?:seconds?|secs?|s)",
                text,
            ))
        )

        if not command_intent:
            return _type_comment(command)
        else:
            _comment_state = "idle"
            _comment_draft = ""

    # ---------------------------------------------------------
    # MESSAGE WORKFLOW (ESCAPE HATCH FOR NON-MESSAGE COMMANDS)
    # ---------------------------------------------------------
    if _message_state in {"awaiting_recipient_choice", "awaiting_recipient", "awaiting_recipient_confirmation"}:
        is_escape_cmd = (
            text in {
                "did that work", "was it successful", "did that work", "what did you just do",
                "what did you do", "last action", "scroll down", "scroll up", "go back", "go forward",
                "mute", "unmute", "play", "pause", "resume", "stop", "next", "previous",
                "like", "unlike", "repost", "undo repost", "read the caption", "read the hashtags",
                "read the comments", "read my latest messages",
            }
            or bool(re.match(r"^(?:open|show|go to|switch to|launch|visit|mute|unmute|play|pause|next|previous|like|unlike|repost|scroll|read\s+the)\b", text))
        )
        if is_escape_cmd and not any(w in text for w in ("message", "messages", "inbox", "dm", "recipient")):
            _message_state = "idle"
            _message_draft_parts = []
            _message_recipient = ""
            _message_recipient_confirmed = False

    if text in {
        "cancel message",
        "cancel messaging",
        "cancel draft",
        "discard message",
    }:
        if _message_state != "idle":
            return _cancel_message_flow()

        return False, ""

    if text in {
        "send message",
        "send the message",
        "send it",
        "send this message",
    }:
        if _message_state != "idle":
            return _send_draft()

        if text != "send it":
            return True, (
                "There is no message draft ready to send."
            )

    if _message_state == "awaiting_recipient_choice":

        choice = re.fullmatch(
            r"(?:select|choose|open|number)?\s*"
            r"(?:number\s*)?([123])(?:st|nd|rd)?",
            text,
        )

        if choice:

            index = int(choice.group(1))
            dom = _browser_dom()

            if dom is None:
                return True, (
                    "Browser automation helper is missing. "
                    "Nothing was selected."
                )

            try:
                _message_recipient = (
                    dom.select_recent_recipient(
                        _message_platform,
                        index,
                    )
                )

                _message_recipient_confirmed = True
                _message_state = "awaiting_text"

                return True, (
                    f"Selected conversation {index}: "
                    f"{_message_recipient}. "
                    "The message box is focused. "
                    "Tell me what you want to send. "
                    "Say 'stop' when you finish dictating, "
                    "then say 'send message' to send or "
                    "'cancel message' to discard."
                )

            except Exception as error:
                return True, (
                    f"I could not select conversation {index}: {error}. "
                    "Say 'select 1', 'select 2', or 'select 3', "
                    "or say the recipient's full name."
                )

        if text in {
            "cancel message",
            "cancel messaging",
            "cancel draft",
            "discard message",
        }:
            return _cancel_message_flow()

        choices = {
            "1": 1,
            "2": 2,
            "3": 3,
            "select one": 1,
            "select two": 2,
            "select three": 3,
            "choose one": 1,
            "choose two": 2,
            "choose three": 3,
        }

        if text in choices:
            return handle_social_media_command(
                f"select {choices[text]}",
                current_site,
            )

        recipient = _extract_recipient_name(command)

        if (
            recipient
            and recipient.lower() not in {
                "message",
                "messages",
                "someone",
            }
            and not text.startswith((
                "open ",
                "show ",
                "search ",
            ))
        ):
            _message_recipient = recipient

            selected = _select_recipient_in_inbox(
                _message_platform,
                recipient,
            )

            if selected:
                _message_state = "awaiting_recipient_confirmation"

                return True, (
                    f"I opened a result for {recipient}. "
                    "Check the conversation header, then say "
                    "'confirm recipient'."
                )

        return True, (
            "Say 'select 1', 'select 2', or 'select 3', "
            "say the recipient's full name, "
            "or say 'cancel message'."
        )

    if _message_state == "awaiting_recipient":

        if re.search(
            r"\b(?:open|show|go to)\s+"
            r"(?:(?:the|my)\s+)?"
            r"(?:message|messages|messaging|inbox)(?:\s+box)?\b",
            text,
        ):
            return True, (
                "The message inbox is already open. "
                "Please say only the recipient's name, "
                "or say 'cancel message'."
            )

        platform = _find_platform(text)

        if platform and re.fullmatch(
            r"(?:open|go to|visit|launch)\s+.+",
            text,
        ):
            return True, (
                "Please say the recipient's name, "
                "or say 'cancel message'."
            )

        recipient = _extract_recipient_name(command)

        if not recipient or recipient.lower() in {
            "message",
            "messages",
            "the message",
            "someone",
        }:
            return True, (
                "I could not identify the recipient's name. "
                "Please say the person's name, "
                "or say 'cancel message'."
            )

        _message_recipient = recipient
        _message_recipient_confirmed = False

        selected = _select_recipient_in_inbox(
            _message_platform,
            recipient,
        )

        _message_state = "awaiting_recipient_confirmation"

        if selected:
            return True, (
                f"I searched the {_message_platform.title()} "
                f"message inbox for {recipient} and attempted "
                "to open the first result. "
                "I cannot verify the person's identity automatically. "
                "Check the visible conversation. "
                "If it is correct, say 'confirm recipient'. "
                "If it is wrong, say 'no, choose again'."
            )

        return True, (
            f"I captured the recipient name {recipient}, "
            "but could not select a conversation automatically. "
            "Please select the correct chat and message composer "
            "manually, then say 'confirm recipient'. "
            "Or say 'cancel message'."
        )

    if _message_state == "awaiting_recipient_confirmation":

        if text in {
            "confirm recipient",
            "confirm the recipient",
            "confirm visible conversation",
            "confirm the visible conversation",
            "yes",
            "yes correct",
            "correct",
            "that's correct",
            "that is correct",
            "right person",
        }:

            _message_recipient_confirmed = True
            _message_state = "awaiting_text"

            focused = _click_message_ui(
                _message_platform,
                "composer",
            )

            if not focused:
                return True, (
                    f"Recipient confirmed as {_message_recipient}. "
                    "Click the message box in the visible conversation, "
                    "then dictate the message. "
                    "I will not send it until you say 'send message'."
                )

            return True, (
                f"Recipient confirmed as {_message_recipient}. "
                "The message box is focused. "
                "Please dictate the message; I will keep it as a draft "
                "until you say 'send message'."
            )

        if text in {
            "no",
            "no choose again",
            "choose again",
            "wrong person",
            "not correct",
            "incorrect",
            "no that's wrong",
            "no that is wrong",
        }:

            _message_recipient = ""
            _message_recipient_confirmed = False
            _message_state = "awaiting_recipient"

            return True, (
                "Okay. Say the correct recipient's name only, "
                "and I will search the current platform's "
                "message inbox again."
            )

        return True, (
            "Please check the visible conversation. "
            "Say 'confirm recipient' if it is the correct person, "
            "'no, choose again' if it is wrong, "
            "or 'cancel message'."
        )

    if _message_state in {"awaiting_text", "draft_ready"}:

        if text in {
            "stop",
            "stop dictation",
            "finish message",
            "done dictating",
            "that's all",
            "that is all",
        }:

            if not _message_draft_parts:
                return True, (
                    "I have not captured any message text yet. "
                    "Please dictate the message, then say 'stop'."
                )

            _message_state = "draft_ready"

            return True, (
                "Dictation stopped. Your message is still a draft. "
                "Say 'send message' to send it, "
                "or 'cancel message' to discard it."
            )

        if text.startswith((
            "open ",
            "search ",
            "find ",
            "cancel ",
        )):
            return True, (
                "You are in message-drafting mode. "
                "Dictate the message, say 'stop' when finished, "
                "then say 'send message' or 'cancel message'."
            )

        return _type_message_text(command)

    # ---------------------------------------------------------
    # AUTO-SCROLL
    # ---------------------------------------------------------

    if re.search(
        r"\b(stop|disable|turn off|cancel)\s+"
        r"(?:the\s+)?(?:auto\s*[- ]?scroll|auto\s*[- ]?swipe)\b",
        text,
    ):
        return _stop_auto_scroll()

    if re.search(
        r"\b(auto\s*[- ]?scroll|auto\s*[- ]?swipe|hands[- ]free mode)\b",
        text,
    ):
        if re.search(
            r"\b(enable|start|turn on|activate|scroll|auto\s*[- ]?swipe|hands[- ]free mode)\b",
            text,
        ):
            match = re.search(
                r"\b(?:every|each|per)\s+(\d{1,4})\s*"
                r"(?:seconds?|secs?|s)\b",
                text,
            )

            return _start_auto_scroll(
                int(match.group(1)) if match else 10
            )

        if text in {
            "auto scroll",
            "auto-scroll",
            "auto swipe",
        }:
            return _start_auto_scroll(10)

    match = re.fullmatch(
        r"(?:please\s+)?scroll\s+(?:the\s+page\s+)?"
        r"(?:every|each)\s+(\d{1,4})\s*"
        r"(?:seconds?|secs?|s)",
        text,
    )

    if match:
        return _start_auto_scroll(int(match.group(1)))

    # ---------------------------------------------------------
    # MESSAGE INBOX NAVIGATION
    # ---------------------------------------------------------

    recipient_match = re.match(
        r"^(?:open|show|read)\s+(?:the\s+)?messages?\s+"
        r"(?:of|for|with|from)\s+(.+)$",
        raw_command,
        flags=re.IGNORECASE,
    )

    if recipient_match:

        remainder = recipient_match.group(1).strip()

        platform = (
            _find_platform(remainder)
            or active_platform
        )

        recipient = remainder

        if platform in PLATFORMS:

            for name in _PLATFORM_NAMES:

                recipient = re.sub(
                    r"\s+(?:on|in)\s+"
                    + re.escape(name)
                    + r"\s*$",
                    "",
                    recipient,
                    flags=re.IGNORECASE,
                ).strip()

                recipient = re.sub(
                    r"\s+"
                    + re.escape(name)
                    + r"\s*$",
                    "",
                    recipient,
                    flags=re.IGNORECASE,
                ).strip()

        if platform not in PLATFORMS:
            return True, (
                "Which social media platform should I use "
                "for this conversation?"
            )

        if not recipient:
            return True, "Please say the person's name."

        return _begin_message_flow(platform, recipient)

    open_message_box = re.search(
        r"\b(?:open|show|go to)\s+"
        r"(?:(?:the|my)\s+)?"
        r"(?:message|messages|messaging|inbox)(?:\s+box)?\b",
        text,
    )

    if open_message_box:

        platform = (
            _find_platform(text)
            or active_platform
        )

        if platform not in PLATFORMS:
            return True, (
                "Which social media platform should I open messages on?"
            )

        return _begin_message_flow(platform)

    recipient_match = re.match(
        r"^(?:open|show|message|dm)\s+(.+?)\s+"
        r"(?:on|in)\s+"
        r"(facebook|instagram|tiktok|twitter|x|linkedin|snapchat|pinterest|reddit|whatsapp|web whatsapp|whatsapp web)$",
        raw_command,
        flags=re.IGNORECASE,
    )

    if recipient_match:

        recipient = recipient_match.group(1).strip()
        platform = _find_platform(recipient_match.group(2))

        if platform:
            return _begin_message_flow(
                platform,
                recipient,
            )

    # ---------------------------------------------------------
    # PLATFORM OPENING AND SWITCHING (CATEGORY A)
    # ---------------------------------------------------------

    # 1. "Switch to Instagram", "Change platform to YouTube", "Switch to Facebook", "Move to TikTok"
    switch_match = re.match(
        r"^(?:please\s+)?(?:switch\s+(?:to\s+)?(?:platform\s+)?|change\s+(?:platform\s+to\s+|to\s+)|move\s+to\s+)(.+)$",
        text,
    )
    if switch_match:
        target = re.sub(r"\b(?:website|web site|site|page|app|platform)$", "", switch_match.group(1)).strip()
        new_platform = _find_platform(target)
        if new_platform and new_platform in PLATFORMS:
            adapter = get_adapter(new_platform)
            return adapter.open_home()

    # 2. "Open Facebook", "Launch Instagram", "Go to YouTube", "Visit TikTok", "Open FB", "Open Insta"
    open_match = re.match(
        r"^(?:please\s+)?(?:open|go to|visit|launch)\s+(.+)$",
        text,
    )
    if open_match:
        target = re.sub(r"\b(?:website|web site|site|page|app|platform)$", "", open_match.group(1)).strip()
        matched_plat = _find_platform(target)
        if (
            matched_plat
            and matched_plat in PLATFORMS
            and not any(w in text for w in ("video", "reel", "short", "for you", "foryou", "comment", "message", "inbox", "dm", "post", "sound"))
        ):
            adapter = get_adapter(matched_plat)
            return adapter.open_home()

    # 3. Direct Nepali platform open
    ne_open_match = re.match(r"^(.+?)\s*(?:खोल्नुहोस्|मा जानुहोस्|सुरु गर|खोल)$", raw_command.strip())
    if ne_open_match:
        matched_plat = _find_platform(ne_open_match.group(1))
        if matched_plat and matched_plat in PLATFORMS:
            adapter = get_adapter(matched_plat)
            return adapter.open_home()

    # ---------------------------------------------------------
    # OFFICIAL LOGIN
    # ---------------------------------------------------------

    login_match = re.search(
        r"\b(?:login|log in|sign in)\s+(?:to|on|with)\s+(.+)$",
        text,
    )
    if login_match:
        plat = _find_platform(login_match.group(1))
        if plat and plat in PLATFORMS:
            login_url = PLATFORMS[plat].get("login", "")
            handled, error = _open(plat, login_url)
            return handled, error or f"Opening the official {plat.title()} login page. Please complete sign-in yourself."

    # ---------------------------------------------------------
    # PLATFORM SEARCH (CATEGORY B)
    # ---------------------------------------------------------

    # 1. Combined navigation + search: "open youtube and search python"
    combined = re.match(
        r"^(?:please\s+)?(?:open|go to|visit|launch)\s+(.+?)\s+(?:and\s+)?(?:then\s+)?(?:search|find|look\s+up)\s+(?:for\s+)?(.+)$",
        text,
    )
    if combined:
        p = _find_platform(combined.group(1))
        q = combined.group(2).strip()
        if p and q and p in PLATFORMS:
            adapter = get_adapter(p)
            return adapter.search(q)

    # 2. Explicit search with named platform:
    # "search Balen Shah on Facebook", "search Instagram for Bibek", "search Python on YouTube"
    explicit_plat, explicit_q = _extract_search_query_on_platform(text)
    if explicit_plat and explicit_plat in PLATFORMS and explicit_q:
        adapter = get_adapter(explicit_plat)
        return adapter.search(explicit_q)

    # Search for videos/reels on a named platform: "search for reels on facebook", "search travel videos on tiktok"
    if (
        re.search(r"\b(?:search|find|look up)\b", text)
        and re.search(r"\b(?:reels?|rails|videos?|watch video)\b", text)
    ):
        p, q = _extract_search_query_on_platform(text)
        if p and q and p in PLATFORMS:
            q = re.sub(r"^(?:for|about)\s+", "", q).strip()
            adapter = get_adapter(p)
            return adapter.search(q)

    # ---------------------------------------------------------
    # UPLOAD & POSTING ENTRY POINTS
    # ---------------------------------------------------------
    m_up_plat = re.search(
        r"\b(?:upload|post)\s+(?:a\s+video|this(?:\s+video)?)\s+(?:on|to|in)\s+(facebook|instagram|tiktok)\b",
        text,
    )
    if m_up_plat or text in {"upload a video", "upload video", "post a video", "post this video"}:
        target_p = m_up_plat.group(1) if m_up_plat else _resolve_plat()
        return _start_upload_flow(target_p)

    # ---------------------------------------------------------
    # CONTEXTUAL COMMANDS (UNDO, REPEAT, STATUS, READ AGAIN)
    # ---------------------------------------------------------
    if text in {"what did you just do", "what did you do", "last action"}:
        st = SOCIAL_STATE_MANAGER.state
        if not st.last_action:
            return True, "I haven't performed a social media action in this session yet."
        v_txt = "verified" if st.last_action_verified else "unverified"
        return True, f"My last action was {st.last_action} ({v_txt})."

    if text in {"did it work", "was it successful", "did that work"}:
        st = SOCIAL_STATE_MANAGER.state
        if not st.last_action:
            return True, "No recent social media action has been executed."
        if st.last_action_verified:
            return True, f"Yes, {st.last_action} was verified on the page."
        return True, f"I could not verify that {st.last_action} succeeded."

    if text in {"read that again", "say that again", "repeat that"}:
        info = SOCIAL_STATE_MANAGER.state.last_spoken_info
        return True, info or "There is no recent caption or comment to read again."

    if text in {"undo that", "undo that if possible", "undo last action", "undo"}:
        plat = _resolve_plat()
        rev = SOCIAL_STATE_MANAGER.state.last_reversible_action
        if not plat or not rev:
            return True, "There is no verified reversible social media action to undo."
        adapter = get_adapter(plat)
        if rev == "like":
            return adapter.unlike_video()
        if rev == "unlike":
            return adapter.like_video()
        if rev == "follow":
            return adapter.unfollow_creator()
        if rev == "unfollow":
            return adapter.follow_creator()
        if rev == "save":
            return adapter.unsave_content()
        if rev == "unsave":
            return adapter.save_content()
        if rev == "repost":
            return adapter.undo_repost()
        return True, f"Cannot automatically undo '{rev}'."

    if text in {"do the same on the next one", "same on the next one", "do the same on next video"}:
        plat = _resolve_plat()
        rev = SOCIAL_STATE_MANAGER.state.last_reversible_action
        if not plat:
            return True, AMBIGUITY_PROMPT
        if not rev:
            return True, "There is no previous action to repeat on the next video."
        adapter = get_adapter(plat)
        ok_nav, msg_nav = adapter.next_video()
        if not ok_nav:
            return False, msg_nav
        time.sleep(0.6)
        if rev == "like":
            ok_act, msg_act = adapter.like_video()
        elif rev == "save":
            ok_act, msg_act = adapter.save_content()
        elif rev == "follow":
            ok_act, msg_act = adapter.follow_creator()
        elif rev == "repost":
            ok_act, msg_act = adapter.request_repost()
        else:
            return True, f"{msg_nav} Repeated action '{rev}' is not supported."
        return ok_act, f"{msg_nav} {msg_act}"

    # ---------------------------------------------------------
    # PROFILE, NAVIGATION, SCROLLING & HASHTAG SEARCH
    # ---------------------------------------------------------
    if text in {"go back", "navigate back", "back"}:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).go_back()

    if text in {"go forward", "navigate forward", "forward"}:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).go_forward()

    if text in {"scroll down", "scroll down the page", "page down"}:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).scroll("down")

    if text in {"scroll up", "scroll up the page", "page up"}:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).scroll("up")

    if text in {
        "find this creator", "open their profile", "open the account",
        "open creator profile", "open profile", "show me more from them",
        "go to their profile", "view profile",
    }:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).open_profile()

    if text in {"go to my instagram feed", "instagram feed", "go home", "return to feed", "back to home"}:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).open_home()

    m_hashtag = re.search(r"^(?:search|find)\s+(?:hashtags?\s+)?#([a-z0-9_]+)", text) or re.search(r"^(?:search|find)\s+hashtag\s+([a-z0-9_]+)", text)
    if m_hashtag:
        plat = _resolve_plat()
        if plat:
            return get_adapter(plat).search_hashtags(m_hashtag.group(1))

    # ---------------------------------------------------------
    # REPOST & SHARE (STRICTLY SEPARATED + CONFIRMATION)
    # ---------------------------------------------------------
    if text in {"has this already been reposted", "is this reposted", "check repost status", "did i repost this", "check whether i reposted this"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).check_repost_status()

    if text in {"undo my repost", "remove my repost", "undo repost", "unrepost"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).undo_repost()

    if re.search(r"\b(?:repost\s+(?:the\s+)?next\s+(?:one|video|post|reel))\b", text):
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        adapter = get_adapter(plat)
        ok_nav, msg_nav = adapter.next_video()
        if not ok_nav:
            return False, msg_nav
        time.sleep(0.5)
        ok_rep, msg_rep = adapter.request_repost()
        return ok_rep, f"{msg_nav} {msg_rep}"

    if text in {"repost this", "repost this video", "repost this post", "repost this one", "repost"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).request_repost()

    if text in {"share this to my feed", "share to feed", "share to my feed", "share this with my followers"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).request_share("share_to_feed")

    if text in {"share this to my story", "share to story", "put this on my story", "share to my story"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).request_share("share_to_story")

    if text in {"send this video to someone", "send this to someone", "share with a friend"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).request_share("send_to_someone")

    if text in {"copy the link", "copy link", "copy video link", "copy post link"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).copy_link()

    if text in {"share this video", "share this post", "share this", "share"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).confirm_share("share_menu")

    # ---------------------------------------------------------
    # FOLLOW / UNFOLLOW & SAVE / UNSAVE
    # ---------------------------------------------------------
    if text in {"follow this creator", "follow them", "let's follow this person", "lets follow this person", "follow this account", "follow"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).follow_creator()

    if text in {"unfollow this account", "unfollow this creator", "unfollow them", "unfollow"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).unfollow_creator()

    if text in {"am i following them", "check follow status", "is followed"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).get_follow_status()

    if text in {"save this video", "save this one too", "save this post", "save this", "bookmark this"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).save_content()

    if (
        text in {"remove this from saved videos", "remove this video from saved items", "unsave this", "remove from saved", "unbookmark this"}
        or re.search(r"\bremove\s+(?:this(?:\s+video|\s+post)?|it)\s+from\s+saved(?:\s+(?:videos|items|posts))?\b", text)
    ):
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).unsave_content()

    # ---------------------------------------------------------
    # CAPTIONS, DESCRIPTIONS, HASHTAGS & COMMENTS
    # ---------------------------------------------------------
    if text in {"read the caption", "what is the caption", "read caption", "read what they wrote"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).read_video_info("caption")

    if text in {"read the description", "read description", "tell me what this video is about", "what is this video about"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).read_video_info("about")

    if text in {"read the hashtags", "read hashtags", "what are the hashtags"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).read_video_info("hashtags")

    if text in {"read the comments", "read comments", "what are people saying"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        return get_adapter(plat).read_comments()

    m_reply_idx = re.search(r"\breply\s+to\s+(?:the\s+)?(first|second|third|1st|2nd|3rd|\d+)\s+comment\b", text)
    if m_reply_idx or text in {"reply to that comment", "reply to this comment"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        idx_map = {"first": 1, "1st": 1, "1": 1, "second": 2, "2nd": 2, "2": 2, "third": 3, "3rd": 3, "3": 3}
        idx = idx_map.get(m_reply_idx.group(1), 1) if m_reply_idx else 1
        return get_adapter(plat).reply_to_comment(idx)

    m_inline_comment = re.match(
        r"^(?:comment|write a comment saying|tell them)\s*[:,]?\s+(.+)$",
        raw_command.strip(),
        flags=re.I,
    )
    if m_inline_comment and not any(text.startswith(p) for p in ("comment on", "comment box", "comment section")):
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        c_text = m_inline_comment.group(1).strip()
        _comment_platform = plat
        _comment_draft = ""
        return _type_comment(c_text)

    if text in {"write something nice"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        _comment_platform = plat
        _comment_draft = ""
        return _type_comment("Great content, keep it up!")

    # ---------------------------------------------------------
    # DIRECT MESSAGING ENHANCEMENTS (READ LATEST & INLINE TELL)
    # ---------------------------------------------------------
    if text in {"read my latest messages", "read latest messages", "read messages", "read the messages"}:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        ok, res = get_adapter(plat)._run_dom_social("inbox_read_messages")
        return ok, res.get("message") or "Could not read messages in this conversation."

    m_tell = re.match(r"^tell\s+([a-z0-9_.\s]{2,35}?)\s+(?:that\s+)?(i\s+.+|we\s+.+|please\s+.+|let.+|thank.+|sorry.+|hello.+|hi\b.+)$", raw_command.strip(), flags=re.I)
    if m_tell:
        plat = _resolve_plat()
        if not plat:
            return True, AMBIGUITY_PROMPT
        rec_name = m_tell.group(1).strip()
        msg_body = m_tell.group(2).strip()
        ok_b, msg_b = _begin_message_flow(plat, rec_name)
        if _message_state == "awaiting_recipient_confirmation":
            _message_draft_parts = [msg_body]
            return True, f"{msg_b} I also noted your draft: '{msg_body}'."
        return ok_b, msg_b

    # 3. Contextual search on currently active platform:
    # When Facebook is active: "search Balen Shah", "find Balen Shah", "look up Balen Shah"
    # When Instagram is active: "search Bibek", "find photography"
    # When YouTube is active: "search Python", "find Python tutorials"
    # When TikTok is active: "search travel videos", "find comedy"
    # (Only runs if active_platform is established and command is not an explicit web search instruction)
    if active_platform and active_platform in PLATFORMS:
        m_generic_search = re.match(r"^(?:please\s+)?(?:search(?:\s+for)?|find|look\s+up)\s+(.+)$", text)
        if m_generic_search:
            q_cand = m_generic_search.group(1).strip()
            # Do not intercept if user is trying to find a video control or web search
            skip_terms = (
                "google", "the web", "web", "internet", "official website",
                "next video", "previous video", "more results", "similar websites",
            )
            if not any(q_cand.startswith(term) for term in skip_terms):
                adapter = get_adapter(active_platform)
                return adapter.search(q_cand)

    # ---------------------------------------------------------
    # VIDEO VOICE CONTROLS & AMBIGUITY ROUTING (CATEGORIES C–G)
    # ---------------------------------------------------------

    platform_in_command = _find_platform(text)
    video_platform = platform_in_command or active_platform

    # If no platform was explicitly mentioned and active_platform is unset, detect from current active Chrome tab
    if not video_platform:
        try:
            from backend import extension_bridge
            if extension_bridge.BRIDGE.is_connected():
                current_tab_url = (extension_bridge.BRIDGE.get_current_url() or "").lower()
                for p, hosts in {
                    "facebook": ("facebook.com",),
                    "instagram": ("instagram.com",),
                    "tiktok": ("tiktok.com",),
                    "youtube": ("youtube.com", "youtu.be"),
                }.items():
                    if any(h in current_tab_url for h in hosts):
                        video_platform = p
                        active_platform = p
                        SOCIAL_STATE_MANAGER.set_active_platform(p)
                        break
        except Exception:
            pass

    # Negation guard for video actions
    if re.search(r"\b(?:do\s+not|don'?t|never)\s+(?:mute|unmute|play|pause|stop|like|unlike)\b", text):
        return True, "Understood, I will not modify video playback or audio."

    # Compound video command handling (e.g. "go to the next video and mute it", "next video and mute it")
    m_compound = re.match(
        r"^(?:go\s+to\s+)?(?:the\s+)?(next|previous|prev)\s+(?:video|reel|short)?\s+and\s+(mute|unmute|pause|stop)(?:\s+(?:it|the\s+video|video))?$",
        text,
        re.I
    )
    if m_compound:
        if not video_platform or video_platform not in PLATFORMS:
            return True, AMBIGUITY_PROMPT
        nav_dir = "next_video" if m_compound.group(1).lower() == "next" else "previous_video"
        sec_action = m_compound.group(2).lower()
        adapter = get_adapter(video_platform)
        ok_nav, msg_nav = adapter.next_video() if nav_dir == "next_video" else adapter.previous_video()
        if not ok_nav:
            return False, msg_nav
        if sec_action == "mute":
            ok_sec, msg_sec = adapter.mute()
        elif sec_action == "unmute":
            ok_sec, msg_sec = adapter.unmute()
        elif sec_action in {"pause", "stop"}:
            ok_sec, msg_sec = adapter.stop() if hasattr(adapter, "stop") else adapter.pause()
        else:
            ok_sec, msg_sec = True, ""
        return True, f"{msg_nav} and {sec_action}d sound."

    is_video_cmd = False
    action_type = None

    # Category C: Open video / reels / shorts / feed
    if (
        text in {
            "first video", "the first video", "open first video", "play first video",
            "play the first video", "open the first video", "open the video",
            "open video", "watch video", "show me videos",
            "open the first reels", "open first reels", "play the first reels", "play first reels",
            "open the first reel", "play the first reel", "first reel",
            "open reels", "watch reels", "show reels", "start reels", "reels",
            "show me facebook reels", "show me instagram reels", "show me tiktok for you",
            "facebook reels", "instagram reels", "reels on facebook", "reels on instagram",
            "youtube shorts", "open shorts", "watch shorts", "show shorts", "shorts",
            "tiktok for you", "tiktok for you page", "tiktok foryou", "open tiktok video",
            "भिडियो खोल्नुहोस्", "रिल्स खोल्नुहोस्", "सर्ट्स खोल्नुहोस्",
        }
        or re.search(r"\b(?:open|show(?:\s+me)?|watch)\s+(?:the\s+)?(?:first\s+)?(?:facebook|instagram|youtube|tiktok)?\s*(?:videos?|reels?|shorts?|for\s+you)(?:\s+video)?\b", text)
        or re.search(r"\bplay\s+(?:the\s+)?(?:first)\s+(?:videos?|reels?|shorts?)\b", text)
        or re.search(r"\b(?:reels?|shorts?)\s+(?:on|in)\s+(?:facebook|instagram|youtube|tiktok)\b", text)
        or re.search(r"\b(?:videos?)\s+(?:on|in)\s+(?:facebook|instagram|youtube|tiktok)\b", text)
    ):
        is_video_cmd = True
        action_type = "open_video"

    # Category D: Play / Resume
    elif (
        text in {
            "play", "play video", "play the video", "play current video",
            "resume", "resume video", "resume the video",
            "continue playing", "start video", "restart video", "replay video",
            "भिडियो चलाउनुहोस्", "भिडियो प्ले गर", "चलाउ",
        }
        or re.search(r"\b(?:play|resume|restart)(?!\s+(?:the\s+|this\s+)?(?:next|previous|prev|last|first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|\d+))(?:\s+(?:the\s+|this\s+|current\s+)?(?:video|reel|short|it|playback))?\b", text)
    ):
        is_video_cmd = True
        action_type = "play"

    # Category D: Pause / Stop / Freeze
    elif (
        text in {
            "pause", "pause video", "pause the video", "pause current video",
            "freeze video", "hold video",
            "stop", "stop video", "stop the video", "stop playback",
            "stop playing this video", "stop playing the video", "stop playing video", "stop playing",
            "भिडियो रोक्नुहोस्", "पज गर",
        }
        or re.search(r"\b(?:pause|freeze|stop)(?:\s+(?:the\s+|this\s+|current\s+)?(?:video|reel|short|it|playback|playing))?\b", text)
    ):
        is_video_cmd = True
        action_type = "stop" if "stop" in text else "pause"

    # Category E: Unmute / Sound On (Evaluated before Mute to avoid prefix collision)
    elif (
        text in {
            "unmute", "unmute video", "unmute the video", "unmute current video",
            "turn on sound", "turn on the sound", "turn sound on", "turn the sound on",
            "enable sound", "enable the sound", "enable audio", "enable the audio", "enable video audio",
            "turn on audio", "turn on the audio", "turn audio on", "unmute audio",
            "i want to hear the video", "hear the video", "let me hear the video", "hear video",
            "sound on", "audio on",
            "आवाज खोल्नुहोस्", "अनम्यूट गर", "भिडियोको आवाज खोल", "आवाज अन गर",
        }
        or re.search(r"\b(?:unmute)(?:\s+(?:the|this|current)?)?(?:\s+video|\s+audio)?\b", text)
        or re.search(r"\b(?:turn\s+on|enable)\s+(?:the\s+)?(?:sound|audio)(?:\s+(?:on|for)?\s*(?:the\s+)?video)?\b", text)
        or re.search(r"\bturn\s+(?:the\s+)?(?:sound|audio)\s+on\b", text)
        or re.search(r"\b(?:hear|listen\s+to)\s+(?:the\s+)?(?:video|audio|sound)\b", text)
        or re.search(r"\b(?:sound|audio)\s+on\b", text)
    ):
        is_video_cmd = True
        action_type = "unmute"

    # Category E: Mute / Sound Off
    elif (
        text in {
            "mute", "mute video", "mute the video", "mute current video",
            "turn off sound", "turn off the sound", "turn sound off", "turn the sound off",
            "silence video", "silence the video", "turn off audio", "turn off the audio", "turn audio off",
            "mute audio", "disable sound", "disable audio",
            "sound off", "audio off",
            "आवाज बन्द गर्नुहोस्", "म्यूट गर", "भिडियो म्यूट गर", "आवाज अफ गर",
        }
        or re.search(r"\b(?:mute)(?:\s+(?:the|this|current)?)?(?:\s+video|\s+audio)?\b", text)
        or re.search(r"\b(?:turn\s+off|disable|silence)\s+(?:the\s+)?(?:sound|audio)(?:\s+(?:on|for)?\s*(?:the\s+)?video)?\b", text)
        or re.search(r"\bturn\s+(?:the\s+)?(?:sound|audio)\s+off\b", text)
        or re.search(r"\bsilence\s+(?:the\s+)?video\b", text)
        or re.search(r"\b(?:sound|audio)\s+off\b", text)
    ):
        is_video_cmd = True
        action_type = "mute"

    # Category E: Audio Status
    elif text in {
        "video still unmuted", "is the video still unmuted", "check video sound",
        "sound status", "audio status", "check sound status", "is video muted",
        "check audio", "what is the sound status",
    }:
        is_video_cmd = True
        action_type = "audio_status"

    # Category E: Volume Up
    elif re.search(r"\b(?:increase (?:the )?(?:sound|volume)|turn (?:the )?volume up|volume up|louder|raise (?:the )?volume)\b", text):
        is_video_cmd = True
        action_type = "volume_up"

    # Category E: Volume Down
    elif re.search(r"\b(?:decrease (?:the )?(?:sound|volume)|turn (?:the )?volume down|volume down|quieter|lower (?:the )?volume)\b", text):
        is_video_cmd = True
        action_type = "volume_down"

    # Category E: Toggle Audio
    elif re.search(r"\b(?:toggle (?:the )?(?:video )?sound|toggle mute|mute\s*/\s*unmute|mute(?:\s+or)?\s+unmute(?: the video)?|switch (?:the )?video sound)\b", text):
        is_video_cmd = True
        action_type = "toggle_audio"

    # Category F: Next Video
    elif (
        text in {
            "next video", "next reel", "next shorts", "next short", "skip video",
            "next", "play next video", "show next video", "go to next video", "go to next reel",
            "swipe up", "next tiktok", "skip", "skip this one", "another video",
            "show me the next one", "this is boring next", "next one",
            "अर्को भिडियो देखाउनुहोस्", "अर्को भिडियो चलाउ", "अर्को रिल देखाउ",
        }
        or re.search(r"\b(next|skip)\s+(?:video|reel|shorts?|tiktok|one)\b", text)
        or re.search(r"\bgo\s+to\s+(?:the\s+)?next\s+(?:video|reel|short|one)\b", text)
    ):
        is_video_cmd = True
        action_type = "next_video"

    # Category F: Previous Video
    elif (
        text in {
            "previous video", "previous reel", "previous short", "previous shorts",
            "go back video", "previous", "play previous video", "watch previous video",
            "show me the previous video", "previous one",
            "go to last video", "go back to previous reel", "go back to previous video",
            "go to previous reel", "go to previous video",
            "swipe down", "previous tiktok",
            "अघिल्लो भिडियो देखाउनुहोस्", "अघिल्लो भिडियो चलाउ",
        }
        or re.search(r"\b(previous|prev|back|last)\s+(?:video|reel|shorts?|tiktok|one)\b", text)
        or re.search(r"\bgo\s+back\s+to\s+(?:the\s+)?previous\s+(?:video|reel|short|one)\b", text)
        or re.search(r"\bgo\s+to\s+(?:the\s+)?previous\s+(?:video|reel|short|one)\b", text)
    ):
        is_video_cmd = True
        action_type = "previous_video"

    # Category G: Like Video (Must inspect state and never unlike if already liked)
    elif (
        text in {
            "like this video", "like video", "like the video", "hit like", "thumbs up",
            "like this post", "like post", "like the post", "like this reel", "like reel",
            "like this one", "give it a like", "i like this one", "double tap this", "like",
            "double tap", "heart video", "heart this video", "heart this reel",
            "भिडियो लाइक गर्नुहोस्", "लाइक गर", "यो भिडियो लाइक गरिदेउ", "हार्ट देऊ",
        }
        or re.search(r"\b(?:like(?: this| the)?\s+(?:video|reel|short|post|one)|like this|like the post|like post|thumbs up|heart video|double tap(?:\s+this)?)\b", text)
    ):
        is_video_cmd = True
        action_type = "like"

    # Category G: Unlike Video (Must inspect state and never like if already unliked)
    elif (
        text in {
            "unlike video", "unlike the video", "unlike this video", "remove like",
            "take back like", "remove thumbs up", "unlike post", "unlike reel",
            "unlike this", "unlike",
            "dislike video", "dislike the video",
        }
        or re.search(r"\b(?:unlike(?: this| the)?\s+(?:video|reel|short|post|one)|unlike this|unlike post|remove like|take back like|remove thumbs up)\b", text)
    ):
        is_video_cmd = True
        action_type = "unlike"

    # Category G: Check Like Status
    elif text in {
        "check like status", "is this video liked", "did i like this video",
        "check if i liked this", "did i like this",
        "like status", "is this liked", "is this already liked", "is video liked", "check like",
    }:
        is_video_cmd = True
        action_type = "like_status"

    # Category G: Read Video Title
    elif text in {
        "what is the video title", "read video title", "video title",
        "tell me the video title", "what is this video called", "what's the video title",
    }:
        is_video_cmd = True
        action_type = "video_title"

    # Category G: Comments
    elif (
        text in {
            "comment on this", "comment on this post", "comment on this video",
            "comment this post", "comment this video", "open comments", "open comment",
            "open comment box", "open the comment box", "comment box", "comment on post",
            "comment on video", "show comments", "read comments", "view comments",
            "कमेन्ट बक्स खोल्नुहोस्", "कमेन्ट लेख्नुहोस्",
        }
        or re.search(r"\b(?:open|show|view|read)\s+(?:(?:the|my)\s+)?(?:comment\s+box|comments?|comment\s+section)\b", text)
    ):
        is_video_cmd = True
        action_type = "comments"

    # Category G: Close Video
    elif text in {
        "close video", "close the video", "exit video", "back to feed",
        "close player", "exit player", "close reels",
    }:
        is_video_cmd = True
        action_type = "close_video"

    # ---------------------------------------------------------
    # DISPATCH VIDEO COMMAND OR TRIGGER AMBIGUITY HANDLING
    # ---------------------------------------------------------

    if is_video_cmd:
        print(f"[PIPELINE DIAGNOSTIC] 3. Selected Action: {action_type} for platform: {video_platform}")
        if not video_platform or video_platform not in PLATFORMS:
            return True, AMBIGUITY_PROMPT

        adapter = get_adapter(video_platform)

        if action_type == "open_video":
            kind = "videos" if "videos" in text else "reels"
            return adapter.open_video(kind=kind)
        elif action_type == "play":
            return adapter.play()
        elif action_type == "pause":
            return adapter.pause()
        elif action_type == "stop":
            return adapter.stop() if hasattr(adapter, "stop") else adapter.pause()
        elif action_type == "mute":
            return adapter.mute()
        elif action_type == "unmute":
            return adapter.unmute()
        elif action_type == "audio_status":
            return adapter.get_audio_status()
        elif action_type == "volume_up":
            return adapter.volume_up()
        elif action_type == "volume_down":
            return adapter.volume_down()
        elif action_type == "toggle_audio":
            return adapter.toggle_audio()
        elif action_type == "next_video":
            return adapter.next_video()
        elif action_type == "previous_video":
            return adapter.previous_video()
        elif action_type == "like":
            return adapter.like_video()
        elif action_type == "unlike":
            return adapter.unlike_video()
        elif action_type == "like_status":
            return adapter.get_like_status()
        elif action_type == "video_title":
            return adapter.get_video_title()
        elif action_type == "comments":
            return adapter.open_comments()
        elif action_type == "close_video":
            return adapter.close_video()

    # Manual post selection note
    if re.fullmatch(r"(?:open|show|view|select)\s+(?:the\s+)?(?:first|top)\s+post", text):
        if video_platform in PLATFORMS:
            return True, (
                "Please click the first post manually. "
                "I will not click an approximate screen position."
            )

    # ---------------------------------------------------------
    # SOCIAL ACTION FALLBACK
    # ---------------------------------------------------------

    social_action_words = (
        "reel", "video", "shorts", "message", "inbox", "dm",
        "like", "follow", "save", "share", "comment", "post",
    )

    if any(word in text.split() for word in social_action_words):
        platform = _find_platform(text) or active_platform
        if platform in PLATFORMS or _find_platform(text):
            return True, (
                "I was not trained for this. "
                "Try another command."
            )

    return False, ""


# Compatibility aliases.
handle_command = handle_social_media_command
handle_command_social_media = handle_social_media_command
