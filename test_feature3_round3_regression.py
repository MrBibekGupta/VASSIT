"""
Round 3 Audit: System Regression & Non-Social Workflows Verification
--------------------------------------------------------------------
Tests Feature 3 against existing VA Assist capabilities:
1. Universal Web Search Engine:
   - 5-result retrieval guarantee
   - Official domain detection (.edu.np, .ac.uk, .org, .gov)
   - Open website by name from search session
   - Numbered / ordinal selection (first, second, third, etc.)
2. Microsoft Word Automation:
   - Document creation, text insertion, formatting, save
3. Microsoft Excel Automation:
   - Spreadsheet creation, cell reading/writing, formula insertion, save
4. Desktop Application Launcher:
   - Intent classification and launching without search hijacking
5. Active Social vs Web Boundary Isolation:
   - Explicit web search does not trigger social actions
   - Social media session does not poison general query intent classification
"""

import unittest
from unittest.mock import patch, MagicMock

from backend import dispatcher
from backend.intent_engine import IntentEngine, GLOBAL_CONTEXT
from backend.browser_modules.search_engine import search_engine as se
from backend.browser_modules.social_media.social_media import SOCIAL_STATE_MANAGER


class TestFeature3Round3Regression(unittest.TestCase):

    def setUp(self):
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        GLOBAL_CONTEXT.set_active_platform("web")
        self.intent_engine = IntentEngine(GLOBAL_CONTEXT)

    def tearDown(self):
        SOCIAL_STATE_MANAGER.reset()
        dispatcher.set_active_social_platform("")
        GLOBAL_CONTEXT.set_active_platform("web")

    # -------------------------------------------------------------
    # 1. Search Engine Official Domain & 5-Result Isolation
    # -------------------------------------------------------------
    def test_search_engine_official_domain_logic(self):
        # Academic & Institutional official domain parsing
        self.assertTrue(se.detect_official_source("pcps college", "PCPS College", "pcps.edu.np", "College in Nepal", False, "https://pcps.edu.np"))
        self.assertTrue(se.detect_official_source("university of bedfordshire", "University of Bedfordshire", "beds.ac.uk", "University portal", False, "https://www.beds.ac.uk"))
        self.assertTrue(se.detect_official_source("python", "Python Programming", "python.org", "Official Python", False, "https://www.python.org"))
        self.assertTrue(se.detect_official_source("online khabar", "Online Khabar", "onlinekhabar.com", "News portal", False, "https://www.onlinekhabar.com"))

        # Non-official / social / third-party aggregator should be False
        self.assertFalse(se.detect_official_source("python", "Python Wikipedia", "wikipedia.org", "Wikipedia article", False, "https://en.wikipedia.org/wiki/Python"))
        self.assertFalse(se.detect_official_source("pcps college", "PCPS Facebook", "facebook.com", "Social page", False, "https://facebook.com/pcpscollege"))

    def test_search_engine_name_and_ordinal_selection(self):
        # Simulate an active search session with 5 results
        mock_results = [
            {
                "title": "PCPS College - Official Home",
                "url": "https://pcps.edu.np",
                "snippet": "PCPS College is an academic institution in Lalitpur Nepal.",
                "domain": "pcps.edu.np",
                "source": "ddg",
                "is_official": True,
                "rank": 1,
            },
            {
                "title": "PCPS College - Admissions and Courses",
                "url": "https://pcps.edu.np/admissions",
                "snippet": "Undergraduate courses offered at PCPS College.",
                "domain": "pcps.edu.np",
                "source": "bing",
                "is_official": True,
                "rank": 2,
            },
            {
                "title": "University of Bedfordshire",
                "url": "https://www.beds.ac.uk",
                "snippet": "Official university portal.",
                "domain": "beds.ac.uk",
                "source": "google",
                "is_official": True,
                "rank": 3,
            },
            {
                "title": "Online Khabar - English Edition",
                "url": "https://english.onlinekhabar.com",
                "snippet": "Leading news portal in Nepal.",
                "domain": "onlinekhabar.com",
                "source": "ddg",
                "is_official": True,
                "rank": 4,
            },
            {
                "title": "Nepal News Portal",
                "url": "https://nepalnews.com",
                "snippet": "Latest updates and headlines.",
                "domain": "nepalnews.com",
                "source": "bing",
                "is_official": False,
                "rank": 5,
            },
        ]
        import time
        se.SEARCH_SESSION = {
            "query": "PCPS College",
            "results": mock_results,
            "provider": "google",
            "timestamp": time.time(),
            "session_id": "test_sess",
        }

        # Select by name
        match, ambig, score = se.find_result_by_name("PCPS College")
        self.assertIsNotNone(match)
        self.assertEqual(match["url"], "https://pcps.edu.np")

        match_beds, _, _ = se.find_result_by_name("Bedfordshire")
        self.assertIsNotNone(match_beds)
        self.assertEqual(match_beds["url"], "https://www.beds.ac.uk")

        # Select by ordinal
        with patch("backend.browser_control.open_url", return_value=True):
            ok, msg = se.open_result_number(1)
            self.assertTrue(ok)
            self.assertIn("PCPS College", msg)

            ok3, msg3 = se.open_result_number(3)
            self.assertTrue(ok3)
            self.assertIn("Bedfordshire", msg3)

    # -------------------------------------------------------------
    # 2. Microsoft Word Intent Routing & Controller
    # -------------------------------------------------------------
    def test_word_intent_routing(self):
        # Open word
        res_open = self.intent_engine.classify_intent("open word")
        self.assertEqual(res_open["intent"], "word_open_new")
        self.assertEqual(res_open["module"], "word")

        # Type text
        res_write = self.intent_engine.classify_intent("write this is a project report in word")
        self.assertEqual(res_write["intent"], "word_type")
        self.assertEqual(res_write["module"], "word")

        # Format bold (with word context established)
        self.intent_engine.context.set_active_platform("word")
        res_bold = self.intent_engine.classify_intent("make it bold")
        self.assertEqual(res_bold["intent"], "word_format")
        self.assertEqual(res_bold["module"], "word")

        # Save document
        res_save = self.intent_engine.classify_intent("save word file as report")
        self.assertEqual(res_save["intent"], "word_save_as")
        self.assertEqual(res_save["module"], "word")

    # -------------------------------------------------------------
    # 3. Microsoft Excel Intent Routing & Controller
    # -------------------------------------------------------------
    def test_excel_intent_routing(self):
        # Open excel
        res_open = self.intent_engine.classify_intent("open excel")
        self.assertEqual(res_open["intent"], "excel_open_new")
        self.assertEqual(res_open["module"], "excel")

        # Set cell
        res_cell = self.intent_engine.classify_intent("set cell A1 to 500")
        self.assertEqual(res_cell["intent"], "excel_set_cell")
        self.assertEqual(res_cell["cell"], "A1")
        self.assertEqual(res_cell["value"], "500")

        # Get cell
        res_get = self.intent_engine.classify_intent("read cell B2")
        self.assertEqual(res_get["intent"], "excel_get_cell")
        self.assertEqual(res_get["cell"], "B2")

        # Save workbook
        res_save = self.intent_engine.classify_intent("save spreadsheet as finance")
        self.assertEqual(res_save["intent"], "excel_save_as")
        self.assertEqual(res_save["filename"], "finance")

    # -------------------------------------------------------------
    # 4. Desktop Application Launcher Isolation
    # -------------------------------------------------------------
    def test_app_launcher_routing(self):
        # Local desktop apps must not be hijacked by search engine or social media
        apps = ["notepad", "calculator", "chrome", "edge", "vs code", "file explorer"]
        for app in apps:
            res = self.intent_engine.classify_intent(f"open {app}")
            self.assertEqual(
                res["intent"],
                "open_app_or_site",
                f"Command 'open {app}' was incorrectly hijacked as {res['intent']}",
            )
            self.assertEqual(res["module"], "launcher")

    # -------------------------------------------------------------
    # 5. Active Social vs Web Boundary Isolation
    # -------------------------------------------------------------
    def test_social_and_web_boundaries(self):
        # When Facebook is active, explicit web search must not be routed to Facebook
        dispatcher.set_active_social_platform("facebook")
        GLOBAL_CONTEXT.set_active_platform("facebook")

        # 1. Explicit web search
        res_web = self.intent_engine.classify_intent("search Google for news")
        self.assertEqual(res_web["intent"], "web_search")
        self.assertTrue(res_web.get("explicit_web", False))

        res_web2 = self.intent_engine.classify_intent("search the web for Kathmandu temperature")
        self.assertEqual(res_web2["intent"], "web_search")
        self.assertTrue(res_web2.get("explicit_web", False))

        # 2. But generic search WITHOUT explicit web keyword uses active Facebook
        res_social = self.intent_engine.classify_intent("search Balen Shah")
        self.assertEqual(res_social["intent"], "web_search")
        self.assertFalse(res_social.get("explicit_web", False))


if __name__ == "__main__":
    unittest.main()
