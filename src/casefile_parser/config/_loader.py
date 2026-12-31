"""Reads the JSON files that sit next to this module."""
import json
from pathlib import Path
from typing import Any, Dict

CONFIG_DIR = Path(__file__).parent


def load_json(filename: str) -> Dict[str, Any]:
    """Load CONFIG_DIR / filename."""
    with open(CONFIG_DIR / filename, encoding="utf-8") as f:
        return json.load(f)
