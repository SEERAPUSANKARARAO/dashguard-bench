"""GROUP A: invalid generation inputs. Expected: a clear error and no 'successful' partial/empty dataset.
Strict xfail = silently accepted (red-team found)."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from dashguard.models import BuildConfig


def cli_build(tmp_path, *args, timeout=300):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.getcwd(), os.environ.get("PYTHONPATH", "")]))
    return subprocess.run([sys.executable, "-m", "dashguard", "build", "--out", str(tmp_path / "o"), "--no-validate", *args],
                          capture_output=True, text=True, env=env, timeout=timeout)


@pytest.mark.parametrize("args", [["--seed", "abc"], ["--seed", "1.5"], ["--tier", "bogus"], ["--n-per-fault", "x"]])
def test_non_numeric_or_unknown_choice_rejected_by_argparse(tmp_path, args):
    p = cli_build(tmp_path, *args)
    assert p.returncode == 2


@pytest.mark.xfail(strict=True, reason="RED-TEAM A1 SUCCEEDED: `--n-per-fault 0 --n-clean 0` builds an EMPTY dataset and prints 'OK dataset' (exit 0)")
def test_zero_tasks_is_an_error(tmp_path):
    p = cli_build(tmp_path, "--n-per-fault", "0", "--n-clean", "0", "--probes", "1")
    assert p.returncode != 0


@pytest.mark.xfail(strict=True, reason="RED-TEAM A2 SUCCEEDED: negative counts / workers (--n-per-fault -3, --probes -1, --workers -2) are accepted silently")
@pytest.mark.parametrize("args", [["--n-per-fault", "-3", "--n-clean", "1"], ["--probes", "-1", "--n-per-fault", "1", "--n-clean", "1"],
                                  ["--workers", "-2", "--n-per-fault", "1", "--n-clean", "1"]])
def test_negative_counts_rejected(tmp_path, args):
    assert cli_build(tmp_path, *args).returncode != 0


@pytest.mark.xfail(strict=True, reason="RED-TEAM A3 SUCCEEDED: `--n-clean 0` yields a benchmark with no clean controls (false-alarm rate undefined), exit 0")
def test_no_clean_controls_is_an_error(tmp_path):
    assert cli_build(tmp_path, "--n-per-fault", "1", "--n-clean", "0", "--probes", "1").returncode != 0


@pytest.mark.xfail(strict=True, reason="RED-TEAM A4 SUCCEEDED: BuildConfig does not validate domains/themes/complexities/fault_types/restyle_fraction; "
                   "build_dataset then returns a PARTIAL or EMPTY dataset (build_errors>0) without raising, and the CLI exits 0")
@pytest.mark.parametrize("kw", [dict(domains=["bogus"]), dict(themes=["neon"]), dict(complexities=[9]), dict(complexities=[0]),
                                dict(fault_types=["bogus"]), dict(restyle_fraction=7.0)])
def test_invalid_config_values_rejected_at_construction(kw):
    with pytest.raises(Exception):
        BuildConfig(n_per_fault=1, n_clean=1, probes_per_group=1, **kw)


@pytest.mark.parametrize("kw", [dict(domains=[]), dict(themes=[])])
def test_empty_domain_or_theme_list_fails_loudly(tmp_path, kw):
    from dashguard.pipeline import build_dataset
    with pytest.raises(Exception):
        build_dataset(BuildConfig(n_per_fault=1, n_clean=1, probes_per_group=1, **kw), tmp_path, workers=1, log=lambda *_: None)


@pytest.mark.xfail(strict=True, reason="RED-TEAM A5 SUCCEEDED: `build` into --out deletes an existing <out>/dataset (rmtree) with no confirmation or marker check")
def test_build_does_not_silently_delete_existing_dataset(tmp_path):
    (tmp_path / "o" / "dataset").mkdir(parents=True)
    keep = tmp_path / "o" / "dataset" / "precious.txt"
    keep.write_text("x")
    cli_build(tmp_path, "--smoke")
    assert keep.exists()
