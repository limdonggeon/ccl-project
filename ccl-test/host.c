#include <assert.h>
#include <dpu.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "common.h"

#ifndef DPU_BINARY
#define DPU_BINARY "./ccl_dpu"
#endif

typedef struct {
    uint32_t key;
    uint32_t parent;
    uint8_t  used;
} uf_entry_t;

static uf_entry_t *uf_table = NULL;
static size_t uf_cap = 1u << 18;

static size_t hash_u32(uint32_t x) {
    x ^= x >> 16;
    x *= 0x7feb352dU;
    x ^= x >> 15;
    x *= 0x846ca68bU;
    x ^= x >> 16;
    return (size_t)x & (uf_cap - 1);
}

static uint32_t uf_get_or_insert(uint32_t key) {
    size_t idx = hash_u32(key);
    while (uf_table[idx].used) {
        if (uf_table[idx].key == key) return key;
        idx = (idx + 1) & (uf_cap - 1);
    }
    uf_table[idx].used = 1;
    uf_table[idx].key = key;
    uf_table[idx].parent = key;
    return key;
}

static uint32_t uf_find_host(uint32_t key) {
    uf_get_or_insert(key);
    size_t idx = hash_u32(key);
    while (uf_table[idx].key != key) idx = (idx + 1) & (uf_cap - 1);
    uint32_t p = uf_table[idx].parent;
    if (p == key) return key;
    uint32_t r = uf_find_host(p);
    uf_table[idx].parent = r;
    return r;
}

static void uf_union_host(uint32_t a, uint32_t b) {
    uint32_t ra = uf_find_host(a);
    uint32_t rb = uf_find_host(b);
    if (ra == rb) return;
    size_t idx = hash_u32(rb);
    while (uf_table[idx].key != rb) idx = (idx + 1) & (uf_cap - 1);
    uf_table[idx].parent = ra;
}

int main(void) {
    const uint32_t W = 64;
    const uint32_t H = 64;
    const uint32_t img_stride = ALIGN8(W);
    const uint32_t lbl_stride = ALIGN8(W * sizeof(uint32_t));

    uint8_t *img = calloc(W * H, sizeof(uint8_t));
    uint8_t *img_padded = calloc((size_t)H * img_stride, sizeof(uint8_t));
    uint32_t *labels = calloc(W * H, sizeof(uint32_t));
    uint32_t *lbl_buf = calloc((size_t)H * (lbl_stride / sizeof(uint32_t)), sizeof(uint32_t));
    uf_table = calloc(uf_cap, sizeof(uf_entry_t));

    for (uint32_t y = 10; y < 50; y++) {
        img[y * W + 20] = 1;
        img[y * W + 40] = 1;
    }
    for (uint32_t x = 20; x <= 40; x++) {
        img[49 * W + x] = 1;
    }
    for (uint32_t y = 0; y < H; y++) {
        memcpy(img_padded + (size_t)y * img_stride, img + (size_t)y * W, W);
    }

    struct dpu_set_t set, dpu;
    uint32_t nr_dpus = 0;
    DPU_ASSERT(dpu_alloc(4, NULL, &set));
    DPU_ASSERT(dpu_load(set, DPU_BINARY, NULL));
    DPU_ASSERT(dpu_get_nr_dpus(set, &nr_dpus));

    uint32_t base_h = H / nr_dpus;
    uint32_t rem_h  = H % nr_dpus;

    uint32_t *dpu_h = calloc(nr_dpus, sizeof(uint32_t));
    uint32_t *dpu_y0 = calloc(nr_dpus, sizeof(uint32_t));

    uint32_t cur_y = 0;
    uint32_t idx = 0;
    DPU_FOREACH(set, dpu) {
        uint32_t h = base_h + (idx < rem_h ? 1u : 0u);
        dpu_h[idx] = h;
        dpu_y0[idx] = cur_y;

        struct dpu_args args = {
            .width = W,
            .height = h,
            .dpu_id = idx,
            .num_labels = 0,
            .equiv_count = 0,
            ._pad = 0
        };
        DPU_ASSERT(dpu_copy_to(dpu, "mram_buf", MRAM_ARGS_OFFSET, &args, ALIGN8(sizeof(args))));
        DPU_ASSERT(dpu_copy_to(dpu, "mram_buf", MRAM_IMG_OFFSET,
                               img_padded + (size_t)cur_y * img_stride,
                               (size_t)h * img_stride));

        cur_y += h;
        idx++;
    }

    DPU_ASSERT(dpu_launch(set, DPU_SYNCHRONOUS));

    cur_y = 0;
    idx = 0;
    DPU_FOREACH(set, dpu) {
        uint32_t h = dpu_h[idx];
        uint32_t elems_per_row = lbl_stride / sizeof(uint32_t);
        DPU_ASSERT(dpu_copy_from(dpu, "mram_buf", MRAM_LBL_OFFSET,
                                 lbl_buf, (size_t)h * lbl_stride));
        for (uint32_t y = 0; y < h; y++) {
            memcpy(labels + (size_t)(cur_y + y) * W,
                   lbl_buf + (size_t)y * elems_per_row,
                   W * sizeof(uint32_t));
        }
        cur_y += h;
        idx++;
    }

    for (uint32_t d = 0; d + 1 < nr_dpus; d++) {
        uint32_t y_bot = dpu_y0[d] + dpu_h[d] - 1;
        uint32_t y_top = y_bot + 1;
        for (uint32_t x = 0; x < W; x++) {
            uint32_t l_bot = labels[y_bot * W + x];
            uint32_t l_top = labels[y_top * W + x];
            if (l_bot != 0 && l_top != 0) {
                uf_union_host(l_bot, l_top);
            }
        }
    }

    for (size_t i = 0; i < (size_t)W * H; i++) {
        if (labels[i] != 0) {
            labels[i] = uf_find_host(labels[i]);
        }
    }

    printf("Done. nr_dpus=%u, root(10,20)=%u, root(49,40)=%u\n",
           nr_dpus, labels[10 * W + 20], labels[49 * W + 40]);

    free(dpu_h);
    free(dpu_y0);
    free(uf_table);
    free(lbl_buf);
    free(labels);
    free(img_padded);
    free(img);
    DPU_ASSERT(dpu_free(set));
    return 0;
}
