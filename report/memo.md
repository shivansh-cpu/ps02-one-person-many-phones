# Assumptions and limits

## Data
All records are invented by generator.py. No personal data.

| Assumption | Value | Support |
| --- | --- | --- |
| Fraud share | 3.5% to 9% (test set about 7%) | Our assumption, within the required 2% to 10% |
| Ring size | 4 to 22 | Our assumption |
| Payout accounts collect many loans | 4 to 15 applicants | Threat supported by Experian via IBS Intelligence (1); sizes assumed |
| Phones reused across identities | 1 to 3 phones per ring | BioCatch mule-account logins (2); not loan data |
| Bursts of applications | 12 to 50 minutes | Opinion piece (3) |
| Agent rings, SIM rotation, identifier chains | see generator | No source found yet |
| Recycled numbers | reused after 30+ days | Our assumption |

1. https://ibsintelligence.com/ibsi-news/indias-fraud-landscape-shifts-towards-high-value-organised-crime-research/
2. https://www.entrepreneur.com/en-in/news-and-trends/danger-ahead-digital-banking-fraud-trends-in-india/470182
3. https://yourstory.com/2026/04/jamtara-was-just-the-trailer-fraud-runs-on-ai-now

## Entity resolution
Device, SIM and account: exact match after trimming and lower-casing. Names are not merged into one person; similarity
to earlier applicants is passed to the model as a number. The 90-day recycled-SIM split is not implemented, because
all data fits within 90 days.

## Decision timing
Two modes, set by "mode" in models/config.json.
- causal: fraud_score uses only the application and earlier ones. This is what could be used before payout.
- batch (default): after reading the whole file, early members of a flagged ring get their ring's score. It scores
  higher on a file, but in real life the first loan in a ring may already have been paid.

## Limits
Training and testing data come from one generator. The safety-net rules were written knowing the six families, so the
"never seen" results with rules are optimistic. See results.txt.
