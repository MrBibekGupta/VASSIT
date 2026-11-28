"""FastAPI REST and WebSocket Integration Test Suite."""

import asyncio
import json
import time
import requests
import websockets

BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/api/ws"

def run_tests():
    print("\n--- Running FastAPI Endpoint Tests ---")

    # 1. Health
    r = requests.get(f"{BASE_URL}/api/health", timeout=5)
    print(f"1. GET /api/health: Status {r.status_code}, Body: {r.json()}")
    assert r.status_code == 200
    assert r.json().get("success") is True
    assert r.json().get("database") == "connected"

    # 2. Conversations
    r = requests.get(f"{BASE_URL}/api/conversations?skip=0&limit=5", timeout=5)
    print(f"2. GET /api/conversations: Status {r.status_code}, Count: {r.json().get('count')}, Total: {r.json().get('total')}")
    assert r.status_code == 200
    assert r.json().get("success") is True

    # 3. Command execution
    r = requests.post(f"{BASE_URL}/api/command", json={"command": "hello"}, timeout=10)
    print(f"3. POST /api/command: Status {r.status_code}, Response: '{r.json().get('response')}'")
    assert r.status_code == 200
    assert r.json().get("handled") is True

    # 4. Voice status
    r = requests.get(f"{BASE_URL}/api/voice/status", timeout=5)
    print(f"4. GET /api/voice/status: Status {r.status_code}, Body: {r.json()}")
    assert r.status_code == 200
    assert r.json().get("running") is True

    # 5. Voice pause
    r = requests.post(f"{BASE_URL}/api/voice/pause", timeout=5)
    print(f"5. POST /api/voice/pause: Status {r.status_code}, Paused: {r.json().get('paused')}")
    assert r.status_code == 200
    assert r.json().get("paused") is True

    # 6. Voice resume
    r = requests.post(f"{BASE_URL}/api/voice/resume", timeout=5)
    print(f"6. POST /api/voice/resume: Status {r.status_code}, Paused: {r.json().get('paused')}")
    assert r.status_code == 200
    assert r.json().get("paused") is False

    # 7. WebSocket live connection & message check
    async def test_ws():
        print("7. Testing WebSocket /api/ws connection...")
        async with websockets.connect(WS_URL) as ws:
            msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(msg)
            print(f"   Received initial WS event: type='{data.get('type')}', status='{data.get('status')}'")
            assert data.get("type") == "connected"
            # Send pause via WS
            await ws.send(json.dumps({"type": "pause"}))
            await asyncio.sleep(0.5)
            # Send resume via WS
            await ws.send(json.dumps({"type": "resume"}))
            await asyncio.sleep(0.5)
            print("   WebSocket bi-directional communication: PASS")

    asyncio.run(test_ws())
    print("--- ALL REST AND WEBSOCKET TESTS PASSED ---\n")

if __name__ == "__main__":
    run_tests()
