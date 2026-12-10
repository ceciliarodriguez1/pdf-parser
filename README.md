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

## How it works

```mermaid
flowchart LR
    A["PDF file or URL"] --> B["Load<br/>(URL checks, 50 MB limit)"]
    B --> C["Read the text in a separate process<br/>(100 pages, 60 seconds)"]
    C --> D{"Is the PDF safe?"}
    D -- "Password, script or attached file" --> X["Refuse with a clear error"]
    D -- "Yes" --> E{"Which pages are scans?<br/>(checked page by page)"}
    E -- "Scanned pages" --> G["Claude copies the text of these pages<br/>(4 pages at a time, one small file, no other tools)"]
    E -- "Text pages" --> F["Use the text as it is"]
    G --> M["Put all text in page order"]
    F --> M
    M --> H["Claude translates to English<br/>and fills the recipe fields (no tools)"]
    H --> I{"Do the fields match<br/>the recipe format?"}
    I -- "No" --> X
    I -- "Yes" --> J["Print JSON<br/>(save a file with --out)"]
```

- Reads a PDF from your computer or from a URL
- Reads scanned PDFs, and PDFs that mix text pages and scanned pages
- Reads a PDF in any language. The output is always in English.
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
# Print the recipe in the terminal
uv run pdf-parser recipe.pdf
uv run pdf-parser https://example.com/recipe.pdf

# Also save the recipe as a JSON file in the folder "recipes"
uv run pdf-parser recipe.pdf --out recipes/

# A PDF with more than one recipe: print a JSON list
uv run pdf-parser cookbook.pdf --all
```

Tip: drag a PDF into the terminal window to type its path.

The program does not save a file unless you add `--out`.

## Scanned PDFs

- The program checks each page. A page with no text, with very little text, or with text that is not real (for example a bad font) counts as a scan.
- Claude copies the text of the scanned pages, 4 pages at a time. It does not translate in this step.
- A group that fails is tried one more time. If it fails again, the program still gives the other pages and shows a warning.
- The program warns you about each page that Claude could not read clearly. Check these pages in the result.
- The limit is 48 scanned pages in one PDF.

## Searchable scans (hybrid PDFs)

A searchable scan is a picture of each page with a hidden text layer. OCR software made that text, and it can have mistakes (for example "rnilk" for "milk", or "2OO g" for "200 g").

- The program finds these pages. They have a picture and hidden text (text render mode 3, or the font that Tesseract uses).
- Claude reads the picture of each such page. The program compares that text with the hidden text.
- If the two texts are different, the program uses the text from the picture and shows a warning. If the numbers are different, it shows a second warning.
- If Claude cannot check a page, the program keeps the hidden text and shows a warning.
- `--trust-ocr` skips the check for pages whose hidden text has no typical OCR mistakes. The program still checks pages that have them. This option is cheaper, but a mistake that looks like real text stays in the result.
- Scanned pages come first when the 48-page limit applies. The program keeps the hidden text of the other hybrid pages without a check and shows a warning.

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
| `id` | `1`. With `--out`, the next free number in that folder. |
| `active` | Always `true` for a new recipe. |
| All other fields | `null` if the PDF does not give the value. |

## Options

| Option | Effect |
|---|---|
| `--out FOLDER` | Also save the recipe as a JSON file in the folder |
| `--id NUMBER` | Set the `id` yourself |
| `--all` | Read each recipe of a PDF that has more than one (40 at most). The program prints a JSON list |
| `--model NAME` | Pick a Claude model, for example `sonnet` |
| `--trust-ocr` | Do not check the hidden OCR text of a searchable scan if it looks correct |
| `--allow-active-content` | Read a PDF that has scripts or attached files |

## Privacy

- The PDF content goes to Claude through your own account.
- The program does not read or store your login.
- The program does not keep your recipes. It saves a file only with `--out`.
- Git ignores all `.pdf` files.

## Safety

| Risk | Guard |
|---|---|
| Damaged PDF | A separate process reads the PDF. A damaged PDF gives a clear error. |
| Encrypted PDF that needs a password | The program refuses the PDF, because it cannot check the content. |
| Scripts or attached files in the PDF | The program refuses the PDF. It never runs PDF content. |
| PDF that gives instructions to Claude | Claude gets no tools and treats the PDF as data. The program shows a warning. |
| PDF that makes the program slow | Limits: 50 MB, 100 pages, 60 seconds to read, 120 seconds to download. |
| URL that points at your computer or a private network | The program refuses the URL and each redirect. It connects only to the address that it checked, which stops DNS rebinding. |

This program is not an antivirus program. Scan a PDF from an unknown source
before you open it in a PDF viewer.
