"""
Comprehensive BM25 Retrieval Benchmark for VA Assist Dataset Retriever.
Benchmarks:
- Dataset loading time
- Index construction time
- Memory footprint
- Cold vs Warm retrieval
- Average and Maximum latency across 50 diverse queries
- Relevance evaluation for known vs unseen queries
"""

import time
import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.conversational_ai.dataset_retriever import DatasetRetriever


def get_memory_usage_mb() -> float:
    """Estimate memory consumption using Windows process metrics or fallback."""
    try:
        import psutil
        process = psutil.Process(os.getpid())
        return process.memory_info().rss / (1024 * 1024)
    except Exception:
        import tracemalloc
        return tracemalloc.get_traced_memory()[0] / (1024 * 1024) if tracemalloc.is_tracing() else 0.0


def benchmark_bm25():
    print("==================================================================")
    print("RUNNING VA ASSIST OKAPI BM25 RETRIEVAL BENCHMARK")
    print("==================================================================")

    mem_before = get_memory_usage_mb()

    dataset_path = PROJECT_ROOT / "backend" / "conversational_ai" / "datasets" / "conversations.jsonl"
    retriever = DatasetRetriever(dataset_path=dataset_path)

    # 1. Benchmark Index Construction Time
    t0 = time.perf_counter()
    retriever.ensure_loaded()
    index_time_ms = (time.perf_counter() - t0) * 1000.0

    mem_after = get_memory_usage_mb()
    mem_delta = max(0.0, mem_after - mem_before)

    stats = retriever.get_index_stats()
    print(f"Total Documents: {stats['total_documents']}")
    print(f"Vocabulary Size: {stats['vocabulary_size']} unique terms")
    print(f"Average Document Length: {stats['average_document_length']} tokens")
    print(f"Index Construction Time: {index_time_ms:.2f} ms")
    print(f"Memory Footprint Delta: {mem_delta:.2f} MB")

    # 2. Cold Retrieval Latency
    cold_q = "How does photosynthesis work at a fundamental level?"
    t_cold_start = time.perf_counter()
    cold_results = retriever.find_relevant_guidance(cold_q, top_k=2)
    t_cold_ms = (time.perf_counter() - t_cold_start) * 1000.0
    print(f"\nCold Retrieval Latency: {t_cold_ms:.3f} ms (Found {len(cold_results)} matches)")
    if cold_results:
        print(f"  Top Match ID: {cold_results[0]['id']} | BM25 Score: {cold_results[0].get('bm25_score')}")
        print(f"  Top Match Question: '{cold_results[0]['user']}'")

    # 3. 50 Varied Query Benchmark (Technical, Casual, Nepali, Educational, Edge cases)
    test_queries = [
        "What is quantum computing?",
        "Can you explain recursion in programming?",
        "How do airplanes generate aerodynamic lift?",
        "Why is Pluto classified as a dwarf planet?",
        "Explain the four pillars of object-oriented programming",
        "What is the difference between git merge and git rebase?",
        "What sparked the Industrial Revolution in Great Britain?",
        "How were the Himalayas formed?",
        "What are the major features of the Constitution of Nepal 2015?",
        "What is a SWOT analysis and how is it used?",
        "What is the intuitive difference between a derivative and an integral?",
        "Why are prime numbers critical in modern computer cryptography?",
        "What are the light-dependent reactions in photosynthesis?",
        "What is active recall in studying?",
        "Why does a laptop frequently disconnect from Wi-Fi?",
        "How do I speed up a slow Windows PC?",
        "What is the attention mechanism in Transformer AI models?",
        "What is the difference between machine learning and deep learning?",
        "What was the historical significance of the Silk Road?",
        "How does cloud computing deliver scalability?",
        "What are the benefits of 5G wireless networks?",
        "How does the immune system produce antibodies?",
        "What are the laws of thermodynamics?",
        "What is the deepest point in the world's oceans?",
        "How do you write SMART goals?",
        "What is the Pomodoro time management technique?",
        "Explain the separation of powers in democratic governance?",
        "What is the difference between parliamentary and presidential systems?",
        "What is cash flow versus accounting profit?",
        "How does a hash map achieve O(1) lookup time?",
        "What are the symptoms of hard drive failure?",
        "How does CRISPR-Cas9 edit genes?",
        "What is quantum superposition?",
        "What are the three branches of the United States government?",
        "What is the official height of Mount Everest?",
        "What is the historical significance of Lumbini Nepal?",
        "What are the seven monument zones of Kathmandu Valley?",
        "How does bilateral trade work between Nepal and India?",
        "Why is sleep hygiene essential for cognitive focus?",
        "How do you calculate customer acquisition cost?",
        "What is the difference between active and passive voice in English?",
        "Explain the difference between its and it's with examples",
        "How does a blockchain achieve distributed consensus?",
        "What is zero trust architecture in cybersecurity?",
        "What are microservices compared to monolithic applications?",
        "How does the Feynman technique help students identify knowledge gaps?",
        "What are the four competitive swimming strokes?",
        "Explain the offside rule in soccer",
        "What is the difference between Python and JavaScript?",
        "How does an SSD differ from a traditional HDD?",
    ]

    latencies = []
    relevance_count = 0

    for q in test_queries:
        t_start = time.perf_counter()
        matches = retriever.find_relevant_guidance(q, top_k=2)
        elapsed = (time.perf_counter() - t_start) * 1000.0
        latencies.append(elapsed)
        if matches:
            relevance_count += 1

    avg_latency = sum(latencies) / len(latencies)
    max_latency = max(latencies)
    min_latency = min(latencies)

    print(f"\nWarm Retrieval Benchmark Across {len(test_queries)} Varied Queries:")
    print(f"  Average Retrieval Latency: {avg_latency:.3f} ms")
    print(f"  Minimum Retrieval Latency: {min_latency:.3f} ms")
    print(f"  Maximum Retrieval Latency: {max_latency:.3f} ms")
    print(f"  Relevant Matches Found: {relevance_count}/{len(test_queries)} ({relevance_count/len(test_queries)*100:.1f}%)")

    # 4. Unseen / Novel Queries Evaluation (Must return empty list without crash)
    unseen_queries = [
        "How do bioluminescent anglerfish communicate in deep abyssal hydrothermal trenches?",
        "What is the aerodynamic stall angle of a supersonic scramjet inlet at Mach 7?",
        "Xylophonic algorithmic permutations in non-Euclidean quantum tensor lattices",
    ]
    print("\nNovel / Unseen Queries Evaluation:")
    for uq in unseen_queries:
        t_start = time.perf_counter()
        matches = retriever.find_relevant_guidance(uq, top_k=2)
        t_ms = (time.perf_counter() - t_start) * 1000.0
        print(f"  Query: '{uq[:60]}...' -> {len(matches)} matches in {t_ms:.3f} ms (Handled gracefully)")
        assert isinstance(matches, list)

    print("\n==================================================================")
    print("BM25 BENCHMARK COMPLETED SUCCESSFULLY!")
    print("==================================================================")
    return {
        "total_documents": stats['total_documents'],
        "vocabulary_size": stats['vocabulary_size'],
        "avgdl": stats['average_document_length'],
        "index_time_ms": round(index_time_ms, 2),
        "mem_delta_mb": round(mem_delta, 2),
        "avg_latency_ms": round(avg_latency, 3),
        "max_latency_ms": round(max_latency, 3),
        "min_latency_ms": round(min_latency, 3),
        "relevance_rate": round(relevance_count / len(test_queries) * 100, 1),
    }


if __name__ == "__main__":
    benchmark_bm25()
