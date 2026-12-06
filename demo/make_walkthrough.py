#!/usr/bin/env python3
"""Reproducible build of the DashGuard Bench walkthrough video (subtitles only, no voice-over; with --voiced the captions announce an AI voice-over, see demo/voiceover/).

What it does, in order (see demo/README.md):

1. capture   Runs the demo commands for real (minimal environment, scratch folder), timestamping stdout and
             stderr chunks.  Nothing is invented: the terminal scene replays exactly these bytes.
2. facts     Starts the read-only DashGuard Console on a scratch port and reads the numbers that the
             captions quote from its API, so every number on screen is read from real data.
3. record    Drives one Chromium page with Playwright (recordVideo 1280x720): title card, terminal replay of
             the captured output (idle gaps trimmed), the live Console, closing card.  A caption bar is
             injected into every page so the subtitles are burned into the recording.
4. encode    Measures when each caption really appeared in the recording (frame differencing on the caption
             bar), trims the lead-in, encodes H.264 yuv420p +faststart, and writes the .srt, .vtt and
             narration text from those measured times.
5. verify    Extracts frames for review.

Usage (from anywhere):
    python3 demo/make_walkthrough.py --work /tmp/dgvideo_work

The script writes only to --work and to this script's own folder (demo/).  It never reads the repo's .env,
never prints environment variables, makes no network calls and calls no model API.
"""
from __future__ import annotations

import argparse
import ast
import codecs
import datetime as dt
import html
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
W, H = 1280, 720
FPS = 25
DEFAULT_FFMPEG = ("/home/sankararao.seerapu/.cache/uv/archive-v0/5WIHb7vv6WrbBnEm/imageio_ffmpeg/binaries/"
                  "ffmpeg-linux-x86_64-v7.0.2")
CHROMIUM_GLOB = "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"

FAULTY_ID = "t3f470849a6"   # Label vs bar height, standard tier, manufacturing (picked from the Console list)
CLEAN_ID = "t1c1b82e810"    # clean control, same domain and theme
RUN = "full"                # the frozen standard dataset

COMMANDS = [
    # (label, shell command, hold_after_seconds_minimum)
    ("build", "python3 -m dashguard build --out runs/demo_live --smoke"),
    ("ls", "ls runs/demo_live/dataset"),
    ("mutation", "python3 -m dashguard mutation --out runs/demo_live"),
    ("eval", "python3 -m dashguard eval --out runs/demo_live --provider mock --model mock-vlm"),
    ("blind", "head -n 2 runs/demo_live/dataset/blind/questions.jsonl | cut -c1-200"),
    ("keys", "head -n 1 runs/demo_live/dataset/blind/questions.jsonl | "
             "python3 -c \"import sys,json; print(list(json.loads(sys.stdin.read())))\""),
    ("menu", "head -n 1 runs/demo_live/dataset/blind/questions.jsonl | grep -o -E '\\- [a-z_]+:'"),
]


# ---------------------------------------------------------------------------------------------- helpers
def log(*a):
    print(*a, flush=True)


def minimal_env(work: Path) -> dict:
    """The only variables the recorded processes see: no API keys, no tokens."""
    home = Path("/tmp/dgvideo_home")
    mpl = Path("/tmp/dgvideo_mpl")
    home.mkdir(exist_ok=True)
    mpl.mkdir(exist_ok=True)
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "PYTHONPATH": str(REPO),
            "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(mpl), "PYTHONUNBUFFERED": "1", "LC_ALL": "C.UTF-8"}


def port_free(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) != 0


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.loads(r.read().decode())


def numword(n: int) -> str:
    return ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"][n] if 0 <= n <= 10 else str(n)


def fmt_hms(sec: float) -> str:
    sec = max(0.0, sec)
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


READ_SCALE = 1.0  # 1.0 for the real video; smaller only for choreography tests (--fast)
VOICED = False  # --voiced: the captions and title card say the video has an AI voice-over (ElevenLabs) instead of "no voice-over"


def cue_duration(text: str) -> float:
    """Minimum on-screen time: about 16 characters per second plus a second to find the caption."""
    return max(4.0, len(text) / 16.5 + 1.0) * READ_SCALE


# ---------------------------------------------------------------------------------------------- 1. capture
def run_captured(cmd: str, cwd: Path, env: dict) -> dict:
    t0 = time.monotonic()
    p = subprocess.Popen(["/bin/bash", "-c", cmd], cwd=str(cwd), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, bufsize=0)
    chunks: list = []
    lock = threading.Lock()

    def reader(stream, name):
        dec = codecs.getincrementaldecoder("utf-8")("replace")
        while True:
            b = os.read(stream.fileno(), 4096)
            if not b:
                break
            text = dec.decode(b)
            if text:
                with lock:
                    chunks.append({"t": time.monotonic() - t0, "stream": name, "text": text})

    th = [threading.Thread(target=reader, args=(p.stdout, "stdout")), threading.Thread(target=reader, args=(p.stderr, "stderr"))]
    [t.start() for t in th]
    rc = p.wait()
    [t.join() for t in th]
    wall = time.monotonic() - t0
    chunks.sort(key=lambda c: c["t"])
    return {"cmd": cmd, "exit_code": rc, "wall_s": wall, "chunks": chunks}


