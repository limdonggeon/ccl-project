import csv
import json
import sys
from itertools import product
from pathlib import Path
from time import perf_counter

from cpu.ccl import label
from host.host import run_dpu
from .generate import generate
from .verify import equivalent


def self_test():
    diagonal = [[1, 0], [0, 1]]
    for conn, expected in [(4, [[1, 0], [0, 2]]), (8, [[1, 0], [0, 1]])]:
        actual, count = label(diagonal, conn)
        if not equivalent(expected, actual) or count != max(expected[-1]):
            raise RuntimeError(f"CPU self-test failed ({conn})")
    print("CPU self-test passed")


def main(config, output):
    cfg = json.loads(Path(config).read_text())
    self_test()
    conn = cfg["connectivity"]
    with (Path(output) / "results.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["size", "density", "repeat", "components", "cpu_ms",
                         "dpus", "tasklets", "pim_total_ms", "correct"])
        for size, density in product(cfg["sizes"], cfg["densities"]):
            image = generate(size, density, cfg["seed"])
            for trial in range(1, cfg["repeat"] + 1):
                start = perf_counter()
                labels, count = label(image, conn)
                cpu_ms = (perf_counter() - start) * 1000
                row = [size, density, trial, count, round(cpu_ms, 4)]
                if not cfg["run_dpu"]:
                    writer.writerow(row + ["", "", "", ""])
                else:
                    for n in cfg["nr_dpus"]:
                        start = perf_counter()
                        result = run_dpu(image, conn, n, cfg["nr_tasklets"])
                        elapsed = (perf_counter() - start) * 1000
                        ok = equivalent(labels, result)
                        writer.writerow(row + [n, cfg["nr_tasklets"], round(elapsed, 4), ok])
                        if not ok:
                            raise RuntimeError(f"CCL mismatch: {size=} {density=} {n=}")
                stream.flush()
            print(f"Finished {size=} {density=}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
