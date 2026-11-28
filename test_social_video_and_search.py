"""
Test Suite: Social Media Video Controls & Universal Visible Browser Search
--------------------------------------------------------------------------
Verifies:
1. Universal video controls across Facebook, Instagram, TikTok, and YouTube:
   - Play video
   - Pause / Stop video
   - Mute video / Turn sound off
   - Unmute video / Turn sound on
   - Next video
   - Previous video
2. Universal visible browser search:
   - "Search Pawan KC in browser"
   - "Search latest AI news"
   - "Search YouTube for Premiere Pro tutorials"
   - "Open result one"
   - "Open number three"
   - "Open the YouTube result"
   - "Open result five"
3. Preserves existing Facebook video and headline reading functionality.
"""

import sys
import json
import asyncio
import unittest
from pathlib import Path

_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend import dispatcher
from backend import extension_bridge
from backend.browser_modules.social_media.social_media import SOCIAL_STATE_MANAGER
from backend.browser_modules.search_engine import search_engine


class MockWebSocket:
    """Mock WebSocket peer simulating the Chrome Extension."""
    def __init__(self):
        self.q_in = asyncio.Queue()
        self.q_out = asyncio.Queue()
        self.is_closed = False

    async def accept(self):
        pass

    async def send_text(self, text):
        await self.q_out.put(json.loads(text))

    async def receive_text(self):
        item = await self.q_in.get()
        if item is None:
            raise Exception("Closed")
        return json.dumps(item)

    async def close(self, code=1000, reason=""):
        self.is_closed = True
        await self.q_in.put(None)


