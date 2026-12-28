"""정확성 비교용 flood fill. 입력과 출력 모두 행 우선 2차원 리스트."""

def label(image, connectivity=8):
    if connectivity not in (4, 8):
        raise ValueError("connectivity must be 4 or 8")
    height = len(image)
    width = len(image[0]) if height else 0
    if any(len(row) != width for row in image):
        raise ValueError("non-rectangular image")
    offsets = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if connectivity == 8:
        offsets += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    labels = [[0] * width for _ in image]
    count = 0
    for y in range(height):
        for x in range(width):
            if not image[y][x] or labels[y][x]:
                continue
            count += 1
            labels[y][x] = count
            stack = [(y, x)]
            while stack:
                i, j = stack.pop()
                for dy, dx in offsets:
                    r, c = i + dy, j + dx
                    if 0 <= r < height and 0 <= c < width:
                        if image[r][c] and not labels[r][c]:
                            labels[r][c] = count
                            stack.append((r, c))
    return labels, count
