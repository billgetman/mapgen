from __future__ import annotations


STYLE_PRESETS: dict[str, dict] = {
    "pen_plotter": {
        "background": "none",
        "stroke": "#171717",
        "minor_contour": 0.65,
        "index_contour": 1.2,
        "road_major": 1.1,
        "road_minor": 0.55,
        "water": 0.9,
        "frame": 1.4,
        "fills": False,
    },
    "clean": {
        "background": "#ffffff",
        "stroke": "#1c2321",
        "minor_contour": 0.55,
        "index_contour": 0.95,
        "road_major": 1.4,
        "road_minor": 0.75,
        "water": 1.1,
        "frame": 1.1,
        "fills": True,
    },
    "vintage_topo": {
        "background": "#fffdf8",
        "stroke": "#26221d",
        "minor_contour": 0.55,
        "index_contour": 1.35,
        "road_major": 1.1,
        "road_minor": 0.55,
        "water": 1.2,
        "frame": 2.0,
        "fills": False,
    },
    "minimal": {
        "background": "none",
        "stroke": "#111111",
        "minor_contour": 0.5,
        "index_contour": 0.9,
        "road_major": 1.0,
        "road_minor": 0.0,
        "water": 0.9,
        "frame": 1.0,
        "fills": False,
    },
    "dense": {
        "background": "#ffffff",
        "stroke": "#111111",
        "minor_contour": 0.45,
        "index_contour": 0.95,
        "road_major": 1.0,
        "road_minor": 0.45,
        "water": 0.9,
        "frame": 1.1,
        "fills": True,
    },
    "laser_engraving": {
        "background": "none",
        "stroke": "#000000",
        "minor_contour": 0.35,
        "index_contour": 0.7,
        "road_major": 0.7,
        "road_minor": 0.35,
        "water": 0.5,
        "frame": 0.5,
        "fills": False,
    },
}


DETAIL_FACTORS = {
    "low": {"paths": 0.45, "points": 0.45, "warning": None},
    "medium": {"paths": 0.7, "points": 0.7, "warning": None},
    "high": {"paths": 1.0, "points": 1.0, "warning": "High detail may be slow in plotter and cutter software."},
    "ultra": {"paths": 1.45, "points": 1.25, "warning": "Ultra detail may be slow in Silhouette Studio or browser preview."},
}
