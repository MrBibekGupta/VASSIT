"""
Comprehensive Test Suite for VA Assist Conversational AI Engine,
Dataset Validation, and Background Search Subsystem
"""

import os
import sys
import time
import json
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Set test mode
os.environ["VA_ASSIST_TEST_MODE"] = "1"

from backend.conversational_ai import (
    CONVERSATION_CONTROLLER,
    TYPE_A_CONVERSATION,
    TYPE_B_BACKGROUND_SEARCH,
    TYPE_C_EXPLICIT_OPERATION,
    ConversationMemory,
    DatasetRetriever,
    IntentClassifier,
    ResponseFormatter,
)
from backend.conversational_ai.dataset_validator import validate_dataset
from backend.information_retrieval import (
    SearchCache,
    SourceVerifier,
    GoogleSearchProvider,
    OrganicBackendSearchProvider,
    SearchOrchestrator,
)
from backend.service_manager import (
    SERVICE_MANAGER,
    SERVICE_AI_ASSISTANT,
    SERVICE_BROWSER,
    SERVICE_YOUTUBE,
    SERVICE_EMAIL,
)
from backend import dispatcher


def test_dataset_integrity():
    print("\n--- TEST 1: Dataset Integrity & 35 Categories Coverage ---")
    dataset_path = PROJECT_ROOT / "backend" / "conversational_ai" / "datasets" / "conversations.jsonl"
    report_path = PROJECT_ROOT / "backend" / "conversational_ai" / "datasets" / "dataset_validation_report.json"

    assert dataset_path.exists(), f"Dataset not found at {dataset_path}"
    assert report_path.exists(), f"Report not found at {report_path}"

    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    stats = report.get("statistics", {})
    criteria = report.get("criteria_evaluations", {})
    total_valid = stats.get("valid_primary_examples", 0)
    cats_covered = stats.get("total_categories", 0)
    dup_ids = criteria.get("zero_duplicate_ids", {}).get("duplicates_found", 0)
    dup_qs = criteria.get("zero_duplicate_questions", {}).get("duplicates_found", 0)

    print(f"Validation Status: {report.get('validation_status')}")
    print(f"Total Valid Examples: {total_valid}")
    print(f"Categories Covered: {cats_covered}/35")
    print(f"Duplicate IDs: {dup_ids}")
    print(f"Duplicate Questions: {dup_qs}")

    assert report.get("validation_status") == "PASSED", "Validation status is not PASSED"
    assert total_valid >= 5555, f"Total valid examples less than 5,555: {total_valid}"
    assert cats_covered == 35, f"Not all 35 categories covered: {cats_covered}"
    assert dup_ids == 0, f"Duplicate IDs found: {dup_ids}"
    assert dup_qs == 0, f"Duplicate questions found: {dup_qs}"
    print("✓ Dataset integrity test PASSED!")


def test_dataset_retriever_performance():
    print("\n--- TEST 2: Dataset Retriever Sub-5ms Performance ---")
    dataset_path = PROJECT_ROOT / "backend" / "conversational_ai" / "datasets" / "conversations.jsonl"
    retriever = DatasetRetriever(dataset_path=dataset_path)
    retriever.ensure_loaded()

    dataset_queries = [
        "What is quantum computing?",
        "Can you explain recursion in programming?",
        "What is artificial intelligence?",
        "Tell me about Nepal history",
        "Hello VA Assist, how are you today?",
    ]

    total_time = 0.0
    for q in dataset_queries:
        t0 = time.perf_counter()
        results = retriever.find_relevant_guidance(q, top_k=2)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        total_time += elapsed_ms
        print(f"Dataset Query: '{q}' -> Retrieved {len(results)} matches in {elapsed_ms:.2f} ms")
        assert len(results) > 0, f"Expected matches for query '{q}'"
        assert elapsed_ms < 15.0, f"Retrieval too slow ({elapsed_ms:.2f} ms)"

    avg_ms = total_time / len(dataset_queries)
    print(f"Average retrieval latency: {avg_ms:.2f} ms")
    assert avg_ms < 5.0, f"Average retrieval latency exceeded 5ms: {avg_ms:.2f} ms"

    # Novel / unseen question test (must return empty list without crash)
    unseen_q = "How do fluorescent jellyfish navigate deep oceanic hydrothermal trenches?"
    t0 = time.perf_counter()
    unseen_results = retriever.find_relevant_guidance(unseen_q, top_k=2)
    elapsed_unseen = (time.perf_counter() - t0) * 1000.0
    print(f"Novel Query: '{unseen_q}' -> {len(unseen_results)} matches in {elapsed_unseen:.2f} ms (Handled gracefully)")
    assert isinstance(unseen_results, list)
    print("✓ Dataset retriever test PASSED!")


