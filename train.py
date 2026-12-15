"""Train on many generated datasets; report honest results on datasets never used in training.

python train.py            (writes models/ and report/results.txt)
"""
import json
import sys
import tempfile
from pathlib import Path

import lightgbm as lgb
import numpy as np

from features import build, read_rows
from generator import FAMILIES, make, write
from rings import cluster
from rules import blend

PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=100, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, seed=7, deterministic=True, force_row_wise=True,
              num_threads=4, verbosity=-1)


def dataset(seed, **kw):
    with tempfile.TemporaryDirectory() as d:
        write(make(seed, **kw), d)
        rows = read_rows(d + "/applications.csv")
        labels = dict(l.split(",") for l in open(d + "/labels.csv").read().split()[1:])
        fam = dict(l.split(",") for l in open(d + "/families.csv").read().split()[1:])
    X, links = build(rows)
    ids = [r["application_id"] for r in rows]
    return dict(rows=rows, X=np.array(X, float), links=links, y=np.array([i in labels for i in ids], int),
                ring=[labels.get(i, "") for i in ids], fam=[fam.get(i, "") for i in ids])


def fit(sets, rounds=600):
    data = lgb.Dataset(np.vstack([s["X"] for s in sets]), np.hstack([s["y"] for s in sets]))
    return lgb.train(PARAMS, data, rounds)


def predict(model, s, rules=True):
    p = model.predict(s["X"])
    return blend(p, s["X"]) if rules else p


def measure(s, p, flag, pull):
    """Same formulas as the official checker."""
    y = s["y"]
    neg = np.sort(p[y == 0])[::-1]
    recall = float((p[y == 1] > neg[int(0.02 * len(neg))]).mean())
    ring = cluster(s["rows"], p, s["links"], flag, pull)
    true, pred = {}, {}
    for i, (t, q) in enumerate(zip(s["ring"], ring)):
        if t:
            true.setdefault(t, set()).add(i)
        if q:
            pred.setdefault(q, set()).add(i)
    jac = lambda a, b: len(a & b) / len(a | b)
    rp = sum(any(jac(a, b) >= .5 for b in true.values()) for a in pred.values()) / max(1, len(pred))
    rr = sum(any(jac(a, b) >= .5 for a in pred.values()) for b in true.values()) / max(1, len(true))
    return np.array([50 * recall + 25 * rp + 25 * rr, recall, rp, rr])


def mean(model, sets, flag, pull, rules=True):
    return np.mean([measure(s, predict(model, s, rules), flag, pull) for s in sets], axis=0)


def unseen_recall(model, sets, family, rules):
    out = []
    for s in sets:
        p = predict(model, s, rules)
        neg = np.sort(p[s["y"] == 0])[::-1]
        out.append((p[np.array([x == family for x in s["fam"]])] > neg[int(0.02 * len(neg))]).mean())
    return float(np.mean(out))


def main():
    out = []

    def say(line):
        print(line, flush=True)
        out.append(line)

    def row(label, v):
        say("%-34s score %5.1f | recall@2%% %.3f | ring precision %.3f | ring recall %.3f" % (label, *v))

    train = [dataset(1000 + i, hard=i % 3 == 0) for i in range(36)]
    valid = [dataset(5000 + i, hard=i % 2 == 0) for i in range(6)]
    test = [dataset(9000 + i, hard=i % 2 == 0) for i in range(8)]
    model = fit(train)
    # ring cut-offs are chosen on the validation sets only
    _, flag, pull = max((mean(model, valid, fl, pl)[0], fl, pl)
                        for fl in (.3, .5, .7, .85) for pl in (.05, .15, .3) if pl <= fl)
    row("new seeds, model only", mean(model, test, flag, pull, rules=False))
    row("new seeds, model + rules", mean(model, test, flag, pull))
    say("ring cut-offs: flag=%.2f pull=%.2f" % (flag, pull))
    Path("models").mkdir(exist_ok=True)
    model.save_model("models/model.txt")
    Path("models/config.json").write_text(json.dumps(dict(flag=flag, pull=pull, mode="batch")))
    say("\nrecall on a family: never seen (model only) | never seen (model + rules) | seen (model + rules)")
    for f in FAMILIES:
        others = [x for x in FAMILIES if x != f]
        m = fit([dataset(1000 + i, families=others) for i in range(18)], rounds=400)
        say("%-16s %.3f | %.3f | %.3f" % (f, unseen_recall(m, test, f, False), unseen_recall(m, test, f, True),
                                          unseen_recall(model, test, f, True)))
    Path("report/results.txt").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
