#ifndef CCL_COMMON_H
#define CCL_COMMON_H
#include <stdint.h>

// Python host에서 struct.pack("<III", ...)로 전달할 인자
typedef struct {
    uint32_t width;
    uint32_t rows;
    uint32_t connectivity;
} ccl_args_t;

enum { CCL_NOT_IMPLEMENTED = 1, CCL_OK = 0 };
#endif
