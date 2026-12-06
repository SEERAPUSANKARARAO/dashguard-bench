# 06 Experimental validation: independent recomputation of every reported model result

Auditor: experimental-validation team member. Date: 2026-12-06. Scope: `runs/full` (standard tier, 296 tasks) and `runs/hard` (hard tier, 151 tasks), every directory under `runs/*/results/`.
Repo state was read-only; the only files written are `AUDIT/tools/*`, `AUDIT/recalculated_results.json` and this file.

## 1. Verdict in five lines

1. **No reported number is wrong.** An independent scorer (own JSON parser, scorer, Wilson, F1, McNemar; it imports nothing from `dashguard`) recomputed all 23 run directories (13 standard, 10 hard; 5,358 task scores). It agrees with every `metrics.json` (2,740 fields compared, **0 mismatches**), with every task in `scores.jsonl` (**0 disagreements**), and with every number I could read from deck slides 15-18 (87 claims transcribed plus 32 table and chart cells read directly from the .pptx: **all MATCH**).
2. Recorded prompt hashes were re-derived from the blind and text-layer packs: **0 of 5,358 rows mismatch** (`AUDIT/tools/check_prompt_hashes.py`). Image hashes recorded in the rows equal the blind-pack files for every image run. No run has duplicates, missing tasks, API-error rows or empty replies. Coverage is 100% everywhere.
3. The documented repair of the two no-image Sonnet runs is **corroborated by arithmetic from the artefacts** (section 5): the rows written before the repair give exactly 110/296 = 37.2% and 28/296 = 9.5%; the 270 repaired rows carry later timestamps and score 74/116 and 35/154.
4. **No P0 and no P1 finding.** Twelve findings (7 P2, 5 P3, plus one positive isolation note) are listed in section 7; they concern disclosure, comparability across providers, statistical independence and one ill-posed sub-score (element, legend swap). None changes a headline number; two of them (EV-02, EV-04) weaken wording on slide 15.
5. The data **cannot rank Sonnet against Opus** (0 discordant tasks of 447; exact 95% upper bound on either error rate 0.67% if tasks were independent, about 2.5% if the 120 base scenarios are the independent unit).

## 2. Method and independence

* Definition taken from `docs/TECHNICAL_EXPLANATION.md` and the docstrings of `dashguard/eval/scoring.py` and `metrics.py`. Code written from scratch in `AUDIT/tools/recompute_metrics.py` (standard library only; run `python3 AUDIT/tools/recompute_metrics.py` from anywhere; it writes `AUDIT/recalculated_results.json`, runs in about 2 seconds).
* Audit scoring: detection 0.4, class 0.2, panel 0.3, element 0.1 (weights renormalised when a component does not apply); `correct` = detection and (clean, or class and panel). Probes: numeric tolerance (abs or rel), COUNT exact, BOOL equal, CHOICE normalised match. Detection positive class = faulty. Classification macro-F1 over true fault types on faulty audits (missed = "none"). Localisation = panel match among faulty audits the model flagged. Clean FPR = clean audits not answered "consistent".
* Failed calls: the tool labels each row `api_error` (error set, no text), `parse_failure` (text but no usable answer) or `ok`. It reports accuracy both with and without `api_error` rows. There are **zero** `api_error` rows in any run, so both are identical. Parse failures are scored wrong and counted separately (8 rows, all Gemini; EV-01).
* Extra checks I added beyond the project's metrics: strict title matching (exact normalised panel title) versus the project's lenient matching; cluster bootstrap over `group_id`; exact McNemar on identical task ids; per-group and per-class breakdowns; macro accuracy over the six audit classes.
* Strict title matching gives the **same correct count as lenient matching in every run**, so no accuracy depends on the scorer's tolerance for extra words around a panel title.
* Limits of independence: the scoring *definition* is the project's, so a flaw in the definition itself is not tested by agreement (see EV-05). Reference answers were not re-derived here (other audit members cover the validator).

## 3. Corrected results table (all runs, recomputed)

`Deck` = "MATCH" means every deck number for that run equals the recomputed value; "not cited" means the deck does not print that run. `vs metrics.json` compares ~120 fields per run and every task in `scores.jsonl`.

