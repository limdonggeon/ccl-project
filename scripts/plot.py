"""선택 사항. matplotlib 설치 후 CPU 측정값을 PNG로 저장한다."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean


def plot(path):
    import matplotlib.pyplot as plt

    groups = defaultdict(lambda: defaultdict(list))
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            groups[float(row["density"])][int(row["size"])].append(float(row["cpu_ms"]))
    for density, samples in sorted(groups.items()):
        sizes = sorted(samples)
        plt.plot(sizes, [mean(samples[s]) for s in sizes], "o-", label=f"{density:.0%}")
    plt.xlabel("Image side (pixels)")
    plt.ylabel("Mean CPU time (ms)")
    plt.legend(title="Density")
    plt.tight_layout()
    plt.savefig(path.with_suffix(".png"))
    plt.close()


if __name__ == "__main__":
    plot(Path(sys.argv[1]))
