"""
clean_dataset.py
Cleans raw conversation dialogues:
- Normalizes Unicode whitespace and control characters.
- Ensures alternating role flow (starts with 'user', ends with 'assistant').
- Filters out empty messages or malformed turns.
- Exports cleaned conversations to data/processed/conversations_cleaned.jsonl.
"""

import os
import sys
import json
import re
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = WORKSPACE_ROOT / "data" / "raw"
PROCESSED_DIR = WORKSPACE_ROOT / "data" / "processed"

def normalize_text(text: str) -> str:
    if not text:
        return ""
    # Strip zero-width and invisible unicode characters
    text = re.sub(r"[\u200b\u200c\u200d\ufeff\u202a-\u202e]", "", text)
    # Normalize multiple whitespace to single space
    text = re.sub(r"[ \t]+", " ", text)
    # Strip leading and trailing whitespace
    return text.strip()

def clean():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_files = [RAW_DIR / "train_raw.jsonl", RAW_DIR / "val_raw.jsonl"]
    
    total_raw = 0
    kept = 0
    trimmed_turns = 0
    cleaned_records = []
    
    for rf in raw_files:
        if not rf.exists():
            print(f"[Error] {rf} not found.")
            sys.exit(1)
            
        with open(rf, "r", encoding="utf-8") as f:
            for line in f:
                total_raw += 1
                record = json.loads(line)
                messages = record.get("messages", [])
                
                cleaned_msgs = []
                for m in messages:
                    role = m.get("role")
                    content = normalize_text(m.get("content", ""))
                    if role in ("user", "assistant") and content:
                        cleaned_msgs.append({"role": role, "content": content})
                        
                # Ensure conversation starts with 'user'
                while cleaned_msgs and cleaned_msgs[0]["role"] != "user":
                    cleaned_msgs.pop(0)
                    trimmed_turns += 1
                    
                # Ensure conversation ends with 'assistant'
                while cleaned_msgs and cleaned_msgs[-1]["role"] != "assistant":
                    cleaned_msgs.pop()
                    trimmed_turns += 1
                    
                # Must have at least one user-assistant pair
                if len(cleaned_msgs) >= 2:
                    cleaned_records.append({"messages": cleaned_msgs})
                    kept += 1
                    
    out_file = PROCESSED_DIR / "conversations_cleaned.jsonl"
    with open(out_file, "w", encoding="utf-8") as f:
        for rec in cleaned_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            
    print(f"\n================ CLEANING SUMMARY ================")
    print(f"Total raw dialogues processed: {total_raw:,}")
    print(f"Cleaned dialogues retained: {kept:,} ({kept/total_raw*100:.2f}%)")
    print(f"Dangling turns trimmed: {trimmed_turns}")
    print(f"Saved to: {out_file}")

if __name__ == "__main__":
    clean()
