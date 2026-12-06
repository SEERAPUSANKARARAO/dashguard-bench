# 05. Visual-reasoning and benchmark-validity audit (requirement (a): "every task requires visual understanding")

Auditor scope: try to FALSIFY the claim that the tasks require the image. Read-only on the repo; no model or API calls; no keys read.
Date of audit: 2026-12-06. All numbers below were recomputed by me from `runs/*/dataset/tasks.jsonl`, `runs/*/dataset/specs/*.json`,
`runs/*/results/*/scores.jsonl` and `responses.jsonl`, and `runs/full/text_layer_pack/questions.jsonl`. Analysis scripts (reproducible, read-only on the repo):
`/tmp/claude-679843673/s/798929582468/scratchpad/visual/a1.py` ... `a8.py`.

I looked at 8 PNGs: full tier `d20261219-label_geometry_mismatch`, `d20261240-status_threshold_mismatch`, `d20261260-legend_swap`, `d20261239-blank_panel`; hard tier `d20261218-label_geometry_mismatch`, `d20261242-legend_swap`, `d20261232-status_threshold_mismatch` (all under `runs/<tier>/dataset/images/`); plus the text layer of several probes. I did not view all 447 tasks. I did not look at the HTML report or the Console UI.

---------------------------------------------------------------------------------------------------

## 1. Verdict in one paragraph

The claim "every task requires the image" is **falsified by the team's own measurements**: 173 of 296 standard tasks (58%) and 92 of 151 hard tasks (61%) are either text-solvable controls (reading, reconciliation, blank-panel, status-rule probes) or clean dashboards that a text-only reader passes by answering "consistent". That is by design and honestly labelled in `tasks.jsonl` (`visual_dependence`), and `docs/TECHNICAL_EXPLANATION.md` section 5 is mostly careful. But the README heading ("Every task needs vision"), the deck wording ("text-only runs collapse", "Remove the picture and accuracy collapses", "(a) Needs the picture") and the `visual`-label confirmation by the validator (296/296 pass) overstate it. The vision-dependent part is real and strong (label-vs-bar and legend swap each score 0 of 54 text-only: 2 models x 27 audits across both tiers), but it is about **41.6% of the standard tasks** (123/296), and 26 of those 123 carry a measurable text/option-order shortcut. Everything the deck needs to be defensible is a re-framing using numbers that already exist; no frozen data has to change.

---------------------------------------------------------------------------------------------------

## 2. Composition of the benchmark (the table the deck should carry)

Group definitions (assigned by me from per-template measured evidence, not from the `visual_dependence` label):

* **V = vision-necessary, text layer at the guess floor**: audit label_geometry, legend_swap, status_threshold; probes line_peak, line_series_colour.
* **V' = vision-by-construction but partly guessable from text/priors**: probes bar_read_value, line_value_at, bar_argmax, bar_compare (values are not printed, but see findings F2 and F9).
* **T = text-solvable controls**: audit value_mismatch and blank_panel; probes read_kpi, table_lookup, table_argmax, table_count_above, status_count, status_colour_of.
* **C = clean controls**: need no vision to be passed by a conservative reader; they measure false alarms.