def test_intent_categorization():
    print("\n--- TEST 3: Intent Categorization (Type A vs Type B vs Type C) ---")
    classifier = IntentClassifier()

    cases = [
        ("What is machine learning?", TYPE_A_CONVERSATION),
        ("Explain how gravity works", TYPE_A_CONVERSATION),
        ("Compare Python and JavaScript", TYPE_A_CONVERSATION),
        ("Who is the current Prime Minister of Nepal?", TYPE_B_BACKGROUND_SEARCH),
        ("What is the weather in Kathmandu today?", TYPE_B_BACKGROUND_SEARCH),
        ("Latest news on earthquake in Nepal", TYPE_B_BACKGROUND_SEARCH),
        ("Open Chrome", TYPE_C_EXPLICIT_OPERATION),
        ("Search on YouTube for relaxing music", TYPE_C_EXPLICIT_OPERATION),
        ("Open Gmail", TYPE_C_EXPLICIT_OPERATION),
    ]

    for utterance, expected_type in cases:
        detected = classifier.classify(utterance)
        print(f"Utterance: '{utterance}' -> Detected: {detected} (Expected: {expected_type})")
        assert detected == expected_type, f"Mismatch for '{utterance}': got {detected}, expected {expected_type}"

    print("✓ Intent categorization test PASSED!")


def test_conversational_engine_type_a():
    print("\n--- TEST 4: Conversational Engine Type A & Multi-turn Memory ---")
    memory = ConversationMemory()
    controller = CONVERSATION_CONTROLLER
    controller.memory.clear()

    # Turn 1
    q1 = "What is machine learning?"
    ok1, resp1, cards1 = controller.handle_user_input(q1)
    print(f"Turn 1 Q: '{q1}'")
    print(f"Turn 1 A: {resp1[:120]}...")
    assert ok1 is True
    assert len(resp1) > 20
    assert len(cards1) == 0  # No search cards for pure Type A

    # Turn 2 - Pronoun resolution ("Give me an example of it")
    q2 = "Give me a practical example of it"
    ok2, resp2, cards2 = controller.handle_user_input(q2)
    print(f"Turn 2 Q: '{q2}'")
    print(f"Turn 2 A: {resp2[:120]}...")
    assert ok2 is True
    assert len(resp2) > 20

    # Turn 3 - Math calculation
    q3 = "What is 15 multiplied by 8?"
    ok3, resp3, cards3 = controller.handle_user_input(q3)
    print(f"Turn 3 Q: '{q3}'")
    print(f"Turn 3 A: {resp3}")
    assert ok3 is True
    assert "120" in resp3

    # Turn 4 - Unseen question handling
    q4 = "Can jellyfish survive in outer space without water?"
    ok4, resp4, cards4 = controller.handle_user_input(q4)
    print(f"Turn 4 Q: '{q4}'")
    print(f"Turn 4 A: {resp4[:120]}...")
    assert ok4 is True
    assert len(resp4) > 20

    print("✓ Conversational engine Type A test PASSED!")


