import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.common import compute_strips, load_binary_gif, make_global_label

def local_ccl_strip(mask, width: int, y0: int, height: int, strip_id: int):
    parent = [0]
    labels = [0] * (width * height)
    next_lbl = 1

    def uf_find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def uf_union(a: int, b: int) -> None:
        ra, rb = uf_find(a), uf_find(b)
        if ra == rb:
            return
        if ra < rb:
            parent[rb] = ra
        else:
            parent[ra] = rb

    for ly in range(height):
        gy = y0 + ly
        row_off = ly * width
        g_off = gy * width
        for x in range(width):
            if mask[g_off + x] == 0:
                continue
            up = labels[(ly - 1) * width + x] if (ly > 0 and mask[(gy - 1) * width + x]) else 0
            left = labels[row_off + (x - 1)] if (x > 0 and mask[g_off + (x - 1)]) else 0
            if up == 0 and left == 0:
                lbl = next_lbl
                next_lbl += 1
                parent.append(lbl)
                labels[row_off + x] = lbl
            elif up != 0 and left == 0:
                labels[row_off + x] = up
            elif up == 0 and left != 0:
                labels[row_off + x] = left
            else:
                labels[row_off + x] = up if up < left else left
                if up != left:
                    uf_union(up, left)

    global_labels = [0] * (width * height)
    for i, lbl in enumerate(labels):
        if lbl != 0:
            global_labels[i] = make_global_label(strip_id, uf_find(lbl))
    return global_labels

def run_cpu_ccl(image_path: str, nr_strips: int = 4):
    w, h, mask = load_binary_gif(image_path)
    strips = compute_strips(h, nr_strips)
    out = [0] * (w * h)

    for sid, y0, sh in strips:
        if sh == 0:
            continue
        part = local_ccl_strip(mask, w, y0, sh, sid)
        out[y0 * w : (y0 + sh) * w] = part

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
            lb = out[y_bot * w + x]
            lt = out[y_top * w + x]
            if lb != 0 and lt != 0:
                g_union(lb, lt)

    roots = set()
    for i, v in enumerate(out):
        if v != 0:
            r = g_find(v)
            out[i] = r
            roots.add(r)

    return w, h, len(roots), out

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="datasets/sample/sample_image1.gif")
    parser.add_argument("--strips", type=int, default=4)
    args = parser.parse_args()

    w, h, num_comp, labels = run_cpu_ccl(args.image, args.strips)
    nz = sum(1 for v in labels if v != 0)
    print(f"[CPU] image={args.image} size={w}x{h} strips={args.strips} components={num_comp} fg_pixels={nz}")

if __name__ == "__main__":
    main()