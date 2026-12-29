"""Adapters keep the original CPU, DPU and host files unchanged."""
import argparse
import sys
from contextlib import ExitStack
from time import perf_counter_ns as clock
from types import ModuleType
from unittest.mock import patch


def cpu_module(samples):
    try:
        import PIL.Image
    except ModuleNotFoundError:
        if samples:
            raise SystemExit("Sample files require Pillow: python3 -m pip install Pillow")
        # The synthetic path injects an in-memory loader, so no image I/O occurs.
        pil = ModuleType("PIL")
        pil.Image = None
        sys.modules["PIL"] = pil
        try:
            from cpu import cpu
        finally:
            del sys.modules["PIL"]
        return cpu
    from cpu import cpu
    return cpu


def run_cpu(cpu, image, n):
    with patch.object(cpu, "load_binary_gif", lambda _: image):
        start = clock()
        result = cpu.run_cpu_ccl("memory", n)
        return result, {"total_ms": (clock() - start) / 1e6}


class Device:
    def __init__(self, dpu, times):
        self.dpu, self.times = dpu, times

    def copy(self, dest, src, **kwargs):
        direction = "h2d" if isinstance(dest, str) else "d2h"
        start = clock()
        self.dpu.copy(dest, src, **kwargs)
        self.times[direction + "_ms"] += (clock() - start) / 1e6
        self.times[direction + "_bytes"] += len(src if direction == "h2d" else dest)


class Group:
    def __init__(self, sdk, times, **kwargs):
        self.times = times
        self.start = clock()
        self.context = sdk(**kwargs)

    def __enter__(self):
        self.group = self.context.__enter__()
        self.times["setup_ms"] = (clock() - self.start) / 1e6
        return self

    def __len__(self):
        return len(self.group)

    def __iter__(self):
        for dpu in self.group:
            yield Device(dpu, self.times)

    def exec(self):
        start = clock()
        self.group.exec()
        self.times["exec_ms"] = (clock() - start) / 1e6

    def __exit__(self, *exc):
        value = self.context.__exit__(*exc)
        self.times["post_start"] = clock()
        return value


def run_host(host, image, n, binary):
    # The current host exposes no return value. Intercept its final print only,
    # avoiding line tracing and retaining the original global merge code.
    result = {}
    times = dict(h2d_ms=0., d2h_ms=0., h2d_bytes=0, d2h_bytes=0)
    sdk = host.DpuSet
    args = argparse.Namespace(image="memory", nr_dpus=n, binary=str(binary))

    def capture(*args, **kwargs):
        frame = sys._getframe(1)
        if frame.f_code is host.main.__code__:
            result["end"] = clock()
            local = frame.f_locals
            result["data"] = local["w"], local["h"], len(local["roots"]), local["labels"]
            result["n"] = local["nr_dpus"]

    with ExitStack() as stack:
        stack.enter_context(patch.object(host, "load_binary_gif", lambda _: image))
        stack.enter_context(patch.object(host, "DpuSet", lambda **kw: Group(sdk, times, **kw)))
        stack.enter_context(patch.object(host, "print", capture, create=True))
        # Build the CLI parser outside the measured interval.
        parser = argparse.ArgumentParser()
        def parse():
            times["start"] = clock()
            return args
        parser.parse_args = parse
        replacement = argparse.Namespace(ArgumentParser=lambda: parser)
        stack.enter_context(patch.object(host, "argparse", replacement))
        host.main()
    if result.get("n") != n:
        raise RuntimeError(f"requested {n} DPUs, captured {result.get('n')}")
    times["total_ms"] = (result["end"] - times.pop("start")) / 1e6
    times["post_ms"] = (result["end"] - times.pop("post_start")) / 1e6
    return result["data"], times
