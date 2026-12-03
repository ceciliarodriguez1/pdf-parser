"""Build the full recipe record and save it."""

import json
import re
from pathlib import Path

from .schema import Recipe, RecipeFields


def next_id(folder: Path) -> int:
    """Return the next free id: the largest id in the folder, plus 1."""
    largest = 0
    for path in folder.glob("*.json"):
        try:
            value = json.loads(path.read_text(encoding="utf-8")).get("id")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(value, int) and not isinstance(value, bool):
            largest = max(largest, value)
    return largest + 1


def build(fields: RecipeFields, source: str, recipe_id: int) -> Recipe:
    return Recipe(source=source, id=recipe_id, active=True, **fields.model_dump())


def to_json(recipe: Recipe) -> str:
    return json.dumps(recipe.model_dump(), indent=2, ensure_ascii=False) + "\n"


def save(recipe: Recipe, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", recipe.name.lower()).strip("-")[:60] or "recipe"
    path = folder / f"{recipe.id:04d}-{slug}.json"
    path.write_text(to_json(recipe), encoding="utf-8")
    return path