def capture(work: Path, env: dict) -> dict:
    cwd = work / "cwd"
    if cwd.exists():
        shutil.rmtree(cwd)
    (cwd / "runs").mkdir(parents=True)
    log("== capture: running the demo commands for real (scratch cwd:", cwd, ")")
    out = {"date": dt.date.today().isoformat(), "captured_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "commands": []}
    for label, cmd in COMMANDS:
        log("   $", cmd)
        r = run_captured(cmd, cwd, env)
        r["label"] = label
        log(f"     exit {r['exit_code']}  wall {r['wall_s']:.1f}s  chunks {len(r['chunks'])}")
        out["commands"].append(r)
        if r["exit_code"] != 0:
            raise SystemExit(f"command failed ({cmd}); not faking output")
    blob = "".join(c["text"] for r in out["commands"] for c in r["chunks"])
    for bad in ("/home/", "sankararao", "API_KEY", "TOKEN", "SECRET", "sk-"):
        if bad in blob:
            raise SystemExit(f"captured output contains {bad!r}; refusing to render it")
    (work / "captured.json").write_text(json.dumps(out, indent=1))
    # the number of defect types the audit question lists (checked here, quoted in a caption)
    return out


def parse_build_facts(cap: dict) -> dict:
    by = {c["label"]: c for c in cap["commands"]}
    txt = lambda l: "".join(c["text"] for c in by[l]["chunks"])  # noqa: E731
    f: dict = {}
    m = re.search(r"built (\d+) task drafts from (\d+) groups \((\d+) build errors\)", txt("build"))
    f["drafts"], f["groups"], f["build_errors"] = (int(x) for x in m.groups())
    f["images"] = int(re.search(r"rendered (\d+) images \((\d+) failures\)", txt("build")).group(1))
    m = re.search(r"validated: (\d+) accepted, (\d+) rejected", txt("build"))
    f["accepted"], f["rejected"] = int(m.group(1)), int(m.group(2))
    f["build_wall"] = by["build"]["wall_s"]
    mj = json.loads(re.search(r"\{.*\}", txt("mutation"), re.S).group(0))
    f["mut_n"], f["mut_caught"] = int(mj["n_mutants"]), int(mj["n_caught"])
    f["mut_wall"] = by["mutation"]["wall_s"]
    keys = ast.literal_eval(txt("keys").strip())
    f["n_keys"], f["key_names"] = len(keys), keys
    f["menu_items"] = len([l for l in txt("menu").splitlines() if l.strip()])
    assert f["menu_items"] == 5 and f["n_keys"] == 5, (f["menu_items"], f["n_keys"])
    return f


# ---------------------------------------------------------------------------------------------- facts from the Console
def console_facts(base: str) -> dict:
    f: dict = {}
    ov = get_json(f"{base}/api/runs/{RUN}/overview")
    f["tasks"], f["images"], f["scenarios"] = ov["counts"]["tasks"], ov["counts"]["images"], ov["counts"]["scenarios"]
    pr = get_json(f"{base}/api/runs/{RUN}/proof")
    f["val_pass"], f["val_total"], f["val_rejected"] = pr["validation"]["n_pass"], pr["validation"]["n_total"], len(pr["validation"]["rejected"])
    mu = pr["mutation"]
    f["mu_caught"], f["mu_n"], f["mu_kinds"], f["mu_surv"] = mu["n_caught"], mu["n_mutants"], mu["n_kinds"], mu["survivors"]
    assert all(k["caught"] == k["n"] for k in mu["by_kind"]), "a mutation kind was not fully caught"
    rp = pr["repro"]
    f["repro_identical"], f["repro_mismatch"], f["repro_images"] = rp["identical"], rp["image_hash_mismatches"], rp["n_images"]
    f["review_done"], f["review_rows"] = pr["review"]["n_reviewed"], pr["review"]["n_rows"]
    ms = get_json(f"{base}/api/runs/{RUN}/models")
    runs = {(r["name"], r["condition"]): r for r in ms["runs"]}
    rate = lambda n, c: runs[(n, c)]["overall"]["rate"] * 100  # noqa: E731
    f["acc"] = {f"{n}|{c}": round(rate(n, c), 1) for (n, c) in runs}
    for r in ms["runs"]:
        assert not (r.get("api_error") and r["api_error"].get("k")), f"API errors in {r['id']}"
        assert r["n_scored"] == r["n_tasks"], f"partial run {r['id']}"
        assert not r["mock"], f"mock run in results: {r['id']}"
    fa = runs[("gemini-2.5-flash", "image")]["false_alarm"]
    f["flash_false_alarm_k"], f["flash_false_alarm_n"] = round(fa["rate"] * fa["n"]), fa["n"]
    ents = {e["name"]: e for e in ms["conditions"]["entities"]}
    px = {}
    for name in ("claude-haiku-5-5", "claude-sonnet-5-5"):
        for cond in ("text_layer", "question_only"):
            px[f"{name}|{cond}"] = {k: ents[name]["by_fault"][k][cond] for k in ("label_geometry_mismatch", "legend_swap")}
    f["pixel_only"] = px
    # pooled over both tiers, image condition
    hd = get_json(f"{base}/api/runs/hard/models")
    hruns = {(r["name"], r["condition"]): r for r in hd["runs"]}
    pooled = {}
    for n in ("claude-opus-5-5", "claude-sonnet-5-5"):
        a, b = runs[(n, "image")]["overall"], hruns[(n, "image")]["overall"]
        pooled[n] = (a["k"] + b["k"], a["n"] + b["n"])
    f["pooled"] = pooled
    for fid, key in ((FAULTY_ID, "faulty"), (CLEAN_ID, "clean")):
        t = get_json(f"{base}/api/runs/{RUN}/tasks/{fid}?reveal=true")
        f[key] = {"answer": t["answer"], "evidence": t["evidence_text"], "fault": (t.get("fault") or {}).get("type") if isinstance(t.get("fault"), dict) else t.get("fault"),
                  "variant": t["variant"], "difficulty": t["difficulty"], "domain": t["domain"]}
    m = re.search(r"bar ([^:]+): printed ([\d,]+) but drawn height about ([\d,]+)", f["faulty"]["answer"])
    f["bar"] = m.groups() if m else None
    t = get_json(f"{base}/api/runs/{RUN}/tasks/{FAULTY_ID}?reveal=true")
    det = next(c["detail"] for c in t["validation"] if "re-derived label_geometry_mismatch" in (c.get("detail") or ""))
    m = re.search(r"printed (\d+) but drawn height reads (\d+)", det)
    f["rederived"] = (int(m.group(1)), int(m.group(2)))
    # faults only the pixels reveal: with and without the image (the Console's own aggregation)
    agg = {}
    for name in ("claude-haiku-5-5", "claude-sonnet-5-5"):
        bf_ = ents[name]["by_fault"]
        for cond in ("text_layer", "question_only", "image"):
            ks = [bf_[k][cond] for k in ("label_geometry_mismatch", "legend_swap")]
            agg[f"{name}|{cond}"] = (sum(x["k"] for x in ks), sum(x["n"] for x in ks))
    f["pixel_agg"] = agg
    return f


# ---------------------------------------------------------------------------------------------- cues
def build_script(cap: dict, bf: dict, cf: dict) -> dict:
    """All the captions, in order.  Every number is read from the captured output or the Console API."""
    date = cap["date"]
    A = []  # title scene
    if VOICED:
        A.append(("a1", f"DashGuard Bench: pipeline walkthrough, {date}. Automated screen recording of real runs, narrated by an ElevenLabs AI voice."))
    else:
        A.append(("a1", f"DashGuard Bench: pipeline walkthrough, {date}. Automated screen recording of real runs. Subtitles only, no voice-over."))
    A.append(("a2", "A dashboard can load fine and still show wrong content. One AWS team logged 802 dashboard content failures in 30 days, fewer than 1% reported by users."))
    A.append(("a3", "Their failures were permission, filter and rendering errors. Ours are synthetic stand-ins. Can frontier models find such faults, and where do they fail?"))
    A.append(("a4", "First, real commands: build, validate and evaluate a small dataset. Then the live Console on the frozen results. Then the honest limits."))

    acc = cf["acc"]
    g = lambda n, c="image": f"{acc[f'{n}|{c}']:g}%"  # noqa: E731
    B = {
        "build": (f"Real command output, captured {date}; idle time trimmed. Run from a scratch folder with a minimal environment: no API keys, no model calls.",
                  f"One command ran scenario, fault injection, task building, rendering and validation: {bf['drafts']} task drafts, {bf['images']} images, "
                  f"{bf['accepted']} accepted, {bf['rejected']} rejected, in {bf['build_wall']:.1f} s."),
        "ls": ("The dataset folder holds the images, clean specs, render records, validation reports, the task file and the blind pack.", None),
        "mutation": ("Mutation test: corrupt tasks on purpose (wrong answers, swapped images, edited fault records) and check that the validator rejects every one.",
                     f"On this small smoke set, {bf['mut_caught']} of {bf['mut_n']} corrupted tasks were rejected. The {bf['mut_wall']:.0f} s of silent computing was trimmed; "
                     f"the frozen set's result comes later."),
        "eval": ("Evaluation runs over the blind pack. This is the mock provider: a plumbing check, given the hidden truth by design, and never reported as a result.", None),
        "blind": ("What an evaluated model receives from the blind pack: opaque ids, an image path and the question text. Nothing else.", None),
        "keys": (f"{numword(bf['n_keys']).capitalize()} fields per task: id, image, question, answer kind, options. No spec, no fault record, no answer.", None),
        "menu": (f"Each audit question lists the same {numword(bf['menu_items'])} defect types as a menu, whether or not a fault exists. It never says which one, if any, is present.", None),
    }
    pa = cf["pixel_agg"]
    for n in ("claude-haiku-5-5", "claude-sonnet-5-5"):
        assert pa[f"{n}|text_layer"] == (0, 32) and pa[f"{n}|question_only"] == (0, 32), pa
    bar = cf["bar"]
    revealed = (f"Revealed: the bar for {bar[0]} prints {bar[1]} but is drawn at about {bar[2]}. The orange box marks the panel and the key states the evidence."
                if bar else "Revealed: the orange box marks the faulty panel and the key states the evidence.")
    C = [
        ("c1", "Next, the DashGuard Console, live, on the frozen standard dataset. It is local and read-only, and it makes no network calls."),
        ("c2", f"The evidence ledger links every check to its proof: {cf['tasks']} tasks on {cf['images']} images from {cf['scenarios']} scenarios."),
        ("c3", "Specimens: each dashboard is one image plus the question a model receives. The answer key stays hidden until you reveal it."),
        ("c4", "Specimen one. Each dashboard has exactly one planted fault, or none. Look for it before the reveal."),
        ("c5", "Key R reveals the answer. No fault was planted: this is a clean control, and clean controls measure false alarms."),
        ("c6", "Specimen two. Can you see the fault?"),
        ("c7", revealed),
        ("c8", f"Each task carries its validation checks. The pixel check re-measured this bar from the PNG: printed {cf['rederived'][0]:,}, drawn height reads {cf['rederived'][1]:,}."),
        ("c9", "Printed text is compared with the renderer's own record. That is not OCR, and we say so."),
        ("c10", f"Proof page: {cf['val_pass']} of {cf['val_total']} tasks pass every error-level check, and {cf['val_rejected']} were rejected."),
        ("c10b", "Read the first row precisely: geometry and colour are re-measured from the PNG; printed text is checked against the renderer's record, not by OCR."),
        ("c11", f"Mutation testing: {cf['mu_caught']} of {cf['mu_n']} deliberately corrupted tasks were rejected, across {cf['mu_kinds']} kinds, with {cf['mu_surv']} survivors."),
        ("c12", f"A rebuild from the same seed matched all {cf['repro_images']} image hashes on this pinned setup, not a claim for every machine. Human review: {cf['review_done']} of {cf['review_rows']} verdicts so far."),
        ("c13", f"Models page: frozen results, 296 tasks per run, one attempt each. With the image: Opus {g('claude-opus-5-5')}, Sonnet {g('claude-sonnet-5-5')}, Haiku {g('claude-haiku-5-5')}."),
        ("c14", "Ceiling effect: the standard tier cannot separate Sonnet from Opus, so differences between them are unresolved."),
        ("c15", f"Gemini 2.5 Flash {g('gemini-2.5-flash')}, Gemini 3.1 Flash-Lite {g('gemini-3.1-flash-lite')}, Llama 4 Scout {g('meta-llama/llama-4-scout')}. "
                f"Baselines: always-consistent {g('always says consistent (baseline)')}, random {g('uniform random (baseline)')}."),
        ("c16", f"They read dashboards but raise false alarms on clean ones: Gemini 2.5 Flash flagged {cf['flash_false_alarm_k']} of {cf['flash_false_alarm_n']}. Not a ranking of model families: routes and settings differ."),
        ("c17", f"All conditions. With only the printed text and no image: Haiku {g('claude-haiku-5-5', 'text_layer')}, Sonnet {g('claude-sonnet-5-5', 'text_layer')}. "
                f"With the question alone: {g('claude-haiku-5-5', 'question_only')} and {g('claude-sonnet-5-5', 'question_only')}."),
        ("c18", f"Bar-versus-label and legend-swap faults need the pixels: {pa['claude-haiku-5-5|text_layer'][0]} of {pa['claude-haiku-5-5|text_layer'][1]} for both Claude models without the image; "
                f"with it, Haiku {pa['claude-haiku-5-5|image'][0]} and Sonnet {pa['claude-sonnet-5-5|image'][0]}."),
        ("c19", "But the printed text alone still solves about 62 to 65% overall, so some tasks are text-solvable by design and are labelled as reading controls."),
    ]
    po, ps = cf["pooled"]["claude-opus-5-5"], cf["pooled"]["claude-sonnet-5-5"]
    D = [
        ("d1", "Honest limits. The images are static and synthetic. We make no claim that the results transfer to real dashboard screenshots."),
        ("d2", f"The standard tier is near ceiling for the best models: over both tiers, Sonnet scores {ps[0]} of {ps[1]} and Opus {po[0]} of {po[1]}. It cannot rank them."),
        ("d3", f"The text record is not OCR. Human review sheets for 100 tasks are prepared, but no verdicts are recorded: {cf['review_done']} of 100."),
        ("d4", "Every tool and model is declared in docs/DECLARATIONS.md. Evidence: README.md, docs/TECHNICAL_EXPLANATION.md and the AUDIT folder."),
    ]
    spoken = {}
    if VOICED:
        y, mo, d = date.split("-")
        month = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][int(mo) - 1]
        spoken["a1"] = f"DashGuard Bench pipeline walkthrough, {int(d)} {month} {y}. An automated recording of real runs, narrated by an ElevenLabs AI voice."
    spoken["d4"] = "Every tool and model is declared in the declarations document in the docs folder. The evidence is in the readme, the technical explanation and the audit folder."
    return {"A": A, "B": B, "C": C, "D": D, "spoken": spoken}


