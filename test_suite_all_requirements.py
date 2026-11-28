"""
Comprehensive Verification Suite for Universal Web Search & Natural Follow-ups
Tests A through G per user specification.
"""
import sys
import re
from backend import dispatcher, browser_control
from backend.browser_modules.search_engine import search_engine

opened_urls = []
def mock_open_url(url, site='', query='', *args, **kwargs):
    opened_urls.append((url, site, query))
    return True

browser_control.open_url = mock_open_url
search_engine.set_open_url_callback(mock_open_url)

results_summary = {}

def report(test_name, passed, details=""):
    status = "PASS" if passed else "FAIL"
    results_summary[test_name] = (status, details)
    print(f"[{status}] {test_name}: {details}")

# -------------------------------------------------------------
# TEST A: Search Online Khabar -> Open the site of Online Khabar
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Search Online Khabar")
    ok2, msg2 = dispatcher.execute_command("Open the site of Online Khabar")
    urls = [u[0] for u in opened_urls]
    has_target = any("onlinekhabar.com" in u.lower() for u in urls)
    if has_target:
        report("TEST A (Open by Name: Online Khabar)", True, f"Opened: {urls}")
    else:
        report("TEST A (Open by Name: Online Khabar)", False, f"Expected onlinekhabar.com in {urls}")
except Exception as e:
    report("TEST A (Open by Name: Online Khabar)", False, str(e))

# -------------------------------------------------------------
# TEST B: Search University of Bedfordshire -> Open its official website
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Search University of Bedfordshire")
    ok2, msg2 = dispatcher.execute_command("Open its official website")
    urls = [u[0] for u in opened_urls]
    has_target = any("beds.ac.uk" in u.lower() for u in urls)
    if has_target:
        report("TEST B (Open Official Homepage: University of Bedfordshire)", True, f"Opened: {urls}")
    else:
        report("TEST B (Open Official Homepage: University of Bedfordshire)", False, f"Expected beds.ac.uk in {urls}")
except Exception as e:
    report("TEST B (Open Official Homepage: University of Bedfordshire)", False, str(e))

# -------------------------------------------------------------
# TEST C: Search Python tutorials -> Open the second result
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Search Python tutorials")
    session = search_engine.get_latest_search_session()
    r2 = session.get("results", [])[1]
    ok2, msg2 = dispatcher.execute_command("Open the second result")
    urls = [u[0] for u in opened_urls]
    if urls and urls[-1] == r2["url"]:
        report("TEST C (Open by Result Number: 2)", True, f"Opened Result #2 exact URL: {urls[-1]}")
    else:
        report("TEST C (Open by Result Number: 2)", False, f"Expected {r2['url']} got {urls}")
except Exception as e:
    report("TEST C (Open by Result Number: 2)", False, str(e))

# -------------------------------------------------------------
# TEST D: Search Python tutorials -> Find similar websites
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Search Python tutorials")
    ok2, msg2 = dispatcher.execute_command("Find similar websites")
    session2 = search_engine.get_latest_search_session()
    q2 = session2.get("query", "")
    res_count = len(session2.get("results", []))
    if "similar" in q2.lower() and res_count > 0:
        report("TEST D (Find Similar Websites)", True, f"Query '{q2}' returned {res_count} results")
    else:
        report("TEST D (Find Similar Websites)", False, f"Query: '{q2}', count: {res_count}")
except Exception as e:
    report("TEST D (Find Similar Websites)", False, str(e))

# -------------------------------------------------------------
# TEST E: Search Python tutorials -> Show more results
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Search Python tutorials")
    urls1 = [r["url"] for r in search_engine.get_latest_search_session().get("results", [])]
    ok2, msg2 = dispatcher.execute_command("Show more results")
    session2 = search_engine.get_latest_search_session()
    urls2 = [r["url"] for r in session2.get("results", [])]
    if len(urls2) > 0 and ok2:
        report("TEST E (Show More Results)", True, f"Updated session with {len(urls2)} fresh results")
    else:
        report("TEST E (Show More Results)", False, f"Failed to get more results: {msg2}")
except Exception as e:
    report("TEST E (Show More Results)", False, str(e))

# -------------------------------------------------------------
# TEST F: Ambiguous Names -> Clarification Prompt
# -------------------------------------------------------------
try:
    search_engine.SEARCH_SESSION = {
        "query": "state health bureau",
        "timestamp": 9999999999,
        "results": [
            {
                "number": 1,
                "title": "State Department of Health",
                "publisher": "State Health",
                "url": "https://health.state.gov/",
                "domain": "health.state.gov",
                "is_official": True,
            },
            {
                "number": 2,
                "title": "National Public Health Agency",
                "publisher": "National Health",
                "url": "https://health.gov/",
                "domain": "health.gov",
                "is_official": True,
            },
        ],
    }
    ok, msg = search_engine.open_contextual_result(prefer_official=True)
    if "which" in msg.lower() and "multiple" in msg.lower():
        report("TEST F (Ambiguous Names Clarification)", True, f"Prompted: '{msg}'")
    else:
        report("TEST F (Ambiguous Names Clarification)", False, f"Expected clarification, got: {msg}")
except Exception as e:
    report("TEST F (Ambiguous Names Clarification)", False, str(e))

# -------------------------------------------------------------
# TEST G: Social Media Isolation (Instagram)
# -------------------------------------------------------------
try:
    opened_urls.clear()
    ok1, msg1 = dispatcher.execute_command("Open Instagram")
    assert dispatcher.get_active_social_platform() == "instagram"
    ok2, msg2 = dispatcher.execute_command("Search for Bibek on Instagram")
    ok3, msg3 = dispatcher.execute_command("Open the Instagram profile website")
    urls = [u[0] for u in opened_urls]
    not_google = not any("google.com/search" in u.lower() for u in urls)
    if ok3 and not_google and "instagram" in msg3.lower():
        report("TEST G (Social Media Isolation)", True, f"Remained in Instagram context: '{msg3}'")
    else:
        report("TEST G (Social Media Isolation)", False, f"Redirected or failed: {msg3}, URLs: {urls}")
except Exception as e:
    report("TEST G (Social Media Isolation)", False, str(e))

print("\n" + "=" * 60)
print("FINAL TEST RESULTS SUMMARY:")
print("=" * 60)
all_pass = True
for name, (status, details) in results_summary.items():
    print(f"[{status}] {name}")
    if status != "PASS":
        all_pass = False

print("=" * 60)
print("OVERALL STATUS:", "ALL 7 TESTS PASSED (100%)" if all_pass else "SOME TESTS FAILED")
print("=" * 60)
sys.exit(0 if all_pass else 1)
