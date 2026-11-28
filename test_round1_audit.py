"""
ROUND 1: Code and Routing Audit Test Suite
Verifies intent classification, active context routing, and separation of concerns.
"""
from backend import dispatcher, browser_control
from backend.intent_engine import IntentEngine
from backend.browser_modules.search_engine import search_engine

engine = IntentEngine()

audit_results = {}

def check(name, condition, details=""):
    status = "PASS" if condition else "FAIL"
    audit_results[name] = (status, details)
    print(f"[{status}] {name}: {details}")

print("=== ROUND 1: CODE AND ROUTING AUDIT ===")

# 1. Platform Opening Intents
for cmd, expected_p in [
    ("open facebook", "facebook"),
    ("open instagram", "instagram"),
    ("open youtube", "youtube"),
    ("open tiktok", "tiktok"),
]:
    c = engine.classify_intent(cmd)
    platform = c.get("platform") or (c.get("module") if c.get("intent") == "open_youtube" else None)
    check(f"Intent {cmd}", platform == expected_p, f"platform={platform}")

# 2. Explicit vs Generic Search Classification
generic_queries = ["Search Balen Shah", "Search Bibek", "Search Python", "Search travel videos"]
for q in generic_queries:
    c = engine.classify_intent(q)
    check(f"Generic {q}", c.get("intent") == "web_search" and c.get("explicit_web") is False, f"explicit_web={c.get('explicit_web')}")

explicit_queries = [
    ("Search the web for Balen Shah", "Balen Shah"),
    ("Search Google for Python", "Python"),
    ("Google travel videos", "travel videos"),
    ("Search online for shoes", "shoes"),
]
for q, expected_query in explicit_queries:
    c = engine.classify_intent(q)
    check(f"Explicit {q}", c.get("intent") == "web_search" and c.get("explicit_web") is True, f"explicit_web={c.get('explicit_web')}")

# 3. Context-Aware Dispatcher Routing
call_log = []
def mock_open_url(url, site="", query="", *args, **kwargs):
    call_log.append((site, query, url))
    return True

browser_control.open_url = mock_open_url

# 3a. Facebook Active Context
dispatcher.set_active_social_platform("facebook")
call_log.clear()
ok, msg = dispatcher.execute_command("Search Balen Shah")
check("Routing Facebook Active", ok and call_log and call_log[-1][0] == "facebook" and "Balen Shah" in call_log[-1][1], f"Called: {call_log}")
check("Preserve Facebook Context", dispatcher.get_active_social_platform() == "facebook", f"active={dispatcher.get_active_social_platform()}")

# 3b. Instagram Active Context
dispatcher.set_active_social_platform("instagram")
call_log.clear()
ok, msg = dispatcher.execute_command("Search Bibek")
check("Routing Instagram Active", ok and call_log and call_log[-1][0] == "instagram" and "Bibek" in call_log[-1][1], f"Called: {call_log}")
check("Preserve Instagram Context", dispatcher.get_active_social_platform() == "instagram", f"active={dispatcher.get_active_social_platform()}")

# 3c. YouTube Active Context
dispatcher.set_active_social_platform("youtube")
call_log.clear()
ok, msg = dispatcher.execute_command("Search Python")
check("Routing YouTube Active", ok and call_log and call_log[-1][0] == "youtube" and "Python" in call_log[-1][1], f"Called: {call_log}")
check("Preserve YouTube Context", dispatcher.get_active_social_platform() == "youtube", f"active={dispatcher.get_active_social_platform()}")

# 3d. TikTok Active Context
dispatcher.set_active_social_platform("tiktok")
call_log.clear()
ok, msg = dispatcher.execute_command("Search travel videos")
check("Routing TikTok Active", ok and call_log and call_log[-1][0] == "tiktok" and "travel videos" in call_log[-1][1], f"Called: {call_log}")
check("Preserve TikTok Context", dispatcher.get_active_social_platform() == "tiktok", f"active={dispatcher.get_active_social_platform()}")

# 3e. Explicit Web Search Breaks Out of Social Context
dispatcher.set_active_social_platform("facebook")
call_log.clear()
ok, msg = dispatcher.execute_command("Search the web for Balen Shah")
check("Explicit Search Breaks Out", dispatcher.get_active_social_platform() == "", f"active={dispatcher.get_active_social_platform()}")

# 4. Result Selection Context Isolation
dispatcher.set_active_social_platform("instagram")
search_engine.SEARCH_SESSION = {
    "query": "python",
    "timestamp": 9999999999,
    "results": [
        {"number": 1, "title": "Python.org", "url": "https://www.python.org/", "domain": "python.org", "is_official": True},
    ]
}
call_log.clear()
ok, msg = dispatcher.execute_command("Open the first result")
check("Result Selection Uses Search Session", ok and call_log and call_log[-1][2] == "https://www.python.org/", f"Opened: {call_log}")

print("\n" + "=" * 60)
print("ROUND 1 AUDIT SUMMARY:")
print("=" * 60)
all_pass = all(s == "PASS" for s, _ in audit_results.values())
for name, (status, details) in audit_results.items():
    print(f"[{status}] {name}")
print(f"ROUND 1 OVERALL: {'PASS (100%)' if all_pass else 'FAIL'}")
