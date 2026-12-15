#!/usr/bin/env python3
"""PS-02 detector.  python run.py --input applications.csv --output scores.csv"""
import argparse
import csv
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np

from features import build, read_rows
from rings import cluster
from rules import blend

HERE = Path(__file__).resolve().parent


def predict(rows):
    cfg = json.loads((HERE / "models/config.json").read_text())
    X, links = build(rows)
    X = np.array(X, dtype=float)
    model = lgb.Booster(model_file=str(HERE / "models/model.txt"))
    return blend(model.predict(X, num_threads=4), X), links, cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    rows = read_rows(a.input)
    p, links, cfg = predict(rows)
    batch = cfg["mode"] == "batch"
    ring = cluster(rows, p, links, cfg["flag"], 0.0 if batch else cfg["pull"])
    if batch:                       # end-of-file review: early ring members get the score of their ring
        members = {}
        for i, r in enumerate(ring):
            if r:
                members.setdefault(r, []).append(p[i])
        level = {r: 0.9 * float(np.median(v)) for r, v in members.items()}
        p = np.array([max(p[i], level[r]) if r else p[i] for i, r in enumerate(ring)])
    with open(a.output, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["application_id", "fraud_score", "ring_id"])
        for i in sorted(range(len(rows)), key=lambda i: rows[i]["application_id"]):
            w.writerow([rows[i]["application_id"], "%.8f" % p[i], ring[i]])


if __name__ == "__main__":
    main()
