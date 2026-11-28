"""
ROUND 3: Independent Final Regression Audit Suite
Comprehensive regression check across all 8 user requirements.
"""
import time
import subprocess
from backend import dispatcher, browser_control
from backend.browser_modules.search_engine import search_engine

regression_results = {}

def assert_test(name, condition, details=""):
    status = "PASS" if condition else "FAIL"
    regression_results[name] = (status, details)
    print(f"[{status}] {name}: {details}")

print("=== ROUND 3: INDEPENDENT FINAL REGRESSION AUDIT ===")

# 1. Social Routing and Context Preservation Matrix
captured_routes = []
def mock_open(url, site="", query="", *args, **kwargs):
    captured_routes.append((site, query, url))
    return True

browser_control.open_url = mock_open
search_engine.set_open_url_callback(mock_open)

# 1a. Facebook context
dispatcher.set_active_social_platform("facebook")
captured_routes.clear()
ok, msg = dispatcher.execute_command("Search Balen Shah")
assert_test("1a. Facebook Context Preserved", ok and captured_routes[-1][0] == "facebook" and dispatcher.get_active_social_platform() == "facebook", f"Site: {captured_routes[-1][0]}")

# 1b. Instagram context
dispatcher.set_active_social_platform("instagram")
captured_routes.clear()
ok, msg = dispatcher.execute_command("Search Bibek")
assert_test("1b. Instagram Context Preserved", ok and captured_routes[-1][0] == "instagram" and dispatcher.get_active_social_platform() == "instagram", f"Site: {captured_routes[-1][0]}")

# 1c. YouTube context
dispatcher.set_active_social_platform("youtube")
captured_routes.clear()
ok, msg = dispatcher.execute_command("Search Python")
assert_test("1c. YouTube Context Preserved", ok and captured_routes[-1][0] == "youtube" and dispatcher.get_active_social_platform() == "youtube", f"Site: {captured_routes[-1][0]}")

# 1d. TikTok context
dispatcher.set_active_social_platform("tiktok")
captured_routes.clear()
ok, msg = dispatcher.execute_command("Search travel videos")
assert_test("1d. TikTok Context Preserved", ok and captured_routes[-1][0] == "tiktok" and dispatcher.get_active_social_platform() == "tiktok", f"Site: {captured_routes[-1][0]}")

# 1e. Explicit Google Search Breakout
captured_routes.clear()
ok, msg = dispatcher.execute_command("Search Google for latest tech news")
assert_test("1e. Explicit Google Breakout", ok and dispatcher.get_active_social_platform() == "", f"Active platform: '{dispatcher.get_active_social_platform()}'")

# 2. Official Website Verification Matrix (Zero False Positives)
info_queries = [
    ("cancer treatment options", "cancer.gov"),
    ("history of nepal", "nepalhistory.org"),
    ("tourist places in pokhara", "pokhara.gov.np"),
    ("learn python online", "python.org"),
]
for q, domain in info_queries:
    is_off = search_engine.detect_official_source(
        q, f"Guide to {q}", domain, f"Information about {q}", search_engine.is_informational_query(q)
    )
    assert_test(f"2. No False Official on '{q}'", is_off is False, f"is_official={is_off}")

entity_queries = [
    ("Online Khabar", "onlinekhabar.com", True),
    ("University of Bedfordshire", "beds.ac.uk", True),
    ("Facebook", "facebook.com", True),
    ("Python", "python.org", True),
]
for entity, domain, expected in entity_queries:
    is_off = search_engine.detect_official_source(
        entity, f"{entity} - Official Site", domain, f"Official website of {entity}", search_engine.is_informational_query(entity)
    )
    assert_test(f"2. Verified Official for '{entity}'", is_off == expected, f"is_official={is_off}")

# 3. Session Isolation & Expiration Matrix
search_engine.SEARCH_SESSION = {
    "query": "active test",
    "session_id": "test_id",
    "timestamp": time.time(),
    "provider": "Bing",
    "results": [{"number": 1, "title": "Test Title", "url": "https://example.com/test", "domain": "example.com", "is_official": False}],
}
active_sess = search_engine.get_active_search_session()
assert_test("3a. Active Session Valid", len(active_sess["results"]) == 1, f"Results: {len(active_sess['results'])}")

# Simulate 700s expiration (TTL = 600s)
search_engine.SEARCH_SESSION["timestamp"] = time.time() - 700
expired_sess = search_engine.get_active_search_session()
assert_test("3b. Stale Session Inactive", len(expired_sess["results"]) == 0, f"Results: {len(expired_sess['results'])}")

ok_exp, msg_exp = search_engine.open_result(1)
assert_test("3c. Stale Selection Blocked", ok_exp is False and "expired" in msg_exp.lower(), f"Message: {msg_exp}")

search_engine.clear_search_session()
cleared_sess = search_engine.get_active_search_session()
assert_test("3d. Clear Session Reset", cleared_sess["query"] == "" and len(cleared_sess["results"]) == 0, "Clean reset")

# 4. Result Selection Commands & Invalid Rejection
search_engine.SEARCH_SESSION = {
    "query": "languages",
    "timestamp": time.time(),
    "provider": "Bing",
    "results": [
        {"number": 1, "title": "Lang 1", "url": "https://example.com/1", "domain": "example.com", "is_official": False},
        {"number": 2, "title": "Lang 2", "url": "https://example.com/2", "domain": "example.com", "is_official": False},
        {"number": 3, "title": "Lang 3", "url": "https://example.com/3", "domain": "example.com", "is_official": False},
        {"number": 4, "title": "Lang 4", "url": "https://example.com/4", "domain": "example.com", "is_official": False},
        {"number": 5, "title": "Lang 5", "url": "https://example.com/5", "domain": "example.com", "is_official": False},
    ],
}
captured_routes.clear()
ok, msg = dispatcher.execute_command("Open the third link")
assert_test("4a. Select Result #3", ok and captured_routes[-1][2] == "https://example.com/3", f"Opened: {captured_routes[-1][2]}")

captured_routes.clear()
ok, msg = dispatcher.execute_command("दोस्रो नतिजा खोल्नुहोस्")
assert_test("4b. Nepali Ordinal Selection", ok and captured_routes[-1][2] == "https://example.com/2", f"Opened: {captured_routes[-1][2]}")

captured_routes.clear()
ok_inv, msg_inv = dispatcher.execute_command("Open result eight")
assert_test("4c. Invalid Result 8 Rejected", ok_inv is True and len(captured_routes) == 0 and "only 5 results" in msg_inv.lower(), f"Message: {msg_inv}")

# 5. Frontend TypeScript Build Verification
build_res = subprocess.run(["npm.cmd", "--prefix", "frontend", "run", "build"], capture_output=True, text=True)
assert_test("5. Frontend Build (tsc & vite)", build_res.returncode == 0, "Build completed cleanly without errors")

print("\n" + "=" * 60)
print("ROUND 3 REGRESSION SUMMARY:")
print("=" * 60)
all_pass = all(s == "PASS" for s, _ in regression_results.values())
for name, (status, details) in regression_results.items():
    print(f"[{status}] {name}")
print(f"ROUND 3 OVERALL: {'PASS (100%)' if all_pass else 'FAIL'}")
