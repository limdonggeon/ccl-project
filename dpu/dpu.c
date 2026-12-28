#include <defs.h>
#include "common.h"

__host ccl_args_t args;
__host uint32_t status = CCL_NOT_IMPLEMENTED;

int main(void) {
    // TODO: MRAM에서 행 단위로 데이터를 읽고 로컬 CCL 수행
    // TODO: tasklet 경계 병합 후 레이블을 MRAM에 기록
    // TODO: 모든 tasklet 작업이 끝나면 status를 CCL_OK로 변경
    return 0;
}
