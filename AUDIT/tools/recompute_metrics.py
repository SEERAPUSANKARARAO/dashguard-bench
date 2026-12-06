#!/usr/bin/env python3
"""Independent recomputation of every reported DashGuard Bench model result.

Read-only cross-check.  Plain python3 (standard library only; python-pptx is used only if it
happens to be installed, to read the deck).  Run from anywhere:

    python3 AUDIT/tools/recompute_metrics.py

It does NOT import ``dashguard`` (no scoring, parsing or metrics code is reused).  The scoring
DEFINITION was taken from docs/TECHNICAL_EXPLANATION.md and the module docstrings of
dashguard/eval/{scoring,metrics}.py; the parser, scorer, intervals, F1, McNemar and bootstrap
below are written from scratch.

Inputs   runs/{full,hard}/dataset/tasks.jsonl, runs/{full,hard}/results/*/{responses.jsonl,
         metrics.json,run_meta.json,scores.jsonl}, deck/DashGuard_Bench_Innodata_Template.pptx
Output   AUDIT/recalculated_results.json   (the only file written)

Scoring definition implemented (audit): detection = predicted `consistent` equals truth;
faulty truth: fault_class = flagged and predicted type == true type; widget = flagged and the
predicted panel title matches the true title; element = flagged and matches (when the truth names
one).  score = weighted share of the applicable components with weights 0.4/0.2/0.3/0.1.
correct = detection and (clean or (fault_class and widget)).  Probes: NUMBER within tolerance,
COUNT exact, BOOL equal, CHOICE normalised match.  A reply with no usable answer is wrong but is
counted separately as ``parse_failure`` (or ``api_error`` when the call failed with no text).
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import math
import os
import random
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "AUDIT" / "recalculated_results.json"
DECK = ROOT / "deck" / "DashGuard_Bench_Innodata_Template.pptx"
W = {"detection": 0.4, "fault_class": 0.2, "widget": 0.3, "element": 0.1}
FAULTS = ["value_mismatch", "label_geometry_mismatch", "blank_panel", "status_threshold_mismatch",
          "legend_swap"]
Z = 1.959963984540054


# ----------------------------------------------------------------------------- statistics
def wilson(k, n):
    if n <= 0:
        return (None, None)
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return (0.0 if k == 0 else max(0.0, c - h), 1.0 if k == n else min(1.0, c + h))


def rate(k, n):
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": (k / n) if n else None, "ci_low": lo, "ci_high": hi}


def f1(tp, fp, fn):
    d = 2 * tp + fp + fn
    return (2 * tp / d) if d else None


def prf(tp, fp, fn):
    return {"precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
            "f1": f1(tp, fp, fn), "support": tp + fn}


def macro(vals):
    v = [(0.0 if f is None else f) for f, s in vals if s > 0]
    return sum(v) / len(v) if v else None


def mcnemar_exact(b, c):
    """Two-sided exact McNemar (binomial) p-value on the discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    m = min(b, c)
    tail = sum(math.comb(n, i) for i in range(m + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cp_upper_zero(n, alpha=0.05):
    """One-sided exact (Clopper-Pearson) 95% upper bound on the error rate after 0 errors in n."""
    return 1 - alpha ** (1.0 / n)


# ----------------------------------------------------------------------------- text helpers
def norm(s):
    if s is None:
        return ""
    t = unicodedata.normalize("NFKC", str(s)).casefold()
    return re.sub(r"[\W_]+", " ", t).strip()


def name_strict(pred, truth):
    return bool(norm(pred)) and norm(pred) == norm(truth)


def name_lenient(pred, truth):
    """Truth appears as a contiguous token run in the prediction with a few extra words."""
    p, t = norm(pred).split(), norm(truth).split()
    if not p or not t:
        return False
    if p == t:
        return True
    slack = min(3, max(1, len(t)))
    if len(p) - len(t) > slack:
        return False
    return any(p[i:i + len(t)] == t for i in range(len(p) - len(t) + 1))


# ----------------------------------------------------------------------------- JSON parsing
def _fences(text):
    m = list(re.finditer(r"```[ \t]*[A-Za-z0-9_+-]*[ \t]*\n?(.*?)```", text, re.S))
    return m[-1].group(1).strip() if m else text.strip()


def _objects(text):
    out, depth, start, in_str, esc = [], 0, -1, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth > 0:
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0:
                out.append(text[start:i + 1])
    return out


def load_obj(raw, keys):
    if raw is None or not str(raw).strip():
        return None
    text = str(raw)
    cands = [_fences(text)] + list(reversed(_objects(text)))
    for c in cands:
        for variant in (c, re.sub(r",(\s*[}\]])", r"\1", c)):
            try:
                o = json.loads(variant)
            except ValueError:
                continue
            if isinstance(o, list) and len(o) == 1:
                o = o[0]
            if isinstance(o, dict):
                lk = {str(k).strip().lower().replace(" ", "_"): v for k, v in o.items()}
                if any(k in lk for k in keys):
                    return lk
                for v in lk.values():  # {"result": {...}} wrapper
                    if isinstance(v, dict):
                        l2 = {str(k).strip().lower().replace(" ", "_"): x for k, x in v.items()}
                        if any(k in l2 for k in keys):
                            return l2
    return None


def to_bool(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    if isinstance(v, str):
        t = re.findall(r"[a-z]+", v.lower())
        if t and t[0] in ("true", "yes", "y", "consistent"):
            return True
        if t and t[0] in ("false", "no", "n", "inconsistent", "faulty"):
            return False
    return None


def to_num(v):
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        s = v.replace("−", "-").replace(",", "")
        m = re.search(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|-?\.\d+", s)
        if m:
            return float(m.group(0))
    return None


def fault_name(v):
    if isinstance(v, list):
        v = v[0] if v else None
    if v is None or isinstance(v, (dict, bool)):
        return None
    s = re.sub(r"[\s\-]+", "_", str(v).strip().strip("\"'`").lower())
    if s in FAULTS + ["none"]:
        return s
    if s in ("", "null", "no_fault", "no_defect", "clean", "consistent"):
        return "none"
    hits = [f for f in FAULTS if f in s]
    return hits[0] if len(hits) == 1 else s


def opt_str(v):
    if isinstance(v, list):
        v = v[0] if v else None
    if v is None or isinstance(v, (dict, bool)):
        return None
    s = str(v).strip()
    return None if s.lower() in ("", "null", "none", "n/a", "na", "-", "unknown") else s


def parse_audit(raw):
    o = load_obj(raw, ("consistent", "is_consistent", "fault_type", "faulty_widget"))
    if o is None:
        return None
    c = to_bool(o.get("consistent", o.get("is_consistent")))
    ft = fault_name(o.get("fault_type"))
    if c is None:
        if ft is None:
            return None
        c = ft == "none"
    if c and ft is None:
        ft = "none"
    return {"consistent": c, "fault_type": ft, "widget": opt_str(o.get("faulty_widget")),
            "element": opt_str(o.get("faulty_element"))}


def choice_match(v, options):
    k = norm(v)
    if not k or isinstance(v, (dict, list)):
        return None
    by = {norm(o): o for o in options}
    if k in by:
        return by[k]
    hits = [o for o in options if re.search(r"(?<!\w)" + re.escape(norm(o)) + r"(?!\w)", k)]
    if len(hits) > 1:
        longest = max(hits, key=lambda o: len(norm(o)))
        if all(norm(o) in norm(longest) for o in hits):
            hits = [longest]
    return hits[0] if len(hits) == 1 else None


def parse_probe(raw, ans):
    if raw is None or not str(raw).strip():
        return None
    o = load_obj(raw, ("answer", "final_answer", "value", "result"))
    val = None
    if o is not None:
        val = next((o[k] for k in ("answer", "final_answer", "value", "result") if k in o), None)
    else:  # non-JSON fallback: "Answer: x" or a short bare value
        t = _fences(str(raw))
        m = re.search(r"(?is)\banswer\b\W{0,3}\s*(?:is|=|:)\s*(.+)", t)
        if m:
            val = m.group(1).strip().splitlines()[0].strip("*_`\"' .")
        elif "\n" not in t.strip() and len(t.strip()) <= 80:
            val = t.strip().strip("*_`\"' .")
    if val is None:
        return None
    k = ans["kind"]
    if k == "number":
        x = to_num(val)
        return None if x is None else {"value": x}
    if k == "count":
        x = to_num(val)
        return None if x is None or abs(x - round(x)) > 1e-9 else {"value": int(round(x))}
    if k == "bool":
        b = to_bool(val)
        return None if b is None else {"value": b}
    if k == "choice":
        opts = list(ans.get("options") or []) + [a for a in ans.get("accepted") or []
                                                 if a not in (ans.get("options") or [])]
        m = choice_match(val, opts)
        return None if m is None else {"value": m}
    return {"value": str(val).strip()}  # text


# ----------------------------------------------------------------------------- scoring
def score_audit(task, p, lenient=True):
    truth = task["answer"]["value"]
    match = name_lenient if lenient else name_strict
    det = p["consistent"] == truth["consistent"]
    r = {"detection": det, "pred_consistent": p["consistent"], "pred_ft": p["fault_type"],
         "pred_widget": p["widget"], "truth_ft": truth["fault_type"]}
    if truth["consistent"]:
        r.update(correct=det, score=1.0 if det else 0.0, cat=None if det else "false_alarm",
                 cls=None, widget=None, element=None, elem_applicable=False)
        return r
    flagged = det
    cls = flagged and p["fault_type"] == truth["fault_type"]
    names = [truth["faulty_widget"]] + list(truth.get("widget_aliases") or []) if truth["faulty_widget"] else []
    widget = (flagged and any(match(p["widget"], n) for n in names)) if names else None
    ea = bool(truth["faulty_element"])
    elem = bool(flagged and ea and match(p["element"], truth["faulty_element"]))
    comp = {"detection": det, "fault_class": cls}
    if names:
        comp["widget"] = bool(widget)
    if ea:
        comp["element"] = elem
    score = sum(W[k] for k, ok in comp.items() if ok) / sum(W[k] for k in comp)
    correct = bool(det and cls and (widget or not names))
    cat = None if correct else ("missed_fault" if not det else "wrong_class" if not cls else "wrong_widget")
    r.update(correct=correct, score=score, cat=cat, cls=cls, widget=widget,
             element=elem if ea else None, elem_applicable=ea)
    return r


def score_probe(task, p):
    a = task["answer"]
    v = p["value"]
    k = a["kind"]
    if k == "number":
        t = float(a["value"])
        d = abs(v - t)
        ok = math.isclose(v, t, rel_tol=1e-9, abs_tol=1e-9)
        if a.get("tolerance_abs") is not None:
            ok = ok or d <= a["tolerance_abs"]
        if a.get("tolerance_rel") is not None:
            ok = ok or d <= a["tolerance_rel"] * abs(t)
    elif k == "count":
        ok = v == int(round(float(a["value"])))
    elif k == "bool":
        ok = bool(v) == (a["value"] if isinstance(a["value"], bool) else to_bool(a["value"]))
    else:
        acc = {norm(x) for x in [a["value"]] + list(a.get("accepted") or [])} - {""}
        acc |= {x.replace(" ", "") for x in acc}
        ok = norm(v) in acc or norm(v).replace(" ", "") in acc
    return {"correct": bool(ok), "score": 1.0 if ok else 0.0, "cat": None if ok else "wrong_value"}


def score_row(task, row, lenient=True):
    """Return per-task result dict.  status: ok | parse_failure | api_error."""
    raw = row.get("raw_text") or ""
    has_text = bool(raw.strip())
    audit = task["family"] == "audit"
    status = "ok"
    p = None
    if has_text:
        p = parse_audit(raw) if audit else parse_probe(raw, task["answer"])
    if p is None:
        status = "api_error" if (row.get("error") and not has_text) else "parse_failure"
        truth = task["answer"]["value"] if audit else None
        r = {"correct": False, "score": 0.0, "cat": "unanswered", "detection": False if audit else None,
             "pred_consistent": None, "pred_ft": None, "pred_widget": None, "cls": False if audit else None,
             "widget": None, "element": None, "elem_applicable": False, "status": status}
        if audit:
            r["truth_ft"] = truth["fault_type"]
            if not truth["consistent"]:
                r["widget"] = False if truth["faulty_widget"] else None
                r["elem_applicable"] = bool(truth["faulty_element"])
                r["element"] = False if truth["faulty_element"] else None
        return r
    r = score_audit(task, p, lenient) if audit else score_probe(task, p)
    r["status"] = status
    return r


# ----------------------------------------------------------------------------- aggregation
def acc(rows):
    k = sum(1 for _, r in rows if r["correct"])
    return {**rate(k, len(rows)), "mean_score": (sum(r["score"] for _, r in rows) / len(rows)) if rows else None}


def group(rows, keyfn):
    b = collections.defaultdict(list)
    for t, r in rows:
        ks = keyfn(t)
        if ks is None:
            continue
        for k in ks if isinstance(ks, (list, tuple)) else [ks]:
            b[str(k)].append((t, r))
    return {k: acc(v) for k, v in sorted(b.items())}


def run_metrics(tasks, results):
    """tasks: list of task dicts (dataset order); results: {task_id: result dict}."""
    rows = [(t, results[t["task_id"]]) for t in tasks if t["task_id"] in results]
    audit = [(t, r) for t, r in rows if t["family"] == "audit"]
    probe = [(t, r) for t, r in rows if t["family"] == "probe"]
    out = {"n_scored": len(rows), "overall": acc(rows),
           "by_family": {"audit": acc(audit), "probe": acc(probe)}}
    # detection (positive = faulty)
    tp = fp = fn = tn = 0
    for t, r in audit:
        truth_c = t["answer"]["value"]["consistent"]
        ok = bool(r["detection"])
        if not truth_c:
            tp += ok
            fn += not ok
        else:
            tn += ok
            fp += not ok
    fa, co = prf(tp, fp, fn), prf(tn, fn, fp)
    out["detection"] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "accuracy": (tp + tn) / (tp + tn + fp + fn) if audit else None,
                        "faulty": fa, "consistent": co, "macro_f1": macro([(fa["f1"], fa["support"]), (co["f1"], co["support"])])}
    clean = [(t, r) for t, r in audit if t["answer"]["value"]["consistent"]]
    faulty = [(t, r) for t, r in audit if not t["answer"]["value"]["consistent"]]
    out["clean_false_positive_rate"] = rate(sum(not r["detection"] for _, r in clean), len(clean))
    out["false_negative_rate"] = rate(sum(not r["detection"] for _, r in faulty), len(faulty))
    # classification: faulty audits only, miss/unanswered = "none"
    truths = [t["answer"]["value"]["fault_type"] for t, _ in faulty]
    preds = [(r["pred_ft"] or "unspecified") if (r["status"] == "ok" and r["pred_consistent"] is False) else "none"
             for _, r in faulty]
    per = {}
    for c in sorted(set(truths)):
        per[c] = prf(sum(a == c and b == c for a, b in zip(truths, preds)),
                     sum(a != c and b == c for a, b in zip(truths, preds)),
                     sum(a == c and b != c for a, b in zip(truths, preds)))
    out["classification"] = {"n": len(faulty), "accuracy": rate(sum(a == b for a, b in zip(truths, preds)), len(faulty)),
                             "macro_f1": macro([(m["f1"], m["support"]) for m in per.values()]), "per_class": per}
    # alternative classification including clean audits as class "none" (counts false-alarm labels)
    t2 = truths + ["none"] * len(clean)
    p2 = preds + [((r["pred_ft"] or "unspecified") if (r["status"] == "ok" and r["pred_consistent"] is False) else "none")
                  for _, r in clean]
    pc = {}
    for c in sorted(set(t2)):
        pc[c] = prf(sum(a == c and b == c for a, b in zip(t2, p2)), sum(a != c and b == c for a, b in zip(t2, p2)),
                    sum(a == c and b != c for a, b in zip(t2, p2)))
    out["classification_incl_clean_as_class"] = {"macro_f1": macro([(m["f1"], m["support"]) for m in pc.values()]),
                                                 "note": "extra metric (not in the project's definition): clean audits are a 'none' class so false-alarm labels are penalised"}
    # localisation / element
    fl = [(t, r) for t, r in faulty if r["widget"] is not None]
    det = [(t, r) for t, r in fl if r["detection"]]
    out["localisation"] = {"given_detected": rate(sum(bool(r["widget"]) for _, r in det), len(det)),
                           "of_all_faulty": rate(sum(bool(r["widget"]) for _, r in fl), len(fl))}
    el = [(t, r) for t, r in faulty if r["elem_applicable"]]
    eld = [(t, r) for t, r in el if r["detection"]]
    out["element"] = {"of_all_faulty_with_element": rate(sum(bool(r["element"]) for _, r in el), len(el)),
                      "given_detected": rate(sum(bool(r["element"]) for _, r in eld), len(eld))}
    # breakdowns
    out["by_fault_type_audit"] = group(audit, lambda t: t["answer"]["value"]["fault_type"])
    out["by_variant"] = group(rows, lambda t: t["variant"])
    out["by_probe_type"] = group(probe, lambda t: t["probe_type"])
    out["by_domain"] = group(rows, lambda t: t["meta"].get("domain"))
    out["by_theme"] = group(rows, lambda t: t["meta"].get("theme"))
    out["by_complexity"] = group(rows, lambda t: t["meta"].get("complexity"))
    out["by_difficulty"] = group(rows, lambda t: t["difficulty"])
    out["by_visual_dependence"] = group(rows, lambda t: t["visual_dependence"])
    out["audit_by_visual_dependence"] = group(audit, lambda t: t["visual_dependence"])
    out["by_capability"] = group(rows, lambda t: t["capabilities"] or None)
    pcs = [v["rate"] for v in out["by_fault_type_audit"].values() if v["rate"] is not None]
    out["macro_accuracy_over_audit_classes"] = {"value": sum(pcs) / len(pcs) if pcs else None, "n_classes": len(pcs),
                                                "note": "mean of per-class audit accuracy (5 fault types + clean); equal weight per class, probes excluded"}
    out["probe_share_of_items"] = len(probe) / len(rows) if rows else None
    # errors
    st = collections.Counter(r["status"] for _, r in rows)
    out["status_counts"] = dict(st)
    out["parse_failures"] = st.get("parse_failure", 0)
    out["api_errors"] = st.get("api_error", 0)
    out["error_categories"] = dict(sorted(collections.Counter(r["cat"] for _, r in rows if not r["correct"]).items()))
    # accuracy over answered rows only (api errors excluded; parse failures kept as wrong)
    ans_rows = [(t, r) for t, r in rows if r["status"] != "api_error"]
    out["overall_excluding_api_errors"] = acc(ans_rows)
    # false-alarm label distribution on clean audits
    fa_lab = collections.Counter((r["pred_ft"] if r["status"] == "ok" else "UNANSWERED") for _, r in clean if not r["detection"])
    out["false_alarm_labels"] = dict(fa_lab)
    out["false_alarms_answered"] = sum(v for k, v in fa_lab.items() if k != "UNANSWERED")
    out["false_alarms_unanswered"] = fa_lab.get("UNANSWERED", 0)
    # pairs: sensitivity (faulty base + clean twin) and invariance (base + restyled)
    by_g = collections.defaultdict(dict)
    for t, r in sorted(audit, key=lambda x: x[0]["task_id"]):
        by_g[t["group_id"]].setdefault(t["variant"], (t, r))
    ns = ks = 0
    for g, v in by_g.items():
        if "base" in v and "clean_twin" in v and not v["base"][0]["answer"]["value"]["consistent"]:
            ns += 1
            ks += (v["base"][1]["pred_consistent"] is False) and (v["clean_twin"][1]["pred_consistent"] is True)
    ni = ki = 0
    for g, v in by_g.items():
        if "base" in v and "restyled" in v:
            ni += 1
            a, b = v["base"][1], v["restyled"][1]
            sig = lambda r: None if r["status"] != "ok" else (r["pred_consistent"], r["pred_ft"], norm(r["pred_widget"]) if not r["pred_consistent"] else None)
            ki += sig(a) is not None and sig(a) == sig(b)
    out["sensitivity_pairs"] = rate(ks, ns)
    out["invariance_pairs"] = rate(ki, ni)
    return out


def cluster_bootstrap(tasks, results, B=2000, seed=20261206):
    gs = collections.defaultdict(list)
    for t in tasks:
        if t["task_id"] in results:
            gs[t["group_id"]].append(1 if results[t["task_id"]]["correct"] else 0)
    keys = sorted(gs)
    tot = [(sum(gs[k]), len(gs[k])) for k in keys]
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        k = n = 0
        for _i in range(len(tot)):
            a, b = tot[rng.randrange(len(tot))]
            k += a
            n += b
        vals.append(k / n)
    vals.sort()
    return {"n_clusters": len(keys), "B": B, "ci_low": vals[int(0.025 * B)], "ci_high": vals[int(0.975 * B) - 1],
            "note": "percentile bootstrap resampling group_id clusters (tasks sharing a base scenario)"}


# ----------------------------------------------------------------------------- IO
def read_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def get(d, path, default=None):
    for k in path:
        if d is None:
            return default
        d = d.get(k) if isinstance(d, dict) else None
    return default if d is None else d


def close(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= tol


def compare_with_metrics(mine, theirs):
    """Compare my recomputed numbers to a run's metrics.json.  Returns (n_compared, mismatches)."""
    mism, n = [], 0

    def chk(name, a, b, tol=1e-9):
        nonlocal n
        n += 1
        if not close(a, b, tol):
            mism.append({"field": name, "recomputed": a, "metrics_json": b})

    chk("n_scored", mine["n_scored"], theirs["n_scored"])
    for key, path in (("overall", ["overall"]),):
        chk("overall.correct", mine["overall"]["k"], get(theirs, path + ["correct"]))
        chk("overall.n", mine["overall"]["n"], get(theirs, path + ["n"]))
        chk("overall.ci_low", mine["overall"]["ci_low"], get(theirs, path + ["ci_low"]), 1e-9)
        chk("overall.ci_high", mine["overall"]["ci_high"], get(theirs, path + ["ci_high"]), 1e-9)
        chk("overall.mean_score", mine["overall"]["mean_score"], get(theirs, path + ["mean_score"]), 1e-9)
    for fam in ("audit", "probe"):
        chk(f"family.{fam}.correct", mine["by_family"][fam]["k"], get(theirs, ["by_family", fam, "correct"]))
        chk(f"family.{fam}.n", mine["by_family"][fam]["n"], get(theirs, ["by_family", fam, "n"]))
    d = theirs["detection"]
    for k in ("tp", "fp", "fn", "tn"):
        chk(f"detection.{k}", mine["detection"][k], d[k])
    chk("detection.accuracy", mine["detection"]["accuracy"], d["accuracy"])
    for cls in ("faulty", "consistent"):
        for m in ("precision", "recall", "f1"):
            chk(f"detection.{cls}.{m}", mine["detection"][cls][m], d[cls][m])
    chk("detection.macro_f1", mine["detection"]["macro_f1"], d["macro_f1"])
    chk("classification.macro_f1", mine["classification"]["macro_f1"], theirs["classification"]["macro_f1"])
    chk("classification.accuracy", mine["classification"]["accuracy"]["rate"], theirs["classification"]["accuracy"]["rate"])
    for part in ("given_detected", "of_all_faulty"):
        chk(f"localisation.{part}.k", mine["localisation"][part]["k"], theirs["localisation"][part]["k"])
        chk(f"localisation.{part}.n", mine["localisation"][part]["n"], theirs["localisation"][part]["n"])
    chk("clean_fpr.k", mine["clean_false_positive_rate"]["k"], theirs["clean_false_positive_rate"]["k"])
    chk("clean_fpr.n", mine["clean_false_positive_rate"]["n"], theirs["clean_false_positive_rate"]["n"])
    chk("parse_failure.k", mine["parse_failures"], theirs["parse_failure_rate"]["k"])
    chk("api_error.k", mine["api_errors"], theirs["api_error_rate"]["k"])
    for blockm, blockt in (("by_fault_type_audit", "by_fault_type"), ("by_domain", "by_domain"), ("by_theme", "by_theme"),
                           ("by_variant", "by_variant"), ("by_probe_type", "by_probe_type"),
                           ("by_visual_dependence", "by_visual_dependence"), ("by_difficulty", "by_difficulty"),
                           ("audit_by_visual_dependence", "audit_by_visual_dependence")):
        a, b = mine[blockm], theirs.get(blockt, {})
        if set(a) != set(b):
            n += 1
            mism.append({"field": blockm + ".keys", "recomputed": sorted(a), "metrics_json": sorted(b)})
        for k in a:
            if k in b:
                chk(f"{blockm}.{k}.correct", a[k]["k"], b[k]["correct"])
                chk(f"{blockm}.{k}.n", a[k]["n"], b[k]["n"])
    # complexity is not a metrics.json block; by_theme/domain cover the others
    chk("sensitivity.k", mine["sensitivity_pairs"]["k"], theirs["relevant_change_sensitivity"]["n_sensitive"])
    chk("sensitivity.n", mine["sensitivity_pairs"]["n"], theirs["relevant_change_sensitivity"]["n_pairs"])
    chk("invariance.k", mine["invariance_pairs"]["k"], theirs["irrelevant_change_invariance"]["n_invariant"])
    chk("invariance.n", mine["invariance_pairs"]["n"], theirs["irrelevant_change_invariance"]["n_pairs"])
    cats_t = {k: v for k, v in theirs["error_categories"].items()}
    # categories use different names for unanswered (project: empty / format_error); compare totals only
    chk("n_incorrect", sum(mine["error_categories"].values()), sum(cats_t.values()))
    for c in ("false_alarm", "missed_fault", "wrong_class", "wrong_widget", "wrong_value"):
        chk(f"error_categories.{c}", mine["error_categories"].get(c, 0), cats_t.get(c, 0))
    return n, mism


def provenance(tier, tasks, d, rows):
    """Recorded-metadata checks for one run directory."""
    meta = json.load(open(d / "run_meta.json"))
    ids = [r["task_id"] for r in rows]
    c = collections.Counter(ids)
    prov = {
        "provider": meta.get("provider"), "model_id": meta.get("model_id"), "condition": meta.get("condition"),
        "prompt_version": meta.get("prompt_version"), "prompt_template_sha256": meta.get("prompt_template_sha256"),
        "temperature_requested": meta.get("temperature_requested"), "max_tokens_meta": meta.get("max_tokens"),
        "image_size": meta.get("image_size"), "first_started_at": meta.get("first_started_at"),
        "last_started_at": meta.get("last_started_at"), "finished_at": meta.get("finished_at"),
        "n_errors_meta": meta.get("n_errors"), "n_parse_failures_meta": meta.get("n_parse_failures"),
        "rows": len(rows), "unique_task_ids": len(c), "duplicate_task_ids": sum(1 for v in c.values() if v > 1),
        "rows_not_in_dataset": len(set(ids) - {t["task_id"] for t in tasks}),
        "tasks_missing": len({t["task_id"] for t in tasks} - set(ids)),
        "row_max_tokens": dict(collections.Counter(r.get("max_tokens") for r in rows)),
        "row_temperature": dict(collections.Counter(r.get("temperature") for r in rows)),
        "row_model_ids": sorted({r.get("model_id") for r in rows}),
        "row_prompt_versions": sorted({r.get("prompt_version") for r in rows}),
        "rows_with_error_field": sum(1 for r in rows if r.get("error")),
        "rows_empty_text": sum(1 for r in rows if not (r.get("raw_text") or "").strip()),
        "rows_missing_prompt_sha": sum(1 for r in rows if not r.get("prompt_sha256")),
        "rows_missing_image_sha_for_image_condition": (sum(1 for r in rows if not r.get("image_sha256"))
                                                       if meta.get("condition") == "image" else None),
        "rows_missing_timestamp": sum(1 for r in rows if not r.get("timestamp")),
        "provider_settings_keys": sorted((meta.get("provider_settings") or {}).keys()),
    }
    ts = [r["timestamp"] for r in rows if r.get("timestamp")]
    if ts:
        prov["row_timestamp_min"], prov["row_timestamp_max"] = min(ts), max(ts)
        prov["row_timestamps_within_meta_window"] = bool(meta.get("first_started_at") and meta.get("finished_at")
                                                        and min(ts) >= meta["first_started_at"] and max(ts) <= meta["finished_at"])
    return prov


# ----------------------------------------------------------------------------- deck
def read_deck():
    try:
        from pptx import Presentation  # optional
    except Exception:
        return None
    p = Presentation(str(DECK))
    out = {}

    def dump(sh, acc):
        if sh.shape_type == 6:
            for s in sh.shapes:
                dump(s, acc)
            return
        if sh.has_text_frame and sh.text_frame.text.strip():
            acc["text"].append(sh.text_frame.text)
        if getattr(sh, "has_table", False) and sh.has_table:
            acc["tables"].append([[c.text for c in r.cells] for r in sh.table.rows])
        if getattr(sh, "has_chart", False) and sh.has_chart:
            ch = sh.chart
            acc["charts"].append({"categories": [str(c) for c in ch.plots[0].categories],
                                  "series": {s.name: list(s.values) for pl in ch.plots for s in pl.series}})

    for i, s in enumerate(p.slides, 1):
        if i in (15, 16, 17, 18):
            a = {"text": [], "tables": [], "charts": []}
            for sh in s.shapes:
                dump(sh, a)
            out[i] = a
    return out


# ----------------------------------------------------------------------------- main
def main():
    results = {"schema": "dashguard-audit.recalculated/1", "scorer": "AUDIT/tools/recompute_metrics.py (independent)",
               "runs": {}, "paired": {}, "notes": []}
    ds = {}
    for tier in ("full", "hard"):
        tasks = read_jsonl(ROOT / "runs" / tier / "dataset" / "tasks.jsonl")
        ds[tier] = tasks
        h = hashlib.sha256()
        for l in open(ROOT / "runs" / tier / "dataset" / "tasks.jsonl", "rb"):
            h.update(l.rstrip(b"\n"))
        man = json.load(open(ROOT / "runs" / tier / "dataset" / "manifest.json"))
        blind = {b["task_id"]: b for b in read_jsonl(ROOT / "runs" / tier / "dataset" / "blind" / "questions.jsonl")}
        results.setdefault("datasets", {})[tier] = {
            "n_tasks": len(tasks), "n_audit": sum(t["family"] == "audit" for t in tasks),
            "n_probe": sum(t["family"] == "probe" for t in tasks),
            "n_clean_audit": sum(t["family"] == "audit" and t["answer"]["value"]["consistent"] for t in tasks),
            "n_faulty_audit": sum(t["family"] == "audit" and not t["answer"]["value"]["consistent"] for t in tasks),
            "n_groups": len({t["group_id"] for t in tasks}),
            "n_unique_images": len({t["image_path"] for t in tasks}),
            "tasks_sha256_recomputed": h.hexdigest(), "tasks_sha256_manifest": man["tasks_sha256"],
            "tasks_hash_matches_manifest": h.hexdigest() == man["tasks_sha256"],
            "theme_counts": dict(collections.Counter(t["meta"].get("theme") for t in tasks)),
            "domain_counts": dict(collections.Counter(t["meta"].get("domain") for t in tasks)),
            "complexity_counts": dict(collections.Counter(t["meta"].get("complexity") for t in tasks)),
            "blind_questions_equal_task_questions": all(blind[t["task_id"]]["question"] == t["question"] for t in tasks),
        }
        # blind image hashes vs hashes recorded in responses (image condition)
        results["datasets"][tier]["_blind_image_sha"] = {
            tid: hashlib.sha256(open(ROOT / "runs" / tier / "dataset" / "blind" / b["image"], "rb").read()).hexdigest()
            for tid, b in blind.items()}

    per_task = {}  # (tier, run) -> {task_id: result}
    for tier in ("full", "hard"):
        tasks = ds[tier]
        by_id = {t["task_id"]: t for t in tasks}
        for d in sorted(Path(ROOT / "runs" / tier / "results").iterdir()):
            if not (d / "responses.jsonl").exists():
                continue
            rows_all = read_jsonl(d / "responses.jsonl")
            last = {}
            for r in rows_all:
                last[r["task_id"]] = r  # last line wins (resume semantics)
            rows = rows_all
            res, res_strict = {}, {}
            for tid, r in last.items():
                if tid in by_id:
                    res[tid] = score_row(by_id[tid], r, lenient=True)
                    res_strict[tid] = score_row(by_id[tid], r, lenient=False)
            per_task[(tier, d.name)] = res
            m = run_metrics(tasks, res)
            theirs = json.load(open(d / "metrics.json"))["runs"][0]
            n, mism = compare_with_metrics(m, theirs)
            # per-task agreement with the stored scores.jsonl
            stored = {s["task_id"]: s for s in read_jsonl(d / "scores.jsonl")}
            dis = [tid for tid in res if tid in stored and bool(stored[tid]["correct"]) != res[tid]["correct"]]
            sdis = [tid for tid in res if tid in stored and abs(stored[tid]["score"] - res[tid]["score"]) > 1e-9]
            strict = acc([(by_id[t], r) for t, r in res_strict.items()])
            prov = provenance(tier, tasks, d, rows)
            # image hash check
            if prov["condition"] == "image" and not d.name.startswith("baseline"):
                bs = results["datasets"][tier]["_blind_image_sha"]
                prov["rows_image_sha_matches_blind_pack"] = sum(1 for r in last.values() if r.get("image_sha256") == bs.get(r["task_id"]))
            # prompt hash consistency is checked across runs below
            prov["prompt_sha_by_task"] = {tid: r.get("prompt_sha256") for tid, r in last.items()}
            kind = "baseline" if d.name.startswith("baseline") else "model"
            errs = [{"task_id": t, "family": by_id[t]["family"], "variant": by_id[t]["variant"],
                     "probe_type": by_id[t]["probe_type"], "truth_fault_type": by_id[t]["answer"]["value"]["fault_type"] if by_id[t]["family"] == "audit" else None,
                     "category": r["cat"], "status": r["status"]} for t, r in res.items() if not r["correct"]]
            results["runs"][f"{tier}/{d.name}"] = {
                "incorrect_tasks": errs if len(errs) <= 15 else f"{len(errs)} incorrect (list omitted)",
                "tier": tier, "dir": str(d.relative_to(ROOT)), "kind": kind,
                "n_dataset": len(tasks), "coverage": rate(len(res), len(tasks)),
                "metrics": m, "bootstrap_cluster_ci_overall": cluster_bootstrap(tasks, res) if kind == "model" else None,
                "strict_title_matching_overall": strict,
                "n_fields_compared_with_metrics_json": n, "mismatches_vs_metrics_json": mism,
                "per_task_correct_disagreements_vs_scores_jsonl": len(dis), "per_task_disagreement_ids": dis[:20],
                "per_task_score_disagreements_vs_scores_jsonl": len(sdis),
                "provenance": prov,
            }
    # cross-run prompt / image hash consistency (same task + same condition => same prompt text)
    cons = {}
    for tier in ("full", "hard"):
        by_cond = collections.defaultdict(list)
        for k, v in results["runs"].items():
            if v["tier"] == tier and v["kind"] == "model":
                by_cond[v["provenance"]["condition"]].append(k)
        for cond, keys in by_cond.items():
            base = results["runs"][keys[0]]["provenance"]["prompt_sha_by_task"]
            same = all(results["runs"][k]["provenance"]["prompt_sha_by_task"] == base for k in keys)
            cons[f"{tier}/{cond}"] = {"runs": keys, "identical_prompt_sha_per_task_across_runs": same,
                                      "n_distinct_prompt_hashes_between_conditions_note": "prompts legitimately differ between conditions"}
    results["prompt_hash_consistency"] = cons
    for v in results["runs"].values():
        v["provenance"].pop("prompt_sha_by_task", None)
    for tier in results["datasets"]:
        results["datasets"][tier].pop("_blind_image_sha", None)

    # -------------------------------------------------------------- paired comparisons
    def pair(tier, a, b):
        ra, rb = per_task[(tier, a)], per_task[(tier, b)]
        ids = sorted(set(ra) & set(rb))
        b01 = sum(1 for i in ids if ra[i]["correct"] and not rb[i]["correct"])  # a right, b wrong
        c10 = sum(1 for i in ids if not ra[i]["correct"] and rb[i]["correct"])
        both = sum(1 for i in ids if ra[i]["correct"] and rb[i]["correct"])
        return {"n_common_task_ids": len(ids), "both_correct": both, "a_only_correct": b01, "b_only_correct": c10,
                "both_wrong": len(ids) - both - b01 - c10, "mcnemar_exact_p_two_sided": mcnemar_exact(b01, c10),
                "acc_a": sum(ra[i]["correct"] for i in ids) / len(ids), "acc_b": sum(rb[i]["correct"] for i in ids) / len(ids)}

    cl = "claude_cli__claude-{}-5-5__{}"
    for tier in ("full", "hard"):
        for m in ("haiku", "sonnet"):
            for other in ("text_layer", "question_only"):
                if (tier, cl.format(m, other)) in per_task:
                    results["paired"][f"{tier}: {m} image vs {other}"] = pair(tier, cl.format(m, "image"), cl.format(m, other))
            if (tier, cl.format(m, "question_only")) in per_task:
                results["paired"][f"{tier}: {m} text_layer vs question_only"] = pair(tier, cl.format(m, "text_layer"), cl.format(m, "question_only"))
        results["paired"][f"{tier}: haiku vs sonnet (image)"] = pair(tier, cl.format("haiku", "image"), cl.format("sonnet", "image"))
        results["paired"][f"{tier}: sonnet vs opus (image)"] = pair(tier, cl.format("sonnet", "image"), cl.format("opus", "image"))
        results["paired"][f"{tier}: haiku vs opus (image)"] = pair(tier, cl.format("haiku", "image"), cl.format("opus", "image"))
        results["paired"][f"{tier}: haiku vs sonnet (text_layer)"] = pair(tier, cl.format("haiku", "text_layer"), cl.format("sonnet", "text_layer"))
    # pooled (both tiers, disjoint task sets) for Claude image runs
    def pooled(name):
        k = n = 0
        e = []
        for tier in ("full", "hard"):
            r = per_task[(tier, name)]
            k += sum(x["correct"] for x in r.values())
            n += len(r)
        return k, n
    pool = {}
    for m in ("haiku", "sonnet", "opus"):
        k, n = pooled(cl.format(m, "image"))
        pool[m] = {**rate(k, n), "cp_one_sided_95_upper_error_bound": (cp_upper_zero(n) if k == n else None),
                   "rule_of_three_upper_error_bound": (3 / n if k == n else None)}
    results["pooled_image_both_tiers"] = pool
    hh = {}
    for a, b in (("haiku", "sonnet"), ("haiku", "opus"), ("sonnet", "opus")):
        b01 = c10 = 0
        for tier in ("full", "hard"):
            ra, rb = per_task[(tier, cl.format(a, "image"))], per_task[(tier, cl.format(b, "image"))]
            for i in ra:
                b01 += ra[i]["correct"] and not rb[i]["correct"]
                c10 += (not ra[i]["correct"]) and rb[i]["correct"]
        hh[f"{a} vs {b}"] = {"a_only_correct": b01, "b_only_correct": c10, "mcnemar_exact_p_two_sided": mcnemar_exact(b01, c10)}
    results["paired_pooled_image"] = hh
    gs = {t: results["datasets"][t]["n_groups"] for t in results["datasets"]}
    results["ceiling_bounds"] = {
        "tasks_upper_bound_447": cp_upper_zero(447), "rule_of_three_447": 3 / 447,
        "standard_296": cp_upper_zero(296), "hard_151": cp_upper_zero(151),
        "cluster_unit_note": "tasks in one group_id share a base scenario, so the independent unit is closer to the group",
        "n_groups": gs, "cp_upper_if_groups_independent_pooled": cp_upper_zero(sum(gs.values())),
        "can_rank_sonnet_vs_opus": False,
    }

    # -------------------------------------------------------------- deck claims
    R = results["runs"]
    M = lambda tier, name: R[f"{tier}/{name}"]["metrics"]
    pct = lambda x: round(100 * x, 1)
    ci = lambda e: f"{round(100 * e['ci_low'])}-{round(100 * e['ci_high'])}"
    claims = []

    def claim(slide, text, deck_value, mine, ok=None):
        claims.append({"slide": slide, "claim": text, "deck": deck_value, "recomputed": mine,
                       "verdict": "MATCH" if (ok if ok is not None else deck_value == mine) else "MISMATCH"})

    tbl = [("Claude Haiku 5.5", "claude_cli__claude-haiku-5-5", "98.3", "(96-99)", "97.4", "(93-99)", "65.2", "19.3"),
           ("Claude Sonnet 5.5", "claude_cli__claude-sonnet-5-5", "100", "(99-100)", "100", "(98-100)", "62.2", "21.3"),
           ("Claude Opus 5.5", "claude_cli__claude-opus-5-5", "100", "(99-100)", "100", "(98-100)", None, None),
           ("Gemini 2.5 Flash", "gemini__gemini-2.5-flash", "61.5", "(56-67)", "49.0", "(41-57)", None, None),
           ("Gemini 3.1 Flash-Lite", "gemini__gemini-3.1-flash-lite", "60.1", "(54-66)", "47.0", "(39-55)", None, None),
           ("Llama-4-Scout", "openrouter__meta-llama-llama-4-scout", "43.2", "(38-49)", None, None, None, None)]
    fmt = lambda x: "100" if x == 100 else ("%.1f" % x)
    for label, base, s_acc, s_ci, h_acc, h_ci, tl, qo in tbl:
        o = M("full", base + "__image")["overall"]
        claim(15, f"{label} standard image accuracy", s_acc, fmt(pct(o["rate"])))
        claim(15, f"{label} standard image Wilson CI", s_ci, f"({ci(o)})")
        if h_acc:
            ho = M("hard", base + "__image")["overall"]
            claim(15, f"{label} hard image accuracy", h_acc, fmt(pct(ho["rate"])))
            claim(15, f"{label} hard image Wilson CI", h_ci, f"({ci(ho)})")
        if tl:
            claim(15, f"{label} standard text-layer accuracy", tl, fmt(pct(M("full", base + "__text_layer")["overall"]["rate"])))
            claim(15, f"{label} standard question-only accuracy", qo, fmt(pct(M("full", base + "__question_only")["overall"]["rate"])))
    claim(15, "Hard text layer Haiku", "66.9", fmt(pct(M("hard", "claude_cli__claude-haiku-5-5__text_layer")["overall"]["rate"])))
    claim(15, "Hard text layer Sonnet", "58.3", fmt(pct(M("hard", "claude_cli__claude-sonnet-5-5__text_layer")["overall"]["rate"])))
    for nm, base, v in (("always consistent", "baseline__always_consistent__image", "29"),
                        ("uniform random", "baseline__uniform_random__image", "20"),
                        ("always faulty (majority class)", "baseline__always_faulty_majority_class__image", "13")):
        claim(15, f"standard baseline {nm}", v, str(round(100 * M("full", base)["overall"]["rate"])))
    claim(15, "Sonnet and Opus answer 447 of 447", "447/447 both",
          f"sonnet {pool['sonnet']['k']}/{pool['sonnet']['n']}, opus {pool['opus']['k']}/{pool['opus']['n']}",
          ok=(pool["sonnet"]["k"] == pool["sonnet"]["n"] == 447 and pool["opus"]["k"] == pool["opus"]["n"] == 447))
    claim(15, "'0 API errors' footnote (all rows in table)", 0, sum(R[k]["metrics"]["api_errors"] for k in R if R[k]["kind"] == "model"))
    claim(15, "'98 to 100% for Claude, 43 to 61% for the others' (standard)", "98-100 / 43-61",
          "%s-%s / %s-%s" % (round(100 * M("full", "claude_cli__claude-haiku-5-5__image")["overall"]["rate"]),
                              round(100 * M("full", "claude_cli__claude-opus-5-5__image")["overall"]["rate"]),
                              round(100 * M("full", "openrouter__meta-llama-llama-4-scout__image")["overall"]["rate"]),
                              round(100 * M("full", "gemini__gemini-2.5-flash__image")["overall"]["rate"])))
    # slide 16
    for m, lab in (("haiku", "Haiku"), ("sonnet", "Sonnet")):
        for cond, vals in (("image", {"haiku": 98.3, "sonnet": 100.0}), ("text_layer", {"haiku": 65.2, "sonnet": 62.2}),
                           ("question_only", {"haiku": 19.3, "sonnet": 21.3})):
            r = M("full", cl.format(m, cond))
            claim(16, f"left chart: {lab} {cond} (all 296)", vals[m], pct(r["overall"]["rate"]))
        pv = {"image": {"haiku": 95.8, "sonnet": 100.0}, "text_layer": {"haiku": 0.0, "sonnet": 14.6},
              "question_only": {"haiku": 0.0, "sonnet": 0.0}}
        for cond in ("image", "text_layer", "question_only"):
            e = M("full", cl.format(m, cond))["audit_by_visual_dependence"]["visual"]
            claim(16, f"right chart: {lab} {cond} (48 pixel-only audits)", pv[cond][m], pct(e["rate"]))
            if cond == "image" or True:
                pass
        for ft in ("label_geometry_mismatch", "legend_swap"):
            for cond in ("text_layer", "question_only"):
                e = M("full", cl.format(m, cond))["by_fault_type_audit"][ft]
                claim(16, f"'0 of 16 without the image': {lab} {cond} {ft}", "0/16", f"{e['k']}/{e['n']}")
    e = M("full", cl.format("sonnet", "text_layer"))["by_fault_type_audit"]["status_threshold_mismatch"]
    claim(16, "Sonnet text-layer: 7 pixel-only audits solved ('7 of 48 on status lights'), all from status_threshold",
          "7 of 48", f"{e['k']} of {e['n']} status-light audits; {M('full', cl.format('sonnet', 'text_layer'))['audit_by_visual_dependence']['visual']['k']} of 48 pixel-only",
          ok=(e["k"] == 7 and M("full", cl.format("sonnet", "text_layer"))["audit_by_visual_dependence"]["visual"]["k"] == 7))
    # slide 17
    chart17 = [("Opus 5.5", "claude_cli__claude-opus-5-5", 100.0, 100.0), ("Sonnet 5.5", "claude_cli__claude-sonnet-5-5", 100.0, 100.0),
               ("Haiku 5.5", "claude_cli__claude-haiku-5-5", 98.6, 98.0), ("Gemini 2.5 Flash", "gemini__gemini-2.5-flash", 97.9, 27.0),
               ("Gemini 3.1 Flash-Lite", "gemini__gemini-3.1-flash-lite", 95.8, 26.3), ("Llama-4-Scout", "openrouter__meta-llama-llama-4-scout", 84.0, 4.6)]
    for lab, base, pr, au in chart17:
        r = M("full", base + "__image")
        claim(17, f"{lab} probe accuracy", pr, pct(r["by_family"]["probe"]["rate"]))
        claim(17, f"{lab} audit accuracy", au, pct(r["by_family"]["audit"]["rate"]))
    for lab, base, v in (("Gemini 2.5 Flash", "gemini__gemini-2.5-flash", 65), ("Gemini 3.1 Flash-Lite", "gemini__gemini-3.1-flash-lite", 72),
                         ("Llama-4-Scout", "openrouter__meta-llama-llama-4-scout", 68)):
        e = M("full", base + "__image")["clean_false_positive_rate"]
        claim(17, f"{lab} false alarms of 72 clean", f"{v} of 72", f"{e['k']} of {e['n']}")
    for lab, base in (("Haiku", "claude_cli__claude-haiku-5-5"), ("Sonnet", "claude_cli__claude-sonnet-5-5"), ("Opus", "claude_cli__claude-opus-5-5")):
        e = M("full", base + "__image")["clean_false_positive_rate"]
        claim(17, f"'No Claude image run raises a false alarm on the 72 clean dashboards': {lab}", "0 of 72", f"{e['k']} of {e['n']}")
    fl = M("full", "gemini__gemini-3.1-flash-lite__image")
    claim(17, "Flash-Lite names status_threshold on 64 of 69 false alarms",
          "64 of 69", f"{fl['false_alarm_labels'].get('status_threshold_mismatch', 0)} of {fl['false_alarms_answered']} answered false alarms "
          f"(+{fl['false_alarms_unanswered']} unanswered clean audits scored as false alarms)",
          ok=(fl["false_alarm_labels"].get("status_threshold_mismatch", 0) == 64 and fl["false_alarms_answered"] == 69))
    ll = M("full", "openrouter__meta-llama-llama-4-scout__image")
    claim(17, "Llama-4-Scout names value_mismatch on all 68 false alarms", "68 of 68",
          f"{ll['false_alarm_labels'].get('value_mismatch', 0)} of {ll['false_alarms_answered']}",
          ok=(ll["false_alarm_labels"].get("value_mismatch", 0) == 68 == ll["false_alarms_answered"]))
    hk = [M(t, "claude_cli__claude-haiku-5-5__image") for t in ("full", "hard")]
    errs = sum(m["overall"]["n"] - m["overall"]["k"] for m in hk)
    miss = sum(m["error_categories"].get("missed_fault", 0) for m in hk)
    claim(17, "Haiku made 9 errors in 447 tasks", "9 in 447", f"{errs} in {sum(m['overall']['n'] for m in hk)}")
    claim(17, "5 of Haiku's errors were faults called consistent", 5, miss)
    claim(17, "Sonnet and Opus made no errors", 0, sum(M(t, cl.format(x, 'image'))["overall"]["n"] - M(t, cl.format(x, 'image'))["overall"]["k"]
                                                       for t in ("full", "hard") for x in ("sonnet", "opus")))
    # ---- doc claims (docs/TECHNICAL_EXPLANATION.md section 7/8)
    claim("doc", "pooled Haiku image 438/447, Wilson 96.2-98.9", "438/447 (96.2-98.9)",
          f"{pool['haiku']['k']}/{pool['haiku']['n']} ({100*pool['haiku']['ci_low']:.1f}-{100*pool['haiku']['ci_high']:.1f})")
    claim("doc", "pooled Sonnet/Opus 447/447 Wilson lower bound 99.1%", "99.1", f"{100*pool['sonnet']['ci_low']:.1f}")
    for lab, base, want in (("Gemini 2.5 Flash", "gemini__gemini-2.5-flash", 0.43), ("Flash-Lite", "gemini__gemini-3.1-flash-lite", 0.34),
                            ("Llama-4-Scout", "openrouter__meta-llama-llama-4-scout", 0.39)):
        mm = M("full", base + "__image")
        claim("doc", f"{lab} detection macro-F1 (docs: {want}) and faulty recall >= 0.95", want,
              round(mm["detection"]["macro_f1"], 2), ok=(round(mm["detection"]["macro_f1"], 2) == want and mm["detection"]["faulty"]["recall"] >= 0.95))
    for lab, base, want in (("Gemini 2.5 Flash", "gemini__gemini-2.5-flash", "1/16"), ("Flash-Lite", "gemini__gemini-3.1-flash-lite", "0/16"),
                            ("Llama-4-Scout", "openrouter__meta-llama-llama-4-scout", "0/16")):
        e = M("full", base + "__image")["by_fault_type_audit"]["label_geometry_mismatch"]
        claim("doc", f"{lab} label_geometry_mismatch (docs: none solves it)", want, f"{e['k']}/{e['n']}")
    e = M("hard", cl.format("sonnet", "text_layer"))["audit_by_visual_dependence"]["visual"]
    claim("doc", "hard: Sonnet text layer solves 8/33 pixel-only audits, Haiku 0/33", "8/33 and 0/33",
          f"{e['k']}/{e['n']} and {M('hard', cl.format('haiku', 'text_layer'))['audit_by_visual_dependence']['visual']['k']}/33",
          ok=(e["k"] == 8 and M("hard", cl.format("haiku", "text_layer"))["audit_by_visual_dependence"]["visual"]["k"] == 0))
    # ---- direct comparison of deck table/chart cells with recomputed values (needs python-pptx)
    deck = read_deck()
    direct = []
    if deck and 15 in deck and 16 in deck and 17 in deck:
        def cell(tier, base, cond="image"):
            key = f"{tier}/{base}__{cond}"
            if key not in R:
                return None
            e = R[key]["metrics"]["overall"]
            return e
        tb = deck[15]["tables"][0]
        for row in tb[1:]:
            lab = row[0]
            hit = [t for t in tbl if t[0] == lab][0]
            base = hit[1]
            def f_acc(e):
                return f"{fmt(pct(e['rate']))}% ({round(100*e['ci_low'])}\u2013{round(100*e['ci_high'])})"
            exp = [f_acc(cell("full", base)),
                   f_acc(cell("hard", base)) if cell("hard", base) else "not completed",
                   (fmt(pct(cell("full", base, "text_layer")["rate"])) + "%") if cell("full", base, "text_layer") else "\u2013",
                   (fmt(pct(cell("full", base, "question_only")["rate"])) + "%") if cell("full", base, "question_only") else "\u2013"]
            for j, (got, want) in enumerate(zip(row[1:], exp)):
                direct.append({"slide": 15, "item": f"table[{lab}][col {j+1}]", "deck": got, "recomputed": want,
                               "verdict": "MATCH" if got == want else "MISMATCH"})
        want16a = {"Image": [pct(M("full", cl.format(m, "image"))["overall"]["rate"]) for m in ("haiku", "sonnet")],
                   "Text layer only": [pct(M("full", cl.format(m, "text_layer"))["overall"]["rate"]) for m in ("haiku", "sonnet")],
                   "Question only": [pct(M("full", cl.format(m, "question_only"))["overall"]["rate"]) for m in ("haiku", "sonnet")]}
        want16b = {"Image": [pct(M("full", cl.format(m, "image"))["audit_by_visual_dependence"]["visual"]["rate"]) for m in ("haiku", "sonnet")],
                   "Text layer only": [pct(M("full", cl.format(m, "text_layer"))["audit_by_visual_dependence"]["visual"]["rate"]) for m in ("haiku", "sonnet")],
                   "Question only": [pct(M("full", cl.format(m, "question_only"))["audit_by_visual_dependence"]["visual"]["rate"]) for m in ("haiku", "sonnet")]}
        for ci_, want in enumerate((want16a, want16b)):
            ch = deck[16]["charts"][ci_]
            for sname, vals in ch["series"].items():
                direct.append({"slide": 16, "item": f"chart{ci_+1} series '{sname}'", "deck": [round(v, 1) for v in vals],
                               "recomputed": want[sname], "verdict": "MATCH" if [round(v, 1) for v in vals] == want[sname] else "MISMATCH"})
        ch = deck[17]["charts"][0]
        order = {"Opus 5.5": "claude_cli__claude-opus-5-5", "Sonnet 5.5": "claude_cli__claude-sonnet-5-5", "Haiku 5.5": "claude_cli__claude-haiku-5-5",
                 "Gemini 2.5 Flash": "gemini__gemini-2.5-flash", "Gemini 3.1 Flash-Lite": "gemini__gemini-3.1-flash-lite",
                 "Llama-4-Scout": "openrouter__meta-llama-llama-4-scout"}
        for sname, fam in (("Probes: read one value", "probe"), ("Audits: detect, classify, localise", "audit")):
            want = [pct(M("full", order[c] + "__image")["by_family"][fam]["rate"]) for c in ch["categories"]]
            got = [round(v, 1) for v in ch["series"][sname]]
            direct.append({"slide": 17, "item": f"chart series '{sname}'", "deck": got, "recomputed": want,
                           "verdict": "MATCH" if got == want else "MISMATCH"})
    results["deck_direct_check"] = direct
    results["deck_claims"] = claims
    results["deck_extract"] = deck
    results["notes"].append("Independent parser/scorer; compared with metrics.json and scores.jsonl per run.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, sort_keys=False, default=str)
    # console summary
    bad = [c for c in claims + results["deck_direct_check"] if c["verdict"] != "MATCH"]
    print(f"direct deck cell checks: {len(results['deck_direct_check'])}")
    print(f"runs: {len(results['runs'])}; deck claims checked: {len(claims)}; mismatches: {len(bad)}")
    for c in bad:
        print("  MISMATCH slide", c["slide"], "-", c["claim"], "| deck:", c["deck"], "| recomputed:", c["recomputed"])
    tot_mism = sum(len(v["mismatches_vs_metrics_json"]) for v in results["runs"].values())
    tot_dis = sum(v["per_task_correct_disagreements_vs_scores_jsonl"] for v in results["runs"].values())
    print(f"metrics.json field mismatches: {tot_mism}; per-task correct disagreements vs scores.jsonl: {tot_dis}")
    print("wrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
