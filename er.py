"""Reference code for Rule 4 (names and merge gates). Rows must arrive in (ts, application_id) order."""
import re
from datetime import date
from difflib import SequenceMatcher

HONORIFICS = {"mr","mrs","ms","miss","shri","smt","dr","late"}
PAIRS = [("ksh","x"),("ee","i"),("oo","u"),("aa","a"),("ph","f"),("sh","s"),("v","w"),("z","j"),
         ("bh","b"),("dh","d"),("gh","g"),("jh","j"),("kh","k"),("th","t")]

def tokens(name):
    out = [w for w in re.sub(r"[^a-z]", " ", name.lower()).split() if w not in HONORIFICS]
    return ["mohammed" if w in ("md","mohd","muhammad") else w for w in out]

def phon(s):
    for a, b in PAIRS:
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)

def sim(x, y):
    return max(SequenceMatcher(None, x, y).ratio(), 0.97 * SequenceMatcher(None, phon(x), phon(y)).ratio())

def is_initial(t):
    return len(t) > 1 and len(t[0]) == 1

def score(a, b):
    """Return (total similarity, given-name similarity)."""
    if not a or not b: return 0.0, 0.0
    if a == b: return 1.0, 1.0
    if len(a) < 2 or len(b) < 2: return 0.0, 0.0
    if len(a) == 2 and a == b[::-1]: return 0.95, 1.0
    if len(a) > 2 and len(b) > 2 and a[1][0] != b[1][0]: return 0.0, 0.0
    if len(a[-1]) == 1 or len(b[-1]) == 1:          # surname written as an initial: "Sita B"
        first = sim(a[0], b[0])
        return (0.88, first) if a[-1][0] == b[-1][0] and first >= 0.85 else (0.0, 0.0)
    last = sim(a[-1], b[-1])
    if last < 0.85: return 0.5 * last, 0.0
    if len(a[0]) == 1 or len(b[0]) == 1:
        ok = a[0][0] == b[0][0]
        return (0.88, 0.88) if ok else (0.0, 0.0)
    first = sim(a[0], b[0])
    return 0.65 * first + 0.35 * last, first

def dob_ok(a, b):
    return abs((a - b).days) <= 1 or (a.year == b.year and a.month == b.day and a.day == b.month)

def resolve(rows):
    """rows: dicts with name, dob (date), device, sim, account. Returns a person id per row."""
    people, ids = [], []
    for r in rows:
        t = tokens(r["name"])
        def anchored(p):
            return any(r[k] == m[k] for m in p for k in ("device","sim","account"))
        def near(p):
            return [m for m in p if dob_ok(r["dob"], m["dob"])]
        found = []
        for i, p in enumerate(people):
            full = [m for m in p if not is_initial(m["t"])]
            if is_initial(t) or not full:
                # initial-only comparison, against full names if the cluster has any
                best = max((score(t, m["t"])[0] for m in near(full or p)), default=0)
                if best >= 0.88: found.append((best, i))
            else:
                res = []
                for m in full:
                    u = t[::-1] if len(t) == 2 and t == m["t"][::-1] else t
                    total, first = score(t, m["t"])
                    same_letter = phon(u[0])[:1] == phon(m["t"][0])[:1]
                    ok = (dob_ok(r["dob"], m["dob"]) and total >= 0.88 and first >= 0.88
                          and (same_letter or r["account"] == m["account"]))
                    res.append((ok, total))
                if all(ok for ok, _ in res): found.append((min(s for _, s in res), i))
        if is_initial(t) and len(found) != 1:
            found = []
        found = [(s, i) for s, i in found if anchored(people[i])]
        if found:
            pid = max(found, key=lambda x: (x[0], -x[1]))[1]
        else:
            people.append([]); pid = len(people) - 1
        people[pid].append({**r, "t": t})
        ids.append(pid)
    return ids

def _case(names, phones=None, accounts=None):
    n = len(names)
    phones = phones or ["d1"] * n
    accounts = accounts or [f"a{i}" for i in range(n)]
    return resolve([{"name": x, "dob": date(1995,5,12), "device": d, "sim": f"s{i}", "account": a}
                    for i, (x, d, a) in enumerate(zip(names, phones, accounts))])

def test():
    for a, b in [("Sita Sharma","Gita Sharma"),("Neha Singh","Sneha Singh"),("Priya Das","Riya Das"),
                 ("Ravi Kalita","Rani Kalita"),("Ramesh Kalita","Rakesh Kalita")]:
        assert len(set(_case([a, b]))) == 2, (a, b)
    for a, b in [("Ramesh Kalita","Ramsh Kalita"),("Deepak Das","Dipak Das"),("Rahul Kumar Sharma","Rahul Sharma"),
                 ("R K Sharma","Rahul Kumar Sharma"),("Kalita Ramesh","Ramesh Kalita"),("R. Kalita","Ramesh Kalita")]:
        assert len(set(_case([a, b]))) == 1, (a, b)
    assert len(set(_case(["Ramesh Kalita","Ramesh Kalita"], phones=["d1","d2"]))) == 2
    x = _case(["Ramesh Kalita","R. Kalita","Ravi Kalita"]); assert x[0] == x[1] != x[2]
    x = _case(["R. Kalita","Ramesh Kalita","Ravi Kalita"]); assert x[0] == x[1] != x[2]
    x = _case(["Ramesh Kalita","Ravi Kalita","R. Kalita"]); assert len(set(x)) == 3
    print("all tests passed")

if __name__ == "__main__":
    test()
