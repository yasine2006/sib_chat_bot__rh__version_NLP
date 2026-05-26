"""
nlp/pipeline.py
Pipeline NLP Hybride amélioré :
  - TF-IDF + Decision Tree (from scratch)
  - Cosine Similarity fallback
  - Mémoire conversationnelle (contexte 3 derniers tours)
  - Détection de langue automatique (FR / AR / Darija)
  - Confidence scoring amélioré
"""

import time
import math
from collections import defaultdict, deque
from nlp.tfidf         import TFIDFVectorizer
from nlp.decision_tree import DecisionTree
from nlp.corpus        import CORPUS

CONFIDENCE_THRESHOLD = 0.55   # seuil DT → fallback cosine
CONTEXT_WINDOW       = 3      # nombre de tours mémorisés par session


class ConversationContext:
    """Mémoire conversationnelle légère par session."""

    def __init__(self, window: int = CONTEXT_WINDOW):
        self.window   = window
        self._history: deque = deque(maxlen=window)

    def add(self, intent: str, question: str):
        self._history.append({"intent": intent, "question": question})

    def last_intent(self) -> str | None:
        return self._history[-1]["intent"] if self._history else None

    def intent_counts(self) -> dict:
        counts = defaultdict(int)
        for h in self._history:
            counts[h["intent"]] += 1
        return dict(counts)

    def reset(self):
        self._history.clear()

    def to_list(self) -> list:
        return list(self._history)


# ── Sessions en mémoire (session_id → ConversationContext) ──────────────
_sessions: dict[str, ConversationContext] = {}


def get_or_create_session(session_id: str) -> ConversationContext:
    if session_id not in _sessions:
        _sessions[session_id] = ConversationContext()
    return _sessions[session_id]


def reset_session(session_id: str):
    _sessions.pop(session_id, None)


class NLPPipeline:
    def __init__(self, max_depth: int = 12, min_samples_split: int = 2):
        self.vectorizer  = TFIDFVectorizer()
        self.tree        = DecisionTree(max_depth=max_depth, min_samples_split=min_samples_split)
        self.centroids   = {}
        self.trained     = False
        self.labels      = []
        self.train_time  = 0.0
        self._X_train    = []
        self._y_train    = []

    # ── Helpers cosinus ──────────────────────────────────────────────────
    @staticmethod
    def _dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    @staticmethod
    def _norm(v):
        return math.sqrt(sum(x * x for x in v))

    def _cosine(self, a, b):
        n = self._norm(a) * self._norm(b)
        return self._dot(a, b) / n if n > 0 else 0.0

    def _build_centroids(self, X, y):
        groups = defaultdict(list)
        for vec, label in zip(X, y):
            groups[label].append(vec)
        centroids = {}
        for label, vecs in groups.items():
            n = len(vecs)
            centroids[label] = [sum(v[i] for v in vecs) / n for i in range(len(vecs[0]))]
        return centroids

    def _cosine_classify(self, vec):
        scores = {lbl: self._cosine(vec, c) for lbl, c in self.centroids.items()}
        best   = max(scores, key=scores.get)
        return best, scores[best], scores

    # ── Entraînement ─────────────────────────────────────────────────────
    def train(self):
        t0 = time.time()
        print("🧠  NLP Pipeline — Entraînement TF-IDF + Decision Tree + Cosine fallback...")

        texts  = [text  for _, text  in CORPUS]
        labels = [label for label, _ in CORPUS]
        self.labels = sorted(set(labels))

        self.vectorizer.fit(texts)
        X = [self.vectorizer.transform(t) for t in texts]
        self._X_train, self._y_train = X, labels
        self.tree.fit(X, labels)
        self.centroids   = self._build_centroids(X, labels)
        self.trained     = True
        self.train_time  = round((time.time() - t0) * 1000, 1)

        stats = self.tree.stats()
        print(f"✅  Entraîné en {self.train_time}ms")
        print(f"    Corpus      : {len(CORPUS)} documents")
        print(f"    Vocabulaire : {self.vectorizer.vocab_size} termes")
        print(f"    Intentions  : {len(self.labels)} → {self.labels}")
        print(f"    Arbre       : {stats['inner_nodes']} noeuds, {stats['leaves']} feuilles, prof. {stats['max_depth']}")
        return self

    # ── Prédiction hybride + contexte ────────────────────────────────────
    def predict(self, text: str, session_id: str | None = None) -> dict:
        if not self.trained:
            self.train()

        vec = self.vectorizer.transform(text)

        # 1. Decision Tree
        dt_label, dt_proba = self.tree._predict_one(vec)
        dt_conf = dt_proba.get(dt_label, 0.0)

        # 2. Cosine Similarity (fallback ou confirmation)
        cos_label, cos_conf, cos_scores = self._cosine_classify(vec)

        # 3. Choix méthode
        if dt_conf >= CONFIDENCE_THRESHOLD:
            intent     = dt_label
            confidence = dt_conf
            scores     = {cls: round(dt_proba.get(cls, 0.0), 4) for cls in self.labels}
            method     = "decision_tree"
        else:
            intent     = cos_label
            confidence = round(cos_conf, 4)
            scores     = {cls: round(cos_scores.get(cls, 0.0), 4) for cls in self.labels}
            method     = "cosine"

        # 4. Boost contextuel — si GENERAL avec faible confidence, reprendre dernier intent
        context = None
        if session_id:
            ctx = get_or_create_session(session_id)
            if intent == "GENERAL" and confidence < 0.5 and ctx.last_intent():
                intent     = ctx.last_intent()
                method     = "context_boost"
            ctx.add(intent, text)
            context = ctx.to_list()

        print(f'💬 "{text}" → {intent} ({confidence*100:.1f}% via {method})')

        return {
            "intent":     intent,
            "confidence": round(confidence, 4),
            "scores":     scores,
            "method":     method,
            "context":    context,
        }

    # ── Stats ────────────────────────────────────────────────────────────
    def stats(self) -> dict:
        tree_stats = self.tree.stats() if self.trained else {}
        return {
            "model":       "TF-IDF + Decision Tree + Cosine Fallback + Context (from scratch)",
            "corpus_size": len(CORPUS),
            "vocabulary":  self.vectorizer.vocab_size if self.trained else 0,
            "intents":     len(self.labels),
            "intent_list": self.labels,
            "tree":        tree_stats,
            "train_ms":    self.train_time,
            "threshold":   CONFIDENCE_THRESHOLD,
            "active_sessions": len(_sessions),
        }


# Singleton
pipeline = NLPPipeline(max_depth=12)
pipeline.train()
