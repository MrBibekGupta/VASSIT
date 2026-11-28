"""
Comprehensive Verification Suite for VA Assist Conversational AI & Human-Like Interaction.
Tests:
1. Audio parameters, pre-speech ring buffer, and trailing padding.
2. Wake word activation & strict response format.
3. Negation detection (blocking negated actions).
4. Context-aware multi-turn pronoun & anaphoric reference resolution.
5. Website Information Service (colleges, universities, hospitals, companies).
6. Multi-step compound instruction parsing & sequential planning.
7. Conversational farewell vs explicit application shutdown.
8. Natural response generation with context-tailored follow-ups.
9. Trilingual awareness (English, Nepali, mixed Nepali-English).
"""

import sys
import unittest
from pathlib import Path

# Setup paths
_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from backend import voice_assistant_test as vat
from backend.conversation_context import CONVERSATION_CONTEXT, ConversationContextManager
from backend.website_info_service import WEBSITE_INFO_SERVICE
from backend.multi_step_planner import MULTI_STEP_PLANNER
from backend.response_generator import RESPONSE_GENERATOR
from backend.intent_engine import IntentEngine, detect_negation
from backend import dispatcher
from backend.service_manager import SERVICE_MANAGER, SERVICE_WEBSITE_INFO


class TestConversationalAIMaster(unittest.TestCase):

    def setUp(self):
        CONVERSATION_CONTEXT.reset()
        SERVICE_MANAGER.reset_state()
        self.intent_engine = IntentEngine()

    # -------------------------------------------------------------
    # 1. Audio Listening Parameters & Pre-speech Buffering
    # -------------------------------------------------------------
    def test_audio_parameters(self):
        self.assertEqual(vat.SAMPLE_RATE, 16000)
        self.assertEqual(vat.WAKE_FRAME_SIZE, 1280)
        self.assertEqual(vat.COMMAND_FRAME_SIZE, 320)
        self.assertEqual(vat.SILENCE_DURATION, 1.5)
        self.assertEqual(vat.POST_RESPONSE_LISTEN_DELAY, 0.5)
        self.assertEqual(vat.MAX_COMMAND_DURATION, 60.0)
        self.assertEqual(vat.SPEECH_START_TIMEOUT, 15.0)
        self.assertEqual(vat.PRE_SPEECH_BUFFER_DURATION, 0.8)
        self.assertEqual(vat.POST_SPEECH_PADDING_DURATION, 0.5)

    def test_pre_speech_frame_count(self):
        frame_seconds = vat.COMMAND_FRAME_SIZE / vat.SAMPLE_RATE  # 320 / 16000 = 0.02s
        pre_speech_frames = int(vat.PRE_SPEECH_BUFFER_DURATION / frame_seconds)
        self.assertEqual(pre_speech_frames, 40)  # 0.8 / 0.02 = 40 frames

        post_padding_frames = int(vat.POST_SPEECH_PADDING_DURATION / frame_seconds)
        self.assertEqual(post_padding_frames, 25)  # 0.5 / 0.02 = 25 frames

    # -------------------------------------------------------------
    # 2. Wake Word Activation & Response
    # -------------------------------------------------------------
    def test_wake_word_intent(self):
        for wake_phrase in ["hey maya", "hi maya", "hello maya", "maya"]:
            classified = self.intent_engine.classify_intent(wake_phrase)
            self.assertEqual(classified["intent"], "wake_greeting")

    # -------------------------------------------------------------
    # 3. Negation Handling
    # -------------------------------------------------------------
    def test_negation_detection_english(self):
        cmd = "I don't want to open Facebook"
        classified = self.intent_engine.classify_intent(cmd)
        self.assertEqual(classified["intent"], "negated_command")
        self.assertIn("open facebook", classified["negated_action"].lower())

        # Dispatcher must NOT open Facebook and must acknowledge politely
        ok, resp = dispatcher.execute_command(cmd)
        self.assertTrue(ok)
        self.assertIn("will not", resp.lower())
        self.assertIn("open facebook", resp.lower())

    def test_negation_detection_variations(self):
        variations = [
            ("Don't search for weather", "search for weather"),
            ("Please do not play the video", "play the video"),
            ("Never mute the sound", "mute the sound"),
        ]
        for cmd, expected_action in variations:
            classified = self.intent_engine.classify_intent(cmd)
            self.assertEqual(classified["intent"], "negated_command")
            self.assertIn(expected_action.lower(), classified["negated_action"].lower())

    def test_negation_detection_nepali(self):
        cmd = "मलाई फेसबुक खोल्नु छैन"
        classified = self.intent_engine.classify_intent(cmd)
        self.assertEqual(classified["intent"], "negated_command")

        cmd2 = "भिडियो नबजाउनुहोस्"
        classified2 = self.intent_engine.classify_intent(cmd2)
        self.assertEqual(classified2["intent"], "negated_command")

    # -------------------------------------------------------------
    # 4. Multi-Turn Pronoun & Context Reference Resolution
    # -------------------------------------------------------------
    def test_multi_turn_college_resolution(self):
        # Step 1: User asks about PCPS College
        ok1, resp1 = dispatcher.execute_command("Search for PCPS College")
        self.assertTrue(ok1)
        self.assertIn("PCPS College", resp1)
        self.assertEqual(CONVERSATION_CONTEXT.current_organization.lower(), "pcps college")

        # Step 2: "Find its phone number" -> pronoun "its" must resolve to "pcps college"
        ok2, resp2 = dispatcher.execute_command("Find its phone number")
        self.assertTrue(ok2)
        self.assertTrue("+977" in resp2 or "5970222" in resp2 or "phone" in resp2.lower())

        # Step 3: "Where is it located?" -> pronoun "it" must resolve to "pcps college"
        ok3, resp3 = dispatcher.execute_command("Where is it located?")
        self.assertTrue(ok3)
        self.assertTrue("Lalitpur" in resp3 or "Kupondole" in resp3 or "located" in resp3.lower())

        # Step 4: "Open its official website" -> resolves to pcps college official website
        ok4, resp4 = dispatcher.execute_command("Open its official website")
        self.assertTrue(ok4)
        self.assertTrue("pcps" in resp4.lower())

        # Step 5: "Check its courses" -> resolves to pcps college courses
        ok5, resp5 = dispatcher.execute_command("Check its courses")
        self.assertTrue(ok5)
        self.assertTrue("BSc" in resp5 or "Computer Science" in resp5 or "courses" in resp5.lower() or "programs" in resp5.lower())

    def test_multi_turn_nepali_pronoun_resolution(self):
        # Step 1: Search Pulchowk Campus
        ok1, resp1 = dispatcher.execute_command("Search for Pulchowk Campus")
        self.assertTrue(ok1)

        # Step 2: "यसको फोन नम्बर पत्ता लगाउनुहोस्" -> resolves "यसको" to "pulchowk campus"
        resolved_text, was_modified = CONVERSATION_CONTEXT.resolve_contextual_references("यसको फोन नम्बर पत्ता लगाउनुहोस्")
        self.assertTrue(was_modified)
        self.assertIn("pulchowk campus", resolved_text.lower())

    # -------------------------------------------------------------
    # 5. Website Information Service (Nepalese Institutions)
    # -------------------------------------------------------------
    def test_institution_knowledge_base(self):
        institutions = [
            ("pcps college", "Kandevsthan, Kupondole, Lalitpur"),
            ("kathmandu university", "Dhulikhel, Kavre"),
            ("pulchowk campus", "Pulchowk, Lalitpur"),
            ("tribhuvan university", "Kirtipur, Kathmandu"),
            ("nepal police hospital", "Maharajgunj, Kathmandu"),
        ]
        for name, expected_loc in institutions:
            ok, msg, data = WEBSITE_INFO_SERVICE.search_organization(name)
            self.assertTrue(ok)
            self.assertIn(expected_loc.lower(), data["location"].lower())
            self.assertTrue(len(data["phone"]) > 0)
            self.assertTrue(data["website"].startswith("http"))

    # -------------------------------------------------------------
    # 6. Multi-Step Compound Instruction Planning
    # -------------------------------------------------------------
    def test_compound_command_detection_and_splitting(self):
        cmd1 = "Open YouTube and search for Python tutorials"
        self.assertTrue(MULTI_STEP_PLANNER.is_compound_command(cmd1))
        steps1 = MULTI_STEP_PLANNER.split_instructions(cmd1)
        self.assertEqual(len(steps1), 2)
        self.assertIn("Open YouTube", steps1[0])
        self.assertIn("search for Python tutorials", steps1[1])

        cmd2 = "Search for PCPS College, find its official website, check its contact details and tell me where it is located"
        self.assertTrue(MULTI_STEP_PLANNER.is_compound_command(cmd2))
        steps2 = MULTI_STEP_PLANNER.split_instructions(cmd2)
        self.assertEqual(len(steps2), 4)

    def test_protected_phrases_not_split(self):
        self.assertFalse(MULTI_STEP_PLANNER.is_compound_command("Play Tom and Jerry"))
        self.assertFalse(MULTI_STEP_PLANNER.is_compound_command("Search for rock and roll music"))

    def test_multi_step_sequential_execution(self):
        cmd = "Search for Pulchowk Campus and find its location"
        ok, composite_response = dispatcher.execute_command(cmd)
        self.assertTrue(ok)
        self.assertIn("Pulchowk", composite_response)
        self.assertTrue("Lalitpur" in composite_response or "located" in composite_response.lower())

    # -------------------------------------------------------------
    # 7. Conversational Farewell vs Application Shutdown
    # -------------------------------------------------------------
    def test_farewell_does_not_shutdown(self):
        farewells = ["goodbye", "bye", "see you later", "फेरि भेटौँला"]
        for f in farewells:
            classified = self.intent_engine.classify_intent(f)
            self.assertEqual(classified["intent"], "conversational_farewell")
            ok, msg = dispatcher.execute_command(f)
            self.assertTrue(ok)
            self.assertIn("goodbye", msg.lower())

    def test_explicit_application_shutdown(self):
        shutdowns = ["shut down va assist", "exit the application", "close va assist completely"]
        for s in shutdowns:
            classified = self.intent_engine.classify_intent(s)
            self.assertEqual(classified["intent"], "application_shutdown")

    # -------------------------------------------------------------
    # 8. Natural Responses & Tailored Follow-Ups
    # -------------------------------------------------------------
    def test_response_generator_follow_ups(self):
        data = {
            "name": "PCPS College",
            "phone": "+977-1-5970222",
            "email": "info@pcps.edu.np",
            "location": "Kupondole, Lalitpur",
            "website": "https://www.pcpscollege.edu.np",
            "courses": ["BSc (Hons) Computer Science"],
        }
        resp = RESPONSE_GENERATOR.format_organization_response("PCPS College", "contact", data)
        self.assertIn("+977-1-5970222", resp)
        # Should include a question follow-up rather than just "Done"
        self.assertIn("?", resp)
        self.assertNotIn("Done.", resp)


if __name__ == "__main__":
    unittest.main()
