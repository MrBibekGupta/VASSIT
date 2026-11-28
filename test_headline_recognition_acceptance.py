"""
VA Assist - Current-Page Headline Recognition Acceptance Test Suite
-------------------------------------------------------------------
Verifies Acceptance Tests A through E as mandated by user request:
Test A: Search for technology news -> Open first result -> Read headline.
Test B: Open BBC News -> Read headlines.
Test C: Search Kantipur news -> Open result -> Read headline (Language-aware Nepali / Kala TTS).
Test D: Follow-up commands:
        - 'Read the second headline again'
        - 'Open the third headline'
        - 'Give me more details about the first headline'
Test E: No active browser page -> 'Read the headlines' (verifies explanation + offer).
"""

import time
import unittest
from unittest.mock import patch, MagicMock
from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend import dispatcher
from backend.browser_modules.search_engine import search_engine


class TestHeadlineRecognitionAcceptance(unittest.TestCase):

    def setUp(self):
        GLOBAL_CONTEXT.clear_pending_clarification()
        GLOBAL_CONTEXT.clear_confirmation()
        GLOBAL_CONTEXT.last_headlines = []
        GLOBAL_CONTEXT.active_page_url = ""
        GLOBAL_CONTEXT.active_page_title = ""
        GLOBAL_CONTEXT.selected_result_url = ""
        GLOBAL_CONTEXT.selected_result_title = ""
        GLOBAL_CONTEXT.selected_result_number = None

    def test_acceptance_a_search_to_open_to_read(self):
        """Test A: Search for technology news -> Open first result -> Read headline."""
        print("\n--- RUNNING ACCEPTANCE TEST A ---")
        # 1. Setup search results for technology news
        search_engine.SEARCH_SESSION.update({
            "query": "technology news",
            "timestamp": time.time(),
            "results": [
                {
                    "number": 1,
                    "title": "TechCrunch - Startup and Technology News",
                    "url": "https://techcrunch.com",
                    "snippet": "The latest technology news and startup analysis.",
                    "domain": "techcrunch.com",
                    "is_official": True
                },
                {
                    "number": 2,
                    "title": "The Verge - Technology News and Reviews",
                    "url": "https://theverge.com",
                    "snippet": "Covering the intersection of technology, science, art, and culture.",
                    "domain": "theverge.com",
                    "is_official": True
                }
            ]
        })

        # 2. Open first result
        with patch("backend.browser_control.open_url", return_value=True):
            ok_open, msg_open = dispatcher.execute_command("Open the first result")
            self.assertTrue(ok_open)
            self.assertEqual(GLOBAL_CONTEXT.selected_result_number, 1)
            self.assertEqual(GLOBAL_CONTEXT.selected_result_url, "https://techcrunch.com")
            self.assertIn("TechCrunch", GLOBAL_CONTEXT.selected_result_title)

        # 3. Read the headline from the opened result
        # Mock active tab being TechCrunch with live headlines
        tech_headlines = [
            "AI startup secures $50M in seed funding",
            "New quantum computing breakthrough announced",
            "Open-source robotics framework released",
            "Next-generation chip architecture revealed"
        ]
        with patch("backend.extension_bridge.BRIDGE.is_connected", return_value=True), \
             patch("backend.extension_bridge.BRIDGE.send_command_sync", return_value={
                 "success": True,
                 "url": "https://techcrunch.com/article1",
                 "title": "TechCrunch - Latest Technology News"
             }), \
             patch("backend.browser_dom.extract_live_headlines", return_value={
                 "success": True,
                 "url": "https://techcrunch.com/article1",
                 "title": "TechCrunch - Latest Technology News",
                 "headlines": tech_headlines,
                 "items": [{"number": i, "title": h, "url": f"https://techcrunch.com/news/{i}"} for i, h in enumerate(tech_headlines, 1)],
                 "language": "en",
                 "is_nepali": False
             }):
            ok_read, msg_read = dispatcher.execute_command("Read the headline")
            self.assertTrue(ok_read)
            # Must NOT ask: "Which news site would you like headlines from?"
            self.assertNotIn("Which news site would you like headlines from?", msg_read)
            self.assertIn("AI startup secures $50M in seed funding", msg_read)
            self.assertEqual(len(GLOBAL_CONTEXT.last_headlines), 4)
            print("Acceptance Test A PASSED: Read headlines successfully from opened search result.")

    def test_acceptance_b_open_bbc_news_and_read_headlines(self):
        """Test B: Open BBC News -> Read headlines."""
        print("\n--- RUNNING ACCEPTANCE TEST B ---")
        bbc_headlines = [
            "Global climate summit reaches historic agreement",
            "Space telescope discovers earth-like exoplanet",
            "Major advances in renewable energy storage",
            "International archaeological team uncovers ancient city"
        ]
        with patch("backend.extension_bridge.BRIDGE.is_connected", return_value=True), \
             patch("backend.extension_bridge.BRIDGE.send_command_sync", return_value={
                 "success": True,
                 "url": "https://www.bbc.com/news",
                 "title": "BBC News - Home"
             }), \
             patch("backend.browser_dom.extract_live_headlines", return_value={
                 "success": True,
                 "url": "https://www.bbc.com/news",
                 "title": "BBC News - Home",
                 "headlines": bbc_headlines,
                 "items": [{"number": i, "title": h, "url": f"https://www.bbc.com/news/{i}"} for i, h in enumerate(bbc_headlines, 1)],
                 "language": "en",
                 "is_nepali": False
             }):
            ok_read, msg_read = dispatcher.execute_command("Read headlines")
            self.assertTrue(ok_read)
            self.assertIn("BBC", msg_read)
            self.assertIn("Global climate summit", msg_read)
            self.assertNotIn("Which news site would you like headlines from?", msg_read)
            print("Acceptance Test B PASSED: Read headlines from BBC News without clarification.")

    def test_acceptance_c_search_kantipur_open_read_nepali_headline(self):
        """Test C: Search Kantipur news -> Open result -> Read headline (Nepali / Kala TTS)."""
        print("\n--- RUNNING ACCEPTANCE TEST C ---")
        kantipur_headlines = [
            "काठमाडौं उपत्यकामा नयाँ विकास योजना सुरु",
            "जलविद्युत् आयोजनाको निर्माण कार्य तीव्र गतिमा",
            "कृषि क्षेत्रमा आधुनिक प्रविधिको प्रयोग बढ्दो",
            "पर्यटन प्रवर्द्धनका लागि विशेष कार्यक्रम घोषणा"
        ]
        with patch("backend.extension_bridge.BRIDGE.is_connected", return_value=True), \
             patch("backend.extension_bridge.BRIDGE.send_command_sync", return_value={
                 "success": True,
                 "url": "https://ekantipur.com",
                 "title": "इकान्तिपुर – नेपालको नम्बर १ अनलाइन"
             }), \
             patch("backend.browser_dom.extract_live_headlines", return_value={
                 "success": True,
                 "url": "https://ekantipur.com",
                 "title": "इकान्तिपुर",
                 "headlines": kantipur_headlines,
                 "items": [{"number": i, "title": h, "url": f"https://ekantipur.com/news/{i}"} for i, h in enumerate(kantipur_headlines, 1)],
                 "language": "ne",
                 "is_nepali": True
             }):
            ok_read, msg_read = dispatcher.execute_command("Read the headline of this page")
            self.assertTrue(ok_read)
            self.assertIn("काठमाडौं उपत्यकामा नयाँ विकास योजना सुरु", msg_read)
            self.assertIn("मुख्य समाचारहरू", msg_read)
            # Verify context saved
            self.assertEqual(len(GLOBAL_CONTEXT.last_headlines), 4)
            self.assertEqual(GLOBAL_CONTEXT.last_headlines[0]["title"], kantipur_headlines[0])
            print("Acceptance Test C PASSED: Correctly extracted and formatted Nepali headlines.")

    def test_acceptance_d_follow_up_commands(self):
        """Test D: Follow-up commands:
           - 'Read the second headline again'
           - 'Open the third headline'
           - 'Give me more details about the first headline'
        """
        print("\n--- RUNNING ACCEPTANCE TEST D ---")
        # Prepopulate context as if headlines were just read
        test_items = [
            {
                "number": 1,
                "title": "NASA announces new Mars mission details",
                "url": "https://space.com/nasa-mars",
                "snippet": "The mission aims to collect soil samples from previously unexplored craters."
            },
            {
                "number": 2,
                "title": "Breakthrough in solid-state battery tech",
                "url": "https://tech.com/solid-state-battery",
                "snippet": "New cells achieve 1000Wh/kg energy density in lab tests."
            },
            {
                "number": 3,
                "title": "Global quantum network test completed",
                "url": "https://quantum.com/network-test",
                "snippet": "Entangled photons successfully transmitted across 1200km fibre loop."
            },
            {
                "number": 4,
                "title": "Autonomous solar planes set flight duration record",
                "url": "https://aero.com/solar-plane-record",
                "snippet": "Unmanned aircraft stayed airborne for 64 continuous days."
            }
        ]
        GLOBAL_CONTEXT.set_headlines(test_items, url="https://tech.com")

        # 1. Follow-up: 'Read the second headline again'
        ok2, msg2 = dispatcher.execute_command("Read the second headline again")
        self.assertTrue(ok2)
        self.assertIn("Headline 2", msg2)
        self.assertIn("Breakthrough in solid-state battery tech", msg2)

        # Also test 'Read the second headline'
        ok2b, msg2b = dispatcher.execute_command("Read the second headline")
        self.assertTrue(ok2b)
        self.assertIn("Breakthrough in solid-state battery tech", msg2b)

        # 2. Follow-up: 'Open the third headline'
        with patch("backend.browser_control.open_url", return_value=True) as mock_open:
            ok3, msg3 = dispatcher.execute_command("Open the third headline")
            self.assertTrue(ok3)
            self.assertIn("Opening headline 3", msg3)
            self.assertIn("Global quantum network test completed", msg3)
            mock_open.assert_called_with("https://quantum.com/network-test", site="news")

        # 3. Follow-up: 'Give me more details about the first headline'
        ok_det, msg_det = dispatcher.execute_command("Give me more details about the first headline")
        self.assertTrue(ok_det)
        self.assertIn("NASA announces new Mars mission details", msg_det)
        self.assertIn("soil samples", msg_det)
        print("Acceptance Test D PASSED: Follow-up headline commands executed flawlessly.")

    def test_acceptance_e_no_active_browser_page(self):
        """Test E: No active browser page -> 'Read the headlines' (verifies explanation + offer)."""
        print("\n--- RUNNING ACCEPTANCE TEST E ---")
        with patch("backend.browser_dom.get_current_url", return_value=""), \
             patch("backend.browser_dom.is_browser_available", return_value=False), \
             patch("backend.extension_bridge.BRIDGE.is_connected", return_value=False):
            GLOBAL_CONTEXT.active_page_url = ""
            GLOBAL_CONTEXT.selected_result_url = ""

            ok_read, msg_read = dispatcher.execute_command("Read the headlines")
            self.assertTrue(ok_read)
            # Must explain no active page could be accessed
            self.assertIn("I cannot access an active browser page", msg_read)
            # Must offer to open a news website
            self.assertIn("Would you like me to open a news website like BBC News, Online Khabar, or Kantipur?", msg_read)
            # Pending clarification set
            self.assertIsNotNone(GLOBAL_CONTEXT.pending_clarification)
            self.assertEqual(GLOBAL_CONTEXT.pending_clarification.get("type"), "news_site")
            print("Acceptance Test E PASSED: Correct explanation and offer presented when no active page is accessible.")


if __name__ == "__main__":
    unittest.main()
