def get_presets() -> dict:
    return {
        "sizes": [
            {"id": "5x7", "label": "5x7", "width": 5, "height": 7, "units": "in"},
            {"id": "8x10", "label": "8x10", "width": 8, "height": 10, "units": "in"},
            {"id": "11x14", "label": "11x14", "width": 11, "height": 14, "units": "in"},
            {"id": "12x12", "label": "12x12", "width": 12, "height": 12, "units": "in"},
            {"id": "letter", "label": "Letter", "width": 8.5, "height": 11, "units": "in"},
            {"id": "a4", "label": "A4", "width": 210, "height": 297, "units": "mm"},
            {"id": "custom", "label": "Custom", "width": 8, "height": 10, "units": "in"},
        ],
        "styles": [
            {"id": "pen_plotter", "label": "Pen plotter"},
            {"id": "clean", "label": "Clean"},
            {"id": "vintage_topo", "label": "Vintage topo"},
            {"id": "minimal", "label": "Minimal"},
            {"id": "dense", "label": "Dense"},
            {"id": "laser_engraving", "label": "Laser engraving"},
        ],
        "map_types": [
            {"id": "topo", "label": "Topo"},
            {"id": "water", "label": "Water"},
            {"id": "streets", "label": "Streets"},
            {"id": "hybrid", "label": "Hybrid"},
        ],
        "contour_intervals": [10, 20, 40, 80, 100],
        "road_presets": [
            {"id": "none", "label": "No roads"},
            {"id": "major", "label": "Major roads only"},
            {"id": "town", "label": "Major + residential"},
            {"id": "dense", "label": "All roads"},
            {"id": "all", "label": "All roads + service"},
        ],
        "detail_levels": [
            {"id": "low", "label": "Low"},
            {"id": "medium", "label": "Medium"},
            {"id": "high", "label": "High"},
            {"id": "ultra", "label": "Ultra"},
        ],
    }
