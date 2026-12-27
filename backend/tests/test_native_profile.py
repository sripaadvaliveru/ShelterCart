"""Calibration and evidence checks for the separate native profiling pass."""
import csv
import json

import pytest
from llvmlite import binding as llvm

from benchmarks.native import compile_probe, inputs, instrument, measure
from benchmarks.report import attach_native, read_records
from benchmarks.run import ROOT, environment


@pytest.mark.skipif(llvm.get_process_triple() != "x86_64-pc-windows-msvc",
                    reason="Windows x64 profiling ABI")
def test_calibration_and_search_replay():
    _, prices = inputs(1000)
    calibration = compile_probe(
        "pushq %rbx\npushq %rdi\nxorl %eax, %eax\npopq %rdi\npopq %rbx\nretq")
    assert calibration(prices, 1)[1] == 16
    for row in read_records(ROOT / "raw.csv")[:2]:
        sample = measure(row)
        assert sample["peak_mb"] == sample["stack_bytes"] / 1_000_000


@pytest.mark.parametrize("instruction", ["callq other", "subq $32, %rsp", "jmp other", "retq"])
def test_reject_unmeasured_stack_paths(instruction):
    with pytest.raises(ValueError):
        instrument(f"pushq %rbx\n{instruction}\npopq %rbx\nretq")


def test_profile_import_requires_matching_evidence(tmp_path):
    meta = environment()
    (tmp_path / "environment.json").write_text(json.dumps(meta))
    (tmp_path / "native-environment.json").write_text(json.dumps(dict(meta, source=meta["started"])))
    trial = read_records(ROOT / "raw.csv")[0]
    keys = ("size", "seed", "scenario", "target", "run", "method", "comparisons")
    sample = {k: trial[k] for k in keys} | dict(stack_bytes=16, heap_bytes=0, peak_mb=0.000016)

    def load(**changes):
        with (tmp_path / "native.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=sample.keys())
            writer.writeheader()
            writer.writerow(sample | changes)
        attach_native(tmp_path, [trial])

    load()
    assert float(trial["peak_mb"]) == 0.000016
    for change in (dict(run=2), dict(heap_bytes=8), dict(peak_mb=0), dict(comparisons=-1)):
        with pytest.raises(ValueError):
            load(**change)
