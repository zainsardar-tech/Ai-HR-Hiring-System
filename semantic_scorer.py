from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class EmbeddingSemanticScorer:
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    def __post_init__(self) -> None:
        self._model = None
        self._model_load_failed = False

    def _load_model(self) -> None:
        if self._model is not None or self._model_load_failed:
            return

        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        except Exception:
            self._model_load_failed = True

    def score(self, job_text: str, cv_text: str, target_skills: list[str]) -> float:
        self._load_model()

        if self._model is None:
            return self._fallback_score(job_text, cv_text, target_skills)

        job_doc = f"{job_text}\nRequired skills: {', '.join(target_skills)}"
        vectors = self._model.encode([job_doc, cv_text], normalize_embeddings=True)
        job_vec = np.array(vectors[0], dtype=np.float32)
        cv_vec = np.array(vectors[1], dtype=np.float32)

        cosine = float(np.dot(job_vec, cv_vec))
        cosine = max(-1.0, min(1.0, cosine))
        normalized_similarity = (cosine + 1.0) / 2.0
        skill_boost = self._skill_coverage(cv_text.lower(), target_skills)

        score = (normalized_similarity * 85.0) + (skill_boost * 15.0)
        return max(0.0, min(100.0, score))

    def _fallback_score(self, job_text: str, cv_text: str, target_skills: list[str]) -> float:
        cv_lower = cv_text.lower()
        job_lower = job_text.lower()

        tokens_job = {tok for tok in job_lower.split() if len(tok) > 2}
        tokens_cv = {tok for tok in cv_lower.split() if len(tok) > 2}
        overlap = len(tokens_job & tokens_cv)
        lexical_similarity = overlap / max(1, len(tokens_job))

        skill_similarity = self._skill_coverage(cv_lower, target_skills)
        score = (lexical_similarity * 70.0) + (skill_similarity * 30.0)
        return max(0.0, min(100.0, score))

    def _skill_coverage(self, cv_lower: str, target_skills: list[str]) -> float:
        if not target_skills:
            return 0.0
        hits = sum(1 for s in target_skills if s.lower() in cv_lower)
        return hits / len(target_skills)
