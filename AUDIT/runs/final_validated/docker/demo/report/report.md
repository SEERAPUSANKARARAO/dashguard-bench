# DashGuard Bench: can multimodal models tell when a dashboard is wrong?

A synthetic visual task factory that renders business dashboards with controlled content-integrity faults, derives the reference answers from code, validates them independently, and measures whether frontier models can detect, classify and localise the fault.

run: demo | seed: 20261204 | tasks sha256: d5ac7d9330cd | tasks: 51 | real model runs: 0

## Summary

Dashboards are how operations teams decide what to do next. When a number, a bar, a panel or a status light on one of them is wrong, nothing crashes and nothing alerts, so people act on bad information. DashGuard Bench tests whether multimodal models can notice that, using synthetic dashboards where the truth is known by construction.

- **Tasks**: 51 (27 audit + 24 probe, 34 images)
- **Fault families**: 5 + clean (plus clean controls, clean twins, restyled twins)
- **Passed validation**: 51/51 (generated tasks passing every error-level check)
- **Mutants caught**: 100% (537 of 537 deliberately corrupted tasks)
- **Model results**: not yet (no real model run in this directory)

### Evidence in this run

- **Dataset built** [present]: 51 tasks on 34 images from 12 scenarios.
- **Independent validation** [present]: 51 of 51 generated tasks passed all error checks; 51 of 51 shipped tasks have a report.
- **Mutation testing** [present]: 537 of 537 corrupted tasks caught.
- **Reproducibility** [NOT RUN YET]: repro.json not found.
- **Human review** [NOT RUN YET]: No human_review/review.csv.
- **No-model baselines** [present]: always_consistent, always_faulty_majority_class, uniform_random
- **Model runs** [NOT RUN YET]: No real model has been evaluated yet.
- **Vision versus text-only** [NOT RUN YET]: Needs the same model in image, text_layer and question_only conditions.

Green means the evidence exists and is shown below; dashed means it has not been produced for this run yet. A missing piece is never filled in with an estimate.

> **Read this first** No real model has been evaluated in this run, so the model sections show the deterministic baselines only. They are not model results.

How to read the figures: each one has a short caption saying what is plotted and a box saying what it proves. Every figure has a data table underneath, and every interval is a 95% Wilson interval.

## The problem and why errors matter

A dashboard **content-integrity fault** is content that is wrong, missing or inconsistent while the page itself loads fine: a KPI that disagrees with the table total, a bar drawn at the wrong height, a panel that went blank, a status light with the wrong colour, a legend that points at the wrong series.

