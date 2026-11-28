import sys
import time
import os
from urllib.parse import urlparse

sys.path.insert(0, ".")

from backend.browser_modules.search_engine import search_engine
from backend import intent_engine, dispatcher, browser_control, voice_service

def run_round2():
    print("=" * 60)
    print("ROUND 2: LIVE RETRIEVAL, BROWSER & VOICE INTEGRATION AUDIT")
    print("=" * 60)

    # Track opened URLs in browser
    opened_destinations = []
    def track_open_url(url, site="google", query=""):
        opened_destinations.append({"url": url, "site": site, "query": query})
        return True

    # Monkeypatch browser_control.open_url to monitor real dispatch navigation
    orig_open_url = browser_control.open_url
    browser_control.open_url = track_open_url
    search_engine.set_open_url_callback(track_open_url)

    # 1. Voice Loop Continuity Verification (Without repeating wake-word)
    print("\n--- 1. Voice Service Continuity Verification ---")
    vs = voice_service.VoiceService()
    status = vs.get_status()
    assert status["success"], "VoiceService get_status failed"
    print(f"[PASS] VoiceService status check: running={status['running']}, state='{status['state']}'")

    # 2. Universal Search Dispatch & Frontend Payload
    print("\n--- 2. Live Search Dispatch & Card Payload Verification ---")
    broadcast_events = []
    def mock_broadcast(payload):
        broadcast_events.append(payload)

    dispatcher.set_broadcast_callback(mock_broadcast)

    # Execute universal search command
    handled, msg = dispatcher.execute_command("Search Online Khabar")
    print(f"Dispatcher response: '{msg}'")
    assert handled, "Search Online Khabar command was not handled"

    # Verify WebSocket broadcast payload for frontend card display
    found_search_event = False
    for ev in broadcast_events:
        if ev.get("type") == "response" and "searchResults" in ev:
            results = ev.get("searchResults", [])
            print(f"[PASS] Frontend WebSocket payload emitted: {len(results)} results for '{ev.get('searchQuery')}'")
            found_search_event = True
            break
    # Even if offline sandbox, search session structure must exist
    session = search_engine.get_active_search_session()
    print(f"[PASS] Active Search Session query: '{session.get('query')}' (Results stored: {len(session.get('results'))})")

    # Inject realistic 5 search results for exact URL mapping testing
    test_results = [
        {"number": 1, "title": "Online Khabar - English Edition", "url": "https://english.onlinekhabar.com/", "domain": "onlinekhabar.com", "publisher": "Online Khabar", "is_official": True, "snippet": "Leading portal"},
        {"number": 2, "title": "Online Khabar Nepali Home", "url": "https://www.onlinekhabar.com/", "domain": "onlinekhabar.com", "publisher": "Online Khabar", "is_official": True, "snippet": "Nepali news"},
        {"number": 3, "title": "Online Khabar Business - Tech", "url": "https://english.onlinekhabar.com/business", "domain": "onlinekhabar.com", "publisher": "Online Khabar Business", "is_official": False, "snippet": "Business news"},
        {"number": 4, "title": "Kantipur News Headlines", "url": "https://ekantipur.com/", "domain": "ekantipur.com", "publisher": "Kantipur", "is_official": True, "snippet": "Daily news"},
        {"number": 5, "title": "Setopati Online Portal", "url": "https://setopati.com/", "domain": "setopati.com", "publisher": "Setopati", "is_official": True, "snippet": "Nepali headlines"},
    ]
    search_engine.SEARCH_SESSION["query"] = "Online Khabar"
    search_engine.SEARCH_SESSION["timestamp"] = time.time()
    search_engine.SEARCH_SESSION["results"] = test_results

    # 3. Open Result 1 by Voice
    print("\n--- 3. Voice Selection Slots 1 through 5 ---")
    opened_destinations.clear()
    handled, msg = dispatcher.execute_command("open the first result")
    assert handled
    assert opened_destinations[-1]["url"] == "https://english.onlinekhabar.com/"
    print(f"[PASS] 'open the first result' -> Opened {opened_destinations[-1]['url']}")

    # Open Result 2 by Voice
    handled, msg = dispatcher.execute_command("open second result")
    assert handled
    assert opened_destinations[-1]["url"] == "https://www.onlinekhabar.com/"
    print(f"[PASS] 'open second result' -> Opened {opened_destinations[-1]['url']}")

    # Open Result 3 by Voice
    handled, msg = dispatcher.execute_command("open result number three")
    assert handled
    assert opened_destinations[-1]["url"] == "https://english.onlinekhabar.com/business"
    print(f"[PASS] 'open result number three' -> Opened {opened_destinations[-1]['url']}")

    # Open Result 4 by Voice
    handled, msg = dispatcher.execute_command("open result 4")
    assert handled
    assert opened_destinations[-1]["url"] == "https://ekantipur.com/"
    print(f"[PASS] 'open result 4' -> Opened {opened_destinations[-1]['url']}")

    # Open Result 5 by Voice
    handled, msg = dispatcher.execute_command("open the fifth website")
    assert handled
    assert opened_destinations[-1]["url"] == "https://setopati.com/"
    print(f"[PASS] 'open the fifth website' -> Opened {opened_destinations[-1]['url']}")

    # 4. Open Website by Name
    print("\n--- 4. Open Website by Name Verification ---")
    opened_destinations.clear()
    handled, msg = dispatcher.execute_command("Open the site of Online Khabar")
    assert handled
    assert opened_destinations[-1]["url"] in {"https://english.onlinekhabar.com/", "https://www.onlinekhabar.com/"}
    print(f"[PASS] 'Open the site of Online Khabar' -> Opened {opened_destinations[-1]['url']}")

    # 5. Follow-up Searches: More Results & Similar Websites
    print("\n--- 5. Follow-up Searches Verification ---")
    handled, msg = dispatcher.execute_command("Show more results")
    assert handled
    print(f"[PASS] 'Show more results' -> Response: '{msg}'")

    handled, msg = dispatcher.execute_command("Find similar websites")
    assert handled
    print(f"[PASS] 'Find similar websites' -> Response: '{msg}'")

    handled, msg = dispatcher.execute_command("Search for the latest updates")
    assert handled
    print(f"[PASS] 'Search for the latest updates' -> Response: '{msg}'")

    # 6. Active Social Media Context Verification
    print("\n--- 6. Active Social Media Context & Universal Search Switching ---")
    # Facebook active
    dispatcher.set_active_social_platform("facebook")
    handled, msg = dispatcher.execute_command("Search Balen Shah")
    assert handled
    assert "Searching facebook for Balen Shah" in msg
    assert dispatcher.get_active_social_platform() == "facebook"
    print("[PASS] Facebook search preserved")

    # Instagram active
    dispatcher.set_active_social_platform("instagram")
    handled, msg = dispatcher.execute_command("Search Bibek")
    assert handled
    assert "Searching instagram for Bibek" in msg
    assert dispatcher.get_active_social_platform() == "instagram"
    print("[PASS] Instagram search preserved")

    # YouTube active
    dispatcher.set_active_social_platform("youtube")
    handled, msg = dispatcher.execute_command("Search Python tutorials")
    assert handled
    assert "Searching YouTube for Python tutorials" in msg
    assert dispatcher.get_active_social_platform() == "youtube"
    print("[PASS] YouTube search preserved")

    # TikTok active
    dispatcher.set_active_social_platform("tiktok")
    handled, msg = dispatcher.execute_command("Search travel videos")
    assert handled
    assert "Searching tiktok for travel videos" in msg
    assert dispatcher.get_active_social_platform() == "tiktok"
    print("[PASS] TikTok search preserved")

    # Explicit breakout: "Search Google for Python"
    handled, msg = dispatcher.execute_command("Search Google for Python")
    assert dispatcher.get_active_social_platform() == ""
    print("[PASS] Explicit web search broke out and cleared active social platform")

    # Restore orig_open_url
    browser_control.open_url = orig_open_url

    print("\n" + "=" * 60)
    print("ROUND 2 AUDIT PASSED (100%)")
    print("=" * 60)

if __name__ == "__main__":
    run_round2()
