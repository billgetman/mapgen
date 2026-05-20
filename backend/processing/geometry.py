from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable


Point = tuple[float, float]
Path = list[Point]


@dataclass(frozen=True)
class Viewport:
    width: int
    height: int
    margin: float

    @property
    def min_x(self) -> float:
        return self.margin

    @property
    def max_x(self) -> float:
        return self.width - self.margin

    @property
    def min_y(self) -> float:
        return self.margin

    @property
    def max_y(self) -> float:
        return self.height - self.margin


def normalize_bbox(bbox: list[float]) -> tuple[float, float, float, float]:
    south, north, west, east = bbox
    return min(south, north), max(south, north), min(west, east), max(west, east)


def project_lonlat_path(path: Iterable[Point], bbox: list[float], viewport: Viewport) -> Path:
    south, north, west, east = normalize_bbox(bbox)
    lon_span = max(1e-9, east - west)
    lat_span = max(1e-9, north - south)
    projected: Path = []
    for lon, lat in path:
        x = viewport.min_x + ((lon - west) / lon_span) * (viewport.max_x - viewport.min_x)
        y = viewport.max_y - ((lat - south) / lat_span) * (viewport.max_y - viewport.min_y)
        projected.append((clamp(x, viewport.min_x, viewport.max_x), clamp(y, viewport.min_y, viewport.max_y)))
    return projected


def project_lonlat_paths(path: Iterable[Point], bbox: list[float], viewport: Viewport) -> list[Path]:
    points = list(path)
    if len(points) < 2:
        return []

    south, north, west, east = normalize_bbox(bbox)
    projected_paths: list[Path] = []
    current: Path = []
    previous_projected: Point | None = None

    for start, end in zip(points, points[1:]):
        clipped = clip_segment_to_bbox(start, end, south, north, west, east)
        if clipped is None:
            if len(current) >= 2:
                projected_paths.append(current)
            current = []
            previous_projected = None
            continue

        clipped_start, clipped_end = clipped
        start_projected = project_lonlat_point(clipped_start, south, north, west, east, viewport)
        end_projected = project_lonlat_point(clipped_end, south, north, west, east, viewport)

        if previous_projected is None or math.dist(previous_projected, start_projected) > 0.25 or not point_in_bbox(start, south, north, west, east):
            if len(current) >= 2:
                projected_paths.append(current)
            current = [start_projected]
        current.append(end_projected)
        previous_projected = end_projected

    if len(current) >= 2:
        projected_paths.append(current)
    return projected_paths


def project_lonlat_point(point: Point, south: float, north: float, west: float, east: float, viewport: Viewport) -> Point:
    lon, lat = point
    lon_span = max(1e-9, east - west)
    lat_span = max(1e-9, north - south)
    x = viewport.min_x + ((lon - west) / lon_span) * (viewport.max_x - viewport.min_x)
    y = viewport.max_y - ((lat - south) / lat_span) * (viewport.max_y - viewport.min_y)
    return (clamp(x, viewport.min_x, viewport.max_x), clamp(y, viewport.min_y, viewport.max_y))


def point_in_bbox(point: Point, south: float, north: float, west: float, east: float) -> bool:
    lon, lat = point
    return west <= lon <= east and south <= lat <= north


def clip_segment_to_bbox(
    start: Point,
    end: Point,
    south: float,
    north: float,
    west: float,
    east: float,
) -> tuple[Point, Point] | None:
    x0, y0 = start
    x1, y1 = end
    dx = x1 - x0
    dy = y1 - y0
    t0 = 0.0
    t1 = 1.0

    for edge_delta, edge_offset in [
        (-dx, x0 - west),
        (dx, east - x0),
        (-dy, y0 - south),
        (dy, north - y0),
    ]:
        if abs(edge_delta) < 1e-12:
            if edge_offset < 0:
                return None
            continue
        t = edge_offset / edge_delta
        if edge_delta < 0:
            if t > t1:
                return None
            t0 = max(t0, t)
        else:
            if t < t0:
                return None
            t1 = min(t1, t)

    return (
        (x0 + t0 * dx, y0 + t0 * dy),
        (x0 + t1 * dx, y0 + t1 * dy),
    )


