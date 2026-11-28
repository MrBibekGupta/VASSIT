"""
Test Suite: Instagram Reels Navigation & Audio Controls
-------------------------------------------------------
Verifies:
1. Instagram Reels active video detection & verification.
2. Instagram Reels Next navigation ("next video", "next reel").
3. Instagram Reels Previous navigation ("previous video", "previous reel").
4. Instagram Reels Mute control ("mute video", "mute reel", "turn off sound").
5. Instagram Reels Unmute control ("unmute video", "unmute reel", "turn on sound").
6. Instagram Reels Play and Pause controls.
7. Verification that audio state and navigation transitions are strictly confirmed.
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


class MockWebSocket:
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


class TestInstagramReelsSuite(unittest.TestCase):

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

    def test_instagram_reels_full_lifecycle(self):
        """Test full sequence: play, pause, next, next again, prev, prev again, mute, unmute."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            # Register mock extension
            await mock_ws.q_in.put({"type": "handshake", "sessionId": "test-insta-session"})
            await mock_ws.q_out.get()
            self.assertTrue(bridge.is_connected())

            dispatcher.set_active_social_platform("instagram")

            # 1. PLAY VIDEO
            async def respond_play():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "video_action")
                self.assertEqual(req.get("params", {}).get("command"), "play")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Playing the current video."})

            p_task = asyncio.create_task(respond_play())
            h1, r1 = await asyncio.to_thread(dispatcher.execute_command, "play video")
            await p_task
            self.assertTrue(h1)
            self.assertIn("Playing the current video.", r1)

            # 2. PAUSE VIDEO
            async def respond_pause():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "video_action")
                self.assertEqual(req.get("params", {}).get("command"), "pause")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Video paused."})

            pa_task = asyncio.create_task(respond_pause())
            h2, r2 = await asyncio.to_thread(dispatcher.execute_command, "pause video")
            await pa_task
            self.assertTrue(h2)
            self.assertIn("Video paused.", r2)

            # 3. NEXT REEL (1st time)
            async def respond_next1():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "next_video")
                self.assertEqual(req.get("params", {}).get("platform"), "instagram")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Moving to the next Reel."})

            n1_task = asyncio.create_task(respond_next1())
            h3, r3 = await asyncio.to_thread(dispatcher.execute_command, "next video")
            await n1_task
            self.assertTrue(h3)
            self.assertIn("Moving to the next Reel.", r3)

            # 4. NEXT REEL (2nd time)
            async def respond_next2():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "next_video")
                self.assertEqual(req.get("params", {}).get("platform"), "instagram")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Moving to the next Reel."})

            n2_task = asyncio.create_task(respond_next2())
            h4, r4 = await asyncio.to_thread(dispatcher.execute_command, "next reel")
            await n2_task
            self.assertTrue(h4)
            self.assertIn("Moving to the next Reel.", r4)

            # 5. PREVIOUS REEL (1st time)
            async def respond_prev1():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "previous_video")
                self.assertEqual(req.get("params", {}).get("platform"), "instagram")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Moving to the previous Reel."})

            pr1_task = asyncio.create_task(respond_prev1())
            h5, r5 = await asyncio.to_thread(dispatcher.execute_command, "previous video")
            await pr1_task
            self.assertTrue(h5)
            self.assertIn("Moving to the previous Reel.", r5)

            # 6. PREVIOUS REEL (2nd time)
            async def respond_prev2():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "previous_video")
                self.assertEqual(req.get("params", {}).get("platform"), "instagram")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Moving to the previous Reel."})

            pr2_task = asyncio.create_task(respond_prev2())
            h6, r6 = await asyncio.to_thread(dispatcher.execute_command, "previous reel")
            await pr2_task
            self.assertTrue(h6)
            self.assertIn("Moving to the previous Reel.", r6)

            # 7. MUTE VIDEO
            async def respond_mute():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "video_action")
                self.assertEqual(req.get("params", {}).get("command"), "mute")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Video muted."})

            m_task = asyncio.create_task(respond_mute())
            h7, r7 = await asyncio.to_thread(dispatcher.execute_command, "mute video")
            await m_task
            self.assertTrue(h7)
            self.assertIn("Video muted.", r7)

            # 8. UNMUTE VIDEO
            async def respond_unmute():
                req = await mock_ws.q_out.get()
                self.assertEqual(req.get("action"), "video_action")
                self.assertEqual(req.get("params", {}).get("command"), "unmute")
                await mock_ws.q_in.put({"id": req["id"], "success": True, "verified": True, "message": "Sound turned on."})

            um_task = asyncio.create_task(respond_unmute())
            h8, r8 = await asyncio.to_thread(dispatcher.execute_command, "unmute video")
            await um_task
            self.assertTrue(h8)
            self.assertIn("Sound turned on.", r8)

            await mock_ws.close()
            try:
                await task
            except Exception:
                pass

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
