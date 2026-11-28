"""
inspect_dataset.py
Inspects the raw warm-chat-12k dataset file: warm-chat-12k-train.jsonl.
Analyzes row count, schema, role distribution, sources, turn counts, and anomalies.
"""

import os
import sys
import json
from pathlib import Path
from collections import Counter

DATASET_FILE = Path(__file__).resolve().parent.parent / "dataset" / "warm-chat-12k-train.jsonl"
REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

def inspect():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATASET_FILE.exists():
        print(f"[Error] Dataset file not found: {DATASET_FILE}")
        sys.exit(1)

    print(f"[Inspection] Inspecting {DATASET_FILE.name} ({DATASET_FILE.stat().st_size:,} bytes)...")

    total_rows = 0
    malformed_rows = 0
    sources_counter = Counter()
    roles_counter = Counter()
    turns_distribution = Counter()
    user_turns_dist = Counter()
    empty_messages_count = 0
    non_alternating_turns = 0
    total_words = 0
    total_chars = 0

    samples_by_source = {}

    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            total_rows += 1
            line = line.strip()
            if not line:
                malformed_rows += 1
                continue

            try:
                rec = json.loads(line)
            except Exception as e:
                malformed_rows += 1
                continue

            src = rec.get("src", "unknown")
            sources_counter[src] += 1

            messages = rec.get("messages")
            if not isinstance(messages, list) or not messages:
                malformed_rows += 1
                continue

            num_turns = len(messages)
            turns_distribution[num_turns] += 1

            u_count = sum(1 for m in messages if m.get("role") == "user")
            user_turns_dist[u_count] += 1

            prev_role = None
            for m in messages:
                role = m.get("role")
                content = m.get("content", "")
                roles_counter[role] += 1

                if not isinstance(content, str) or not content.strip():
                    empty_messages_count += 1

                if prev_role is not None and prev_role == role:
                    non_alternating_turns += 1
                prev_role = role

                total_words += len(content.split())
                total_chars += len(content)

            if src not in samples_by_source and len(messages) >= 2:
                samples_by_source[src] = messages[:2]

    avg_turns = sum(k * v for k, v in turns_distribution.items()) / total_rows if total_rows else 0
    avg_user_turns = sum(k * v for k, v in user_turns_dist.items()) / total_rows if total_rows else 0
    avg_words_per_turn = total_words / sum(roles_counter.values()) if roles_counter else 0

    print(f"\n================ WARM CHAT 12K RAW AUDIT ================")
    print(f"Total raw records: {total_rows:,}")
    print(f"Malformed rows: {malformed_rows}")
    print(f"Empty messages: {empty_messages_count}")
    print(f"Non-alternating turns: {non_alternating_turns}")
    print(f"Observed roles: {dict(roles_counter)}")
    print(f"Average turns per dialogue: {avg_turns:.2f} (User turns: {avg_user_turns:.2f})")
    print(f"Average words per turn: {avg_words_per_turn:.2f}")

    print(f"\nSource distribution (`src` field):")
    for src, count in sources_counter.most_common():
        pct = (count / total_rows) * 100
        print(f"  - {src}: {count:,} ({pct:.2f}%)")

    print(f"\nTurn count distribution (Top 10):")
    for turns, count in turns_distribution.most_common(10):
        pct = (count / total_rows) * 100
        print(f"  - {turns} turns: {count:,} dialogues ({pct:.2f}%)")

    print(f"\nUser turn count distribution (Top 10):")
    for u_turns, count in user_turns_dist.most_common(10):
        pct = (count / total_rows) * 100
        print(f"  - {u_turns} user turns: {count:,} dialogues ({pct:.2f}%)")

    summary = {
        "dataset_name": "minas2025/warm-chat-12k",
        "file_name": DATASET_FILE.name,
        "file_size_bytes": DATASET_FILE.stat().st_size,
        "total_rows": total_rows,
        "malformed_rows": malformed_rows,
        "empty_messages": empty_messages_count,
        "non_alternating_turns": non_alternating_turns,
        "roles": dict(roles_counter),
        "sources": dict(sources_counter),
        "avg_turns": round(avg_turns, 2),
        "avg_user_turns": round(avg_user_turns, 2),
        "avg_words_per_turn": round(avg_words_per_turn, 2),
        "turn_distribution": dict(turns_distribution)
    }

    report_path = REPORTS_DIR / "raw_inspection_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nReport written to: {report_path}")

if __name__ == "__main__":
    inspect()
