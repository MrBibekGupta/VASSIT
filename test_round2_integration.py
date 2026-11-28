"""
ROUND 2: Integration and Actual Browser Testing Suite
Executes live end-to-end command workflows and verifies exact URL mapping.
"""
from backend import dispatcher, browser_control
from backend.browser_modules.search_engine import search_engine

browser_actions = []
def tracking_open_url(url, site="", query="", *args, **kwargs):
    browser_actions.append({"url": url, "site": site, "query": query})
    return True

browser_control.open_url = tracking_open_url
search_engine.set_open_url_callback(tracking_open_url)

results = {}

def log_test(name, condition, details=""):
    status = "PASS" if condition else "FAIL"
    results[name] = (status, details)
    print(f"[{status}] {name}: {details}")

print("=== ROUND 2: INTEGRATION AND ACTUAL BROWSER TESTING ===")

# Test 2.1: Online Khabar Universal Search and Named Website Opening
search_engine.clear_search_session()
browser_actions.clear()
ok1, msg1 = dispatcher.execute_command("Search the web for Online Khabar")
session = search_engine.get_active_search_session()
r_list = session.get("results", [])
log_test("2.1a Search Online Khabar", ok1 and len(r_list) == 5, f"Retrieved {len(r_list)} results")

browser_actions.clear()
ok2, msg2 = dispatcher.execute_command("Open the site of Online Khabar")
opened_url = browser_actions[-1]["url"] if browser_actions else ""
log_test("2.1b Open Site of Online Khabar", ok2 and "onlinekhabar.com" in opened_url, f"Opened URL: {opened_url}")

# Test 2.2: University of Bedfordshire and Contextual Official Opening
search_engine.clear_search_session()
browser_actions.clear()
ok3, msg3 = dispatcher.execute_command("Search the web for University of Bedfordshire")
session2 = search_engine.get_active_search_session()
r2_list = session2.get("results", [])
log_test("2.2a Search University of Bedfordshire", ok3 and len(r2_list) == 5, f"Retrieved {len(r2_list)} results")

browser_actions.clear()
ok4, msg4 = dispatcher.execute_command("Open its official website")
opened_beds = browser_actions[-1]["url"] if browser_actions else ""
log_test("2.2b Open Official Bedfordshire Homepage", ok4 and "beds.ac.uk" in opened_beds, f"Opened URL: {opened_beds}")

# Test 2.3: Python Tutorials and Selection of Results 1 to 5
search_engine.clear_search_session()
ok5, msg5 = dispatcher.execute_command("Search the web for Python tutorials")
session3 = search_engine.get_active_search_session()
py_results = session3.get("results", [])

for num in [1, 2, 3, 4, 5]:
    browser_actions.clear()
    expected_url = py_results[num - 1]["url"]
    ok_sel, msg_sel = dispatcher.execute_command(f"Open result number {num}")
    opened = browser_actions[-1]["url"] if browser_actions else ""
    log_test(f"2.3 Selection Result #{num}", ok_sel and opened == expected_url, f"Opened {opened}")

# Test 2.4: Follow-up Search - Find Similar Websites
browser_actions.clear()
ok_sim, msg_sim = dispatcher.execute_command("Find similar websites")
sim_session = search_engine.get_active_search_session()
log_test("2.4 Find Similar Websites", ok_sim and "similar" in sim_session["query"].lower(), f"Updated query: {sim_session['query']}")

# Test 2.5: Follow-up Search - Show More Results
browser_actions.clear()
ok_more, msg_more = dispatcher.execute_command("Show more results")
more_session = search_engine.get_active_search_session()
log_test("2.5 Show More Results", ok_more and len(more_session["results"]) == 5, f"Results count: {len(more_session['results'])}")

# Test 2.6: Ambiguity Handling
search_engine.SEARCH_SESSION = {
    "query": "environmental agency",
    "timestamp": 9999999999,
    "results": [
        {"number": 1, "title": "State Environment Bureau", "url": "https://environment.state.gov/", "domain": "environment.state.gov", "is_official": True},
        {"number": 2, "title": "Federal Environment Agency", "url": "https://environment.gov/", "domain": "environment.gov", "is_official": True},
    ],
}
browser_actions.clear()
ok_ambig, msg_ambig = search_engine.open_contextual_result(prefer_official=True)
log_test("2.6 Ambiguous Official Clarification", ok_ambig is False and "which" in msg_ambig.lower(), f"Prompt: {msg_ambig}")

# Test 2.7: Social Media Search Isolation
dispatcher.set_active_social_platform("instagram")
browser_actions.clear()
ok_ig, msg_ig = dispatcher.execute_command("Search Bibek")
log_test("2.7 Social Search Isolation", ok_ig and browser_actions and browser_actions[-1]["site"] == "instagram", f"Routed to: {browser_actions[-1] if browser_actions else None}")

print("\n" + "=" * 60)
print("ROUND 2 INTEGRATION SUMMARY:")
print("=" * 60)
all_pass = all(s == "PASS" for s, _ in results.values())
for name, (status, details) in results.items():
    print(f"[{status}] {name}")
print(f"ROUND 2 OVERALL: {'PASS (100%)' if all_pass else 'FAIL'}")
