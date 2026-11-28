"""
model.py
Defines the WarmChatSemanticModel class for training, serializing, and inference.
"""

import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class WarmChatSemanticModel:
    def __init__(self, ngram_range=(1, 3), max_features=40000, sublinear_tf=True):
        self.vectorizer = TfidfVectorizer(
            ngram_range=ngram_range,
            max_features=max_features,
            sublinear_tf=sublinear_tf,
            min_df=2,
            strip_accents="unicode",
            lowercase=True
        )
        self.contexts = []
        self.responses = []
        self.dialogue_ids = []
        self.sources = []
        self.tfidf_matrix = None
        self.is_fitted = False

    def fit(self, pairs):
        print(f"[Model] Indexing {len(pairs):,} Warm Chat 12K prompt-response pairs...")
        self.contexts = [" ".join(p["context"][-3:]) for p in pairs]
        self.responses = [p["response"] for p in pairs]
        self.dialogue_ids = [p["dialogue_id"] for p in pairs]
        self.sources = [p.get("source_teacher", "unknown") for p in pairs]

        t0 = time.perf_counter()
        self.tfidf_matrix = self.vectorizer.fit_transform(self.contexts)
        dur = (time.perf_counter() - t0) * 1000
        self.is_fitted = True
        print(f"[Model] Fitted TF-IDF matrix: shape={self.tfidf_matrix.shape} in {dur:.2f}ms")

    def predict(self, query: str, top_k: int = 3):
        if not self.is_fitted:
            raise RuntimeError("Model is not fitted yet.")
        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.tfidf_matrix).flatten()
        top_idx = np.argsort(sims)[::-1][:top_k]

        results = []
        for idx in top_idx:
            results.append({
                "response": self.responses[idx],
                "score": float(sims[idx]),
                "matched_context": self.contexts[idx],
                "dialogue_id": self.dialogue_ids[idx],
                "source": self.sources[idx]
            })
        return results
