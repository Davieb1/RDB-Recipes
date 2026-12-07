#!/usr/bin/env python3
"""Build the RDB Recipes website from the recipe folders.

    python website/build.py           build the site into website/site
    python website/build.py --serve   build, then preview at http://127.0.0.1:8000

The recipe folders stay the master copy. This script copies them into
website/docs (a throwaway folder), adds a home page, a page for each
section, the allergen finder and the menu, then runs MkDocs.
"""
import html
from urllib.parse import quote
import re
import shutil
import subprocess
import sys
from pathlib import Path

from markdown.extensions.toc import slugify

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "website"
DOCS = WEB / "docs"
GEN_CONFIG = WEB / "mkdocs.gen.yml"

SECTIONS = ["Apps", "Entrees", "Desserts", "Sauces", "Kitchen Documents"]
BLURB = {
    "Apps": "Appetisers and starters.",
    "Entrees": "Main courses.",
    "Desserts": "Desserts and pastry.",
    "Sauces": "Sauces, stocks and dressings.",
    "Kitchen Documents": "Classic veg cuts, HACCP, allergens, food safety and hygiene.",
}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
SKIP = {".gitkeep", "desktop.ini", "Thumbs.db", ".DS_Store"}

# The 14 UK allergens, and the words that point to each one.
ALLERGENS = {
    "Celery": ["celery", "celeriac"],
    "Gluten": ["gluten", "wheat", "barley", "rye", "oats", "spelt"],
    "Crustaceans": ["crustaceans?", "prawns?", "shrimps?", "crabs?", "lobsters?", "langoustines?"],
    "Eggs": ["eggs?"],
    "Fish": ["fish", "anchov(?:y|ies)"],
    "Lupin": ["lupin"],
    "Milk": ["milk", "dairy", "butter", "cream", "cheese"],
    "Molluscs": ["molluscs?", "mussels?", "oysters?", "squid", "clams?", "scallops?"],
    "Mustard": ["mustard"],
    "Nuts": ["nuts?", "almonds?", "hazelnuts?", "walnuts?", "cashews?", "pecans?", "pistachios?", "macadamias?", "brazil nuts?"],
    "Peanuts": ["peanuts?", "groundnuts?"],
    "Sesame": ["sesame"],
    "Soya": ["soya?", "soy"],
    "Sulphites": ["sulphites?", "sulfites?", "sulphur dioxide"],
}
MAYBE = re.compile(r"\(if\b|\bcheck\b|\bmay\b|\boptional\b", re.I)


def page_title(md_text, fallback):
    for line in md_text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def split_top_level(text):
    """Split on commas/semicolons that are not inside brackets."""
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def classify(allergen_text):
    """Return ({allergens it contains}, {allergens it may contain})."""
    contains, maybe = set(), set()
    for part in split_top_level(allergen_text):
        for name, words in ALLERGENS.items():
            if re.search(r"\b(?:" + "|".join(words) + r")\b", part, re.I):
                (maybe if MAYBE.search(part) else contains).add(name)
    return contains, maybe - contains


def attach_files(md_path, md_text):
    """Show charts and original scans that belong to this page at the bottom."""
    stem = md_path.stem
    extras = sorted(p for p in md_path.parent.iterdir()
                    if p.is_file() and p.suffix.lower() != ".md" and p.name not in SKIP
                    and p.name.startswith(stem))
    if not extras:
        return md_text, set()
    out = ["", "---", "", "## Charts and originals", ""]
    for p in extras:
        if p.suffix.lower() in IMAGE_EXT:
            out += [f"[![{p.stem}](<{p.name}>)](<{p.name}>){{ .rdb-chart }}", "", f"*{p.name}*", ""]
        else:
            out += [f"- [{p.name}](<{p.name}>)", ""]
    return md_text.rstrip() + "\n" + "\n".join(out), {p.name for p in extras}