Why errors matter: an AWS Machine Learning Blog post (2 September 2026) on detecting dashboard content failures at scale with Amazon Bedrock reports **802 content-failure instances in 30 days**, **fewer than 1% of them reported by users**, and detection time cut from **up to 72 hours to under 1 hour** ([source](https://aws.amazon.com/blogs/machine-learning/how-an-aws-team-detects-dashboard-content-failures-at-scale-using-amazon-bedrock/)). Figures are as stated in that post; we did not reproduce its system or data.

Why this tests real visual ability: finding such faults means reading printed numbers, estimating a bar height against gridlines, comparing the same figure across panels, noticing what is missing, checking a colour against a printed rule, and, just as important, saying nothing is wrong when a dashboard is clean.

## How the synthetic dashboards represent the challenge

Each synthetic dashboard is a typed specification rendered to a 1600 x 1000 image. The faults below are injected into the specification by code, so the truth is known exactly. The taxonomy is our own design, inspired by the kind of wrong, missing or inconsistent content the AWS post describes; we do not claim it matches AWS's categories.

*Five fault families and a clean control.*

| Fault family | What it stands for in real dashboards | What we render | Evidence needed |
|---|---|---|---|
| Value mismatch | A stale or mis-joined number: the KPI card, the table total and a chart annotation should show one figure. | The same metric is printed in three places; two agree and one shows a different number. | readable from printed text |
| Label vs bar height | A chart that renders with the wrong scale or data: the label says one thing, the bar shows another. | A number printed on a bar does not match how tall the bar is actually drawn. | needs the picture |
| Blank panel | A failed query or widget: the frame and title render but the content never arrives. | A panel that should hold a chart or table is empty although other panels show its data exists. | text and picture |
| Status vs threshold | An alert-logic bug: a value breaches the printed rule but the light stays green. | A status light has a colour that contradicts its value and the rule printed on the panel. | needs the picture |
| Legend swap | Series mapped to the wrong colours: the legend and the lines tell different stories. | Legend colours are assigned to the wrong series, so the legend disagrees with the line colours. | needs the picture |
| Clean (no fault) | The normal case. Needed to measure false alarms, which cost real attention. | Nothing is wrong. The dashboard is internally consistent (a control, used to measure false alarms). | text and picture |

The three requirements of the challenge and where this report answers them:

| Requirement | How the benchmark meets it | Where to look |
|---|---|---|
| Tasks must require visual understanding | Faults are labelled by evidence type; bar heights, light colours and legend colours cannot be read from printed text. A text-layer condition and a question-only condition test this directly. | Model results: vision versus text-only |
| Enough image evidence to answer | Every fault record names the evidence panels; validators check they exist, are visible and unambiguous. | Dataset gallery and Validation |
| A reliable, independent answer check | Reference answers come from the generation specification; a second code path re-derives them from the rendered pixels and text layer; mutation testing checks the checker. | Validation |

## Dataset

Every scenario (one seeded dashboard) yields several tasks. The **audit** question asks the model to judge the whole dashboard. A **clean twin** (same scenario, fault absent) tests whether the model flags only the faulty one (relevant-change sensitivity). A **restyled twin** (same fault, new theme and font size) tests whether the answer stays stable under changes that should not matter (irrelevant-change invariance). **Probe** questions test one visual capability at a time (read a KPI, estimate an unlabelled bar, name a line colour, count status lights).

- **Tasks**: 51 (27 audit, 24 probe)
- **Images**: 34 (unique rendered dashboards)
- **Scenarios**: 12 (base dashboards, each with twins and probes)
- **Rejected**: 0 (dropped by validation before shipping)

#### Dataset balance

![Task counts: Audit tasks by fault family: Value mismatch 3, Label vs bar height 3, Blank panel 3, Status vs threshold 3, Legend swap 3, Clean (no fault) 12; Tasks by variant: base 36, clean_twin 10, r](figures/dataset_balance.svg)

Task counts along each axis of variation. Clean (no fault) includes the clean twins of faulty scenarios.

**What this proves:** The benchmark is spread over fault families, three business domains and four visual themes, with a range of difficulty, so a model cannot score well by exploiting one fault type, one look or one domain.

| Panel | Category | Tasks |
|---|---|---:|
| Audit tasks by fault family | Value mismatch | 3 |
| Audit tasks by fault family | Label vs bar height | 3 |
| Audit tasks by fault family | Blank panel | 3 |
| Audit tasks by fault family | Status vs threshold | 3 |
| Audit tasks by fault family | Legend swap | 3 |
| Audit tasks by fault family | Clean (no fault) | 12 |
| Tasks by variant | base | 36 |
| Tasks by variant | clean_twin | 10 |
| Tasks by variant | restyled | 5 |
| Tasks by domain | manufacturing | 28 |
| Tasks by domain | retail | 23 |
| Tasks by theme | contrast | 24 |
| Tasks by theme | dark | 3 |
| Tasks by theme | light | 23 |
| Tasks by theme | warm | 1 |
| Tasks by difficulty | 1 | 3 |
| Tasks by difficulty | 2 | 16 |
| Tasks by difficulty | 3 | 12 |
| Tasks by difficulty | 4 | 20 |
| Tasks by family | audit | 27 |
| Tasks by family | probe | 24 |

*Audit tasks by fault family and variant.*

| Audit tasks | base | clean twin | restyled | total |
|---|---:|---:|---:|---:|
| Value mismatch | 2 | 0 | 1 | 3 |
| Label vs bar height | 2 | 0 | 1 | 3 |
| Blank panel | 2 | 0 | 1 | 3 |
| Status vs threshold | 2 | 0 | 1 | 3 |
| Legend swap | 2 | 0 | 1 | 3 |
| Clean (no fault) | 2 | 10 | 0 | 12 |

#### Probe tasks by type and evidence

![Stacked bars: Read a KPI number: readable from text 2; Look up a table cell: readable from text 5; Highest/lowest table row: readable from text 1; Estimate a bar value (no labels): needs the picture 2](figures/probe_types.svg)

Probe questions by capability tested, split by whether the answer can be read from printed text, needs the picture, or both.

**What this proves:** The probe set mixes text-readable controls (reading a KPI, a table cell) with questions that need geometry or colour (unlabelled bars, line peaks, status lights), so each capability is measured on its own.

| Probe type | Readable from text | Needs the picture | Text and picture | Total |
|---|---:|---:|---:|---:|
| Read a KPI number | 2 | 0 | 0 | 2 |
| Look up a table cell | 5 | 0 | 0 | 5 |
| Highest/lowest table row | 1 | 0 | 0 | 1 |
| Estimate a bar value (no labels) | 0 | 2 | 0 | 2 |
| Tallest/shortest bar (no labels) | 0 | 3 | 0 | 3 |
| Compare two bars (no labels) | 0 | 3 | 0 | 3 |
| Peak/low of a line series | 0 | 2 | 0 | 2 |
| Estimate a line value | 0 | 2 | 0 | 2 |
| Colour of a line series | 0 | 3 | 0 | 3 |
| Count status lights of a colour | 0 | 0 | 1 | 1 |

*Meaningful variation: what changes from task to task.*

| Axis of variation | Values present in this dataset |
|---|---|
| Business domain | manufacturing (28), retail (23) |
| Visual theme (palette, contrast) | contrast (24), dark (3), light (23), warm (1) |
| Layout complexity | 1 (6), 2 (45); 3 to 6 panels per dashboard |
| Fault family and location | five families, panel and element chosen by seed |
| Difficulty (1 easiest) | 1 (3), 2 (16), 3 (12), 4 (20) |
| Question type | 10 probe types plus audit |

### Example gallery

One example per fault family, a clean control and a few probes. The model sees the plain image and the question only; the coloured frames here are for the reader: **red** marks the faulty panel, **blue** marks the panels that prove it (or the panel a probe asks about).

#### Value mismatch: audit

Tags: difficulty 3, retail, contrast theme, evidence: readable from printed text

Image: `dataset/images/d20261205-value_mismatch.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** Faulty panel: Net sales split by store (chart annotation): printed “Total: 113,778 USD” but the same metric (Net sales) reads “Total: 169,042 USD” in “Net sales” and “Category breakdown” (a 33% difference).
- **Evidence in the image:** The other two printed copies of the metric (in “Net sales” and “Category breakdown”) agree with each other and disagree with the corrupted one.

#### Label vs bar height: audit

Tags: difficulty 4, retail, light theme, evidence: needs the picture

Image: `dataset/images/d20261207-label_geometry_mismatch.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** Faulty panel: Orders split by store, bar Harbor Mall: printed 11,238 but drawn height about 14,600 (a gap of 22% of the axis range).
- **Evidence in the image:** The bar's top edge can be read against the axis gridlines and does not sit where its printed label says it should.

#### Blank panel: audit

Tags: difficulty 2, retail, contrast theme, evidence: text and picture

Image: `dataset/images/d20261209-blank_panel.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** Faulty panel: Units sold and returns per region (table): the panel is empty (only its frame and title are drawn), although “Units sold”, “Units sold by store” and “Returns over time by daypart” still show the data it should display.
- **Evidence in the image:** The panel frame and title are visible with nothing inside, while “Units sold”, “Units sold by store” and “Returns over time by daypart” still show the underlying data.

#### Status vs threshold: audit

Tags: difficulty 4, retail, light theme, evidence: needs the picture

Image: `dataset/images/d20261211-status_threshold_mismatch.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** Faulty panel: Store return rate status, item Downtown: value 13 % is red under the printed rule (green OK < 6% | amber WARN 6-9% | red ALERT > 9%), but its light is drawn green.
- **Evidence in the image:** The printed value, the threshold rule printed on the panel, and the colour of the light can all be seen together; the colour contradicts the rule.

#### Legend swap: audit

Tags: difficulty 4, retail, contrast theme, evidence: needs the picture

Image: `dataset/images/d20261213-legend_swap.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** Faulty panel: Cancellations trend by daypart: the legend colours of Morning and Afternoon are swapped. The line for Morning is drawn blue but the legend shows Morning as cyan; the line for Afternoon is drawn cyan but the legend shows blue.
- **Evidence in the image:** Each series name is printed at the end of its line in the line's own colour; the legend swatches disagree with those colours.

#### Clean (no fault): audit

Tags: difficulty 3, retail, light theme, evidence: text and picture

Image: `dataset/images/d20261215.png`

- **Question (summary):** Whole-dashboard audit: is it internally consistent? If not, name the fault class, the faulty panel by its printed title and, where it applies, the element.
- **Reference answer:** No fault: the dashboard is internally consistent, so the correct audit answer is “consistent”.
- **Evidence in the image:** Every repeated figure agrees, every bar height matches its printed label, no panel is empty, every status light matches its printed rule, and legend colours match the line colours.

#### Probe: Estimate a bar value (no labels)

Tags: difficulty 4, manufacturing, light theme, evidence: needs the picture

Image: `dataset/images/d20261212-nolabels.png`

- **Question:** The bar chart titled "Production split by product family" shows no value labels. Using its vertical value axis and gridlines, estimate the value of the bar for "Brackets". Answer with a number (in units).
- **Reference answer:** In “Production split by product family”, the bar for “Brackets” is about 5,176 units (accepted within ±600). No labels are printed, so it is read from the axis.
- **Evidence in the image:** Value labels are hidden on this chart, so the answer is read from bar heights against the axis and gridlines.

#### Probe: Colour of a line series

Tags: difficulty 2, retail, contrast theme, evidence: needs the picture

Image: `dataset/images/d20261209-blank_panel.png`

- **Question:** The line chart titled "Returns over time by daypart" prints each series name at the right end of its line, in the same colour as that line. What colour is the line of the series "Evening"?
- **Reference answer:** In “Returns over time by daypart”, the line of the series “Evening” is blue.
- **Evidence in the image:** The series name is printed at the right end of its line in the line's colour.

#### Probe: Look up a table cell

Tags: difficulty 2, manufacturing, contrast theme, evidence: readable from printed text

Image: `dataset/images/d20261206-label_geometry_mismatch.png`

- **Question:** In the table titled "Product family summary", what value is shown in the row "Pumps" under the column "Defect rate (%)"? Answer with the number only (no units, no thousands separators).
- **Reference answer:** In the table “Product family summary”, row “Pumps” under column “Defect rate (%)” shows 1.7.
- **Evidence in the image:** The answer is printed text in the named panel.

> **The exact audit question shown to models with every audit image:** This image is a business operations dashboard. Review it carefully and decide whether its content is internally consistent. A dashboard is faulty if it contains exactly one of these defects: - value_mismatch: The same metric is printed in three places (e.g. KPI card, a table total, a chart annotation). Two agree and one shows a different number. - label_geometry_mismatch: A printed value label on a bar does not match how tall the bar is actually drawn against the axis scale. - blank_panel: A panel that should contain a chart or table is empty, although other panels show that the data exists. - status_threshold_mismatch: A status light colour contradicts the item's value and the threshold rule printed on the panel. - legend_swap: The legend swatch colours are assigned to the wrong series: the legend disagrees with the coloured series names printed at the end of the lines. If no defect is present, the dashboard is consistent. Identify the faulty panel by its exact printed title and, if applicable, the specific element (bar category, series, table row or status item name).

## Validation evidence

Reference answers are not trusted just because the generator wrote them. A second, independent code path re-derives each answer from what was actually drawn, and a mutation test checks that this second path really catches errors.

**Independence.** Generation side: a seeded specification, a code-injected fault with a fault record, and a reference answer derived by deterministic Python. Validation side: the renderer's text layer and measured pixels are used to re-derive the answer without the specification's truth, and disagreements reject the task; mutation testing checks the validator. Evaluated models only see the image and the question.

#### Validation checks: pass rate per check

![Validation pass rate per check: answer_format 100%; blind_safety 100%; evidence_sufficiency 100%; image_integrity 100%; layout_legibility 100%; meta_consistency 100%; pixel_rederivation 100%; spec_val](figures/validation_checks.svg)

For each independent check, the share of the 51 generated tasks that passed it. Tasks failing an error-level check are rejected.

**What this proves:** 51 of 51 generated tasks passed every error-level check; the shipped dataset contains only those. Checks below 100% show what the validators actually catch.

| Check | Evaluated | Passed | Failed (error) | Failed (warn) | Pass rate [95% CI] |
|---|---:|---:|---:|---:|---:|
| answer_format | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| blind_safety | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| evidence_sufficiency | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| image_integrity | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| layout_legibility | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| meta_consistency | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| pixel_rederivation | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| spec_valid | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| text_layer_rederivation | 51 | 51 | 0 | 0 | 100.0% [93–100] |
| visual_dependence | 51 | 51 | 0 | 0 | 100.0% [93–100] |

Per-check results cover all 51 generated tasks, including those that were rejected. Accepted tasks in the dataset: 51.

rejected.json is absent: no task was rejected and no build error occurred.

### Mutation testing: does the validator notice corrupted tasks?

#### Mutation catch rate by corruption kind

![Mutation catch rate by kind: answer_swapped_with_other_task 100%; audit_clean_labelled_faulty 100%; audit_consistent_flag_flipped 100%; audit_faulty_labelled_clean 100%; audit_wrong_fault_type 100%; a](figures/mutation_catch.svg)

Each mutant is a task deliberately corrupted (wrong answer, wrong panel, swapped image, tampered fault record ...). Overall 537 of 537 caught (100.0%, 95% CI 99–100%).

**What this proves:** The validator is not a rubber stamp: it rejects corrupted tasks of every kind listed. Any survivor below is a blind spot we report rather than hide.

| Mutation kind | Mutants | Caught | Survived |
|---|---:|---:|---:|
| answer_swapped_with_other_task | 30 | 30 | 0 |
| audit_clean_labelled_faulty | 12 | 12 | 0 |
| audit_consistent_flag_flipped | 27 | 27 | 0 |
| audit_faulty_labelled_clean | 15 | 15 | 0 |
| audit_wrong_fault_type | 15 | 15 | 0 |
| audit_wrong_fault_type_record_consistent | 15 | 15 | 0 |
| audit_wrong_faulty_element | 9 | 9 | 0 |
| audit_wrong_faulty_widget | 15 | 15 | 0 |
| audit_wrong_widget_record_consistent | 15 | 15 | 0 |
| blank_target_panel | 12 | 12 | 0 |
| bool_flipped | 3 | 3 | 0 |
| choice_wrong_option | 9 | 9 | 0 |
| count_wrong | 1 | 1 | 0 |
| duplicate_label | 10 | 10 | 0 |
| duplicate_tied_probe | 9 | 9 | 0 |
| fault_magnitude_below_threshold | 6 | 6 | 0 |
| fault_record_changed | 23 | 23 | 0 |
| fault_removed_from_image | 10 | 10 | 0 |
| image_swapped_other_spec | 30 | 30 | 0 |
| image_swapped_other_spec_hashfixed | 30 | 30 | 0 |
| meta_text_tampered | 30 | 30 | 0 |
| missed_fault[blank_panel] | 12 | 12 | 0 |
| missed_fault[label_geometry_mismatch] | 12 | 12 | 0 |
| missed_fault[legend_swap] | 10 | 10 | 0 |
| missed_fault[status_threshold_mismatch] | 10 | 10 | 0 |
| missed_fault[value_mismatch] | 12 | 12 | 0 |
| number_wrong_beyond_tolerance | 11 | 11 | 0 |
| pixel_tamper | 30 | 30 | 0 |
| pixel_tamper_hashfixed | 30 | 30 | 0 |
| question_title_renamed_nonexistent | 24 | 24 | 0 |
| spec_tamper_after_render | 30 | 30 | 0 |
| spec_tamper_after_render_hashfixed | 30 | 30 | 0 |

No mutant survived.

> **NOT RUN YET: Seed reproducibility.** repro.json not found: the same-seed rebuild comparison has not been run. Run: `python -m dashguard repro --out RUN`

> **NOT RUN YET: Human review.** No human_review/review.csv: no manual check of a sample is part of this run yet. Run: `python -m dashguard review-sheet --out RUN --n 60`

## Model results

> **No real model yet** Only deterministic no-model baselines have been scored. They show the floor a trivial strategy reaches; they are not model results.

Scoring is deterministic string and number comparison against the hidden reference answer; no model judges another model. An audit answer counts as correct when it flags the fault **and** names the right fault class **and** the right panel (a wrong element name is tracked separately). Baselines are no-model reference rows.

### Leaderboard

*Leaderboard (image condition). Cells: rate [95% Wilson interval]. Models first, no-model baselines as reference rows.*

| Run | Tasks scored | Overall | Audit | Probe | Detection macro-F1 | Clean false alarms | Names right panel |
|---|---:|---:|---:|---:|---:|---:|---:|
| always says consistent (baseline) | 51 | 31% [20–45] | 44% [28–63] | 17% [7–36] | 31% | 0% [0–24] | n/a |
| always faulty (majority class) (baseline) | 51 | 20% [11–32] | 0% [0–12] | 42% [24–61] | 36% | 100% [76–100] | 0% [0–20] |
| uniform random (baseline) | 51 | 12% [6–23] | 15% [6–32] | 8% [2–26] | 40% | 67% [39–86] | 0% [0–35] |

*Clean false alarms = clean dashboards not answered 'consistent' (lower is better). Names right panel = among faulty dashboards the model flagged. Sensitivity, invariance and n per cell are in the data tables below.*

#### Accuracy with 95% intervals

![Accuracy with 95% intervals. All tasks / overall: always says consistent (baseline) 31%, always faulty (majority class) (baseline) 20%, uniform random (baseline) 12%; Audit tasks (whole dashboard) / a](figures/leaderboard.svg)

Share of tasks answered correctly, with a Wilson 95% interval; models in blue, no-model baselines in gray.

**What this proves:** Where an interval does not overlap a baseline's, the model is doing something a trivial strategy cannot; where two intervals overlap, the data do not separate those two runs.

| Run | All tasks | Audit | Probe |
|---|---|---|---|
| always says consistent (baseline) | 31% [20–45] n=51 | 44% [28–63] n=27 | 17% [7–36] n=24 |
| always faulty (majority class) (baseline) | 20% [11–32] n=51 | 0% [0–12] n=27 | 42% [24–61] n=24 |
| uniform random (baseline) | 12% [6–23] n=51 | 15% [6–32] n=27 | 8% [2–26] n=24 |

### Where each model succeeds and fails

#### Accuracy by fault family

![Accuracy heatmap. Value mismatch: always says consistent (baseline) 0%, always faulty (majority class) (baseline) 0%, uniform random (baseline) 0%; Label vs bar height: always says consistent (baselin](figures/heat_fault_type.svg)

Audit accuracy for each fault family; the last row is the clean control (correct = answered 'consistent').

**What this proves:** Fault families are not equally hard: a model strong on printed-number faults can still fail on faults that only show in geometry or colour, and the clean row shows whether it over-reports.

| Category | always says consistent (baseline) | always faulty (majority class) (baseline) | uniform random (baseline) |
|---|---|---|---|
| Value mismatch | 0% [0–56] n=3 | 0% [0–56] n=3 | 0% [0–56] n=3 |
| Label vs bar height | 0% [0–56] n=3 | 0% [0–56] n=3 | 0% [0–56] n=3 |
| Blank panel | 0% [0–56] n=3 | 0% [0–56] n=3 | 0% [0–56] n=3 |
| Status vs threshold | 0% [0–56] n=3 | 0% [0–56] n=3 | 0% [0–56] n=3 |
| Legend swap | 0% [0–56] n=3 | 0% [0–56] n=3 | 0% [0–56] n=3 |
| Clean (no fault) | 100% [76–100] n=12 | 0% [0–24] n=12 | 33% [14–61] n=12 |

#### Accuracy by probe type

![Accuracy heatmap. Read a KPI number: always says consistent (baseline) 0%, always faulty (majority class) (baseline) 0%, uniform random (baseline) 0%; Look up a table cell: always says consistent (bas](figures/heat_probe_type.svg)

Accuracy on each single-capability question type.

**What this proves:** Single-skill probes separate reading printed text (usually easy) from estimating geometry and colours (usually harder).

| Category | always says consistent (baseline) | always faulty (majority class) (baseline) | uniform random (baseline) |
|---|---|---|---|
| Read a KPI number | 0% [0–66] n=2 | 0% [0–66] n=2 | 0% [0–66] n=2 |
| Look up a table cell | 0% [0–43] n=5 | 20% [4–62] n=5 | 0% [0–43] n=5 |
| Highest/lowest table row | 0% [0–79] n=1 | 0% [0–79] n=1 | 0% [0–79] n=1 |
| Estimate a bar value (no labels) | 0% [0–66] n=2 | 0% [0–66] n=2 | 0% [0–66] n=2 |
| Tallest/shortest bar (no labels) | 67% [21–94] n=3 | 100% [44–100] n=3 | 0% [0–56] n=3 |
| Compare two bars (no labels) | 0% [0–56] n=3 | 100% [44–100] n=3 | 0% [0–56] n=3 |
| Peak/low of a line series | 50% [9–91] n=2 | 50% [9–91] n=2 | 0% [0–66] n=2 |
| Estimate a line value | 0% [0–66] n=2 | 0% [0–66] n=2 | 0% [0–66] n=2 |
| Colour of a line series | 33% [6–79] n=3 | 33% [6–79] n=3 | 33% [6–79] n=3 |
| Count status lights of a colour | 0% [0–79] n=1 | 100% [21–100] n=1 | 100% [21–100] n=1 |

#### Strengths and weaknesses profile by capability

![Accuracy heatmap. Text reading: always says consistent (baseline) 24%, always faulty (majority class) (baseline) 6%, uniform random (baseline) 6%; Table lookup: always says consistent (baseline) 0%, a](figures/heat_capability.svg)

Accuracy over all tasks tagged with each capability (a task can carry several tags).

**What this proves:** This is the per-model strengths and weaknesses profile: read down a column to see which visual capabilities that model has and lacks.

| Category | always says consistent (baseline) | always faulty (majority class) (baseline) | uniform random (baseline) |
|---|---|---|---|
| Text reading | 24% [10–47] n=17 | 6% [1–27] n=17 | 6% [1–27] n=17 |
| Table lookup | 0% [0–39] n=6 | 17% [3–56] n=6 | 0% [0–39] n=6 |
| Bar height estimation | 31% [13–58] n=13 | 46% [23–71] n=13 | 8% [1–33] n=13 |
| Line trend reading | 33% [12–65] n=9 | 11% [2–43] n=9 | 11% [2–43] n=9 |
| Legend colour mapping | 50% [24–76] n=10 | 10% [2–40] n=10 | 30% [11–60] n=10 |
| Status colour reading | 50% [22–78] n=8 | 12% [2–47] n=8 | 38% [14–69] n=8 |
| Cross-widget reconciliation | 50% [25–75] n=12 | 0% [0–24] n=12 | 8% [1–35] n=12 |
| Label vs geometry | 57% [25–84] n=7 | 0% [0–35] n=7 | 29% [8–64] n=7 |
| Missing-content detection | 57% [25–84] n=7 | 0% [0–35] n=7 | 14% [3–51] n=7 |
| Counting | 0% [0–79] n=1 | 100% [21–100] n=1 | 100% [21–100] n=1 |
| Comparison | 29% [8–64] n=7 | 86% [49–97] n=7 | 0% [0–35] n=7 |

### Detection: is the dashboard faulty at all?

#### Detection precision, recall and F1

![Detection precision, recall and F1. Detecting faulty dashboards (positive class = faulty) / precision: always faulty (majority class) (baseline) 56%, uniform random (baseline) 47%; Detecting faulty da](figures/detection_prf.svg)

Treating 'faulty' as the positive class on audit tasks: how many flagged dashboards were really faulty (precision), and how many faulty dashboards were flagged (recall). A missing marker means the measure is undefined (for example precision when nothing was flagged).

**What this proves:** High recall with low precision means a model cries wolf; high precision with low recall means it misses faults. Both are needed for a monitoring tool people will trust.

| Run | TP | FP | FN | TN | Precision | Recall | F1 (faulty) | Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| always says consistent (baseline) | 0 | 0 | 15 | 12 | n/a | 0% | 0% | 31% |
| always faulty (majority class) (baseline) | 15 | 12 | 0 | 0 | 56% | 100% | 71% | 36% |
| uniform random (baseline) | 7 | 8 | 8 | 4 | 47% | 47% | 47% | 40% |

### Trustworthiness: false alarms, localisation, sensitivity, invariance

#### False alarms, localisation, sensitivity and invariance

![Behaviour measures with 95% intervals. Clean false alarms
(lower is better) / Clean false alarms
(lower is better): always says consistent (baseline) 0%, always faulty (majority class) (baseline) 100%](figures/behaviour.svg)

Four behaviours beyond plain accuracy. Sensitivity pairs a faulty dashboard with its clean twin; invariance pairs a dashboard with a restyled copy that has the same content.

**What this proves:** A model that really inspects content flags the faulty dashboard, stays quiet on its clean twin, and gives the same answer when only the theme changes. Strategies that guess, or key on style, show up as low sensitivity or low invariance.

| Run | Clean false alarms | Localisation (given detected) | Localisation (of all faulty) | Sensitivity | Invariance |
|---|---|---|---|---|---|
| always says consistent (baseline) | 0% [0–24] n=12 | n/a | 0% [0–20] n=15 | 0% [0–28] n=10 | 100% [57–100] n=5 |
| always faulty (majority class) (baseline) | 100% [76–100] n=12 | 0% [0–20] n=15 | 0% [0–20] n=15 | 0% [0–28] n=10 | 100% [57–100] n=5 |
| uniform random (baseline) | 67% [39–86] n=12 | 0% [0–35] n=7 | 0% [0–20] n=15 | 20% [6–51] n=10 | 40% [12–77] n=5 |

### What kind of mistakes?

#### Error categories

![Stacked bars: always says consistent (baseline): Missed fault 15, Wrong probe answer 20; always faulty (majority class) (baseline): False alarm (clean flagged faulty) 12, Right panel area, wrong fault](figures/error_categories.svg)

Every incorrect response falls into exactly one category. Bars are shares of that run's errors; the number at the end is its error count.

**What this proves:** The mix of mistakes says what to fix: missed faults mean weak inspection, false alarms mean over-reporting, wrong panel or class mean the model noticed something but could not pin it down.

| Run | Errors | False alarm (clean flagged faulty) | Missed fault | Right panel area, wrong fault class | Wrong panel named | Wrong probe answer | Unusable answer format | No answer (empty or API error) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| always says consistent (baseline) | 35 | 0 | 15 | 0 | 0 | 20 | 0 | 0 |
| always faulty (majority class) (baseline) | 41 | 12 | 0 | 12 | 3 | 14 | 0 | 0 |
| uniform random (baseline) | 45 | 8 | 8 | 7 | 0 | 22 | 0 | 0 |

### Does accuracy fall as tasks get harder?

#### Accuracy by task difficulty

![Accuracy by difficulty. always says consistent (baseline): d1 0%, d2 25%, d3 50%, d4 30%; always faulty (majority class) (baseline): d1 0%, d2 31%, d3 25%, d4 10%; uniform random (baseline): d1 0%, d2](figures/difficulty_curve.svg)

Accuracy at each difficulty level (derived from fault visibility, density and capability), with the 95% interval as a shaded band.

**What this proves:** If the benchmark difficulty labels mean anything, accuracy should trend down as they rise. Wide bands mean few tasks at that level.

| Run | difficulty 1 | difficulty 2 | difficulty 3 | difficulty 4 |
|---|---|---|---|---|
| always says consistent (baseline) | 0% [0–56] n=3 | 25% [10–49] n=16 | 50% [25–75] n=12 | 30% [15–52] n=20 |
| always faulty (majority class) (baseline) | 0% [0–56] n=3 | 31% [14–56] n=16 | 25% [9–53] n=12 | 10% [3–30] n=20 |
| uniform random (baseline) | 0% [0–56] n=3 | 12% [3–36] n=16 | 8% [1–35] n=12 | 15% [5–36] n=20 |

### Do the tasks need vision? Image versus text layer versus question only

Three conditions run the same questions: **image** (picture plus question), **text layer** (no picture; the dashboard's printed text in reading order, an upper bound for what OCR could extract) and **question only** (nothing but the question). If faults labelled 'needs the picture' are solved only with the image, the benchmark requires vision.

> **NOT RUN YET: Vision versus text-only.** Needs the same model run in the image condition and at least one of text_layer / question_only. Real model runs present: none. Run: `python -m dashguard eval --out RUN --provider <p> --model <id> --condition text_layer   (and --condition question_only)`

## Findings

Every sentence below is generated from the numbers in this run by a fixed template, with its own n and 95% interval. When two intervals overlap the sentence says so and claims no difference. Nothing here is hand-written interpretation.

### Benchmark quality

- 51 of 51 generated tasks passed every error-level validation check (100%, 95% CI 93–100%); the rest were rejected, not shipped.
- The validators caught 537 of 537 deliberately corrupted tasks (100%, 95% CI 99–100%); 0 mutant(s) survived and are listed.

### Baselines

- The no-model baseline always says consistent scored 31% (16/51, 95% CI 20–45%) overall; it detected 0% of faulty dashboards.
- The no-model baseline always faulty (majority class) scored 20% (10/51, 95% CI 11–32%) overall; it detected 100% of faulty dashboards.
- The no-model baseline uniform random scored 12% (6/51, 95% CI 6–23%) overall; it detected 47% of faulty dashboards.

## Limitations, scope and reproduction

- **Static synthetic images.** The dashboards are rendered from specifications, not captured from live BI tools. Real dashboards have more fonts, densities and rendering quirks; synthetic-to-real transfer is not tested here.
- **Five fault families plus a clean control.** Staleness, unit and axis-truncation faults are not covered.
- **Model variability.** Through the API providers temperature 0 is requested but not always honoured or accepted; through the Claude Code route (`claude_cli`) temperature cannot be set at all (provider default, recorded as -1). Results are a snapshot at the run date with one fixed prompt version, one attempt per task and no per-model tuning, so run-to-run variance is not measured and repeating a run can change a few answers.
- **The text layer is an upper bound for text-only OCR.** It contains the exact printed strings in reading order; real OCR would be noisier. So the measured image-versus-text gap is conservative.
- **Sample sizes.** Many cells hold few tasks, so intervals are wide; differences smaller than the intervals are not claimed.
- **Answer key risk.** The key comes from the generator; independent re-derivation, mutation testing and (when present) human review reduce, but do not eliminate, the chance of a wrong reference answer.
- **Leaky probes are labelled.** When a probe's answer could also be read from printed text elsewhere, it is labelled 'text and picture', not 'needs the picture'.

### Reproduce this report

```
RUN=<this run directory>
python -m dashguard build --out $RUN                 # seeded, deterministic dataset + validation
python -m dashguard mutation --out $RUN              # mutation testing of the validators
python -m dashguard review-sheet --out $RUN --n 60   # human-review sample
python -m dashguard repro --out $RUN                  # rebuild from the manifest and compare hashes
python -m dashguard baselines --out $RUN             # no-model reference rows
python -m dashguard eval --out $RUN --provider <anthropic|openai|gemini|file> --model <id>
python -m dashguard eval --out $RUN --provider <p> --model <id> --condition text_layer
python -m dashguard eval --out $RUN --provider <p> --model <id> --condition question_only
python -m dashguard report --out $RUN                # this report
streamlit run app/streamlit_app.py -- --run $RUN     # interactive browser
```

## Declarations

*Every evaluated run in this report, from run_meta.json and responses.jsonl. Provider `file` means answers were collected outside this process and imported.*

| Model id | Provider | Condition | Prompt | Temperature | Image size | Run date (UTC) | Tasks |
|---|---|---|---|---|---|---|---:|
| always_consistent (baseline, no model) | baseline:always_consistent | image | v1 | asked 0.0, recorded 0 | 1600x1000 | 2026-12-06 | 51 |
| always_faulty_majority_class (baseline, no model) | baseline:always_faulty_majority_class | image | v1 | asked 0.0, recorded 0 | 1600x1000 | 2026-12-06 | 51 |
| uniform_random (baseline, no model) | baseline:uniform_random | image | v1 | asked 0.0, recorded 0 | 1600x1000 | 2026-12-06 | 51 |

| Tool | Version used for the dataset build |
|---|---|
| Python | 3.11.18 |
| matplotlib (rendering, figures) | 3.11.2 |
| numpy | 2.4.6 |
| pydantic | 2.14.4 |
| platform | Linux-7.0.0-42-generic-x86_64-with-glibc2.41 |

- **Claude Code was used to develop the pipeline** (generators, renderer, validators, evaluation harness, this report and the demo app).
- In the version that produced this report, reference answers, validation and scoring are deterministic code, and question wording comes from fixed templates; no language model writes or judges reference answers.
- Models listed above are the only ones evaluated. Keys are read from environment variables and are never stored in outputs.

## Appendix: mock runs

> **MOCK RUNS: pipeline plumbing check only, not model results**

These runs come from a synthetic responder that reads the hidden answers to simulate a model. They exist to check that run, score and report plumbing work. They are excluded from every leaderboard, figure and finding above.

| Mock run | Tasks scored | Overall accuracy (synthetic) |
|---|---:|---:|
| mock-vlm | 51 | 63% |

---
Generated by `python -m dashguard report`. Every number on this page is read from the run directory; nothing is typed in by hand. Mock runs, if any, appear only in the labelled appendix.
