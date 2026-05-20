from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

GEOCODE_CACHE_DIR = CACHE_DIR / "geocode"
SVG_CACHE_DIR = CACHE_DIR / "svg"

APP_NAME = "MapGen"
APP_VERSION = "0.1.0"
DEFAULT_USER_AGENT = "MapGen local SVG map generator/0.1"


def ensure_directories() -> None:
    for path in [
        DATA_DIR,
        CACHE_DIR,
        GEOCODE_CACHE_DIR,
        CACHE_DIR / "dem",
        CACHE_DIR / "osm",
        CACHE_DIR / "processed",
        SVG_CACHE_DIR,
        OUTPUT_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)