def copy_content():
    if DOCS.exists():
        shutil.rmtree(DOCS)
    DOCS.mkdir(parents=True)
    for section in SECTIONS:
        src = ROOT / section
        if src.exists():
            shutil.copytree(src, DOCS / section, ignore=shutil.ignore_patterns(*SKIP, "~$*"))
        else:
            (DOCS / section).mkdir(parents=True)
    shutil.copytree(WEB / "assets", DOCS / "assets")


def build_folder(folder, rel, entries, depth=0):
    """Prepare one folder: attach files, write its index page, return its menu."""
    pages, used = [], set()
    for md in sorted(folder.glob("*.md")):
        if md.name == "index.md":
            continue
        text = md.read_text(encoding="utf-8")
        text, attached = attach_files(md, text)
        used |= attached
        md.write_text(text, encoding="utf-8")
        title = page_title(text, md.stem)
        pages.append((title, f"{rel}/{md.name}"))
        collect_allergens(text, f"{rel}/{md.name}", title, entries)

    subfolders = sorted(p for p in folder.iterdir() if p.is_dir())
    sub_navs = [build_folder(sub, f"{rel}/{sub.name}", entries, depth + 1) for sub in subfolders]
    loose = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() != ".md" and p.name not in used)

    name = folder.name
    lines = [f"# {name}", ""]
    if name in BLURB:
        lines += [BLURB[name], ""]
    if pages:
        lines += ["## Recipes and documents" if depth == 0 else "## Documents", ""]
        lines += [f"- [{t}](<{Path(p).name}>)" for t, p in pages] + [""]
    if subfolders:
        lines += ["## Sections", ""]
        for sub in subfolders:
            n = len(list(sub.rglob("*.md")))
            label = f"{n} document{'s' if n != 1 else ''}" if n else "nothing yet"
            lines.append(f"- [{sub.name}](<{sub.name}/index.md>) ({label})")
        lines.append("")
    if loose:
        lines += ["## Other files", ""]
        for p in loose:
            if p.suffix.lower() in IMAGE_EXT:
                lines += [f"[![{p.stem}](<{p.name}>)](<{p.name}>){{ .rdb-chart }}", "", f"*{p.name}*", ""]
            else:
                lines.append(f"- [{p.name}](<{p.name}>)")
        lines.append("")
    if not (pages or subfolders or loose):
        lines += ['!!! note "Nothing here yet"', "    Recipes added to this folder will appear here automatically.", ""]
    (folder / "index.md").write_text("\n".join(lines), encoding="utf-8")

    nav = [f"{rel}/index.md"] + [{t: p} for t, p in pages] + sub_navs
    return {name: nav}


def collect_allergens(text, path, page, entries):
    """Record every '**Allergens:**' line, under the heading it belongs to."""
    heading, anchor = page, ""
    for line in text.splitlines():
        if line.startswith("# "):
            heading = line[2:].strip()
            anchor = slugify(heading, "-")
        m = re.match(r"\*\*Allergens:\*\*\s*(.*)", line.strip())
        if m:
            contains, maybe = classify(m.group(1))
            # The first heading on a page is the page itself, so needs no anchor.
            first = page_title(text, page)
            link = path + ("" if heading == first else f"#{anchor}")
            entries.append({"dish": heading, "page": page, "link": link,
                            "text": m.group(1).strip(), "contains": contains, "maybe": maybe})


