"""Re-score every saved run with the corrected legend-swap element rule (audit item ARCH-02).

Read-only with respect to ``runs/``: the original ``scores.jsonl`` / ``metrics.json`` are never
touched. New scores are written to ``AUDIT/runs/final_validated/<tier>/<run>/``. No model is called;
the saved ``responses.jsonl`` files are scored again by the current ``dashguard.eval.scoring``.

For every run the script asserts that (a) the set of task ids is identical and (b) the headline
``correct`` flag is identical for every task. Only the partial-credit ``score``, the element
sub-score and the ``wrong_element`` category may change, and only for ``legend_swap`` audits.

Usage:  python3 AUDIT/tools/rescore_legend_swap.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dashguard.eval.scoring import score_responses  # noqa: E402
from dashguard.io import read_jsonl  # noqa: E402
from dashguard.models import Task, TaskScore  # noqa: E402

OUT = ROOT / "AUDIT" / "runs" / "final_validated"


def load_scores(path: Path) -> dict[str, TaskScore]:
    return {s.task_id: s for s in read_jsonl(path, TaskScore)}


def main() -> int:
    summary: list[dict] = []
    for tier in ("full", "hard"):
        tasks_path = ROOT / "runs" / tier / "dataset" / "tasks.jsonl"
        tasks = {t.task_id: t for t in read_jsonl(tasks_path, Task)}
        legend_ids = {i for i, t in tasks.items()
                      if t.family == "audit" and t.fault is not None and t.fault.fault_type.value == "legend_swap"}
        for run in sorted((ROOT / "runs" / tier / "results").iterdir()):
            resp = run / "responses.jsonl"
            if not resp.exists():
                continue
            new_dir = OUT / tier / run.name
            score_responses(tasks_path, resp, new_dir)
            old = load_scores(run / "scores.jsonl")
            new = load_scores(new_dir / "scores.jsonl")
            assert old.keys() == new.keys(), f"{tier}/{run.name}: task id sets differ"
            flips = [i for i in old if old[i].correct != new[i].correct]
            assert not flips, f"{tier}/{run.name}: correct flag changed for {flips[:5]}"
            changed = [i for i in old if (old[i].score, old[i].error_category) != (new[i].score, new[i].error_category)]
            assert all(i in legend_ids for i in changed), f"{tier}/{run.name}: change outside legend_swap"

            def element_rate(scores: dict[str, TaskScore]):
                rows = [scores[i] for i in legend_ids
                        if i in scores and scores[i].components.get("detection")]
                k = sum(1 for s in rows if s.components.get("element") is True)
                return k, len(rows)

            def mean_score(scores: dict[str, TaskScore]):
                rows = [scores[i].score for i in legend_ids if i in scores]
                return round(sum(rows) / len(rows), 4) if rows else None

            ok, on = element_rate(old)
            nk, nn = element_rate(new)
            summary.append({
                "tier": tier, "run": run.name, "n_legend_swap_audits_answered": len(
                    [i for i in legend_ids if i in old]),
                "correct_flags_changed": len(flips),
                "tasks_with_changed_score": len(changed),
                "legend_element_correct_old": f"{ok}/{on}", "legend_element_correct_new": f"{nk}/{nn}",
                "legend_mean_score_old": mean_score(old), "legend_mean_score_new": mean_score(new),
                "overall_accuracy_old": round(sum(s.correct for s in old.values()) / len(old), 4),
                "overall_accuracy_new": round(sum(s.correct for s in new.values()) / len(new), 4),
            })
    (OUT / "legend_swap_rescore_summary.json").write_text(
        json.dumps({"note": "scorer change only; no model re-run; originals in runs/*/results untouched",
                    "runs": summary}, indent=2), encoding="utf-8")
    for r in summary:
        print(f'{r["tier"]:5} {r["run"]:52} elem {r["legend_element_correct_old"]:>6} -> '
              f'{r["legend_element_correct_new"]:>6}  mean {r["legend_mean_score_old"]} -> {r["legend_mean_score_new"]}'
              f'  changed={r["tasks_with_changed_score"]} flips={r["correct_flags_changed"]}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
