#include <stdint.h>
#include <mram.h>
#include <defs.h>
#include "common.h"

__host struct dpu_args args;
__mram_noinit uint8_t mram_buf[MRAM_TOTAL_SIZE];

static uint8_t  __aligned(8) row_img[ALIGN8(MAX_WIDTH)];
static uint8_t  __aligned(8) prev_img[ALIGN8(MAX_WIDTH)];
static uint32_t __aligned(8) row_lbl[ALIGN8(MAX_WIDTH)];
static uint32_t __aligned(8) prev_lbl[ALIGN8(MAX_WIDTH)];
static uint32_t __aligned(8) slot_buf[2];

static uint32_t parent_get(uint32_t idx) {
    uint32_t base = idx & ~1u;
    uint32_t addr = MRAM_PARENT_OFFSET + base * sizeof(uint32_t);
    mram_read((__mram_ptr void const *)(mram_buf + addr), slot_buf, sizeof(slot_buf));
    return slot_buf[idx & 1u];
}

static void parent_set(uint32_t idx, uint32_t val) {
    uint32_t base = idx & ~1u;
    uint32_t addr = MRAM_PARENT_OFFSET + base * sizeof(uint32_t);
    mram_read((__mram_ptr void const *)(mram_buf + addr), slot_buf, sizeof(slot_buf));
    slot_buf[idx & 1u] = val;
    mram_write(slot_buf, (__mram_ptr void *)(mram_buf + addr), sizeof(slot_buf));
}

static uint32_t uf_find(uint32_t x) {
    while (1) {
        uint32_t px = parent_get(x);
        if (px == x) return x;
        uint32_t ppx = parent_get(px);
        parent_set(x, ppx);
        x = ppx;
    }
}

static void uf_union(uint32_t a, uint32_t b) {
    uint32_t ra = uf_find(a);
    uint32_t rb = uf_find(b);
    if (ra == rb) return;
    if (ra < rb) parent_set(rb, ra);
    else         parent_set(ra, rb);
}

int main(void) {
    if (me() != 0) return 0;

    mram_read((__mram_ptr void const *)(mram_buf + MRAM_ARGS_OFFSET),
              &args, ALIGN8(sizeof(args)));

    uint32_t w = args.width;
    uint32_t h = args.height;
    uint32_t dpu_id = args.dpu_id;
    uint32_t next_lbl = 1;
    uint32_t eq_cnt = 0;

    uint32_t img_stride = ALIGN8(w);
    uint32_t lbl_stride = ALIGN8(w * sizeof(uint32_t));

    parent_set(0, 0);

    for (uint32_t y = 0; y < h; y++) {
        uint32_t img_addr = ALIGN8(MRAM_IMG_OFFSET + y * img_stride);
        mram_read((__mram_ptr void const *)(mram_buf + img_addr), row_img, img_stride);

        for (uint32_t x = 0; x < w; x++) {
            if (row_img[x] == 0) {
                row_lbl[x] = 0;
                continue;
            }
            uint32_t up   = (y > 0 && prev_img[x]) ? prev_lbl[x] : 0;
            uint32_t left = (x > 0 && row_img[x - 1]) ? row_lbl[x - 1] : 0;

            if (up == 0 && left == 0) {
                uint32_t id = next_lbl++;
                if (id < MAX_LABELS) {
                    parent_set(id, id);
                }
                row_lbl[x] = id;
            } else if (up != 0 && left == 0) {
                row_lbl[x] = up;
            } else if (up == 0 && left != 0) {
                row_lbl[x] = left;
            } else {
                row_lbl[x] = (up < left) ? up : left;
                if (up != left) uf_union(up, left);
            }
        }

        uint32_t lbl_addr = ALIGN8(MRAM_LBL_OFFSET + y * lbl_stride);
        mram_write(row_lbl, (__mram_ptr void *)(mram_buf + lbl_addr), lbl_stride);

        for (uint32_t x = 0; x < w; x++) {
            prev_img[x] = row_img[x];
            prev_lbl[x] = row_lbl[x];
        }
    }

    for (uint32_t y = 0; y < h; y++) {
        uint32_t lbl_addr = ALIGN8(MRAM_LBL_OFFSET + y * lbl_stride);
        mram_read((__mram_ptr void const *)(mram_buf + lbl_addr), row_lbl, lbl_stride);

        for (uint32_t x = 0; x < w; x++) {
            if (row_lbl[x] != 0) {
                uint32_t root = uf_find(row_lbl[x]);
                row_lbl[x] = make_global_label(dpu_id, root);
            }
        }
        mram_write(row_lbl, (__mram_ptr void *)(mram_buf + lbl_addr), lbl_stride);
    }

    args.num_labels = next_lbl - 1;
    args.equiv_count = eq_cnt;
    mram_write(&args, (__mram_ptr void *)(mram_buf + MRAM_ARGS_OFFSET),
               ALIGN8(sizeof(args)));
    return 0;
}