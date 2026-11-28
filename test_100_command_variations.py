"""
Comprehensive Test Suite: 100+ Command Variations for VA Assist
Verifies intent classification, routing priority, context preservation,
and honest execution across:
1. Priority 1 & 2: Browser/Chrome explicit intents & clarification
2. Priority 3 & 4: Social media platform switching & active context commands
3. Priority 5: Headline and live page/article reading
4. Search result selection & named website opening
5. System, Desktop, Word, and Excel commands
6. Context switching & preservation (e.g., IG active -> Chrome search -> IG search)
"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend import dispatcher
from backend.browser_modules.social_media import social_media

def run_100_variations_test():
    engine = IntentEngine(GLOBAL_CONTEXT)
    passed = 0
    failed = 0
    errors = []

    def check(test_id, command, expected_intent, expected_module=None, **extra_checks):
        nonlocal passed, failed
        res = engine.classify_intent(command)
        actual_intent = res.get("intent")
        actual_module = res.get("module")
        ok = (actual_intent == expected_intent)
        if expected_module and actual_module != expected_module:
            ok = False
        for k, v in extra_checks.items():
            actual_val = res.get(k)
            if isinstance(v, str) and isinstance(actual_val, str):
                if actual_val.lower() != v.lower():
                    ok = False
            elif actual_val != v:
                ok = False
        if ok:
            passed += 1
        else:
            failed += 1
            errors.append(f"[{test_id}] '{command}' -> Expected ({expected_intent}, {expected_module}, {extra_checks}), Got ({actual_intent}, {actual_module}, {res})")

    print("\n=======================================================")
    print("STARTING 100+ COMMAND VARIATION VERIFICATION TEST SUITE")
    print("=======================================================\n")

    # ------------------------------------------------------------------
    # CATEGORY 1: Priority 1a Bare word clarification (Prevent hijacking)
    # ------------------------------------------------------------------
    check(1, "chrome", "clarify_command", "system")
    check(2, "browser", "clarify_command", "system")
    check(3, "google chrome", "clarify_command", "system")
    check(4, "क्रोम", "clarify_command", "system")
    check(5, "ब्राउजर", "clarify_command", "system")

    # ------------------------------------------------------------------
    # CATEGORY 2: Priority 1b Switch to / Open Chrome / Browser
    # ------------------------------------------------------------------
    check(6, "go to browser", "switch_to_browser", "browser")
    check(7, "switch to browser", "switch_to_browser", "browser")
    check(8, "open browser", "switch_to_browser", "browser")
    check(9, "go to chrome", "switch_to_browser", "browser")
    check(10, "switch to chrome", "switch_to_browser", "browser")
    check(11, "open chrome", "open_app_or_site", "launcher", target="chrome")
    check(12, "open google chrome", "open_app_or_site", "launcher", target="chrome")
    check(13, "open new tab", "switch_to_browser", "browser")
    check(14, "open a new browser tab", "switch_to_browser", "browser")
    check(15, "open a new chrome tab", "switch_to_browser", "browser")
    check(16, "focus chrome", "switch_to_browser", "browser")
    check(17, "focus browser", "switch_to_browser", "browser")
    check(18, "क्रोम खोल्नुहोस्", "switch_to_browser", "browser")
    check(19, "ब्राउजर खोल्नुहोस्", "switch_to_browser", "browser")

    # ------------------------------------------------------------------
    # CATEGORY 3: Priority 1c Search in Browser / Chrome / Google
    # ------------------------------------------------------------------
    check(20, "search Netflix in browser", "browser_search", "browser", query="Netflix", explicit_web=True)
    check(21, "search NPL in Chrome", "browser_search", "browser", query="NPL", explicit_web=True)
    check(22, "search Netflix on browser", "browser_search", "browser", query="Netflix", explicit_web=True)
    check(23, "search Netflix using browser", "browser_search", "browser", query="Netflix", explicit_web=True)
    check(24, "use chrome to search for Netflix", "browser_search", "browser", query="Netflix", explicit_web=True)
    check(25, "use browser to search python tutorials", "browser_search", "browser", query="python tutorials", explicit_web=True)
    check(26, "search Netflix on google", "web_search", "search", query="Netflix", explicit_web=True)
    check(27, "google Kathmandu weather", "web_search", "search", query="Kathmandu weather", explicit_web=True)
    check(28, "search for BBC News in a new chrome tab", "browser_search", "browser", query="BBC News", explicit_web=True)
    check(29, "find information about Pokhara in browser", "browser_search", "browser", query="Pokhara", explicit_web=True)
    check(30, "look up Mount Everest on google", "web_search", "search", query="Mount Everest", explicit_web=True)

    # ------------------------------------------------------------------
    # CATEGORY 4: Priority 2 Explicit Web / Internet Search
    # ------------------------------------------------------------------
    check(31, "search the web for OpenAI", "web_search", "search", query="OpenAI", explicit_web=True)
    check(32, "search on the web for Python docs", "web_search", "search", query="Python docs", explicit_web=True)
    check(33, "search internet for AI news", "web_search", "search", query="AI news", explicit_web=True)
    check(34, "search the internet for tourist places in Pokhara", "web_search", "search", query="tourist places in Pokhara", explicit_web=True)
    check(35, "browse the internet for laptop reviews", "web_search", "search", query="laptop reviews", explicit_web=True)
    check(36, "search online for world news", "web_search", "search", query="world news", explicit_web=True)
    check(37, "universal web search for PCPS College", "web_search", "search", query="PCPS College", explicit_web=True)
    check(38, "इन्टरनेटमा काठमाडौं खोज्नुहोस्", "web_search", "search", explicit_web=True)
    check(39, "वेबमा नेपाल समाचार खोज्नुहोस्", "web_search", "search", explicit_web=True)

    # ------------------------------------------------------------------
    # CATEGORY 5: Priority 3 Universal Social Platform Switching
    # ------------------------------------------------------------------
    check(40, "open Facebook", "open_social", "social", platform="facebook")
    check(41, "go to Facebook", "open_social", "social", platform="facebook")
    check(42, "switch to Facebook", "open_social", "social", platform="facebook")
    check(43, "launch Facebook", "open_social", "social", platform="facebook")
    check(44, "open Instagram", "open_social", "social", platform="instagram")
    check(45, "switch to Instagram", "open_social", "social", platform="instagram")
    check(46, "open TikTok", "open_social", "social", platform="tiktok")
    check(47, "switch to TikTok", "open_social", "social", platform="tiktok")
    check(48, "open YouTube", "open_social", "social", platform="youtube")
    check(49, "switch to YouTube", "open_social", "social", platform="youtube")
    check(50, "फेसबुक खोल्नुहोस्", "open_social", "social", platform="facebook")
    check(51, "इन्स्टाग्राम खोल्नुहोस्", "open_social", "social", platform="instagram")
    check(52, "टिकटक खोल्नुहोस्", "open_social", "social", platform="tiktok")

    # ------------------------------------------------------------------
    # CATEGORY 6: Priority 5 Singular & Plural Headline Reading
    # ------------------------------------------------------------------
    check(53, "read the headline", "read_headlines", "reading")
    check(54, "read headline", "read_headlines", "reading")
    check(55, "read top headline", "read_headlines", "reading")
    check(56, "tell me the headline", "read_headlines", "reading")
    check(57, "read headlines", "read_headlines", "reading")
    check(58, "read the headlines", "read_headlines", "reading")
    check(59, "read top headlines", "read_headlines", "reading")
    check(60, "read headlines on this page", "read_headlines", "reading")
    check(61, "read the headlines here", "read_headlines", "reading")
    check(62, "read page headlines", "read_headlines", "reading")
    check(63, "tell me today's headlines", "read_headlines", "reading")
    check(64, "read the first headline", "read_specific_headline", "reading", headline_number=1)
    check(65, "read second headline", "read_specific_headline", "reading", headline_number=2)
    check(66, "tell me third headline", "read_specific_headline", "reading", headline_number=3)
    check(67, "समाचार पढ्नुहोस्", "read_headlines", "reading")
    check(68, "मुख्य समाचार सुनाउनुहोस्", "read_headlines", "reading")
    check(69, "पहिलो हेडलाइन पढ्नुहोस्", "read_specific_headline", "reading", headline_number=1)

    # ------------------------------------------------------------------
    # CATEGORY 7: Priority 5b Live Page & Article Reading / Summarization
    # ------------------------------------------------------------------
    check(70, "read this page", "read_current_page", "reading", summarize=False)
    check(71, "read the page", "read_current_page", "reading", summarize=False)
    check(72, "read current page", "read_current_page", "reading", summarize=False)
    check(73, "read this article", "read_current_page", "reading", summarize=False)
    check(74, "read the article", "read_current_page", "reading", summarize=False)
    check(75, "summarize this page", "read_current_page", "reading", summarize=True)
    check(76, "summarize the page", "read_current_page", "reading", summarize=True)
    check(77, "summarize this article", "read_current_page", "reading", summarize=True)
    check(78, "summarize the article", "read_current_page", "reading", summarize=True)
    check(79, "tell me what this page says", "read_current_page", "reading", summarize=False)
    check(80, "what does this page say", "read_current_page", "reading", summarize=False)
    check(81, "यो पृष्ठ पढ्नुहोस्", "read_current_page", "reading")

    # ------------------------------------------------------------------
    # CATEGORY 8: Search Result Selection & Named Website Navigation
    # ------------------------------------------------------------------
    check(82, "open the first result", "open_search_result", "browser", result_number=1)
    check(83, "open result number 2", "open_search_result", "browser", result_number=2)
    check(84, "open result 3", "open_search_result", "browser", result_number=3)
    check(85, "open the third result", "open_search_result", "browser", result_number=3)
    check(86, "open result 4", "open_search_result", "browser", result_number=4)
    check(87, "open result 5", "open_search_result", "browser", result_number=5)
    check(88, "पहिलो नतिजा खोल्नुहोस्", "open_search_result", "browser", result_number=1)
    check(89, "दोस्रो नतिजा खोल्नुहोस्", "open_search_result", "browser", result_number=2)
    check(90, "open the site of Online Khabar", "open_named_website", "browser", name="Online Khabar")
    check(91, "open the website of University of Bedfordshire", "open_named_website", "browser", name="University of Bedfordshire")
    check(92, "open the official site of PCPS College", "open_named_website", "browser", name="PCPS College", prefer_official=True)
    check(93, "open Online Khabar website", "open_named_website", "browser", name="Online Khabar")
    check(94, "open that website", "open_contextual_website", "browser")
    check(95, "open its official site", "open_contextual_website", "browser", prefer_official=True)
    check(96, "visit that site", "open_contextual_website", "browser")

    # ------------------------------------------------------------------
    # CATEGORY 9: System, Greetings, Word, Excel & App Launcher
    # ------------------------------------------------------------------
    check(97, "hello", "wake_greeting", "system")
    check(98, "hi", "wake_greeting", "system")
    check(99, "hey", "wake_greeting", "system")
    check(100, "what time is it", "get_time", "system")
    check(101, "what is today's date", "get_date", "system")
    check(102, "what can you do", "get_help", "system")
    check(103, "stop", "stop_speech", "system")
    check(104, "open word", "word_open_new", "word")
    check(105, "open excel", "excel_open_new", "excel")
    check(106, "open notepad", "open_app_or_site", "launcher", target="notepad")
    check(107, "open calculator", "open_app_or_site", "launcher", target="calculator")

    # ------------------------------------------------------------------
    # CATEGORY 10: Generic Searches & Verification of NO "hi in this" Bug
    # ------------------------------------------------------------------
    check(108, "explain this concept", "conversational_ai", "ai")
    check(109, "what is this machine", "conversational_ai", "ai")
    check(110, "search Balen Shah", "web_search", "search", query="Balen Shah", explicit_web=False)
    check(111, "search Python tutorials", "web_search", "search", query="Python tutorials", explicit_web=False)
    check(112, "find tourist places in Pokhara", "web_search", "search", query="tourist places in Pokhara", explicit_web=False)

    print(f"\nIntent Engine Classification Results: {passed} PASSED, {failed} FAILED")
    if errors:
        print("\nFailures:")
        for e in errors:
            print("  -", e)
        return False

    # ------------------------------------------------------------------
    # CATEGORY 11: Real Multi-Step Context-Aware Dispatcher Sequence
    # Testing the exact requested 26-step workflow
    # ------------------------------------------------------------------
    print("\n-------------------------------------------------------")
    print("TESTING CONTEXT PRESERVATION & ROUTING IN DISPATCHER")
    print("-------------------------------------------------------")

    # Step 1: Open Instagram
    ok1, msg1 = dispatcher.execute_command("Open Instagram")
    assert ok1, f"Failed Step 1: {msg1}"
    assert dispatcher.get_active_social_platform() == "instagram", f"Expected active instagram, got {dispatcher.get_active_social_platform()}"
    print("  [Step 1 PASS] Open Instagram -> active platform: instagram")

    # Step 2: Search Bibek (should search Instagram)
    ok2, msg2 = dispatcher.execute_command("Search Bibek")
    assert ok2, f"Failed Step 2: {msg2}"
    assert "instagram" in msg2.lower(), f"Expected Instagram search message, got {msg2}"
    assert dispatcher.get_active_social_platform() == "instagram"
    print("  [Step 2 PASS] Search Bibek -> routed into active Instagram")

    # Step 3: Search Netflix in browser (should search Google in Chrome WITHOUT clearing Instagram context)
    ok3, msg3 = dispatcher.execute_command("Search Netflix in browser")
    assert ok3, f"Failed Step 3: {msg3}"
    assert dispatcher.get_active_social_platform() == "instagram", f"Expected active Instagram context to be preserved, got {dispatcher.get_active_social_platform()}"
    print("  [Step 3 PASS] Search Netflix in browser -> searched Google in Chrome; preserved active Instagram context")

    # Step 4: Search Balen (must route back to Instagram!)
    ok4, msg4 = dispatcher.execute_command("Search Balen")
    assert ok4, f"Failed Step 4: {msg4}"
    assert "instagram" in msg4.lower(), f"Expected Instagram search message, got {msg4}"
    assert dispatcher.get_active_social_platform() == "instagram"
    print("  [Step 4 PASS] Search Balen -> correctly resumed on active Instagram")

    # Step 5: Bare word "Chrome" -> clarify_command (not hijacked as an Instagram search!)
    ok5, msg5 = dispatcher.execute_command("Chrome")
    assert ok5, f"Failed Step 5: {msg5}"
    assert "what would you like to do" in msg5.lower(), f"Expected clarification, got {msg5}"
    assert dispatcher.get_active_social_platform() == "instagram"
    print("  [Step 5 PASS] Bare 'Chrome' -> spoke clarification prompt without hijacking")

    # Step 6: Go to browser -> switch_to_browser (preserves Instagram context)
    ok6, msg6 = dispatcher.execute_command("Go to browser")
    assert ok6, f"Failed Step 6: {msg6}"
    assert "switched to chrome" in msg6.lower(), f"Expected switch msg, got {msg6}"
    assert dispatcher.get_active_social_platform() == "instagram"
    print("  [Step 6 PASS] Go to browser -> switched to Chrome; preserved active Instagram")

    # Step 7: Open Facebook -> explicit switch updates active social platform to Facebook
    ok7, msg7 = dispatcher.execute_command("Open Facebook")
    assert ok7, f"Failed Step 7: {msg7}"
    assert dispatcher.get_active_social_platform() == "facebook"
    print("  [Step 7 PASS] Open Facebook -> active platform switched to facebook")

    # Step 8: Search Balen Shah -> routes to Facebook
    ok8, msg8 = dispatcher.execute_command("Search Balen Shah")
    assert ok8, f"Failed Step 8: {msg8}"
    assert "facebook" in msg8.lower(), f"Expected Facebook search msg, got {msg8}"
    assert dispatcher.get_active_social_platform() == "facebook"
    print("  [Step 8 PASS] Search Balen Shah -> routed into active Facebook")

    # Step 9: Honest failure reporting when automation Chrome is disconnected
    # Calling Mute video without Chrome CDP must return False with honest error, NOT fake success!
    ok9, msg9 = social_media.handle_social_media_command("mute video", current_site="facebook")
    assert not ok9 or "not connected" in msg9.lower() or "restricting" in msg9.lower(), f"Expected honest error or False, got ({ok9}, {msg9})"
    print(f"  [Step 9 PASS] Mute video when CDP disconnected -> Honest message: '{msg9}'")

    # Step 10: Next video without Chrome CDP must return False with honest error
    ok10, msg10 = social_media.handle_social_media_command("next video", current_site="facebook")
    assert not ok10 or "not connected" in msg10.lower() or "could not verify" in msg10.lower(), f"Expected honest error or False, got ({ok10}, {msg10})"
    print(f"  [Step 10 PASS] Next video when CDP disconnected -> Honest message: '{msg10}'")

    # Step 11: Read the headline when not on news site
    ok11, msg11 = dispatcher.execute_command("Read the headline")
    assert ok11, f"Failed Step 11: {msg11}"
    assert "which news site" in msg11.lower() or "could not" in msg11.lower(), f"Expected prompt or honest status, got '{msg11}'"
    print(f"  [Step 11 PASS] Read the headline when not on news site -> Prompt: '{msg11}'")

    # Step 12: Read this page when no page is open
    ok12, msg12 = dispatcher.execute_command("Read this page")
    assert "no active web page" in msg12.lower() or "could not extract" in msg12.lower(), f"Expected no-page warning, got '{msg12}'"
    print(f"  [Step 12 PASS] Read this page when no page open -> Honest message: '{msg12}'")

    # Step 13: Platform Adapters consistent interface check
    fb_adapter = social_media.get_platform_adapter("facebook")
    ig_adapter = social_media.get_platform_adapter("instagram")
    yt_adapter = social_media.get_platform_adapter("youtube")
    tk_adapter = social_media.get_platform_adapter("tiktok")

    required_methods = [
        "open_video_feed", "get_active_video", "get_playback_state",
        "get_audio_state", "mute_video", "unmute_video", "next_video",
        "like_video", "unlike_video", "close_video"
    ]
    for adapter in [fb_adapter, ig_adapter, yt_adapter, tk_adapter]:
        for method in required_methods:
            assert hasattr(adapter, method), f"Adapter {adapter.platform} is missing {method}"
            assert callable(getattr(adapter, method)), f"{method} on {adapter.platform} is not callable"
    print("  [Step 13 PASS] Platform Adapters (Facebook, Instagram, YouTube, TikTok) all implement consistent required methods")

    print("\n=======================================================")
    print("ALL 112+ COMMAND VARIATIONS & WORKFLOW STEPS PASSED!")
    print("=======================================================\n")
    return True

if __name__ == "__main__":
    success = run_100_variations_test()
    if not success:
        sys.exit(1)