| Run (tier, model, condition) | Rows / tasks | Dups | API err | Parse fail | Accuracy k/n | Wilson 95% CI | Audit % | Probe % | Det. P / R / F1 (faulty=pos) | Det. macro-F1 | Clean FPR | FNR | Class macro-F1 | Panel loc. (given flagged) | vs metrics.json | Deck |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| full baseline: always_consistent__image | 296/296 | 0 | 0 | 0 | 86/296 = 29.1% | 24.2-34.5 | 47.4 | 9.7 | - / 0.0 / 0.0 | 0.321 | 0/72 | 80/80 | 0.000 | 0/0 | MATCH | MATCH |
| full baseline: always_faulty_majority_class__image | 296/296 | 0 | 0 | 0 | 38/296 = 12.8% | 9.5-17.1 | 0.0 | 26.4 | 52.6 / 100.0 / 69.0 | 0.345 | 72/72 | 0/80 | 0.067 | 0/80 | MATCH | MATCH |
| full baseline: uniform_random__image | 296/296 | 0 | 0 | 0 | 60/296 = 20.3% | 16.1-25.2 | 22.4 | 18.1 | 53.1 / 53.8 / 53.4 | 0.505 | 38/72 | 37/80 | 0.116 | 0/43 | MATCH | MATCH |
| full haiku-5-5__image | 296/296 | 0 | 0 | 0 | 291/296 = 98.3% | 96.1-99.3 | 98.0 | 98.6 | 100.0 / 96.2 / 98.1 | 0.980 | 0/72 | 3/80 | 0.981 | 77/77 | MATCH | MATCH |
| full haiku-5-5__question_only | 296/296 | 0 | 0 | 0 | 57/296 = 19.3% | 15.2-24.1 | 13.8 | 25.0 | 52.3 / 70.0 / 59.9 | 0.479 | 51/72 | 24/80 | 0.061 | 0/56 | MATCH | MATCH |
| full haiku-5-5__text_layer | 296/296 | 0 | 0 | 0 | 193/296 = 65.2% | 59.6-70.4 | 67.8 | 62.5 | 100.0 / 40.0 / 57.1 | 0.661 | 0/72 | 48/80 | 0.394 | 31/32 | MATCH | MATCH |
| full opus-5-5__image | 296/296 | 0 | 0 | 0 | 296/296 = 100.0% | 98.7-100.0 | 100.0 | 100.0 | 100.0 / 100.0 / 100.0 | 1.000 | 0/72 | 0/80 | 1.000 | 80/80 | MATCH | MATCH |
| full sonnet-5-5__image | 296/296 | 0 | 0 | 0 | 296/296 = 100.0% | 98.7-100.0 | 100.0 | 100.0 | 100.0 / 100.0 / 100.0 | 1.000 | 0/72 | 0/80 | 1.000 | 80/80 | MATCH | MATCH |
| full sonnet-5-5__question_only | 296/296 | 0 | 0 | 0 | 63/296 = 21.3% | 17.0-26.3 | 21.1 | 21.5 | 54.5 / 60.0 / 57.1 | 0.521 | 40/72 | 32/80 | 0.069 | 0/48 | MATCH | MATCH |
| full sonnet-5-5__text_layer | 296/296 | 0 | 0 | 0 | 184/296 = 62.2% | 56.5-67.5 | 52.6 | 72.2 | 65.2 / 72.5 / 68.6 | 0.647 | 31/72 | 22/80 | 0.470 | 39/58 | MATCH | MATCH |
| full gemini-2.5-flash__image | 296/296 | 0 | 0 | 2 | 182/296 = 61.5% | 55.8-66.8 | 27.0 | 97.9 | 53.9 / 95.0 / 68.8 | 0.428 | 65/72 | 4/80 | 0.420 | 35/76 | MATCH | MATCH |
| full gemini-3.1-flash-lite__image | 296/296 | 0 | 0 | 3 | 178/296 = 60.1% | 54.5-65.5 | 26.3 | 95.8 | 52.6 / 100.0 / 69.0 | 0.345 | 72/72 | 0/80 | 0.465 | 40/80 | MATCH | MATCH |
| full llama-4-scout__image | 296/296 | 0 | 0 | 0 | 128/296 = 43.2% | 37.7-48.9 | 4.6 | 84.0 | 53.1 / 96.2 / 68.4 | 0.393 | 68/72 | 3/80 | 0.093 | 6/77 | MATCH | MATCH |
| hard baseline: always_consistent__image | 151/151 | 0 | 0 | 0 | 55/151 = 36.4% | 29.2-44.3 | 46.6 | 14.6 | - / 0.0 / 0.0 | 0.318 | 0/48 | 55/55 | 0.000 | 0/0 | MATCH | not cited |
| hard baseline: always_faulty_majority_class__image | 151/151 | 0 | 0 | 0 | 13/151 = 8.6% | 5.1-14.2 | 0.0 | 27.1 | 53.4 / 100.0 / 69.6 | 0.348 | 48/48 | 0/55 | 0.067 | 0/55 | MATCH | not cited |
| hard baseline: uniform_random__image | 151/151 | 0 | 0 | 0 | 31/151 = 20.5% | 14.9-27.7 | 23.3 | 14.6 | 48.9 / 41.8 / 45.1 | 0.456 | 24/48 | 32/55 | 0.022 | 0/23 | MATCH | not cited |
| hard haiku-5-5__image | 151/151 | 0 | 0 | 0 | 147/151 = 97.4% | 93.4-99.0 | 97.1 | 97.9 | 98.1 / 96.4 / 97.2 | 0.971 | 1/48 | 2/55 | 0.981 | 53/53 | MATCH | MATCH |
| hard haiku-5-5__text_layer | 151/151 | 0 | 0 | 0 | 101/151 = 66.9% | 59.0-73.9 | 67.0 | 66.7 | 100.0 / 38.2 / 55.3 | 0.646 | 0/48 | 34/55 | 0.390 | 21/21 | MATCH | MATCH |
| hard opus-5-5__image | 151/151 | 0 | 0 | 0 | 151/151 = 100.0% | 97.5-100.0 | 100.0 | 100.0 | 100.0 / 100.0 / 100.0 | 1.000 | 0/48 | 0/55 | 1.000 | 55/55 | MATCH | MATCH |
| hard sonnet-5-5__image | 151/151 | 0 | 0 | 0 | 151/151 = 100.0% | 97.5-100.0 | 100.0 | 100.0 | 100.0 / 100.0 / 100.0 | 1.000 | 0/48 | 0/55 | 1.000 | 55/55 | MATCH | MATCH |
| hard sonnet-5-5__text_layer | 151/151 | 0 | 0 | 0 | 88/151 = 58.3% | 50.3-65.8 | 53.4 | 68.8 | 62.3 / 69.1 / 65.5 | 0.605 | 23/48 | 17/55 | 0.519 | 30/38 | MATCH | MATCH |
| hard gemini-2.5-flash__image | 151/151 | 0 | 0 | 0 | 74/151 = 49.0% | 41.2-56.9 | 27.2 | 95.8 | 54.8 / 92.7 / 68.9 | 0.448 | 42/48 | 4/55 | 0.397 | 22/51 | MATCH | MATCH |
| hard gemini-3.1-flash-lite__image | 151/151 | 0 | 0 | 3 | 71/151 = 47.0% | 39.2-55.0 | 23.3 | 97.9 | 52.5 / 96.4 / 67.9 | 0.340 | 48/48 | 2/55 | 0.423 | 24/53 | MATCH | MATCH |

Dataset facts recomputed: standard = 152 audits (80 faulty, 72 clean) + 144 probes from 72 base scenarios and 193 images; hard = 103 audits (55 faulty, **48 clean**) + 48 probes from 48 base scenarios and 118 images. `tasks.jsonl` hash equals `manifest.json` on both tiers (hash is over the concatenated JSON lines).

### 3a. Accuracy per fault type (audits, k/n)

| Run | value | label/geometry | blank | status/threshold | legend swap | clean |
|---|---|---|---|---|---|---|
| full haiku-5-5__image | 15/16 | 15/16 | 16/16 | 15/16 | 16/16 | 72/72 |
| full haiku-5-5__question_only | 0/16 | 0/16 | 0/16 | 0/16 | 0/16 | 21/72 |
| full haiku-5-5__text_layer | 16/16 | 0/16 | 15/16 | 0/16 | 0/16 | 72/72 |
| full opus-5-5__image | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 | 72/72 |
| full sonnet-5-5__image | 16/16 | 16/16 | 16/16 | 16/16 | 16/16 | 72/72 |
| full sonnet-5-5__question_only | 0/16 | 0/16 | 0/16 | 0/16 | 0/16 | 32/72 |
| full sonnet-5-5__text_layer | 16/16 | 0/16 | 16/16 | 7/16 | 0/16 | 41/72 |
| full gemini-2.5-flash__image | 2/16 | 1/16 | 16/16 | 13/16 | 2/16 | 7/72 |
| full gemini-3.1-flash-lite__image | 3/16 | 0/16 | 16/16 | 16/16 | 5/16 | 0/72 |
| full llama-4-scout__image | 2/16 | 0/16 | 1/16 | 0/16 | 0/16 | 4/72 |
| hard haiku-5-5__image | 11/11 | 10/11 | 11/11 | 11/11 | 10/11 | 47/48 |
| hard haiku-5-5__text_layer | 11/11 | 0/11 | 10/11 | 0/11 | 0/11 | 48/48 |
| hard opus-5-5__image | 11/11 | 11/11 | 11/11 | 11/11 | 11/11 | 48/48 |
| hard sonnet-5-5__image | 11/11 | 11/11 | 11/11 | 11/11 | 11/11 | 48/48 |
| hard sonnet-5-5__text_layer | 11/11 | 0/11 | 11/11 | 8/11 | 0/11 | 25/48 |
| hard gemini-2.5-flash__image | 3/11 | 0/11 | 10/11 | 8/11 | 1/11 | 6/48 |
| hard gemini-3.1-flash-lite__image | 3/11 | 0/11 | 10/11 | 11/11 | 0/11 | 0/48 |

