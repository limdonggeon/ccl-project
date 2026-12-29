"""Run with python3 -m scripts.benchmark --help from the project root."""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from scripts.generate import cases
from scripts.verify import reference, verify
from scripts.runner import cpu_module, run_cpu, run_host
from scripts.plot import render

BASE = "suite case width height density parts backend expected".split()
TIMES = "total_ms setup_ms h2d_ms exec_ms d2h_ms post_ms h2d_bytes d2h_bytes".split()
RAW = BASE + "trial components status error".split() + TIMES
SUMMARY = BASE + "status passed trials min_ms max_ms speedup".split() + TIMES


def settings():
    p = argparse.ArgumentParser(description="4-way CCL: CPU + DPU, 4 strips by default")
    modes = ["all", "check", "bench", "samples", "smoke", "benchmark"]
    p.add_argument("suite", nargs="?", choices=modes, default="all")
    target = p.add_mutually_exclusive_group()
    target.add_argument("--cpu", action="store_true", help="CPU only")
    target.add_argument("--dpu-only", action="store_true", help="DPU only")
    p.add_argument("--hardware", action="store_true", help="SDK already configured for real hardware")
    p.add_argument("--parts", nargs="+", type=int, default=[4])
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--warmup", type=int, default=1)
    p.add_argument("--case", help="exact input name, e.g. u_bridge")
    p.add_argument("--synthetic", action="store_true", help="exclude sample files")
    a = p.parse_args()
    mode = a.suite
    mode = {"smoke":"check", "benchmark":"bench"}.get(mode, mode)
    if a.repeat < 1 or a.warmup < 0 or min(a.parts) < 1:
        p.error("invalid repeat, warmup or parts")
    if mode == "samples" and a.synthetic:
        p.error("samples requires image files")
    hardware = a.hardware
    if hardware and "simulator" in (os.getenv("UPMEM_PROFILE","") + os.getenv("UPMEM_PROFILE_BASE","")).lower():
        p.error("SDK profile contains simulator")
    backend = "hardware" if hardware else "simulator"
    targets = (["cpu"] if not a.dpu_only else []) + ([] if a.cpu else [backend])
    if not a.cpu and not shutil.which("dpu-upmem-dpurte-clang"):
        p.error("UPMEM SDK not found. Activate the SDK or use --cpu.")
    suites = ["check", "bench"] if mode == "all" else [mode]
    if a.case and mode == "all":
        suites = ["bench" if a.case.startswith(("random_128_", "random_256_")) else "check"]
    samples = not a.synthetic and (not a.case or a.case.endswith(".gif"))
    return dict(suites=suites, targets=targets, parts=a.parts, repeat=a.repeat,
                warmup=a.warmup, case=a.case, samples=samples, seed=42,
                connectivity=4, nr_tasklets=1)


def group(writer, base, image, truth, call, cfg, baseline):
    values = []
    w, h, _ = image
    error = ""
    for trial in range(1-cfg["warmup"], cfg["repeat"]+1):
        row = dict(base, trial=trial, status="PASS")
        try:
            result, measures = call()
            row["components"] = result[2]
            verify(w, h, truth, result)
            if trial <= 0:
                continue
            row.update(measures)
            values.append(measures)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            row.update(status="FAIL", error=error)
        writer.writerow(row)
        if error:
            break
    summary = dict(base, status="FAIL" if error else "PASS", passed=len(values), trials=cfg["repeat"])
    if not error:
        summary.update({k: median(v[k] for v in values) for k in values[0]})
        times = [v["total_ms"] for v in values]
        summary.update(min_ms=min(times), max_ms=max(times))
        if base["suite"] == "bench" and base["backend"] == "hardware" and baseline and summary["total_ms"]:
            summary["speedup"] = baseline / summary["total_ms"]
    if error:
        print("FAIL", base["case"], base["backend"], base["parts"], error, flush=True)
    return summary


