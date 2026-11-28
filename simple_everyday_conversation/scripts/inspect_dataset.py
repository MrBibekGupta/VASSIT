"""
inspect_dataset.py
Inspects the cloned Simple Everyday Conversations dataset.
Extracts schema, turn statistics, role distributions, and saves standard raw JSONL files.
"""

import os
import sys
import json
from pathlib import Path
import pandas as pd

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = WORKSPACE_ROOT / "dataset" / "simple-everyday-conversations" / "data"
RAW_OUT_DIR = WORKSPACE_ROOT / "data" / "raw"

def inspect():
    RAW_OUT_DIR.mkdir(parents=True, exist_ok=True)
    train_parquet = DATASET_DIR / "train-00000-of-00001.parquet"
    val_parquet = DATASET_DIR / "validation-00000-of-00001.parquet"

    if not train_parquet.exists() or not val_parquet.exists():
        print(f"[Error] Parquet files not found in {DATASET_DIR}")
        sys.exit(1)

    print(f"[Inspection] Loading train split: {train_parquet}...")
    df_train = pd.read_parquet(train_parquet)
    print(f"[Inspection] Loading validation split: {val_parquet}...")
    df_val = pd.read_parquet(val_parquet)

    print(f"\n================ DATASET OVERVIEW ================")
    print(f"Train conversations: {len(df_train):,}")
    print(f"Validation conversations: {len(df_val):,}")
    print(f"Total conversations: {len(df_train) + len(df_val):,}")

    def analyze_split(df, name):
        total_turns = []
        user_turns = []
        assistant_turns = []
        roles_set = set()
        total_words = 0

        for msgs in df["messages"]:
            total_turns.append(len(msgs))
            u_count = sum(1 for m in msgs if m.get("role") == "user")
            a_count = sum(1 for m in msgs if m.get("role") == "assistant")
            user_turns.append(u_count)
            assistant_turns.append(a_count)
            for m in msgs:
                roles_set.add(m.get("role"))
                total_words += len(m.get("content", "").split())

        avg_turns = sum(total_turns) / len(total_turns) if total_turns else 0
        avg_u_turns = sum(user_turns) / len(user_turns) if user_turns else 0
        avg_words = total_words / sum(total_turns) if total_turns else 0

        print(f"\n--- Split: {name} ---")
        print(f"Total turns: {sum(total_turns):,}")
        print(f"Roles observed: {sorted(list(roles_set))}")
        print(f"Average turns per dialogue: {avg_turns:.2f} (User: {avg_u_turns:.2f})")
        print(f"Min turns: {min(total_turns)}, Max turns: {max(total_turns)}")
        print(f"Average words per turn: {avg_words:.2f}")

    analyze_split(df_train, "Train")
    analyze_split(df_val, "Validation")

    # Export to data/raw/ as JSONL for standard downstream processing
    train_raw_jsonl = RAW_OUT_DIR / "train_raw.jsonl"
    val_raw_jsonl = RAW_OUT_DIR / "val_raw.jsonl"

    print(f"\n[Inspection] Exporting raw JSONL to {RAW_OUT_DIR}...")
    with open(train_raw_jsonl, "w", encoding="utf-8") as f:
        for msgs in df_train["messages"]:
            # Convert numpy ndarray / list of dicts to standard list of dicts
            msg_list = [dict(m) for m in msgs]
            f.write(json.dumps({"messages": msg_list}, ensure_ascii=False) + "\n")
    print(f"Exported {len(df_train):,} train records to {train_raw_jsonl.name}")

    with open(val_raw_jsonl, "w", encoding="utf-8") as f:
        for msgs in df_val["messages"]:
            msg_list = [dict(m) for m in msgs]
            f.write(json.dumps({"messages": msg_list}, ensure_ascii=False) + "\n")
    print(f"Exported {len(df_val):,} validation records to {val_raw_jsonl.name}")

    print("\n[Inspection] Sample 3-turn Conversation from Train:")
    for m in df_train.iloc[0]["messages"][:4]:
        role = m.get("role", "unknown").upper()
        content = m.get("content", "")
        print(f"  [{role}]: {content}")

    print("\n[Inspection] Dataset inspection complete successfully.")

if __name__ == "__main__":
    inspect()