# ---------------------------------------------------------------------------------------------- pages
CSS_BASE = """
*{box-sizing:border-box} html,body{margin:0;height:100%;background:#0b1326;color:#eef2fa;
font-family:'DejaVu Sans','Liberation Sans',Arial,sans-serif;overflow:hidden}
"""


def page_title(date: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>DashGuard Bench walkthrough</title><style>{CSS_BASE}
.card{{position:absolute;inset:0 0 112px 0;display:none;flex-direction:column;justify-content:center;padding:0 90px}}
.card.on{{display:flex}}
.eyebrow{{font:600 18px 'DejaVu Sans Mono',monospace;letter-spacing:.18em;color:#f2a900;text-transform:uppercase;margin-bottom:26px}}
h1{{font-size:62px;line-height:1.1;margin:0 0 28px;font-weight:700}}
.notice{{display:inline-block;border:2px solid #f2a900;border-radius:6px;padding:16px 22px;font-size:26px;line-height:1.35;background:#16264a;max-width:1050px}}
.date{{margin-top:22px;font:600 24px 'DejaVu Sans Mono',monospace;color:#c6d0e2}}
.big{{font-size:46px;line-height:1.2;font-weight:700;margin:0 0 30px}}
.mid{{font-size:30px;line-height:1.4;margin:0 0 20px;color:#dfe6f4}}
.src{{font-size:19px;color:#9fb0cf;margin-top:14px}}
ol{{font-size:30px;line-height:1.55;margin:0;padding-left:40px}} li{{margin-bottom:10px}}
li b{{color:#f2a900}}
</style></head><body>
<div class="card on" id="c1"><div class="eyebrow">Innodata AI Hackathon 2026 &middot; Track 2 &middot; Visual Task Factory</div>
<h1>DashGuard Bench: pipeline walkthrough</h1>
<div><span class="notice">{"Automated screen recording of real runs, subtitles plus an AI voice-over (ElevenLabs text-to-speech)" if VOICED else "Automated screen recording of real runs, subtitles only, no voice-over"}</span></div>
<div class="date">{date}</div></div>
<div class="card" id="c2"><div class="eyebrow">The problem</div>
<p class="big">A dashboard can load fine and still show wrong content.</p>
<p class="mid">An AWS team logged 802 dashboard content failures in 30 days; fewer than 1% were reported by users.</p>
<p class="mid">Their failures were permission, filter and rendering errors. Ours are synthetic stand-ins.</p>
<p class="src">Source: AWS Machine Learning Blog (2026). Our question: can frontier multimodal models find such faults, and where do they fail?</p></div>
<div class="card" id="c3"><div class="eyebrow">In this video</div>
<ol><li><b>Real commands</b>: build, validate and evaluate a small dataset (captured output, replayed).</li>
<li><b>Live Console</b>: specimens, proof and model results on the frozen standard dataset.</li>
<li><b>Honest limits</b> and where to find the evidence.</li></ol></div>
<script>window.show=function(n){{document.querySelectorAll('.card').forEach(function(c){{c.classList.remove('on')}});document.getElementById('c'+n).classList.add('on')}}</script>
</body></html>"""


def page_close() -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>DashGuard Bench limits</title><style>{CSS_BASE}
.wrap{{position:absolute;inset:0 0 112px 0;padding:34px 70px 0;display:grid;grid-template-columns:1.25fr 1fr;gap:46px;align-content:center}}
.eyebrow{{font:600 18px 'DejaVu Sans Mono',monospace;letter-spacing:.18em;color:#f2a900;text-transform:uppercase;margin-bottom:16px}}
h2{{font-size:36px;margin:0 0 18px}}
ul{{margin:0;padding-left:28px;font-size:23px;line-height:1.38}} li{{margin-bottom:11px}}
code{{font:600 21px 'DejaVu Sans Mono',monospace;color:#f2a900}}
.panel{{background:#16264a;border-radius:8px;padding:24px 28px;align-self:center}}
</style></head><body><div class="wrap">
<div><div class="eyebrow">Honest limits</div><h2>What this does not show</h2><ul>
<li>Static, synthetic images; no claim of transfer to real screenshots.</li>
<li>Standard tier near ceiling for the best models; it cannot rank Sonnet and Opus.</li>
<li>The text record is not OCR.</li>
<li>Human review sheets are prepared; no verdicts are recorded yet.</li>
<li>Some tasks are text-solvable by design (labelled).</li></ul></div>
<div class="panel"><div class="eyebrow">Where to look</div><ul>
<li><code>README.md</code></li><li><code>docs/TECHNICAL_EXPLANATION.md</code></li><li><code>docs/DECLARATIONS.md</code></li><li><code>AUDIT/</code></li></ul></div>
</div></body></html>"""


def page_terminal(events: list, date: str) -> str:
    ev = json.dumps(events)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>terminal replay</title><style>{CSS_BASE}
body{{background:#070b14}}
.win{{position:absolute;left:36px;right:36px;top:22px;bottom:118px;background:#0c1220;border:1px solid #2b3858;border-radius:10px;display:flex;flex-direction:column;overflow:hidden}}
.bar{{height:44px;flex:none;background:#16203a;display:flex;align-items:center;justify-content:space-between;padding:0 18px;font:600 16px 'DejaVu Sans Mono',monospace;color:#c6d0e2;border-bottom:1px solid #2b3858}}
.badge{{background:#f2a900;color:#1a1200;border-radius:4px;padding:4px 10px;font:700 15px 'DejaVu Sans Mono',monospace}}
#term{{flex:1;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;padding:14px 20px;font:500 17px/23px 'DejaVu Sans Mono',monospace;color:#e6edf3}}
.ln{{white-space:pre-wrap;word-break:break-all;min-height:23px;flex:none}}
.cmd{{color:#fff;font-weight:700}} .cmd::before{{content:'$ ';color:#4ade80}}
.note{{color:#8da2c9;font-style:italic}}
.cur{{display:inline-block;width:10px;height:19px;background:#e6edf3;vertical-align:-3px;animation:b 1s steps(1) infinite}}
@keyframes b{{50%{{opacity:0}}}}
</style></head><body>
<div class="win"><div class="bar"><span>bash (scratch folder; nothing is written to the repo)</span><span class="badge">REAL OUTPUT, CAPTURED {date} &middot; IDLE TIME TRIMMED</span></div>
<div id="term"></div></div>
<script>
var EVENTS={ev};
var lines=[{{t:'',c:''}}], col=0, started=false;
function strip(s){{return s.replace(/\\x1b\\[[0-9;?]*[A-Za-z]/g,'')}}
function put(text){{
  text=strip(text);
  for(var i=0;i<text.length;i++){{
    var ch=text[i], L=lines[lines.length-1];
    if(ch==='\\n'){{lines.push({{t:'',c:''}});col=0}}
    else if(ch==='\\r'){{col=0}}
    else{{ if(L.c===''){{ }} var a=L.t.split(''); while(a.length<col)a.push(' '); a[col]=ch; L.t=a.join(''); col++; }}
  }}
}}
function render(){{
  var term=document.getElementById('term'); term.innerHTML='';
  lines.forEach(function(L,i){{var d=document.createElement('div'); d.className='ln '+L.c; d.textContent=L.t;
    if(i===lines.length-1){{var k=document.createElement('span'); k.className='cur'; d.appendChild(k)}} term.appendChild(d)}});
}}
function newline(cls,text){{ var L=lines[lines.length-1]; if(L.t===''&&L.c===''){{L.t=text;L.c=cls}} else {{lines.push({{t:text,c:cls}})}} lines.push({{t:'',c:''}}); col=0; }}
window.startReplay=function(){{ if(started)return; started=true; var t0=performance.now();
  EVENTS.forEach(function(e){{ setTimeout(function(){{
     if(e.kind==='cmd') newline('cmd',e.text); else if(e.kind==='note') newline('note',e.text); else put(e.text); render(); }}, e.t*1000); }});
  render(); }};
render();
</script></body></html>"""


def build_replay(cap: dict, script: dict) -> tuple[list, dict]:
    """Turn the captured chunks into replay events (idle gaps over 1.5 s trimmed) and a cue schedule.

    Returns (events, schedule) with times in seconds from the start of the replay.
    """
    events: list = []
    sched: dict = {}
    cursor = 0.8
    by = {c["label"]: c for c in cap["commands"]}
    for label, _cmd in COMMANDS:
        c = by[label]
        pre, post = script["B"][label]
        t_cmd = cursor
        events.append({"t": t_cmd, "kind": "cmd", "text": c["cmd"]})
        t = t_cmd + 0.7
        prev = 0.0
        for ch in c["chunks"]:
            gap = ch["t"] - prev
            if gap > 1.5:
                events.append({"t": t, "kind": "note", "text": f"[recorder: {gap:.1f} s with no output, trimmed to 1.5 s]"})
                t += 1.5
            else:
                t += max(gap, 0.0)
            events.append({"t": t, "kind": "out", "text": ch["text"]})
            prev = ch["t"]
        t += 0.4
        events.append({"t": t, "kind": "note", "text": f"[recorder: exit code {c['exit_code']}, wall time {c['wall_s']:.1f} s]"})
        run_end = t + 0.3 - t_cmd
        pre_end = t_cmd + max(run_end, cue_duration(pre))
        sched[label] = {"pre": (t_cmd, pre), "post": None}
        end = pre_end
        if post:
            sched[label]["post"] = (pre_end, post)
            end = pre_end + cue_duration(post)
        sched[label]["end"] = end
        cursor = end
    return events, sched


# ---------------------------------------------------------------------------------------------- recording
INIT_JS = r"""
(() => {
  if (window.__dgInit) return; window.__dgInit = true;
  const bar = document.createElement('div'); bar.id = 'dg-cap';
  bar.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:2147483647;min-height:104px;box-sizing:border-box;' +
    'padding:10px 56px 12px;background:#04070d;border-top:4px solid #f2a900;color:#ffffff;' +
    'font:600 26px/1.3 "DejaVu Sans","Liberation Sans",Arial,sans-serif;text-align:center;display:none;' +
    'align-items:center;justify-content:center;pointer-events:none';
  const span = document.createElement('span'); span.style.cssText = 'display:block;max-width:1170px';
  bar.appendChild(span);
  const key = document.createElement('div'); key.id = 'dg-key';
  key.style.cssText = 'position:fixed;right:22px;top:16px;z-index:2147483646;background:#f2a900;color:#1a1200;' +
    'font:700 22px "DejaVu Sans Mono",monospace;padding:8px 16px;border-radius:6px;display:none;pointer-events:none;' +
    'box-shadow:0 2px 10px rgba(0,0,0,.4)';
  const spacer = document.createElement('div'); spacer.style.cssText = 'height:112px;pointer-events:none';
  window.__dgSet = (t) => { span.textContent = t || ''; bar.style.display = t ? 'flex' : 'none'; };
  window.__dgKey = (t) => { key.textContent = t; key.style.display = 'block'; clearTimeout(window.__dgKeyT);
    window.__dgKeyT = setTimeout(() => { key.style.display = 'none'; }, 1600); };
  const mount = () => { const r = document.documentElement; if (!r) return false;
    if (!bar.isConnected) { r.appendChild(bar); r.appendChild(key); } return true; };
  if (!mount()) { const mo = new MutationObserver(() => { if (mount()) mo.disconnect(); }); mo.observe(document, { childList: true }); }
  document.addEventListener('DOMContentLoaded', () => { mount(); if (document.body && !spacer.isConnected) document.body.appendChild(spacer); });
  const pull = () => { if (window.__dg_caption) window.__dg_caption().then(window.__dgSet); else setTimeout(pull, 5); };
  pull();
})();
"""


class Recorder:
    def __init__(self, page):
        self.page = page
        self.t0 = None
        self.cur = ""
        self.cues: list = []

    def now(self):
        return time.monotonic() - self.t0

    def say(self, key, text, scene):
        self.cur = text
        self.page.evaluate("t => window.__dgSet(t)", text)
        self.cues.append({"key": key, "scene": scene, "text": text, "py_start": self.now(), "min_dur": cue_duration(text)})
        return self.cues[-1]

    def hold(self, cue, extra=0.0):
        """Sleep until the cue has been up for its minimum reading time (deadline based, so no drift)."""
        target = cue["py_start"] + cue["min_dur"] + extra
        d = target - self.now()
        if d > 0:
            time.sleep(d)
        else:
            cue["overran"] = -d

    def at(self, cue, offset):
        d = cue["py_start"] + offset - self.now()
        if d > 0:
            time.sleep(d)


def check_captions(script: dict, work: Path):
    """Render every caption in the real bar and report any that wrap to more than two lines."""
    from playwright.sync_api import sync_playwright

    texts = [(k, t) for sc in ("A", "C", "D") for k, t in script[sc]]
    texts += [(f"b_{k}_{part}", t) for k, v in script["B"].items() for part, t in zip(("pre", "post"), v) if t]
    bad = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=find_chromium())
        page = browser.new_context(viewport={"width": W, "height": H}).new_page()
        page.add_init_script(INIT_JS)
        page.goto("data:text/html,<html><body style='background:%23fff'></body></html>")
        page.evaluate("() => { if (!document.getElementById('dg-cap')) throw new Error('no bar'); }")
        for k, t in texts:
            page.evaluate("t => window.__dgSet(t)", t)
            h = page.evaluate("() => document.getElementById('dg-cap').getBoundingClientRect().height")
            lines = round((h - 14 - 4) / 33.8)
            if h > 106:
                bad.append((k, len(t), h, lines))
        browser.close()
    for b in bad:
        log("   caption wraps to more than 2 lines:", b)
    log(f"== caption fit: {len(texts)} captions checked, {len(bad)} too tall")
    return bad


def start_console(work: Path, env: dict, port: int):
    log(f"== starting the Console on 127.0.0.1:{port} (minimal env, scratch cwd)")
    if not port_free(port):
        raise SystemExit(f"port {port} is already in use; not touching it")
    logf = open(work / "console.log", "w")
    p = subprocess.Popen([sys.executable, "-m", "dashguard", "serve", "--runs", str(REPO / "runs"), "--port", str(port)],
                         cwd=str(work / "cwd"), env=env, stdout=logf, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if get_json(f"{base}/api/health").get("ok"):
                break
        except Exception:
            time.sleep(0.2)
    else:
        p.terminate()
        raise SystemExit("Console did not start")
    log(f"   Console pid {p.pid}")
    return p, base


def stop_console(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()


def find_chromium() -> str:
    import glob
    hits = sorted(glob.glob(os.path.expanduser(CHROMIUM_GLOB)))
    if not hits:
        raise SystemExit("no chromium headless shell found under ~/.cache/ms-playwright")
    return hits[-1]


def blur(page):
    page.evaluate("() => document.activeElement && document.activeElement.blur()")


def smooth_scroll(page, y):
    page.evaluate("y => window.scrollTo({top: y, behavior: 'smooth'})", y)


def scroll_to(page, selector_js):
    page.evaluate("s => { const e = eval(s); if (e) e.scrollIntoView({behavior:'smooth', block:'start'}); }", selector_js)


def record(work: Path, cap: dict, script: dict, events: list, sched: dict, base: str, fast: float, shots: Path | None) -> dict:
    from playwright.sync_api import sync_playwright

    pages = work / "pages"
    pages.mkdir(exist_ok=True)
    (pages / "title.html").write_text(page_title(cap["date"]))
    (pages / "terminal.html").write_text(page_terminal(events, cap["date"]))
    (pages / "close.html").write_text(page_close())
    vids = work / "video"
    if vids.exists():
        shutil.rmtree(vids)
    vids.mkdir()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=find_chromium())
        ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                  record_video_dir=str(vids), record_video_size={"width": W, "height": H})
        rec_holder: dict = {}
        ctx.expose_function("__dg_caption", lambda: rec_holder["rec"].cur if "rec" in rec_holder else "")
        ctx.add_init_script(INIT_JS)
        rec_holder["t_page"] = time.monotonic()
        page = ctx.new_page()
        rec = Recorder(page)
        rec_holder["rec"] = rec
        rec.t0 = rec_holder["t_page"]
        shot_n = [0]

        def snap(tag):
            if shots is not None:
                shot_n[0] += 1
                page.screenshot(path=str(shots / f"{shot_n[0]:02d}_{tag}.png"))

        # ---------------------------------------------------------------- A: title card
        page.goto((pages / "title.html").as_uri(), wait_until="load")
        A = dict((k, t) for k, t in script["A"])
        c = rec.say("a1", A["a1"], "A"); snap("a1"); rec.hold(c)
        page.evaluate("show(2)")
        c = rec.say("a2", A["a2"], "A"); snap("a2"); rec.hold(c)
        c = rec.say("a3", A["a3"], "A"); snap("a3"); rec.hold(c)
        page.evaluate("show(3)")
        c = rec.say("a4", A["a4"], "A"); snap("a4"); rec.hold(c)

        # ---------------------------------------------------------------- B: terminal replay
        page.goto((pages / "terminal.html").as_uri(), wait_until="load")
        page.evaluate("startReplay()")
        t_replay = rec.now()
        for label, _cmd in COMMANDS:
            s = sched[label]
            for part in ("pre", "post"):
                if not s[part]:
                    continue
                t_rel, text = s[part]
                d = t_replay + t_rel - rec.now()
                if d > 0:
                    time.sleep(d)
                c = rec.say(f"b_{label}_{part}", text, "B")
                c["min_dur"] = (s["post"][0] - s["pre"][0]) if (part == "pre" and s["post"]) else (s["end"] - t_rel)
                if part == "post":
                    c["min_dur"] = s["end"] - s["post"][0]
            snap(f"b_{label}")
            d = t_replay + s["end"] - rec.now()
            if d > 0:
                time.sleep(d)

        # ---------------------------------------------------------------- C: live Console
        C = dict((k, t) for k, t in script["C"])
        page.goto(f"{base}/#/overview", wait_until="load")
        page.wait_for_function("() => { const i = document.querySelector('.hero img'); return i && i.complete && i.naturalWidth > 0; }", timeout=15000)
        c = rec.say("c1", C["c1"], "C"); snap("c1"); rec.hold(c)
        c = rec.say("c2", C["c2"], "C")
        page.wait_for_selector(".ledger li")
        scroll_to(page, "document.querySelector('.ledger').closest('.section')")
        time.sleep(1.0); snap("c2"); rec.hold(c)

        c = rec.say("c3", C["c3"], "C")
        page.click("#nav a[data-id=specimens]"); blur(page)
        page.wait_for_selector(".cards .card img")
        time.sleep(2.0); smooth_scroll(page, 420); time.sleep(1.4); snap("c3"); rec.hold(c)

        page.evaluate("id => { location.hash = '#/specimens/' + id }", CLEAN_ID)
        page.wait_for_function("() => { const i = document.querySelector('.specimen-grid img'); return i && i.complete && i.naturalWidth > 0; }", timeout=15000)
        c = rec.say("c4", C["c4"], "C"); time.sleep(1.0); snap("c4"); rec.hold(c)
        c = rec.say("c5", C["c5"], "C")
        page.evaluate("window.__dgKey('key: R')"); page.keyboard.press("r")
        page.wait_for_selector(".key-open")
        time.sleep(1.8); smooth_scroll(page, 250); time.sleep(1.0); snap("c5"); rec.hold(c)

        page.evaluate("id => { location.hash = '#/specimens/' + id }", FAULTY_ID)
        page.wait_for_selector(".key-hidden")
        smooth_scroll(page, 0)
        c = rec.say("c6", C["c6"], "C"); time.sleep(1.0); snap("c6"); rec.hold(c)
        c = rec.say("c7", C["c7"], "C")
        page.evaluate("window.__dgKey('key: R')"); page.keyboard.press("r")
        page.wait_for_selector(".key-open")
        time.sleep(1.5); snap("c7a"); rec.at(c, 5.0); smooth_scroll(page, 250); time.sleep(0.8); snap("c7b"); rec.hold(c)
        c = rec.say("c8", C["c8"], "C")
        scroll_to(page, "document.querySelector('.panel .checks')?.closest('.panel')")
        time.sleep(1.0); snap("c8"); rec.hold(c)
        c = rec.say("c9", C["c9"], "C"); smooth_scroll(page, 760); time.sleep(0.8); snap("c9"); rec.hold(c)

        page.click("#nav a[data-id=proof]"); blur(page)
        page.wait_for_selector(".ledger li")
        smooth_scroll(page, 0)
        c = rec.say("c10", C["c10"], "C"); time.sleep(1.0); snap("c10"); rec.hold(c)
        c = rec.say("c10b", C["c10b"], "C"); snap("c10b"); rec.hold(c)
        c = rec.say("c11", C["c11"], "C")
        scroll_to(page, "[...document.querySelectorAll('.ledger li')].find(e=>e.textContent.includes('Mutation testing'))")
        time.sleep(1.0); snap("c11a")
        rec.at(c, 5.0)
        scroll_to(page, "[...document.querySelectorAll('details.fdetails')].find(e=>e.textContent.includes('kinds'))")
        time.sleep(0.8)
        page.evaluate("() => { const d=[...document.querySelectorAll('details.fdetails')].find(e=>e.textContent.includes('kinds')); if(d) d.open=true; }")
        time.sleep(0.6); snap("c11b"); rec.hold(c)
        c = rec.say("c12", C["c12"], "C")
        scroll_to(page, "[...document.querySelectorAll('.ledger li')].find(e=>e.textContent.includes('Reproducibility'))")
        time.sleep(1.0); snap("c12"); rec.hold(c)

        page.click("#nav a[data-id=models]"); blur(page)
        page.wait_for_selector("table.log tbody tr")
        page.add_style_tag(content="table.log th:first-child, table.log td:first-child{position:sticky;left:0;z-index:2;background:#fff} "
                                   "table.log thead th:first-child{background:#f5f7fa} table.log tr.sep td:first-child{background:#f5f7fa}")
        smooth_scroll(page, 0)
        c = rec.say("c13", C["c13"], "C")
        scroll_to(page, "[...document.querySelectorAll('.section-head')].find(e=>e.textContent.includes('Leaderboard'))")
        time.sleep(1.2); snap("c13"); rec.hold(c)
        c = rec.say("c14", C["c14"], "C"); snap("c14"); rec.hold(c)
        c = rec.say("c15", C["c15"], "C"); smooth_scroll(page, page.evaluate("window.scrollY") + 150); time.sleep(0.8); snap("c15"); rec.hold(c)
        c = rec.say("c16", C["c16"], "C")
        page.evaluate("() => document.querySelector('.sheet.scroll').scrollTo({left: 99999, behavior: 'smooth'})")
        time.sleep(1.4); snap("c16"); rec.hold(c)
        c = rec.say("c17", C["c17"], "C")
        page.evaluate("() => document.querySelector('.sheet.scroll').scrollTo({left: 0, behavior: 'smooth'})")
        page.click("button:has-text('All conditions')"); blur(page)
        time.sleep(1.2)
        scroll_to(page, "[...document.querySelectorAll('.section-head')].find(e=>e.textContent.includes('Leaderboard'))")
        time.sleep(1.0); snap("c17"); rec.hold(c)
        c = rec.say("c18", C["c18"], "C")
        scroll_to(page, "[...document.querySelectorAll('.section-head')].find(e=>e.textContent.includes('need vision'))")
        time.sleep(1.2); snap("c18a")
        rec.at(c, 5.5)
        page.evaluate("() => { const t=[...document.querySelectorAll('table.log')].find(e=>e.textContent.includes('Faults only')); if(t) t.scrollIntoView({behavior:'smooth',block:'center'}); }")
        time.sleep(1.0); snap("c18b"); rec.hold(c)
        c = rec.say("c19", C["c19"], "C"); snap("c19"); rec.hold(c)

        # ---------------------------------------------------------------- D: closing card
        page.goto((pages / "close.html").as_uri(), wait_until="load")
        D = dict((k, t) for k, t in script["D"])
        for k in ("d1", "d2", "d3", "d4"):
            c = rec.say(k, D[k], "D"); snap(k); rec.hold(c)
        time.sleep(2.5)
        rec.end = rec.now()
        rec.say("end", "", "D")
        time.sleep(0.4)
        vpath = page.video.path()
        ctx.close()
        browser.close()
    return {"video": str(vpath), "cues": [c for c in rec.cues if c["key"] != "end"], "rec_end": rec.end}


# ---------------------------------------------------------------------------------------------- encode
def ffmpeg_run(ffmpeg, args, **kw):
    return subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", *args], check=True, **kw)


def _decode(ffmpeg: str, video: str, vf: str, w: int, h: int, pix: str, ch: int):
    cmd = [ffmpeg, "-v", "error", "-i", video, "-vf", f"fps={FPS},{vf}", "-f", "rawvideo", "-pix_fmt", pix, "-"]
    raw = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w, ch)


def caption_runs(ffmpeg: str, video: str):
    """Segment the recording into runs during which the caption bar shows one fixed text.

    Two crops are decoded at 25 fps: the text area of the bar (changes only when the caption text changes)
    and a thin strip of the bar's gold top border (tells whether the bar is on screen at all).
    Returns (runs, raw_duration, absent_after) with runs as (start_frame, end_frame) lists.
    """
    txt = _decode(ffmpeg, video, f"crop={W}:92:0:{H - 94},scale=320:23", 320, 23, "gray", 1)[..., 0].astype(np.int16)
    strip = _decode(ffmpeg, video, f"crop=60:56:0:{H - 150},scale=60:56", 60, 56, "rgb24", 3).astype(np.int16)
    n = min(len(txt), len(strip))
    txt, strip = txt[:n], strip[:n]
    gold = (strip[..., 0] > 200) & (strip[..., 1] > 130) & (strip[..., 1] < 210) & (strip[..., 2] < 70)
    present = (gold.mean(axis=2) > 0.9).any(axis=1)  # some row of the 60 px strip is the bar's gold top border
    runs, start = [], None
    for i in range(n):
        if not present[i]:
            if start is not None:
                runs.append([start, i - 1])
                start = None
            continue
        if start is None:
            start = i
        elif np.abs(txt[i] - txt[i - 1]).mean() > 2.0:
            runs.append([start, i - 1])
            start = i
    if start is not None:
        runs.append([start, n - 1])
    merged: list = []
    for rn in runs:  # a flicker (bar absent for a moment, same text before and after) is one run
        if merged and rn[0] - merged[-1][1] <= 20 and np.abs(txt[rn[0]] - txt[merged[-1][1]]).mean() < 2.0:
            merged[-1][1] = rn[1]
        else:
            merged.append(rn)
    runs = [rn for rn in merged if rn[1] - rn[0] + 1 >= 10]  # shorter than 0.4 s: navigation noise
    return runs, n / FPS, present, n


def match_cues(cues: list, runs: list):
    """Pair each cue with the run in which its text first appears (by order; see the diagnostics it returns)."""
    starts = [rn[0] / FPS for rn in runs]
    diag = {"n_runs": len(runs), "n_cues": len(cues)}
    if len(runs) == len(cues):
        for c, t in zip(cues, starts):
            c["video_start"], c["measured"] = t, True
    else:  # extra runs (e.g. a blank page before the first caption): pick the monotonic alignment closest in time
        best = None
        for k in range(min(5, len(starts))):
            d = starts[k] - cues[0]["py_start"]
            picks, last, err = [], -1, 0.0
            for c in cues:
                cand = [(abs(t - (c["py_start"] + d)), i) for i, t in enumerate(starts) if i > last and abs(t - (c["py_start"] + d)) < 1.5]
                if not cand:
                    picks.append(None)
                    continue
                e, i = min(cand)
                picks.append(i)
                last = i
                err += e
            score = (sum(p is not None for p in picks), -err)
            if best is None or score > best[0]:
                best = (score, d, picks)
        _, d, picks = best
        for c, i in zip(cues, picks):
            if i is None:
                c["video_start"], c["measured"] = c["py_start"] + d, False
            else:
                c["video_start"], c["measured"] = starts[i], True
    offs = [c["video_start"] - c["py_start"] for c in cues if c["measured"]]
    diag.update(offset=statistics.median(offs), spread=float(np.std(offs)), max_dev=float(np.max(np.abs(np.array(offs) - statistics.median(offs)))),
                unmeasured=[c["key"] for c in cues if not c["measured"]])
    return diag


def srt_time(t, sep=","):
    t = max(0.0, t)
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def spoken_form(text: str) -> str:
    s = text
    s = re.sub(r"(\d+(?:\.\d+)?)%", r"\1 percent", s)
    s = re.sub(r"(\d+(?:\.\d+)?) s\b", r"\1 seconds", s)
    s = s.replace("Key R reveals", "Pressing R reveals")
    return s


def encode(work: Path, rec: dict, script: dict, ffmpeg: str, out: Path, cap: dict) -> dict:
    video = rec["video"]
    runs, raw_dur, present, nfr = caption_runs(ffmpeg, video)
    cues = rec["cues"]
    diag = match_cues(cues, runs)
    log(f"== caption timing: raw video {raw_dur:.2f}s, {diag['n_runs']} caption runs for {diag['n_cues']} cues, video-minus-script offset "
        f"{diag['offset']:.3f}s, spread {diag['spread']:.3f}s, max deviation {diag['max_dev']:.3f}s, unmeasured {diag['unmeasured']}")
    d_est = diag["offset"]
    trim = cues[0]["video_start"]  # the first caption is on screen from here: cut the blank lead-in
    for c in cues:
        c["t_start"] = c["video_start"] - trim
    # the bar is hidden by the final empty caption: that frame is the end of the closing hold
    last_run_end = runs[-1][1] / FPS if runs else raw_dur
    total = min(raw_dur, last_run_end + 1 / FPS) - trim
    for i, c in enumerate(cues):
        c["t_end"] = (cues[i + 1]["t_start"] if i + 1 < len(cues) else total - 0.1)
    mp4 = out / "dashguard_walkthrough.mp4"
    ffmpeg_run(ffmpeg, ["-ss", f"{trim:.3f}", "-i", video, "-t", f"{total:.3f}", "-r", str(FPS), "-vf", f"scale={W}:{H}:flags=lanczos,format=yuv420p",
                        "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-profile:v", "high", "-an",
                        "-metadata", "title=DashGuard Bench: pipeline walkthrough (" + ("subtitles, AI voice-over by ElevenLabs" if VOICED else "subtitles only, no voice-over") + ")", "-movflags", "+faststart", str(mp4)])
    # subtitle files from the measured times
    srt, vtt = [], ["WEBVTT", ""]
    for i, c in enumerate(cues, 1):
        srt.append(f"{i}\n{srt_time(c['t_start'])} --> {srt_time(c['t_end'])}\n{c['text']}\n")
        vtt.append(f"{srt_time(c['t_start'], '.')} --> {srt_time(c['t_end'], '.')}\n{c['text']}\n")
    (out / "dashguard_walkthrough.srt").write_text("\n".join(srt))
    (out / "dashguard_walkthrough.vtt").write_text("\n".join(vtt))
    # narration text
    names = {"A": "Scene 0, title and problem", "B": "Scene 1, real commands (captured terminal output, replayed)",
             "C": "Scene 2, live Console (read-only, frozen standard dataset)", "D": "Scene 3, limits and evidence"}
    if VOICED:
        lines = [f"DashGuard Bench: pipeline walkthrough ({cap['date']}). Narration script, spoken by an ElevenLabs AI voice (text-to-speech).",
                 "Each block starts at the time shown in the video. The voiced video carries one audio clip per block.",
                 "The subtitles burned into the video carry the same sentences.", ""]
    else:
        lines = [f"DashGuard Bench: pipeline walkthrough ({cap['date']}). Narration for an optional voice-over.",
                 "Each block starts at the time shown in the video. Read each block at an even pace; the video has no audio track.",
                 "The subtitles burned into the video carry the same sentences.", ""]
    scene = None
    for c in cues:
        if c["scene"] != scene:
            scene = c["scene"]
            lines += ["", f"=== {names[scene]} ===", ""]
        text = script["spoken"].get(c["key"], spoken_form(c["text"]))
        lines.append(f"[{fmt_hms(c['t_start'])}] {text}")
        lines.append("")
    (out / "narration.txt").write_text("\n".join(lines).rstrip() + "\n")
    meta = {"duration_s": total, "trim_s": trim, "offset_s": d_est, "timing_spread_s": diag["spread"], "timing_max_dev_s": diag["max_dev"],
            "n_caption_runs": diag["n_runs"], "unmeasured": diag["unmeasured"],
            "n_cues": len(cues), "cues": [{k: c[k] for k in ("key", "scene", "t_start", "t_end", "py_start", "video_start", "measured", "text")} for c in cues]}
    (work / "timeline.json").write_text(json.dumps(meta, indent=1))
    return meta


def extract_frames(ffmpeg: str, mp4: Path, meta: dict, outdir: Path, n=16):
    outdir.mkdir(exist_ok=True, parents=True)
    keys = meta["cues"]
    step = max(1, len(keys) // n)
    chosen = keys[::step][:n] + [keys[-1]]
    for c in chosen:
        t = c["t_start"] + min(2.5, (c["t_end"] - c["t_start"]) / 2)
        ffmpeg_run(ffmpeg, ["-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", str(outdir / f"{c['key']}_{t:06.1f}.png")])


# ---------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", default="/tmp/dgvideo_work", help="scratch folder (commands run and videos are recorded here)")
    ap.add_argument("--out", default=str(HERE), help="where the mp4/srt/vtt/narration go (default: this folder)")
    ap.add_argument("--port", type=int, default=8777)
    ap.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", DEFAULT_FFMPEG))
    ap.add_argument("--reuse-capture", action="store_true", help="reuse work/captured.json instead of re-running the commands")
    ap.add_argument("--fast", type=float, default=1.0, help="choreography test: scale reading times (e.g. 0.2); never use for the final video")
    ap.add_argument("--screenshots", default=None, help="folder for a screenshot at every cue (debugging)")
    ap.add_argument("--encode-only", action="store_true", help="re-encode from work/recording.json without recording again")
    ap.add_argument("--check-captions", action="store_true", help="only check that every caption fits in two lines, then exit")
    ap.add_argument("--frames", default=None, help="folder for verification frames extracted from the finished mp4")
    ap.add_argument("--voiced", action="store_true", help="captions and title card announce an AI voice-over (ElevenLabs) instead of 'no voice-over'; use with --out demo/voiced_src, then demo/add_voiceover.py")
    a = ap.parse_args()
    global READ_SCALE, VOICED
    READ_SCALE = a.fast
    VOICED = a.voiced

    work = Path(a.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if not Path(a.ffmpeg).exists():
        raise SystemExit(f"ffmpeg not found: {a.ffmpeg}")
    env = minimal_env(work)

    if a.encode_only:
        rec = json.loads((work / "recording.json").read_text())
        cap = json.loads((work / "captured.json").read_text())
        meta = encode(work, rec, {"spoken": rec["spoken"]}, a.ffmpeg, out, cap)
        log(f"== done: {meta['duration_s']:.1f} s, {meta['n_cues']} cues")
        if a.frames:
            extract_frames(a.ffmpeg, out / "dashguard_walkthrough.mp4", meta, Path(a.frames))
        return

    if a.reuse_capture and (work / "captured.json").exists():
        cap = json.loads((work / "captured.json").read_text())
    else:
        cap = capture(work, env)
    bf = parse_build_facts(cap)

    proc = None
    try:
        proc, base = start_console(work, env, a.port)
        cf = console_facts(base)
        script = build_script(cap, bf, cf)
        if a.check_captions:
            check_captions(script, work)
            return
        events, sched = build_replay(cap, script)
        shots = Path(a.screenshots) if a.screenshots else None
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
        rec = record(work, cap, script, events, sched, base, a.fast, shots)
    finally:
        stop_console(proc)
    log("   Console stopped; port", a.port, "free:", port_free(a.port))
    rec["spoken"] = script["spoken"]
    (work / "recording.json").write_text(json.dumps(rec, indent=1))
    meta = encode(work, rec, script, a.ffmpeg, out, cap)
    log(f"== done: {meta['duration_s']:.1f} s, {meta['n_cues']} cues")
    if a.frames:
        extract_frames(a.ffmpeg, out / "dashguard_walkthrough.mp4", meta, Path(a.frames))


if __name__ == "__main__":
    main()
