DPU_CC ?= dpu-upmem-dpurte-clang
NR_TASKLETS ?= 1

.PHONY: smoke benchmark dpu clean
smoke:
	./run.sh smoke

benchmark:
	./run.sh benchmark

dpu:
	mkdir -p build
	$(DPU_CC) -O2 -DNR_TASKLETS=$(NR_TASKLETS) -Icommon dpu/dpu.c -o build/dpu

clean:
	rm -f build/dpu
