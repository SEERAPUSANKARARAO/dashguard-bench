"""The standard tier must stay byte-identical to the frozen dataset (runs/full) after the tier work.

``golden_standard.json`` holds, for 51 tasks of 12 groups of the frozen build, the sha256 of the task JSON (as the
generator produces it, before the pipeline's opaque ids) and the pixel hash of the spec to render. The numbers were
taken from ``runs/full/dataset`` itself, not from the new code.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from dashguard.models import BuildConfig, FaultType
from dashguard.pipeline import plan_groups
from dashguard.tasks import build_group

GOLDEN = json.loads((Path(__file__).with_name("golden_standard.json")).read_text(encoding="utf-8"))


def _groups():
    plan = plan_groups(BuildConfig())  # the default config is the frozen standard config
    return [plan[i] for i in GOLDEN["plan_indices"]]


@pytest.mark.parametrize("p", _groups(), ids=lambda p: f"g{p['group_seed']}-{p['fault_type']}")
def test_standard_group_matches_the_frozen_dataset(p):
    cfg = BuildConfig()
    for explicit_tier in (False, True):
        kw = {"tier": "standard"} if explicit_tier else {}
        drafts = build_group(p["group_seed"], FaultType(p["fault_type"]), p["domain"], p["complexity"], p["theme"],
                             n_probes=cfg.probes_per_group, restyle=p["restyle"], **kw)
        assert drafts
        for d in drafts:
            want = GOLDEN["tasks"][d.task.task_id]
            assert "tier" not in d.task.meta
            assert hashlib.sha256(d.task.model_dump_json().encode()).hexdigest() == want["task_sha256"], d.task.task_id
            assert d.spec.pixel_hash() == want["spec_pixel_hash"], d.task.task_id


def test_standard_build_config_serialisation_gains_only_a_default_field():
    cfg = BuildConfig()
    assert cfg.tier == "standard"
    assert cfg.complexities == [1, 2, 3] and cfg.n_per_fault == 12 and cfg.n_clean == 12