Counts and measured accuracy (correct = the benchmark's own `correct` flag, from `scores.jsonl`; 0 API errors in all runs used):

| Group | Standard n | Image Haiku / Sonnet / Opus | Text layer Haiku / Sonnet | Question only Haiku / Sonnet |
|---|---|---|---|---|
| V | 64 | 62 / 64 / 64 | **4 / 11** | 5 / 5 |
| V' | 59 | 59 / 59 / 59 | **22 / 31** | 17 / 13 |
| T | 101 | 98 / 101 / 101 | 95 / 101 | 14 / 13 |
| C | 72 | 72 / 72 / 72 | 72 / 41 | 21 / 32 |
| **All** | **296** | 291 / 296 / 296 | 193 / 184 | 57 / 63 |

| Group | Hard n | Image Haiku / Sonnet / Opus | Text layer Haiku / Sonnet |
|---|---|---|---|
| V | 39 | 37 / 39 / 39 | 1 / 10 |
| V' | 20 | 20 / 20 / 20 | 9 / 9 |
| T | 44 | 43 / 44 / 44 | 43 / 44 |
| C | 48 | 47 / 48 / 48 | 48 / 25 |
| **All** | **151** | 147 / 151 / 151 | 101 / 88 |

Pooled over both tiers (n = 447): V 103, V' 79, T 145, C 120. Image: Haiku 99/103 (V), 79/79, 141/145, 119/120 = 438/447; Sonnet and Opus 447/447. Text layer: Haiku 5/103 (4.9%, Wilson 2.1-10.9) on V, Sonnet 21/103 (20.4%, 13.7-29.2).

Share of tasks that are picture-dependent (V + V'): 123/296 = 41.6% (Wilson 36.1-47.2) standard; 59/151 = 39.1% hard. **The hard tier did not increase the vision-dependent share** (text-layer accuracy is the same, 65%/62% standard vs 67%/58% hard).

Where the text-layer accuracy comes from (decomposition of Haiku's 193/296): 72 (clean, default "consistent") + 95 (T) = 167 = 87% of everything it gets right; V and V' contribute 26. Implied ceiling of a trivial deterministic text policy (NOT run, derived by construction): audits 16 + 16 + 72 = 104/152, plus 69 text probes, plus the sorted-chart rank rule (19 of 26, see F2) = 192/296 = 64.9%, essentially the measured Haiku text-layer score (65.2%). So the 62-65% text-layer figures need no "intelligence" to explain.

Haiku's 9 errors in 447 split as V 4, T 4, C 1, V' 0. Four of its nine are slips on text-solvable controls.

How the 98-100% headline should be decomposed: report image accuracy separately on V + V' (the picture-dependent part: Haiku 178/182 = 97.8%, Sonnet and Opus 182/182) and on T + C (controls: Haiku 260/265; Sonnet and Opus 265/265). Say plainly that the picture-dependent subset is **also** saturated for Sonnet and Opus.

---------------------------------------------------------------------------------------------------

## 3. Per-category analysis

Legend: TL = text-layer run (Claude CLI, no image, `runs/*/results/claude_cli__*__text_layer`); QO = question-only run (standard tier only); n per fault type = 16 standard, 11 hard.

### 3.1 Audit fault families

| Category | Needs image? (measured) | TL accuracy Haiku / Sonnet (std n=16; hard n=11) | QO H / S (std) | Visible evidence | Unambiguous / checkable | Main shortcut | Verdict |
|---|---|---|---|---|---|---|---|
| value_mismatch | **No (text control)** | 16/16, 16/16; hard 11/11, 11/11 | 0 / 0 | Yes; three printings, two agree | Yes; majority vote | Fully text-solvable; hard tier (2-5% differences, digit transpositions) is still 11/11 text-only | Text-reasoning control, not proof of vision |
| label_geometry_mismatch | **Yes** | 0/16, 0/16; hard 0/11, 0/11 | 0 / 0 | Yes; Painting bar drawn about 10k vs label 35,245 (std); gap >= 22% of axis (std), 10-14% (hard) | Yes; labels still sum to the printed total | Widget is the only bar chart in 15/16 std specs (class implies panel); on sorted charts a bar breaking the ranking is a pixel cue (still visual) | Strong vision test |
| blank_panel | **Mostly no for a text reader** (labelled "mixed", "Partly" in deck) | 15/16, 16/16; hard 10/11, 11/11 | 0 / 0 | Yes; title kept, body empty; 2-5 evidence widgets (KPI/table) show the data exists | Yes | **No clean dashboard contains an empty panel (0 of 72 base specs, 0 of 48 hard)**, so "empty = faulty" is a perfect shortcut and there is no legitimately-empty distractor | Detection of emptiness, not reasoning about whether content should exist; text-solvable |
| status_threshold_mismatch | **Yes, for detection** | 0/16, **7/16**; hard 0/11, **8/11** | 0 / 0 | Yes; value, rule and glyph all printed; exactly one wrong light per fault spec (19 of 19 std, 12 of 12 hard), no value within 0.2 of a threshold | Yes | Sonnet's 7/16 and 8/11 are a **default guess, not reading**: it named "status" on 53 of 152 standard audits and was right on 7 (precision 13%); P(says status \| truth status) 0.44 vs P(says status \| clean) 0.40. Every status-fault spec has exactly one status panel (16/16 std, 11/11 hard); 68/72 std and 48/48 hard base specs have exactly one | Vision-needed; do not cite Sonnet's 7/16 as partial solvability |
| legend_swap | **Yes** | 0/16, 0/16; hard 0/11, 0/11 | 0 / 0 | Yes; legend swatch vs coloured end labels; hard tier uses the "closest" palette pair (teal vs blue on a dark theme), still legible at 1600x1000 | Panel and class yes; **element is symmetric (F5)** | Every legend-fault spec has exactly one line chart (16/16 std, 11/11 hard); 68/72 std and 48/48 hard base specs have exactly one | Strong vision test |
| clean control | Passed by a text reader that defaults to "consistent" (Haiku 72/72, 48/48); Sonnet TL false-alarms 31/72 and 23/48 | 72/72, 41/72; hard 48/48, 25/48 | 21, 32 /72 | n/a | Yes | Standard tier: dark and warm themes occur **only** in faulty audits (F6) | Measures calibration, not perception |

QO audit accuracy is entirely from clean dashboards: question-only gets 0/80 faulty audits for both models (they name `value_mismatch`, the first-listed type, for almost every flag, and never a correct panel).

### 3.2 The 12 probe templates (standard n in column 2; text layer / question only / image are correct counts)

| Template | n | Label | TL H / S | QO H / S | Image H / S / O | Notes |
|---|---|---|---|---|---|---|
| read_kpi | 10 | text | 8 / 10 | 0 / 0 | 10 / 10 / 10 | Text control |
| table_lookup | 14 | text | 11 / 14 | 0 / 0 | 14 / 14 / 14 | Text control |
| table_argmax | 12 | text | 12 / 12 | 5 / 3 | 10 / 12 / 12 | Text control; Haiku's only image errors here |
| table_count_above | 15 | text | 15 / 15 | 5 / 4 | 15 / 15 / 15 | Text control |
| status_count | 13 | mixed | 13 / 13 | 3 / 6 | 13 / 13 / 13 | Derivable from printed value + rule; answer "1" is 10 of 13 (77% prior) |
| status_colour_of | 5 | mixed | 5 / 5 | 1 / 0 | 5 / 5 / 5 | Text-derivable; **never asked on a status-faulty panel** (good design) |
| bar_read_value | 18 | visual | 4 / 9 | 0 / 2 | 18 / 18 / 18 | Bars rendered "nolabels" (good). Tolerance about 15% of value; "mean of bars" guess alone hits 4/18 |
| bar_argmax | 13 | visual | 4 / 7 | 5 / 4 | 13 / 13 / 13 | **Rank leak via category order and option order (F2)** |
| bar_compare | 13 | visual | 8 / 10 | 10 / 7 | 13 / 13 / 13 | **Rank leak (F2)**; answer "False" is 9 of 13 (69% prior) |
| line_peak | 6 | visual | 1 / 0 | 1 / 0 | 6 / 6 / 6 | At floor |
| line_value_at | 15 | visual | 6 / 5 | 2 / 0 | 15 / 15 / 15 | Tolerance 6% of axis range; "mean of all points" guess alone hits 4/15 |
| line_series_colour | 10 | visual | 3 / 4 | 4 / 5 | 10 / 10 / 10 | Chance 25-33%; no leak seen |

Hard tier (small n): table/KPI/status probes 100% text-solvable (all 22 of 22); bar_read_value TL 1/3, 1/3; bar_argmax 3/8, 2/8; bar_compare 1/4, 2/4; line_value_at **4/5, 4/5** (mean-of-total guess within tolerance, n too small to conclude); line_peak 0/1; line_series_colour 1/5, 2/5.

Generalisation across themes and layouts: Claude is at ceiling in every theme, so the Claude runs cannot show theme sensitivity. Weaker models are noisy (Gemini 2.5 Flash 28.6% on 7 dark standard tasks) but cells are tiny. See F6 and F8 for why the variation is narrower than the deck says.

---------------------------------------------------------------------------------------------------

## 4. Findings

### F1 (P1; becomes P0 if the claim is submitted verbatim). "Every task needs vision" is contradicted by the benchmark's own numbers
* Inspected: `visual_dependence` labels, `FAULT_VISUAL_DEPENDENCE` (`dashguard/models.py:83`), `VISUAL_DEPENDENCE` (`dashguard/tasks/probes.py:32`), text-layer and question-only scores, README, technical doc section 5, three decks.
* Expected (official statement): every task requires visual understanding.
* Observed: 51 text probes + 18 status "mixed" probes + 16 value + 16 blank audits = 101 text-solvable tasks, plus 72 clean = 173/296 (58%) standard; 92/151 (61%) hard. Text-layer Haiku/Sonnet 65.2% / 62.2% standard, 66.9% / 58.3% hard.
* Where the overstatement sits: `README.md:20` ("**Every task needs vision** (official requirement)"), `README.md:38`; `deck/DashGuard_Bench_Innodata_Template.pptx` slides 3 ("text-only runs collapse"), 10 ("(a) Needs the picture ... text-only runs collapse"), 16 (title "Remove the picture and accuracy collapses", left chart shows 65.2 and 62.2 for text layer); `deck/DashGuard_Bench_Final.pptx` slide 10 (same title and chart) and slide 9 callout "Not guessable". Technical doc section 5 and 7 are accurate on audits but section 7's "Without the image the same questions drop to 65% / 62%" does not say that 58% of tasks are text-solvable by design.
* Evidence: `/tmp/claude-679843673/s/798929582468/scratchpad/visual/a8.py` output (composition); `runs/full/results/claude_cli__claude-haiku-5-5__text_layer/scores.jsonl`.
* Correction: see section 5 (exact wording). Report the composition table above and headline vision accuracy on V + V' separately from controls.

### F2 (P1). Rank leak makes bar_argmax / bar_compare partly text-solvable; the validator's `visual_dependence` check cannot see it
* Inspected: bar probe specs, category order, option order, text-layer content (`dashguard/eval/textlayer.py` says rank cannot leak because labels are ordered "by category order, never pixel position", but the category order itself is the left-to-right bar order), `dashguard/validate/checks.py:857-946` (`check_visual_dependence`, tests only whether numbers are printed elsewhere).
* Observed: 29 of 44 standard bar probes are on charts whose bars are sorted descending (bar_argmax 8/13, bar_compare 9/13, bar_read_value 12/18). `bar_argmax` options equal the chart category order in 13/13 standard and 8/8 hard tasks (verified). A fixed rule (tallest = first category, shortest = last; "A taller than B" = A left of B) answers 8/8 and 9/9 sorted-chart tasks correctly and 2 of 4 on unsorted bar_compare, 0 of 5 on unsorted bar_argmax (19/26 total).
* Models track the rule: Sonnet text layer: bar_argmax 7/8 sorted, 0/5 unsorted; bar_compare 8/9 sorted, 2/4 unsorted (all 7 of 7 correct argmax answers are on sorted charts). Haiku question-only (no category list in the prompt, but the options list in chart order): bar_argmax 5/8 sorted, 0/5 unsorted.
* Impact: the 26 standard / 12 hard tasks labelled `visual` carry a shortcut; the "296/296 pass the visual_dependence check" and the "text-layer upper bound shows 0" statements cannot be extended to them. Image accuracy is unaffected (100%).
* Evidence: `scratchpad/visual/a6.py`, `a7.py`; `runs/full/dataset/tasks.jsonl` (probe_type bar_argmax: `answer.options`).
* Correction (no regeneration): report bar_argmax and bar_compare split by sorted / unsorted chart (derivable from existing specs and scores) and mark the sorted subset as "rank-leak-prone"; add to the technical doc one sentence disclosing it. Do not alter the frozen tasks. For a future generator: shuffle option order and avoid sorted bars in probe widgets.

### F3 (P2; P1 if "localisation" is advertised as a model result). Panel localisation is almost free once the class is named
* Observed (from fault records and specs): the faulty widget kind is a deterministic function of fault type: legend_swap always the line chart (16/16 std, 11/11 hard), status always the status panel (16/16, 11/11), label_geometry always a bar chart (16/16, 11/11). The spec contains exactly one status panel and exactly one line chart in 66/72 standard and 48/48 hard base specs; one bar chart in 15/16 standard fault specs (hard: 5/11, two bar charts in 6/11). Picking "the first widget of the canonical kind for the named class" gives panel accuracy 100% (legend), 100% (status), 94% (label, std) / 64% (label, hard); overall 67.5% standard and 60% hard versus a 15% / 12.5% uniform-widget guess. The remaining two classes (value, blank) are text-solvable.
* Consequence: the headline "localisation accuracy" (80/80 for every Claude image run) is class identification plus a lookup of the unique panel. The real localisation test is the **element** (bar category, series, status item), which is only partial credit and not part of `correct`.
* Correction: do not present panel localisation as an independent capability. Say "panel naming is determined by the fault class for three of five families; element-level naming is the harder localisation test (Sonnet/Opus 16/16 on label and status elements, standard)".

### F4 (P2). Sonnet's text-layer "7 of 48" and "8 of 11" on status lights is a guess pattern, and the text-layer prompt invites it
* Observed: confusion matrix for Sonnet text layer, standard: truth status -> says status 7, consistent 8, label 1; truth legend -> says status 10, consistent 5, label 1; truth label -> status 7, consistent 9; clean -> status 29, label 2, consistent 41. The prompt (`dashguard/eval/prompts.py` text_layer preamble) says "The text layer contains no shapes, bar heights, line positions or colours ... If something cannot be determined from text alone, give your best guess", which tells the model which fault types are unobservable.
* The deck note (`deck/build_final.py:409`) says "Sonnet on status lights (7 of 48)"; the correct reading is 7 of 16 status audits (and 7 of 48 pixel-only audits), 8 of 11 on the hard tier (pooled 15/27 = 56%), and not evidence of colour inference.
* Correction: state "Sonnet's non-zero text-layer score on status lights is a default guess (it names 'status' on 53 of 152 audits and is right on 7), and costs it 31 false alarms on 72 clean dashboards."

### F5 (P2). Legend-swap `faulty_element` is symmetric, so the element score is not independently checkable
* Observed: a legend swap exchanges **two** series (`fault.details.swapped_names` e.g. ["Rail", "Sea"]) but `faulty_element` names one ("Sea"). Opus names a member of the swapped pair in 14/16 (std) and 11/11 (hard) but matches the key only 6/16 and 1/11; Sonnet 15/16 and 10/11 in pair vs 7/16 and 2/11; the 10 `wrong_element_on_correct` of Opus in `runs/full/results/claude_cli__claude-opus-5-5__image/metrics.json` are all legend swaps. `correct` is not affected (class and panel only), partial `score` weight 0.1 is.
* Evidence: `runs/full/dataset/tasks.jsonl` legend_swap fault records; `scores.jsonl` of the three Claude image runs; `scratchpad/visual/a5.py` neighbours.
* Correction (analysis only, no task change): re-score or footnote "element accuracy on legend swap accepts either swapped series". If shown anywhere, show "in pair" numbers (std Haiku 5/16, Sonnet 15/16, Opus 14/16).

### F6 (P2). Standard-tier theme and size cues; "4 themes" is effectively 2 plus 13 tasks
* Observed: standard audits by theme: light 70 (34 faulty / 36 clean), contrast 69 (33 / 36), **warm 6 (all faulty)**, **dark 7 (all faulty)**; dark and warm exist only in 13 of the 20 restyled-twin faulty audits (restyled: dark 7, warm 6, light 4, contrast 3), never in clean audits and never in probes (all 144 probes and all base and clean-twin audits are light or contrast). A "warm or dark => faulty" rule is right 13 of 13 times. Standard clean audits include 3- and 4-widget dashboards (6 tasks) that no faulty dashboard shares (smallest faulty has 5 widgets). Manufacturing is 62% faulty vs 45% retail/logistics. The hard tier is balanced (themes 36-40 tasks each, all dashboards 8 widgets).
* Impact: no model result depends on it (the models never see metadata), but `CLAUDE.md` section 4 promises "theme randomised so a colour shortcut can't win", and deck slide 5 says "No colour or layout shortcut wins".
* Correction: soften to "hard tier theme-balanced; standard tier uses restyled twins for invariance testing (13 tasks)". Report invariance only on pairs (already done).

### F7 (P2). blank_panel has no negative control
* Observed: 0 of 72 standard and 0 of 48 hard base (clean) specs contain a blank widget; blank widgets exist only in fault specs. So the task never tests "is this empty panel legitimately empty?", and "reasoning that content should exist" is not required (the evidence widgets are present but unnecessary). Text layer prints the title followed by "(no other text printed in this panel)" so a text reader gets 31/32 with no reasoning.
* Correction: describe it as "empty-panel detection", not "missing-content reasoning". Future: add a legitimate empty state ("No active alerts") as a clean distractor.

### F8 (P2). Layout is heavily templated; tasks are not independent; Wilson CIs over tasks overstate precision
* Observed: 72 scenario clusters in the standard tier (72 `group_id`) and 48 in the hard tier (120 total). Standard: 72 distinct layouts, 20 widget-kind multisets, 66/72 with exactly one status and one line panel. Hard: all 118 specs have 8 widgets and only **2** widget-kind compositions (27 with bar x2 + kpi x3, 21 with bar x1 + kpi x4; all with 1 line, 1 status, 1 table). Each cluster yields a clean twin, a faulty twin, optionally a restyled twin and 2 probes on the same data: the 296 are not independent. Faulty audits are 60 base + 20 restyled (12 + 4 per fault type).
* Impact: 447/447 over 120 clusters has a Wilson lower bound of 96.9% at cluster level (vs 99.1% quoted over tasks). Tasks in the same cluster share data, so a memory-bearing evaluator (e.g. a human reviewer or an agent that keeps context) could cross-reference twins; each current model call is a fresh context, so this does not affect the reported runs.
* Correction: quote cluster counts, cluster-level CI or "447/447 tasks (120 scenarios)", and describe layout variation as "template families", not free layouts.

### F9 (P2). Numeric-estimate probes are guessable to a degree because of generous tolerances
* Observed: tolerance is about 15% of the true value (median; range 8-38% bar, 9-75% line, standard) because it is defined as 6% (std) / 5% (hard) of the axis range. A deterministic "mean of the bars / mean of all points" guess hits bar_read_value 4/18 and line_value_at 4/15 (std), 1/3 and 2/5 (hard); Sonnet text layer reaches 9/18 on bar_read_value (its three answers I inspected were typical-share estimates around total/n; I did not read all 18 explanations); Haiku 4/18. So these "visual" probes are not at the guess floor.
* Impact: modest; image accuracy is 100%. It matters only if the text-layer gap for V' is quoted as "vision-only".
* Correction: say the numeric probes "need pixels to be precise; a text-only estimate lands within tolerance 22-50% of the time".

### F10 (P3). The text layer is an idealised upper bound (already disclosed)
Built from `RenderMeta` (ground-truth text list), grouped by panel, with fixed structural markers such as "(no other text printed in this panel)" that real OCR would not output. Real OCR would score a text-only reader *lower* on blank-panel and table probes. This makes the measured text-layer gap conservative for requirement (a). Disclosed in `docs/TECHNICAL_EXPLANATION.md:140` and deck limits slide. Only Haiku and Sonnet were tested text-only; Opus and non-Claude models were not.

### Positive checks that held up (so the team can say them with confidence)
* Evidence sufficiency: statuses unique and unambiguous (exactly one wrong light in all 31 fault specs, zero elsewhere, minimum |value - threshold| = 0.2 over every status item in both tiers); legend and label faults visible by eye at 1600x1000 in all eight sampled images; label/bar gap >= 22% of axis (standard), 10-14% (hard) so well above the validator's 3x measurement-error floors; evidence widgets present for all blank faults (2-5 each).
* Blind pack: images are opaque file names and the PNG files contain only IHDR/IDAT/IEND chunks (checked all 193 blind PNGs of the full pack), no metadata leak.
* Question-only has no detectable signal beyond priors: audits 0/80 faulty; probes at 31-36/144 vs the always-majority baseline 38/144 and random 26/144; the bool/count priors are explicit (bar_compare "False" 9/13, status_count "1" 10/13).
* Status probes are never placed on a status-faulty panel, so probe answers are not ambiguous.
* `visual_dependence` label for the audit faults is honest: value 16/16 text-solvable, label and legend 0/32 text-solvable per tier.

---------------------------------------------------------------------------------------------------

## 5. Are the deck statements defensible? Exact corrected wording

Deck mapping: the 20-slide Google-template deck is `deck/DashGuard_Bench_Innodata_Template.pptx` (slides 3, 10, 11, 16); the 14-slide final is `deck/DashGuard_Bench_Final.pptx` (slides 3, 9, 10); the 17-slide draft is `deck/DashGuard_Bench_Submission.pptx` (slide 11 carries the same "Remove the picture" title and chart; slide 10 the "Not guessable" callout). All text below is from the PPTX text I extracted. Wording changes belong in `deck/build_final.py` / `deck/build_template_deck.py`, then rerun the build and `render_pdf.py` as the repo notes require.

**"Every fault leaves, in the same image, the evidence needed to identify it." (Template slide 11, Final slide 3): DEFENSIBLE as an evidence-sufficiency claim.** It is backed by the `evidence_sufficiency` check (296/296 standard, 151/151 hard), by the unique-wrong-light check above, and by my visual inspection. Keep it, but do not let it be read as "needs vision": add "Evidence sufficiency is what the validator checks; picture dependence is measured separately".

**"Remove the picture and accuracy collapses" (Template slide 16, Final slide 10): NOT DEFENSIBLE as a title for the left chart** (Haiku 98.3 -> 65.2, Sonnet 100 -> 62.2 text layer; question-only 19-21%). It IS defensible for the right chart (48 pixel-only audits: Haiku 0/48, Sonnet 7/48 text-only; question-only 0/48) and for question-only.
* Replace the title with: **"Remove the picture and the vision-only faults vanish"**.
* Replace the "In plain terms" callout with: "58% of the 296 standard tasks (173) are text-solvable by design: reading and reconciliation controls (101) and clean dashboards (72), which a text-only reader passes by answering 'consistent'. The other 123 tasks (label versus bar height, legend swap, status light, bar and line reading) need the pixels: without the image Haiku solves 26 of 123 (21%) and Sonnet 42 of 123 (34%), against 121 and 123 with it. The pure pixel-only faults (label, legend) score 0/32 text-only for each model, and Haiku also scores 0/16 on status lights; Sonnet's 7 hits on status lights are a default guess."
* Add one honesty note for bars: "On bar charts sorted by value, category order leaks the ranking: bar_argmax and bar_compare are partly text-solvable (Sonnet 17/26 text-only; 15 of 17 on sorted charts)."

**"Vision need is measured, not assumed: text-only runs collapse." (Template slide 3 USP): replace with** "Vision need is measured per task: every task is labelled by evidence type, the 123 picture-dependent tasks score 21-34% without the image (100% with it) and the text-solvable controls are reported separately."

**"(a) Needs the picture: Text-only runs collapse; pixel-only faults score 0 of 16 ..." (Template slide 10): replace with** "(a) Needs the picture: 123 of 296 standard tasks (42%) are picture-dependent, scoring 21-34% text-only; the other 173 are labelled text or clean controls and reported separately (slide 16). Label-versus-bar and legend-swap faults score 0/16 text-only for both models."

**"Not guessable: no-model baselines score 29%, 20%, 13%" (Final slide 9): add** "A text-only reader reaches 62-65% because 58% of tasks are text-solvable controls; the vision-dependent subset is 21-34%." Note also that always-consistent scores 72/152 = 47% on audits alone (29% is over all 296 tasks).

**Table row "Blank panel ... Partly" (Template slide 11, Final slide 3): replace with** "Visible in the pixels; text-solvable (text layer 16/16 Sonnet, 15/16 Haiku)". **Row "Status vs threshold ... Yes": append** "(fault); the 18 status-light probes are text-derivable".

**Speaker note (`deck/build_final.py:409`)** "the only non-zero text-layer result there is Sonnet on status lights (7 of 48)": replace with "7 of the 16 status-light audits (8 of 11 on the hard tier); a default guess, not colour inference".

**`README.md:20`** "**Every task needs vision** (official requirement)": replace with "**Vision need is measured, not assumed** (official requirement): each task carries an evidence label (visual / mixed / text); a text-layer and a question-only run quantify how much is solvable without the image."

---------------------------------------------------------------------------------------------------

## 6. Ceiling effect (Sonnet and Opus 447/447) and defensible extensions

Assessment: the ceiling is real and honestly disclosed (technical doc section 7, deck slides 9 and limits). It also holds **on the picture-dependent subset** (V + V', both tiers pooled: Sonnet and Opus 182/182; Haiku 178/182), so it is not an artefact of the text controls inflating the average. The hard tier did not shift the composition (V + V' share 39% vs 42%) and tightening it further is limited by the validator's 3x-error floor (the team already states this). A defensible framing: this is a **competence gate and a false-alarm/calibration benchmark** (Claude 98-100% and 0/72 false alarms vs Gemini/Llama 43-61% with 65-72 of 72 false alarms), not a ranking benchmark for top models.

Honest, low-risk extensions that do NOT change the frozen dataset (ranked by cost):

1. **Composition and subset reporting** (30 min, no model calls): the section 2 table, V/V'/T/C accuracy per model, cluster-level CIs (447/447 over 120 scenarios: lower bound 96.9%; rule of three about 2.5% per scenario).
2. **Re-scoring analyses from existing responses** (no model calls, label as supplementary): legend-swap element accepting either swapped series; bar_argmax / bar_compare split by sorted vs unsorted chart; probe accuracy excluding the rank-leak-prone subset. None of these touches tasks, images or responses; they change only how existing scores are displayed.
3. **Repeat-run reliability for Haiku** (the only model with errors): 2 more identical runs, report error stability (are the 9 errors the same tasks?). Clearly a variance study, not a new benchmark.
4. **Perceptual robustness sweep on derived images** (needs a small new script, about 1-2 h plus quota): downscale to 50%, JPEG quality 30, greyscale, written to a *separate* results directory and a new condition name, labelled "stress analysis: answers unchanged, evidence margins not re-validated (requirement (b) is not guaranteed under degradation)". Greyscale is informative because status lights carry shape as well as colour, while legend swap is colour-only; a drop on legend-swap would be a clean, new, defensible discriminator. It must not be merged into the headline tables or the frozen-dataset claims.
5. **Prompt-sensitivity for the false-alarm failures** of Gemini / Llama: report as protocol dependence (single prompt, single attempt) rather than adding a second prompt silently.

Not defensible in the remaining hours: regenerating or altering the frozen tasks after model runs; claiming any ordering of Sonnet vs Opus; shrinking margins below the validator floor; hand-editing tasks or answers; adding an LLM judge.

Scientifically stronger extensions for a v2 generator (state as future work, do not claim): multiple status and line panels per dashboard so panel is not implied by class; a legitimate empty-state distractor; unsorted bars and shuffled option lists in probes; theme-balanced restyles of clean and faulty twins; multi-fault dashboards; near-identical swatch pairs; and a held-out text-solvable control set kept separate from the vision-dependent set.

---------------------------------------------------------------------------------------------------

## 7. What I could NOT verify (NOT VERIFIED)

* What image size the Claude Read tool actually passed to the models. The run metadata records the source size (1600x1000, `run_meta.json`) but I could not see whether the tool downscaled it (a long-edge limit below 1600 would shrink every gap by a few percent; the smallest accepted gaps are 15 px (hard) and 30 px (standard), so I expect no effect, but it is unmeasured).
* Text-only and question-only behaviour of Opus and of any non-Claude model (those runs do not exist); my "text-only" statements are for Haiku and Sonnet only.
* Real-OCR behaviour: the text layer is generated from render metadata, so no run measures an actual OCR pipeline. My statement that real OCR would score lower is an inference.
* The 64.9% "trivial text policy" figure is derived by construction from my group counts and the rank rule (19/26), not from an implemented solver.
* Human-review sheets (`runs/*/human_review/review.csv`) and the HTML report / Console were not inspected; I did not view all 447 images, only 8, so visual-sufficiency conclusions beyond those rest on the validator's passing records (`runs/*/dataset/validation`, all 296 and 151 pass) plus structure checks (unique wrong status light, evidence widgets present).
* Whether the evaluated models used any rank prior intentionally. The correlation (7/7 and 8/9 correct on sorted charts, 0/5 and 2/4 on unsorted) is strong but I did not read every explanation.
* The identity of the "slide 11 and 16" in the brief: the quoted statements match the 20-slide template deck (slides 11 and 16) and the 14-slide final deck (slides 3 and 10); I extracted text with python-pptx and did not render the slides.
