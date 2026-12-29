"""Independent 4-connected reference and partition comparison."""
from collections import deque


def reference(w, h, pixels):
    labels = [0] * (w * h)
    count = 0
    for i, foreground in enumerate(pixels):
        if not foreground or labels[i]:
            continue
        count += 1
        queue = deque([i])
        labels[i] = count
        while queue:
            y, x = divmod(queue.popleft(), w)
            for r, c in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
                if 0 <= r < h and 0 <= c < w:
                    j = r * w + c
                    if pixels[j] and not labels[j]:
                        labels[j] = count
                        queue.append(j)
    return count, labels


def verify(w, h, expected, result):
    count, target = expected
    rw, rh, reported, actual = result
    if (rw, rh) != (w, h) or len(actual) != w * h:
        raise AssertionError(f"wrong shape {rw}x{rh}, length={len(actual)}")
    forward, reverse = {}, {}
    for i, (a, b) in enumerate(zip(target, actual)):
        if b < 0 or (a == 0) != (b == 0):
            reason = "foreground/background mismatch"
        elif forward.setdefault(a, b) != b:
            reason = "split"
        elif reverse.setdefault(b, a) != a:
            reason = "merge"
        else:
            continue
        raise AssertionError(f"{reason} x={i%w} y={i//w} ref={a} got={b}")
    if count != reported:
        raise AssertionError(f"count {reported} != {count}")
