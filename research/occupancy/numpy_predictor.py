"""Suy luận gradient boosting bằng NumPy cho notebook P6."""

import numpy as np


class NumpyBoost:
    def __init__(self, nodes, bias):
        self.bias = bias
        width = nodes.shape[1]
        offsets = np.arange(nodes.shape[0], dtype=np.int32) * width
        self.roots = offsets[:, None]
        self.max_depth = int(nodes["depth"].max())
        self.values = np.ascontiguousarray(nodes["value"]).ravel()
        self.features = np.ascontiguousarray(nodes["feature_idx"], dtype=np.int32).ravel()
        self.thresholds = np.ascontiguousarray(nodes["num_threshold"]).ravel()
        self.missing_left = np.ascontiguousarray(nodes["missing_go_to_left"], dtype=bool).ravel()
        index = np.arange(nodes.size, dtype=np.int32).reshape(nodes.shape)
        self.left = np.where(nodes["is_leaf"], index, offsets[:, None] + nodes["left"]).astype(np.int32).ravel()
        self.right = np.where(nodes["is_leaf"], index, offsets[:, None] + nodes["right"]).astype(np.int32).ravel()

    def predict_proba(self, features):
        features = np.asarray(features, dtype=np.float64)
        indices = np.broadcast_to(self.roots, (len(self.roots), len(features)))
        samples = np.arange(len(features))[None, :]
        has_missing = np.isnan(features).any()
        for _ in range(self.max_depth):
            values = features[samples, self.features[indices]]
            go_left = values <= self.thresholds[indices]
            if has_missing:
                go_left = np.where(np.isnan(values), self.missing_left[indices], go_left)
            indices = np.where(go_left, self.left[indices], self.right[indices])
        scores = self.bias + self.values[indices].sum(axis=0)
        positive = 1 / (1 + np.exp(-np.clip(scores, -700.0, 700.0)))
        return np.column_stack((1 - positive, positive))
