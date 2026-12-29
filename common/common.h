#ifndef CCL_COMMON_H
#define CCL_COMMON_H

#include <stdint.h>

#define MAX_WIDTH        256u
#define MAX_STRIP_ROWS   256u
#define MAX_LABELS       (MAX_WIDTH * MAX_STRIP_ROWS / 2u + 16u)
#define MAX_EQUIV_PAIRS  4096u

#define ALIGN8(x)        (((x) + 7u) & ~7u)

struct dpu_args {
    uint32_t width;
    uint32_t height;
    uint32_t dpu_id;
    uint32_t num_labels;
    uint32_t equiv_count;
    uint32_t _pad;
};

struct equiv_pair {
    uint32_t a;
    uint32_t b;
};

#define MRAM_ARGS_OFFSET    0u
#define MRAM_IMG_OFFSET     64u
#define MRAM_LBL_OFFSET     ALIGN8(MRAM_IMG_OFFSET + (MAX_WIDTH * MAX_STRIP_ROWS * sizeof(uint8_t)))
#define MRAM_EQUIV_OFFSET   ALIGN8(MRAM_LBL_OFFSET + (MAX_WIDTH * MAX_STRIP_ROWS * sizeof(uint32_t)))
#define MRAM_PARENT_OFFSET  ALIGN8(MRAM_EQUIV_OFFSET + (MAX_EQUIV_PAIRS * sizeof(struct equiv_pair)))
#define MRAM_TOTAL_SIZE     ALIGN8(MRAM_PARENT_OFFSET + (MAX_LABELS * sizeof(uint32_t)))

static inline uint32_t make_global_label(uint32_t dpu_id, uint32_t local_label) {
    return (dpu_id << 20) | (local_label & 0x000FFFFFu);
}

#endif