Observations that follow from the table: label/geometry and legend swap are 0/16 without the image for Haiku and Sonnet (text layer and question-only), as the deck says. Sonnet with the text layer solves 7/16 status audits but also raises 29 false alarms of type status_threshold_mismatch on the 72 clean dashboards (31 false alarms in total; on the hard tier 21 of 23): see EV-08.

### 3b. Paired comparisons (identical task ids)

| Comparison (same task ids) | n | A only right | B only right | exact McNemar p (2-sided) |
|---|---|---|---|---|
| full: haiku image vs text_layer | 296 | 101 | 3 | 1.85e-26 |
| full: haiku image vs question_only | 296 | 235 | 1 | 4.29e-69 |
| full: haiku text_layer vs question_only | 296 | 144 | 8 | 2.17e-33 |
| full: sonnet image vs text_layer | 296 | 112 | 0 | 3.85e-34 |
| full: sonnet image vs question_only | 296 | 233 | 0 | 1.45e-70 |
| full: sonnet text_layer vs question_only | 296 | 140 | 19 | 5.68e-24 |
| full: haiku vs sonnet (image) | 296 | 0 | 5 | 0.0625 |
| full: sonnet vs opus (image) | 296 | 0 | 0 | 1 |
| full: haiku vs opus (image) | 296 | 0 | 5 | 0.0625 |
| full: haiku vs sonnet (text_layer) | 296 | 40 | 31 | 0.342 |
| hard: haiku image vs text_layer | 151 | 48 | 2 | 2.27e-12 |
| hard: sonnet image vs text_layer | 151 | 63 | 0 | 2.17e-19 |
| hard: haiku vs sonnet (image) | 151 | 0 | 4 | 0.125 |
| hard: sonnet vs opus (image) | 151 | 0 | 0 | 1 |
| hard: haiku vs opus (image) | 151 | 0 | 4 | 0.125 |
| hard: haiku vs sonnet (text_layer) | 151 | 25 | 12 | 0.047 |
| pooled both tiers (447): haiku vs sonnet (image) | 447 | 0 | 9 | 0.00391 |
| pooled both tiers (447): haiku vs opus (image) | 447 | 0 | 9 | 0.00391 |
| pooled both tiers (447): sonnet vs opus (image) | 447 | 0 | 0 | 1 |

### 3c. Uncertainty: task-level Wilson versus cluster bootstrap

Tasks are not independent: 296 standard tasks come from 72 base scenarios (a faulty base, its clean twin, an optional restyled twin and probes share one scenario); 151 hard tasks come from 48. For runs with errors the cluster-aware interval is close to the Wilson interval used in the deck, so the deck intervals for those runs are fine. For 100% runs the bootstrap is degenerate and the issue is the exact bound (EV-04).

| Run | Wilson CI (task-independent) | Cluster-bootstrap CI (resampling group_id) | clusters |
|---|---|---|---|
| full haiku-5-5__image | 96.1-99.3 | 96.8-99.7 | 72 |
| full haiku-5-5__text_layer | 59.6-70.4 | 59.5-70.7 | 72 |
| full opus-5-5__image | 98.7-100.0 | 100.0-100.0 | 72 |
| full sonnet-5-5__image | 98.7-100.0 | 100.0-100.0 | 72 |
| full sonnet-5-5__text_layer | 56.5-67.5 | 55.8-68.6 | 72 |
| full gemini-2.5-flash__image | 55.8-66.8 | 57.5-65.4 | 72 |
| full gemini-3.1-flash-lite__image | 54.5-65.5 | 56.3-63.8 | 72 |
| full llama-4-scout__image | 37.7-48.9 | 39.5-46.8 | 72 |
| hard haiku-5-5__image | 93.4-99.0 | 94.8-99.4 | 48 |
| hard haiku-5-5__text_layer | 59.0-73.9 | 59.2-74.5 | 48 |
| hard opus-5-5__image | 97.5-100.0 | 100.0-100.0 | 48 |
| hard sonnet-5-5__image | 97.5-100.0 | 100.0-100.0 | 48 |
| hard sonnet-5-5__text_layer | 50.3-65.8 | 50.0-66.5 | 48 |
| hard gemini-2.5-flash__image | 41.2-56.9 | 43.0-55.3 | 48 |
| hard gemini-3.1-flash-lite__image | 39.2-55.0 | 41.6-52.7 | 48 |

Pooled Claude image runs over both tiers (447 tasks): Haiku 438/447 (Wilson 96.2-98.9); Sonnet 447/447 and Opus 447/447 (Wilson lower bound 99.1%; one-sided exact upper bound on the error rate 0.67%, rule of three 0.67%). If the 120 base scenarios are the independent unit the bound is 2.5% and the Wilson lower bound for 120/120 is 96.9%.

## 4. Deck and documentation claim check (MATCH / MISMATCH)