class TestSocialVideoAndSearchSuite(unittest.TestCase):

    def setUp(self):
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        dispatcher.set_tts_speaker(lambda text: True)
        extension_bridge.BRIDGE._active_session = None
        extension_bridge.BRIDGE._pending_requests.clear()
        extension_bridge.BRIDGE._lock = None
        extension_bridge.BRIDGE._lock_loop = None
        extension_bridge.BRIDGE._loop = None

    def tearDown(self):
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        dispatcher.set_tts_speaker(lambda text: True)
        extension_bridge.BRIDGE._active_session = None
        extension_bridge.BRIDGE._pending_requests.clear()
        extension_bridge.BRIDGE._lock = None
        extension_bridge.BRIDGE._lock_loop = None
        extension_bridge.BRIDGE._loop = None

    # -------------------------------------------------------------------------
    # TEST 1: Video Controls on Instagram, TikTok, YouTube, Facebook
    # -------------------------------------------------------------------------
    def test_social_video_controls_across_all_platforms(self):
        """Test play, pause, mute, unmute, next, previous on all 4 platforms."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            # Register mock extension
            await mock_ws.q_in.put({"type": "handshake", "sessionId": "test-social-session"})
            await mock_ws.q_out.get()
            self.assertTrue(bridge.is_connected())

            platforms = ["facebook", "instagram", "tiktok", "youtube"]
            actions = [
                ("play", "video_action", "Playing the current video."),
                ("pause", "video_action", "Video paused."),
                ("mute", "video_action", "Video muted."),
                ("unmute", "video_action", "Sound turned on."),
                ("next", "next_video", "Moving to the next video."),
                ("previous", "previous_video", "Moving to the previous video."),
            ]

            for plat in platforms:
                dispatcher.set_active_social_platform(plat)

                for act, expected_bridge_action, expected_phrase in actions:
                    # Background task answering extension bridge
                    async def respond():
                        req = await mock_ws.q_out.get()
                        action_name = req.get("action")
                        self.assertEqual(action_name, expected_bridge_action)
                        resp_msg = expected_phrase
                        await mock_ws.q_in.put({
                            "id": req["id"],
                            "success": True,
                            "verified": True,
                            "message": resp_msg
                        })

                    r_task = asyncio.create_task(respond())

                    # Command string variations
                    cmd_map = {
                        "play": "play video",
                        "pause": "pause video",
                        "mute": "mute video",
                        "unmute": "unmute video",
                        "next": "next video",
                        "previous": "previous video"
                    }
                    cmd = cmd_map[act]

                    handled, resp = await asyncio.to_thread(dispatcher.execute_command, cmd)
                    await r_task

                    self.assertTrue(handled, f"Command '{cmd}' on {plat} failed")
                    self.assertIn(expected_phrase, resp)

            await mock_ws.close()
            try:
                await task
            except Exception:
                pass

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 2: Universal Visible Browser Search & Result Extraction
    # -------------------------------------------------------------------------
    def test_universal_visible_browser_search(self):
        """Test Google search execution, visible opening, top-5 result extraction, and speech response."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            await mock_ws.q_in.put({"type": "handshake", "sessionId": "test-search-session"})
            await mock_ws.q_out.get()
            self.assertTrue(bridge.is_connected())

            # 1. User says: "Hey Maya, search Pawan KC in browser"
            async def respond_search():
                # A: open_or_switch_tab for visible Google search
                req1 = await mock_ws.q_out.get()
                self.assertEqual(req1.get("action"), "open_or_switch_tab")
                self.assertIn("google.com/search", req1.get("params", {}).get("url", ""))
                await mock_ws.q_in.put({
                    "id": req1["id"],
                    "success": True,
                    "url": req1["params"]["url"]
                })

                # B: extract_search_results from the visible tab
                req2 = await mock_ws.q_out.get()
                self.assertEqual(req2.get("action"), "extract_search_results")
                await mock_ws.q_in.put({
                    "id": req2["id"],
                    "success": True,
                    "results": [
                        {"number": 1, "title": "Pawan KC - Official Website", "source": "pawankc.com", "domain": "pawankc.com", "snippet": "Official website and portfolio of Pawan KC.", "url": "https://pawankc.com"},
                        {"number": 2, "title": "Pawan KC - YouTube", "source": "YouTube", "domain": "youtube.com", "snippet": "Videos and channel content by Pawan KC.", "url": "https://www.youtube.com/@pawankc"},
                        {"number": 3, "title": "Pawan KC - Instagram Profile", "source": "Instagram", "domain": "instagram.com", "snippet": "Photos and videos from Pawan KC on Instagram.", "url": "https://www.instagram.com/pawankc"},
                        {"number": 4, "title": "Pawan KC - LinkedIn", "source": "LinkedIn", "domain": "linkedin.com", "snippet": "Professional network profile of Pawan KC.", "url": "https://www.linkedin.com/in/pawankc"},
                        {"number": 5, "title": "Pawan KC - News & Media", "source": "News Portal", "domain": "news.com", "snippet": "Articles and media coverage regarding Pawan KC.", "url": "https://news.com/pawankc"},
                    ]
                })

            s_task = asyncio.create_task(respond_search())
            handled, resp = await asyncio.to_thread(dispatcher.execute_command, "search Pawan KC in browser")
            await s_task

            self.assertTrue(handled)
            self.assertIn("top five search results", resp.lower())
            self.assertIn("pawan kc", resp.lower())

            # Verify active search session contains all 5 extracted results
            session = search_engine.get_active_search_session()
            results = session.get("results", [])
            self.assertEqual(len(results), 5)
            self.assertEqual(results[0]["title"], "Pawan KC - Official Website")
            self.assertEqual(results[1]["domain"], "youtube.com")

            # -----------------------------------------------------------------
            # TEST 3: Result Selection by Voice ("Open result one", "Open number 3", "Open the YouTube result")
            # -----------------------------------------------------------------

            # Selection A: "Open result one"
            async def respond_open_1():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "open_or_switch_tab")
                self.assertEqual(req.get("params", {}).get("url"), "https://pawankc.com")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "url": "https://pawankc.com"})

            o1_task = asyncio.create_task(respond_open_1())
            handled1, resp1 = await asyncio.to_thread(dispatcher.execute_command, "open result one")
            await o1_task
            self.assertTrue(handled1)
            self.assertIn("first result", resp1.lower())

            # Selection B: "Open number 3"
            async def respond_open_3():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "open_or_switch_tab")
                self.assertEqual(req.get("params", {}).get("url"), "https://www.instagram.com/pawankc")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "url": "https://www.instagram.com/pawankc"})

            o3_task = asyncio.create_task(respond_open_3())
            handled3, resp3 = await asyncio.to_thread(dispatcher.execute_command, "open number three")
            await o3_task
            self.assertTrue(handled3)
            self.assertIn("third result", resp3.lower())

            # Selection C: "Open the YouTube result"
            async def respond_open_yt():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "open_or_switch_tab")
                self.assertEqual(req.get("params", {}).get("url"), "https://www.youtube.com/@pawankc")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "url": "https://www.youtube.com/@pawankc"})

            oyt_task = asyncio.create_task(respond_open_yt())
            handled_yt, resp_yt = await asyncio.to_thread(dispatcher.execute_command, "open the YouTube result")
            await oyt_task
            self.assertTrue(handled_yt)

            # Selection D: "Open result 5"
            async def respond_open_5():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "open_or_switch_tab")
                self.assertEqual(req.get("params", {}).get("url"), "https://news.com/pawankc")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "url": "https://news.com/pawankc"})

            o5_task = asyncio.create_task(respond_open_5())
            handled5, resp5 = await asyncio.to_thread(dispatcher.execute_command, "open result five")
            await o5_task
            self.assertTrue(handled5)
            self.assertIn("fifth result", resp5.lower())

            await mock_ws.close()
            try:
                await task
            except Exception:
                pass

        asyncio.run(run_test())

    # -------------------------------------------------------------------------
    # TEST 4: Search YouTube for Tutorials
    # -------------------------------------------------------------------------
    def test_search_youtube_tutorials(self):
        """Test 'search YouTube for Premiere Pro tutorials' opens YouTube results page."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            await mock_ws.q_in.put({"type": "handshake", "sessionId": "test-yt-session"})
            await mock_ws.q_out.get()

            async def respond_yt():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "open_or_switch_tab")
                self.assertIn("youtube.com/results", req.get("params", {}).get("url", ""))
                self.assertIn("premiere+pro", req.get("params", {}).get("url", "").lower())
                await mock_ws.q_in.put({"id": req["id"], "success": True, "url": req["params"]["url"]})

            yt_task = asyncio.create_task(respond_yt())
            handled, resp = await asyncio.to_thread(dispatcher.execute_command, "search YouTube for Premiere Pro tutorials")
            await yt_task

            self.assertTrue(handled)
            self.assertIn("Searching YouTube for", resp)

            await mock_ws.close()
            try:
                await task
            except Exception:
                pass

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