def cleanup_paths(
    paths: Iterable[Path],
    *,
    simplification: float,
    smoothing: float = 0.0,
    min_length: float,
    path_limit: int,
) -> list[Path]:
    epsilon = max(0.05, simplification * 4.0)
    cleaned: list[Path] = []
    for path in paths:
        deduped = dedupe_consecutive(path)
        simplified = rdp(deduped, epsilon) if len(deduped) > 3 else deduped
        smoothed = smooth_path(simplified, smoothing)
        if len(smoothed) >= 2 and path_length(smoothed) >= min_length:
            cleaned.append(smoothed)
        if len(cleaned) >= path_limit:
            break
    cleaned.sort(key=path_length, reverse=True)
    return cleaned[:path_limit]


def dedupe_consecutive(path: Path) -> Path:
    if not path:
        return []
    result = [path[0]]
    for point in path[1:]:
        if math.dist(result[-1], point) >= 0.2:
            result.append(point)
    return result


def path_length(path: Path) -> float:
    return sum(math.dist(start, end) for start, end in zip(path, path[1:]))


def smooth_path(path: Path, smoothing: float) -> Path:
    strength = clamp(smoothing, 0.0, 1.0)
    if len(path) < 3 or strength <= 0:
        return path[:]

    weight = 0.08 + strength * 0.22
    iterations = 2 if strength >= 0.72 else 1
    smoothed = path[:]
    for _ in range(iterations):
        smoothed = chaikin(smoothed, weight)
    return dedupe_consecutive(smoothed)


def chaikin(path: Path, weight: float) -> Path:
    if len(path) < 3:
        return path[:]

    closed = math.dist(path[0], path[-1]) < 2.0
    points = path[:-1] if closed else path
    if len(points) < 3:
        return path[:]

    result: Path = [] if closed else [points[0]]
    for index, start in enumerate(points):
        if not closed and index == len(points) - 1:
            break
        end = points[(index + 1) % len(points)]
        result.append(interpolate(start, end, weight))
        result.append(interpolate(start, end, 1.0 - weight))
    if closed:
        result.append(result[0])
    else:
        result.append(points[-1])
    return result


def interpolate(start: Point, end: Point, t: float) -> Point:
    return (
        start[0] + (end[0] - start[0]) * t,
        start[1] + (end[1] - start[1]) * t,
    )


def rdp(path: Path, epsilon: float) -> Path:
    if len(path) < 3:
        return path[:]
    first = path[0]
    last = path[-1]
    index = 0
    max_distance = -1.0
    for i, point in enumerate(path[1:-1], start=1):
        distance = perpendicular_distance(point, first, last)
        if distance > max_distance:
            index = i
            max_distance = distance
    if max_distance > epsilon:
        left = rdp(path[: index + 1], epsilon)
        right = rdp(path[index:], epsilon)
        return left[:-1] + right
    return [first, last]


def perpendicular_distance(point: Point, start: Point, end: Point) -> float:
    if start == end:
        return math.dist(point, start)
    numerator = abs(
        (end[1] - start[1]) * point[0]
        - (end[0] - start[0]) * point[1]
        + end[0] * start[1]
        - end[1] * start[0]
    )
    denominator = math.dist(start, end)
    return numerator / denominator


def clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


def complexity_label(path_count: int, point_count: int, tiny_segment_count: int) -> str:
    score = path_count * 5 + point_count * 0.25 + tiny_segment_count * 0.5
    if score < 550:
        return "Low"
    if score < 1500:
        return "Medium"
    if score < 3200:
        return "High"
    return "Extreme"
