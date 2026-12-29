DPU_CC ?= dpu-upmem-dpurte-clang
NR_TASKLETS ?= 1
DPU_BINARY ?= build/dpu

.PHONY: smoke benchmark dpu clean
smoke:
	./run.sh smoke

benchmark:
	./run.sh benchmark

dpu:
	mkdir -p "$$(dirname "$(DPU_BINARY)")"
	$(DPU_CC) -O2 -Wall -Wextra -DNR_TASKLETS=$(NR_TASKLETS) -Icommon dpu/dpu.c -o "$(DPU_BINARY)"

clean:
	rm -f build/dpu