Result: **87 transcribed claims and 32 directly read cells, all MATCH, zero MISMATCH.** (A first draft of my checker reported five false mismatches caused by rounding and formatting: "49.0" versus "49", 61.5 rounded half-even to 62 in my own "43 to 61%" check, and string-versus-number comparisons. I fixed the checker, not the data. The deck's "43 to 61%" is correct: Gemini 2.5 Flash is 182/296 = 61.49%.)

Deck cells read from `deck/DashGuard_Bench_Innodata_Template.pptx` (python-pptx) and compared with recomputed values:

| Slide | Deck cell (read from the .pptx) | Deck | Recomputed | Verdict |
|---|---|---|---|---|
| 15 | table[Claude Haiku 5.5][col 1] | 98.3% (96–99) | 98.3% (96–99) | MATCH |
| 15 | table[Claude Haiku 5.5][col 2] | 97.4% (93–99) | 97.4% (93–99) | MATCH |
| 15 | table[Claude Haiku 5.5][col 3] | 65.2% | 65.2% | MATCH |
| 15 | table[Claude Haiku 5.5][col 4] | 19.3% | 19.3% | MATCH |
| 15 | table[Claude Sonnet 5.5][col 1] | 100% (99–100) | 100% (99–100) | MATCH |
| 15 | table[Claude Sonnet 5.5][col 2] | 100% (98–100) | 100% (98–100) | MATCH |
| 15 | table[Claude Sonnet 5.5][col 3] | 62.2% | 62.2% | MATCH |
| 15 | table[Claude Sonnet 5.5][col 4] | 21.3% | 21.3% | MATCH |
| 15 | table[Claude Opus 5.5][col 1] | 100% (99–100) | 100% (99–100) | MATCH |
| 15 | table[Claude Opus 5.5][col 2] | 100% (98–100) | 100% (98–100) | MATCH |
| 15 | table[Claude Opus 5.5][col 3] | – | – | MATCH |
| 15 | table[Claude Opus 5.5][col 4] | – | – | MATCH |
| 15 | table[Gemini 2.5 Flash][col 1] | 61.5% (56–67) | 61.5% (56–67) | MATCH |
| 15 | table[Gemini 2.5 Flash][col 2] | 49.0% (41–57) | 49.0% (41–57) | MATCH |
| 15 | table[Gemini 2.5 Flash][col 3] | – | – | MATCH |
| 15 | table[Gemini 2.5 Flash][col 4] | – | – | MATCH |
| 15 | table[Gemini 3.1 Flash-Lite][col 1] | 60.1% (54–66) | 60.1% (54–66) | MATCH |
| 15 | table[Gemini 3.1 Flash-Lite][col 2] | 47.0% (39–55) | 47.0% (39–55) | MATCH |
| 15 | table[Gemini 3.1 Flash-Lite][col 3] | – | – | MATCH |
| 15 | table[Gemini 3.1 Flash-Lite][col 4] | – | – | MATCH |
| 15 | table[Llama-4-Scout][col 1] | 43.2% (38–49) | 43.2% (38–49) | MATCH |
| 15 | table[Llama-4-Scout][col 2] | not completed | not completed | MATCH |
| 15 | table[Llama-4-Scout][col 3] | – | – | MATCH |
| 15 | table[Llama-4-Scout][col 4] | – | – | MATCH |
| 16 | chart1 series 'Image' | [98.3, 100.0] | [98.3, 100.0] | MATCH |
| 16 | chart1 series 'Text layer only' | [65.2, 62.2] | [65.2, 62.2] | MATCH |
| 16 | chart1 series 'Question only' | [19.3, 21.3] | [19.3, 21.3] | MATCH |
| 16 | chart2 series 'Image' | [95.8, 100.0] | [95.8, 100.0] | MATCH |
| 16 | chart2 series 'Text layer only' | [0.0, 14.6] | [0.0, 14.6] | MATCH |
| 16 | chart2 series 'Question only' | [0.0, 0.0] | [0.0, 0.0] | MATCH |
| 17 | chart series 'Probes: read one value' | [100.0, 100.0, 98.6, 97.9, 95.8, 84.0] | [100.0, 100.0, 98.6, 97.9, 95.8, 84.0] | MATCH |
| 17 | chart series 'Audits: detect, classify, localise' | [100.0, 100.0, 98.0, 27.0, 26.3, 4.6] | [100.0, 100.0, 98.0, 27.0, 26.3, 4.6] | MATCH |

Transcribed claims (slide 15 table and callouts, slide 16 charts and the "0 of 16" claim, slide 17 chart and callouts, plus the docs claims):

| Slide | Claim | Deck | Recomputed | Verdict |
|---|---|---|---|---|
| 15 | Claude Haiku 5.5 standard image accuracy | 98.3 | 98.3 | MATCH |
| 15 | Claude Haiku 5.5 standard image Wilson CI | (96-99) | (96-99) | MATCH |
| 15 | Claude Haiku 5.5 hard image accuracy | 97.4 | 97.4 | MATCH |
| 15 | Claude Haiku 5.5 hard image Wilson CI | (93-99) | (93-99) | MATCH |
| 15 | Claude Haiku 5.5 standard text-layer accuracy | 65.2 | 65.2 | MATCH |
| 15 | Claude Haiku 5.5 standard question-only accuracy | 19.3 | 19.3 | MATCH |
| 15 | Claude Sonnet 5.5 standard image accuracy | 100 | 100 | MATCH |
| 15 | Claude Sonnet 5.5 standard image Wilson CI | (99-100) | (99-100) | MATCH |
| 15 | Claude Sonnet 5.5 hard image accuracy | 100 | 100 | MATCH |
| 15 | Claude Sonnet 5.5 hard image Wilson CI | (98-100) | (98-100) | MATCH |
| 15 | Claude Sonnet 5.5 standard text-layer accuracy | 62.2 | 62.2 | MATCH |
| 15 | Claude Sonnet 5.5 standard question-only accuracy | 21.3 | 21.3 | MATCH |
| 15 | Claude Opus 5.5 standard image accuracy | 100 | 100 | MATCH |
| 15 | Claude Opus 5.5 standard image Wilson CI | (99-100) | (99-100) | MATCH |
| 15 | Claude Opus 5.5 hard image accuracy | 100 | 100 | MATCH |
| 15 | Claude Opus 5.5 hard image Wilson CI | (98-100) | (98-100) | MATCH |
| 15 | Gemini 2.5 Flash standard image accuracy | 61.5 | 61.5 | MATCH |
| 15 | Gemini 2.5 Flash standard image Wilson CI | (56-67) | (56-67) | MATCH |
| 15 | Gemini 2.5 Flash hard image accuracy | 49.0 | 49.0 | MATCH |
| 15 | Gemini 2.5 Flash hard image Wilson CI | (41-57) | (41-57) | MATCH |
| 15 | Gemini 3.1 Flash-Lite standard image accuracy | 60.1 | 60.1 | MATCH |
| 15 | Gemini 3.1 Flash-Lite standard image Wilson CI | (54-66) | (54-66) | MATCH |
| 15 | Gemini 3.1 Flash-Lite hard image accuracy | 47.0 | 47.0 | MATCH |
| 15 | Gemini 3.1 Flash-Lite hard image Wilson CI | (39-55) | (39-55) | MATCH |
| 15 | Llama-4-Scout standard image accuracy | 43.2 | 43.2 | MATCH |
| 15 | Llama-4-Scout standard image Wilson CI | (38-49) | (38-49) | MATCH |
| 15 | Hard text layer Haiku | 66.9 | 66.9 | MATCH |
| 15 | Hard text layer Sonnet | 58.3 | 58.3 | MATCH |
| 15 | standard baseline always consistent | 29 | 29 | MATCH |
| 15 | standard baseline uniform random | 20 | 20 | MATCH |
| 15 | standard baseline always faulty (majority class) | 13 | 13 | MATCH |
| 15 | Sonnet and Opus answer 447 of 447 | 447/447 both | sonnet 447/447, opus 447/447 | MATCH |
| 15 | '0 API errors' footnote (all rows in table) | 0 | 0 | MATCH |
| 15 | '98 to 100% for Claude, 43 to 61% for the others' (standard) | 98-100 / 43-61 | 98-100 / 43-61 | MATCH |
| 16 | left chart: Haiku image (all 296) | 98.3 | 98.3 | MATCH |
| 16 | left chart: Haiku text_layer (all 296) | 65.2 | 65.2 | MATCH |
| 16 | left chart: Haiku question_only (all 296) | 19.3 | 19.3 | MATCH |
| 16 | right chart: Haiku image (48 pixel-only audits) | 95.8 | 95.8 | MATCH |
| 16 | right chart: Haiku text_layer (48 pixel-only audits) | 0.0 | 0.0 | MATCH |
| 16 | right chart: Haiku question_only (48 pixel-only audits) | 0.0 | 0.0 | MATCH |
| 16 | '0 of 16 without the image': Haiku text_layer label_geometry_mismatch | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Haiku question_only label_geometry_mismatch | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Haiku text_layer legend_swap | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Haiku question_only legend_swap | 0/16 | 0/16 | MATCH |
| 16 | left chart: Sonnet image (all 296) | 100.0 | 100.0 | MATCH |
| 16 | left chart: Sonnet text_layer (all 296) | 62.2 | 62.2 | MATCH |
| 16 | left chart: Sonnet question_only (all 296) | 21.3 | 21.3 | MATCH |
| 16 | right chart: Sonnet image (48 pixel-only audits) | 100.0 | 100.0 | MATCH |
| 16 | right chart: Sonnet text_layer (48 pixel-only audits) | 14.6 | 14.6 | MATCH |
| 16 | right chart: Sonnet question_only (48 pixel-only audits) | 0.0 | 0.0 | MATCH |
| 16 | '0 of 16 without the image': Sonnet text_layer label_geometry_mismatch | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Sonnet question_only label_geometry_mismatch | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Sonnet text_layer legend_swap | 0/16 | 0/16 | MATCH |
| 16 | '0 of 16 without the image': Sonnet question_only legend_swap | 0/16 | 0/16 | MATCH |
| 16 | Sonnet text-layer: 7 pixel-only audits solved ('7 of 48 on status lights'), all from status_threshold | 7 of 48 | 7 of 16 status-light audits; 7 of 48 pixel-only | MATCH |
| 17 | Opus 5.5 probe accuracy | 100.0 | 100.0 | MATCH |
| 17 | Opus 5.5 audit accuracy | 100.0 | 100.0 | MATCH |
| 17 | Sonnet 5.5 probe accuracy | 100.0 | 100.0 | MATCH |
| 17 | Sonnet 5.5 audit accuracy | 100.0 | 100.0 | MATCH |
| 17 | Haiku 5.5 probe accuracy | 98.6 | 98.6 | MATCH |
| 17 | Haiku 5.5 audit accuracy | 98.0 | 98.0 | MATCH |
| 17 | Gemini 2.5 Flash probe accuracy | 97.9 | 97.9 | MATCH |
| 17 | Gemini 2.5 Flash audit accuracy | 27.0 | 27.0 | MATCH |
| 17 | Gemini 3.1 Flash-Lite probe accuracy | 95.8 | 95.8 | MATCH |
| 17 | Gemini 3.1 Flash-Lite audit accuracy | 26.3 | 26.3 | MATCH |
| 17 | Llama-4-Scout probe accuracy | 84.0 | 84.0 | MATCH |
| 17 | Llama-4-Scout audit accuracy | 4.6 | 4.6 | MATCH |
| 17 | Gemini 2.5 Flash false alarms of 72 clean | 65 of 72 | 65 of 72 | MATCH |
| 17 | Gemini 3.1 Flash-Lite false alarms of 72 clean | 72 of 72 | 72 of 72 | MATCH |
| 17 | Llama-4-Scout false alarms of 72 clean | 68 of 72 | 68 of 72 | MATCH |
| 17 | 'No Claude image run raises a false alarm on the 72 clean dashboards': Haiku | 0 of 72 | 0 of 72 | MATCH |
| 17 | 'No Claude image run raises a false alarm on the 72 clean dashboards': Sonnet | 0 of 72 | 0 of 72 | MATCH |
| 17 | 'No Claude image run raises a false alarm on the 72 clean dashboards': Opus | 0 of 72 | 0 of 72 | MATCH |
| 17 | Flash-Lite names status_threshold on 64 of 69 false alarms | 64 of 69 | 64 of 69 answered false alarms (+3 unanswered clean audits scored as false alarms) | MATCH |
| 17 | Llama-4-Scout names value_mismatch on all 68 false alarms | 68 of 68 | 68 of 68 | MATCH |
| 17 | Haiku made 9 errors in 447 tasks | 9 in 447 | 9 in 447 | MATCH |
| 17 | 5 of Haiku's errors were faults called consistent | 5 | 5 | MATCH |
| 17 | Sonnet and Opus made no errors | 0 | 0 | MATCH |
| doc | pooled Haiku image 438/447, Wilson 96.2-98.9 | 438/447 (96.2-98.9) | 438/447 (96.2-98.9) | MATCH |
| doc | pooled Sonnet/Opus 447/447 Wilson lower bound 99.1% | 99.1 | 99.1 | MATCH |
| doc | Gemini 2.5 Flash detection macro-F1 (docs: 0.43) and faulty recall >= 0.95 | 0.43 | 0.43 | MATCH |
| doc | Flash-Lite detection macro-F1 (docs: 0.34) and faulty recall >= 0.95 | 0.34 | 0.34 | MATCH |
| doc | Llama-4-Scout detection macro-F1 (docs: 0.39) and faulty recall >= 0.95 | 0.39 | 0.39 | MATCH |
| doc | Gemini 2.5 Flash label_geometry_mismatch (docs: none solves it) | 1/16 | 1/16 | MATCH |
| doc | Flash-Lite label_geometry_mismatch (docs: none solves it) | 0/16 | 0/16 | MATCH |
| doc | Llama-4-Scout label_geometry_mismatch (docs: none solves it) | 0/16 | 0/16 | MATCH |
| doc | hard: Sonnet text layer solves 8/33 pixel-only audits, Haiku 0/33 | 8/33 and 0/33 | 8/33 and 0/33 | MATCH |

Haiku's 9 errors in 447 were also recomputed task by task: 5 missed faults (standard: status, label/geometry, value mismatch; hard: legend swap, label/geometry), 1 false alarm (hard, an invented legend swap) and 3 table_argmax probe errors (2 standard, 1 hard), exactly as `docs/TECHNICAL_EXPLANATION.md` describes.

Two claims match the numbers but are worded in a way a reader can misread (EV-01, EV-08): "Flash-Lite 72 of 72" next to "64 of 69", and "Sonnet on status lights (7 of 48)".

## 5. The 270-task repair: evidence in the artefacts

Claim (deck slide 18, DECLARATIONS.md): the first pass of the Sonnet text-layer and question-only runs lost 116 and 154 tasks to a network failure that was scored as wrong, giving 37.2% and 9.5%; exactly those tasks were re-run, giving 62.2% and 21.3%.

| Check | Sonnet text layer | Sonnet question-only |
|---|---|---|
| rows with timestamps before the repair window | 180 (2026-12-05 00:48-00:52Z) | 142 (04:38-04:41Z) |
| rows written in the repair window (2026-12-05 20:25-20:33Z) | 116 | 154 |
| correct among early rows / 296 (rest wrong, i.e. the first-pass scoring) | 110/296 = 37.2% | 28/296 = 9.5% |
| correct among repaired rows | 74/116 = 63.8% | 35/154 = 22.7% |
| accuracy of the early rows over their own 180 / 142 | 61.1% | 19.7% |
| final | 184/296 = 62.2% | 63/296 = 21.3% |
| `error` field set in final rows | 0 | 0 |

The first-pass figures 37.2% and 9.5% are reproduced to the task, 116 + 154 = 270 matches, and the repaired subset scores like the answered subset (63.8% versus 61.1%; 22.7% versus 19.7%), so there is no sign that the repair re-ran only unfavourable tasks. The repaired runs are consistent with their sibling runs: same prompt hash per task as the Haiku runs (checked), same model id, same settings. Residual weaknesses are in EV-09. The Haiku no-image runs and every image run have a single start time and no repaired rows.

## 6. Provenance, comparability and coverage

Recorded per row: task id, provider, model id, condition, prompt version, prompt SHA-256, temperature, max_tokens, image SHA-256 (image runs), timestamp, latency, input/output tokens, raw text, parsed JSON, parse_ok, error. Recorded per run (`run_meta.json`): provider settings, prompt-template SHA-256, image size, concurrency, first/last start, finish, Python version, counts. All present in all 23 runs.

| Run | model_id | prompt v | template sha256 (8) | temp | max_tokens (row) | image size | first start (UTC) | last start | finished | image sha = blind pack |
|---|---|---|---|---|---|---|---|---|---|---|
| full baseline: always_consistent__image | always_consistent | v1 | 06da7ff5 | 0.0 | {'8192': 296} | [1600, 1000] | 12-05T04:42 | 12-05T04:42 | 12-05T04:42 | n/a |
| full baseline: always_faulty_majority_class__image | always_faulty_majority_class | v1 | 06da7ff5 | 0.0 | {'8192': 296} | [1600, 1000] | 12-05T04:42 | 12-05T04:42 | 12-05T04:42 | n/a |
| full baseline: uniform_random__image | uniform_random | v1 | 06da7ff5 | 0.0 | {'8192': 296} | [1600, 1000] | 12-05T04:42 | 12-05T04:42 | 12-05T04:42 | n/a |
| full haiku-5-5__image | claude-haiku-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | [1600, 1000] | 12-05T00:27 | 12-05T00:27 | 12-05T00:33 | 296 |
| full haiku-5-5__question_only | claude-haiku-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | None | 12-05T00:41 | 12-05T00:41 | 12-05T00:47 | n/a |
| full haiku-5-5__text_layer | claude-haiku-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | None | 12-05T00:34 | 12-05T00:34 | 12-05T00:41 | n/a |
| full opus-5-5__image | claude-opus-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | [1600, 1000] | 12-05T00:41 | 12-05T00:41 | 12-05T00:51 | 296 |
| full sonnet-5-5__image | claude-sonnet-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | [1600, 1000] | 12-05T00:33 | 12-05T00:33 | 12-05T00:41 | 296 |
| full sonnet-5-5__question_only | claude-sonnet-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | None | 12-05T02:40 | 12-05T20:29 | 12-05T20:33 | n/a |
| full sonnet-5-5__text_layer | claude-sonnet-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 296} | None | 12-05T00:48 | 12-05T20:25 | 12-05T20:29 | n/a |
| full gemini-2.5-flash__image | gemini-2.5-flash | v1 | 06da7ff5 | 0.0 | {'8192': 296} | [1600, 1000] | 12-05T19:54 | 12-05T20:14 | 12-05T20:14 | 296 |
| full gemini-3.1-flash-lite__image | gemini-3.1-flash-lite | v1 | 06da7ff5 | 0.0 | {'8192': 296} | [1600, 1000] | 12-05T19:59 | 12-05T20:22 | 12-05T20:23 | 296 |
| full llama-4-scout__image | meta-llama/llama-4-scout | v1 | 06da7ff5 | 0.0 | {'4096': 218, '2048': 78} | [1600, 1000] | 12-05T19:54 | 12-05T19:59 | 12-05T20:03 | 296 |
| hard baseline: always_consistent__image | always_consistent | v1 | 06da7ff5 | 0.0 | {'8192': 151} | [1600, 1000] | 12-05T06:19 | 12-05T06:19 | 12-05T06:19 | n/a |
| hard baseline: always_faulty_majority_class__image | always_faulty_majority_class | v1 | 06da7ff5 | 0.0 | {'8192': 151} | [1600, 1000] | 12-05T06:19 | 12-05T06:19 | 12-05T06:19 | n/a |
| hard baseline: uniform_random__image | uniform_random | v1 | 06da7ff5 | 0.0 | {'8192': 151} | [1600, 1000] | 12-05T06:19 | 12-05T06:19 | 12-05T06:19 | n/a |
| hard haiku-5-5__image | claude-haiku-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 151} | [1600, 1000] | 12-05T05:49 | 12-05T05:49 | 12-05T05:56 | 151 |
| hard haiku-5-5__text_layer | claude-haiku-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 151} | None | 12-05T06:08 | 12-05T06:08 | 12-05T06:14 | n/a |
| hard opus-5-5__image | claude-opus-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 151} | [1600, 1000] | 12-05T06:02 | 12-05T06:02 | 12-05T06:08 | 151 |
| hard sonnet-5-5__image | claude-sonnet-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 151} | [1600, 1000] | 12-05T05:56 | 12-05T05:56 | 12-05T06:02 | 151 |
| hard sonnet-5-5__text_layer | claude-sonnet-5-5 | v1 | 06da7ff5 | -1.0 | {'8192': 151} | None | 12-05T06:14 | 12-05T06:14 | 12-05T06:18 | n/a |
| hard gemini-2.5-flash__image | gemini-2.5-flash | v1 | 06da7ff5 | 0.0 | {'8192': 151} | [1600, 1000] | 12-05T20:14 | 12-05T20:26 | 12-05T20:26 | 151 |
| hard gemini-3.1-flash-lite__image | gemini-3.1-flash-lite | v1 | 06da7ff5 | 0.0 | {'8192': 151} | [1600, 1000] | 12-05T20:23 | 12-05T20:34 | 12-05T20:34 | 151 |

