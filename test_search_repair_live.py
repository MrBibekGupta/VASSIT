import json
import urllib.request
import time

def post(url, data, timeout=60):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def get(url, timeout=60):
    req = urllib.request.Request(
        url,
        headers={"Content-Type": "application/json"},
        method="GET"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def run_tests():
    print("================================================================")
    print("      LIVE TEST SUITE: VA ASSIST SEARCH & FOLLOW-UPS           ")
    print("================================================================")

    # Test 1: Search for Kantipur news
    print("\n--- TEST 1: Command 'Search for Kantipur news' ---")
    t0 = time.time()
    res1 = post("http://127.0.0.1:8000/api/command", {"command": "Search for Kantipur news"})
    elapsed1 = time.time() - t0
    print(f"Elapsed: {elapsed1:.2f}s")
    print("Response success:", res1.get("success"))
    print("Spoken response:", res1.get("message"))
    conv_id = res1.get("conversationId")
    title = res1.get("conversationTitle")
    print(f"Conversation: {conv_id} | Title: {title}")
    assert res1.get("success") is True, "Search command reported failure"
    assert "could not extract" not in res1.get("message", "").lower(), f"Unexpected failure in response: {res1.get('message')}"
    assert "kantipur and news" not in res1.get("message", "").lower(), "Found corrupted query 'kantipur and news'!"
    assert any(w in res1.get("message", "").lower() for w in ("top", "result", "found")), f"Message should confirm results found: {res1.get('message')}"

    # Test 2: Open the first result
    print("\n--- TEST 2: Command 'Open the first result' ---")
    time.sleep(2.0)
    res2 = post("http://127.0.0.1:8000/api/command", {"command": "Open the first result"})
    print("Response success:", res2.get("success"))
    print("Spoken response:", res2.get("message"))
    assert res2.get("success") is True
    assert "opening" in res2.get("message", "").lower() or "first" in res2.get("message", "").lower(), f"Failed opening: {res2.get('message')}"

    # Test 3: Read the headlines
    print("\n--- TEST 3: Command 'Read the headlines' ---")
    time.sleep(2.0)
    res3 = post("http://127.0.0.1:8000/api/command", {"command": "Read the headlines"})
    print("Response success:", res3.get("success"))
    print("Spoken response (first 200 chars):", res3.get("message", "")[:200])
    assert res3.get("success") is True
    assert "which news site" not in res3.get("message", "").lower()

    # Test 4: Search for BBC news
    print("\n--- TEST 4: Command 'Search for BBC news' ---")
    time.sleep(1.0)
    res4 = post("http://127.0.0.1:8000/api/command", {"command": "Search for BBC news"})
    print("Response success:", res4.get("success"))
    print("Spoken response:", res4.get("message"))
    assert res4.get("success") is True
    assert "could not extract" not in res4.get("message", "").lower()
    assert "bbc and news" not in res4.get("message", "").lower()

    # Test 5: Open the second result
    print("\n--- TEST 5: Command 'Open the second result' ---")
    time.sleep(2.0)
    res5 = post("http://127.0.0.1:8000/api/command", {"command": "Open the second result"})
    print("Response success:", res5.get("success"))
    print("Spoken response:", res5.get("message"))
    assert res5.get("success") is True
    assert "second" in res5.get("message", "").lower()

    # Test 6: Search for Python tutorials
    print("\n--- TEST 6: Command 'Search for Python tutorials' ---")
    time.sleep(1.0)
    res6 = post("http://127.0.0.1:8000/api/command", {"command": "Search for Python tutorials"})
    print("Response success:", res6.get("success"))
    print("Spoken response:", res6.get("message"))
    assert res6.get("success") is True
    assert "could not extract" not in res6.get("message", "").lower()

    # Test 7: Read the results
    print("\n--- TEST 7: Command 'Read the results' ---")
    time.sleep(1.0)
    res7 = post("http://127.0.0.1:8000/api/command", {"command": "Read the results"})
    print("Response success:", res7.get("success"))
    print("Spoken response:", res7.get("message"))
    assert res7.get("success") is True
    assert any(w in res7.get("message", "").lower() for w in ("top results", "python", "tutorial", "result")), f"Read results failed: {res7.get('message')}"

    # Test 8: Repeated Search: 'Search for Kantipur news' again
    print("\n--- TEST 8: Repeated Search: 'Search for Kantipur news' ---")
    time.sleep(1.0)
    res8 = post("http://127.0.0.1:8000/api/command", {"command": "Search for Kantipur news"})
    print("Response success:", res8.get("success"))
    print("Spoken response:", res8.get("message"))
    assert res8.get("success") is True
    assert "could not extract" not in res8.get("message", "").lower()
    assert "kantipur and news" not in res8.get("message", "").lower()

    print("\n>>> ALL 8 LIVE SEARCH VERIFICATIONS PASSED SUCCESSFULLY! <<<")

if __name__ == "__main__":
    run_tests()
