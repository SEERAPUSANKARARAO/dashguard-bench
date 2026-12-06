# Walkthrough video script (about 5 minutes)

The guide requires a video of the pipeline running end to end. Record the terminal and a browser window. Everything below uses the committed commands; nothing is pre-baked except the model runs, which are shown from `runs/full/results/`.

## 0:00 The problem (30 s) | show `runs/full/report/index.html`, top section
"Dashboards can load fine and still show wrong content: a KPI that disagrees with the table, a bar drawn at the wrong height, a blank panel, a wrong status colour. An AWS team measured 802 such failures in 30 days, and fewer than 1% were reported by users. Our question: can frontier multimodal models find these faults, and where do they fail?"

## 0:30 One command builds the benchmark (60 s) | terminal
```bash
python3 -m dashguard build --out runs/demo_live --smoke
```
Say while it runs: scenario to faults to tasks to render to validate. Open `runs/demo_live/dataset/images/` and show three images: a clean one, a `label_geometry_mismatch`, a `legend_swap`. Point at the evidence in the image (bar drawn at ~14,500 but labelled 11,238; legend says East = pink but the "East hall" end label is cyan).

## 1:30 Why the answers can be trusted (75 s) | report section "Validation evidence"
* Reference answers come from the generation spec (first code path).
* The validator re-derives every answer from the PNG pixels and the printed text layer only (second, independent path). An AST test proves it never imports the truth code.
* Mutation testing: 779 deliberately corrupted tasks across 32 kinds, 779 caught.
* Reproducibility: `python3 -m dashguard repro --out runs/full` rebuilds from the seed and every image hash matches.
* No model produces or checks any answer.

## 2:45 Evaluating models blind (60 s) | terminal + `dataset/blind/`
Show `blind/questions.jsonl`: opaque ids, shuffled, no fault names. Then:
```bash
python3 -m dashguard eval --out runs/demo_live --provider claude_cli --model claude-haiku-5-5 --limit 6
```
(or `--provider mock` for an offline run, saying clearly that mock is a plumbing check and never reported).

## 3:45 What we learned (75 s) | report sections "Model results" and "Findings"
Walk the figures in this order: leaderboard with confidence intervals, accuracy by fault type, image vs text-layer vs question-only (this proves the visual faults need vision), clean-dashboard false-alarm rate, sensitivity and invariance, error taxonomy. Read the generated findings sentences and their sample sizes. Do not claim more than the intervals support.

## 5:00 Close (15 s)
"One command to rebuild, one to validate, one to evaluate any model. Limits: static synthetic images, synthetic-to-real transfer not tested. Everything is declared in `docs/DECLARATIONS.md`."
