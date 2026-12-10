"""The command line program."""

import argparse
import json
import sys
from pathlib import Path

from . import extract, fields, loader, scan, store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pdf-parser",
        description="Read a recipe PDF (file or URL) and print the recipe as JSON.",
    )
    parser.add_argument("input", help="path of a PDF file, or URL of a PDF")
    parser.add_argument("--out", type=Path, help="folder to save the recipe JSON file in")
    parser.add_argument(
        "--id", type=int,
        help="id of the recipe (default: 1, or the next free number in the --out folder)",
    )
    parser.add_argument(
        "--all", action="store_true",
        help="read each recipe of a PDF that has more than one, and print a JSON list",
    )
    parser.add_argument("--model", help="Claude model, for example sonnet or opus")
    parser.add_argument(
        "--trust-ocr", action="store_true",
        help="keep the hidden OCR text of a searchable scan if it has no typical OCR mistakes "
        "(default: Claude checks each such page against its picture)",
    )
    parser.add_argument(
        "--allow-active-content", action="store_true",
        help="read a PDF that contains scripts or attached files (the program never runs them)",
    )
    args = parser.parse_args(argv)

    try:
        pdf = loader.load(args.input)
        extracted = extract.extract(pdf.data, allow_active_content=args.allow_active_content)
        if extracted.scan_pages:
            count = len(extracted.scan_pages)
            print(
                f"{count} of {extracted.pages} pages are scans. Claude will copy their text.",
                file=sys.stderr,
            )
        if extracted.hybrid_pages:
            print(
                f"{len(extracted.hybrid_pages)} of {extracted.pages} pages have a hidden OCR text layer.",
                file=sys.stderr,
            )
        completed = scan.complete(pdf.data, extracted, model=args.model, trust_ocr=args.trust_ocr)
        if not extract.has_enough_text(completed.text):
            raise extract.ExtractError("The PDF has no readable text.")
        if args.all:
            found = None
            many = fields.all_from_text(completed.text, model=args.model)
        else:
            many = None
            found = fields.from_text(completed.text, model=args.model)
    except (loader.LoadError, extract.ExtractError, fields.FieldsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    for warning in extracted.warnings + completed.warnings + (many or found).warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    if args.id is not None:
        recipe_id = args.id
    elif args.out:
        recipe_id = store.next_id(args.out)
    else:
        recipe_id = 1

    if many is not None:
        # A list, also for one recipe. The ids count up from the first id.
        recipes = [
            store.build(item, source=pdf.source, recipe_id=recipe_id + index)
            for index, item in enumerate(many.recipes)
        ]
        sys.stdout.write(json.dumps([r.model_dump() for r in recipes], indent=2, ensure_ascii=False) + "\n")
        if args.out:
            for recipe in recipes:
                print(f"Saved: {store.save(recipe, args.out)}", file=sys.stderr)
        return 0

    recipe = store.build(found.fields, source=pdf.source, recipe_id=recipe_id)

    # Print the recipe. Save a file only if the user gives --out.
    sys.stdout.write(store.to_json(recipe))
    if args.out:
        path = store.save(recipe, args.out)
        print(f"Saved: {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
