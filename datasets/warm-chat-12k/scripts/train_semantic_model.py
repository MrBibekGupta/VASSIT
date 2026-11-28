"""
train_semantic_model.py
Trains a lightweight, fast semantic conversational ranker for Warm Chat 12K.
Runs on CPU without PyTorch requirements, indexing all 16,243 conversational pairs.
"""

import os
import sys
import json
import time
from pathlib import Path
import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from model import WarmChatSemanticModel

PAIRS_FILE = WORKSPACE_ROOT / "processed" / "warm_chat_pairs.jsonl"
MODELS_DIR = WORKSPACE_ROOT / "models"
FINAL_DIR = MODELS_DIR / "final"
TOKENIZER_DIR = MODELS_DIR / "tokenizer"
REPORTS_DIR = WORKSPACE_ROOT / "reports"

def train():
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    TOKENIZER_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if not PAIRS_FILE.exists():
        print(f"[Error] Pairs file not found: {PAIRS_FILE}. Run prepare_dataset.py first.")
        sys.exit(1)

    print(f"[Train] Loading pairs from {PAIRS_FILE.name}...")
    with open(PAIRS_FILE, "r", encoding="utf-8") as f:
        pairs = [json.loads(line) for line in f]

    model = WarmChatSemanticModel()
    t0 = time.time()
    model.fit(pairs)
    train_duration = time.time() - t0

    out_model_path = FINAL_DIR / "warm_chat_model.joblib"
    print(f"[Export] Saving serialized model artifact to {out_model_path.name}...")
    joblib.dump(model, out_model_path)

    # Export vocab
    vocab_file = TOKENIZER_DIR / "vocab.json"
    vocab_data = {str(k): int(v) for k, v in model.vectorizer.vocabulary_.items()}
    with open(vocab_file, "w", encoding="utf-8") as f:
        json.dump(vocab_data, f, ensure_ascii=False)

    print(f"[Export] Saved vocabulary ({len(vocab_data):,} tokens) to {vocab_file.name}")
    print(f"[Train Complete] Trained and exported in {train_duration:.2f}s!")

if __name__ == "__main__":
    train()
