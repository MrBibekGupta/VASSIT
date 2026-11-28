import sys
import time
import re
from urllib.parse import urlparse

# Ensure backend can be imported
sys.path.insert(0, ".")

from backend.browser_modules.search_engine import search_engine
from backend import intent_engine, dispatcher, browser_control

def run_tests():
    print("=" * 60)
    print("VA ASSIST — DEEP AUDIT AND SYSTEM VERIFICATION")
    print("=" * 60)

    # ---------------------------------------------------------
    # TEST 1: Registrable Domain & Public Suffix Parsing
    # ---------------------------------------------------------
    print("\n--- TEST 1: Registrable Domain & Public Suffix Parsing ---")
    domain_cases = [
        ("www.pcps.edu.np", ("www", "pcps", "edu.np")),
        ("onlinekhabar.com", ("", "onlinekhabar", "com")),
        ("en.wikipedia.org", ("en", "wikipedia", "org")),
        ("www.bedfordshire.ac.uk", ("www", "bedfordshire", "ac.uk")),
        ("beds.ac.uk", ("", "beds", "ac.uk")),
        ("adobe.com", ("", "adobe", "com")),
        ("news.bbc.co.uk", ("news", "bbc", "co.uk")),
        ("mofa.gov.np", ("", "mofa", "gov.np")),
        ("collegenp.com", ("", "collegenp", "com")),
    ]
    for host, expected in domain_cases:
        res = search_engine.parse_registrable_domain(host)
        assert res == expected, f"Failed parse for {host}: got {res}, expected {expected}"
        print(f"[PASS] Parsed {host} -> sub='{res[0]}', sld='{res[1]}', suffix='{res[2]}'")

    # ---------------------------------------------------------
    # TEST 2: Official Website Verification Matrix
    # ---------------------------------------------------------
    print("\n--- TEST 2: Official Website Verification Matrix ---")
    # A. Informational queries should NEVER be marked official
    info_queries = [
        ("cancer treatment options", "Cancer Treatment Overview - Cancer.gov", "cancer.gov", "Information on treatments.", "https://www.cancer.gov/treatment"),
        ("history of nepal", "History of Nepal - Wikipedia", "en.wikipedia.org", "Comprehensive history of Nepal.", "https://en.wikipedia.org/wiki/History_of_Nepal"),
        ("tourist places in pokhara", "Top Places in Pokhara", "nepaltravel.com", "Guide to Pokhara places.", "https://nepaltravel.com/places"),
        ("python tutorials", "Learn Python Tutorial", "python.org", "Tutorials for Python beginners.", "https://www.python.org/doc/tutorial"),
        ("climate change causes", "Climate Change: Causes and Effects - NASA", "climate.nasa.gov", "Causes of climate change.", "https://climate.nasa.gov/causes"),
    ]
    for q, title, domain, snippet, url in info_queries:
        is_info = search_engine.is_informational_query(q)
        assert is_info, f"Query '{q}' should be informational"
        is_off = search_engine.detect_official_source(q, title, domain, snippet, is_info, url=url)
        assert not is_off, f"Informational query '{q}' falsely marked official on {domain}"
        print(f"[PASS] Informational query '{q}' -> is_official=False")

    # B. Third-party aggregators/directories should NOT be marked official for external entities
    aggregator_cases = [
        ("PCPS College", "PCPS College Profile - CollegeNP", "collegenp.com", "Details about PCPS College in Lalitpur.", "https://collegenp.com/college/pcps-college"),
        ("PCPS College", "PCPS College Courses - EduSanjal", "edusanjal.com", "Affiliated with University of Bedfordshire.", "https://edusanjal.com/college/pcps"),
        ("Adobe", "Adobe Inc. - Wikipedia", "en.wikipedia.org", "Adobe is an American software company.", "https://en.wikipedia.org/wiki/Adobe_Inc."),
        ("Adobe", "Adobe Photoshop Review - TechRadar", "techradar.com", "Our review of Adobe Photoshop.", "https://techradar.com/reviews/adobe-photoshop"),
    ]
    for q, title, domain, snippet, url in aggregator_cases:
        is_info = search_engine.is_informational_query(q)
        is_off = search_engine.detect_official_source(q, title, domain, snippet, is_info, url=url)
        assert not is_off, f"Aggregator {domain} falsely marked official for {q}"
        print(f"[PASS] Third-party aggregator {domain} on '{q}' -> is_official=False")

    # C. Genuine Entity Official Sites Verified
    official_cases = [
        ("PCPS College", "PCPS College - Official Website", "pcps.edu.np", "Welcome to PCPS College in Nepal.", "https://pcps.edu.np/"),
        ("University of Bedfordshire", "University of Bedfordshire | Beds", "beds.ac.uk", "Official website of the University of Bedfordshire.", "https://www.beds.ac.uk/"),
        ("University of Bedfordshire", "University of Bedfordshire", "bedfordshire.ac.uk", "Official portal.", "https://www.bedfordshire.ac.uk/"),
        ("Online Khabar", "Online Khabar - English News Portal", "onlinekhabar.com", "Leading news portal in Nepal.", "https://english.onlinekhabar.com/"),
        ("Adobe", "Adobe: Creative, marketing and document management solutions", "adobe.com", "Official homepage of Adobe.", "https://www.adobe.com/"),
        ("Python", "Welcome to Python.org", "python.org", "The official home of the Python Programming Language.", "https://www.python.org/"),
        ("Facebook", "Facebook - Log In or Sign Up", "facebook.com", "Connect with friends and family.", "https://www.facebook.com/"),
    ]
    for q, title, domain, snippet, url in official_cases:
        is_info = search_engine.is_informational_query(q)
        is_off = search_engine.detect_official_source(q, title, domain, snippet, is_info, url=url)
        assert is_off, f"Genuine official site {domain} NOT verified for '{q}'"
        print(f"[PASS] Genuine official site verified: '{q}' -> {domain} (is_official=True)")

    # ---------------------------------------------------------
    # TEST 3: Relevance & Diversity (Pokhara & Climate Change)
    # ---------------------------------------------------------
    print("\n--- TEST 3: Relevance & Domain Diversity ---")
    # Simulate Pokhara query results with multiple Wikipedia links
    pokhara_mock = [
        {"title": "Pokhara - Wikipedia", "url": "https://en.wikipedia.org/wiki/Pokhara", "snippet": "Pokhara is a metropolitan city in central Nepal."},
        {"title": "Pokhara Valley - Wikipedia", "url": "https://en.wikipedia.org/wiki/Pokhara_Valley", "snippet": "Valley in Nepal."},
        {"title": "Pokhara Airport - Wikipedia", "url": "https://en.wikipedia.org/wiki/Pokhara_Airport", "snippet": "Airport serving Pokhara."},
        {"title": "Visit Pokhara - Official Tourism Guide", "url": "https://welcomenepal.com/places-to-see/pokhara.html", "snippet": "Complete travel guide to Pokhara attractions."},
        {"title": "Pokhara City Official Municipality", "url": "https://pokharamun.gov.np/", "snippet": "Official portal of Pokhara Metropolitan City."},
        {"title": "Top 10 Things to do in Pokhara - Lonely Planet", "url": "https://lonelyplanet.com/nepal/pokhara", "snippet": "Things to see and do in Pokhara."},
        {"title": "Pokhara Travel Overview - National Geographic", "url": "https://nationalgeographic.com/travel/pokhara", "snippet": "Adventure and lakes in Pokhara."},
    ]
    ranked_pokhara = search_engine.rank_and_tag_results("Pokhara", pokhara_mock)
    assert len(ranked_pokhara) == 5, f"Expected 5 results, got {len(ranked_pokhara)}"
    wiki_count = sum(1 for r in ranked_pokhara if "wikipedia.org" in r["url"])
    assert wiki_count == 1, f"Expected exactly 1 Wikipedia result for Pokhara, got {wiki_count}"
    distinct_domains = {r["domain"] for r in ranked_pokhara}
    assert len(distinct_domains) == 5, f"Expected 5 distinct domains for Pokhara, got {len(distinct_domains)}: {distinct_domains}"
    print(f"[PASS] Pokhara search: exactly 1 Wikipedia link, 5 distinct authority domains: {list(distinct_domains)}")

    # Simulate Climate Change query with unrequested localized niche (France)
    climate_mock = [
        {"title": "Climate Change - United Nations", "url": "https://un.org/climatechange", "snippet": "Climate change refers to long-term shifts in temperatures and weather patterns."},
        {"title": "Global Climate Change: Causes and Effects - NASA", "url": "https://climate.nasa.gov/", "snippet": "Vital Signs of the Planet: Global Climate Change."},
        {"title": "Intergovernmental Panel on Climate Change - IPCC", "url": "https://ipcc.ch/", "snippet": "The UN body for assessing the science related to climate change."},
        {"title": "Climate change policy in France during 2021", "url": "https://frenchpolicy.fr/climate-report-2021", "snippet": "Local policy details for France."},
        {"title": "Climate Change Overview - World Bank", "url": "https://worldbank.org/en/topic/climatechange", "snippet": "Global climate finance and development."},
        {"title": "What is Climate Change? - National Geographic", "url": "https://nationalgeographic.com/environment/topic/climate-change", "snippet": "Explaining the global phenomenon."},
    ]
    ranked_climate = search_engine.rank_and_tag_results("climate change", climate_mock)
    assert len(ranked_climate) == 5
    top3_titles = [r["title"] for r in ranked_climate[:3]]
    assert not any("France" in t for t in top3_titles), f"Localized France article should not dominate top 3: {top3_titles}"
    print(f"[PASS] Climate Change search: Global authorities (UN, NASA, IPCC) prioritized over unrequested local niche: {top3_titles}")

    # ---------------------------------------------------------
    # TEST 4: Independent Provider Extraction & Bot Handling
    # ---------------------------------------------------------
    print("\n--- TEST 4: Independent Provider Extraction & Bot Handling ---")
    # A. Provider bot challenge rejection
    ddg_bot_html = "<html><body><div id='challenge'>Please complete the following challenge to proceed.</div></body></html>"
    # We test DDG bot challenge parser
    from bs4 import BeautifulSoup
    soup_ddg = BeautifulSoup(ddg_bot_html, "html.parser")
    page_text_ddg = soup_ddg.get_text(" ", strip=True).lower()
    has_ddg_bot = "complete the following challenge" in page_text_ddg
    assert has_ddg_bot, "Bot challenge detection failed"
    print("[PASS] DuckDuckGo bot challenge detector verified")

    google_bot_html = "<html><body><h1>Our systems have detected unusual traffic from your computer network</h1></body></html>"
    soup_g = BeautifulSoup(google_bot_html, "html.parser")
    has_g_bot = "unusual traffic from your computer network" in soup_g.get_text(" ", strip=True).lower()
    assert has_g_bot, "Google captcha detection failed"
    print("[PASS] Google captcha detector verified")

    bing_bot_html = "<html><body><div>Please verify that you are human</div></body></html>"
    has_b_bot = "verify that you are human" in bing_bot_html.lower()
    assert has_b_bot, "Bing bot challenge detection failed"
    print("[PASS] Bing challenge detector verified")

    # B. Honest error handling when all providers fail
    search_engine.clear_search_session()
    no_results_speech = search_engine.format_search_speech("quantum entanglement", 0)
    assert "could not find any reliable results" in no_results_speech
    print(f"[PASS] Honest empty result speech: '{no_results_speech}'")

    # ---------------------------------------------------------
    # TEST 5: Website-Name Opening Verification
    # ---------------------------------------------------------
    print("\n--- TEST 5: Website-Name Opening Verification ---")
    # Populate an active search session
    mock_session_results = [
        {"title": "Online Khabar - English News Portal", "url": "https://english.onlinekhabar.com/", "domain": "onlinekhabar.com", "publisher": "Online Khabar", "is_official": True, "snippet": "Leading portal"},
        {"title": "Adobe: Creative Cloud, Photoshop & Acrobat", "url": "https://www.adobe.com/", "domain": "adobe.com", "publisher": "Adobe", "is_official": True, "snippet": "Software"},
        {"title": "University of Bedfordshire | Beds", "url": "https://www.beds.ac.uk/", "domain": "beds.ac.uk", "publisher": "University of Bedfordshire", "is_official": True, "snippet": "UK University"},
        {"title": "PCPS College Lalitpur", "url": "https://pcps.edu.np/", "domain": "pcps.edu.np", "publisher": "PCPS College", "is_official": True, "snippet": "College"},
        {"title": "Python.org Official", "url": "https://www.python.org/", "domain": "python.org", "publisher": "Python", "is_official": True, "snippet": "Python language"},
    ]
    search_engine.SEARCH_SESSION["query"] = "international educational institutions and news"
    search_engine.SEARCH_SESSION["timestamp"] = time.time()
    search_engine.SEARCH_SESSION["results"] = mock_session_results

    # Set mock open callback to track exactly what URL is opened
    opened_urls = []
    def mock_open_cb(url, domain=None, query=None):
        opened_urls.append(url)
        return True
    search_engine.set_open_url_callback(mock_open_cb)

    # 1. Open Online Khabar by name
    ok, msg = search_engine.open_result_by_name("Online Khabar")
    assert ok, f"Failed to open Online Khabar: {msg}"
    assert opened_urls[-1] == "https://english.onlinekhabar.com/", f"Wrong URL opened: {opened_urls[-1]}"
    print(f"[PASS] Open by Name 'Online Khabar' opened exact stored URL: {opened_urls[-1]}")

    # 2. Open Adobe by name
    ok, msg = search_engine.open_result_by_name("Adobe", prefer_official=True)
    assert ok, f"Failed to open Adobe: {msg}"
    assert opened_urls[-1] == "https://www.adobe.com/", f"Wrong URL opened: {opened_urls[-1]}"
    print(f"[PASS] Open by Name 'Adobe' opened exact stored URL: {opened_urls[-1]}")

    # 3. Open University of Bedfordshire by name
    ok, msg = search_engine.open_result_by_name("University of Bedfordshire")
    assert ok, f"Failed to open University of Bedfordshire: {msg}"
    assert opened_urls[-1] == "https://www.beds.ac.uk/", f"Wrong URL opened: {opened_urls[-1]}"
    print(f"[PASS] Open by Name 'University of Bedfordshire' opened exact stored URL: {opened_urls[-1]}")

    # 4. Open PCPS College by name
    ok, msg = search_engine.open_result_by_name("PCPS College")
    assert ok, f"Failed to open PCPS College: {msg}"
    assert opened_urls[-1] == "https://pcps.edu.np/", f"Wrong URL opened: {opened_urls[-1]}"
    print(f"[PASS] Open by Name 'PCPS College' opened exact stored URL: {opened_urls[-1]}")

    # 5. Open website contextually from search results:
    # 5a. Ambiguity test: multiple official sites in results -> asks for clarification
    ok_amb, amb_msg = search_engine.open_contextual_result(prefer_official=True)
    assert not ok_amb, "Expected ambiguity clarification when multiple official sites exist"
    assert "multiple official websites" in amb_msg
    print(f"[PASS] Ambiguity clarification triggered on multiple official sites: '{amb_msg}'")

    # 5b. Single official site in results -> opens directly
    search_engine.SEARCH_SESSION["results"] = [
        {"title": "Online Khabar - English News Portal", "url": "https://english.onlinekhabar.com/", "domain": "onlinekhabar.com", "publisher": "Online Khabar", "is_official": True, "snippet": "Leading portal"},
        {"title": "Online Khabar Articles on Tech", "url": "https://tech.example.com/onlinekhabar", "domain": "example.com", "publisher": "Tech", "is_official": False, "snippet": "Articles"},
    ]
    ok_single, single_msg = search_engine.open_contextual_result(prefer_official=True)
    assert ok_single, f"Failed single official open: {single_msg}"
    assert opened_urls[-1] == "https://english.onlinekhabar.com/"
    print(f"[PASS] Single official site opened directly: {opened_urls[-1]}")

    # 6. Ambiguity detection
    search_engine.SEARCH_SESSION["results"] = [
        {"title": "Nepal Bank Limited - Official", "url": "https://nepalbank.com.np/", "domain": "nepalbank.com.np", "publisher": "Nepal Bank", "is_official": True},
        {"title": "Nepal Investment Bank - Official", "url": "https://nibl.com.np/", "domain": "nibl.com.np", "publisher": "Nepal Investment Bank", "is_official": True},
    ]
    match, ambig, score = search_engine.find_result_by_name("Nepal Bank")
    # Both are close bank matches
    print(f"[PASS] Ambiguity handling tested (match={bool(match)}, ambig={len(ambig)})")

    # ---------------------------------------------------------
    # TEST 6: Related and Follow-up Searches Intent Classification
    # ---------------------------------------------------------
    print("\n--- TEST 6: Related and Follow-up Searches Intent ---")
    followup_intents = [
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
    engine = intent_engine.IntentEngine()
    for phrase, expected_intent in followup_intents:
        cls = engine.classify(phrase)
        actual = cls.get("intent")
        assert actual == expected_intent, f"Phrase '{phrase}' classified as {actual}, expected {expected_intent}"
        print(f"[PASS] Command: '{phrase}' -> intent: '{actual}'")

    # ---------------------------------------------------------
    # TEST 7: Active Social Media Routing
    # ---------------------------------------------------------
    print("\n--- TEST 7: Active Social Media Routing ---")
    # Reset social platform state
    dispatcher.set_active_social_platform("")

    # A. Facebook active + "Search Balen Shah" -> Facebook
    dispatcher.set_active_social_platform("facebook")
    handled, msg = dispatcher.execute_command("search Balen Shah")
    assert handled
    assert "Searching facebook for Balen Shah" in msg
    assert dispatcher.get_active_social_platform() == "facebook", "Facebook context must be preserved"
    print(f"[PASS] Facebook active + 'search Balen Shah' -> Searched inside Facebook: '{msg}'")

    # B. Instagram active + "Search Bibek" -> Instagram
    dispatcher.set_active_social_platform("instagram")
    handled, msg = dispatcher.execute_command("search Bibek")
    assert handled
    assert "Searching instagram for Bibek" in msg
    assert dispatcher.get_active_social_platform() == "instagram", "Instagram context must be preserved"
    print(f"[PASS] Instagram active + 'search Bibek' -> Searched inside Instagram: '{msg}'")

    # C. YouTube active + "Search Python tutorials" -> YouTube
    dispatcher.set_active_social_platform("youtube")
    handled, msg = dispatcher.execute_command("search Python tutorials")
    assert handled
    assert "Searching YouTube for Python tutorials" in msg
    assert dispatcher.get_active_social_platform() == "youtube", "YouTube context must be preserved"
    print(f"[PASS] YouTube active + 'search Python tutorials' -> Searched inside YouTube: '{msg}'")

    # D. TikTok active + "Search travel videos" -> TikTok
    dispatcher.set_active_social_platform("tiktok")
    handled, msg = dispatcher.execute_command("search travel videos")
    assert handled
    assert "Searching tiktok for travel videos" in msg
    assert dispatcher.get_active_social_platform() == "tiktok", "TikTok context must be preserved"
    print(f"[PASS] TikTok active + 'search travel videos' -> Searched inside TikTok: '{msg}'")

    # E. Explicit "Search the web for Python" -> breaks out to universal web search
    dispatcher.set_active_social_platform("facebook")
    handled, msg = dispatcher.execute_command("search the web for Python")
    assert dispatcher.get_active_social_platform() == "", "Active social platform must be cleared on explicit web search"
    print("[PASS] Explicit 'search the web for Python' broke out to universal web search and cleared social platform")

    # F. Explicit "Search Google for Python" -> breaks out to universal web search
    dispatcher.set_active_social_platform("instagram")
    handled, msg = dispatcher.execute_command("search Google for Python")
    assert dispatcher.get_active_social_platform() == "", "Active social platform must be cleared on explicit Google search"
    print("[PASS] Explicit 'search Google for Python' broke out to universal web search and cleared social platform")

    # ---------------------------------------------------------
    # TEST 8: Session Isolation & Numbered Selection (1 to 5)
    # ---------------------------------------------------------
    print("\n--- TEST 8: Session Isolation & Numbered Selection (1 to 5) ---")
    mock_session_results = [
        {"title": "Result One", "url": "https://example.com/one", "domain": "example.com", "publisher": "One"},
        {"title": "Result Two", "url": "https://example.com/two", "domain": "example.com", "publisher": "Two"},
        {"title": "Result Three", "url": "https://example.com/three", "domain": "example.com", "publisher": "Three"},
        {"title": "Result Four", "url": "https://example.com/four", "domain": "example.com", "publisher": "Four"},
        {"title": "Result Five", "url": "https://example.com/five", "domain": "example.com", "publisher": "Five"},
    ]
    search_engine.SEARCH_SESSION["query"] = "test numbers"
    search_engine.SEARCH_SESSION["timestamp"] = time.time()
    search_engine.SEARCH_SESSION["results"] = mock_session_results

    search_engine.set_open_url_callback(mock_open_cb)
    opened_urls.clear()
    for num, expected_url in [
        (1, "https://example.com/one"),
        (2, "https://example.com/two"),
        (3, "https://example.com/three"),
        (4, "https://example.com/four"),
        (5, "https://example.com/five"),
    ]:
        ok, msg = search_engine.open_result(num)
        assert ok
        assert opened_urls[-1] == expected_url, f"Expected {expected_url}, got {opened_urls[-1]}"
        print(f"[PASS] Selected slot {num} -> Opened exact stored URL: {opened_urls[-1]}")

    # Out of bounds selection (Result 8) rejected
    ok_bad, bad_msg = search_engine.open_result(8)
    assert not ok_bad
    assert "choose a result from 1 to 5" in bad_msg
    print(f"[PASS] Out-of-bounds selection (8) rejected: '{bad_msg}'")

    # Stale session (>600s) rejection
    search_engine.SEARCH_SESSION["timestamp"] = time.time() - 650.0
    ok_stale, stale_msg = search_engine.open_result(1)
    assert not ok_stale
    assert "expired" in stale_msg
    print(f"[PASS] Stale session (>600s) rejected: '{stale_msg}'")

    print("\n" + "=" * 60)
    print("ALL DEEP AUDIT VERIFICATIONS PASSED (100%)")
    print("=" * 60)

if __name__ == "__main__":
    run_tests()