Comparability: within a condition the prompt hash per task is identical across all models (checked for all 5 condition groups: standard image, question-only and text layer; hard image and text layer). Claude runs use the same task ids as the Gemini and Llama runs. What is **not** comparable is the provider protocol (EV-02, EV-03). On disk but **not** in the reported table: `runs/probe` (a 51-task development set; two **mock** runs `mock__mock-vlm`, `mock__mock-text`, labelled mock in run_meta, plus 3 baselines and a 6-task Haiku smoke run) and `runs/demo` (dataset only). They are correctly excluded: no mock run exists under `runs/full/results` or `runs/hard/results`, and no deck number comes from them. The runs the docs say were removed (Llama-4-Scout hard 117/151, Groq Qwen, Mistral 8 rows, GPT-5 Nano) are **not on disk and not in `innodata_pre_audit_20261206.tgz`**; the table's "not completed" and "-" cells are consistent with that, but the exclusion itself is NOT VERIFIED (EV-06).

## 7. Findings

Severity scale: P0 invalidates a major claim; P1 materially weakens a judging criterion or reproducibility; P2 quality or disclosure; P3 optional. **No P0, no P1.**

### EV-01 (P2) Unparseable Gemini replies sit inside the headline false-alarm counts, and the deck does not say so
* Inspected: `responses.jsonl` and recomputed false-alarm labels for the Gemini runs; deck slide 17.
* Expected: "72 of 72" and "64 of 69" refer to the same set. Observed: Flash-Lite's 72 false alarms = 69 answered false alarms + **3 replies that hit the 8,192-token cap and never produced a final JSON** (output_tokens 8,188, text of 25-35 k characters of looping reasoning), scored wrong and, because they are clean audits, counted as false alarms. Gemini 2.5 Flash's 65 = 64 answered + 1 unparsed (replies cut off or malformed, 1,071 and 1,331 tokens). Hard tier: Flash-Lite 3 more unparsed (1 on a clean audit). In total 8 unparsed replies (2 + 3 standard, 3 hard) are scored wrong. The truncated texts begin with `"consistent": false`, so the substance of the false alarm is plausible, but the deck footnote says only "0 API errors" and never mentions parse failures.
* Evidence: `AUDIT/recalculated_results.json` -> `runs[...].metrics.false_alarm_labels`, `parse_failures`; `runs/full/results/gemini__gemini-3.1-flash-lite__image/responses.jsonl` (task ids t6830838ff7, t3b41519c7e, tde9aa987cb).
* Effect on accuracy: at most 3/296 = 1.0 percentage point per run. Correction: add to the slide 15 footnote "8 unparseable Gemini replies (2, 3 standard; 3 hard) are counted wrong; 3 of them are in Flash-Lite's 72 of 72 false alarms (69 answered)".

