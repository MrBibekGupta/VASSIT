"""
model.py
Defines the EverydayConversationalModel class for training, serializing, and inference.
"""

import time
import logging
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

class EverydayConversationalModel:
    def __init__(self, config=None):
        self.config = config or {}
        ngram_range = tuple(self.config.get("model", {}).get("ngram_range", [1, 3]))
        max_features = self.config.get("model", {}).get("max_features", 50000)
        sublinear_tf = self.config.get("model", {}).get("sublinear_tf", True)
        min_df = self.config.get("model", {}).get("min_df", 2)
        
        self.vectorizer = TfidfVectorizer(
            ngram_range=ngram_range,
            max_features=max_features,
            sublinear_tf=sublinear_tf,
            min_df=min_df,
            strip_accents="unicode",
            lowercase=True
        )
        self.contexts = []
        self.responses = []
        self.dialogue_ids = []
        self.tfidf_matrix = None
        self.is_fitted = False

    def fit(self, train_pairs):
        logger.info(f"Fitting vectorizer on {len(train_pairs):,} training pairs...")
        self.contexts = [" ".join(p["context"][-3:]) for p in train_pairs]
        self.responses = [p["response"] for p in train_pairs]
        self.dialogue_ids = [p.get("dialogue_id", "") for p in train_pairs]
        
        start_t = time.perf_counter()
        self.tfidf_matrix = self.vectorizer.fit_transform(self.contexts)
        duration = (time.perf_counter() - start_t) * 1000
        self.is_fitted = True
        logger.info(f"Vectorizer fitted: shape={self.tfidf_matrix.shape}, duration={duration:.2f}ms")

    def predict(self, query: str, top_k: int = 3):
        if not self.is_fitted:
            raise RuntimeError("Model is not fitted yet.")
        q_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.tfidf_matrix).flatten()
        top_indices = np.argsort(sims)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            results.append({
                "response": self.responses[idx],
                "score": float(sims[idx]),
                "matched_context": self.contexts[idx],
                "dialogue_id": self.dialogue_ids[idx]
            })
        return results
