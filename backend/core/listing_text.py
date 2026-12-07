"""Clean generated listing descriptions.

The vision model often opens a description with a form-style header:

    Product Name: FamilyMart Capybara Plush Toy
    Category: Toys & Games
    Description:
    Adorable FamilyMart capybara plush toy, ...

The title and category already appear elsewhere on the listing, so the header
only repeats them. The translation step copies it into Malay ("Nama Produk",
"Kategori", "Penerangan") and Chinese ("产品名称", "类别", "描述"), so all
three forms are removed. Only the leading lines are touched; the same words
later in the text stay.
"""

from __future__ import annotations

import re

# Labels whose whole line is dropped (the value repeats the title or category).
_FIELD_LABELS = (
    r"product name|item name|product title|name|title|category|categories|brand name"
    r"|nama produk|nama barang|nama|tajuk|kategori"
    r"|产品名称|商品名称|名称|标题|类别|分类|商品类别|产品类别"
)
# Labels that introduce the description itself: drop the label, keep any text after it.
_INTRO_LABELS = (
    r"description|product description|item description|penerangan|keterangan|deskripsi|描述|商品描述|产品描述"
)

# Optional markdown decoration around a label: "## ", "**", "- ".
_DECOR = r"[#>*_\-\s]*"
_FIELD_LINE = re.compile(rf"^{_DECOR}(?:{_FIELD_LABELS}){_DECOR}\s*[:：].*$", re.IGNORECASE)
# The label must stand alone ("## Description") or be followed by a colon,
# so prose such as "Description of the box: dented" is left alone.
_INTRO_LINE = re.compile(
    rf"^{_DECOR}(?:{_INTRO_LABELS})[*_\s]*(?:[:：]{_DECOR}(?P<rest>.*))?$",
    re.IGNORECASE,
)


def strip_listing_header(text: str | None) -> str:
    """Remove a leading "Product Name / Category / Description:" header."""
    if not text:
        return text or ""
    lines = text.replace("\r\n", "\n").split("\n")
    index = 0
    stripped_any = False
    while index < len(lines):
        line = lines[index].strip()
        if not line:
            index += 1
            continue
        if _FIELD_LINE.match(line):
            stripped_any = True
            index += 1
            continue
        intro = _INTRO_LINE.match(line)
        if intro:
            rest = (intro.group("rest") or "").strip()
            stripped_any = True
            if rest:
                lines[index] = rest
                break
            index += 1
        break
    if not stripped_any:
        return text
    return "\n".join(lines[index:]).lstrip("\n").strip()