### EV-02 (P2) "Model families" claim is confounded by the evaluation protocol
* Inspected: run_meta, row-level settings and token counts.
* Observed: Claude runs go through headless Claude Code (default temperature recorded as -1, image via a Read tool turn, Claude Code harness around the prompt); Gemini and Llama go through provider APIs at temperature 0.0 with the image sent directly. Median output tokens on audits: Haiku 1,199, Sonnet 409, Opus 382 versus Gemini 96, Flash-Lite 97, Llama 160; median audit latency 8.8-9.5 s versus 2.2-3.6 s. The visible JSON is only about 90 tokens, so the Claude runs appear to include substantial hidden reasoning (inference from token counts, not verified from the provider). `max_tokens` is 8,192 for Claude and Gemini but 4,096/2,048 for Llama.
* Why it matters: slide 15 says "What it does separate: Model families: 98 to 100% for Claude, 43 to 61% for the others". `docs/TECHNICAL_EXPLANATION.md` says the result "describes this protocol and not a ranking of model families"; the deck is stronger than the doc. The audit gap is dominated by false alarms (65, 72, 68 of 72) which could be due to model, to reasoning budget, or to harness.
* Correction: reword slide 15 to "the models we ran, under different access routes (Claude Code with its default reasoning; Gemini and OpenRouter APIs, temperature 0)"; one sentence is enough.

