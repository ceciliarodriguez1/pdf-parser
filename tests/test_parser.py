import io
import json

import pytest
from pypdf import PdfWriter

from pdf_parser import cli, extract, fields, loader, store
from pdf_parser.schema import FIELDS_JSON_SCHEMA, Recipe, RecipeFields

EXAMPLE_FIELDS = {
    "name": "30-Minute, One-Pan Creamy Chicken Orzo",
    "tags": ["quick", "chicken"],
    "category": None,
    "serves": 4,
    "prep_minutes": 10,
    "cook_minutes": 20,
    "total_minutes": 30,
    "ingredients": "1.5 lb chicken breasts\n1 tsp smoked paprika",
    "recipe": "1. Sear chicken\n2. Slice chicken breasts into thinner strips.",
    "nutrition": {
        "kcal": 659,
        "fat_g": None,
        "saturated_fat_g": None,
        "carbs_g": None,
        "sugar_g": None,
        "fibre_g": None,
        "protein_g": None,
        "salt_g": None,
    },
}


def blank_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_file_source_is_pdf(tmp_path):
    path = tmp_path / "my recipe.pdf"
    path.write_bytes(blank_pdf())
    assert loader.load(str(path)).source == "pdf"


def test_url_source_is_the_url(monkeypatch):
    url = "https://example.com/recipe.pdf"
    monkeypatch.setattr(loader, "_download", lambda _: blank_pdf())
    assert loader.load(url).source == url


def test_rejects_a_file_that_is_not_a_pdf(tmp_path):
    path = tmp_path / "notes.pdf"
    path.write_text("hello")
    with pytest.raises(loader.LoadError):
        loader.load(str(path))


def test_missing_file(tmp_path):
    with pytest.raises(loader.LoadError):
        loader.load(str(tmp_path / "none.pdf"))


def test_blank_pdf_has_no_text():
    assert not extract.has_enough_text(extract.extract_text(blank_pdf()))


def test_schema_fields_match_the_model():
    assert set(FIELDS_JSON_SCHEMA["properties"]) == set(RecipeFields.model_fields)


def test_record_has_the_format_of_the_example():
    recipe = store.build(RecipeFields.model_validate(EXAMPLE_FIELDS), "pdf", 1)
    data = json.loads(store.to_json(recipe))
    assert list(data) == list(Recipe.model_fields)
    assert data == {"source": "pdf", "id": 1, **EXAMPLE_FIELDS, "active": True}


def test_next_id(tmp_path):
    assert store.next_id(tmp_path) == 1
    (tmp_path / "a.json").write_text('{"id": 7}')
    (tmp_path / "bad.json").write_text("not json")
    assert store.next_id(tmp_path) == 8


def test_cli_saves_a_file(tmp_path, monkeypatch):
    pdf = tmp_path / "recipe.pdf"
    pdf.write_bytes(blank_pdf())
    out = tmp_path / "out"
    monkeypatch.setattr(extract, "extract_text", lambda _: "x" * 200)
    monkeypatch.setattr(
        fields, "from_text", lambda text, model=None: RecipeFields.model_validate(EXAMPLE_FIELDS)
    )
    assert cli.main([str(pdf), "-o", str(out)]) == 0
    (saved,) = out.glob("*.json")
    data = json.loads(saved.read_text())
    assert data["source"] == "pdf"
    assert data["id"] == 1
    assert data["active"] is True


def test_claude_reply_is_checked(monkeypatch):
    class Done:
        returncode = 0
        stderr = ""
        stdout = json.dumps({"is_error": False, "structured_output": {"name": "x"}})

    monkeypatch.setattr(fields.shutil, "which", lambda _: "/usr/bin/claude")
    monkeypatch.setattr(fields.subprocess, "run", lambda *a, **k: Done())
    with pytest.raises(fields.FieldsError):
        fields.from_text("some text")
