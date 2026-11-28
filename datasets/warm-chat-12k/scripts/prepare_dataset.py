"""
prepare_dataset.py
Standardized preprocessing, safety filtering, PII sanitization, and preparation for Warm Chat 12K.
Exports cleaned, deduplicated, and metadata-enriched dialogues and contextual pairs.
"""

import os
import sys
import json
import re
import shutil
import hashlib
from pathlib import Path
from collections import Counter

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DATASET_RAW_FILE = WORKSPACE_ROOT / "dataset" / "warm-chat-12k-train.jsonl"
RAW_DIR = WORKSPACE_ROOT / "raw"
PROCESSED_DIR = WORKSPACE_ROOT / "processed"
VALIDATION_DIR = WORKSPACE_ROOT / "validation"
REPORTS_DIR = WORKSPACE_ROOT / "reports"

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")
PHONE_REGEX = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
TOXIC_SLURS_REGEX = re.compile(r"\b(nigger|faggot|kike|chink|cunt)\b", re.IGNORECASE)

def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u200b\u200c\u200d\ufeff\u202a-\u202e]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()

def sanitize_pii(text: str) -> str:
    text = EMAIL_REGEX.sub("[EMAIL]", text)
    text = PHONE_REGEX.sub("[PHONE]", text)
    return text