def display(rows):
    first = rows[0]
    shape = f"{first['width']}x{first['height']}"
    status = "PASS" if all(r["status"] == "PASS" for r in rows) else "FAIL"
    line = [f"{status} {first['case']:<19} {shape:>7}  n={first['parts']}"]
    for row in rows:
        label = "CPU" if row["backend"] == "cpu" else "DPU"
        value = f"{row['total_ms']:.3f} ms" if row["status"] == "PASS" else "FAIL"
        line.append(f"{label} {value}")
        if "exec_ms" in row:
            line.append(f"exec {row['exec_ms']:.3f} ms")
        if "speedup" in row:
            line.append(f"{row['speedup']:.2f}x")
    print(" | ".join(line), flush=True)


def run(cfg, out, binary, elapsed):
    cpu = cpu_module(cfg["samples"])
    if cfg["targets"] != ["cpu"]:
        from host import host
        build_start = perf_counter()
        subprocess.run(["dpu-upmem-dpurte-clang", "-O2", "-Wall", "-Wextra",
                        "-DNR_TASKLETS=1", "-Icommon", "dpu/dpu.c", "-o", str(binary)],
                       cwd=ROOT, check=True)
        elapsed["build"] = perf_counter() - build_start
    failed = False
    with (out/"results.csv").open("x", newline="") as raw, (out/"summary.csv").open("x", newline="") as stats:
        writer, summary = csv.DictWriter(raw, RAW), csv.DictWriter(stats, SUMMARY)
        writer.writeheader()
        summary.writeheader()
        for suite in cfg["suites"]:
            suite_start = perf_counter()
            counts = Counter()
            bench = suite == "bench"
            options = dict(cfg, patterns=suite=="check",
                           sizes={"check":[8,32], "bench":[128,256], "samples":[]}[suite],
                           densities=[.1,.5,.9] if bench else [0,.5,1])
            if not bench:
                options.update(repeat=1, warmup=0)
            label = f"median of {options['repeat']}, warmup {options['warmup']}" if bench else "single run"
            print(f"\n[{suite}] {label} | {', '.join(cfg['targets'])}", flush=True)
            for name, w, h, mask in cases(options, ROOT):
                if cfg["case"] and cfg["case"] != name:
                    continue
                image = w, h, mask
                truth = reference(*image)
                for n in cfg["parts"]:
                    if n > h or (cfg["targets"] != ["cpu"] and (w > 256 or (h+n-1)//n > 256)):
                        raise SystemExit(f"{name}: unsupported size or parts={n}")
                    baseline = None
                    rows = []
                    for backend in cfg["targets"]:
                        base = dict(suite=suite, case=name, width=w, height=h, density=sum(mask)/(w*h),
                                    parts=n, backend=backend, expected=truth[0])
                        if backend == "cpu":
                            call = lambda: run_cpu(cpu, image, n)
                        else:
                            call = lambda: run_host(host, image, n, binary)
                        row = group(writer, base, image, truth, call, options, baseline)
                        if backend == "cpu":
                            baseline = row.get("total_ms")
                        rows.append(row)
                        summary.writerow(row)
                        counts[row["status"]] += 1
                        raw.flush()
                        stats.flush()
                    display(rows)
            if not counts:
                raise SystemExit(f"No matching case in {suite}: {cfg['case']}")
            elapsed[suite] = perf_counter() - suite_start
            print(f"[{suite}] PASS={counts['PASS']} FAIL={counts['FAIL']}", flush=True)
            failed |= bool(counts["FAIL"])
    render(out/"summary.csv")
    return int(failed)


def main():
    start = perf_counter()
    elapsed = {}
    cfg = settings()
    (ROOT/"results").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="ccl_", dir=str(ROOT/"results")))
    print("Output:", out, flush=True)
    (out/"effective.json").write_text(json.dumps(cfg, indent=2))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            return run(cfg, out, Path(tmp)/"ccl_dpu", elapsed)
    finally:
        elapsed["total"] = perf_counter() - start
        print("\nElapsed | " + " | ".join(f"{k} {v:.3f} s" for k, v in elapsed.items()), flush=True)
        (out/"elapsed_seconds.json").write_text(json.dumps(elapsed, indent=2))


if __name__ == "__main__":
    sys.exit(main())
