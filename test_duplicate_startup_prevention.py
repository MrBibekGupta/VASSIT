"""
Unit and Integration Tests for VA Assist Duplicate Startup Prevention.
"""
import socket
import threading
import time
import unittest
from backend.main import is_port_in_use, is_va_assist_backend_healthy

class TestStartupConcurrency(unittest.TestCase):
    def test_existing_va_assist_detected(self):
        """Verify that the currently running VA Assist backend is detected on port 8000."""
        self.assertTrue(is_port_in_use(8000, "127.0.0.1"), "Port 8000 should be detected as in-use")
        self.assertTrue(is_va_assist_backend_healthy(8000, "127.0.0.1"), "Port 8000 should respond as healthy VA Assist")

    def test_port_conflict_detection(self):
        """Verify that another application on an arbitrary port is detected as port in use, but NOT VA Assist."""
        # Spin up a dummy non-VA-Assist TCP listener on port 8999
        stop_event = threading.Event()
        dummy_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        dummy_server.bind(("127.0.0.1", 8999))
        dummy_server.listen(1)

        def dummy_worker():
            while not stop_event.is_set():
                try:
                    dummy_server.settimeout(0.5)
                    conn, _ = dummy_server.accept()
                    # Return non-VA Assist HTTP response or close
                    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\n\r\nForeign Server")
                    conn.close()
                except socket.timeout:
                    continue
                except Exception:
                    break

        th = threading.Thread(target=dummy_worker, daemon=True)
        th.start()

        try:
            time.sleep(0.2)
            self.assertTrue(is_port_in_use(8999, "127.0.0.1"), "Dummy port 8999 should be detected as in-use")
            self.assertFalse(is_va_assist_backend_healthy(8999, "127.0.0.1"), "Dummy port 8999 must NOT be identified as VA Assist")
        finally:
            stop_event.set()
            dummy_server.close()
            th.join(timeout=1.0)

    def test_free_port_detection(self):
        """Verify that an unused port is detected as not in-use and not VA Assist."""
        # Choose a random high port
        test_port = 58291
        self.assertFalse(is_port_in_use(test_port, "127.0.0.1"), f"Port {test_port} should be free")
        self.assertFalse(is_va_assist_backend_healthy(test_port, "127.0.0.1"), f"Port {test_port} should not be VA Assist")

    def test_run_server_preflight_clean_exit_when_already_running(self):
        """Verify that run_server cleanly calls sys.exit(0) when port 8000 is running VA Assist."""
        from backend.main import run_server
        with self.assertRaises(SystemExit) as cm:
            run_server(host="127.0.0.1", port=8000)
        self.assertEqual(cm.exception.code, 0)

    def test_run_server_preflight_conflict_exit_when_port_held_by_alien(self):
        """Verify that run_server cleanly calls sys.exit(1) when port is occupied by foreign app."""
        from backend.main import run_server
        dummy_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        dummy_server.bind(("127.0.0.1", 8998))
        dummy_server.listen(1)
        try:
            with self.assertRaises(SystemExit) as cm:
                run_server(host="127.0.0.1", port=8998)
            self.assertEqual(cm.exception.code, 1)
        finally:
            dummy_server.close()

    def test_run_server_invokes_uvicorn_when_port_is_free(self):
        """Verify that run_server starts uvicorn when port is completely free."""
        from unittest.mock import patch
        from backend.main import run_server
        with patch("uvicorn.run") as mock_uvicorn:
            run_server(host="127.0.0.1", port=58293, reload=True)
            mock_uvicorn.assert_called_once_with(
                "backend.main:app", host="127.0.0.1", port=58293, reload=True, reload_dirs=["backend"]
            )

if __name__ == "__main__":
    unittest.main()
