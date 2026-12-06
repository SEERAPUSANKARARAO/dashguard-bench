# DashGuard Bench walkthrough video

An automated screen recording of the real pipeline, in two versions made on 2026-12-06 by `make_walkthrough.py` (this folder). Nothing in either is mocked or typed by hand.

* **`dashguard_walkthrough_voiced.mp4` (the one to watch and submit):** burned-in subtitles plus a **synthetic voice-over made with ElevenLabs text-to-speech** (AI voice, not a person). The video opens with a short team card (project name, "Team Looper"; caption and spoken line "We are team Looper, and this is DashGuard Bench, the project we worked on. Let's start.") and closes with a "Thank you" card; it does not announce the voice or the recording method on screen. Both are declared in this folder, in `docs/DECLARATIONS.md` and in the deck.
* `dashguard_walkthrough.mp4`: the same story, subtitles only, no audio track. It is a separate, earlier recording of the same commands, so its measured times differ slightly (see below).

| File | What it is |
|---|---|
| `dashguard_walkthrough_voiced.mp4` | **Voiced version.** H.264 High 1280x720 25 fps (video stream byte-identical to `voiced_src/dashguard_walkthrough.mp4`) plus AAC mono 48 kHz. Duration 5:24 (323.6 s), 26.0 MB. 38 captions and 38 clips: the team opening card, the 36 scene captions (original cues 2 to 37; the original title card, cue 1, was cut) and the "Thank you" closing card. |
| `dashguard_walkthrough_voiced.srt`, `.vtt` | The 38 burned-in captions of the voiced version, with their start times (the voice clips start at these times). |
| `voiceover/` | Everything about the voice: `README.md` (how it was made and what was changed), `cues.json` (exact text sent, generation ids, credits, every take), `elevenlabs_raw/` (the clips as returned, plus superseded takes), `narration_as_spoken.txt` (the text actually spoken). |
| `voiced_src/` | `dashguard_walkthrough.*`: the full silent picture of the voiced recording, still with its title card (cue 1). `dashguard_walkthrough_nointro.*`: the same without the title card (made by `trim_intro.py`). `dashguard_walkthrough_bookends.*`: that picture with the team opening card and the closing card (made by `add_bookends.py`), the input to `add_voiceover.py`. `narration.txt`: the as-spoken text. |
| `dashguard_walkthrough.mp4` | Silent version. H.264 High, yuv420p, 1280x720, 25 fps, +faststart, no audio track. Duration 5:21 (321.2 s), 20 MB. |
| `dashguard_walkthrough.srt`, `.vtt` | The same 37 cues and timings as the silent version's burned-in captions (measured from the finished video, see "Timing"). |
| `narration.txt` | The script of the silent version, one block per caption with its start time (the voiced version's as-spoken text is `voiceover/narration_as_spoken.txt`). |
| `make_walkthrough.py` | Records the silent version, or with `--voiced` the picture of the voiced version. |
| `trim_intro.py`, `add_bookends.py`, `prepare_voiceover_clips.py`, `add_voiceover.py` | Cut the title card off the picture; add the team opening card and the closing card (both shift the captions); trim the raw clips to their caption slots; mux them onto the video (no network, no key). |

## What is on screen (and what is live)

The start times below are those of the silent version. In the voiced version the scenes start roughly 1.5 to 2 s earlier, because its opening card is shorter than the silent title scene and it is a separate recording.

| Start | Scene | Kind |
|---|---|---|
| 0:00 | Title card (silent version; the voiced version has the team opening card instead), the problem (AWS figures, "synthetic stand-ins"), roadmap | Authored HTML cards (text only, no data) |
| 0:38 | Real commands: smoke build (about 2.2 s), `ls`, mutation test (35 to 38 s of silence, trimmed), mock eval, then the blind pack (`head`, field names, defect menu) | **Replay** of captured stdout and stderr, real relative timing, idle trimmed |
| 2:00 | Console overview and evidence ledger | **Live** Console, headless Chromium |
| 2:15 | Specimens: the list, one clean specimen and one faulty specimen (`t1c1b82e810`, `t3f470849a6`), key R to reveal, validation checks | **Live** |
| 3:08 | Proof page: 296 of 296 validated, mutation 779 of 779 over 32 kinds, reproducibility, human review 0 of 60 | **Live** |
| 3:41 | Models page: leaderboard, ceiling effect, false alarms, image versus text layer versus question only, pixel-only faults | **Live** |
| 4:43 | Closing card: honest limits and where to look | Authored HTML card |

## Honesty notes (read before you reuse the video)

* **The voice is synthetic.** `dashguard_walkthrough_voiced.mp4` was narrated by ElevenLabs text-to-speech (model `eleven_v4`, voice "Karan - Calm and Authoritative"). It is declared in the documentation and the deck, not on screen: the video's first card (title plus a notice about the recording and the voice) was cut on 6 Dec 2026 at the team's request, and replaced by a plain team card (team name and project name only), so nothing on screen or in the file metadata (plain title) mentions the voice or the recording method. It is not a person and not a recording of the team. The silent version has no audio track and no speech was ever added to it. Details, changes to the wording, the retakes and the credits used are in `voiceover/README.md`.
* **The two versions are two separate recordings.** Both were recorded from live runs on 2026-12-06, the silent one at 21:29 IST and the voiced picture at 21:54 IST, and the captions read each recording's own measured times: silent build 2.17 s and mutation 38.25 s (captions "2.2 s", "38 s"); voiced build 2.27 s and mutation 35.3 s (captions "2.3 s", "35 s"). The voice says the voiced values.
* **Scene 1 is a replay, not a live screen recording.** The six commands were run for real (exit code 0 each), their stdout and stderr were captured with timestamps, and the terminal page replays exactly those bytes at their real relative timing. Gaps over 1.5 s are shortened, and each shortening is printed on screen in grey italics (`[recorder: 36 s with no output, trimmed to 1.5 s]`). The grey italic `[recorder: exit code ..., wall time ...]` lines are added by the recorder, not by the program. Command lines appear at once (they are not typed). The commands ran from a scratch folder with a minimal environment (`PATH`, `HOME`, `PYTHONPATH`, `MPLBACKEND`, `MPLCONFIGDIR`, `PYTHONUNBUFFERED`, `LC_ALL`: no API keys), writing to `runs/demo_live` inside that scratch folder, never into the repo's `runs/`.
* **Commands in scene 1** (all exit code 0; wall times from the voiced recording's capture, 2026-12-06 21:54 IST; the silent recording's capture of 21:29 IST gave 2.17 s and 38.25 s for the first and third): `python3 -m dashguard build --out runs/demo_live --smoke` (2.3 s); `ls runs/demo_live/dataset` (0.0 s); `python3 -m dashguard mutation --out runs/demo_live` (35.3 s); `python3 -m dashguard eval --out runs/demo_live --provider mock --model mock-vlm` (0.4 s); `head -n 2 .../blind/questions.jsonl | cut -c1-200`; a one-line Python that prints the first record's keys; `head -n 1 .../blind/questions.jsonl | grep -o -E '\- [a-z_]+:'` (each under 0.1 s).
* **Smoke-set numbers are not the frozen-set numbers.** Scene 1 builds the 51-task smoke set (51 drafts, 34 images, 0 rejected; mutation 537 of 537). The 296-task frozen standard dataset (mutation 779 of 779, 32 kinds) is only shown in the Console scenes.
* **The mock provider is a plumbing check.** It is handed the hidden truth by design. Its score is never shown and it is never reported as a result.
* **Scene 2 is live.** A real `python3 -m dashguard serve` (read-only FastAPI Console) on port 8777, driven by headless Chromium through Playwright, reading the frozen `runs/full` results. Every number in the Console is the Console's own. Display-only changes made for the recording: the caption bar, a small "key: R" badge when the R key is pressed, extra space at the end of each page so the last rows can scroll above the caption bar, and a sticky first column in the Models table while it scrolls sideways to show the "False alarms" column.
* **The blind pack does name the defect types, as a menu.** Every audit question lists the same five defect types (value_mismatch, label_geometry_mismatch, blank_panel, status_threshold_mismatch, legend_swap) as the options. What the blind pack never contains is the spec, the fault record or the answer: its only keys are `task_id`, `image`, `question`, `answer_kind`, `options`. The video says exactly that. (The brief suggested "no fault names"; that would not be true of the question text, so it is not claimed.)
* **Console wording was narrowed before the final recording.** A first recording showed Console text that over-claimed ("checked a second time from the pixels", "re-derived from the PNG pixels and printed text", "rebuild it byte for byte"). Those strings in `dashguard/web/static/app.js` (and the same idea in `api.py` and the report generator) were corrected on 2026-12-06 (see `AUDIT/09_IMPLEMENTATION_CHANGELOG.md`, "Late wording fix"), and the video was re-recorded; the delivered files show the corrected text. The captions still state the limits themselves: geometry and colour are re-measured from the PNG, printed text is compared with the renderer's own record (not OCR), and identical output is claimed for the pinned setup only.
* **Claims deliberately not made:** every task needs vision (the video says the printed text alone still solves about 62 to 65 percent, so some tasks are text-solvable by design), byte-identical on any machine, first benchmark, human-validated (0 of 60 and 0 of 100 verdicts), a 15-second or 3-minute build (the smoke build took about 2 s here on 14 cores; the caption quotes the measured time).
* **Numbers in captions are read, not typed.** The script reads them from the captured command output and the Console's JSON API at record time, and asserts that there are no API errors, no partial runs and no mock runs in the frozen results.
* No team name, personal data, keys or environment dump appear. The terminal output contains only relative paths.

## Timing (how the subtitle times were measured)

Playwright records one `.webm` of a single page. The caption bar is DOM-injected into every page, so the captions are part of the recording. To write the `.srt`/`.vtt` the script decodes the caption-bar region of the recording at 25 fps and finds the frame where each caption's text first appears (frame differencing on the bar, plus a check that the bar's gold border is on screen). All 37 cues were found, one run of constant text per cue. The measured start times differ from the script's own clock by a constant -0.09 s (spread 0.013 s, worst case 0.025 s). The lead-in before the first caption is trimmed, so the first cue starts at 0:00.000. Captions stay up at least 4 s and read at no more than about 15 characters per second.

