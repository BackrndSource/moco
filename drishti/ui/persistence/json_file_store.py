"""Small helper for loading and atomically saving JSON files."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any


class JsonFileStore:
    """Read JSON data and replace files atomically after successful writes."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> Any:
        with self.path.open("r", encoding="utf-8") as json_file:
            return json.load(json_file)

    def save(self, payload: Any):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f"{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as json_file:
                temp_path = Path(json_file.name)
                json.dump(payload, json_file, ensure_ascii=False, indent=2)
                json_file.write("\n")
            os.replace(temp_path, self.path)
        except Exception:
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise
