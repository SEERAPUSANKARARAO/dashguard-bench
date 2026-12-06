# DashGuard Bench demo (Streamlit)

```bash
pip install streamlit pandas            # in addition to the project requirements
streamlit run app/streamlit_app.py -- --run runs/demo
# or: DASHGUARD_RUN=runs/demo streamlit run app/streamlit_app.py
```

Without `--run` the app uses `$DASHGUARD_RUN`, then `runs/demo`. The sidebar lists every `runs/*` that
has a dataset and accepts any path. Make a run to look at:

```bash
python3 -m dashguard build --out runs/demo --smoke
python3 -m dashguard baselines --out runs/demo
```

| tab | shows |
|---|---|
| Overview | counts, an evidence checklist (what has and has not been run), balance charts, manifest |
| Task browser | filter by family, fault type, difficulty, domain, variant, probe type; the image; the question sent to the model; a **reveal** toggle for the reference answer in plain English with its evidence; the validation checks of that task; every run's raw response, parsed components and score |
| Model comparison | leaderboard, accuracy by fault family, probe type and capability, and image vs text layer vs question only |
| Validation | per-check pass rates, rejected tasks, mutation testing with survivors, reproducibility, human review |

The numbers come from `dashguard.report` (the same loader and definitions as the static report). Mock
runs are synthetic: hidden by default, and when the sidebar box "Show mock runs" is ticked they are
labelled `[MOCK]` with the warning "MOCK RUNS: pipeline plumbing check only, not model results".
Reference answers are only shown after the toggle, and models never see them: evaluation uses the
blind pack.

Smoke test: `python3 -m pytest tests/report/test_report_app.py -q` (Streamlit `AppTest`, no browser).