### EV-03 (P2) Llama-4-Scout run metadata under-reports its settings
* Observed: `run_meta.json` says `max_tokens` 2048 (the last invocation). The rows show **218 rows at 4,096 (19:54-19:58Z) and 78 rows at 2,048 (19:59-20:03Z)**. The run was resumed with a different cap. Largest Llama output is 1,054 tokens, so no reply was truncated and the accuracy is unaffected.
* Correction: record per-row settings as the source of truth (already done) and note the mixed value in `run_meta`/DECLARATIONS; or re-run, not needed. Same pattern in the Sonnet repaired runs (first/last start only).

### EV-04 (P2) Wilson intervals assume independent tasks; the ceiling claim is stated more strongly than the design supports
* Observed: tasks cluster in 72 (standard) and 48 (hard) base scenarios. Table 3c shows cluster-aware intervals are similar to Wilson for runs with errors (so the deck intervals for Haiku, Gemini, Llama are acceptable). For Sonnet and Opus (296/296 and 151/151) the deck prints "(99-100)" and "(98-100)"; with groups as the unit the lower bounds are about 94.9% (72/72) and 92.6% (48/48). The doc line "447/447 ... 95% lower bound 99.1%" is the task-independent value; the group-level value is 96.9%.
* Not an error in arithmetic; the CI semantics are undocumented. Correction: add to the limitations "intervals treat the 296 (151) tasks as independent; they derive from 72 (48) base scenarios; for 100% runs a group-level bound is about 95% (93%)". The conclusion "cannot rank Sonnet and Opus" is unaffected and already stated.

### EV-05 (P2) Element sub-score is ill-posed for legend swap (does not affect `correct`)
* Inspected: `fault.details.swapped_names` in the task records and element hits of Claude runs.
* Observed: a legend swap exchanges **two** series (e.g. `swapped_names: [Rail, Sea]`) but the reference `faulty_element` names only one ("Sea"). A model that names the other swapped series ("Rail") is scored wrong on element although it is equally right. Element accuracy among faulty audits with a named element: Sonnet 42/51, Opus 41/51, Haiku 35/51 (standard); excluding legend swap, Sonnet and Opus are 35/35 and Haiku 33/35 (computed in this audit). All Sonnet/Opus element misses are legend swaps (9 standard, 9 hard; Opus 10 and 10). Consequences: audit `mean_score` of the best models is 0.997 / 0.994 instead of 1.0, and the metrics report "wrong_element" partial-credit rows that are reference artefacts. The headline `correct` ignores element, so Table 3 is unaffected.
* Correction: add the other swapped series to the accepted element set (or drop the element component for legend swap) and rescore; or state the limitation next to the 0.1 weight on slide 14.

