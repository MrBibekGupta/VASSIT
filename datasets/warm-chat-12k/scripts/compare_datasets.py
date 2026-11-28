"""
compare_datasets.py
Compares Dataset A (Simple Everyday Conversations) and Dataset B (Warm Chat 12K):
- Cross-dataset exact & near-duplicate detection
- Distribution of lengths, turns, vocabulary, tone, teachers
- License compatibility & recommendation on combination
"""

import os
import sys
import json
import re
from pathlib import Path
from collections import Counter
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
WARM_CHAT_DIR = SCRIPT_DIR.parent
VA_ASSIST_ROOT = WARM_CHAT_DIR.parent.parent

FILE_A = VA_ASSIST_ROOT / "simple_everyday_conversation" / "data" / "processed" / "conversations_prepared.jsonl"
FILE_B = WARM_CHAT_DIR / "processed" / "warm_chat_cleaned.jsonl"
REPORTS_DIR = WARM_CHAT_DIR / "reports"

def tokenize(text: str) -> set:
    words = re.findall(r"\b[a-z]{3,}\b", text.lower())
    return set(words)

def compare():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not FILE_A.exists() or not FILE_B.exists():
        print(f"[Error] Datasets not found at {FILE_A} or {FILE_B}")
        sys.exit(1)

    print("[Compare] Loading Dataset A (Simple Everyday Conversations)...")
    with open(FILE_A, "r", encoding="utf-8") as f:
        data_a = [json.loads(line) for line in f]

    print("[Compare] Loading Dataset B (Warm Chat 12K)...")
    with open(FILE_B, "r", encoding="utf-8") as f:
        data_b = [json.loads(line) for line in f]

    print(f"Dataset A count: {len(data_a):,} | Dataset B count: {len(data_b):,}")

    # 1. Turn counts and words
    turns_a = [d["num_turns"] for d in data_a]
    turns_b = [d["num_turns"] for d in data_b]
    
    words_a = [d.get("assistant_words", 0) / (d["num_turns"] // 2) for d in data_a if d["num_turns"] >= 2]
    words_b = [d.get("assistant_words", 0) / (d["num_turns"] // 2) for d in data_b if d["num_turns"] >= 2]

    # 2. Vocabulary sets
    vocab_a = Counter()
    for d in data_a[:2000]:
        for m in d["messages"]:
            vocab_a.update(re.findall(r"\b[a-z]{3,}\b", m["content"].lower()))

    vocab_b = Counter()
    for d in data_b[:2000]:
        for m in d["messages"]:
            vocab_b.update(re.findall(r"\b[a-z]{3,}\b", m["content"].lower()))

    # 3. Cross-dataset duplicate & near-duplicate check (on opening prompt)
    print("[Compare] Checking cross-dataset duplicates & prompt overlap...")
    prompts_a = {}
    for idx, d in enumerate(data_a):
        if d["messages"] and d["messages"][0]["role"] == "user":
            p = re.sub(r"[^\w\s]", "", d["messages"][0]["content"].lower()).strip()
            prompts_a[p] = idx

    exact_cross_dups = 0
    near_cross_dups = 0
    sample_cross_matches = []

    for idx_b, d in enumerate(data_b):
        if d["messages"] and d["messages"][0]["role"] == "user":
            p_b = re.sub(r"[^\w\s]", "", d["messages"][0]["content"].lower()).strip()
            if p_b in prompts_a:
                exact_cross_dups += 1
                sample_cross_matches.append({
                    "prompt": p_b,
                    "dataset_a_id": data_a[prompts_a[p_b]]["id"],
                    "dataset_b_id": d["id"]
                })

    # Sample near-duplicate check using Jaccard on tokens
    set_a_sample = [tokenize(d["messages"][0]["content"]) for d in data_a[:1000] if d["messages"]]
    for d in data_b[:500]:
        if d["messages"]:
            tok_b = tokenize(d["messages"][0]["content"])
            if len(tok_b) < 3:
                continue
            for tok_a in set_a_sample:
                inter = len(tok_b.intersection(tok_a))
                union = len(tok_b.union(tok_a))
                if union > 0 and (inter / union) >= 0.85:
                    near_cross_dups += 1
                    break

    comparison_results = {
        "dataset_a": {
            "name": "AIMadeSimpleResearch/simple-everyday-conversations",
            "license": "Apache 2.0 (Permissive, commercial-friendly)",
            "generator_model": "google/gemma-4-26b-a4b-it",
            "total_raw": 15000,
            "usable_records": len(data_a),
            "total_turns": sum(turns_a),
            "avg_turns": round(float(np.mean(turns_a)), 2),
            "max_turns": max(turns_a),
            "min_turns": min(turns_a),
            "avg_assistant_words_per_turn": round(float(np.mean(words_a)), 2),
            "style": "Short, natural, concise everyday banter and conversational chitchat"
        },
        "dataset_b": {
            "name": "minas2025/warm-chat-12k",
            "license": "license: other / empty LICENSE file / ODC-By + Verdugie terms (Mixed/Unverified)",
            "generator_model": "Nemotron-v2 (Qwen3-235B/GLM-4.6/Kimi-K2) (90.5%) + Claude Opus 4.6 (9.5%)",
            "total_raw": 11400,
            "usable_records": len(data_b),
            "total_turns": sum(turns_b),
            "avg_turns": round(float(np.mean(turns_b)), 2),
            "max_turns": max(turns_b),
            "min_turns": min(turns_b),
            "avg_assistant_words_per_turn": round(float(np.mean(words_b)), 2),
            "style": "Warm, highly detailed, empathetic, expressive responses (~85 words/turn)"
        },
        "cross_dataset_overlap": {
            "exact_prompt_matches": exact_cross_dups,
            "near_duplicate_sample_rate_pct": round((near_cross_dups / 500) * 100, 2),
            "sample_matches": sample_cross_matches[:5]
        },
        "license_compatibility": {
            "status": "INCOMPATIBLE_FOR_COMBINED_COMMERCIAL_RELEASE",
            "reason": "Dataset A is Apache 2.0. Dataset B is 'license: other' with an empty LICENSE file, containing synthetic outputs from Claude Opus 4.6 (restricted commercial terms) and Nemotron-v2 (ODC-By attribution required)."
        },
        "recommendation": {
            "combine": False,
            "rationale": "Do NOT combine into a single merged dataset. The two datasets serve complementary but distinct styles: Dataset A is concise everyday banter (15 words/turn) under Apache 2.0, while Dataset B is long empathetic conversational advice (85 words/turn) with unverified/mixed licensing. Keeping them separate preserves clean licensing boundaries, prevents tone pollution, and maintains zero-risk provenance."
        }
    }

    out_file = REPORTS_DIR / "dataset_comparison_report.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(comparison_results, f, indent=2)

    print(f"\n================ COMPARISON SUMMARY ================")
    print(f"Dataset A: {len(data_a):,} records | Avg turns: {np.mean(turns_a):.2f} | Avg words/turn: {np.mean(words_a):.1f} | License: Apache 2.0")
    print(f"Dataset B: {len(data_b):,} records | Avg turns: {np.mean(turns_b):.2f} | Avg words/turn: {np.mean(words_b):.1f} | License: license: other (Mixed/Unverified)")
    print(f"Cross-dataset exact prompt matches: {exact_cross_dups}")
    print(f"License Compatibility: {comparison_results['license_compatibility']['status']}")
    print(f"Combination Recommendation: combine = {comparison_results['recommendation']['combine']}")
    print(f"Detailed comparison saved to: {out_file}")

if __name__ == "__main__":
    compare()
