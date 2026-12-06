# Voice-over of the walkthrough video (ElevenLabs text-to-speech, AI voice)

The voice in `demo/dashguard_walkthrough_voiced.mp4` is **synthetic**. It is not a person and not a recording of the team. It is declared in `docs/DECLARATIONS.md`, `demo/README.md` and the deck; the video does not announce it on screen (its original opening title card, which did, was replaced on 6 Dec 2026, at the team's request, by a plain team card).

## What was used

| Item | Value |
|---|---|
| Service | ElevenLabs text-to-speech, through the ElevenLabs MCP connector of the Claude Code session (`creative_generate_speech`). No API key of ours or of any other project was used. |
| Model | `eleven_v4`, default settings, no audio tags, no voice cloning |
| Voice | "Karan - Calm and Authoritative" (`gWtQcILcL6LhSLaUvZWx`, ElevenLabs voice library), chosen from the connector's voice list |
| Date | 6 December 2026 |
| Clips | 39 generated: one per original caption (`elevenlabs_raw/cue_01.mp3` to `cue_37.mp3`) plus `bookend_intro.mp3` and `bookend_outro.mp3`. The video uses 38: the opening clip, the original cues 2 to 37 and the closing clip (cue 1 was the old title card and is unused). Order: `clipmap.json`. |
| Generations | 54 (52 for the 37 original cues, 2 for the opening and closing); 15 superseded takes are kept in `elevenlabs_raw/superseded_first_pass/` and are not used |
| Credits | 5,998 charged in total; 4,152 of them are in the clips used. Free plan, 10,000 credits a month: the account counter read 2,322 before the first clip and 8,320 after the last generation (about 1,680 left). |
| Text | Exactly what was sent is in `cues.json` (`text`, plus the history of every take) and in `narration_as_spoken.txt` |

## What was done to the clips (and nothing else)

1. `demo/prepare_voiceover_clips.py`: removes silence at the start and end of each clip and shortens pauses longer than 0.35 s to 0.20 s. The voice leaves 1 to 2 s gaps after some numbers. No words, no pitch change.
2. `demo/add_voiceover.py --max-speedup 1.2 --gap 0.1`: puts each clip at its caption's start time. If a clip is longer than its caption slot it is sped up (ffmpeg `atempo`, pitch preserved) by at most 1.2 times: 24 of 38 clips were sped up, by 1.006 to 1.195 times; the others were not changed. No clip overruns its slot. The video stream is copied untouched.

## Where the speech differs from the caption

The voice reads numbers and lists slowly (roughly 8 to 11 characters a second), so a few sentences were shortened before generation to fit the caption slot. **No number was changed and no claim was added.** The cues that differ from the burned-in caption (cue numbers here and in `cues.json` are the original numbers; for cues 2 to 37 they equal the caption numbers of the finished video, whose caption 1 and caption 38 are the opening and closing clips below):

| Cue | What the spoken sentence leaves out or changes |
|---|---|
| 5 | The date is spoken as "6 December 2026"; the caption writes 2026-12-06. (Cue 1, the title card, is not in the video any more.) |
| 6, 9 | Shorter wording. Numbers match the caption (2.3 s build, 537 of 537, 35 s trimmed). |
| 12 | Does not list the five field names. |
| 15 | Omits "from 72 scenarios". |
| 20, 21 | Omit "the key states the evidence" and "each task carries its validation checks". |
| 23 | Omits "and 0 were rejected". |
| 25 | "All 779 corrupted tasks rejected" for "779 of 779". |
| 26, 36 | Slightly shorter wording; the limits ("pinned setup only", "0 of 60", "0 of 100") are kept. |
| 27, 31 | The word "percent" is said after only some of the figures; the others are spoken as bare numbers (the captions show the % sign on every one). |
| 29 | Omits the two deterministic baselines (29.1% and 20.3%, still shown on screen) and says "Gemini Flash" and "Llama Scout" for the full model names. |
| 32, 33, 35 | Shorter wording, same figures and the same limits (text-solvable by design, ceiling, "cannot rank them"). |

An automatic comparison of the numbers in each spoken sentence with the numbers in its caption found no number that the voice says and the caption does not show (apart from the date format in cues 1 and 5).

## Opening and closing clips

Added on 6 Dec 2026 at the team's request, one generation each (same voice and model): the opening, `bookend_intro.mp3` (87 credits, 5.68 s), says exactly the caption of the opening card: "We are team Looper, and this is DashGuard Bench, the project we worked on. Let's start."; the closing, `bookend_outro.mp3` (10 credits, 0.72 s), says "Thank you." The cards are made by `demo/add_bookends.py`. Ids are in `cues.json` (`bookends`).

## A mistake that was caught

The earlier takes of cues 6 and 9 said 2.2 seconds and 38 seconds, numbers from an earlier recording. The picture used for the voiced version was recorded afterwards and measured 2.3 s and 35 s, so its captions said 2.3 s and 35 s. The mismatch was found by comparing the numbers in the spoken text with the numbers in the captions, and cues 6 and 9 were generated again with the correct numbers (`cues.json`, takes 3). The superseded clips are `cue_06_v2.mp3` and `cue_09_v2.mp3`.

## Checks, and what has not been checked

Done on the finished video: duration 323.56 s; video stream bit-identical to the joined picture (MD5); all 38 clips start 0.01 to 0.04 s after their cue and end before the next one, with no overlap; numbers in the spoken text compared with the captions as above.

**Not done:** the finished audio has not been transcribed back to text, and no person has listened to all of it yet. A speech-to-text check with ElevenLabs was tried and was refused because it would have needed 2,947 credits (the connector's estimate said about 196) and 1,777 were left; nothing was charged and it was not retried. Please listen to the video once (about 5 minutes) before submitting, in particular to the cues with many numbers (6, 9, 20, 21, 25 to 27, 29 to 32, 35).
