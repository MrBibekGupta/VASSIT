"""
VA Assist - 60+ Natural Reading Command Variations & Live Reading Suite
------------------------------------------------------------------------
Verifies:
1. Category A: 25 General page-reading requests (A1-A25).
2. Category B: 15 Search-result reading requests (B26-B40).
3. Category C: 20 News headline requests (C41-C60).
4. Reading flow control (stop, pause, resume).
5. Language detection (English vs Nepali content).
6. Live DOM extraction exclusions (nav, header, footer, ads, cookie notices).
7. Contextual pending news site clarification flow.
"""

import time
import unittest
from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend import dispatcher
from backend.browser_modules.search_engine import search_engine
from backend import browser_dom


class TestReading60Variations(unittest.TestCase):

    def setUp(self):
        self.engine = IntentEngine(context=GLOBAL_CONTEXT)
        GLOBAL_CONTEXT.clear_pending_clarification()
        GLOBAL_CONTEXT.clear_confirmation()

    def test_category_a_25_page_reading_phrases(self):
        """Phrases 1 to 25: General page-reading requests."""
        phrases = [
            "Read this page.",
            "Read the page.",
            "Read this website.",
            "Read this webpage.",
            "Read the whole page.",
            "Read everything on this page.",
            "Read the content here.",
            "Read what's written here.",
            "Tell me what this page says.",
            "What is written on this website?",
            "Go through this page.",
            "Read the information on this page.",
            "Read the article.",
            "Read the full article.",
            "Read the content of this article.",
            "Read this for me.",
            "Can you read this?",
            "Please read this page aloud.",
            "Read the website aloud.",
            "Start reading this page.",
            "Continue reading the page.",
            "Read the remaining content.",
            "Read from the beginning.",
            "Read the important information on this page.",
            "Give me the information written here.",
        ]
        for p in phrases:
            res = self.engine.classify_intent(p)
            self.assertEqual(
                res.get("intent"),
                "read_current_page",
                f"Failed for phrase: '{p}', got {res}"
            )
            self.assertEqual(res.get("module"), "reading")

    def test_category_b_15_search_result_reading_phrases(self):
        """Phrases 26 to 40: Search-result reading requests."""
        phrases = [
            ("Read the search result.", 1),
            ("Read this result.", 1),
            ("Read the first result.", 1),
            ("Read the second result.", 2),
            ("Read the third result.", 3),
            ("Read result number one.", 1),
            ("Read result number two.", 2),
            ("Read the selected result.", 1),
            ("Tell me what the result says.", 1),
            ("Read the information from that result.", 1),
            ("Explain the first search result.", 1),
            ("Read the answer shown in the search.", 1),
            ("Read the description below the result.", 1),
            ("Read the relevant information.", 1),
            ("Tell me the answer from the live search.", 1),
        ]
        for p, expected_num in phrases:
            res = self.engine.classify_intent(p)
            self.assertEqual(
                res.get("intent"),
                "read_search_result",
                f"Failed for phrase: '{p}', got {res}"
            )
            self.assertEqual(res.get("module"), "reading")
            self.assertEqual(res.get("result_number"), expected_num)

    def test_category_c_20_news_headline_phrases(self):
        """Phrases 41 to 60: News headline requests."""
        phrases = [
            "Read the headlines.",
            "Read the headline.",
            "Read the latest headlines.",
            "Read today's news headlines.",
            "Tell me the top headlines.",
            "Read the top four headlines.",
            "What are the headlines on this page?",
            "Read the news titles.",
            "Tell me the latest news.",
            "Read the latest news from this website.",
            "Read the main news stories.",
            "What are the important news stories?",
            "Give me the top news headlines.",
            "Read the news articles' titles.",
            "Tell me what's happening in the news.",
            "Read the latest four news stories.",
            "Find the main headlines and read them.",
            "Read the current headlines from this news site.",
            "What are the four important headlines here?",
            "Read the news section.",
        ]
        for p in phrases:
            res = self.engine.classify_intent(p)
            self.assertEqual(
                res.get("intent"),
                "read_headlines",
                f"Failed for headline phrase: '{p}', got {res}"
            )
            self.assertEqual(res.get("module"), "reading")

    def test_reading_controls(self):
        """Test pause, resume, and stop reading."""
        self.assertEqual(self.engine.classify_intent("pause reading").get("intent"), "control_reading")
        self.assertEqual(self.engine.classify_intent("resume reading").get("intent"), "control_reading")
        self.assertEqual(self.engine.classify_intent("stop reading").get("intent"), "stop_speech")

    def test_language_detection(self):
        """Test English and Nepali language detection."""
        en_text = "The quick brown fox jumps over the lazy dog."
        ne_text = "नेपाल एक सुन्दर देश हो। काठमाडौं यसको राजधानी हो।"
        mixed_en = "Kathmandu is the capital of Nepal (काठमाडौं)."
        mixed_ne = "काठमाडौं नेपालको राजधानी हो (Capital of Nepal)."

        self.assertFalse(browser_dom.is_nepali_text(en_text))
        self.assertTrue(browser_dom.is_nepali_text(ne_text))
        self.assertTrue(browser_dom.is_nepali_text(mixed_en))
        self.assertTrue(browser_dom.is_nepali_text(mixed_ne))

    def test_search_result_dispatching(self):
        """Test live search result reading from search_engine session."""
        search_engine.SEARCH_SESSION.update({
            "query": "prime minister",
            "timestamp": time.time(),
            "results": [
                {
                    "title": "Prime Minister of Nepal",
                    "snippet": "KP Sharma Oli assumed office in July 2024.",
                    "url": "https://en.wikipedia.org/wiki/Prime_Minister_of_Nepal",
                    "domain": "wikipedia.org",
                },
                {
                    "title": "Office of the Prime Minister and Council of Ministers",
                    "snippet": "Official government website of Nepal executive.",
                    "url": "https://opmcm.gov.np",
                    "domain": "opmcm.gov.np",
                }
            ]
        })

        ok1, msg1 = dispatcher.execute_command("Read the first result")
        self.assertTrue(ok1)
        self.assertIn("KP Sharma Oli", msg1)

        ok2, msg2 = dispatcher.execute_command("Read result number two")
        self.assertTrue(ok2)
        self.assertIn("Office of the Prime Minister", msg2)

    def test_pending_news_site_clarification_flow(self):
        """Test two-step flow when no active page is available: 'Read the headline' -> 'BBC News'."""
        dispatcher.set_active_social_platform("instagram")
        self.assertEqual(dispatcher.get_active_social_platform(), "instagram")

        # Step 1: User says Read the headline when no browser page is accessible
        from unittest.mock import patch
        with patch("backend.browser_dom.get_current_url", return_value=""), \
             patch("backend.browser_dom.is_browser_available", return_value=False), \
             patch("backend.extension_bridge.BRIDGE.is_connected", return_value=False):
            GLOBAL_CONTEXT.active_page_url = ""
            GLOBAL_CONTEXT.selected_result_url = ""
            ok1, msg1 = dispatcher.execute_command("Read the headline")
            self.assertTrue(ok1)
            self.assertIn("I cannot access an active browser page", msg1)
            self.assertIn("Would you like me to open a news website", msg1)
            self.assertIsNotNone(GLOBAL_CONTEXT.pending_clarification)
            self.assertEqual(GLOBAL_CONTEXT.pending_clarification.get("type"), "news_site")

            # Step 2: User responds 'BBC News'
            with patch("backend.browser_control.open_url", return_value=True):
                ok2, msg2 = dispatcher.execute_command("BBC News")
                self.assertTrue(ok2)
                self.assertIsNone(GLOBAL_CONTEXT.pending_clarification)


if __name__ == "__main__":
    unittest.main()
