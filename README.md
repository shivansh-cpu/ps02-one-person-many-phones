# PS-02 One Person, Many Phones

Team ID: TB-shivansh,tanmay,tathagata___

    pip install -r requirements.txt
    python run.py --input applications.csv --output scores.csv

| File | What it does |
| --- | --- |
| features.py, er.py | causal features and name matching |
| run.py, rules.py, rings.py | score, safety-net rules, ring grouping |
| models/ | trained LightGBM model and ring cut-offs |
| generator.py, train.py | make data, train, evaluate (report/results.txt) |
| ring_view.py | `python ring_view.py testcases/applications.csv scores.csv ring_view.html` |

Tools: Python 3.11, LightGBM, NumPy, Claude (AI assistant). Data: synthetic only.
