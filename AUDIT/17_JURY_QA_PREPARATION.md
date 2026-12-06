# 17. Jury Q&A preparation

Answers are written to be said aloud in under a minute, each with the evidence behind it and the limit to concede. Numbers are from the final deck and `14_PRESENTATION_CLAIM_TRACEABILITY.md`. Where an answer would claim more than the evidence supports, it is not given.

## A. Validity and the three required properties

**Q1. "A dashboard of printed numbers can be solved by OCR plus a text model. Is this really visual?"**
Partly, and we measured exactly how much. 48 of the 152 standard audits are pixel-only (bar height against its label, legend swap, status light against its rule). Without the image they score 0 to 15% (Haiku 0, Sonnet 7 of 48) against 96 to 100% with it, and the question alone scores 0. We do **not** claim every task needs the picture: 123 of 296 standard tasks are labelled visual, 106 mixed and 67 text, and the printed text alone still scores 65% (Haiku) and 62% (Sonnet). Table lookups, KPI reads, value mismatches and blank panels are text-solvable, so we keep them as labelled reading controls.

**Q2. "How do you know your reference answers are right, independently of the model?"**
They are known by construction: the generator plants one fault and records it, and no model writes or checks any answer. A second code path re-measures bar heights, light colours and legend swatches from the PNG and compares the printed text with the renderer's record. Concede: the text half is not OCR, and an internal red-team test showed that swapping the pixels of a number while repairing the stored hashes would pass. So independence is full for geometry and colour and weaker for printed text. 1,547 of 1,547 sampled corrupted tasks are rejected, and 447 of 447 shipped tasks pass the eight checks.

**Q3. "Does every task give enough evidence to answer?"**
By design each fault keeps its evidence in the same image (the other two printings of a metric, the axis ticks and gridlines, the series names at the line ends, the value and rule printed on the status panel), and the validator checks the evidence exists, is visible and the fault is above a pixel-measured threshold. Concede: human review is not done (the sheets for 100 tasks exist, 0 verdicts), so we have not confirmed with people that every question is clear.

**Q4. "Is the answer checking reliable?"**
Scoring is deterministic Python with no language-model judge: audit score 0.4 detection, 0.2 class, 0.3 panel, 0.1 element; numbers within tolerance (6% of the axis, 5% in the hard tier); choices and booleans exact. An independent recalculation of every reported metric from the saved responses matched exactly (0 mismatches). One rule was corrected in this review: a legend swap changes two series, so the element sub-score now accepts either (no accuracy changed).

## B. Novelty

**Q5. "MMIR already plants inconsistencies for models to find. What is new?"**
Not the concept, and we cite MMIR as the closest prior work, with ScreenProof (injected UI faults, clean-page false alarms). We do not claim to be first to plant faults, to use clean controls, or to derive answers from data. We narrow it: operational dashboards, a fixed five-fault taxonomy, panel-level localisation, reading-versus-auditing probes, a programmatic generator (a new seed gives a new validated set), and no language model anywhere in producing or scoring answers. In a limited search on 6 December we found no work with exactly that combination; that is not proof.

**Q6. "Chartographer generates counterfactual charts with recomputed answers."**
Yes, and that overlaps our generator side. It starts from existing chart-QA items and a model reverse-engineers each chart into code; we start from clean typed specifications, so there is no reconstruction, and our task is different: a planted fault, a no-fault option, a fault type and a panel to name.

**Q7. "DashboardQA is a dashboard benchmark."**
We do not claim a first dashboard benchmark. DashboardQA tests GUI agents on 112 real interactive dashboards; we test static dashboard images for integrity faults. Their dashboards are real; ours are synthetic, so we say nothing about transfer.

## C. Results

**Q8. "Sonnet and Opus score 100%. What does the benchmark add?"**
It separates model families (Claude 98 to 100%; Gemini Flash 61.5%, Flash-Lite 60.1%, Llama-4-Scout 43.2%) and shows why: the weaker models read dashboards well (84 to 98% on single readings) but raise false alarms on 65, 72 and 68 of 72 clean dashboards, which the clean control exposes. It cannot rank Sonnet against Opus (447 of 447 each), and a harder tier did not help; going subtler would break the validator's measurement-error floor, so we stopped rather than ship tasks we could not verify.

**Q9. "Is the family comparison fair?"**
No, and the deck says so: Claude ran through headless Claude Code (Read tool, temperature unset), Gemini directly at temperature 0, Llama through OpenRouter with a 2,048-token limit against 8,192 elsewhere, one attempt each. These are protocol results, not a family ranking. Eight truncated Gemini replies count as wrong (and 1 and 3 of them sit in the Flash and Flash-Lite false-alarm counts: parsed 64 and 69).

