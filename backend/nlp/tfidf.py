"""
tfidf.py
Implémentation TF-IDF from scratch :
  - TF  : fréquence du terme dans le document
  - IDF : log( (N+1) / (df+1) ) + 1  (smooth IDF)
  - Vecteur sparse représenté par dict
  - Similarité cosinus entre vecteurs
"""

import math
from collections import Counter
from nlp.tokenizer import tokenize, make_ngrams


class TFIDFVectorizer:
    def __init__(self):
        self.vocabulary: dict   = {}   # terme → index
        self.idf_values: list   = []   # idf par index
        self.n_docs:     int    = 0
        self.fitted:     bool   = False

    # ── Construire vocabulaire et IDF à partir du corpus ──────────────────
    def fit(self, documents: list[str]):
        """
        documents : liste de textes bruts
        """
        self.n_docs = len(documents)

        # 1. Tokeniser chaque document
        tokenized = []
        for doc in documents:
            r = tokenize(doc)
            toks = make_ngrams(r["tokens"], 2)
            tokenized.append(toks)

        # 2. Construire le vocabulaire global
        all_terms = sorted({t for toks in tokenized for t in toks})
        self.vocabulary = {term: i for i, term in enumerate(all_terms)}

        # 3. Calculer df (document frequency) pour chaque terme
        df = Counter()
        for toks in tokenized:
            for term in set(toks):
                df[term] += 1

        # 4. IDF smooth : log((N+1)/(df+1)) + 1
        self.idf_values = [
            math.log((self.n_docs + 1) / (df.get(term, 0) + 1)) + 1
            for term in all_terms
        ]

        self.fitted = True
        return self

    # ── Vecteur TF-IDF d'un texte ──────────────────────────────────────────
    def transform(self, text: str) -> list[float]:
        if not self.fitted:
            raise RuntimeError("Appelle fit() avant transform()")

        r    = tokenize(text)
        toks = make_ngrams(r["tokens"], 2)

        # TF = count(t) / len(doc)
        tf_counts = Counter(toks)
        n_toks    = len(toks) or 1

        vector = [0.0] * len(self.vocabulary)
        for term, idx in self.vocabulary.items():
            tf = tf_counts.get(term, 0) / n_toks
            vector[idx] = tf * self.idf_values[idx]

        return vector

    # ── L2 normalization ───────────────────────────────────────────────────
    @staticmethod
    def l2_norm(vec: list[float]) -> float:
        return math.sqrt(sum(v * v for v in vec))

    # ── Similarité cosinus ─────────────────────────────────────────────────
    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        dot   = sum(x * y for x, y in zip(a, b))
        norm_a = TFIDFVectorizer.l2_norm(a)
        norm_b = TFIDFVectorizer.l2_norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    @property
    def vocab_size(self) -> int:
        return len(self.vocabulary)
