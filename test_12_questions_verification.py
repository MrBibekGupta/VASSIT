"""
Verification Test for VA Assist Conversational AI Repair
Tests the 12 required test questions through the actual CONVERSATION_CONTROLLER.
"""

import time
import json
from backend.conversational_ai.conversation_controller import CONVERSATION_CONTROLLER
from backend.conversational_ai.intent_classifier import (
    CORE_INTENT_CLASSIFIER,
    TYPE_A_CONVERSATION,
    TYPE_B_BACKGROUND_SEARCH,
    TYPE_C_EXPLICIT_OPERATION,
)

TEST_QUESTIONS = [
    {
        "id": 1,
        "query": "How are you?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["doing", "thank you", "well", "how are you"],
        "disallowed_keywords": ["developer", "API_KEY", "wake_greeting", "Guidance"],
    },
    {
        "id": 2,
        "query": "Hey, how are you?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["doing", "well", "thank you"],
        "disallowed_keywords": ["developer", "API_KEY", "Hello! I am VA Assist. How can I help you today?"],
    },
    {
        "id": 3,
        "query": "Do you know about NPL?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Nepal Premier League", "Non-Performing Loan", "National Physical Laboratory"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 4,
        "query": "What is NPL?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Nepal Premier League", "Non-Performing Loan", "National Physical Laboratory"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 5,
        "query": "Tell me about Nepal.",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Nepal", "Himalayas", "Kathmandu", "Everest"],
        "disallowed_keywords": ["developer", "API_KEY", "Guidance"],
    },
    {
        "id": 6,
        "query": "Where is the Terai region?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Terai", "southern", "Nepal", "plains"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 7,
        "query": "Who is the Prime Minister of India?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Narendra Modi"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 8,
        "query": "Who is the Prime Minister of Nepal?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["K.P. Sharma Oli", "Oli"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 9,
        "query": "Tell me a joke.",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["programmers", "bugs"],
        "disallowed_keywords": ["developer", "API_KEY", "Hello! I am VA Assist"],
    },
    {
        "id": 10,
        "query": "Okay, how are you? Tell me a joke.",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["doing great", "joke", "bugs"],
        "disallowed_keywords": ["developer", "API_KEY"],
    },
    {
        "id": 11,
        "query": "What is artificial intelligence?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Artificial Intelligence", "intelligence", "learning"],
        "disallowed_keywords": ["developer", "API_KEY", "Regarding your question"],
    },
    {
        "id": 12,
        "query": "What is the capital of Japan?",
        "expected_intent": TYPE_A_CONVERSATION,
        "expected_keywords": ["Tokyo", "Japan"],
        "disallowed_keywords": ["developer", "API_KEY", "Regarding your question", "Meiji Restoration"],
    },
]

def run_tests():
    print("=" * 80)
    print("VA ASSIST - 12 QUESTIONS CONVERSATIONAL AI VERIFICATION TEST")
    print("=" * 80)
    
    results = []
    all_passed = True

    for test in TEST_QUESTIONS:
        q_id = test["id"]
        query = test["query"]
        
        # Test intent classification
        classified_type, meta = CORE_INTENT_CLASSIFIER.classify_request(query)
        
        # Measure latency
        start_t = time.perf_counter()
        success, response_text, cards = CONVERSATION_CONTROLLER.handle_user_input(query)
        duration_ms = (time.perf_counter() - start_t) * 1000.0
        
        # Validation checks
        has_expected = any(kw.lower() in response_text.lower() for kw in test["expected_keywords"])
        has_disallowed = any(kw.lower() in response_text.lower() for kw in test["disallowed_keywords"])
        
        passed = success and has_expected and not has_disallowed
        if not passed:
            all_passed = False
            
        res_entry = {
            "id": q_id,
            "query": query,
            "classified_intent": classified_type,
            "latency_ms": round(duration_ms, 2),
            "success": success,
            "passed": passed,
            "response": response_text,
            "cards_count": len(cards),
        }
        results.append(res_entry)
        
        status_str = "PASS" if passed else "FAIL"
        print(f"\n[{status_str}] Q{q_id}: \"{query}\" ({round(duration_ms, 1)}ms)")
        print(f"       Intent: {classified_type}")
        print(f"       Response:\n{response_text.strip()}")
        if not passed:
            print(f"       FAILED: has_expected={has_expected}, has_disallowed={has_disallowed}")

    print("\n" + "=" * 80)
    print(f"SUMMARY: {sum(1 for r in results if r['passed'])}/{len(results)} PASSED")
    print("=" * 80)
    
    with open("test_12_questions_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
        
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)