def prepare():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Copy raw file to raw/
    raw_dest = RAW_DIR / "warm-chat-12k-train.jsonl"
    if not raw_dest.exists() and DATASET_RAW_FILE.exists():
        print(f"[Prep] Archiving raw file to {raw_dest.name}...")
        shutil.copyfile(DATASET_RAW_FILE, raw_dest)

    print("[Prep] Processing Warm Chat 12K...")

    total_records = 0
    removed_toxic = 0
    removed_duplicates = 0
    removed_too_short = 0
    dangling_trimmed = 0
    pii_redacted = 0

    seen_hashes = set()
    cleaned_dialogues = []
    filtering_reasons = []

    with open(DATASET_RAW_FILE, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            total_records += 1
            line = line.strip()
            if not line:
                continue

            rec = json.loads(line)
            src = rec.get("src", "unknown")
            messages = rec.get("messages", [])

            # Safety check: discard toxic content
            dialogue_text = " ".join(m.get("content", "") for m in messages)
            if TOXIC_SLURS_REGEX.search(dialogue_text):
                removed_toxic += 1
                filtering_reasons.append({"idx": idx, "reason": "toxic_content", "src": src})
                continue

            # Exact hash deduplication
            serialized = "||".join(f"{m.get('role')}:{m.get('content','').strip().lower()}" for m in messages)
            d_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
            if d_hash in seen_hashes:
                removed_duplicates += 1
                filtering_reasons.append({"idx": idx, "reason": "exact_duplicate", "src": src})
                continue
            seen_hashes.add(d_hash)

            # Clean and normalize message turns
            cleaned_msgs = []
            prev_role = None
            for m in messages:
                role = m.get("role")
                raw_c = normalize_text(m.get("content", ""))
                c = sanitize_pii(raw_c)
                if c != raw_c:
                    pii_redacted += 1

                if role in ("user", "assistant") and c:
                    # Role merging if consecutive duplicate roles
                    if prev_role == role and cleaned_msgs:
                        cleaned_msgs[-1]["content"] += "\n" + c
                    else:
                        cleaned_msgs.append({"role": role, "content": c})
                        prev_role = role

            # Trim dangling boundaries
            while cleaned_msgs and cleaned_msgs[0]["role"] != "user":
                cleaned_msgs.pop(0)
                dangling_trimmed += 1
            while cleaned_msgs and cleaned_msgs[-1]["role"] != "assistant":
                cleaned_msgs.pop()
                dangling_trimmed += 1

            if len(cleaned_msgs) < 2:
                continue

            # Check assistant response substance
            assistant_words = sum(len(m["content"].split()) for m in cleaned_msgs if m["role"] == "assistant")
            if assistant_words < 3:
                removed_too_short += 1
                filtering_reasons.append({"idx": idx, "reason": "insufficient_response_length", "src": src})
                continue

            user_words = sum(len(m["content"].split()) for m in cleaned_msgs if m["role"] == "user")

            dialogue_obj = {
                "id": f"warmchat_{len(cleaned_dialogues)+1:05d}",
                "dataset": "minas2025/warm-chat-12k",
                "source_teacher": src,
                "num_turns": len(cleaned_msgs),
                "user_words": user_words,
                "assistant_words": assistant_words,
                "messages": cleaned_msgs
            }
            cleaned_dialogues.append(dialogue_obj)

    # Contextual pairs extraction
    contextual_pairs = []
    for d in cleaned_dialogues:
        history = []
        for m in d["messages"]:
            if m["role"] == "user":
                history.append(m["content"])
            elif m["role"] == "assistant":
                if history:
                    contextual_pairs.append({
                        "dialogue_id": d["id"],
                        "dataset": d["dataset"],
                        "source_teacher": d["source_teacher"],
                        "context": list(history),
                        "prompt": history[-1],
                        "response": m["content"]
                    })
                    history.append(m["content"])

    # Export cleaned files
    out_dialogues = PROCESSED_DIR / "warm_chat_cleaned.jsonl"
    with open(out_dialogues, "w", encoding="utf-8") as f:
        for d in cleaned_dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    out_pairs = PROCESSED_DIR / "warm_chat_pairs.jsonl"
    with open(out_pairs, "w", encoding="utf-8") as f:
        for p in contextual_pairs:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    # Held-out 10% validation split for warm-chat
    import random
    random.seed(42)
    val_count = int(len(cleaned_dialogues) * 0.10)
    indices = list(range(len(cleaned_dialogues)))
    random.shuffle(indices)
    val_indices = set(indices[:val_count])

    val_dialogues = [cleaned_dialogues[i] for i in val_indices]
    out_val = VALIDATION_DIR / "warm_chat_val.jsonl"
    with open(out_val, "w", encoding="utf-8") as f:
        for d in val_dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    # Write filtering report
    filter_report = {
        "dataset": "minas2025/warm-chat-12k",
        "total_raw": total_records,
        "clean_retained": len(cleaned_dialogues),
        "retention_rate_pct": round((len(cleaned_dialogues) / total_records) * 100, 2),
        "total_pairs_extracted": len(contextual_pairs),
        "validation_held_out": len(val_dialogues),
        "removals": {
            "toxic_content": removed_toxic,
            "exact_duplicates": removed_duplicates,
            "insufficient_length": removed_too_short,
            "total_filtered": removed_toxic + removed_duplicates + removed_too_short
        },
        "modifications": {
            "dangling_turns_trimmed": dangling_trimmed,
            "pii_instances_sanitized": pii_redacted
        },
        "sample_filtered_records": filtering_reasons[:20]
    }
    with open(REPORTS_DIR / "filtering_log.json", "w", encoding="utf-8") as f:
        json.dump(filter_report, f, indent=2)

    print(f"\n================ PREPARATION SUMMARY ================")
    print(f"Total raw records: {total_records:,}")
    print(f"Clean dialogues preserved: {len(cleaned_dialogues):,} ({filter_report['retention_rate_pct']}%)")
    print(f"Removed - Toxic: {removed_toxic}, Duplicates: {removed_duplicates}, Insufficient length: {removed_too_short}")
    print(f"Dangling turns trimmed: {dangling_trimmed}, PII redacted: {pii_redacted}")
    print(f"Contextual pairs extracted: {len(contextual_pairs):,}")
    print(f"Validation dialogues held-out: {len(val_dialogues):,}")
    print(f"Saved cleaned dialogues to: {out_dialogues}")
    print(f"Saved contextual pairs to: {out_pairs}")
    print(f"Saved validation split to: {out_val}")

if __name__ == "__main__":
    prepare()