def test_background_search_type_b():
    print("\n--- TEST 5: Background Search Type B & Real-time Status ---")
    controller = CONVERSATION_CONTROLLER
    controller.memory.clear()

    broadcast_events = []
    def mock_broadcast(event_type, data=None):
        if data is None and isinstance(event_type, dict):
            broadcast_events.append(event_type)
        else:
            broadcast_events.append({"type": event_type, **(data or {})})

    q = "Who is the current Prime Minister of Nepal?"
    ok, resp, cards = controller.handle_user_input(q, broadcast_fn=mock_broadcast)

    print(f"Query: '{q}'")
    print(f"Response: {resp[:150]}...")
    print(f"Search Cards count: {len(cards)}")
    print(f"Broadcast events received: {[e.get('status') or e.get('type') for e in broadcast_events]}")

    assert ok is True
    assert len(resp) > 20
    # Must have broadcasted 'searching' status
    searching_events = [e for e in broadcast_events if e.get("status") == "searching"]
    assert len(searching_events) > 0, "Expected 'searching' status broadcast"
    print("✓ Background search Type B test PASSED!")


def test_search_cache_and_source_verifier():
    print("\n--- TEST 6: Search Cache TTL and Source Verifier ---")
    cache = SearchCache(short_ttl=1.0, standard_ttl=5.0)
    verifier = SourceVerifier()

    # Cache test
    from backend.information_retrieval.search_provider import SearchResult
    dummy_results = [
        SearchResult(title="Kathmandu Post", url="https://kathmandupost.com/news", snippet="Nepal news", domain="kathmandupost.com", publisher="The Kathmandu Post", is_official=True)
    ]
    cache.set("nepal news latest", dummy_results)
    cached = cache.get("nepal news latest")
    assert cached is not None and len(cached) == 1
    time.sleep(1.1)
    expired = cache.get("nepal news latest")
    assert expired is None, "Expected cache entry to expire after TTL"

    # Source verifier test with multi-tier source categorization
    assert verifier.classify_source_type("mofa.gov.np") == "Official Government"
    assert verifier.classify_source_type("pcampus.edu.np") == "Academic"
    assert verifier.classify_source_type("ekantipur.com") == "News Publisher"
    assert verifier.classify_source_type("wikipedia.org") == "Reference"
    assert verifier.classify_source_type("randomblog.org") == "Secondary Source"
    assert verifier.is_official_or_authoritative("https://mofa.gov.np") is True
    assert verifier.is_official_or_authoritative("https://ekantipur.com") is False  # Correctly recognized as News, not Official Gov
    assert verifier.is_spam_or_ad("Free spam download cheap pills") is True
    assert verifier.is_spam_or_ad("Nepal Foreign Ministry official announcement") is False
    print("✓ Search cache and source verifier test PASSED!")


def test_dispatcher_service_preservation():
    print("\n--- TEST 7: Dispatcher Global Service & Social Preservation ---")
    SERVICE_MANAGER.reset_state()
    assert SERVICE_MANAGER.active_service == SERVICE_AI_ASSISTANT

    # Simulate user being on YouTube
    dispatcher.set_active_social_platform("youtube")
    assert dispatcher.get_active_social_platform() == "youtube"

    # User asks a conversational question while YouTube is active
    q = "What is quantum computing?"
    ok, resp = dispatcher.execute_command(q)

    print(f"Conversational query under YouTube: '{q}'")
    print(f"Response: {resp[:120]}...")
    assert ok is True
    assert len(resp) > 20

    # Ensure search results accessor works
    results = dispatcher.get_latest_search_results()
    assert isinstance(results, list)

    print("✓ Dispatcher global service and social preservation test PASSED!")


def run_all():
    print("==================================================================")
    print("STARTING VA ASSIST CONVERSATIONAL AI & BACKGROUND SEARCH TESTS")
    print("==================================================================")
    test_dataset_integrity()
    test_dataset_retriever_performance()
    test_intent_categorization()
    test_conversational_engine_type_a()
    test_background_search_type_b()
    test_search_cache_and_source_verifier()
    test_dispatcher_service_preservation()
    print("\n==================================================================")
    print("ALL CONVERSATIONAL AI & BACKGROUND SEARCH TESTS PASSED SUCCESSFULLY!")
    print("==================================================================")


if __name__ == "__main__":
    run_all()