def write_allergen_page(entries):
    names = list(ALLERGENS)
    boxes = "\n".join(
        f'<label class="rdb-chip"><input type="checkbox" value="{n}"> {n}</label>' for n in names)
    rows = []
    for e in sorted(entries, key=lambda e: e["dish"].lower()):
        chips = "".join(f'<span class="rdb-a rdb-a-yes">{n}</span>' for n in names if n in e["contains"])
        chips += "".join(f'<span class="rdb-a rdb-a-may">{n}?</span>' for n in names if n in e["maybe"])
        if not chips:
            chips = '<span class="rdb-a rdb-a-none">None listed</span>'
        dish = re.sub(r"^\d+\.\s*", "", e["dish"])
        rows.append(
            f'<tr data-contains="{",".join(sorted(e["contains"]))}" data-may="{",".join(sorted(e["maybe"]))}">'
            f'<td><a href="{html.escape(quote(e["link"].replace(".md", ".html"), safe="/#"), quote=True)}">{html.escape(dish)}</a>'
            f'<br><small>{html.escape(e["page"])}</small></td>'
            f'<td>{chips}<br><small>{html.escape(e["text"])}</small></td></tr>')
    body = "\n".join(rows) or '<tr><td colspan="2">No recipes with allergens listed yet.</td></tr>'
    page = f"""# Allergen finder

Tick the allergens a guest can't have. Any dish that contains them is hidden, leaving only what's safe to offer.

<div class="rdb-filter" markdown="0">
<div class="rdb-chips">
{boxes}
</div>
<label class="rdb-maybe"><input type="checkbox" id="rdb-hide-maybe" checked> Also hide dishes that <b>may</b> contain them (e.g. depends on the stock used)</label>
<p class="rdb-count" id="rdb-count"></p>
<table class="rdb-allergen-table">
<thead><tr><th>Dish</th><th>Allergens</th></tr></thead>
<tbody>
{body}
</tbody>
</table>
</div>

!!! warning "Always check"
    This list is built from the allergen line on each recipe. Always check the actual ingredients and
    any bought-in products (stocks, sauces, bread) before telling a guest a dish is safe.
"""
    (DOCS / "allergens.md").write_text(page, encoding="utf-8")


def write_home(entries):
    counts = {s: len(list((DOCS / s).rglob("*.md"))) - len(list((DOCS / s).rglob("index.md"))) for s in SECTIONS}
    cards = "\n".join(
        f'<a class="rdb-card" href="{quote(s)}/index.html"><b>{s}</b><span>{BLURB[s]}</span>'
        f'<em>{counts[s]} {"item" if counts[s] == 1 else "items"}</em></a>' for s in SECTIONS)
    page = f"""---
hide:
  - navigation
  - toc
---

# RDB Recipes

The recipes I created at college, plus my kitchen documents, in one place.

<div class="rdb-cards" markdown="0">
{cards}
<a class="rdb-card rdb-card-alt" href="allergens.html"><b>Allergen finder</b><span>Find dishes that are safe for a guest's allergies.</span><em>{len(entries)} dishes</em></a>
</div>

## Using this site

- **Search**: press <kbd>/</kbd> or use the search box to find any recipe, ingredient or technique.
- **Change the servings**: every recipe is written for 4. Use the servings box at the top of a recipe and every quantity updates.
- **Large text**: use the **A+** button (bottom right) for easier reading on the pass.
- **Print**: use the **Print** button for a clean recipe card without the menus.

Seasoning, raising agents and gelatine don't always scale exactly, so taste and adjust when scaling up a lot.
"""
    (DOCS / "index.md").write_text(page, encoding="utf-8")


def write_config(section_navs):
    import json
    nav = [{"Home": "index.md"}] + section_navs + [{"Allergen finder": "allergens.md"}]
    GEN_CONFIG.write_text(
        "# Generated by build.py: do not edit.\nINHERIT: mkdocs.yml\nnav: " + json.dumps(nav, ensure_ascii=False) + "\n",
        encoding="utf-8")


def main():
    copy_content()
    entries = []
    section_navs = [build_folder(DOCS / s, s, entries) for s in SECTIONS]
    write_allergen_page(entries)
    write_home(entries)
    write_config(section_navs)
    cmd = [sys.executable, "-m", "mkdocs", "serve" if "--serve" in sys.argv else "build",
           "-f", str(GEN_CONFIG)]
    if "--serve" not in sys.argv:
        cmd.append("--strict")
    sys.exit(subprocess.call(cmd, cwd=WEB))


if __name__ == "__main__":
    main()
