def equivalent(reference, candidate):
    """배경은 0으로 고정하고 전경 레이블의 일대일 대응을 검사한다."""
    if len(reference) != len(candidate):
        return False
    forward, reverse = {0: 0}, {0: 0}
    for left, right in zip(reference, candidate):
        if len(left) != len(right):
            return False
        for a, b in zip(left, right):
            if b < 0 or forward.setdefault(a, b) != b or reverse.setdefault(b, a) != a:
                return False
    return True