**Q10. "Claude helped build this and Claude models score 100%. Is that circular?"**
The factory contains no model: images, questions and answers come from deterministic code and a seed, so no model has seen an item and none wrote one. Claude Code did help write the code under human direction, which is declared. We cannot rule out that a design built with a Claude assistant happens to suit Claude's habits; the other families failing on false alarms rather than on reading suggests the difficulty is not format-specific, but we have no controlled test.

**Q11. "How do you know the Claude calls did not read the answer file?"**
Each call ran in a fresh folder holding only that image, with only the Read tool, and input-token counts are consistent with one image (10 of 1,347 image calls above 8k tokens). Concede: Read is not path-restricted and tool use was not logged, so this is by construction and not proven.

## D. Reproducibility and engineering

**Q12. "Same seed, same bytes: does it hold on the judges' machine?"**
Within one pinned stack, yes: rebuilds are identical on our machine and between two runs of the pinned Docker image (checked file by file), and the task files (questions, answers, fault records) are identical across Python 3.13 and 3.11. The pixels are not identical across rendering stacks (the FreeType build differs: our frozen images used the conda build, the image uses the pip wheel), so a judge's rebuild reproduces the tasks exactly and the images within the image. Docker-rendered data still passes validation (296 of 296 standard, 151 of 151 hard, 0 rejected) and the task files equal the frozen ones.

**Q13. "Does the container run the tests?"**
The default command is a 51-task demo that builds, validates, mutation-tests, runs baselines and a mock evaluation, and reports; it exits 0. The full suite (864 tests, 3 to 6 minutes) passes completely with `make test` in our build environment. Inside the image, 861 of 864 pass and 3 fail: they assert pixel-level text geometry on test-generated specs, and the image's FreeType shifts text by 2 to 4 px against thresholds tuned on ours. We did not loosen the thresholds or skip the tests, and the shipped data is unaffected: in the image both tiers validate (296 of 296, 151 of 151), the task files equal the frozen ones, and no text box overlaps or leaves the canvas. So we say the suite is stack-sensitive, not that it passes in Docker.

**Q14. "Why Matplotlib and not a browser?"**
No browser dependency in the judges' Docker, a bundled font, and exact geometry for the visual faults. The cost is a styled-chart look rather than a real BI tool.

**Q15. "Mutation testing at 100%: did you tune the mutants?"**
Partly, yes: the validator was hardened against earlier survivors, and one survivor was an equivalent mutant we fixed in the mutator. So 100% is a development-set figure; two fresh development sets also gave 798 of 798. There are about 25 distinct mutation types (32 registered kinds count parametrisations), and no mutation of the renderer itself.

## E. Variation and sample

**Q16. "Four themes, three complexity levels, no shortcut wins?"**
Not exactly. The standard set's base scenarios use two themes (light and contrast); dark and warm appear only as restyled manufacturing twins (13 tasks), and complexity 1 only on clean controls, so a theme cue would solve 19 of 152 standard audits. The hard tier is balanced across four themes. 447 tasks come from 120 independent scenarios, so our confidence intervals, which treat tasks as independent, are optimistic. We did not regenerate because every result is tied to these sets.

**Q17. "Synthetic to real?"** Not tested. The AWS failures were permission, filter and rendering errors; our five types are controlled stand-ins. We use the data to show the problem is real, not to claim our results transfer.

## F. Process and honesty

**Q18. "What did your own review find?"**
No blocking issue. It found, and we fixed, the legend-swap scoring rule and the Console showing fault-type hints before the reveal, and pinned the Docker image. It also made us narrow six claims in the deck (vision need, independence, variation, reproducibility, timing, novelty). It left as stated limits: renderer-emitted text record, the lopsided standard themes, FreeType-dependent pixels, latent API-error scoring. Reports are in `AUDIT/`.

**Q19. "Is human review done?"** No. The sheets are prepared (60 standard, 40 hard tasks); no verdicts are recorded, and we do not claim human validation. [Update this answer if the team completes it before the finale.]

**Q20. "Where is the demo video?"** `demo/dashguard_walkthrough_voiced.mp4` in the submission (about 5 min 24 s; `demo/dashguard_walkthrough.mp4` is the same recording with subtitles only). It is an automated screen recording of real runs with burned-in subtitles and an AI voice-over (ElevenLabs text-to-speech, not a human voice; some narrated sentences are shorter than their captions so they fit the timing): the terminal part replays real captured command output with idle time trimmed (each trim is shown on screen), and the Console part is a live capture of the read-only Console on the frozen results. The AI voice is declared in the technical documentation and in the deck (slide 8 and the submission table), not on the video's opening card (it only names the team), so say so if asked who narrates. [Team: add your own voice or a hosted link if you want one.]

**Q21. "What next?"** An OCR or glyph check in the validator; regenerate the standard tier with all four themes and complexity levels balanced; a path-restricted, logged evaluation harness; fully independent human review; real dashboards for a transfer check.
