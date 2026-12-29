import struct
from pathlib import Path
from PIL import Image

MAX_WIDTH = 256
MAX_STRIP_ROWS = 256
MAX_LABELS = (MAX_WIDTH * MAX_STRIP_ROWS) // 2 + 16
MAX_EQUIV_PAIRS = 4096

def align8(x: int) -> int:
    return (x + 7) & ~7

MRAM_ARGS_OFFSET = 0
MRAM_IMG_OFFSET = 64
MRAM_LBL_OFFSET = align8(MRAM_IMG_OFFSET + MAX_WIDTH * MAX_STRIP_ROWS * 1)
MRAM_EQUIV_OFFSET = align8(MRAM_LBL_OFFSET + MAX_WIDTH * MAX_STRIP_ROWS * 4)
MRAM_PARENT_OFFSET = align8(MRAM_EQUIV_OFFSET + MAX_EQUIV_PAIRS * 8)

ARGS_STRUCT = struct.Struct("<6I")

def make_global_label(dpu_id: int, local_label: int) -> int:
    return (dpu_id << 20) | (local_label & 0x000FFFFF)

def load_binary_gif(path: str):
    p = Path(path)
    with Image.open(p) as im:
        gray = im.convert("L")
        w, h = gray.size
        raw = list(gray.getdata())
    mask = [1 if v > 127 else 0 for v in raw]
    return w, h, mask

def compute_strips(height: int, nr_strips: int):
    base_h = height // nr_strips
    rem_h = height % nr_strips
    strips = []
    y0 = 0
    for i in range(nr_strips):
        h = base_h + (1 if i < rem_h else 0)
        strips.append((i, y0, h))
        y0 += h
    return strips