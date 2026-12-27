"""Measure fixed-frame Numba leaf searches on Windows x64 in separate replays."""
import argparse
import ctypes as ct
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from llvmlite import binding as llvm
from numba import types

from .memory import inputs
from .report import check, read_records
from .run import METHODS, ROOT, environment, write_rows


def instrument(body):
    # Only accept straight-line register saves before the first branch, with
    # a single mirrored epilogue. No calls, dynamic stack or red-zone locals.
    lines = [s.strip() for s in body.splitlines() if s.strip()]
    saves = [s.split()[1] for s in lines if s.startswith("pushq")]
    n = len(saves)
    if (not n or not all(re.fullmatch(r"pushq\s+%r\w+", s) for s in lines[:n])
            or lines[-1] != "retq"
            or [s.split() for s in lines[-1-n:-1]] != [["popq", r] for r in saves[::-1]]):
        raise ValueError("Unsupported stack frame")
    for s in lines[n:-1-n]:
        if re.search(r"\b(call\w*|pop\w*|ret\w*|enter|leave|syscall|int)\b", s):
            raise ValueError("Expected a leaf function")
        if "%rsp" in s and not re.fullmatch(r"movq\s+\d+\(%rsp\), %r(?!sp)\w+", s):
            raise ValueError("Unexpected stack access")
        if s.startswith("j") and not re.fullmatch(r"j\w+\s+\.LBB\d+_\d+", s):
            raise ValueError("External jump")
    # Windows x64 Numba uses RCX for the three-word result. Two extra
    # caller-owned words receive snapshots without disturbing flags or registers.
    lines.insert(n, "movq %rsp, 32(%rcx)")
    lines.insert(0, "movq %rsp, 24(%rcx)")
    return "\n".join(lines), 8 * n


def compile_probe(body):
    llvm.initialize_native_target()
    llvm.initialize_native_asmprinter()
    llvm.initialize_native_asmparser()
    triple = llvm.get_process_triple()
    if triple != "x86_64-pc-windows-msvc":
        raise RuntimeError("Native probe requires Windows x64")
    asm, expected = instrument(body)
    asm = asm.replace("$", "$$").replace("\n", r"\0A")
    module = llvm.parse_assembly(f'''
        target triple = "{triple}"
        define i32 @probe(ptr, ptr, ptr, ptr, i64, i64, ptr, i64, i64, i64) naked {{
          call void asm sideeffect "{asm}", "~{{memory}}"()
          unreachable
        }}
    ''')
    module.verify()
    machine = llvm.Target.from_triple(triple).create_target_machine(cpu=llvm.get_host_cpu_name())
    engine = llvm.create_mcjit_compiler(module, machine)
    engine.finalize_object()
    ptr, word = ct.c_void_p, ct.c_int64
    call = ct.CFUNCTYPE(ct.c_int, ptr, ptr, ptr, ptr, word, word, ptr, word, word, word)(
        engine.get_function_address("probe"))

    def run(prices, target):
        result = (word * 5)()
        status = call(result, None, None, None, prices.size, 8, prices.ctypes.data,
                      prices.size, 8, target)
        peak = result[3] - result[4]
        if status or peak != expected:
            raise ValueError("Measured stack depth differs from register saves")
        return result[:3], peak

    run.engine = engine  # keep compiled code alive
    return run


@lru_cache(maxsize=2)
def probe(method):
    if sys.platform != "win32":
        raise RuntimeError("Native probe requires Windows x64")
    fn = METHODS[method]
    fn.recompile()
    sig = (types.Array(types.int64, 1, "C", readonly=True), types.int64)
    if method == "pointer":
        sig += (types.Omitted(None),)
    if sig not in fn.signatures:
        raise ValueError("Unexpected compiled input representation")
    asm = fn.inspect_asm(sig)
    body = asm.split("@function\n", 1)[1].split("\n", 1)[1].split(".Lfunc_end0:", 1)[0]
    return compile_probe(body)


def measure(row):
    rows, prices = inputs(row["size"])
    (left, right, count), peak = probe(row["method"])(prices, row["target"])
    ids = ("", "") if left < 0 else (rows[left][1], rows[right][1])
    if count != row["comparisons"] or ids != (row["left_id"], row["right_id"]):
        raise ValueError("Probe result differs from timed trial")
    if not (int(row["nrt_baseline"]) == int(row["nrt_allocations"]) == 1):
        raise ValueError("Unaccounted heap allocations")
    return {k: row[k] for k in ("size", "seed", "scenario", "target", "run", "method")} | {
        "comparisons": count, "stack_bytes": peak, "heap_bytes": 0, "peak_mb": peak / 1e6}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    root = args.output
    records = read_records(root / "raw.csv")
    check(records)
    metadata = environment()
    metadata.update(source=json.loads((root / "environment.json").read_text())["started"],
                    workers=args.workers, scope="Windows x64 native leaf stack and NRT heap")
    with (root / "native-environment.json").open("x") as file:
        json.dump(metadata, file, indent=2)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        write_rows(root / "native.csv", pool.map(measure, records))
