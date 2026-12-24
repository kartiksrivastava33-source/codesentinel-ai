"""Given two versions of a real function, which one is buggy? Trained on PyResBugs (MIT).

    python -m ml.train PyresBugs.xlsx

Folds are split by project, so no project appears in both train and test.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

TOKENS = r"[A-Za-z_]\w*|\d+|==|!=|<=|>=|[^\s\w]"


def evaluate(path):
    data = pd.read_excel(path).dropna(subset=["Faulty Code", "Fault Free Code", "Project"])
    data = data[data["Faulty Code"] != data["Fault Free Code"]].drop_duplicates(
        subset=["Faulty Code", "Fault Free Code"]
    )
    groups = data["Project"].astype(str).to_numpy()
    results = {"pairs": len(data), "projects": len(set(groups)), "chance": 0.5}
    for name, ngrams in (("unigram", (1, 1)), ("1-3 gram", (1, 3))):
        vectorizer = HashingVectorizer(
            token_pattern=TOKENS,
            ngram_range=ngrams,
            lowercase=False,
            alternate_sign=False,
            norm=None,
        )
        # One row per pair: what the buggy version has that the fixed one lacks.
        diff = vectorizer.transform(data["Faulty Code"].astype(str)) - vectorizer.transform(
            data["Fault Free Code"].astype(str)
        )
        sign = np.where(np.arange(len(data)) % 2, -1, 1)
        x, y = diff.multiply(sign[:, None]).tocsr(), (sign > 0).astype(int)
        scores = [
            LogisticRegression(C=0.01, solver="liblinear").fit(x[a], y[a]).score(x[b], y[b])
            for a, b in GroupKFold(5).split(x, y, groups)
        ]
        results[name] = {
            "accuracy": round(float(np.mean(scores)), 3),
            "std": round(float(np.std(scores)), 3),
        }
        # Same folds, with the length difference added as a feature.
        length = data["Faulty Code"].str.len() - data["Fault Free Code"].str.len()
        extra = csr_matrix((np.sign(length) * np.log1p(length.abs()) * sign).to_numpy()[:, None])
        both = hstack([x, extra]).tocsr()
        scores = [
            LogisticRegression(C=0.01, solver="liblinear").fit(both[a], y[a]).score(both[b], y[b])
            for a, b in GroupKFold(5).split(both, y, groups)
        ]
        results[name + " + length"] = {
            "accuracy": round(float(np.mean(scores)), 3),
            "std": round(float(np.std(scores)), 3),
        }
    # Baseline without learning: guess that the shorter version is the buggy one.
    delta = data["Faulty Code"].str.len() - data["Fault Free Code"].str.len()
    results["shorter_is_buggy"] = round(float(((delta < 0) + 0.5 * (delta == 0)).mean()), 3)
    return results


if __name__ == "__main__":
    out = evaluate(sys.argv[1])
    Path(__file__).with_name("results.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
