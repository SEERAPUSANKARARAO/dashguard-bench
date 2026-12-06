#!/usr/bin/env python3
"""Attach a voice-over to the walkthrough video, one audio clip per subtitle cue.

Input : demo/dashguard_walkthrough.mp4 (silent, subtitles burned in) and demo/dashguard_walkthrough.srt
        a folder with one audio file per cue, named cue_01.<ext> ... cue_37.<ext> (wav, mp3, m4a, ogg or flac),
        in cue order, the text of each being the matching block of demo/narration.txt.
Output: demo/dashguard_walkthrough_voiced.mp4 (video stream copied untouched, audio added; subtitles stay burned in).

Each clip is placed at the start time of its cue. A clip longer than its cue slot would run into the next cue: the
script reports it and, with --max-speedup (for example 1.15), speeds that clip up by at most that factor.

No network, no speech service and no key is used here: the audio files come from wherever you made them.

    python3 demo/add_voiceover.py --audio-dir /path/to/clips
    python3 demo/add_voiceover.py --audio-dir /path/to/clips --max-speedup 1.15 --out /tmp/test.mp4
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_FFMPEG = "/home/sankararao.seerapu/.cache/uv/archive-v0/5WIHb7vv6WrbBnEm/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
EXTS = (".wav", ".mp3", ".m4a", ".ogg", ".flac")


def parse_srt(path: Path):
    cues = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[1]) if len(lines) >= 2 else None
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        cues.append((start, end, " ".join(lines[2:])))
    return cues


def duration(ffmpeg: str, path: Path) -> float:
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
    if not m:
        raise SystemExit(f"cannot read the duration of {path}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio-dir", required=True, type=Path)
    ap.add_argument("--video", type=Path, default=HERE / "dashguard_walkthrough.mp4")
    ap.add_argument("--srt", type=Path, default=HERE / "dashguard_walkthrough.srt")
    ap.add_argument("--out", type=Path, default=HERE / "dashguard_walkthrough_voiced.mp4")
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    ap.add_argument("--max-speedup", type=float, default=1.0, help="speed up a clip that overruns its cue by at most this factor (default 1.0 = never)")
    ap.add_argument("--gap", type=float, default=0.0, help="seconds of silence to keep between the end of a clip and the next cue (default 0.0); clips are sped up to fit slot minus gap")
    args = ap.parse_args()

    cues = parse_srt(args.srt)
    clips = []
    for i in range(1, len(cues) + 1):
        found = [args.audio_dir / f"cue_{i:02d}{e}" for e in EXTS if (args.audio_dir / f"cue_{i:02d}{e}").exists()]
        if not found:
            print(f"missing audio for cue {i} (cue_{i:02d}.<wav|mp3|m4a|ogg|flac>)", file=sys.stderr)
            return 2
        clips.append(found[0])
    vid_len = duration(args.ffmpeg, args.video)

    inputs, filters, labels = [], [], []
    problems = 0
    for i, ((start, end, _text), clip) in enumerate(zip(cues, clips)):
        slot = (cues[i + 1][0] if i + 1 < len(cues) else vid_len) - start
        d = duration(args.ffmpeg, clip)
        speed = 1.0
        slot = max(slot - args.gap, 0.1)
        if d > slot:
            need = d / slot
            if need <= args.max_speedup:
                speed = need
                print(f"cue {i + 1}: clip {d:.2f}s in a {slot:.2f}s slot, speeding up x{need:.3f}")
            else:
                problems += 1
                print(f"cue {i + 1}: clip {d:.2f}s overruns its {slot:.2f}s slot by {d - slot:.2f}s (it will overlap the next cue); shorten the text or raise --max-speedup", file=sys.stderr)
        inputs += ["-i", str(clip)]
        chain = f"[{i + 1}:a]aresample=48000,aformat=channel_layouts=mono"
        if speed > 1.0:
            chain += f",atempo={speed:.4f}"
        chain += f",adelay={int(round(start * 1000))}:all=1[a{i}]"
        filters.append(chain)
        labels.append(f"[a{i}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0,apad=whole_dur={vid_len:.3f}[aout]")
    cmd = [args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(args.video), *inputs,
           "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{vid_len:.3f}", "-movflags", "+faststart", str(args.out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1500:], file=sys.stderr)
        return r.returncode
    print(f"wrote {args.out} ({duration(args.ffmpeg, args.out):.2f}s, {len(cues)} clips, {problems} overrun(s))")
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
