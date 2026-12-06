#!/usr/bin/env python3
"""Turn the raw ElevenLabs clips into clips that fit their caption slots, and report which ones do not.

Input : demo/voiceover/elevenlabs_raw/cue_01.mp3 ... cue_37.mp3 (exactly what the service returned) or the clips listed in --map
        demo/voiced_src/dashguard_walkthrough.srt (cue start times of the voiced picture)
Output: <out>/cue_01.wav ... cue_37.wav (48 kHz mono) and a table of raw length, trimmed length, slot and speed-up needed.

What "prepare" does, and nothing else:
  * removes silence at the start and end of each clip;
  * shortens every internal pause longer than 0.35 s to 0.20 s (the voice leaves 1 to 2 s gaps after some numbers);
  * peak-normalises nothing and changes no pitch, no words and no wording.
demo/add_voiceover.py then places each clip at its cue start and, only if a clip is still longer than its slot,
speeds it up by at most --max-speedup (pitch preserved).

    python3 demo/prepare_voiceover_clips.py --out /tmp/clips
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_FFMPEG = "/home/sankararao.seerapu/.cache/uv/archive-v0/5WIHb7vv6WrbBnEm/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
FILTER = ("silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04:"
          "stop_periods=-1:stop_duration=0.35:stop_threshold=-42dB:stop_silence=0.20")


def dur(ff: str, p: Path) -> float:
    r = subprocess.run([ff, "-hide_banner", "-i", str(p)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def starts(srt: Path):
    out = []
    for block in re.split(r"\n\s*\n", srt.read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)", lines[1]) if len(lines) >= 2 else None
        if m:
            h, mi, s, ms = (int(x) for x in m.groups())
            out.append(h * 3600 + mi * 60 + s + ms / 1000)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", type=Path, default=HERE / "voiceover" / "elevenlabs_raw")
    ap.add_argument("--srt", type=Path, default=HERE / "voiced_src" / "dashguard_walkthrough.srt")
    ap.add_argument("--video", type=Path, default=HERE / "voiced_src" / "dashguard_walkthrough.mp4")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--map", type=Path, default=None,
                    help="JSON list with one raw clip path per caption of --srt, in caption order, relative to --raw "
                         "(for example demo/voiceover/clipmap.json). Default: caption n uses cue_n.mp3. "
                         "The output clips are always numbered cue_01.. in caption order.")
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    st = starts(a.srt)
    clipmap = json.loads(a.map.read_text(encoding="utf-8")) if a.map else [f"cue_{i:02d}.mp3" for i in range(1, len(st) + 1)]
    if len(clipmap) != len(st):
        print(f"{a.map} lists {len(clipmap)} clips but {a.srt} has {len(st)} captions", file=sys.stderr)
        return 1
    vlen = dur(a.ffmpeg, a.video)
    print(f"{'cue':>3} {'raw':>6} {'trim':>6} {'slot':>6} {'need':>6}")
    worst = 0
    for i, s0 in enumerate(st, 1):
        raw = a.raw / clipmap[i - 1]
        wav = a.out / f"cue_{i:02d}.wav"
        r = subprocess.run([a.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw), "-af", FILTER,
                            "-ar", "48000", "-ac", "1", str(wav)], capture_output=True, text=True)
        if r.returncode:
            print(r.stderr, file=sys.stderr)
            return 1
        slot = (st[i] if i < len(st) else vlen) - s0
        d_raw, d_tr = dur(a.ffmpeg, raw), dur(a.ffmpeg, wav)
        need = d_tr / slot
        worst = max(worst, need)
        flag = "  <-- over 1.15" if need > 1.15 else ""
        print(f"{i:>3} {d_raw:6.2f} {d_tr:6.2f} {slot:6.2f} {need:6.3f}{flag}" + (f"   ({clipmap[i - 1]})" if a.map else ""))
    print(f"worst speed-up needed: {worst:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
