"""Pipeline and CLI: ``build --tier hard``, the manifest records the tier, repro rebuilds with it, standard is untouched."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dashguard import cli
from dashguard.io import read_jsonl
from dashguard.models import BuildConfig, FaultType, Task
from dashguard.pipeline import build_dataset, plan_groups
from dashguard.tiers import TIERS
from dashguard.validate import audit_blind_pack, validate_dataset


@pytest.fixture(scope="module")
def hard_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("hard_run")
    rc = cli.main(["build", "--out", str(out), "--tier", "hard", "--n-per-fault", "1", "--n-clean", "1", "--probes", "1",
                   "--workers", "4"])
    assert rc == 0
    return out


def test_cli_hard_build_has_no_rejection_and_records_the_tier(hard_run):
    man = json.loads((hard_run / "dataset" / "manifest.json").read_text())
    assert man["tier"] == "hard" and man["config"]["tier"] == "hard"
    assert man["config"]["complexities"] == [3]
    assert man["config"]["seed"] == TIERS["hard"].default_seed
    assert man["n_rejected_by_validation"] == 0 and man["n_build_errors"] == 0
    tasks = list(read_jsonl(hard_run / "dataset" / "tasks.jsonl", Task))
    assert len(tasks) >= 20 and all(t.meta["tier"] == "hard" and t.meta["complexity"] == 3 for t in tasks)
    assert all(r.passed for r in validate_dataset(hard_run / "dataset"))


def test_blind_pack_of_the_hard_tier_leaks_nothing(hard_run):
    ds = hard_run / "dataset"
    assert audit_blind_pack(ds)["n_leaks"] == 0
    blob = (ds / "blind" / "questions.jsonl").read_text().lower()
    for word in ("hard", "tier", "borderline", "transposition"):
        assert word not in blob
    names = " ".join(p.name for p in (ds / "blind" / "images").iterdir()).lower()
    assert "hard" not in names and "tier" not in names


def test_repro_rebuilds_the_hard_tier_from_the_manifest(hard_run):
    rc = cli.main(["repro", "--out", str(hard_run), "--workers", "4"])
    res = json.loads((hard_run / "repro.json").read_text())
    assert rc == 0 and res["identical"] is True and res["tier"] == "hard"
    assert res["tasks_sha256_a"] == res["tasks_sha256_b"] and res["image_hash_mismatches"] == 0


def test_hard_plan_uses_complexity_3_only_and_stays_balanced():
    t = TIERS["hard"]
    cfg = BuildConfig(seed=t.default_seed, n_per_fault=t.n_per_fault, n_clean=t.n_clean, probes_per_group=t.probes_per_group,
                      complexities=list(t.complexities), tier="hard")
    plan = plan_groups(cfg)
    assert {p["complexity"] for p in plan} == {3}
    by = {}
    for p in plan:
        by[p["fault_type"]] = by.get(p["fault_type"], 0) + 1
    assert by == {**{f.value: t.n_per_fault for f in FaultType if f is not FaultType.NONE}, "none": t.n_clean}
    from collections import Counter

    n = len(plan)
    assert set(Counter(p["domain"] for p in plan).values()) == {n // 3}  # domains and themes are balanced overall ...
    assert set(Counter(p["theme"] for p in plan).values()) == {n // 4}
    for ft in by:  # ... and within every fault type
        sub = [p for p in plan if p["fault_type"] == ft]
        assert set(Counter(p["theme"] for p in sub).values()) == {len(sub) // 4}


def test_standard_build_manifest_and_tasks_have_no_tier_trace(tmp_path):
    cfg = BuildConfig(seed=20261204, n_per_fault=1, n_clean=1, probes_per_group=1)
    ds = build_dataset(cfg, tmp_path, workers=4, validate=True, log=lambda *_: None)
    man = json.loads((ds / "manifest.json").read_text())
    assert "tier" not in man and "tier" not in man["config"]
    assert all("tier" not in t.meta for t in read_jsonl(ds / "tasks.jsonl", Task))
    # the frozen standard manifest (no tier key) still loads into a standard config
    assert BuildConfig.model_validate(man["config"]).tier == "standard"


def test_cli_defaults_come_from_the_tier(monkeypatch, tmp_path):
    seen = {}

    def fake_build(cfg, out, workers=None, validate=True, log=print):
        seen["cfg"] = cfg
        return Path(out) / "dataset"

    monkeypatch.setattr("dashguard.pipeline.build_dataset", fake_build)
    assert cli.main(["build", "--out", str(tmp_path / "a")]) == 0
    std = seen["cfg"]
    assert (std.seed, std.n_per_fault, std.n_clean, std.probes_per_group, std.complexities, std.tier) == \
        (20261204, 12, 12, 2, [1, 2, 3], "standard")
    assert cli.main(["build", "--out", str(tmp_path / "b"), "--tier", "hard"]) == 0
    h = TIERS["hard"]
    assert (seen["cfg"].seed, seen["cfg"].n_per_fault, seen["cfg"].n_clean, seen["cfg"].complexities) == \
        (h.default_seed, h.n_per_fault, h.n_clean, [3])
    assert cli.main(["build", "--out", str(tmp_path / "c"), "--tier", "hard", "--seed", "5", "--n-per-fault", "3"]) == 0
    assert (seen["cfg"].seed, seen["cfg"].n_per_fault) == (5, 3)
    assert cli.main(["build", "--out", str(tmp_path / "d"), "--tier", "hard", "--smoke"]) == 0
    assert seen["cfg"].n_per_fault == 2 and seen["cfg"].complexities == [3] and seen["cfg"].tier == "hard"
