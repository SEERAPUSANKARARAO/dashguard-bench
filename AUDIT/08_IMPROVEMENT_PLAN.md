# 08. Prioritised improvement plan

Date: 2026-12-06. Inputs: reports 01 to 07 and 10, `03_PRESENTATION_CLAIM_AUDIT.csv`. Rule applied: implement a change only if it is justified by evidence, fits the time left, does not require re-running models (no credentials exist), and does not invalidate the frozen datasets (`runs/full` seed 20261204, `runs/hard` seed 20261205). Anything else is stated as a limitation and the claim is narrowed to match.

**Priority scale.** P0 = invalidates a major claim or benchmark integrity. P1 = materially weakens a judging criterion or reproducibility. P2 = quality. P3 = optional. **No P0 was found in any report.**

Status column: IMPLEMENTED (code, tests and evidence), WORDING (claim corrected, behaviour unchanged), LIMIT (documented limitation, deliberately not changed), TEAM (only the team can do it).

| # | Pri | Finding (source IDs) | Decision | Status | Why not more |
|---|---|---|---|---|---|
| 1 | P1 | Legend-swap element scoring accepts one of two equally wrong series (ARCH-02, D-05, EV-05, VIS-F5) | Scorer accepts either swapped name from the hidden fault record; regression tests; saved responses re-scored into a separate directory | IMPLEMENTED | Headline accuracy does not depend on it (0 `correct` flips in 23 runs); originals kept |
| 2 | P1 | Text layer is renderer-emitted, not OCR; text-versus-pixel swap passes validation (ARCH-01, F-04, red-team B11) | State precisely on slides 2, 7, 13 and in README, TECHNICAL_EXPLANATION s4, DECLARATIONS | WORDING + LIMIT | An OCR or glyph check needs a new dependency in the judges' image and would re-validate the frozen sets; not verifiable in the time left |
| 3 | P1 | "Every task needs vision" contradicted by the project's own labels and results (VIS-F1, F-03, D-02) | Replace with the measured split (123 visual, 106 mixed, 67 text), the 48 pixel-only audits, text-layer 62 to 65% | WORDING | Tasks are not changed: text-solvable tasks are valid reading controls |
| 4 | P1 | Standard tier uses 2 of 4 base themes, complexity 1 only on clean controls, restyled twins all manufacturing (ARCH-03, F-02, D-04, EV-07, VIS-F6) | Disclose on slides 4, 12, 18, 19 and in docs; lead with the balanced hard tier | WORDING + LIMIT | Regenerating changes every task id and result; forbidden by the frozen-dataset rule |
| 5 | P1 | "Same seed, same bytes" only proven in one environment; Docker dependencies unpinned (D-03, F-06) | `constraints.txt` from the verified image; Dockerfile uses it; Docker-to-Docker identity and validation of Docker-rendered data measured; cross-stack pixel difference traced to the FreeType build and stated | IMPLEMENTED + WORDING | Cannot make conda-rendered frozen pixels reproducible under pip wheels (measured: 0 of 20 identical) |
| 6 | P1 | Human review 0 of 100 verdicts; no walkthrough video (D-01, D-01b, F-01) | Wording changed everywhere to "sheets prepared, verdicts pending"; slide 19 lists the two items | TEAM | Cannot be fabricated; only the team can review and record |
| 7 | P1 | Rank leak makes `bar_argmax` and `bar_compare` partly text-solvable (VIS-F2) | Document; do not quote per-template probe accuracies | LIMIT | Generator change would invalidate the frozen set |
| 8 | P2 | Console shows fault-type-correlated fields before reveal (ARCH-06, red-team E1/E2) | `evidence` and `capabilities` served only with the reveal (or in spoiler mode, or for probes); front end updated; tests; leakage predictor 90.8% to 48.7% (prior 47.4%) | IMPLEMENTED | `difficulty`, theme and domain stay visible (no leak beyond the prior) |
| 9 | P2 | Dockerfile omits `app/`; container cannot run the whole suite (D-08) | `COPY app`; `httpx` added to the `dev` extra and pinned (11 Console tests had been skipped silently in the image); full suite run inside the image: 864 run, 861 pass, 3 fail (FreeType-sensitive text-geometry tests, section 09 s3) | IMPLEMENTED + LIMIT | The 3 failures are left as they are: loosening thresholds or skipping tests would hide a real stack sensitivity; the shipped data is unaffected (validates in the image) |
| 10 | P2 | Timing claims ("~15 s on one CPU", "~3 min tests") not reproduced (D-11, F-05) | Measured: ~1 min on 8 workers, ~2 min on one; tests 3 to 6 min depending on load; corrected in README, docs, deck | WORDING | none |
| 11 | P2 | Stale or conflicting documents (820 vs 859 tests, Gemini "not run", citation notes, transposition share) (D-06, D-12, F-12) | Corrected in README, TECHNICAL_EXPLANATION, DECLARATIONS, ARCHITECTURE; related-work table added | WORDING | none |
| 12 | P2 | Unparseable Gemini replies inside false-alarm counts (EV-01, D-07, F-11) | Footnotes on slides 15 and 17; counts stay as measured | WORDING | Re-scoring policy change would alter reported metrics |
| 13 | P2 | Cross-family comparison confounded by route, temperature, token limit (EV-02, D-09, D-15, F-14) | "Not a family ranking" on slides 14, 15, 17 and docs | WORDING | Cannot re-run models |
| 14 | P2 | `claude_cli` isolation is by construction, Read tool not path-restricted, tool use not logged (ARCH-05, D-10, F-10) | State as residual limit; token counts bound it (10 of 1,347 image calls above 8k input tokens; content NOT VERIFIED) | LIMIT | Fixing needs re-running Claude models (quota) |
| 15 | P2 | Failed API calls scored wrong; `eval` exits 0 when every call failed (ARCH-04, red-team F1, F2) | Document; all 13 frozen runs have 0 API errors; the report and Console flag failed runs | LIMIT | Changes metric semantics for frozen runs; recommended future change: non-zero exit |
| 16 | P2 | Effective sample 120 scenarios; Wilson intervals assume independent tasks; clean controls are twins (EV-04, VIS-F8, D-13, F-09) | "447 tasks from 120 scenarios" on slides 12, 15, 18; interval caveat in footnotes | WORDING | none |
| 17 | P2 | Blind-pack checks miss a deleted task, PNG metadata, swapped images; results carry no dataset hash (red-team C5, C10 to C12) | Document; frozen packs verified intact (blind image sha equals render_meta sha for 447 of 447) | LIMIT | Pipeline change late in the day; frozen packs verified instead |
| 18 | P2 | Validator imports renderer palette; pixel-level text overlap undetected (red-team H1, B12); AST test name-based (ARCH-07) | Document | LIMIT | Needs validator redesign |
| 19 | P2 | Empty dataset builds with "OK" and exit 0; invalid `BuildConfig` gives partial output silently (red-team A1, A4) | Document; recommended guard | LIMIT | Not needed for the frozen artefacts |
| 20 | P2 | Mutation "32 kinds" inflates (about 25 distinct); development-set figure (F-07) | "about 25 distinct mutation types, 1,547 sampled mutants" everywhere | WORDING | none |
| 21 | P2 | Removed partial runs and original failed rows not archived (EV-06, EV-09, F-13) | State that they were not retained | LIMIT | Evidence is gone |
| 22 | P3 | Submission hygiene: superseded decks beside the real one (D-16) | Old decks moved to `deck/superseded/` (kept, not deleted) | IMPLEMENTED | none |
| 23 | P3 | AWS "72 h" shortened from "up to 72 hours" (claims audit S2; research audit) | "up to 72 h" on slide 2; the AWS facts re-verified from the page HTML (`logs/aws_blog_verification.txt`) | WORDING | none |
| 24 | P3 | Related work omits the closest neighbours (MMIR, ScreenProof, Misleading ChartQA, Misviz, Beyond Single Plots) (10_RESEARCH_POSITIONING) | Added to slide 3, TECHNICAL_EXPLANATION s1 (table with authors and venues), DECLARATIONS s4; "first" claims narrowed | WORDING | none |

## Order of work actually carried out
1. Evidence baseline and backup before any change (`00_EVIDENCE_BASELINE.sha256`, `innodata_pre_audit_20261206.tgz`, no `.env`).
2. Items 1, 8, 9, 5, 22 (code and packaging) with tests after each.
3. Items 2, 3, 4, 10 to 13, 16, 20, 23, 24 (wording) in the README, docs, then the deck.
4. Full end-to-end run (tests, mutation, repro, adversarial suite, Console, Docker) and the final deck review.

## Deliberately not done, and why
* No OCR, no glyph check, no regeneration, no change to any task, image, answer, threshold or the frozen results. Doing so would either invalidate the frozen evaluation or could not be verified before the deadline.
* No model was re-run (no Anthropic or OpenAI keys; the Claude Code quota was exhausted earlier; OpenRouter credit must not be spent). No number in the results tables changed except the partial-credit re-score in item 1, written to a separate directory.
