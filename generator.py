"""Synthetic PS-02 data with six attack families and honest look-alikes. All records are invented.

python generator.py --seed 2027 --out testcases
"""
import argparse
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

FIRST = ("Ramesh Ravi Amit Sumit Rahul Priya Neha Sneha Sita Gita Anita Sunita Pooja Rakesh Suresh Deepak Manoj Sanjay "
         "Vikash Ankit Kavita Rekha Meena Rupali Bikash Pranab Jyoti Dipankar Arup Nayan Farhan Imran Fatima Salma "
         "Aarav Vikram Gaurav Lakshmi Karthik Kavya Arjun Nisha Rohit Mohan Anjali Asha Vijay Ajay Kiran Deepa").split()
LAST = ("Kalita Sharma Das Singh Kumar Deka Bora Saikia Choudhury Yadav Gupta Verma Patel Nair Reddy Baruah Ali Ahmed "
        "Khan Roy Paul Mondal Sahu Behera Naik Joshi Mishra Ghosh Gogoi Hazarika").split()
BASE_PINS = [781001, 781039, 784001, 785001, 786001, 788001, 851101, 845401, 226010, 302012]
BANKS = ["SBIN", "BARB", "UBIN", "PUNB", "CNRB", "CBIN", "UCBA", "IDIB"]
AMOUNTS = [1000, 2000, 3000, 5000, 8000, 10000, 15000, 20000, 30000, 50000]
FAMILIES = ["shared_account", "device_farm", "sim_rotation", "id_chain", "burst", "agent_ring"]
START = datetime(2026, 9, 1)
DAYS = 90
COLS = ["application_id", "ts", "name", "dob", "pin_code", "device_id", "sim_hash", "payout_account_hash", "ifsc",
        "amount", "channel"]


