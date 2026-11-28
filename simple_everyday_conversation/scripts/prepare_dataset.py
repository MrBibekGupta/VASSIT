"""
prepare_dataset.py
Prepares the deduplicated conversational dataset for training and evaluation:
- Generates enriched multi-turn conversations with turn metadata.
- Generates contextual pairwise training records (context history -> assistant response).
- Saves prepared files to data/processed/
"""

import os
import sys
import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = WORKSPACE_ROOT / "data" / "processed"

def prepare():
    in_file = PROCESSED_DIR / "conversations_deduplicated.jsonl"
    out_dialogues = PROCESSED_DIR / "conversations_prepared.jsonl"
    out_pairs = PROCESSED_DIR / "conversation_pairs_prepared.jsonl"
    
    if not in_file.exists():
        print(f"[Error] {in_file} not found. Run deduplicate_dataset.py first.")
        sys.exit(1)
        
    dialogues = []
    pairs = []
    
    with open(in_file, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f):
            rec = json.loads(line)
            messages = rec.get("messages", [])
            
            num_turns = len(messages)
            user_words = sum(len(m["content"].split()) for m in messages if m["role"] == "user")
            assistant_words = sum(len(m["content"].split()) for m in messages if m["role"] == "assistant")
            
            diag_obj = {
                "id": f"conv_everyday_{idx+1:05d}",
                "num_turns": num_turns,
                "user_words": user_words,
                "assistant_words": assistant_words,
                "messages": messages
            }
            dialogues.append(diag_obj)
            
            # Contextual pairs (history -> next assistant response)
            history = []
            for m in messages:
                if m["role"] == "user":
                    history.append(m["content"])
                elif m["role"] == "assistant":
                    if history:
                        pairs.append({
                            "dialogue_id": diag_obj["id"],
                            "context": list(history),
                            "prompt": history[-1],
                            "response": m["content"]
                        })
                        history.append(m["content"])
                        
    with open(out_dialogues, "w", encoding="utf-8") as f:
        for d in dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
            
    with open(out_pairs, "w", encoding="utf-8") as f:
        for p in pairs:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
            
    print(f"\n================ PREPARATION SUMMARY ================")
    print(f"Total structured dialogues: {len(dialogues):,}")
    print(f"Total contextual pairs extracted: {len(pairs):,}")
    print(f"Average pairs per dialogue: {len(pairs)/len(dialogues):.2f}")
    print(f"Saved dialogues to: {out_dialogues}")
    print(f"Saved pairs to: {out_pairs}")

if __name__ == "__main__":
    prepare()
