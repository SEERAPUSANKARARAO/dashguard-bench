# 16. Final walkthrough demo script (about 6 minutes)

This replaces the earlier `docs/DEMO_SCRIPT.md` wording (copied there too). A captioned screen recording of real runs is in `demo/`: `dashguard_walkthrough_voiced.mp4` has an AI voice-over (ElevenLabs text-to-speech; declared in `docs/DECLARATIONS.md`, `demo/README.md` and the deck, not announced on screen: on 6 Dec the opening title card was replaced, at the team's request, by a plain "Team Looper" card, and a thank-you card was added at the end) and `dashguard_walkthrough.mp4` is the subtitles-only version (`demo/README.md` explains how both were made). This script is for a take recorded by the team in their own voice, if they want one; put the link in `deck/deck_inputs.json`.

All commands below exist and were run during the 6 Dec review. Timings are from that run on a 14-core machine.

## Before you record (10 minutes)
1. `docker build -t dashguard .` (about 3 minutes the first time; do it before recording).
2. Check the image: `docker run --rm dashguard python3 --version` (a build that exported badly once; this catches it).
3. Close anything showing keys or the `.env`; never show it. The `.env` must not be in the submission archive.
4. Pre-run the slow commands if you want a smooth take: `mkdir -p runs && docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/runs:/app/runs" dashguard` (about 1.5 minutes) and keep `runs/full` (frozen) untouched.
5. Terminal font large; browser at 125%. Have `runs/full/report/index.html` and the Console open in two tabs.

## Script

| Time | Screen | Say | Evidence on screen |
|---|---|---|---|
| 0:00 (30 s) | Slide 2 or `runs/full/report/index.html` top | "A dashboard can load fine and still show wrong content. One AWS team found 802 such failures in 30 days, fewer than 1% with a user report, and cut detection time from up to 72 hours to under one. Our question: can frontier multimodal models find these faults, and where do they fail?" | AWS numbers; say "their failures were permission, filter and rendering errors; ours are synthetic stand-ins" |
| 0:30 (75 s) | Terminal | "One command builds the benchmark." Run `python3 -m dashguard build --out runs/demo_live --smoke` (about 20 s). "Scenario, fault injection, task builder, render, independent validation." | Output lines: task drafts, images rendered, validated, 0 rejected |
| 1:45 (60 s) | Console (`python3 -m dashguard serve --runs runs`, http://127.0.0.1:8765), Specimens | Open one clean specimen and one faulty one side by side. "Each dashboard has exactly one planted fault or none. Can you see it?" Press `R` to reveal on the faulty one: the box shows the fault and the evidence. | The orange fault box; "Answer key" panel after the reveal. Say the answer key is hidden until revealed and the Console is read-only |
| 2:45 (75 s) | Console, Proof page or report "Validation evidence" | "Reference answers are known by construction. A second, separate code path re-measures bar heights, light colours and legend swatches from the PNG, and compares the printed text with the renderer's text record. It is not OCR, and we say so." Show the mutation line: "1,547 deliberately corrupted tasks, all rejected." Optionally run `python3 -m dashguard mutation --out runs/demo_live` and show one kind being caught. | Mutation result; the limits line. Do **not** say "re-derived from pixels" without "geometry and colour" |
| 4:00 (45 s) | Terminal, `runs/demo_live/dataset/blind/` | "Models only get the blind pack: opaque ids, shuffled, image and question. Never the spec, fault record or answer." Run `python3 -m dashguard eval --out runs/demo_live --provider mock --model mock-vlm` and say clearly that mock is a plumbing check and never reported. (If a model is available: `--provider claude_cli --model claude-haiku-5-5 --limit 6`.) | `blind/questions.jsonl` with no fault names; results folder |
| 4:45 (75 s) | `runs/full/report/index.html` or Console Models page | Leaderboard with intervals; image versus text layer versus question-only. "The pixel-only faults score zero without the image. Overall the printed text alone still scores about 62 to 65%, so we label text-solvable tasks as reading controls. The weaker families read dashboards almost as well as Claude but raise a false alarm on 65 to 72 of 72 clean dashboards." | Table of the six models; "not a family ranking" |
| 6:00 (30 s) | Slide 18 | "Limits: static synthetic images; the standard set is near ceiling for the best models; the text record is not OCR; two of four base themes in the standard tier; human review is prepared but not yet recorded. Everything is declared in `docs/DECLARATIONS.md`." | Limits card |

## Claims to avoid in the video
* "Every task needs vision." (123 of 296 standard tasks are labelled visual; text-solvable tasks exist by design.)
* "Re-derived from the pixels" for all facts (printed text is checked against the renderer's record).
* "Byte-identical on any machine" (identical within one pinned stack; pixels differ across stacks).
* "First benchmark" of any kind.
* "Human-validated" (0 of 100 verdicts recorded).
* "15 seconds" or "3 minutes" (use about a minute on 8 cores; tests 3 to 6 minutes).

## If something fails while recording
* Docker build slow or failing: show `runs/full` (frozen dataset) and the report instead; say the container demo exits 0 (logged in `AUDIT/logs/docker_final_series.txt`).
* Console will not start (port in use): `python3 -m dashguard serve --runs runs --port 8777`.
* No model quota: use the mock run and show the saved model results in the report; do not run a real model live without checking quota.
* Never print or open `.env`.

## After recording
Upload the video and put its URL in `video_link` in `deck/deck_inputs.json` (the same file holds the team name; the human-review count is read from the two review sheets), then rebuild with `python3 deck/build_final_deck.py`, regenerate the PDF with `python3 deck/render_pdf.py deck/DashGuard_Bench_Innodata_Final.pptx deck/DashGuard_Bench_Innodata_Final.pdf`, and re-check slide 10 visually.
