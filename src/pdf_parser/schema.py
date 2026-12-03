"""The recipe format."""

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class Nutrition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kcal: float | None = None
    fat_g: float | None = None
    saturated_fat_g: float | None = None
    carbs_g: float | None = None
    sugar_g: float | None = None
    fibre_g: float | None = None
    protein_g: float | None = None
    salt_g: float | None = None

    @field_serializer("*")
    def _whole_number_as_integer(self, value: float | None) -> int | float | None:
        # Write 659, not 659.0.
        if value is not None and value == int(value):
            return int(value)
        return value


class RecipeFields(BaseModel):
    """The fields that Claude reads from the PDF."""

    model_config = ConfigDict(extra="forbid")

    name: str
    tags: list[str] = Field(default_factory=list)
    category: str | None = None
    serves: int | None = None
    prep_minutes: int | None = None
    cook_minutes: int | None = None
    total_minutes: int | None = None
    ingredients: str
    recipe: str
    nutrition: Nutrition = Field(default_factory=Nutrition)


class Recipe(BaseModel):
    """The full record that the program saves."""

    model_config = ConfigDict(extra="forbid")

    source: str
    id: int
    name: str
    tags: list[str]
    category: str | None
    serves: int | None
    prep_minutes: int | None
    cook_minutes: int | None
    total_minutes: int | None
    ingredients: str
    recipe: str
    nutrition: Nutrition
    active: bool = True


_NUMBER_OR_NULL = {"type": ["number", "null"]}
_INTEGER_OR_NULL = {"type": ["integer", "null"]}

# JSON Schema that Claude must follow. Each field is required, so Claude
# must write null when the PDF does not give a value.
FIELDS_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": list(RecipeFields.model_fields),
    "properties": {
        "name": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "category": {"type": ["string", "null"]},
        "serves": _INTEGER_OR_NULL,
        "prep_minutes": _INTEGER_OR_NULL,
        "cook_minutes": _INTEGER_OR_NULL,
        "total_minutes": _INTEGER_OR_NULL,
        "ingredients": {"type": "string"},
        "recipe": {"type": "string"},
        "nutrition": {
            "type": "object",
            "additionalProperties": False,
            "required": list(Nutrition.model_fields),
            "properties": {name: _NUMBER_OR_NULL for name in Nutrition.model_fields},
        },
    },
}
