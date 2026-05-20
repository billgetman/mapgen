from __future__ import annotations

import math
import random
from collections import defaultdict

import numpy as np

from backend.processing.geometry import Path


EDGE_CORNERS = {
    0: (0, 1),
    1: (1, 2),
    2: (2, 3),
    3: (3, 0),
}

CASE_EDGES = {
    0: [],
    1: [(3, 0)],
    2: [(0, 1)],
    3: [(3, 1)],
    4: [(1, 2)],
    5: [(3, 2), (0, 1)],
    6: [(0, 2)],
    7: [(3, 2)],
    8: [(2, 3)],
    9: [(0, 2)],
    10: [(0, 3), (1, 2)],
    11: [(1, 2)],
    12: [(1, 3)],
    13: [(0, 1)],
    14: [(3, 0)],
    15: [],
}


def synthetic_dem(width: int, height: int, seed: int) -> np.ndarray:
    rng = random.Random(seed)
    y, x = np.mgrid[0:height, 0:width]
    x = x / max(1, width - 1)
    y = y / max(1, height - 1)
    grid = np.zeros((height, width), dtype=float)
    for _ in range(6):
        cx = rng.random()
        cy = rng.random()
        sx = rng.uniform(0.12, 0.34)
        sy = rng.uniform(0.10, 0.30)
        height_ft = rng.uniform(120, 520)
        grid += height_ft * np.exp(-(((x - cx) ** 2) / (2 * sx**2) + ((y - cy) ** 2) / (2 * sy**2)))
    grid += 60 * np.sin(x * math.tau * 1.7 + rng.random() * math.tau)
    grid += 45 * np.cos(y * math.tau * 1.3 + rng.random() * math.tau)
    grid -= grid.min()
    return grid


def contour_grid(grid: np.ndarray, interval: int, index_every: int, width: int, height: int) -> tuple[list[Path], list[Path]]:
    if grid.size == 0:
        return [], []
    low = math.floor(float(grid.min()) / interval) * interval
    high = math.ceil(float(grid.max()) / interval) * interval
    if high <= low:
        return [], []
    minor: list[Path] = []
    index: list[Path] = []
    for level_i, level in enumerate(np.arange(low + interval, high, interval)):
        paths = marching_squares(grid, float(level), width, height)
        if level_i % max(1, index_every) == 0:
            index.extend(paths)
        else:
            minor.extend(paths)
    return minor, index


def marching_squares(grid: np.ndarray, level: float, width: int, height: int) -> list[Path]:
    rows, cols = grid.shape
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for row in range(rows - 1):
        for col in range(cols - 1):
            values = [
                grid[row, col],
                grid[row, col + 1],
                grid[row + 1, col + 1],
                grid[row + 1, col],
            ]
            case = 0
            for i, value in enumerate(values):
                if value >= level:
                    case |= 1 << i
            for edge_a, edge_b in CASE_EDGES[case]:
                point_a = interpolate_edge(row, col, edge_a, values, level, width, height, rows, cols)
                point_b = interpolate_edge(row, col, edge_b, values, level, width, height, rows, cols)
                if point_a != point_b:
                    segments.append((point_a, point_b))
    return stitch_segments(segments)


def interpolate_edge(
    row: int,
    col: int,
    edge: int,
    values: list[float],
    level: float,
    width: int,
    height: int,
    rows: int,
    cols: int,
) -> tuple[float, float]:
    corners = [
        (col, row),
        (col + 1, row),
        (col + 1, row + 1),
        (col, row + 1),
    ]
    start_i, end_i = EDGE_CORNERS[edge]
    start = corners[start_i]
    end = corners[end_i]
    start_value = values[start_i]
    end_value = values[end_i]
    denom = end_value - start_value
    t = 0.5 if abs(denom) < 1e-9 else (level - start_value) / denom
    x_grid = start[0] + (end[0] - start[0]) * t
    y_grid = start[1] + (end[1] - start[1]) * t
    x = (x_grid / max(1, cols - 1)) * width
    y = (y_grid / max(1, rows - 1)) * height
    return (x, y)


def stitch_segments(segments: list[tuple[tuple[float, float], tuple[float, float]]]) -> list[Path]:
    graph: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    points: dict[tuple[int, int], tuple[float, float]] = {}
    for start, end in segments:
        start_key = point_key(start)
        end_key = point_key(end)
        graph[start_key].append(end_key)
        graph[end_key].append(start_key)
        points[start_key] = start
        points[end_key] = end

    paths: list[Path] = []
    used_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    starts = sorted(graph, key=lambda key: len(graph[key]))
    for start_key in starts:
        for next_key in graph[start_key]:
            edge = ordered_edge(start_key, next_key)
            if edge in used_edges:
                continue
            path_keys = [start_key, next_key]
            used_edges.add(edge)
            prev_key = start_key
            current_key = next_key
            while True:
                candidates = [key for key in graph[current_key] if key != prev_key and ordered_edge(current_key, key) not in used_edges]
                if not candidates:
                    break
                next_candidate = candidates[0]
                used_edges.add(ordered_edge(current_key, next_candidate))
                path_keys.append(next_candidate)
                prev_key, current_key = current_key, next_candidate
                if current_key == start_key:
                    break
            if len(path_keys) > 1:
                paths.append([points[key] for key in path_keys])
    return paths


def point_key(point: tuple[float, float]) -> tuple[int, int]:
    return (round(point[0] * 10), round(point[1] * 10))


def ordered_edge(start: tuple[int, int], end: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int]]:
    return (start, end) if start <= end else (end, start)
