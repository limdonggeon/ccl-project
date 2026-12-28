"""UPMEM Python SDK 연동 지점. CPU 전용 실행에는 SDK가 필요 없다."""

def run_dpu(image, connectivity, nr_dpus, nr_tasklets):
    """최종 2차원 레이블 배열을 반환하도록 구현한다."""
    # TODO: DPU 할당, build/dpu 로드, tasklet 수 확인
    # TODO: 행 단위 분할, 인자와 영상 전송, 실행, 결과 회수
    # TODO: 전역 레이블 ID 할당 및 분할 경계 병합
    raise NotImplementedError("UPMEM host and kernel are not implemented yet")
