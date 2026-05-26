"""
decision_tree.py
Arbre de décision from scratch (sans scikit-learn) :
  - Critère de split : Information Gain (entropie de Shannon)
  - Seuil optimal par recherche binaire sur features continues
  - Élagage par profondeur maximale et min_samples
  - Prédiction avec probabilités (vote feuille)

Structure :
  Node → split sur feature[index] >= threshold
       → left (< threshold) / right (>= threshold)
  Leaf → distribution des classes
"""

import math
from collections import Counter


# ══════════════════════════════════════════════════════════════════════════════
#  NOEUD
# ══════════════════════════════════════════════════════════════════════════════
class Node:
    def __init__(self):
        self.is_leaf:    bool       = False
        self.label:      str | None = None          # si feuille
        self.proba:      dict       = {}            # distribution classes
        self.feature_idx: int       = -1            # si noeud interne
        self.threshold:  float      = 0.0
        self.left:       "Node | None" = None       # < threshold
        self.right:      "Node | None" = None       # >= threshold
        self.depth:      int        = 0


# ══════════════════════════════════════════════════════════════════════════════
#  ARBRE DE DÉCISION
# ══════════════════════════════════════════════════════════════════════════════
class DecisionTree:
    def __init__(self, max_depth: int = 8, min_samples_split: int = 2):
        self.max_depth        = max_depth
        self.min_samples_split = min_samples_split
        self.root: Node | None = None
        self.classes: list     = []

    # ── Entropie de Shannon ────────────────────────────────────────────────
    @staticmethod
    def _entropy(labels: list) -> float:
        n = len(labels)
        if n == 0:
            return 0.0
        counts = Counter(labels)
        return -sum(
            (c / n) * math.log2(c / n)
            for c in counts.values() if c > 0
        )

    # ── Information Gain ───────────────────────────────────────────────────
    def _info_gain(self, parent: list, left: list, right: list) -> float:
        n = len(parent)
        if n == 0:
            return 0.0
        weighted = (len(left) / n) * self._entropy(left) + \
                   (len(right) / n) * self._entropy(right)
        return self._entropy(parent) - weighted

    # ── Meilleur split pour une feature ───────────────────────────────────
    def _best_split_feature(self, X: list, y: list, feat_idx: int):
        """Retourne (threshold, gain) optimal pour la feature feat_idx"""
        values = sorted(set(row[feat_idx] for row in X))
        if len(values) < 2:
            return None, -1.0

        best_thresh = None
        best_gain   = -1.0

        # Tester les points médians entre valeurs consécutives
        for i in range(len(values) - 1):
            thresh = (values[i] + values[i + 1]) / 2
            left_y  = [y[j] for j, row in enumerate(X) if row[feat_idx] <  thresh]
            right_y = [y[j] for j, row in enumerate(X) if row[feat_idx] >= thresh]
            if not left_y or not right_y:
                continue
            gain = self._info_gain(y, left_y, right_y)
            if gain > best_gain:
                best_gain   = gain
                best_thresh = thresh

        return best_thresh, best_gain

    # ── Meilleur split global ──────────────────────────────────────────────
    def _best_split(self, X: list, y: list):
        best_feat   = -1
        best_thresh = 0.0
        best_gain   = -1.0

        n_features = len(X[0])
        for fi in range(n_features):
            thresh, gain = self._best_split_feature(X, y, fi)
            if gain > best_gain:
                best_gain   = gain
                best_thresh = thresh
                best_feat   = fi

        return best_feat, best_thresh, best_gain

    # ── Construction récursive ─────────────────────────────────────────────
    def _build(self, X: list, y: list, depth: int) -> Node:
        node = Node()
        node.depth = depth
        counts = Counter(y)
        n = len(y)

        # Distribution des classes pour ce nœud
        node.proba = {cls: cnt / n for cls, cnt in counts.items()}

        # Condition de feuille
        if (depth >= self.max_depth or
                len(set(y)) == 1 or
                n < self.min_samples_split):
            node.is_leaf = True
            node.label   = counts.most_common(1)[0][0]
            return node

        feat, thresh, gain = self._best_split(X, y)

        # Pas de split utile → feuille
        if feat == -1 or gain <= 0:
            node.is_leaf = True
            node.label   = counts.most_common(1)[0][0]
            return node

        node.feature_idx = feat
        node.threshold   = thresh

        left_mask  = [i for i, row in enumerate(X) if row[feat] <  thresh]
        right_mask = [i for i, row in enumerate(X) if row[feat] >= thresh]

        left_X  = [X[i] for i in left_mask]
        left_y  = [y[i] for i in left_mask]
        right_X = [X[i] for i in right_mask]
        right_y = [y[i] for i in right_mask]

        node.left  = self._build(left_X,  left_y,  depth + 1)
        node.right = self._build(right_X, right_y, depth + 1)
        return node

    # ── Entraînement ──────────────────────────────────────────────────────
    def fit(self, X: list, y: list):
        self.classes = list(set(y))
        self.root    = self._build(X, y, depth=0)
        return self

    # ── Prédiction d'un exemple ────────────────────────────────────────────
    def _predict_one(self, row: list) -> tuple[str, dict]:
        node = self.root
        while not node.is_leaf:
            if row[node.feature_idx] < node.threshold:
                node = node.left
            else:
                node = node.right
        return node.label, node.proba

    # ── Prédiction batch ──────────────────────────────────────────────────
    def predict(self, X: list) -> list[str]:
        return [self._predict_one(row)[0] for row in X]

    def predict_proba(self, X: list) -> list[dict]:
        return [self._predict_one(row)[1] for row in X]

    # ── Stats de l'arbre ──────────────────────────────────────────────────
    def _count_nodes(self, node: Node | None) -> tuple[int, int]:
        if node is None:
            return 0, 0
        if node.is_leaf:
            return 0, 1
        l_inner, l_leaf = self._count_nodes(node.left)
        r_inner, r_leaf = self._count_nodes(node.right)
        return 1 + l_inner + r_inner, l_leaf + r_leaf

    def _max_depth_actual(self, node: Node | None) -> int:
        if node is None or node.is_leaf:
            return node.depth if node else 0
        return max(self._max_depth_actual(node.left),
                   self._max_depth_actual(node.right))

    def stats(self) -> dict:
        inner, leaves = self._count_nodes(self.root)
        return {
            "inner_nodes": inner,
            "leaves":      leaves,
            "max_depth":   self._max_depth_actual(self.root)
        }
