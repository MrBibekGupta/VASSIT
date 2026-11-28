"""
VA Assist - Social Media Assistant
----------------------------------
Top-level entry point delegating directly to the unified, state-managed
social media module in backend.browser_modules.social_media.social_media.
"""

from __future__ import annotations

from .browser_modules.social_media.social_media import *
from .browser_modules.social_media.social_media import (
    PLATFORMS,
    ALIASES,
    SOCIAL_PLATFORMS,
    AMBIGUITY_PROMPT,
    SocialPlatformState,
    SocialPlatformStateManager,
    SOCIAL_STATE_MANAGER,
    state_manager,
    get_active_platform,
    set_active_platform,
    get_social_state,
    BasePlatformAdapter,
    FacebookAdapter,
    InstagramAdapter,
    YouTubeAdapter,
    TikTokAdapter,
    GenericSocialAdapter,
    get_adapter,
    configure,
    handle_social_media_command,
    handle_command,
    handle_command_social_media,
    _open,
    _search,
    _open_reels,
    _open_videos,
    _video_key_action,
    _press_next_video,
    _click_video_control,
    _browser_dom,
    _canonical,
    _find_platform,
    _norm,
    _clean,
    _sync_site_state,
    _start_auto_scroll,
    _stop_auto_scroll,
    _begin_comment_flow,
    _type_comment,
    _send_comment,
    _cancel_comment,
    _suggest_comment,
    _begin_message_flow,
    _extract_recipient_name,
    _type_message_text,
    _send_draft,
    _cancel_message_flow,
    _select_recipient_in_inbox,
    _click_message_ui,
    _click_first_search_video,
    _extract_search_query_on_platform,
)
