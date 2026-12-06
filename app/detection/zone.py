from collections.abc import Iterable
from math import fsum, isfinite
from numbers import Real

import cv2
import numpy as np
from numpy.typing import NDArray

Point = tuple[float, float]
DEFAULT_ZONE = ((0.20, 0.30), (0.80, 0.30), (0.90, 0.90), (0.10, 0.90))


def _cross(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point, b: Point, point: Point) -> bool:
    return all(min(a[i], b[i]) <= point[i] <= max(a[i], b[i]) for i in (0, 1))


def _intersects(a: Point, b: Point, c: Point, d: Point) -> bool:
    abc, abd, cda, cdb = _cross(a, b, c), _cross(a, b, d), _cross(c, d, a), _cross(c, d, b)
    if abc * abd < 0 and cda * cdb < 0:
        return True
    return (
        (abc == 0 and _on_segment(a, b, c))
        or (abd == 0 and _on_segment(a, b, d))
        or (cda == 0 and _on_segment(c, d, a))
        or (cdb == 0 and _on_segment(c, d, b))
    )


class Zone:
    def __init__(self, points: Iterable[Point] = DEFAULT_ZONE) -> None:
        vertices = []
        for x, y in points:
            if not all(
                isinstance(coord, Real) and not isinstance(coord, bool)
                and isfinite(coord) and 0 <= coord <= 1
                for coord in (x, y)
            ):
                raise ValueError("Zone coordinates must be finite numbers between 0 and 1")
            vertices.append((float(x), float(y)))
        if len(vertices) > 1 and vertices[0] == vertices[-1]:
            vertices.pop()
        if len(vertices) < 3 or len(set(vertices)) != len(vertices):
            raise ValueError("Zone must have at least three distinct, non-repeated vertices")

        edges = list(zip(vertices, vertices[1:] + vertices[:1], strict=True))
        for i, (a, b) in enumerate(edges):
            _, c = edges[(i + 1) % len(edges)]
            if _cross(a, b, c) == 0:
                adjacent_dot_product = (a[0] - b[0]) * (c[0] - b[0]) + (a[1] - b[1]) * (c[1] - b[1])
                if adjacent_dot_product > 0:
                    raise ValueError("Zone has overlapping adjacent edges")
            for c, d in edges[i + 2 : -1 if i == 0 else None]:
                if _intersects(a, b, c, d):
                    raise ValueError("Zone polygon must not intersect itself")
        if fsum(a[0] * b[1] - b[0] * a[1] for a, b in edges) == 0:
            raise ValueError("Zone polygon must have nonzero area")
        self.points = tuple(vertices)

    def contour(self, width: int, height: int) -> NDArray[np.float32]:
        if width < 1 or height < 1:
            raise ValueError("Frame dimensions must be positive")
        return np.asarray([(x * width, y * height) for x, y in self.points], dtype=np.float32)

    def contains(self, point: Point, width: int, height: int) -> bool:
        return cv2.pointPolygonTest(self.contour(width, height), point, False) >= 0
