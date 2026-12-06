#!/usr/bin/env python3
"""Put an opening card and a closing card around the walkthrough picture and shift the captions to match.

Opening card: project name, team name, caption "We are team <team>, and this is DashGuard Bench, the project we worked on. Let's start."
Closing card: "Thank you" and the team name, caption "Thank you."
The cards use the same fonts, colours and caption bar as the recorded scenes (they are rendered with the same CSS in
headless Chromium) and are encoded with the same x264 settings (preset slow, crf 19, yuv420p, High, 25 fps), then joined
to the picture with the ffmpeg concat demuxer WITHOUT re-encoding the picture. If the join cannot be done without
re-encoding, the script says so and stops.

    python3 demo/add_bookends.py --video demo/voiced_src/dashguard_walkthrough_nointro.mp4 \
        --srt demo/voiced_src/dashguard_walkthrough_nointro.srt --out-prefix demo/voiced_src/dashguard_walkthrough_bookends \
        --team Looper --intro-secs 6.8 --outro-secs 4.0

Writes <prefix>.mp4 (no audio), <prefix>.srt and <prefix>.vtt. Card durations must be whole frames at 25 fps.
Then run demo/prepare_voiceover_clips.py with --map demo/voiceover/clipmap.json and demo/add_voiceover.py.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DEFAULT_FFMPEG = "/home/sankararao.seerapu/.cache/uv/archive-v0/5WIHb7vv6WrbBnEm/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2"
FPS, W, H = 25, 1280, 720
T = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")

BAR = ("position:fixed;left:0;right:0;bottom:0;min-height:104px;box-sizing:border-box;padding:10px 56px 12px;background:#04070d;"
       "border-top:4px solid #f2a900;color:#ffffff;font:600 26px/1.3 'DejaVu Sans','Liberation Sans',Arial,sans-serif;text-align:center;"
       "display:flex;align-items:center;justify-content:center")


def card_html(css_base: str, eyebrow: str, h1: str, h1_size: int, team: str, sub: str, caption: str) -> str:
    e = html.escape
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>card</title><style>{css_base}
.card{{position:absolute;inset:0 0 112px 0;display:flex;flex-direction:column;justify-content:center;padding:0 90px}}
.eyebrow{{font:600 18px 'DejaVu Sans Mono',monospace;letter-spacing:.18em;color:#f2a900;text-transform:uppercase;margin-bottom:26px}}
h1{{font-size:{h1_size}px;line-height:1.1;margin:0 0 30px;font-weight:700}}
.team{{font-size:54px;font-weight:700;margin:0 0 18px}} .team b{{color:#f2a900}}
.sub{{font-size:28px;color:#c6d0e2}}
</style></head><body>
<div class="card"><div class="eyebrow">{e(eyebrow)}</div><h1>{e(h1)}</h1><div class="team">Team <b>{e(team)}</b></div><div class="sub">{e(sub)}</div></div>
<div style="{BAR}"><span style="display:block;max-width:1170px">{e(caption)}</span></div>
</body></html>"""


