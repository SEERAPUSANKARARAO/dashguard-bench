"""Shared helpers for the red-team tests (AUDIT/new_tests_proposed).

Run from the repo root (or a copy of it) with PYTHONPATH pointing at that root:
    DASHGUARD_DATASET=runs/full/dataset PYTHONPATH=$PWD python3 -m pytest AUDIT/new_tests_proposed -q -p no:cacheprovider
The dataset is only READ; every mutant is written under a pytest tmp dir.
"""
from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pytest
from PIL import Image

from dashguard.models import DashboardSpec, RenderMeta, Task
from dashguard.validate import load_items, validate_task

DATASET = Path(os.environ.get("DASHGUARD_DATASET", "runs/full/dataset"))


def need_dataset() -> Path:
    if not (DATASET / "tasks.jsonl").is_file():
        pytest.skip(f"dataset {DATASET} not found (set DASHGUARD_DATASET)")
    return DATASET


@lru_cache(maxsize=1)
def items():
    return load_items(need_dataset())


def pick(pred: Callable[[Task], bool], n: int = 1, skip: int = 0):
    out = [it for it in items() if pred(it[0])]
    if len(out) < n + skip:
        pytest.skip("not enough matching tasks in this dataset")
    return out[skip: skip + n]


def faulty_audit(fault_type: str):
    return lambda t: t.family == "audit" and t.fault is not None and t.fault.fault_type.value == fault_type


def clean_audit(t: Task) -> bool:
    return t.family == "audit" and t.fault is None


def probe(kind: str):
    return lambda t: t.family == "probe" and t.probe_type == kind


def rgb(item) -> np.ndarray:
    return np.array(Image.open(item[3]).convert("RGB"))


def save_png(arr: np.ndarray, tmp: Path, name: str) -> tuple[Path, str]:
    p = tmp / name
    Image.fromarray(np.ascontiguousarray(arr)).save(p, format="PNG")
    return p, hashlib.sha256(p.read_bytes()).hexdigest()


def validate(item, *, task=None, spec=None, meta=None, path=None, sha: Optional[str] = None):
    """validate_task on (a mutated copy of) an item. ``sha`` = the attacker repairs meta.image_sha256."""
    t, s, m, p = item
    m2 = m.model_copy(deep=True)
    if sha is not None:
        m2.image_sha256 = sha
    return validate_task(task or t, spec or s, meta or m2, path or p, (task or t).fault)


def failed(rep) -> list[str]:
    return [c.name for c in rep.checks if not c.passed and c.severity == "error"]
