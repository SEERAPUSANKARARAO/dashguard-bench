"""Shared fixtures: a generated sample of tasks (built, rendered and validated once per session, in parallel)."""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashguard.models import (DOMAINS, THEME_NAMES, DashboardSpec, FaultType, RenderMeta, Task,  # noqa: E402
                              ValidationReport)

# group seeds are unique per group so task ids / spec ids never collide
FAULT_TYPES = list(FaultType)
COMPLEXITIES = (2, 3)


def _cells(n_seeds: int):
    k = 0
    for s in range(n_seeds):
        for di, dom in enumerate(DOMAINS):
            for cx in COMPLEXITIES:
                for ft in FAULT_TYPES:
                    k += 1
                    seed = 880_000 + 37 * k + s
                    theme = THEME_NAMES[(k + s) % len(THEME_NAMES)]
                    yield dict(seed=seed, ft=ft.value, domain=dom, cx=cx, theme=theme, s=s, restyle=(k % 3 == 0))


def _work(args: tuple[dict, str]):
    """Worker: build one group, render its unique specs, validate every task. Returns plain strings."""
    from dashguard.faults import FaultNotApplicable
    from dashguard.render import render_dashboard
    from dashguard.tasks import build_group
    from dashguard.validate import validate_task

    cell, outdir = args
    try:
        drafts = build_group(cell["seed"], FaultType(cell["ft"]), cell["domain"], cell["cx"], cell["theme"],
                             n_probes=3, restyle=cell["restyle"])
    except FaultNotApplicable:
        return cell, None
    metas: dict[str, RenderMeta] = {}
    out = []
    for d in drafts:
        sid = d.spec.spec_id
        png = Path(outdir) / f"{sid}.png"
        if sid not in metas:
            metas[sid] = render_dashboard(d.spec, png)
        rep = validate_task(d.task, d.spec, metas[sid], png, d.task.fault)
        out.append((d.task.model_dump_json(), d.spec.model_dump_json(), metas[sid].model_dump_json(), str(png),
                    rep.model_dump_json()))
    return cell, out


def occluded_answer_marker(item, report) -> bool:
    """True when a rejection is a *real* dataset defect of one known kind: the line marker that decides a line probe is
    hidden behind another series' marker. Verified from the spec (drawn values) and the axis scale, not from the
    validator's own measurement, so a validator bug cannot explain itself away."""
    from dashguard.validate._measure import calibrate_axis
    from dashguard.validate._text import TextLayer

    task, spec, meta, _png = item
    failed = {c.name: c.detail for c in report.checks if not c.passed and c.severity == "error"}
    if task.family != "probe" or not task.probe_type.startswith("line_") or set(failed) - {"pixel_rederivation", "evidence_sufficiency"}:
        return False
    if not all("hidden behind another series" in d for d in failed.values()):
        return False
    wid = task.meta.get("widget_id")
    axis = calibrate_axis(TextLayer(meta), wid)
    w = spec.widget(wid)
    if axis is None or not getattr(w, "series", None):
        return False
    target = next((s for s in w.series if s.name == task.meta.get("series")), None)
    if target is None:
        return False
    idx = task.meta.get("peak_index")
    idxs = [idx] if isinstance(idx, int) else range(len(target.drawn_values))
    for i in idxs:
        for other in w.series:
            if other is not target and abs(other.drawn_values[i] - target.drawn_values[i]) * axis.px_per_unit <= 8.0:
                return True
    return False


class Sample:
    """The generated sample: items ``(Task, spec, meta, path)`` plus the validation reports."""

    def __init__(self, groups):
        self.cells, self.items, self.reports, self.skipped = [], [], [], 0
        for cell, out in groups:
            if out is None:
                self.skipped += 1
                continue
            for tj, sj, mj, png, rj in out:
                t = Task.model_validate_json(tj)
                self.items.append((t, DashboardSpec.model_validate_json(sj), RenderMeta.model_validate_json(mj), Path(png)))
                self.reports.append(ValidationReport.model_validate_json(rj))
                self.cells.append(cell)
        self.rejected = [(it, r) for it, r in zip(self.items, self.reports) if not r.passed]
        # rejections that are correct (a verified real dataset defect) versus false rejections (validator bugs)
        self.real_defects = [(it, r) for it, r in self.rejected if occluded_answer_marker(it, r)]
        self.false_rejections = [(it, r) for it, r in self.rejected if not occluded_answer_marker(it, r)]


@pytest.fixture(scope="session")
def sample(tmp_path_factory) -> Sample:
    cpus = os.cpu_count() or 2
    n_seeds = int(os.environ.get("DG_VALIDATE_SEEDS", 2 if cpus >= 4 else 1))  # more seeds = bigger calibration
    out = tmp_path_factory.mktemp("validate_sample")
    jobs = [(c, str(out)) for c in _cells(n_seeds)]
    workers = max(1, min(8, cpus))
    if workers == 1:
        groups = [_work(j) for j in jobs]
    else:
        with ProcessPoolExecutor(workers) as ex:
            groups = list(ex.map(_work, jobs, chunksize=2))
    return Sample(groups)


@pytest.fixture(scope="session")
def by_fault(sample):
    """First clean-twin-free faulty base audit item per fault type (plus a clean one)."""
    got = {}
    for it, rep in zip(sample.items, sample.reports):
        t = it[0]
        if t.family == "audit" and t.variant == "base":
            key = t.fault.fault_type.value if t.fault else "none"
            got.setdefault(key, it)
    return got


@pytest.fixture(scope="session")
def probes(sample):
    """First probe item per probe type."""
    got = {}
    for it in sample.items:
        t = it[0]
        if t.family == "probe":
            got.setdefault(t.probe_type, it)
    return got