def stamp(x: float, sep: str) -> str:
    ms = int(round(max(x, 0.0) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def read_srt(p: Path):
    out = []
    for block in re.split(r"\n\s*\n", p.read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        g = [int(x) for x in T.match(lines[1]).groups()]
        out.append([g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, "\n".join(lines[2:])])
    return out


def duration(ffmpeg: str, path: Path) -> float:
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr, file=sys.stderr)
        raise SystemExit(1)
    return r


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--srt", type=Path, required=True)
    ap.add_argument("--out-prefix", type=Path, required=True)
    ap.add_argument("--team", required=True)
    ap.add_argument("--intro-secs", type=float, default=6.8)
    ap.add_argument("--outro-secs", type=float, default=4.0)
    ap.add_argument("--intro-caption", default=None)
    ap.add_argument("--outro-caption", default="Thank you.")
    ap.add_argument("--title", default="DashGuard Bench: pipeline walkthrough", help="metadata title of the mp4")
    ap.add_argument("--ffmpeg", default=DEFAULT_FFMPEG)
    a = ap.parse_args()
    for name, v in (("intro", a.intro_secs), ("outro", a.outro_secs)):
        if abs(v * FPS - round(v * FPS)) > 1e-6:
            print(f"--{name}-secs {v} is not a whole number of frames at {FPS} fps", file=sys.stderr)
            return 1
    intro_cap = a.intro_caption or f"We are team {a.team}, and this is DashGuard Bench, the project we worked on. Let's start."

    import make_walkthrough as mw  # same CSS and the same Chromium as the recorded scenes
    from playwright.sync_api import sync_playwright

    tmp = Path(tempfile.mkdtemp(prefix="dg_bookends_"))
    cards = {
        "intro": card_html(mw.CSS_BASE, "Innodata AI Hackathon 2026 · Track 2 · Visual Task Factory", "DashGuard Bench", 84, a.team,
                           "Pipeline walkthrough", intro_cap),
        "outro": card_html(mw.CSS_BASE, "DashGuard Bench · Innodata AI Hackathon 2026", "Thank you", 110, a.team,
                           "Visual Task Factory · Track 2", a.outro_caption),
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=mw.find_chromium())
        page = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1).new_page()
        for k, h in cards.items():
            (tmp / f"{k}.html").write_text(h, encoding="utf-8")
            page.goto((tmp / f"{k}.html").as_uri())
            page.wait_for_timeout(300)
            page.screenshot(path=str(tmp / f"{k}.png"))
        browser.close()

    # Same colour tags as the recorded picture (limited range, BT.601 matrix, "tv, bt470bg"); the first segment's tags
    # are the ones the joined file carries, so without this players could guess BT.709 for the whole video.
    enc = ["-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high", "-an", "-r", str(FPS),
           "-colorspace", "bt470bg", "-color_range", "tv"]
    for k, secs in (("intro", a.intro_secs), ("outro", a.outro_secs)):
        run([a.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-t", f"{secs:.2f}",
             "-i", str(tmp / f"{k}.png"), "-vf", f"scale={W}:{H}:flags=lanczos,format=yuv420p", *enc, str(tmp / f"{k}.mp4")])
    listing = tmp / "list.txt"
    listing.write_text("".join(f"file '{p}'\n" for p in (tmp / "intro.mp4", a.video.resolve(), tmp / "outro.mp4")), encoding="utf-8")
    mp4 = a.out_prefix.with_suffix(".mp4")
    run([a.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
         "-metadata", f"title={a.title}", "-movflags", "+faststart", str(mp4)])

    cues = read_srt(a.srt)
    main_len = duration(a.ffmpeg, a.video)  # the picture's real length (the last caption may end a few frames before it)
    cues[-1][1] = max(cues[-1][1], main_len)
    new = [[0.0, a.intro_secs, intro_cap]] + [[s + a.intro_secs, e + a.intro_secs, t] for s, e, t in cues]
    new.append([a.intro_secs + main_len, a.intro_secs + main_len + a.outro_secs, a.outro_caption])
    srt = "".join(f"{i}\n{stamp(s, ',')} --> {stamp(e, ',')}\n{t}\n\n" for i, (s, e, t) in enumerate(new, 1))
    vtt = "WEBVTT\n\n" + "".join(f"{stamp(s, '.')} --> {stamp(e, '.')}\n{t}\n\n" for s, e, t in new)
    a.out_prefix.with_suffix(".srt").write_text(srt, encoding="utf-8")
    a.out_prefix.with_suffix(".vtt").write_text(vtt, encoding="utf-8")
    print(f"intro {a.intro_secs:.2f} s + picture {main_len:.2f} s + outro {a.outro_secs:.2f} s = {a.intro_secs + main_len + a.outro_secs:.2f} s, "
          f"{len(new)} captions -> {mp4}   (cards kept in {tmp})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
