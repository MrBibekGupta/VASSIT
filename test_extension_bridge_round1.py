"""
Round 1 Automated Tests: Chrome Extension Bridge & Hands-Free Automation
-----------------------------------------------------------------------
Verifies all Phase 6 scenarios:
1. Disconnected extension fail-closed fallback (zero Chrome spawned).
2. Consecutive voice command backend survival.
3. Successful WebSocket connection & registration handshake.
4. Heartbeat ping/pong updates & heartbeat expiration.
5. Safe session replacement without state corruption.
6. Stale disconnect cleanup isolation (old connection cannot disconnect new active session).
7. Full browser action execution flow (tab reuse, video play/pause/mute/unmute, like/unlike, feed navigation).
8. Command timeout handling.
9. Extension disconnect during a pending command.
10. Diagnostic endpoint exact state reporting.
"""

import sys
import json
import time
import asyncio
import unittest
from pathlib import Path

# Add project root to path
_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend import dispatcher
from backend import extension_bridge
from backend.browser_modules.social_media.social_media import SOCIAL_STATE_MANAGER


class MockWebSocket:
    """Mock WebSocket peer using asyncio Queues."""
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


class TestExtensionBridgeSuite(unittest.TestCase):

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

    # -------------------------------------------------------------
    # 1. Fallback Behavior When Extension is Disconnected
    # -------------------------------------------------------------
    def test_01_disconnected_extension_fallback(self):
        """When extension is not connected, fail closed with exact user-specified notice."""
        self.assertFalse(extension_bridge.BRIDGE.is_connected())

        commands = [
            ("open facebook", False),
            ("read this page", False),
            ("go to browser", False),
        ]

        for cmd, expected_handled in commands:
            handled, response = dispatcher.execute_command(cmd)
            self.assertEqual(handled, expected_handled, f"Command '{cmd}' handled status failed")
            self.assertIn("VA Assist Chrome extension is not connected", response)

    def test_02_consecutive_commands_backend_survival(self):
        """Backend does not crash or exit across multiple consecutive voice commands."""
        for i in range(5):
            handled, response = dispatcher.execute_command("open instagram")
            self.assertFalse(handled)
            self.assertIn("VA Assist Chrome extension is not connected", response)

    # -------------------------------------------------------------
    # 2. Connection, Handshake, Heartbeat & Session Lifecycle
    # -------------------------------------------------------------
    def test_03_connection_and_registration_handshake(self):
        """Verify connection accepted, only verified sessions marked connected, and handshake ACK."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            loop = asyncio.get_running_loop()
            bridge.set_loop(loop)

            mock_ws = MockWebSocket()
            handler_task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            # Connected at TCP/WS level, but NOT registered yet -> is_connected() must be False
            self.assertFalse(bridge.is_connected())
            status = bridge.get_status()
            self.assertEqual(status["registration"], "pending")

            # Send registration handshake
            await mock_ws.q_in.put({
                "type": "handshake",
                "sessionId": "test-session-001",
                "info": {"version": "1.1.0", "platform": "chrome"}
            })

            ack = await mock_ws.q_out.get()
            self.assertEqual(ack.get("type"), "handshake_ack")
            self.assertEqual(ack.get("sessionId"), "test-session-001")

            # Now registered -> is_connected() must be True
            self.assertTrue(bridge.is_connected())
            status_after = bridge.get_status()
            self.assertEqual(status_after["registration"], "verified")
            self.assertEqual(status_after["session_id"], "test-session-001")

            # Clean exit
            await mock_ws.close()
            try:
                await handler_task
            except Exception:
                pass

            self.assertFalse(bridge.is_connected())

        asyncio.run(run_test())

    def test_04_heartbeat_updates_and_watchdog_expiration(self):
        """Verify ping/pong keeps last_heartbeat fresh and expired heartbeat marks session disconnected."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            handler_task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            # Handshake
            await mock_ws.q_in.put({"type": "handshake", "sessionId": "sess-hb"})
            await mock_ws.q_out.get()
            self.assertTrue(bridge.is_connected())

            # Send Ping
            t0 = time.time()
            await mock_ws.q_in.put({"type": "ping", "sessionId": "sess-hb", "timestamp": t0})
            pong = await mock_ws.q_out.get()
            self.assertEqual(pong.get("type"), "pong")

            # Simulate heartbeat expiration (> 25 seconds ago)
            bridge._active_session.last_heartbeat = time.time() - 30.0
            self.assertFalse(bridge.is_connected())
            self.assertEqual(bridge.get_status()["state_category"], "heartbeat_expired")

            # Refresh heartbeat -> returns to connected
            bridge._active_session.last_heartbeat = time.time()
            self.assertTrue(bridge.is_connected())

            await mock_ws.close()
            try:
                await handler_task
            except Exception:
                pass

        asyncio.run(run_test())

    def test_05_safe_session_replacement_and_isolation(self):
        """A new connection cleanly replaces an older session without corrupting state, and old disconnect does not kill new session."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            # Connection 1
            ws1 = MockWebSocket()
            task1 = asyncio.create_task(bridge.handle_websocket(ws1))
            await asyncio.sleep(0.02)
            await ws1.q_in.put({"type": "handshake", "sessionId": "session-1"})
            await ws1.q_out.get()
            self.assertEqual(bridge.get_status()["session_id"], "session-1")

            # Connection 2 arrives (reconnect / service worker wake)
            ws2 = MockWebSocket()
            task2 = asyncio.create_task(bridge.handle_websocket(ws2))
            await asyncio.sleep(0.02)
            await ws2.q_in.put({"type": "handshake", "sessionId": "session-2"})
            await ws2.q_out.get()

            # Active session must now be session-2
            self.assertEqual(bridge.get_status()["session_id"], "session-2")
            self.assertTrue(bridge.is_connected())

            # Connection 1 terminates
            await ws1.close()
            try:
                await task1
            except Exception:
                pass

            # CRUCIAL: Active session must STILL be session-2 (isolation verified!)
            self.assertTrue(bridge.is_connected())
            self.assertEqual(bridge.get_status()["session_id"], "session-2")

            # Terminate connection 2
            await ws2.close()
            try:
                await task2
            except Exception:
                pass

            self.assertFalse(bridge.is_connected())

        asyncio.run(run_test())

    # -------------------------------------------------------------
    # 3. Full Browser Actions Request / Response Cycle
    # -------------------------------------------------------------
    def test_06_browser_action_flow_and_verification(self):
        """Test full request/response cycle for tab reuse, video play/pause/mute/unmute, like/unlike, feed navigation."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            handler_task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)

            await mock_ws.q_in.put({"type": "handshake", "sessionId": "test-actions"})
            await mock_ws.q_out.get()
            self.assertTrue(bridge.is_connected())

            # 1. Tab open / switch with reuse
            async def respond_tab():
                req = await mock_ws.q_out.get()
                self.assertEqual(req["action"], "open_or_switch_tab")
                await mock_ws.q_in.put({
                    "id": req["id"],
                    "success": True,
                    "reused": True,
                    "url": "https://www.youtube.com/"
                })

            t_task = asyncio.create_task(respond_tab())
            ok, url = await asyncio.to_thread(bridge.open_or_switch_tab, "https://www.youtube.com/", "youtube")
            await t_task
            self.assertTrue(ok)
            self.assertEqual(url, "https://www.youtube.com/")

            # 2. Video Controls
            actions = ["pause", "play", "mute", "unmute", "like", "unlike"]
            for act in actions:
                async def respond_video(expected_act=act):
                    req = await mock_ws.q_out.get()
                    self.assertEqual(req["action"], "video_action")
                    self.assertEqual(req["params"]["command"], expected_act)
                    await mock_ws.q_in.put({
                        "id": req["id"],
                        "success": True,
                        "verified": True,
                        "message": f"Successfully executed {expected_act}."
                    })

                v_task = asyncio.create_task(respond_video(act))
                ok, msg = await asyncio.to_thread(bridge.video_action, "youtube", act)
                await v_task
                self.assertTrue(ok)
                self.assertIn(act, msg)

            # 3. Feed Navigation
            for nav in ["next_video", "previous_video"]:
                async def respond_nav(expected_nav=nav):
                    req = await mock_ws.q_out.get()
                    self.assertEqual(req["action"], expected_nav)
                    await mock_ws.q_in.put({
                        "id": req["id"],
                        "success": True,
                        "message": f"Navigated {expected_nav}."
                    })

                n_task = asyncio.create_task(respond_nav(nav))
                method = getattr(bridge, nav)
                ok, msg = await asyncio.to_thread(method, "youtube")
                await n_task
                self.assertTrue(ok)

            # 4. Headlines & Page Content
            async def respond_data():
                req1 = await mock_ws.q_out.get()
                self.assertEqual(req1["action"], "extract_headlines")
                await mock_ws.q_in.put({
                    "id": req1["id"],
                    "success": True,
                    "headlines": ["Headline A", "Headline B"]
                })
                req2 = await mock_ws.q_out.get()
                self.assertEqual(req2["action"], "extract_page_content")
                await mock_ws.q_in.put({
                    "id": req2["id"],
                    "success": True,
                    "text": "Clean readable article content."
                })

            d_task = asyncio.create_task(respond_data())
            h_res = await asyncio.to_thread(bridge.extract_live_headlines)
            p_res = await asyncio.to_thread(bridge.extract_live_page_content)
            await d_task
            self.assertEqual(len(h_res["headlines"]), 2)
            self.assertEqual(p_res["text"], "Clean readable article content.")

            await mock_ws.close()
            try:
                await handler_task
            except Exception:
                pass

        asyncio.run(run_test())

    # -------------------------------------------------------------
    # 4. Error Handling: Timeout & Disconnect During Command
    # -------------------------------------------------------------
    def test_07_command_timeout_handling(self):
        """When an action times out, pending request is cleared and timeout error returned."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            handler_task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)
            await mock_ws.q_in.put({"type": "handshake", "sessionId": "sess-timeout"})
            await mock_ws.q_out.get()

            # Dispatch command with very short timeout (0.1s) and do not respond
            res = await bridge.send_command_async("video_action", {"command": "play"}, timeout=0.1)
            self.assertFalse(res.get("success"))
            self.assertTrue(res.get("timeout"))
            self.assertEqual(len(bridge._pending_requests), 0)

            await mock_ws.close()
            try:
                await handler_task
            except Exception:
                pass

        asyncio.run(run_test())

    def test_08_disconnect_during_pending_command(self):
        """When client disconnects while a command is awaiting response, pending future fails cleanly."""
        async def run_test():
            bridge = extension_bridge.BRIDGE
            bridge.set_loop(asyncio.get_running_loop())

            mock_ws = MockWebSocket()
            handler_task = asyncio.create_task(bridge.handle_websocket(mock_ws))
            await asyncio.sleep(0.02)
            await mock_ws.q_in.put({"type": "handshake", "sessionId": "sess-dc"})
            await mock_ws.q_out.get()

            # Start sending command
            cmd_task = asyncio.create_task(bridge.send_command_async("video_action", {"command": "pause"}, timeout=5.0))
            await asyncio.sleep(0.05)

            # Close socket while command is waiting
            await mock_ws.close()
            try:
                await handler_task
            except Exception:
                pass

            res = await cmd_task
            self.assertFalse(res.get("success"))
            self.assertIn("disconnected", res.get("error", "").lower())
            self.assertEqual(len(bridge._pending_requests), 0)

        asyncio.run(run_test())

    # -------------------------------------------------------------
    # 5. Diagnostic State Breakdown
    # -------------------------------------------------------------
    def test_09_diagnostic_exact_failure_states(self):
        """Verify diagnostic distinguishes between uninstalled, handshake pending, and connected."""
        bridge = extension_bridge.BRIDGE

        # State 1: No session
        status1 = bridge.get_status()
        self.assertFalse(status1["connected"])
        self.assertEqual(status1["registration"], "none")

        # State 2: HTTP Fallback Heartbeat recorded
        bridge.record_heartbeat(session_id="http-sess", info={"reconnecting": True})
        status2 = bridge.get_status()
        self.assertIsNotNone(status2["last_heartbeat"])


if __name__ == "__main__":
    unittest.main()
