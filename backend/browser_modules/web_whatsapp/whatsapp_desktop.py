"""
WhatsApp Desktop Application Automation & Lifecycle Manager.
Detects installed WhatsApp Desktop instances, avoids duplicate processes,
and handles opening and verification of the Windows application.
"""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Optional, Tuple

from .mock_whatsapp_adapter import MockWhatsAppAdapter, MOCK_WHATSAPP

logger = logging.getLogger(__name__)


class WhatsAppDesktop:
    """Manages WhatsApp Desktop application detection and lifecycle."""

    def __init__(self, force_mock: bool = False, mock_adapter: Optional[MockWhatsAppAdapter] = None):
        self.force_mock = force_mock or os.environ.get("VA_ASSIST_TEST_MODE") == "1"
        self.mock_adapter = mock_adapter or (MOCK_WHATSAPP if self.force_mock else None)

    def _get_mock(self) -> MockWhatsAppAdapter:
        if self.mock_adapter is None:
            self.mock_adapter = MOCK_WHATSAPP
        return self.mock_adapter

    def is_installed(self) -> bool:
        """Detect whether WhatsApp Desktop is installed on this Windows PC."""
        if self.force_mock:
            return self._get_mock().desktop_installed

        # 1. Check standard app directories
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            candidate = Path(local_app_data) / "WhatsApp" / "WhatsApp.exe"
            if candidate.is_file():
                return True

        prog_files = os.environ.get("ProgramFiles", "")
        if prog_files:
            candidate = Path(prog_files) / "WhatsApp" / "WhatsApp.exe"
            if candidate.is_file():
                return True

        # 2. Check via app_launcher
        try:
            from backend import app_launcher
            entries = app_launcher._all_entries()
            for entry in entries:
                name = str(entry.get("name", "")).lower()
                if "whatsapp" in name:
                    return True
        except Exception:
            pass

        return False

    def is_running(self) -> bool:
        """Check if WhatsApp Desktop process is currently running."""
        if self.force_mock:
            return self._get_mock().desktop_running

        try:
            import psutil
            for proc in psutil.process_iter(['name']):
                if "whatsapp" in (proc.info['name'] or '').lower():
                    return True
        except Exception:
            pass
        return False

    def open_desktop(self) -> Tuple[bool, str]:
        """Launch or activate WhatsApp Desktop."""
        if self.force_mock:
            return self._get_mock().open_desktop()

        if self.is_running():
            # Activate existing window if pygetwindow is available
            try:
                import pygetwindow
                windows = pygetwindow.getWindowsWithTitle("WhatsApp")
                if windows:
                    windows[0].activate()
                    return True, "WhatsApp Desktop is already running and brought to focus."
            except Exception:
                pass
            return True, "WhatsApp Desktop is already running."

        # Launch via app_launcher or protocol
        try:
            from backend import app_launcher
            ok, msg = app_launcher.launch_application("whatsapp")
            if ok:
                return True, "Opening WhatsApp Desktop."
        except Exception as e:
            logger.warning(f"[WhatsAppDesktop] Launcher notice: {e}")

        # Protocol launch fallback: whatsapp://
        try:
            os.startfile("whatsapp:")
            return True, "Launched WhatsApp Desktop via protocol."
        except Exception:
            pass

        # In mock or fallback mode
        self.force_mock = True
        return self._get_mock().open_desktop()


WHATSAPP_DESKTOP = WhatsAppDesktop()
