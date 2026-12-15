"""One-page analyst view.  python ring_view.py applications.csv scores.csv ring_view.html"""
import csv
import html
import sys
from collections import Counter, defaultdict

apps = {r["application_id"]: r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
rings = defaultdict(list)
for s in csv.DictReader(open(sys.argv[2], encoding="utf-8")):
    if s["ring_id"]:
        rings[s["ring_id"]].append((apps[s["application_id"]], float(s["fraud_score"])))
LABEL = {"payout_account_hash": "payout account", "device_id": "phone", "sim_hash": "SIM", "pin_code": "pin code",
         "ifsc": "bank branch"}
out = ['<meta charset="utf-8"><title>Ring view</title><style>body{font:15px system-ui;margin:24px;max-width:900px}'
       'summary{font-size:17px;margin:12px 0;cursor:pointer}td,th{padding:3px 10px;border-bottom:1px solid #ddd;'
       'text-align:left}</style><h1>Flagged rings</h1><p>Highest risk first. Flags need human review.</p>']
ranked = sorted(rings.items(), key=lambda kv: -sum(s for _, s in kv[1]) / len(kv[1]))
for rid, members in ranked:
    why = []
    for key, label in LABEL.items():
        top = Counter(m[key] for m, _ in members).most_common(1)[0][1]
        if top > 1:
            why.append("%d of %d share one %s" % (top, len(members), label))
    total = sum(float(m["amount"]) for m, _ in members)
    out.append("<details><summary><b>%s</b>: %d applications, Rs %s. %s</summary><table><tr><th>Time<th>Name"
               "<th>Amount<th>Score</tr>" % (rid, len(members), format(int(total), ","), "; ".join(why[:3])))
    for m, s in sorted(members, key=lambda x: x[0]["ts"]):
        out.append("<tr><td>%s<td>%s<td>%s<td>%.2f" % (m["ts"].replace("T", " "), html.escape(m["name"]),
                                                       m["amount"], s))
    out.append("</table></details>")
open(sys.argv[3], "w", encoding="utf-8").write("".join(out))
