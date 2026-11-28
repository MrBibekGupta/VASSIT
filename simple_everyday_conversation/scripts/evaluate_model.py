"""
scripts/evaluate_model.py
Evaluates the trained Simple Everyday Conversations model against the held-out test split
and curated evaluation questions. Computes Top-K accuracy, MRR, latency benchmarks,
and outputs a detailed evaluation report.
"""

from pathlib import Path
import sys

# Import evaluation logic
eval_script = Path(__file__).resolve().parent.parent / "evaluation" / "evaluate_model.py"
if eval_script.exists():
    import importlib.util
    spec = importlib.util.spec_from_file_location("eval_mod", eval_script)
    eval_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eval_mod)
    if __name__ == "__main__":
        eval_mod.evaluate()
