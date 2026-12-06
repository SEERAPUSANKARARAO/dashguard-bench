"""How well do the fields the Console shows BEFORE the answer reveal predict an audit's fault type?

Leave-one-out majority predictor over the exact visible field tuple (red-team E2 method). 'before' uses the
fields the pre-fix API served for audits (capabilities, difficulty, evidence, theme, domain); 'after' uses
what the fixed API serves (difficulty, theme, domain). Read-only. Usage: python3 AUDIT/tools/console_leak_probe.py
"""
from __future__ import annotations
import json, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dashguard.web import api  # noqa: E402


def loo(rows):
    groups = defaultdict(list)
    for i, (k, _) in enumerate(rows):
        groups[k].append(i)
    ok = 0
    for i, (k, y) in enumerate(rows):
        rest = [rows[j][1] for j in groups[k] if j != i]
        if rest:
            ok += Counter(rest).most_common(1)[0][0] == y
        else:
            ok += 0
    return ok / len(rows)


def main():
    ws = api.Workspace(ROOT / "runs")
    out = {}
    for run in ("full", "hard"):
        rd = ws.get(run)
        before, after, after_wide = [], [], []
        for t in rd.audits:
            ft = api.truth_fault_type(t) or "none"
            d = api.task_payload(rd, t.task_id)               # what is served without reveal (fixed API)
            full = api.task_payload(rd, t.task_id, reveal=True)  # includes evidence/capabilities
            assert "evidence" not in d and "capabilities" not in d
            before.append(((tuple(full["capabilities"]), d["difficulty"], full["evidence"]), ft))
            after.append(((d["difficulty"],), ft)); after_wide.append(((d["difficulty"], d["theme"], d["domain"]), ft))
        prior = Counter(y for _, y in after).most_common(1)[0][1] / len(after)
        out[run] = {"n_audits": len(after), "majority_prior": round(prior, 3),
                    "predictor_accuracy_before_fix__capabilities_difficulty_evidence": round(loo(before), 3),
                    "predictor_accuracy_after_fix__difficulty_only": round(loo(after), 3),
                    "predictor_accuracy_after_fix__difficulty_theme_domain": round(loo(after_wide), 3)}
    print(json.dumps(out, indent=2))
    (ROOT / "AUDIT" / "console_leak_probe.json").write_text(json.dumps(out, indent=2))


main()
