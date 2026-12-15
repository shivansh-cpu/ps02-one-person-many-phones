"""Group flagged applications into rings (end-of-batch view, used only for ring_id)."""
from collections import defaultdict
from datetime import timedelta


def cluster(rows, scores, links, flag, pull):
    """flag: score that marks a row. pull: lower score at which a linked row joins a flagged group."""
    n = len(rows)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    hot = [s >= flag for s in scores]
    member = hot[:]
    for i, near in enumerate(links):
        for j in near:
            if (hot[i] and scores[j] >= pull) or (hot[j] and scores[i] >= pull):
                member[i] = member[j] = True
                parent[find(i)] = find(j)
    # rings with no shared identifiers: same pin code close in time, or same branch over days
    linked = {i for i, near in enumerate(links) if near} | {j for near in links for j in near}
    for key, gap in (("pin_code", timedelta(hours=1)), ("ifsc", timedelta(days=4))):
        last = {}
        for i, r in enumerate(rows):
            if hot[i] and i not in linked:
                k = r[key]
                if k in last and r["t"] - rows[last[k]]["t"] <= gap:
                    parent[find(i)] = find(last[k])
                last[k] = i
    groups = defaultdict(list)
    for i in range(n):
        if member[i]:
            groups[find(i)].append(i)
    ids = [""] * n
    for number, g in enumerate(sorted((g for g in groups.values() if len(g) >= 3), key=min), 1):
        for i in g:
            ids[i] = "R%d" % number
    return ids
