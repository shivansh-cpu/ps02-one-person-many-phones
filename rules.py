"""Plain safety-net rules for tricks the model has not learned. Column numbers refer to features.build()."""
import numpy as np

WEIGHT = 0.3


def rule_score(X):
    X = np.asarray(X)
    account = np.clip(X[:, 21] / 3, 0, 1) * (1 - np.clip(X[:, 27], 0, 1))   # many names, unrelated surnames
    device = np.clip(X[:, 1] / 4, 0, 1) * (1 - np.clip(X[:, 7], 0, 1))      # many names on one phone
    burst = np.clip((X[:, 46] - 1) / 5, 0, 1)                               # same pin and amount within an hour
    branch = np.clip((X[:, 64] - 1) / 4, 0, 1) * (X[:, 65] >= 20000)        # large loans clustered on one branch
    return np.maximum.reduce([account, device, burst, branch])


def blend(model_score, X):
    return 1 - (1 - model_score) * (1 - WEIGHT * rule_score(X))
