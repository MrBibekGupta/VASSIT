"""
evaluate_model.py
Evaluates the Warm Chat 12K semantic model on curated benchmark questions
and the held-out validation split. Measures confidence, latency, and tone differences.
"""

import os
import sys
import json
import time
from pathlib import Path
import joblib
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
WARM_CHAT_DIR = SCRIPT_DIR.parent
VA_ASSIST_ROOT = WARM_CHAT_DIR.parent.parent

if str(WARM_CHAT_DIR) not in sys.path:
    sys.path.insert(0, str(WARM_CHAT_DIR))

from model import WarmChatSemanticModel

MODEL_PATH = WARM_CHAT_DIR / "models" / "final" / "warm_chat_model.joblib"
QUESTIONS_PATH = VA_ASSIST_ROOT / "simple_everyday_conversation" / "evaluation" / "test_questions.json"
VAL_PATH = WARM_CHAT_DIR / "validation" / "warm_chat_val.jsonl"
REPORTS_DIR = WARM_CHAT_DIR / "reports"

def evaluate():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not MODEL_PATH.exists():
        print(f"[Error] Model not found at {MODEL_PATH}")
        sys.exit(1)

    print(f"[Eval] Loading model from {MODEL_PATH.name}...")
    model = joblib.load(MODEL_PATH)

    # 1. Evaluate on test_questions.json
    print(f"[Eval] Evaluating on curated benchmark questions ({QUESTIONS_PATH.name})...")
    with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    curated_results = []
    latencies = []
    confidences = []

    for q in questions:
        prompt = q["prompt"]
        t0 = time.perf_counter()
        preds = model.predict(prompt, top_k=1)
        lat = (time.perf_counter() - t0) * 1000
        latencies.append(lat)

        top = preds[0] if preds else {}
        conf = top.get("score", 0.0)
        confidences.append(conf)

        resp = top.get("response", "")
        curated_results.append({
            "id": q["id"],
            "category": q["category"],
            "prompt": prompt,
            "response": resp,
            "confidence": round(conf, 4),
            "latency_ms": round(lat, 2),
            "word_count": len(resp.split()),
            "source_teacher": top.get("source", "unknown")
        })

    # 2. Evaluate sample of held-out validation split
    val_latencies = []
    val_confidences = []
    if VAL_PATH.exists():
        with open(VAL_PATH, "r", encoding="utf-8") as f:
            val_dialogues = [json.loads(line) for line in f]

        for d in val_dialogues[:100]:
            if d.get("messages") and d["messages"][0]["role"] == "user":
                p = d["messages"][0]["content"]
                t0 = time.perf_counter()
                preds = model.predict(p, top_k=1)
                val_latencies.append((time.perf_counter() - t0) * 1000)
                if preds:
                    val_confidences.append(preds[0]["score"])

    mean_conf = float(np.mean(confidences))
    mean_lat = float(np.mean(latencies))
    p95_lat = float(np.percentile(latencies, 95))
    avg_words = float(np.mean([r["word_count"] for r in curated_results]))

    summary = {
        "model": "WarmChatSemanticModel (TF-IDF + Cosine Contextual Ranker)",
        "dataset": "minas2025/warm-chat-12k",
        "vocabulary_size": len(model.vectorizer.vocabulary_),
        "indexed_responses": len(model.responses),
        "mean_confidence": round(mean_conf, 4),
        "mean_latency_ms": round(mean_lat, 2),
        "p95_latency_ms": round(p95_lat, 2),
        "avg_response_word_count": round(avg_words, 1),
        "val_mean_confidence": round(float(np.mean(val_confidences)), 4) if val_confidences else 0.0,
        "val_mean_latency_ms": round(float(np.mean(val_latencies)), 2) if val_latencies else 0.0,
        "sample_evaluations": curated_results
    }

    out_json = REPORTS_DIR / "evaluation_results.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # Markdown Report
    report_md = f"""# Warm Chat 12K — Model Evaluation & Qualitative Report

* **Model:** WarmChatSemanticModel (`warm_chat_model.joblib`)
* **Vocabulary Size:** {len(model.vectorizer.vocabulary_):,} tokens
* **Indexed Dialogues:** {len(model.responses):,} contextual responses
* **Mean Confidence on Curated Benchmark:** `{mean_conf:.4f}`
* **Average Latency:** `{mean_lat:.2f} ms` (P95: `{p95_lat:.2f} ms`)
* **Average Response Length:** `{avg_words:.1f} words` (Characteristic of Warm Chat's expressive, empathetic tone)

---

## Qualitative Benchmark Examples

"""
    for item in curated_results[:6]:
        report_md += f"""### [{item['category']}] {item['prompt']}
* **Confidence:** `{item['confidence']:.4f}` | **Latency:** `{item['latency_ms']:.1f}ms` | **Teacher:** `{item['source_teacher']}`
* **Response:**
> "{item['response']}"

"""

    out_md = REPORTS_DIR / "evaluation_report.md"
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(report_md)

    print(f"\n================ EVALUATION SUMMARY ================")
    print(f"Mean Confidence: {mean_conf:.4f}")
    print(f"Mean Latency: {mean_lat:.2f} ms (P95: {p95_lat:.2f} ms)")
    print(f"Average Response Words: {avg_words:.1f} words")
    print(f"Results saved to: {out_json}")
    print(f"Report saved to: {out_md}")

if __name__ == "__main__":
    evaluate()
