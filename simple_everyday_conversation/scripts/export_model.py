"""
export_model.py
Exports the finalized conversational model artifacts and creates self-contained runtime wrappers
and metadata specifications for deployment.
"""

import os
import sys
import json
import hashlib
import time
from pathlib import Path
import joblib

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

import model
FINAL_DIR = WORKSPACE_ROOT / "models" / "final"
MODEL_PATH = FINAL_DIR / "everyday_conversational_model.joblib"
METADATA_PATH = FINAL_DIR / "model_metadata.json"
RUNTIME_SCRIPT = FINAL_DIR / "runtime_infer.py"

def export():
    if not MODEL_PATH.exists():
        print(f"[Error] Model artifact not found at {MODEL_PATH}")
        sys.exit(1)
        
    print(f"[Export] Inspecting model artifact {MODEL_PATH.name}...")
    model = joblib.load(MODEL_PATH)
    
    file_bytes = MODEL_PATH.read_bytes()
    sha256_hash = hashlib.sha256(file_bytes).hexdigest()
    file_size_mb = len(file_bytes) / (1024 * 1024)
    
    metadata = {
        "model_name": "VA-Assist-Everyday-Conversations",
        "version": "1.0.0",
        "architecture": "Hybrid Semantic-Lexical Contextual Ranker",
        "dataset_source": "AIMadeSimpleResearch/simple-everyday-conversations",
        "file_size_mb": round(file_size_mb, 2),
        "sha256": sha256_hash,
        "vocabulary_size": len(model.vectorizer.vocabulary_),
        "indexed_responses": len(model.responses),
        "export_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "input_format": "text_query_or_conversation_history",
        "output_format": "candidate_responses_with_confidence"
    }
    
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
        
    # Create lightweight standalone runtime inference script
    runtime_code = '''"""
Standalone runtime inference module for VA Assist Everyday Conversations.
Zero training dependencies; uses pure joblib and scikit-learn/numpy.
"""

from pathlib import Path
import joblib
from sklearn.metrics.pairwise import cosine_similarity

_MODEL_PATH = Path(__file__).resolve().parent / "everyday_conversational_model.joblib"
_LOADED_MODEL = None

def get_model():
    global _LOADED_MODEL
    if _LOADED_MODEL is None:
        if not _MODEL_PATH.exists():
            raise FileNotFoundError(f"Model not found at {_MODEL_PATH}")
        _LOADED_MODEL = joblib.load(_MODEL_PATH)
    return _LOADED_MODEL

def generate_response(query: str, min_confidence: float = 0.45):
    """
    Returns (response_text, confidence_score) or (None, score) if below min_confidence.
    """
    model = get_model()
    preds = model.predict(query, top_k=1)
    if preds and preds[0]["score"] >= min_confidence:
        return preds[0]["response"], preds[0]["score"]
    return None, preds[0]["score"] if preds else 0.0
'''
    with open(RUNTIME_SCRIPT, "w", encoding="utf-8") as f:
        f.write(runtime_code)
        
    print(f"\n================ EXPORT SUMMARY ================")
    print(f"Model Size: {file_size_mb:.2f} MB")
    print(f"SHA-256: {sha256_hash}")
    print(f"Vocabulary: {len(model.vectorizer.vocabulary_):,} tokens")
    print(f"Indexed Responses: {len(model.responses):,}")
    print(f"Metadata exported: {METADATA_PATH}")
    print(f"Runtime module exported: {RUNTIME_SCRIPT}")

if __name__ == "__main__":
    export()
