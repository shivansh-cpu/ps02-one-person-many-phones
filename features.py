"""Causal features: each application is described using only itself and EARLIER applications."""
import math
from collections import defaultdict
from datetime import date, datetime, timedelta

from er import score, tokens

KEYS = ("device_id", "sim_hash", "payout_account_hash")


def read_rows(path):
    import csv
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["t"] = datetime.fromisoformat(r["ts"].replace("Z", "+00:00")).replace(tzinfo=None)
        r["born"] = date.fromisoformat(r["dob"])
        for k in KEYS:
            r[k] = r[k].strip().lower()
        r["tok"] = tokens(r["name"])
    rows.sort(key=lambda r: (r["t"], r["application_id"]))
    return rows


def dob_candidates(d):
    out = {d, d - timedelta(1), d + timedelta(1)}
    if d.day <= 12:
        out.add(date(d.year, d.day, d.month))
    return out


def build(rows):
    """Return (feature matrix as list of lists, list of earlier linked row numbers per row)."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {k: defaultdict(list) for k in KEYS}
    comp = {}                                   # root -> member row numbers
    by_pin, by_ifsc, by_dob = defaultdict(list), defaultdict(list), defaultdict(list)
    X, links = [], []
    for i, r in enumerate(rows):
        f, near = [], set()
        for k in KEYS:
            prev = [rows[j] for j in seen[k][r[k]]]
            near.update(seen[k][r[k]][-30:])
            f.append(len(prev))
            f.append(len({p["name"] for p in prev}))
            for other in KEYS:
                if other != k:
                    f.append(len({p[other] for p in prev} - {r[other]}))
            f.append(math.log1p((r["t"] - prev[-1]["t"]).total_seconds() / 3600) if prev else -1)
            f.append((r["t"] - prev[0]["t"]).days if prev else -1)
            if prev:
                tot = [score(r["tok"], p["tok"]) for p in prev[-15:]]
                f.append(max(t for t, _ in tot))
                f.append(sum(p["tok"][-1:] == r["tok"][-1:] for p in prev[-15:]) / len(prev[-15:]))
                f.append(min(abs((p["born"] - r["born"]).days) for p in prev[-15:]))
                f.append(sum(p["pin_code"] == r["pin_code"] for p in prev) / len(prev))
            else:
                f += [-1, -1, -1, -1]
        # connected group as it stands when this application arrives
        roots = {find(j) for j in near}
        members = [m for x in roots for m in comp[x]]
        group = [rows[m] for m in members]
        f += [len(group), len({g["name"] for g in group}), len({g["device_id"] for g in group}),
              len({g["sim_hash"] for g in group}), len({g["payout_account_hash"] for g in group}),
              len({g["pin_code"] for g in group}),
              (r["t"] - min(g["t"] for g in group)).days if group else -1]
        # person-like matches that do NOT share any hardware or account
        best, alike = 0.0, 0
        for d in dob_candidates(r["born"]):
            for j in by_dob[d]:
                s = score(r["tok"], rows[j]["tok"])[0]
                best = max(best, s)
                if s >= 0.88 and j not in near:
                    alike += 1
        f += [best, alike]
        # bursts and local clusters
        pin = by_pin[r["pin_code"]]
        for mins in (15, 60, 24 * 60, 7 * 24 * 60):
            since = r["t"] - timedelta(minutes=mins)
            win = []
            for j in reversed(pin):
                if rows[j]["t"] < since:
                    break
                win.append(rows[j])
            same = [w for w in win if w["amount"] == r["amount"]]
            f += [len(win), len(same), len(same) / (len(win) + 1),
                  sum(w["channel"] == r["channel"] for w in win) / (len(win) + 1),
                  sum(w["ifsc"] == r["ifsc"] for w in win),
                  sum(float(w["amount"]) >= 30000 for w in win)]
        br = by_ifsc[r["ifsc"]]
        f += [len(br), sum((r["t"] - rows[j]["t"]).days <= 7 for j in br)]
        f += [float(r["amount"]), r["t"].hour, ("android", "ios", "web").index(r["channel"])
              if r["channel"] in ("android", "ios", "web") else 0]
        X.append(f)
        links.append(sorted(near))
        # add this row to the history
        for x in roots:
            parent[x] = i
        comp[i] = members + [i]
        for x in roots:
            comp.pop(x, None)
        for k in KEYS:
            seen[k][r[k]].append(i)
        pin.append(i)
        br.append(i)
        by_dob[r["born"]].append(i)
    return X, links
