"""The recipe format."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class Nutrition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kcal: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    saturated_fat_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    sugar_g: float | None = Field(default=None, ge=0)
    fibre_g: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    salt_g: float | None = Field(default=None, ge=0)

    @field_serializer("*")
    def _whole_number_as_integer(self, value: float | None) -> int | float | None:
        # Write 659, not 659.0.
        if value is not None and value == int(value):
            return int(value)
        return value


class RecipeFields(BaseModel):
    """The fields that Claude reads from the PDF."""

    model_config = ConfigDict(extra="forbid")

    # The limits stop a harmful PDF from filling the result with other content.
    name: str = Field(min_length=1, max_length=300)
    tags: list[Annotated[str, Field(max_length=60)]] = Field(default_factory=list, max_length=30)
    category: str | None = Field(default=None, max_length=100)
    serves: int | None = Field(default=None, ge=0)
    prep_minutes: int | None = Field(default=None, ge=0)
    cook_minutes: int | None = Field(default=None, ge=0)
    total_minutes: int | None = Field(default=None, ge=0)
    ingredients: str = Field(max_length=20_000)
    recipe: str = Field(max_length=50_000)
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


# Claude sets this flag if the document tries to give instructions to Claude.
# The program shows a warning and does not save the flag.
INSTRUCTIONS_FLAG = "document_has_instructions"

_NUMBER_OR_NULL = {"type": ["number", "null"]}
_INTEGER_OR_NULL = {"type": ["integer", "null"]}

# JSON Schema that Claude must follow. Each field is required, so Claude
# must write null when the PDF does not give a value.
FIELDS_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": [*RecipeFields.model_fields, INSTRUCTIONS_FLAG],
    "properties": {
        INSTRUCTIONS_FLAG: {"type": "boolean"},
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


# The largest number of recipes that the program reads from one PDF.
MAX_RECIPES = 40

# JSON Schema for a PDF with more than one recipe: a list of the same fields.
ALL_JSON_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "required": ["recipes", INSTRUCTIONS_FLAG],
    "properties": {
        INSTRUCTIONS_FLAG: {"type": "boolean"},
        "recipes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": list(RecipeFields.model_fields),
                "properties": {
                    name: value
                    for name, value in FIELDS_JSON_SCHEMA["properties"].items()
                    if name != INSTRUCTIONS_FLAG
                },
            },
        },
    },
}
