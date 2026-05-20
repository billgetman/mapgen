from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


MapType = Literal["topo", "water", "streets", "hybrid"]
Orientation = Literal["portrait", "landscape", "square"]
Units = Literal["in", "mm"]


class SizeSpec(BaseModel):
    preset: str = "8x10"
    width: float = 8
    height: float = 10
    units: Units = "in"


class MapSettings(BaseModel):
    margin: float = 0.25
    contour_interval: int = 20
    index_every: int = 5
    simplification: float = 0.55
    smoothing: float = 0.35
    min_path_length: float = 0.15
    detail: Literal["low", "medium", "high", "ultra"] = "medium"
    road_detail: Literal["none", "major", "town", "dense", "all"] = "none"
    include_trails: bool = False
    include_railroads: bool = False
    include_coastline: bool = True
    include_lakes: bool = True
    include_rivers: bool = True
    include_ponds: bool = False
    water_outline_only: bool = True
    include_frame: bool = True
    transparent_background: bool = True
    include_attribution: bool = True
    visible_attribution: bool = True
    include_title: bool = False
    title: str | None = None
    include_coordinates: bool = False


class LocationInput(BaseModel):
    query: str | None = None
    display_name: str | None = None
    lat: float | None = None
    lon: float | None = None
    bounding_box: list[float] | None = None


class MapRequest(BaseModel):
    location: LocationInput = Field(default_factory=LocationInput)
    bbox: list[float] | None = None
    map_type: MapType = "topo"
    size: SizeSpec = Field(default_factory=SizeSpec)
    orientation: Orientation = "portrait"
    settings: MapSettings = Field(default_factory=MapSettings)
    style: Literal[
        "pen_plotter",
        "clean",
        "vintage_topo",
        "minimal",
        "dense",
        "laser_engraving",
    ] = "pen_plotter"


class GeocodeRequest(BaseModel):
    query: str


class GeocodeResult(BaseModel):
    display_name: str
    lat: float
    lon: float
    bounding_box: list[float]
    source: str
    warnings: list[str] = Field(default_factory=list)


class PreviewResponse(BaseModel):
    preview_svg: str
    stats: dict[str, Any]