### EV-06 (P2) Removed partial runs are not archived
* Observed: the docs list Llama-4-Scout hard (117/151 answered), Groq Qwen3.8-27B, Mistral Small (8 rows) and GPT-5 Nano as attempted and removed from `results/`. They are not on disk and not in the backup tarball (searched file lists). Their exclusion cannot be audited; a reader cannot rule out that results were dropped for being unfavourable (the documented reasons, rate limits and credit exhaustion, are plausible and the omitted models are weaker or unknown).
* Correction: keep the raw partial files under e.g. `runs/<tier>/unreported/` with a README stating why each is excluded (cheap, and strengthens the transparency argument). NOT VERIFIED: the contents and counts of those runs.

### EV-07 (P2) Standard tier is nearly two-theme; complexity is skewed
* Recomputed counts, standard: theme light 142, contrast 141, **dark 7, warm 6**; complexity 1/2/3 = 18/139/139. Hard: themes 36-40 each, complexity 3 only. CLAUDE.md section 4 says theme is randomised so that "a colour shortcut can't win". Per-theme accuracy on the standard tier for dark/warm rests on 6-7 tasks (e.g. Haiku text layer dark 3/7); the invariance and per-theme statements on the standard tier carry little weight, and the 20% "meaningful variation" criterion is better evidenced by the hard tier. Per-domain accuracy is more balanced (112/92/92 standard, 52/51/48 hard).
* Correction: state the theme and complexity distribution next to any per-theme claim; do not rebuild (the frozen set is tied to the runs).

### EV-08 (P3) "Sonnet on status lights (7 of 48)" is ambiguous, and the 7 look like bias, not reading
* The 7 solved audits are 7/16 of the status audits (and 7/48 of the pixel-only audits); the sentence mixes the two denominators. With the text layer Sonnet raised status_threshold_mismatch on 29 of 72 clean dashboards (hard: 21 of 48) and is at 7/16 on real status faults, so its status hits are consistent with a status-fault bias (and the text layer contains no light colours). The deck applies the "a good score can be a bias" caveat to Gemini but not here.
* Correction: write "7 of the 16 status audits (all other pixel-only audits 0 of 32); Sonnet also gave 29 status false alarms on clean dashboards".

### EV-09 (P3) The repair is well corroborated but the original failure records were overwritten
* Original rows with `error: EAI_AGAIN` no longer exist (the resume replaced them), `run_meta` keeps only the first and last start, and Sonnet question-only shows `first_started_at` 02:40Z with the earliest surviving row at 04:38Z (an earlier attempt that left no trace; plausibly the documented usage-limit stop). The failure itself rests on the docs plus the arithmetic in section 5, which is strong.
* Correction: for future repairs, copy the first-pass `responses.jsonl` aside (`responses.first_pass.jsonl`) before resuming.

### EV-10 (P3) Headline accuracy mixes unlike components
* Probes are 48.6% of the standard items and are easy even for weak models (97.9 / 95.8 / 84.0%). Equal-weight accuracy over the six audit classes is **37.0% (Gemini 2.5 Flash), 41.7% (Flash-Lite), 4.1% (Llama)** versus headlines 61.5 / 60.1 / 43.2. 67 of 296 tasks (23%) are labelled text-solvable (16 value-mismatch audits plus 51 probes) and the text layer solves them (Sonnet 67/67). The "no-model baseline 29%" is mostly the 24.3% clean-audit share (72/296): the always-consistent baseline is right on every clean audit. Slide 17 already separates probes from audits, which is the right fix; the table on slide 15 would be more honest with an audit-only column.
* Class balance of audits: 80 faulty (16 per type) versus 72 clean; hard 55 faulty (11 per type) versus 48 clean.

### EV-11 (P3) Statistical separation between Haiku and Sonnet is weak on each tier
* Haiku errors are one-sided in the paired data (Sonnet right on all 5 / 4 tasks Haiku missed): exact McNemar p = 0.0625 (standard), 0.125 (hard), 0.0039 pooled. The deck's "(96-99)" versus "(99-100)" intervals look separated but are not, per tier. The text-layer difference Haiku 65.2 versus Sonnet 62.2 is not significant (p = 0.34); hard-tier p = 0.047. Image versus text layer and image versus question-only are overwhelming (p <= 2.3e-12 in every pair, smallest 1.4e-70).

### EV-12 (P3) Model identifiers are aliases, no resolved version
* Rows carry `claude-haiku-5-5`, `gemini-2.5-flash`, `gemini-3.1-flash-lite`, `meta-llama/llama-4-scout`; the provider-resolved model string (the `claude_cli` code reads it into provider meta) is not stored per row and the Claude Code version appears only inside the binary path (`2.1.336`). I cannot verify what provider snapshot answered. Correction: store `resolved_model` in the row.

### EV-13 (P3) Provider-isolation check (positive, indirect)
* `claude_cli` runs from a fresh temp dir with `--setting-sources local`, empty MCP, Read tool only, custom system prompt. Indirect evidence that no project memory leaked into the prompt: median question-only input is 1,583 tokens (minimum 1,007), far below what an injected `CLAUDE.md` of this project (several thousand tokens) would add; and no user-level `~/.claude/CLAUDE.md` exists now. Whether one existed on 5 Dec is NOT VERIFIED.

## 8. Is the sample size adequate for the claims?

| Claim | Supported? | Why |
|---|---|---|
| Claude models far above the no-image conditions | Yes | n=296 and 151, paired p <= 2.3e-12 in every image-versus-no-image pair; effect 30-80 points |
| Image needed for label/geometry and legend swap | Yes | 0/16 without the image for both models; Wilson upper bound for 0/16 is 19%, so "never solved" means "not solved in 16 tries" |
| Sonnet = Opus | Not distinguishable | 0 discordant of 447; upper bound 0.67% (tasks) to about 2.5% (scenarios); the data cannot rank them (the deck says so) |
| Haiku below Sonnet | Weak per tier, significant pooled | p 0.0625 / 0.125 / 0.0039 |
| Gemini and Llama false-alarm bias | Yes | 65, 72, 68 of 72 and 42, 48 of 48 hard; but protocol confound (EV-02) |
| Per-theme robustness (standard) | No | dark 7, warm 6 tasks |
| 12 probe types and 6 fault types | Per-cell counts 5-18 (probes) and 11-16 (faults) | per-type percentages carry wide intervals; Wilson 0/16 or 16/16 spans about 19 points |

## 9. Not verified

* Reference-answer correctness (not re-derived; validator audited by other members).
* Original EAI_AGAIN failure rows and the removed partial runs (not on disk).
* Model snapshots and Claude Code hidden-reasoning settings (inferred from token counts only).
* Whether the Claude Code memory state on 5 Dec differed from now.
* Live API providers (Anthropic/OpenAI) untested by design; no live calls were made in this audit.
* Human-review status of `human_review/review.csv` (outside this task).

## 10. Reproduce

```
python3 AUDIT/tools/recompute_metrics.py     # writes AUDIT/recalculated_results.json; prints mismatches (currently 0)
python3 AUDIT/tools/check_prompt_hashes.py   # writes AUDIT/tools/prompt_hash_check.json (imports dashguard.eval.prompts only)
```
