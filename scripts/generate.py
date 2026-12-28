from random import Random


def generate(size, density, seed):
    """같은 조건과 시드에서 동일한 이진 영상을 생성한다."""
    if size <= 0 or not 0 <= density <= 1:
        raise ValueError("invalid size or density")
    rng = Random(seed)
    return [[int(rng.random() < density) for _ in range(size)]
            for _ in range(size)]
