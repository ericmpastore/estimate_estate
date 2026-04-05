"""
generate_code_images.py
Renders each section of estimate_estate.py as a syntax-highlighted PNG
with a title and explanation caption beneath the code.
Requires: pygments, Pillow
EPastore 04/05/2026
"""

from pygments import highlight
from pygments.lexers import PythonLexer, SqlLexer
from pygments.formatters import ImageFormatter
from pygments.styles import get_style_by_name
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
import textwrap
import os

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_SIZE  = 14
STYLE      = "one-dark"   # fallback to "monokai" if not found


def get_style():
    try:
        return get_style_by_name(STYLE)
    except Exception:
        return get_style_by_name("monokai")


def render_code_png(code: str, lexer, title: str, explanation: str, out_path: str):
    """Render a code snippet + title + explanation to a PNG file."""

    # --- 1. Syntax-highlighted code block via pygments ImageFormatter ---
    fmt = ImageFormatter(
        font_size=FONT_SIZE,
        line_numbers=True,
        style=get_style(),
        image_pad=16,
        line_pad=4,
    )
    code_bytes = highlight(code, lexer, fmt)
    code_img   = Image.open(BytesIO(code_bytes)).convert("RGBA")
    code_w, code_h = code_img.size

    # --- 2. Layout constants ---
    PADDING        = 24
    TITLE_H        = 44
    CAPTION_WRAP   = max(60, code_w // 9)   # chars per line in caption
    CAPTION_FONT_S = 15
    BG_COLOR       = (30, 30, 30)           # dark background
    TITLE_COLOR    = (255, 255, 255)
    CAPTION_COLOR  = (200, 200, 200)

    # Wrap explanation text and measure height
    wrapped_lines = textwrap.wrap(explanation, width=CAPTION_WRAP)
    CAPTION_LINE_H = CAPTION_FONT_S + 6
    CAPTION_H      = len(wrapped_lines) * CAPTION_LINE_H + PADDING * 2

    total_w = code_w + PADDING * 2
    total_h = TITLE_H + code_h + CAPTION_H

    canvas = Image.new("RGBA", (total_w, total_h), BG_COLOR)
    draw   = ImageDraw.Draw(canvas)

    # Try to load a bundled font; fall back to PIL default
    try:
        title_font   = ImageFont.truetype("consola.ttf", TITLE_H - 12)
        caption_font = ImageFont.truetype("consola.ttf", CAPTION_FONT_S)
    except Exception:
        title_font   = ImageFont.load_default()
        caption_font = ImageFont.load_default()

    # --- 3. Draw title ---
    draw.text((PADDING, 8), title, font=title_font, fill=TITLE_COLOR)

    # --- 4. Paste code image ---
    canvas.paste(code_img, (PADDING, TITLE_H))

    # --- 5. Draw explanation caption ---
    y = TITLE_H + code_h + PADDING
    for line in wrapped_lines:
        draw.text((PADDING, y), line, font=caption_font, fill=CAPTION_COLOR)
        y += CAPTION_LINE_H

    # --- 6. Save ---
    canvas.convert("RGB").save(out_path, "PNG", dpi=(150, 150))
    print(f"  Saved: {os.path.basename(out_path)}")


# ── Section definitions ────────────────────────────────────────────────────────

SECTIONS = [
    {
        "filename": "01_database_setup.png",
        "title":    "Part 1 — Database Setup (get_from_db)",
        "lexer":    PythonLexer(),
        "code": """\
import duckdb
import os

def get_from_db(in_file, table_name):
    # Build all paths relative to the script so the project stays portable
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    CSV_FILE   = os.path.join(SCRIPT_DIR, in_file)
    TABLE_NAME = table_name
    DB_PATH    = os.path.join(SCRIPT_DIR, "my_database.duckdb")

    con = duckdb.connect(DB_PATH)

    # Ingest CSV directly into DuckDB; CREATE OR REPLACE allows safe re-runs
    con.sql(f\"\"\"
        CREATE OR REPLACE TABLE {TABLE_NAME} AS
        SELECT *
        FROM read_csv('{CSV_FILE}')
    \"\"\")

    con.close()
""",
        "explanation": (
            "This reusable helper function loads any CSV file into a local DuckDB database. "
            "All file paths are built relative to the script itself, making the project fully portable. "
            "DuckDB's read_csv() ingests the file in a single SQL statement, and CREATE OR REPLACE "
            "means the script can be re-run safely without manually dropping old data."
        ),
    },
    {
        "filename": "02_main_load_connect.png",
        "title":    "Part 2 — Main: Load Data & Open Connection",
        "lexer":    PythonLexer(),
        "code": """\
def main():
    # Step 1: load the CSV into the DuckDB table
    get_from_db("manhattan_property_sales.csv", "manhattan_property_sales")

    # Step 2: open a connection for all subsequent queries
    con = duckdb.connect(
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "my_database.duckdb"
        )
    )
""",
        "explanation": (
            "The main() function orchestrates the full analysis pipeline. "
            "It first delegates data loading to get_from_db(), then opens its own connection "
            "to the same database file for all downstream queries. "
            "Separating the load step from the query step keeps the code clean "
            "and makes it easy to skip reloading when the source data hasn't changed."
        ),
    },
    {
        "filename": "03_window_function.png",
        "title":    "Part 3 — Window Function: Estimating Price Per Square Foot",
        "lexer":    SqlLexer(),
        "code": """\
-- CTE 1: compute raw price/sqft; NULL for zero-sale rows so they
--         are excluded from the window average automatically.
WITH base AS (
    SELECT
        NEIGHBORHOOD, ADDRESS, ZIP_CODE,
        BUILDING_CLASS, SQUARE_FEET, SALE_PRICE,
        CASE
            WHEN SALE_PRICE > 0 AND SQUARE_FEET > 0
            THEN ROUND(SALE_PRICE / SQUARE_FEET, 0)
            ELSE NULL
        END AS RAW_PRICE_PER_SQFT
    FROM manhattan_property_sales
),

-- CTE 2: window function — slide a partition over each row's
--         zip-code + building-class peer group and average the
--         non-NULL price/sqft values.
windowed AS (
    SELECT *,
        ROUND(
            AVG(RAW_PRICE_PER_SQFT) OVER (
                PARTITION BY ZIP_CODE, BUILDING_CLASS
            ),
        0) AS AVG_PRICE_PER_SQFT_WINDOW
    FROM base
)

-- Final output: substitute window estimate for zero-sale rows.
SELECT
    NEIGHBORHOOD, ADDRESS, ZIP_CODE,
    BUILDING_CLASS, SQUARE_FEET,
    CASE
        WHEN SALE_PRICE = 0 THEN AVG_PRICE_PER_SQFT_WINDOW
        ELSE RAW_PRICE_PER_SQFT
    END AS PRICE_PER_SQFT,
    SALE_PRICE,
    ROUND(
        SQUARE_FEET * CASE
            WHEN SALE_PRICE = 0 THEN AVG_PRICE_PER_SQFT_WINDOW
            ELSE RAW_PRICE_PER_SQFT
        END,
    0) AS MARKET_VALUE
FROM windowed;
""",
        "explanation": (
            "Many records have SALE_PRICE = 0 (off-market transfers, family deeds, data gaps), "
            "making direct price-per-sqft calculation impossible. "
            "This 3-stage CTE solves the problem: base sets zero-sale rows to NULL so they don't "
            "corrupt the average; windowed applies AVG() OVER (PARTITION BY ZIP_CODE, BUILDING_CLASS) "
            "to borrow a price estimate from sold comparables in the same zip code and building type — "
            "exactly what a real estate appraiser does. The final CASE statement swaps in the "
            "window estimate only where needed, leaving all other rows untouched."
        ),
    },
    {
        "filename": "04_final_count.png",
        "title":    "Part 4 — Final Analysis: Count Properties Over $15 Million",
        "lexer":    SqlLexer(),
        "code": """\
SELECT COUNT(ADDRESS)
FROM (
    WITH base AS ( ... ),
    windowed AS ( ... )

    SELECT
        ADDRESS,
        ROUND(
            SQUARE_FEET * CASE
                WHEN SALE_PRICE = 0 THEN AVG_PRICE_PER_SQFT_WINDOW
                ELSE RAW_PRICE_PER_SQFT
            END,
        0) AS MARKET_VALUE
    FROM windowed
) AS results
WHERE MARKET_VALUE > 15000000;
""",
        "explanation": (
            "The final query answers the key business question: how many Manhattan properties "
            "have an estimated market value above $15 million? "
            "Because MARKET_VALUE is a derived column (not stored in the original table), "
            "the full window function query is wrapped as a subquery so the outer WHERE clause "
            "can filter on it. The result includes both directly calculated and window-estimated values, "
            "giving complete coverage across the entire dataset."
        ),
    },
]


# ── Run ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Generating code section PNGs...\n")
    for section in SECTIONS:
        out_path = os.path.join(OUTPUT_DIR, section["filename"])
        render_code_png(
            code=section["code"],
            lexer=section["lexer"],
            title=section["title"],
            explanation=section["explanation"],
            out_path=out_path,
        )
    print("\nDone.")
