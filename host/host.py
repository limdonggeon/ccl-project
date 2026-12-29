import argparse
import sys
from pathlib import Path
from dpu import DpuSet

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.common import (
    ARGS_STRUCT,
    MAX_STRIP_ROWS,
    MAX_WIDTH,
    MRAM_ARGS_OFFSET,
    MRAM_IMG_OFFSET,
    MRAM_LBL_OFFSET,
    align8,
    compute_strips,
    load_binary_gif,
)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="datasets/sample/sample_image1.gif")
    parser.add_argument("--binary", default="ccl_dpu")
    parser.add_argument("--nr-dpus", type=int, default=4)
    args = parser.parse_args()

    w, h, mask = load_binary_gif(args.image)
    if w > MAX_WIDTH:
        raise ValueError(f"width {w} exceeds MAX_WIDTH {MAX_WIDTH}")

    img_stride = align8(w)
    lbl_stride = align8(w * 4)

    with DpuSet(nr_dpus=args.nr_dpus, binary=args.binary) as dpu_set:
        nr_dpus = len(dpu_set)
        strips = compute_strips(h, nr_dpus)

        for idx, dpu in enumerate(dpu_set):
            _, y0, sh = strips[idx]
            if sh > MAX_STRIP_ROWS:
                raise ValueError(f"strip height {sh} exceeds MAX_STRIP_ROWS {MAX_STRIP_ROWS}")

            args_buf = bytearray(ARGS_STRUCT.pack(w, sh, idx, 0, 0, 0))
            dpu.copy("mram_buf", args_buf, offset=MRAM_ARGS_OFFSET)

            slice_buf = bytearray(sh * img_stride)
            for ly in range(sh):
                src_off = (y0 + ly) * w
                dst_off = ly * img_stride
                slice_buf[dst_off : dst_off + w] = bytes(mask[src_off : src_off + w])
            dpu.copy("mram_buf", slice_buf, offset=MRAM_IMG_OFFSET)

        dpu_set.exec()

        labels = [0] * (w * h)
        for idx, dpu in enumerate(dpu_set):
            _, y0, sh = strips[idx]
            out_buf = bytearray(sh * lbl_stride)
            dpu.copy(out_buf, "mram_buf", offset=MRAM_LBL_OFFSET)
            for ly in range(sh):
                row_off = ly * lbl_stride
                for x in range(w):
                    base = row_off + x * 4
                    val = (
                        out_buf[base]
                        | (out_buf[base + 1] << 8)
                        | (out_buf[base + 2] << 16)
                        | (out_buf[base + 3] << 24)
                    )
                    labels[(y0 + ly) * w + x] = val

    uf_parent = {}

    def g_find(x: int) -> int:
        if x not in uf_parent:
            uf_parent[x] = x
        while uf_parent[x] != x:
            uf_parent[x] = uf_parent[uf_parent[x]]
            x = uf_parent[x]
        return x

    def g_union(a: int, b: int) -> None:
        ra, rb = g_find(a), g_find(b)
        if ra != rb:
            if ra < rb:
                uf_parent[rb] = ra
            else:
                uf_parent[ra] = rb

    for d in range(len(strips) - 1):
        _, y0, sh = strips[d]
        if sh == 0:
            continue
        y_bot = y0 + sh - 1
        y_top = y_bot + 1
        if y_top >= h:
            continue
        for x in range(w):
            lb = labels[y_bot * w + x]
            lt = labels[y_top * w + x]
            if lb != 0 and lt != 0:
                g_union(lb, lt)

    roots = set()
    for i, v in enumerate(labels):
        if v != 0:
            r = g_find(v)
            labels[i] = r
            roots.add(r)

    nz = sum(1 for v in labels if v != 0)
    print(f"[DPU] image={args.image} size={w}x{h} dpus={nr_dpus} components={len(roots)} fg_pixels={nz}")

if __name__ == "__main__":
    main()