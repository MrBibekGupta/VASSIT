"""
deduplicate_dataset.py
Performs exact and near-duplicate detection across conversational dialogues:
- Calculates SHA-256 fingerprint for full dialogues.
- Detects redundant identical (prompt, response) pairs.
- Exports deduplicated dialogues to data/processed/conversations_deduplicated.jsonl.
"""

import os
import sys
import json
import hashlib
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = WORKSPACE_ROOT / "data" / "processed"

def hash_dialogue(messages) -> str:
    serialized = "||".join(f"{m['role']}:{m['content'].strip().lower()}" for m in messages)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

def deduplicate():
    in_file = PROCESSED_DIR / "conversations_cleaned.jsonl"
    out_file = PROCESSED_DIR / "conversations_deduplicated.jsonl"
    
    if not in_file.exists():
        print(f"[Error] {in_file} not found. Run clean_dataset.py first.")
        sys.exit(1)
        
    seen_hashes = set()
    seen_opening_pairs = set()
    
    total = 0
    kept = 0
    exact_dups = 0
    duplicate_openings = 0
    
    deduped_records = []
    
    with open(in_file, "r", encoding="utf-8") as f:
        for line in f:
            total += 1
            rec = json.loads(line)
            messages = rec.get("messages", [])
            
            # Exact full dialogue hash
            d_hash = hash_dialogue(messages)
            if d_hash in seen_hashes:
                exact_dups += 1
                continue
            seen_hashes.add(d_hash)
            
            # Check opening (user turn 0 -> assistant turn 0)
            if len(messages) >= 2:
                u0 = messages[0]["content"].strip().lower()
                a0 = messages[1]["content"].strip().lower()
                pair_hash = hashlib.sha256(f"{u0}--->{a0}".encode("utf-8")).hexdigest()
                
                # If opening prompt & answer are identical and single-turn, flag as duplicate
                if len(messages) == 2 and pair_hash in seen_opening_pairs:
                    duplicate_openings += 1
                    continue
                seen_opening_pairs.add(pair_hash)
                
            deduped_records.append(rec)
            kept += 1
            
    with open(out_file, "w", encoding="utf-8") as f:
        for rec in deduped_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            
    print(f"\n================ DEDUPLICATION SUMMARY ================")
    print(f"Total dialogues inspected: {total:,}")
    print(f"Exact dialogue duplicates removed: {exact_dups}")
    print(f"Redundant opening duplicates removed: {duplicate_openings}")
    print(f"Unique dialogues preserved: {kept:,} ({kept/total*100:.2f}%)")
    print(f"Saved to: {out_file}")

if __name__ == "__main__":
    deduplicate()