def make(seed, n=5000, families=None, hard=False):
    """Return (rows, {family per fraud row}). Rates and shapes are drawn afresh for every seed."""
    R = random.Random(seed)
    families = families or FAMILIES
    pins = BASE_PINS + [R.randrange(110001, 855000) for _ in range(R.randint(0, 25))]
    weights = [R.uniform(5, 14) for _ in AMOUNTS]
    web = R.uniform(.08, .25)
    rows = []

    def hx():
        return "%016x" % R.getrandbits(64)

    def name():
        return R.choice(FIRST) + " " + R.choice(LAST)

    def born():
        return date(1965, 1, 1) + timedelta(days=R.randrange(14600))

    def amount():
        return R.choices(AMOUNTS, weights)[0]

    def channel():
        return R.choices(["android", "ios", "web"], [1 - web - .1, .1, web])[0]

    def when(day=None):
        day = R.randrange(DAYS) if day is None else min(DAYS - 1, max(0, day))
        hour = R.randrange(24) if R.random() < .12 else int(min(23, max(6, R.gauss(14, 4))))
        return START + timedelta(days=day, hours=hour, minutes=R.randrange(60))

    def branch(pin):
        return "%s0%06d" % (BANKS[R.randrange(len(BANKS))], (pin * 7 + R.randrange(3)) % 1000000)

    def add(ts, ring="", family="", **kw):
        pin = kw.pop("pin_code", None) or R.choice(pins)
        row = dict(ts=min(ts, START + timedelta(days=DAYS, minutes=-1)), name=name(), dob=born(), pin_code=pin,
                   device_id="d_" + hx(), sim_hash=hx(), payout_account_hash=hx(), ifsc=branch(pin),
                   amount=amount(), channel=channel())
        row.update(kw)
        row["ring"], row["family"] = ring, family
        rows.append(row)
        return row

    def variant(base):
        f, l = base.split()
        i = R.randrange(1, len(f))
        return R.choice([base, f[0] + ". " + l, f + " " + l[0], f[:i] + f[i + 1:] + " " + l, f + " " + l + l[-1]])

    # ---------- fraud ----------
    share = R.uniform(.065, .075) if hard else R.uniform(.035, .09)
    quota = {f: int(n * share / len(families)) for f in families}
    ring_no = 0
    for fam in families:
        left = quota[fam]
        while left >= 3:
            lo, hi = {"burst": (8, 22), "agent_ring": (5, 14)}.get(fam, (4, 9) if hard else (4, 15))
            k = min(left, R.randint(lo, hi))
            if left - k < 3:
                k = left
            left -= k
            ring_no += 1
            ring = "R%d" % ring_no
            pin = R.choice(pins)
            t = when(R.randrange(DAYS - 25))
            fast = R.random() < (.25 if hard else .5)

            def later():
                return t + timedelta(minutes=R.randint(15, 70)) if fast else t + timedelta(hours=R.uniform(8, 70))

            if fam == "shared_account":
                pool = [(hx(), branch(pin)) for _ in range(R.randint(1, 2))]
                for _ in range(k):
                    a, code = R.choice(pool)
                    add(t, ring, fam, payout_account_hash=a, ifsc=code, pin_code=pin if R.random() < .5 else None)
                    t = later()
            elif fam == "device_farm":
                phones = ["d_" + hx() for _ in range(R.randint(1, 3 if hard else 2))]
                base, dob, disguise = name(), born(), R.random() < .4
                for _ in range(k):
                    kw = dict(name=variant(base), dob=dob + timedelta(R.choice([0, 0, 1]))) if disguise else {}
                    add(t, ring, fam, device_id=R.choice(phones), pin_code=pin, **kw)
                    t = later()
            elif fam in ("sim_rotation", "id_chain"):
                keys = ["device_id", "sim_hash"] + (["payout_account_hash"] if fam == "id_chain" else [])
                held = {"device_id": "d_" + hx(), "sim_hash": hx(), "payout_account_hash": hx()}
                for i in range(k):
                    if i:                       # keep exactly one identifier, replace the others
                        keep = keys[(i - 1) % len(keys)]
                        for key in held:
                            if key != keep:
                                held[key] = ("d_" if key == "device_id" else "") + hx()
                    add(t, ring, fam, **held)
                    t = later()
            elif fam == "burst":
                night = R.random() < .5
                t = t.replace(hour=R.randrange(0, 5) if night else t.hour)
                amt, via = R.choice([8000, 10000, 15000]), R.choice(["web", "web", "android"])
                span = R.randint(12, 50)
                for _ in range(k):
                    add(t + timedelta(minutes=R.randrange(span)), ring, fam, pin_code=pin, channel=via,
                        amount=amt if R.random() < .85 else amount())
            else:                               # agent_ring: coached applicants, own devices and accounts
                code, t = branch(pin), t.replace(hour=R.randint(10, 15))
                for _ in range(k):
                    add(t, ring, fam, pin_code=pin, ifsc=code, amount=R.choice([20000, 30000, 30000, 50000]))
                    t += timedelta(minutes=R.randint(12, 90))
                    if t.hour > 18:
                        t = (t + timedelta(days=1)).replace(hour=10)

    # ---------- honest look-alikes ----------
    def times(lo, hi):
        return range(R.randint(lo, hi))

    boost = 1.3 if hard else R.uniform(.6, 1.4)
    for _ in range(int(35 * boost)):            # family sharing a phone (sometimes also a number)
        phone, sim, last, pin, day = "d_" + hx(), hx(), R.choice(LAST), R.choice(pins), R.randrange(DAYS - 35)
        for _ in times(2, 4):
            add(when(day + R.randrange(35)), name=R.choice(FIRST) + " " + last, device_id=phone, pin_code=pin,
                **({"sim_hash": sim} if R.random() < .2 else {}))
    for _ in range(int(7 * boost)):             # shop or help desk applying for customers
        phone, pin, day = "d_" + hx(), R.choice(pins), R.randrange(DAYS - 40)
        for _ in times(4, 8):
            add(when(day + R.randrange(40)), device_id=phone, pin_code=pin, channel="web")
    for _ in range(int(14 * boost)):            # joint account
        acc, pin, last = hx(), R.choice(pins), R.choice(LAST)
        code = branch(pin)
        for first in R.sample(FIRST, 2):
            add(when(), name=first + " " + last, payout_account_hash=acc, ifsc=code, pin_code=pin)
    for _ in range(int(30 * boost)):            # recycled number or second-hand phone
        key, value = R.choice([("sim_hash", hx()), ("device_id", "d_" + hx())])
        add(when(R.randrange(30)), **{key: value})
        add(when(R.randrange(60, DAYS)), **{key: value})
    for day in (0, 30, 61):                     # salary-day rush: tight in time, but varied amounts
        for _ in times(2, 3):
            pin = R.choice(pins)
            start = when(day)
            for _ in times(10, 25):
                add(start + timedelta(minutes=R.randrange(150)), pin_code=pin)
    for _ in range(int(5 * boost)):             # one employer pays everyone through one branch
        pin, day = R.choice(pins), R.randrange(DAYS - 5)
        code = branch(pin)
        for _ in times(5, 12):
            add(when(day + R.randrange(3)), pin_code=pin, ifsc=code)
    for _ in range(int(160 * boost)):           # repeat borrowers
        first = add(when(R.randrange(45)))
        keep = {k: first[k] for k in ("name", "dob", "pin_code", "device_id", "sim_hash", "payout_account_hash",
                                      "ifsc")}
        add(first["ts"] + timedelta(days=R.randint(20, 44)), **keep)
    while len(rows) < n:
        add(when())
    del rows[n:]                                # ordinary rows are added last, so only they can be cut
    R.shuffle(rows)
    for i, r in enumerate(rows, 1):
        r["application_id"] = "A%05d" % i
    return rows


def write(rows, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "applications.csv", "w", newline="") as a, open(out / "labels.csv", "w", newline="") as l, \
            open(out / "families.csv", "w", newline="") as f:
        wa, wl, wf = csv.writer(a), csv.writer(l), csv.writer(f)
        wa.writerow(COLS)
        wl.writerow(["application_id", "ring_id"])
        wf.writerow(["application_id", "attack_family"])
        for r in rows:
            wa.writerow([r[c].strftime("%Y-%m-%dT%H:%M:00") if c == "ts" else r[c] for c in COLS])
            if r["ring"]:
                wl.writerow([r["application_id"], r["ring"]])
                wf.writerow([r["application_id"], r["family"]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--out", default="testcases")
    a = ap.parse_args()
    write(make(a.seed, hard=True), a.out)
