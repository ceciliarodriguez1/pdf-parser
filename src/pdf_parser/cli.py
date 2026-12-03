"""The command line program."""

import argparse
import sys
from pathlib import Path

from . import extract, fields, loader, store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pdf-parser",
        description="Read a recipe PDF (file or URL) and write the recipe as JSON.",
    )
    parser.add_argument("input", help="path of a PDF file, or URL of a PDF")
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("output"),
        help="folder for the JSON files (default: output)",
    )
    parser.add_argument("--id", type=int, help="id of the recipe (default: next free number)")
    parser.add_argument("--model", help="Claude model, for example sonnet or opus")
    parser.add_argument(
        "--allow-active-content", action="store_true",
        help="read a PDF that contains scripts or attached files (the program never runs them)",
    )
    parser.add_argument(
        "--stdout", action="store_true", help="print the JSON and do not save a file"
    )
    args = parser.parse_args(argv)

    try:
        pdf = loader.load(args.input)
        extracted = extract.extract(pdf.data, allow_active_content=args.allow_active_content)
        if extract.has_enough_text(extracted.text):
            found = fields.from_text(extracted.text, model=args.model)
        else:
            print("The PDF has no text. Claude will read the page images.", file=sys.stderr)
            found = fields.from_pdf(pdf.data, model=args.model)
    except (loader.LoadError, extract.ExtractError, fields.FieldsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    for warning in extracted.warnings + found.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    recipe_id = args.id if args.id is not None else store.next_id(args.output_dir)
    recipe = store.build(found.fields, source=pdf.source, recipe_id=recipe_id)

    if args.stdout:
        sys.stdout.write(store.to_json(recipe))
    else:
        path = store.save(recipe, args.output_dir)
        print(f"Saved: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
