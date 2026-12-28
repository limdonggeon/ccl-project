CC ?= gcc
DPU_CC ?= dpu-upmem-dpurte-clang
CFLAGS := -O2 -Wall -Wextra $(shell dpu-pkg-config --cflags dpu)
LDFLAGS := $(shell dpu-pkg-config --libs dpu)
DPUFLAGS := -O2 -Wall -Wextra

all: host ccl_dpu

host: host.c common.h
	$(CC) $(CFLAGS) -o host host.c $(LDFLAGS)

ccl_dpu: dpu.c common.h
	$(DPU_CC) $(DPUFLAGS) -o ccl_dpu dpu.c

run: all
	./host

clean:
	rm -f host ccl_dpu
