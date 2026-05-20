from backend.processing.geometry import cleanup_paths, path_length, project_lonlat_path, project_lonlat_paths, rdp, smooth_path, Viewport


def test_rdp_reduces_points_but_preserves_ends():
    path = [(0, 0), (1, 0.1), (2, -0.1), (3, 0), (4, 0)]
    simplified = rdp(path, epsilon=0.25)
    assert simplified[0] == path[0]
    assert simplified[-1] == path[-1]
    assert len(simplified) < len(path)


def test_projection_maps_bbox_to_viewport():
    viewport = Viewport(width=100, height=200, margin=10)
    path = project_lonlat_path([(-72, 42), (-71, 43)], [42, 43, -72, -71], viewport)
    assert path[0] == (10, 190)
    assert path[1] == (90, 10)


def test_projection_clips_segments_at_bbox_edges():
    viewport = Viewport(width=100, height=100, margin=10)

    paths = project_lonlat_paths([(-72.5, 42.5), (-71.5, 42.5)], [42, 43, -72, -71], viewport)

    assert paths == [[(10, 50), (50, 50)]]


def test_projection_splits_segments_that_leave_and_reenter_bbox():
    viewport = Viewport(width=100, height=100, margin=10)
    raw_path = [(-71.9, 42.9), (-72.4, 43.4), (-71.1, 42.1)]

    paths = project_lonlat_paths(raw_path, [42, 43, -72, -71], viewport)

    assert len(paths) == 2
    assert rounded_path(paths[0]) == [(18, 18), (10, 10)]
    assert rounded_path(paths[1]) == [(10, 10), (82, 82)]


def test_cleanup_filters_short_paths():
    paths = [[(0, 0), (1, 0)], [(0, 0), (20, 0), (40, 0)]]
    cleaned = cleanup_paths(paths, simplification=0.5, min_length=10, path_limit=10)
    assert len(cleaned) == 1
    assert path_length(cleaned[0]) >= 10


def test_smooth_path_preserves_open_endpoints_and_adds_points():
    path = [(0, 0), (10, 10), (20, 0), (30, 10)]
    smoothed = smooth_path(path, smoothing=0.8)

    assert smoothed[0] == path[0]
    assert smoothed[-1] == path[-1]
    assert len(smoothed) > len(path)


def test_smooth_path_keeps_closed_paths_closed():
    path = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    smoothed = smooth_path(path, smoothing=1)

    assert smoothed[0] == smoothed[-1]
    assert len(smoothed) > len(path)


def test_cleanup_applies_smoothing_when_requested():
    path = [(0, 0), (10, 10), (20, 0), (30, 10)]
    unsmoothed = cleanup_paths([path], simplification=0, smoothing=0, min_length=1, path_limit=10)
    smoothed = cleanup_paths([path], simplification=0, smoothing=0.8, min_length=1, path_limit=10)

    assert smoothed[0][0] == unsmoothed[0][0]
    assert smoothed[0][-1] == unsmoothed[0][-1]
    assert len(smoothed[0]) > len(unsmoothed[0])


def rounded_path(path):
    return [(round(x), round(y)) for x, y in path]
