# ShelterCart benchmark protocol

## Reproduce

Run from the repository root with the project virtual environment installed.
Use an unused output directory for every new experiment. The runner opens
raw evidence in exclusive mode to avoid overwriting a previous experiment.

```powershell
.\.venv\Scripts\python.exe -m benchmarks.run --output benchmarks/repeat
.\.venv\Scripts\python.exe -m benchmarks.memory --output benchmarks/repeat
.\.venv\Scripts\python.exe -m benchmarks.native --output benchmarks/repeat --workers 3
.\.venv\Scripts\python.exe -m benchmarks.report --output benchmarks/repeat
```

To load the existing verified results into the local dashboard database,
run only `python -m benchmarks.report --output benchmarks/results` in the virtual environment. Pass
`--database path/to/test.sqlite3` for an isolated import. The importer
keys each batch by its UTC start time and updates the same rows on reruns.
The server only reads measurements through GET /benchmarks.

## How to read the files

- environment.json records the processor, visible RAM, OS, Python, installed
  packages, compiler settings and monotonic clock resolution.
- trials.csv is the combined per-trial export. Its peak_mb column contains
  the native auxiliary peak in decimal MB. Keep the component files for audit.
- timings.csv preserves each timed call. raw.csv adds the paired native
  allocation counters. The report rejects missing, repeated, inconsistent
  or disagreeing runs before publishing.
- means.csv contains 20 method/scenario/size groups. Each mean uses all
  five trials without trimming. The reduction column on the pointer row
  is 100 × (1 − mean pointer time / mean naive time). Negative means slower.
- comparisons.svg and ms.svg use logarithmic scales on both axes and
  shared limits across the two scenario panels. Hover a marker for its value.

## Experimental design

The five sizes are 1,000, 10,000, 50,000, 100,000 and 500,000 products.
Each uses seed 20261225 + size. Product IDs are unique. Even integer prices
from ₹10 through ₹10,000 are sorted by price then ordinal ID. Duplicate
prices are checked. Two distinct seeded rows determine the valid target.
The same array is used with ₹10,001 for a guaranteed miss. Neither search
uses parity shortcuts. The returned pair can differ from the seeded pair.

Both methods receive the same read-only contiguous int64 input. The Numba
loops warm up before timing. Method order alternates each repetition.
perf_counter_ns covers one compiled dispatcher call, including its fixed
argument and return overhead. No sorting, trace, profiling, network, database
access or rendering is timed. Short calls are sensitive to dispatch overhead,
clock granularity and scheduling. A single seeded target per size means the
hit curves reflect where a match occurred, not an average over all targets.
This was a shared development machine without processor isolation.

## Memory scope

After timing, each trial is repeated with native Numba Runtime (NRT)
allocation statistics enabled. The input is already allocated. Each
empty read-only vector control measures the input adapter's allocation.
The counter resolution is one allocation event. Where both control and
search register exactly one event, nrt_extra_mb is 0 for extra NRT-managed
heap storage. This is not a measurement of total memory consumption.
NRT counters do not expose allocation byte sizes, Python objects, stack,
registers or non-NRT native allocations. The original raw.csv therefore
retains NA for peak_mb until the report joins the separate native.csv
measurements into trials.csv. A missing profile stays pending in the UI.

### Native auxiliary peak

Run benchmarks.native on Windows x64 with the recorded Numba and LLVM
versions. Other platforms can import the saved results without running
the probe. The profiler is specific to the two compiled leaf routines.
Use the project's trusted search code and compiler only.

1. Recompile the read-only int64 specialisation after warm-up and inspect
   the compiler's assembly. Both functions save registers before the
   first branch and restore them just before returning. There are no
   nested calls, dynamic stack adjustments or heap allocation paths.
2. LLVM reassembles the same instructions with two additional stores.
   They record the stack pointer at entry and just after the last save
   in a caller-owned buffer. Neither store changes the stack or flags.
   The difference is the maximum callee-owned stack depth for this
   fixed frame. Each replay checks this against the number of 8-byte saves.
   A calibration test saves two registers and must measure 16 bytes.
3. Every replay verifies the ordered result and pair count against the
   original trial. The importer checks the source batch, environment,
   all trial keys, heap controls and frame consistency. Any extra NRT
   allocation invalidates this method until its live byte count is known.
4. With zero extra heap, the measured peak equals the stack depth.
   Stack addresses resolve bytes and register saves change depth in
   8-byte increments. MB uses 1,000,000 bytes. The caller's arguments,
   return address, result storage, input array, code, registers and Python
   runtime are outside this scope. This metric measures search workspace.
   It cannot describe process RAM or predict other compiler builds.

The native pass used three worker processes. See native-environment.json.
Parallel profiling does not replace or retime the single-search trials.

### Supplementary Python heap peaks

The separate memory command replays the same search inputs and verifies
the ordered IDs and comparison count for each trial. It starts tracemalloc
after preparing the array and warming the compiled method. It records the
peak number of Python-tracked bytes during the call, including dispatcher,
argument and return overhead. Allocator reuse can reduce the measured value.
This excludes the prebuilt catalogue, native stack and untracked native
allocations. Resolution is one byte and one MB is 1,000,000 bytes.

The supplied memory pass used three independent worker processes
(`--workers 3`). The original single-search timings remain unchanged.
See memory-environment.json for the profiling environment and source batch.
The optional memory.csv must match all 100 original trial keys in order.
The dashboard and means.csv report these averages separately. Adding peaks
from different runs would not establish a simultaneous peak.
