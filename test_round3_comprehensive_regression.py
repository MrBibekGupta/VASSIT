import sys
import time

sys.path.insert(0, ".")

from backend.browser_modules.search_engine import search_engine
from backend import intent_engine, dispatcher, browser_control

def run_regression():
    print("=" * 60)
    print("ROUND 3: COMPREHENSIVE FINAL REGRESSION AUDIT")
    print("=" * 60)

    # 1. Verification of Registrable Domain & Multi-part Suffix
    print("\n--- 1. Registrable Domain & Multi-part Suffixes ---")
    assert search_engine.parse_registrable_domain("pcps.edu.np") == ("", "pcps", "edu.np")
    assert search_engine.parse_registrable_domain("www.beds.ac.uk") == ("www", "beds", "ac.uk")
    assert search_engine.parse_registrable_domain("onlinekhabar.com") == ("", "onlinekhabar", "com")
    assert search_engine.parse_registrable_domain("news.bbc.co.uk") == ("news", "bbc", "co.uk")
    print("[PASS] Registrable domain & multi-part suffixes verified (.edu.np, .ac.uk, .co.uk)")

    # 2. Strict Official Verification Matrix
    print("\n--- 2. Strict Official Verification Matrix ---")
    assert not search_engine.detect_official_source("cancer treatment options", "Cancer Treatments", "cancer.gov", "Info", True)
    assert not search_engine.detect_official_source("history of nepal", "Nepal History", "wikipedia.org", "Info", True)
    assert not search_engine.detect_official_source("PCPS College", "PCPS on CollegeNP", "collegenp.com", "Directory", False)
    assert not search_engine.detect_official_source("Adobe", "Adobe Review", "techradar.com", "Review", False)
    assert search_engine.detect_official_source("PCPS College", "PCPS College Portal", "pcps.edu.np", "Official home", False)
    assert search_engine.detect_official_source("University of Bedfordshire", "University of Bedfordshire | Beds", "beds.ac.uk", "Official", False)
    assert search_engine.detect_official_source("Online Khabar", "Online Khabar News", "onlinekhabar.com", "Official", False)
    assert search_engine.detect_official_source("Adobe", "Adobe Official", "adobe.com", "Official", False)
    print("[PASS] Strict official verification matrix verified (Zero false positives, genuine entities confirmed)")

    # 3. Source Diversity & Relevance Ranking (Pokhara & Climate Change)
    print("\n--- 3. Source Diversity & Duplicate Suppression ---")
    pokhara_mock = [
        {"title": f"Pokhara Wiki {i}", "url": f"https://en.wikipedia.org/wiki/Pokhara_{i}", "snippet": "wiki"}
        for i in range(5)
    ] + [
        {"title": "Welcome Nepal Pokhara", "url": "https://welcomenepal.com/pokhara", "snippet": "tourism"},
        {"title": "Pokhara Municipality", "url": "https://pokharamun.gov.np/", "snippet": "official municipality"},
        {"title": "Lonely Planet Pokhara", "url": "https://lonelyplanet.com/pokhara", "snippet": "travel"},
        {"title": "NatGeo Pokhara", "url": "https://nationalgeographic.com/pokhara", "snippet": "guide"},
    ]
    ranked_pok = search_engine.rank_and_tag_results("Pokhara", pokhara_mock)
    assert len(ranked_pok) == 5
    assert sum(1 for r in ranked_pok if "wikipedia.org" in r["url"]) == 1
    assert len({r["domain"] for r in ranked_pok}) == 5
    print("[PASS] Pokhara diversity: exactly 1 Wikipedia result, 5 distinct domains")

    # 4. Intent Classification for Follow-ups & Natural Phrasing
    print("\n--- 4. Follow-up & Natural Intent Classification ---")
    engine = intent_engine.IntentEngine()
    test_cases = [
        ("Find similar websites", "search_similar_websites"),
        ("Show more results", "search_more_results"),
        ("Search for related information", "search_similar_websites"),
        ("Find more articles", "search_more_results"),
        ("Find alternative sources", "search_similar_websites"),
        ("Search for the latest updates", "search_refine_topic"),
        ("Find official information", "search_refine_topic"),
        ("Search different sources", "search_more_results"),
        ("Find other results about this topic", "search_more_results"),
        ("Open the site of Online Khabar", "open_named_website"),
        ("Open Online Khabar", "open_named_website"),
        ("Open the official website of Adobe", "open_named_website"),
        ("Visit University of Bedfordshire", "open_named_website"),
        ("Open the website from the search results", "open_contextual_website"),
    ]
    for cmd, expected in test_cases:
        res = engine.classify_intent(cmd)
        assert res.get("intent") == expected, f"Failed {cmd}: got {res.get('intent')}"
        print(f"[PASS] Intent '{cmd}' -> {expected}")

    # 5. Active Social Context & Web Search Separation
    print("\n--- 5. Active Social Context & Isolation ---")
    dispatcher.set_active_social_platform("facebook")
    handled, msg = dispatcher.execute_command("Search Balen Shah")
    assert "Searching facebook for Balen Shah" in msg
    assert dispatcher.get_active_social_platform() == "facebook"

    dispatcher.set_active_social_platform("instagram")
    handled, msg = dispatcher.execute_command("Search Bibek")
    assert "Searching instagram for Bibek" in msg
    assert dispatcher.get_active_social_platform() == "instagram"

    dispatcher.set_active_social_platform("youtube")
    handled, msg = dispatcher.execute_command("Search Python tutorials")
    assert "Searching YouTube for Python tutorials" in msg
    assert dispatcher.get_active_social_platform() == "youtube"

    dispatcher.set_active_social_platform("tiktok")
    handled, msg = dispatcher.execute_command("Search travel videos")
    assert "Searching tiktok for travel videos" in msg
    assert dispatcher.get_active_social_platform() == "tiktok"

    dispatcher.execute_command("Search the web for Python")
    assert dispatcher.get_active_social_platform() == ""
    print("[PASS] All social contexts preserved; explicit web search breaks out cleanly")

    # 6. Session TTL and Isolation
    print("\n--- 6. Session TTL and Isolation ---")
    search_engine.SEARCH_SESSION["results"] = [{"title": "T", "url": "https://example.com/1", "domain": "example.com"}]
    search_engine.SEARCH_SESSION["timestamp"] = time.time()
    assert len(search_engine.get_active_search_session()["results"]) == 1

    search_engine.SEARCH_SESSION["timestamp"] = time.time() - 601.0
    assert len(search_engine.get_active_search_session()["results"]) == 0
    ok, err_msg = search_engine.open_result(1)
    assert not ok and "expired" in err_msg
    print("[PASS] Session TTL (600s) cleanly invalidates stale search sessions")

    print("\n" + "=" * 60)
    print("ROUND 3 COMPREHENSIVE REGRESSION: 100% PASS")
    print("=" * 60)

if __name__ == "__main__":
    run_regression()
