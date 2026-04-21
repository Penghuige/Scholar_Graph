from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable


TOKEN_PATTERN = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def cosine_from_tokens(seed_tokens: list[str], candidate_tokens: list[str]) -> float:
    seed_counts = Counter(seed_tokens)
    candidate_counts = Counter(candidate_tokens)
    shared = set(seed_counts) & set(candidate_counts)
    numerator = sum(seed_counts[token] * candidate_counts[token] for token in shared)
    seed_norm = math.sqrt(sum(value * value for value in seed_counts.values()))
    candidate_norm = math.sqrt(sum(value * value for value in candidate_counts.values()))
    if seed_norm == 0 or candidate_norm == 0:
        return 0.0
    return numerator / (seed_norm * candidate_norm)


class SemanticScorer:
    def __init__(self, model_name: str, enabled: bool = True) -> None:
        self.model_name = model_name
        self.enabled = enabled
        self._model = None
        self._load_attempted = False
        self._score_cache: dict[tuple[str, str], float] = {}

    def _load_model(self) -> None:
        if self._load_attempted:
            return
        self._load_attempted = True
        if not self.enabled:
            self._model = None
            return
        print(f"[semantic] Loading model {self.model_name}...")
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            print(f"[semantic] Model ready.")
        except Exception:
            self._model = None
            print(f"[semantic] Model unavailable, using TF cosine fallback.")

    def score(self, seed_text: str, candidate_text: str) -> float:
        cache_key = (seed_text or "", candidate_text or "")
        cached = self._score_cache.get(cache_key)
        if cached is not None:
            return cached

        self._load_model()
        if self._model is not None:
            seed_embedding, candidate_embedding = self._model.encode(
                [seed_text or "", candidate_text or ""],
                normalize_embeddings=True,
            )
            value = float(seed_embedding @ candidate_embedding)
            score = max(0.0, min(1.0, (value + 1.0) / 2.0))
            self._score_cache[cache_key] = score
            return score

        score = max(0.0, min(1.0, cosine_from_tokens(tokenize(seed_text), tokenize(candidate_text))))
        self._score_cache[cache_key] = score
        return score

    def score_batch(self, seed_text: str, candidate_texts: Iterable[str]) -> list[float]:
        texts = list(candidate_texts)
        if not texts:
            return []
        self._load_model()
        if self._model is not None:
            embeddings = self._model.encode([seed_text or "", *texts], normalize_embeddings=True)
            seed_embedding = embeddings[0]
            scores = []
            for candidate_embedding in embeddings[1:]:
                value = float(seed_embedding @ candidate_embedding)
                scores.append(max(0.0, min(1.0, (value + 1.0) / 2.0)))
            return scores
        return [self.score(seed_text, text) for text in texts]
