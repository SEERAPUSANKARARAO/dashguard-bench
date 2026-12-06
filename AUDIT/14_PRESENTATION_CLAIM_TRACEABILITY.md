# 14. Presentation claim traceability (final deck)

> **Update, 6 Dec 2026 (late evening):** at the team's request the former slide 19 ("Evidence mapped to the judging criteria", including its "still to do" strip) was removed. The final deck has 19 slides: slides 1 to 18 are unchanged and the Thank-you slide, formerly slide 20, is now slide 19. References below to "slide 19" and to a 20-slide deck describe the state at audit time.

> **Update, 6 Dec 2026 (late evening), slide 18:** at the team's request slide 18 is now limits-only, titled "Scope and limits, with next steps" (three cards: scope today, evaluation protocol, validation status; all earlier limits kept with the same numbers). The "Documented fixes" and "Integrity rules" cards were removed from the deck; the fixes stay logged in `docs/TECHNICAL_EXPLANATION.md`, `AUDIT/` and on slide 13, and the integrity rules in `docs/DECLARATIONS.md`.

Deck: `deck/DashGuard_Bench_Innodata_Final.pptx`. Every quantitative or evidential claim on the slides, the evidence that supports it, and its status.

Status: **V** verified directly from raw artefacts or by a run in this review; **V-scope** verified, but only within the scope stated on the slide; **EXT** external source, verified from the page text on 2026-12-06; **TEAM** pending a human action (not claimed as done); **NV** not verifiable now, and worded so that the slide does not depend on it.

The earlier audit of the baseline deck is `03_PRESENTATION_CLAIM_AUDIT.csv` (135 rows). Numbers on the slides that come from model runs are read by `build_final_deck.py` from `runs/*/results/*/metrics.json`, which asserts no failed, partial or mock run; independent recalculation from the saved responses found 0 mismatches (`recalculated_results.json`, `tools/recompute_metrics.py`).

