#!/usr/bin/env python3
"""Cut the first cue(s) off the walkthrough picture and shift the captions to match.

Why: the first cue of the recorded picture is a title card. This removes it so the video opens directly on the
problem statement. Nothing else is touched: the cut is made exactly on the first frame of the next cue (frame
accurate, checked against the 25 fps grid), the remaining frames are re-encoded with the same x264 settings as
make_walkthrough.py (preset slow, crf 19, yuv420p, High), and every later caption keeps its text and keeps its
distance from the others (all start times shift by the same amount).

    python3 demo/trim_intro.py --video demo/voiced_src/dashguard_walkthrough.mp4 \
        --srt demo/voiced_src/dashguard_walkthrough.srt --out-prefix demo/voiced_src/dashguard_walkthrough_nointro

Writes <prefix>.mp4 (no audio), <prefix>.srt and <prefix>.vtt. Then add the team opening and closing cards with
demo/add_bookends.py, and make the audio with demo/prepare_voiceover_clips.py (--map) and demo/add_voiceover.py.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_FFMPEG = "/home/sankararao.seerapu/.cache/uv/archive-v0/5WIHb7vv6WrbBnEm/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
FPS = 25
T = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def sec(h, m, s, ms) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def stamp(x: float, sep: str) -> str:
    x = max(x, 0.0)
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def read_srt(p: Path):
    cues = []
    for block in re.split(r"\n\s*\n", p.read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        m = T.match(lines[1])
        cues.append((sec(*m.groups()[:4]), sec(*m.groups()[4:]), "\n".join(lines[2:])))
    return cues


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--srt", type=Path, required=True)
    ap.add_argument("--out-prefix", type=Path, required=True)
    ap.add_argument("--drop", type=int, default=1, help="number of leading cues to remove (default 1)")
    ap.add_argument("--title", default="DashGuard Bench: pipeline walkthrough", help="metadata title of the mp4")
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    a = ap.parse_args()

    cues = read_srt(a.srt)
    cut = cues[a.drop][0]
    frames = cut * FPS
    if abs(frames - round(frames)) > 1e-6:
        print(f"cut time {cut:.3f} s is not on the {FPS} fps frame grid ({frames:.3f} frames)", file=sys.stderr)
        return 1
    kept = cues[a.drop:]
    mp4 = a.out_prefix.with_suffix(".mp4")
    r = subprocess.run([a.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(a.video),
                        "-vf", f"trim=start={cut:.3f},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high", "-an",
                        "-metadata", f"title={a.title}", "-movflags", "+faststart", str(mp4)], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr, file=sys.stderr)
        return 1
    srt, vtt = ["" for _ in range(2)]
    for i, (s, e, text) in enumerate(kept, 1):
        srt += f"{i}\n{stamp(s - cut, ',')} --> {stamp(e - cut, ',')}\n{text}\n\n"
        vtt += f"{stamp(s - cut, '.')} --> {stamp(e - cut, '.')}\n{text}\n\n"
    a.out_prefix.with_suffix(".srt").write_text(srt, encoding="utf-8")
    a.out_prefix.with_suffix(".vtt").write_text("WEBVTT\n\n" + vtt, encoding="utf-8")
    print(f"cut {cut:.2f} s ({int(round(frames))} frames), {len(kept)} cues kept -> {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
