from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class JsonCache:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def key_for(self, prefix: str, value: Any) -> Path:
        payload = json.dumps(value, sort_keys=True, default=str)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
        return self.directory / f"{prefix}-{digest}.json"

    def get(self, prefix: str, value: Any) -> dict[str, Any] | None:
        path = self.key_for(prefix, value)
        if not path.exists():
            return None
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def set(self, prefix: str, value: Any, payload: dict[str, Any]) -> dict[str, Any]:
        path = self.key_for(prefix, value)
        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, indent=2, sort_keys=True)
        return payload
