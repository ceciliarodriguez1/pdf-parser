<h1 align="center">pdf-parser</h1>

<p align="center">
  <b>Turn a recipe PDF into clean JSON.</b><br>
  Give it a file or a URL. Get one tidy recipe back.
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11+-blue">
  <img alt="No API key" src="https://img.shields.io/badge/API%20key-not%20needed-brightgreen">
</p>

---

## What it does

```
recipe.pdf  ──▶  pdf-parser  ──▶  recipe.json
```

- Reads a PDF from your computer or from a URL
- Reads scanned PDFs too
- Writes the same JSON format each time
- Uses your Claude login. No API key.

## Quick start

You need [Python 3.11+](https://www.python.org/), [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code).

```sh
git clone <URL of this repository>
cd pdf-parser
uv sync
claude    # one time only: log in, then exit
```

## Use

```sh
uv run pdf-parser recipe.pdf
uv run pdf-parser https://example.com/recipe.pdf
```

Tip: drag a PDF into the terminal window to type its path.

The result goes into the `output` folder.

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

| Field | Rule |
|---|---|
| `source` | `"pdf"` for a file. The URL for a URL. |
| `id` | The next free number in the output folder. |
| `active` | Always `true` for a new recipe. |
| All other fields | `null` if the PDF does not give the value. |

## Options

| Option | Effect |
|---|---|
| `-o FOLDER` | Save in a different folder |
| `--id NUMBER` | Set the `id` yourself |
| `--model NAME` | Pick a Claude model, for example `sonnet` |
| `--stdout` | Print the JSON and save no file |
| `--allow-active-content` | Read a PDF that has scripts or attached files |

## Privacy

- The PDF content goes to Claude through your own account.
- The program does not read or store your login.
- Git ignores the `output` folder and all `.pdf` files.

## Safety

| Risk | Guard |
|---|---|
| Damaged PDF | A separate process reads the PDF. A damaged PDF gives a clear error. |
| Scripts or attached files in the PDF | The program refuses the PDF. It never runs PDF content. |
| PDF that gives instructions to Claude | Claude gets no tools and treats the PDF as data. The program shows a warning. |
| PDF that makes the program slow | Limits: 50 MB, 100 pages, 60 seconds to read, 120 seconds to download. |
| URL that points at your computer or a private network | The program refuses the URL and each redirect. It connects only to the address that it checked, which stops DNS rebinding. |

This program is not an antivirus program. Scan a PDF from an unknown source
before you open it in a PDF viewer.

## Tests

```sh
uv run pytest
```
