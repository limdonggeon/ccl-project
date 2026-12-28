import struct
import numpy as np
from dpu import DpuSet

# common.h와 동일하게 맞출 상수
MAX_WIDTH = 256
MAX_STRIP_ROWS = 256
MAX_LABELS = (MAX_WIDTH * MAX_STRIP_ROWS) // 2 + 16
MAX_EQUIV_PAIRS = 4096

def align8(x):
    return (x + 7) & ~7

MRAM_ARGS_OFFSET = 0
MRAM_IMG_OFFSET = 64
MRAM_LBL_OFFSET = align8(MRAM_IMG_OFFSET + MAX_WIDTH * MAX_STRIP_ROWS * 1)
MRAM_EQUIV_OFFSET = align8(MRAM_LBL_OFFSET + MAX_WIDTH * MAX_STRIP_ROWS * 4)
MRAM_PARENT_OFFSET = align8(MRAM_EQUIV_OFFSET + MAX_EQUIV_PAIRS * 8)

def main():
    W, H = 64, 64
    img_stride = align8(W)
    lbl_stride = align8(W * 4)

    # 테스트용 U자형 이미지
    img = np.zeros((H, W), dtype=np.uint8)
    img[10:50, 20] = 1
    img[10:50, 40] = 1
    img[49, 20:41] = 1

    # 행 단위 8바이트 정렬 패딩
    img_padded = np.zeros((H, img_stride), dtype=np.uint8)
    img_padded[:, :W] = img

    with DpuSet(nr_dpus=4, binary="./ccl_dpu") as dpu_set:
        nr_dpus = len(dpu_set)
        base_h = H // nr_dpus
        rem_h = H % nr_dpus

        dpu_h = []
        dpu_y0 = []
        cur_y = 0

        # 1. 각 DPU에 메타데이터 + 담당 행 슬라이스 전송
        for idx, dpu in enumerate(dpu_set):
            h = base_h + (1 if idx < rem_h else 0)
            dpu_h.append(h)
            dpu_y0.append(cur_y)

            # struct dpu_args: 6 x uint32_t = 24 bytes (8바이트 정렬)
            args_buf = bytearray(struct.pack("<6I", W, h, idx, 0, 0, 0))
            dpu.copy("mram_buf", args_buf, offset=MRAM_ARGS_OFFSET)

            slice_buf = bytearray(img_padded[cur_y:cur_y + h, :].tobytes())
            dpu.copy("mram_buf", slice_buf, offset=MRAM_IMG_OFFSET)

            cur_y += h

        # 2. DPU 실행
        dpu_set.exec()

        # 3. 각 DPU의 로컬 라벨 결과 회수
        labels = np.zeros((H, W), dtype=np.uint32)
        elems_per_row = lbl_stride // 4

        for idx, dpu in enumerate(dpu_set):
            h = dpu_h[idx]
            y0 = dpu_y0[idx]
            out_buf = bytearray(h * lbl_stride)
            dpu.copy(out_buf, "mram_buf", offset=MRAM_LBL_OFFSET)
            arr = np.frombuffer(out_buf, dtype=np.uint32).reshape((h, elems_per_row))
            labels[y0:y0 + h, :] = arr[:, :W]

    # 4. Host에서 경계 행 4-연결성 Union-Find 병합
    parent = {}

    def uf_find(x):
        if x not in parent:
            parent[x] = x
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def uf_union(a, b):
        ra, rb = uf_find(a), uf_find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    for d in range(nr_dpus - 1):
        y_bot = dpu_y0[d] + dpu_h[d] - 1
        y_top = y_bot + 1
        for x in range(W):
            lb = int(labels[y_bot, x])
            lt = int(labels[y_top, x])
            if lb != 0 and lt != 0:
                uf_union(lb, lt)

    # 최종 라벨 치환
    for y in range(H):
        for x in range(W):
            v = int(labels[y, x])
            if v != 0:
                labels[y, x] = uf_find(v)

    print(f"Done. nr_dpus={nr_dpus}, root(10,20)={labels[10,20]}, root(49,40)={labels[49,40]}")

if __name__ == "__main__":
    main()