| Slide | Claim | Evidence | Status |
|---|---|---|---|
| 2 | 802 content failures in 30 days by one AWS team; fewer than 1% with a user report; mean time to detection from up to 72 h to under 1 h | AWS ML Blog, 2 Sep 2026 (Yokoo, Sajonz, Hovhannisyan), text fetched and quoted in `logs/aws_blog_verification.txt` | EXT |
| 2 | Their failures were permission, filter and rendering errors | same page ("row-level data permission errors, filters skipping records, rendering issues") | EXT |
| 3 | MMIR (Findings of ACL 2025), ScreenProof (arXiv 2026), Chartographer (EMNLP 2026), DashboardQA (EACL Findings 2026), CrossCheck-Bench (AAAI 2026), InterChart, Beyond Single Plots exist with those venues | `10_RESEARCH_POSITIONING.md` section 2 (ACL Anthology, arXiv, Crossref) | V (metadata level) |
| 3 | 1,547 of 1,547 corrupted tasks rejected | `runs/full/validation_mutation.json` (779) + `runs/hard/validation_mutation.json` (768); re-run on a scratch copy gave identical JSON (03b) | V |
| 3, 4 | Same seed gives the same files in the pinned Docker image | Two independent full-tier builds inside `dashguard:final`, compared file by file: `logs/docker_final_series.txt` section C; a third build in the rebuilt image (with `httpx` added) matched them (1,071 files); the hard tier built in the image has `tasks.jsonl` identical to the frozen set and 151 of 151 tasks validate | V-scope (this image, this platform) |
| 3 | A new seed builds a validated set in about a minute on 8 cores | Standard build 58 s (8 workers, loaded machine) and 27.6 s in the Docker run; hard 16 s; 117 s on one worker (03b F-05; `logs/docker_final_series.txt`) | V |
| 3, 10, 16 | The 48 pixel-only audits score 0 to 15% without the image (96 to 100% with it); question-only 19 to 21% | `metrics.json` of the text-layer and question-only runs (Haiku 0/48, Sonnet 7/48 text layer; 0/48 question-only; image 46/48 and 48/48) | V |
| 4 | Example: bar labelled 7,122 reaches about 9,700; printed labels still sum to 34,969 | `runs/full/dataset/specs` and `render_meta` of the example task (03_PRESENTATION_CLAIM_AUDIT.csv S4 rows) | V |
| 4, 12, 18 | 4 themes across the two tiers; standard base set uses 2; complexity 1 only on clean controls | `dataset_stats.json`; `dashguard/pipeline.py:plan_groups` | V |
| 5, 10 | Docker demo builds a 51-task set, validates, reports and exits 0 when run with `--user` | `logs/docker_final_series.txt` section A (uid 679843673, "demo exit=0") and `logs/docker_final_demo_stdout.txt` | V |
| 7, 13 | Bar, colour and swatch answers are re-measured from the PNG; printed-text answers are compared with the renderer's record (not OCR) | `04_ARCHITECTURE_VALIDATION.md` ARCH-01; `07` finding B11 (glyph swap passed) | V (limit stated) |
| 7 | The five measuring modules never import the generator (AST test) | `tests/validate/test_independence.py` passes in the 864-test run | V (name-based test, ARCH-07) |
| 8, 13, 19 | 864 offline tests pass (slide wording: in the build environment; 861 inside the Docker image) | `logs/pytest_final.txt` (exit 0, 864 passed, 0 failed, 0 skipped, 0 xfail); in the image `logs/docker_pytest_full.txt` (864 run, 861 passed, 3 failed: FreeType-sensitive text-geometry tests, `logs/test_stack_comparison.txt`) | V-scope (build environment; the 3 in-image failures are stated on slides 13 and 18) |
| 9 | About 3 to 6 min for the test suite on 14 cores | 5 min 42 s under load (`logs/pytest_baseline.*`), 2 min 57 s (`logs/pytest_final.*`) | V |
| 9 | $0 paid credit; OpenRouter about $0.20 | `CLAUDE.md` (user-reported account figures) | NV (worded "not independently auditable") |
| 10 | 296 tasks and 193 images (standard); 151 and 118 (hard) | `manifest.json` of both datasets; claims agent confirmed 311 distinct image hashes | V |
| 10, 13, 18 | Human review: sheets prepared, 0 of 100 verdicts | `runs/*/human_review/review.csv` (all verdict columns empty) | V (and TEAM to complete) |
| 10 | Walkthrough video | `demo/dashguard_walkthrough.mp4`: captioned screen recording (subtitles burned in, `.srt`/`.vtt`, no voice-over) of real runs: terminal output captured from real commands and replayed with idle time trimmed, live Console scenes; made by `demo/make_walkthrough.py`; verified (duration, frames, subtitle timing, no secrets) 6 Dec. No voice-over at audit time: no text-to-speech tool was available. Update, 6 Dec evening: `demo/dashguard_walkthrough_voiced.mp4` adds an AI voice-over (ElevenLabs text-to-speech; the clips, texts and generation ids are in `demo/voiceover/`) and slide 10 points at it. Team may still record its own or upload this one and set `video_link` | V (what it is) / TEAM (upload link) |
| 11 | Needs-the-picture column | Text-layer per-fault results (03b F-03, `05`): value_mismatch and blank_panel 16/16 from text (Sonnet); label/bar and legend 0/16; status 0/16 (Haiku), 7/16 (Sonnet) | V |
| 12, 15 | 296 + 151 = 447 tasks from 120 independent scenarios (72 + 48) | `dataset_stats.json` (03b F-09) | V |
| 12 | 152 audits (80 faulty, 72 clean), 144 probes | `tasks.jsonl` | V |
| 13 | 447 of 447 tasks pass all checks; 311 images rebuilt byte for byte on the build machine | `validation/*.json`; `repro.json`; rebuilds in scratch by two agents (identical, also under different PYTHONHASHSEED, cwd, TZ, locale, workers: 1,071 files, 0 differences) | V-scope |
| 13 | Defects found by validation (3.4% leak, hidden marker, mutator no-op) | Development history in `docs/TECHNICAL_EXPLANATION.md` s4; not re-derivable from artefacts | NV (disclosed by the team, not re-verified) |
| 13, 18 | The 6 Dec audit found two defects, now fixed (legend-swap scoring; Console hints) | `09_IMPLEMENTATION_CHANGELOG.md`; tests in `tests/eval/test_scoring.py`, `tests/report/test_web_api.py` | V |
| 14 | Title: blind evaluation with deterministic scoring (no claim that model runs are repeatable) | scoring code has no model; recalculation from saved responses matched (`recalculated_results.json`); one attempt per task | V |
| 14 | Claude Code 2.1.336, fresh folder per call, Read tool only; not path-restricted | `dashguard/eval/claude_cli.py`; content of calls NOT VERIFIED (04 ARCH-05) | V (limit stated) |
| 15 | Haiku 98.3 / 97.4, Sonnet 100 / 100, Opus 100 / 100, Gemini Flash 61.5 / 49.0, Flash-Lite 60.1 / 47.0, Llama 43.2 / not completed | `metrics.json`; recomputed independently (06) | V |
| 15 | Text layer 65.2 / 62.2, question-only 19.3 / 21.3; hard text layer 66.9 / 58.3 | `metrics.json` | V |
| 15 | No-model baselines 29%, 20%, 13% | `runs/full/results/baseline__*` | V |
| 15, 17 | 8 truncated Gemini replies count as wrong; Flash 65 includes 1, Flash-Lite 72 includes 3 (parsed 64 and 69) | `scores.jsonl` (`format_error` rows); 03b F-11, 06 EV-01 | V |
| 16 | 123 visual, 106 mixed, 67 text of 296 standard tasks | `tasks.jsonl` `visual_dependence`; `dataset_stats.json` | V |
| 17 | Probe 100/100/99/98/96/84%, audit 100/100/98/27/26/5%; Claude 0 of 72 false alarms (standard) | `metrics.json` | V |
| 17 | Flash-Lite names status-vs-threshold on 64 of 69 false alarms | `scores.jsonl` (06) | V |
| 17 | Haiku made 9 errors in 447 tasks, 5 of them faults called consistent | `metrics.json` error categories | V |
| 18 | 270 no-image Sonnet tasks lost to a network failure and re-run; 62.2% and 21.3% after | Response timestamps support 116 + 154 re-run rows (03b F-13) | V |
| 18 | First-pass figures 37.2% and 9.5% | Original rows were not retained | NV (marked "first-pass") |
| 18 | Headline accuracy unchanged in all 23 re-scored runs by the legend-swap fix | `AUDIT/runs/final_validated/legend_swap_rescore_summary.json` (0 `correct` flips) | V |
| 18 | Unfinished runs (Llama hard, Mistral, Groq) not reported and not retained | `CLAUDE.md`, `docs/DECLARATIONS.md`; files removed | NV (cannot be audited) |
| 19 | Criteria weights 25 / 25 / 20 / 15 / 15 | `reference/hack2skill_event_page.txt` | EXT |
| 19 | Internal audit found no blocking issue | `11_FINAL_EXECUTION_REPORT.md` | V |
| 1 | Team name, leader, members | Provided by the user; "DashGuard Bench" is a placeholder team name | TEAM |
