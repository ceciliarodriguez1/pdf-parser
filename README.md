# pdf-parser

Read a recipe PDF and write the recipe as one JSON file.

The input is a PDF file on your computer or the URL of a PDF.

## What you need

- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/)
- [Claude Code](https://claude.com/claude-code), logged in with your Claude account

The program does not use an API key. It runs the `claude` command, and
`claude` uses the account that is logged in on your computer. The program
does not read or store your login.

## Install

```sh
git clone <URL of this repository>
cd pdf-parser
uv sync
claude        # one time only: log in, then exit
```

## Use

```sh
uv run pdf-parser path/to/recipe.pdf
uv run pdf-parser https://example.com/recipe.pdf
```

You can drag a PDF file into the terminal window to type its path.

The program saves the result in the `output` folder.

| Option | Effect |
|---|---|
| `-o FOLDER` | Save the JSON file in a different folder. |
| `--id NUMBER` | Set the `id`. The default is the next free number in the folder. |
| `--model NAME` | Use a specific Claude model, for example `sonnet`. |
| `--stdout` | Print the JSON. Do not save a file. |

## Output

```json
{
  "source": "pdf",
  "id": 1,
  "name": "30-Minute, One-Pan Creamy Chicken Orzo",
  "tags": ["quick", "chicken"],
  "category": null,
  "serves": 4,
  "prep_minutes": 10,
  "cook_minutes": 20,
  "total_minutes": 30,
  "ingredients": "1.5 lb chicken breasts\n1 tsp smoked paprika",
  "recipe": "1. Sear chicken\n2. Slice chicken breasts into thinner strips.",
  "nutrition": {
    "kcal": 659,
    "fat_g": null,
    "saturated_fat_g": null,
    "carbs_g": null,
    "sugar_g": null,
    "fibre_g": null,
    "protein_g": null,
    "salt_g": null
  },
  "active": true
}
```

- `source` is `"pdf"` for a file on your computer. For a URL, `source` is the URL.
- A field is `null` if the PDF does not give the value.
- `active` is `true` for each new recipe.

## How it works

1. `loader.py` opens the file or downloads the URL.
2. `extract.py` gets the text from the PDF.
3. `fields.py` sends the text to Claude. Claude returns the fields.
4. `schema.py` checks the fields against the recipe format.
5. `store.py` adds `source`, `id` and `active`, then saves the JSON file.

If the PDF is a scan with no text, Claude reads the page images.

## Privacy

- The program sends the content of the PDF to Claude through your account.
- Claude gets no tools for a PDF with text. For a scan, Claude can read only
  a temporary copy of that one PDF.
- Git ignores the `output` folder and all `.pdf` files.

## Tests

```sh
uv run pytest
```

The tests do not call Claude.