## Regenerate

Needs: Python 3 with `playwright` and `numpy`, the project's dependencies (see `pyproject.toml`), a Chromium headless shell under `~/.cache/ms-playwright/chromium_headless_shell-*` (the installed 1223 build works with Playwright 1.61.0), and an `ffmpeg` with libx264 (path is a constant at the top of the script, or `--ffmpeg PATH`). No `ffprobe` is used.

```bash
python3 demo/make_walkthrough.py --work /tmp/dgvideo_work            # about 7 minutes, writes into demo/
python3 demo/make_walkthrough.py --work /tmp/dgvideo_work --encode-only   # re-encode and rewrite the subtitles only
python3 demo/make_walkthrough.py --work /tmp/dgvideo_work --check-captions  # every caption fits in two lines?
```

The script starts the Console on 127.0.0.1:8777 itself and stops it by PID at the end (it refuses to start if the port is taken). It writes only to `--work` and to this folder, never reads `.env`, makes no network calls and calls no model API. The date on the title card and in the captions is the day the commands were captured.

## Voice-over (done on 6 Dec 2026)

The voiced version was made in four steps. Nothing here calls a speech service except step 2, which is done through the ElevenLabs connector of the Claude Code session, not by these scripts.

1. `python3 demo/make_walkthrough.py --work /tmp/dgvideo_work_voiced --voiced --out demo/voiced_src` records the picture again (it uses the new capture's measured numbers; its first cue is a title card). Then `python3 demo/trim_intro.py --video demo/voiced_src/dashguard_walkthrough.mp4 --srt demo/voiced_src/dashguard_walkthrough.srt --out-prefix demo/voiced_src/dashguard_walkthrough_nointro` cuts that card (frame-accurate, same x264 settings, every other caption keeps its text and its spacing). `python3 demo/add_bookends.py --video demo/voiced_src/dashguard_walkthrough_nointro.mp4 --srt demo/voiced_src/dashguard_walkthrough_nointro.srt --out-prefix demo/voiced_src/dashguard_walkthrough_bookends --team Looper --intro-secs 6.8 --outro-secs 4.0` then renders the opening and closing cards with the same CSS and Chromium as the scenes, tags them like the picture (tv, bt470bg) and joins them to it without re-encoding the picture.
2. One clip per caption was generated with ElevenLabs, plus one for the opening card and one for "Thank you" (`demo/voiceover/cues.json` lists the exact text, generation ids and credits; the clips are in `demo/voiceover/elevenlabs_raw/`; `demo/voiceover/clipmap.json` lists the 38 clips of the finished video in caption order).
3. `python3 demo/prepare_voiceover_clips.py --map demo/voiceover/clipmap.json --raw demo/voiceover --srt demo/voiced_src/dashguard_walkthrough_bookends.srt --video demo/voiced_src/dashguard_walkthrough_bookends.mp4 --out /tmp/clips` removes leading and trailing silence and shortens pauses over 0.35 s to 0.20 s (the voice leaves 1 to 2 s gaps after some numbers). It changes no words and no pitch.
4. `python3 demo/add_voiceover.py --audio-dir /tmp/clips --video demo/voiced_src/dashguard_walkthrough_bookends.mp4 --srt demo/voiced_src/dashguard_walkthrough_bookends.srt --out demo/dashguard_walkthrough_voiced.mp4 --max-speedup 1.2 --gap 0.1` places each clip at its cue start and, only where a clip is longer than its caption slot, speeds it up by at most 1.2 times (pitch preserved). 24 of 38 clips were sped up, by 1.006 to 1.195 times; the rest were placed unchanged. No clip overruns its slot. The video stream is copied untouched.

Checks done on the finished file: duration 323.56 s; the video stream's MD5 equals the joined picture's, whose frames equal the trimmed recording's frame for frame; the speech of every one of the 38 clips starts 0.01 to 0.04 s after its cue start and ends before the next cue, with no overlap; and every number in a spoken sentence also appears in that cue's caption (see `voiceover/README.md` for the sentences that omit numbers). **Not done:** the finished audio was not transcribed back to text and no person has listened to all of it; a verification pass with ElevenLabs speech-to-text was attempted and refused for quota, so it was not run. Listen once before relying on it.

To make a different voice-over (a person, or another service), put one audio file per cue in a folder, named `cue_01.wav` (or .mp3, .m4a, .ogg, .flac) to `cue_37`, each reading the matching block of `narration.txt` (silent version) or `voiceover/narration_as_spoken.txt`, and run `add_voiceover.py` as in step 4 (it reports any clip that overruns its cue). One continuous recording (`voice.wav`, same length or shorter) can be added by hand with:

```bash
ffmpeg -i demo/dashguard_walkthrough.mp4 -i voice.wav -map 0:v -map 1:a \
       -c:v copy -c:a aac -b:a 160k -shortest demo/my_voiced.mp4
```

If a spoken cue runs longer than its on-screen caption, speak a little faster or shorten the sentence; do not retime the video. Say the narration text as written: it already spells out "percent" and "seconds".
