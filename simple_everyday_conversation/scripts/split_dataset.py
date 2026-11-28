"""
split_dataset.py
Splits prepared conversational dialogues and pairs into train (80%), validation (10%), and test (10%) splits
using a deterministic random seed to ensure exact reproducibility.
"""

import os
import sys
import json
import random
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = WORKSPACE_ROOT / "data" / "processed"
TRAIN_DIR = WORKSPACE_ROOT / "data" / "train"
VAL_DIR = WORKSPACE_ROOT / "data" / "validation"
TEST_DIR = WORKSPACE_ROOT / "data" / "test"

RANDOM_SEED = 42
TRAIN_RATIO = 0.80
VAL_RATIO = 0.10
TEST_RATIO = 0.10

def split():
    TRAIN_DIR.mkdir(parents=True, exist_ok=True)
    VAL_DIR.mkdir(parents=True, exist_ok=True)
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    
    in_dialogues = PROCESSED_DIR / "conversations_prepared.jsonl"
    in_pairs = PROCESSED_DIR / "conversation_pairs_prepared.jsonl"
    
    if not in_dialogues.exists():
        print(f"[Error] {in_dialogues} not found. Run prepare_dataset.py first.")
        sys.exit(1)
        
    with open(in_dialogues, "r", encoding="utf-8") as f:
        dialogues = [json.loads(line) for line in f]
        
    random.seed(RANDOM_SEED)
    indices = list(range(len(dialogues)))
    random.shuffle(indices)
    
    n_total = len(dialogues)
    n_train = int(n_total * TRAIN_RATIO)
    n_val = int(n_total * VAL_RATIO)
    
    train_idx = set(indices[:n_train])
    val_idx = set(indices[n_train:n_train + n_val])
    test_idx = set(indices[n_train + n_val:])
    
    train_dialogues = [dialogues[i] for i in train_idx]
    val_dialogues = [dialogues[i] for i in val_idx]
    test_dialogues = [dialogues[i] for i in test_idx]
    
    train_ids = {d["id"] for d in train_dialogues}
    val_ids = {d["id"] for d in val_dialogues}
    test_ids = {d["id"] for d in test_dialogues}
    
    # Save dialogues
    with open(TRAIN_DIR / "train.jsonl", "w", encoding="utf-8") as f:
        for d in train_dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
            
    with open(VAL_DIR / "validation.jsonl", "w", encoding="utf-8") as f:
        for d in val_dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
            
    with open(TEST_DIR / "test.jsonl", "w", encoding="utf-8") as f:
        for d in test_dialogues:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
            
    # Save pairs partitioned by dialogue ID
    train_pairs, val_pairs, test_pairs = [], [], []
    if in_pairs.exists():
        with open(in_pairs, "r", encoding="utf-8") as f:
            for line in f:
                p = json.loads(line)
                d_id = p.get("dialogue_id")
                if d_id in train_ids:
                    train_pairs.append(p)
                elif d_id in val_ids:
                    val_pairs.append(p)
                elif d_id in test_ids:
                    test_pairs.append(p)
                    
        with open(TRAIN_DIR / "train_pairs.jsonl", "w", encoding="utf-8") as f:
            for p in train_pairs:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        with open(VAL_DIR / "val_pairs.jsonl", "w", encoding="utf-8") as f:
            for p in val_pairs:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        with open(TEST_DIR / "test_pairs.jsonl", "w", encoding="utf-8") as f:
            for p in test_pairs:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
                
    print(f"\n================ DATASET SPLIT SUMMARY ================")
    print(f"Total dialogues: {n_total:,}")
    print(f"Train dialogues: {len(train_dialogues):,} ({len(train_dialogues)/n_total*100:.1f}%) | Pairs: {len(train_pairs):,}")
    print(f"Validation dialogues: {len(val_dialogues):,} ({len(val_dialogues)/n_total*100:.1f}%) | Pairs: {len(val_pairs):,}")
    print(f"Test dialogues: {len(test_dialogues):,} ({len(test_dialogues)/n_total*100:.1f}%) | Pairs: {len(test_pairs):,}")
    print(f"Splits saved to:\n  {TRAIN_DIR}\n  {VAL_DIR}\n  {TEST_DIR}")

if __name__ == "__main__":
    split()
