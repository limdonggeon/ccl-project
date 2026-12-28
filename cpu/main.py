from .ccl import label


def main():
    image = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    for connectivity in (4, 8):
        labels, count = label(image, connectivity)
        print(f"{connectivity}-connected: {count} components")
        for row in labels:
            print(*row)


if __name__ == "__main__":
    main()
