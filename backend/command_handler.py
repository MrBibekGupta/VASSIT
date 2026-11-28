
"""General commands for VA Assist."""

import re
from datetime import datetime
from urllib.parse import quote_plus


def _open_browser_url(url, site=""):
    try:
        from . import browser_control
        return browser_control.open_url(url, site=site)
    except Exception:
        try:
            import browser_control
            return browser_control.open_url(url, site=site)
        except Exception:
            return False


def handle_command(command):
    """Handle general commands. Return True when handled."""

    if not command:
        return False

    command = " ".join(command.lower().strip().split())
    command = command.strip(" .,!?:;")

    # Open Google or the default browser.
    if command in {
        "open google",
        "launch google",
        "go to google",
        "open browser",
        "open my browser",
        "launch browser",
        "open chrome",
        "launch chrome",
    }:
        _open_browser_url("https://www.google.com/", site="google")
        print("VA Assist: Opening Google in your browser.")
        return True

    # Current time.
    if (
        any(word in command for word in ("time", "समय"))
        and any(word in command for word in ("what", "tell", "current", "अहिले"))
    ):
        current_time = datetime.now().strftime("%I:%M %p")
        print(f"VA Assist: The current time is {current_time}.")
        return True

    # Weather: open a live Google search.
    if any(word in command for word in (
        "weather",
        "forecast",
        "तापक्रम",
        "मौसम",
    )):
        query = re.sub(
            r"^(show me|tell me|what is|check|search for|search|find)\s+",
            "",
            command,
        ).strip()

        if "weather" not in query and "मौसम" not in query:
            query = "weather " + query

        url = "https://www.google.com/search?q=" + quote_plus(query)
        _open_browser_url(url, site="weather")
        print(f"VA Assist: Searching Google for {query}.")
        return True

    # Reminders: open Google Calendar.
    # This opens Calendar but does not automatically save a reminder.
    if any(phrase in command for phrase in (
        "set a reminder",
        "create a reminder",
        "make a reminder",
        "remind me",
    )):
        _open_browser_url("https://calendar.google.com/calendar/u/0/r", site="calendar")
        print(
            "VA Assist: Google Calendar is open. "
            "Please create and save your reminder there."
        )
        return True

    # Search Google for an explicit query.
    prefixes = (
        "search google for ",
        "search in google for ",
        "google search for ",
        "search for ",
        "search ",
        "look up ",
        "find ",
    )

    for prefix in prefixes:
        if command.startswith(prefix):
            query = command[len(prefix):].strip()
            query = re.sub(r"^(for|about)\s+", "", query).strip()

            if not query:
                print("VA Assist: Please say what you want to search for.")
                return True

            url = "https://www.google.com/search?q=" + quote_plus(query)
            _open_browser_url(url, site="search")
            print(f"VA Assist: Searching Google for {query}.")
            return True

    # Exit and sleep are handled by voice_assistant_test.py.
    return False
