#!/usr/bin/env python3
"""Build the RDB Recipes website from the recipe folders.

    python website/build.py           build the site into website/site
    python website/build.py --serve   build, then preview at http://127.0.0.1:8000

The recipe folders stay the master copy. This script copies them into
website/docs (a throwaway folder), reads every dish (ingredients, allergens,
tags, photo), adds the home page, section pages and kitchen tools, then runs
MkDocs and adds the offline files (service worker) for phone install.
"""
import csv
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote

from markdown.extensions.toc import slugify

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "website"
DOCS = WEB / "docs"
SITE = WEB / "site"
GEN_CONFIG = WEB / "mkdocs.gen.yml"
PRICES = ROOT / "costing" / "ingredient-prices.csv"
BASE_SERVINGS = 8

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
# Dietary tags worked out from the allergens: tag -> allergens the dish must be free of
FREE_FROM = {"gluten-free": ["Gluten"], "dairy-free": ["Milk"], "egg-free": ["Eggs"],
             "nut-free": ["Nuts", "Peanuts"]}


# ---------------------------------------------------------------- helpers

def page_title(md_text, fallback):
    for line in md_text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def clean_dish_name(name):
    return re.sub(r"^\d+\.\s*", "", name).strip()


def parse_qty(text):
    text = text.strip()
    if not text:
        return None
    try:
        return float(sum(Fraction(p) for p in text.split()))
    except (ValueError, ZeroDivisionError):
        return None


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


def href(path, anchor=""):
    return quote(path.replace(".md", ".html")) + (f"#{anchor}" if anchor else "")


def image_md(name, cls="rdb-chart"):
    return f"[![{Path(name).stem}](<{name}>)](<{name}>){{ .{cls} }}"


def is_photo(path, stem):
    return (path.suffix.lower() in IMAGE_EXT and path.name.startswith(stem)
            and re.search(r"photo|plated|finished", path.stem, re.I))


# ---------------------------------------------------------------- reading dishes

def read_dishes(text, rel_path, category):
    """Every dish on a page: a heading with a Servings line or an Ingredients table."""
    first = page_title(text, rel_path)
    dishes, cur, in_ing = [], None, False

    def start(heading):
        return {"title": clean_dish_name(heading), "heading": heading, "page": rel_path,
                "href": href(rel_path, "" if heading == first else slugify(heading, "-")),
                "category": category, "allergenText": None, "contains": [], "maybe": [],
                "tags": [], "ingredients": [], "servings": None}

    for line in text.splitlines():
        s = line.strip()
        if line.startswith("# "):
            cur, in_ing = start(line[2:].strip()), False
            dishes.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("## "):
            in_ing = s.lower() == "## ingredients"
            continue
        m = re.match(r"\*\*Allergens:\*\*\s*(.*)", s)
        if m:
            cur["allergenText"] = m.group(1).strip()
            c, may = classify(cur["allergenText"])
            cur["contains"], cur["maybe"] = sorted(c), sorted(may)
        m = re.match(r"\*\*Tags:\*\*\s*(.*)", s)
        if m:
            cur["tags"] = [t.strip().lower() for t in split_top_level(m.group(1))]
        m = re.match(r"\*\*Servings:\*\*\s*(\d+)", s)
        if m:
            cur["servings"] = int(m.group(1))
        if in_ing and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) < 3 or cells[0].lower() == "qty" or re.fullmatch(r":?-+:?", cells[0]):
                continue
            cur["ingredients"].append({"q": parse_qty(cells[0]), "u": cells[1], "n": cells[2],
                                       "note": cells[3] if len(cells) > 3 else ""})
    dishes = [d for d in dishes if d["ingredients"] or d["servings"] or d["allergenText"]]
    for d in dishes:
        auto = []
        if d["allergenText"] is not None:
            flagged = set(d["contains"]) | set(d["maybe"])
            auto = [t for t, need in FREE_FROM.items() if not flagged & set(need)]
        d["autoTags"] = auto
    return dishes


def read_prices():
    prices = {}
    if PRICES.exists():
        with PRICES.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    prices[row["ingredient"].strip().lower()] = {
                        "unit": row["unit"].strip(), "price": float(row["price_gbp"]),
                        "estimate": row.get("source", "").strip().lower() in ("", "estimate")}
                except (KeyError, ValueError):
                    continue
    return prices


# ---------------------------------------------------------------- pages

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


def decorate_page(md, text):
    """Put the dish photo at the top, and charts and originals at the bottom."""
    stem = md.stem
    files = sorted(p for p in md.parent.iterdir()
                   if p.is_file() and p.suffix.lower() != ".md" and p.name not in SKIP
                   and p.name.startswith(stem))
    photos = [p for p in files if is_photo(p, stem)]
    extras = [p for p in files if p not in photos]
    if photos:
        lines = text.splitlines()
        i = next((n for n, l in enumerate(lines) if l.startswith("# ")), -1)
        hero = ["", image_md(photos[0].name, "rdb-hero"), ""]
        lines[i + 1:i + 1] = hero
        text = "\n".join(lines) + "\n"
    if extras:
        out = ["", "---", "", "## Charts and originals", ""]
        for p in extras:
            if p.suffix.lower() in IMAGE_EXT:
                out += [image_md(p.name), "", f"*{p.name}*", ""]
            else:
                out += [f"- [{p.name}](<{p.name}>)", ""]
        text = text.rstrip() + "\n" + "\n".join(out)
    return text, {p.name for p in files}, (photos[0].name if photos else None)


def build_folder(folder, rel, section, dishes, depth=0):
    """Prepare one folder: decorate pages, write its index page, return its menu."""
    pages, used = [], set()
    for md in sorted(folder.glob("*.md")):
        if md.name == "index.md":
            continue
        text = md.read_text(encoding="utf-8")
        page_path = f"{rel}/{md.name}"
        found = read_dishes(text, page_path, section)
        text, attached, photo = decorate_page(md, text)
        used |= attached
        md.write_text(text, encoding="utf-8")
        for d in found:
            d["photo"] = href(f"{rel}/{photo}") if photo else None
        dishes.extend(found)
        pages.append((page_title(text, md.stem), page_path, photo, len(found)))

    subfolders = sorted(p for p in folder.iterdir() if p.is_dir())
    sub_navs = [build_folder(sub, f"{rel}/{sub.name}", section, dishes, depth + 1) for sub in subfolders]
    loose = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() != ".md" and p.name not in used)

    name = folder.name
    lines = [f"# {name}", ""]
    if name in BLURB:
        lines += [BLURB[name], ""]
    if pages:
        lines += ["## Recipes and documents" if depth == 0 else "## Documents", "",
                  '<div class="rdb-cards" markdown="0">']
        for title, path, photo, n in pages:
            img = (f'<img src="{html.escape(quote(photo))}" alt="">' if photo
                   else f'<span class="rdb-mono" aria-hidden="true">{html.escape(title[:1])}</span>' if n else "")
            extra = f"{n} dish{'es' if n != 1 else ''}" if n else "Reference document"
            lines.append(f'<a class="rdb-card" href="{html.escape(quote(Path(path).name.replace(".md", ".html")))}">'
                         f'{img}<b>{html.escape(title)}</b><em>{extra}</em></a>')
        lines += ["</div>", ""]
    if subfolders:
        lines += ["## Sections", ""]
        for sub in subfolders:
            n = len([p for p in sub.rglob("*.md") if p.name != "index.md"])
            label = f"{n} document{'s' if n != 1 else ''}" if n else "nothing yet"
            lines.append(f"- [{sub.name}](<{sub.name}/index.md>) ({label})")
        lines.append("")
    if loose:
        lines += ["## Other files", ""]
        for p in loose:
            if p.suffix.lower() in IMAGE_EXT:
                lines += [image_md(p.name), "", f"*{p.name}*", ""]
            else:
                lines.append(f"- [{p.name}](<{p.name}>)")
        lines.append("")
    if not (pages or subfolders or loose):
        lines += ['!!! note "Nothing here yet"', "    Recipes added to this folder will appear here automatically.", ""]
    (folder / "index.md").write_text("\n".join(lines), encoding="utf-8")

    nav = [f"{rel}/index.md"] + [{t: p} for t, p, _, _ in pages] + sub_navs
    return {name: nav}


def allergen_dishes(dishes):
    return sorted((d for d in dishes if d["allergenText"] is not None), key=lambda d: d["title"].lower())


def write_allergen_finder(dishes):
    names = list(ALLERGENS)
    boxes = "\n".join(f'<label class="rdb-chip"><input type="checkbox" value="{n}"> {n}</label>' for n in names)
    rows = []
    for d in allergen_dishes(dishes):
        chips = "".join(f'<span class="rdb-a rdb-a-yes">{n}</span>' for n in d["contains"])
        chips += "".join(f'<span class="rdb-a rdb-a-may">{n}?</span>' for n in d["maybe"])
        chips = chips or '<span class="rdb-a rdb-a-none">None listed</span>'
        rows.append(
            f'<tr data-contains="{",".join(d["contains"])}" data-may="{",".join(d["maybe"])}">'
            f'<td><a href="{html.escape(d["href"], quote=True)}">{html.escape(d["title"])}</a>'
            f'<br><small>{html.escape(d["category"])}</small></td>'
            f'<td>{chips}<br><small>{html.escape(d["allergenText"])}</small></td></tr>')
    body = "\n".join(rows) or '<tr><td colspan="2">No recipes with allergens listed yet.</td></tr>'
    (DOCS / "allergens.md").write_text(f"""# Allergen finder

Tick the allergens a guest can't have. Any dish that contains them is hidden, leaving only what's safe to offer.
For the full printable chart, see the [allergen matrix](allergen-matrix.md).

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
""", encoding="utf-8")


def write_allergen_matrix(dishes):
    names = list(ALLERGENS)
    head = "".join(f'<th class="rdb-vert"><span>{n}</span></th>' for n in names)
    rows = []
    for d in allergen_dishes(dishes):
        cells = "".join(
            '<td class="rdb-m-yes" title="Contains">&#10004;</td>' if n in d["contains"] else
            '<td class="rdb-m-may" title="May contain">?</td>' if n in d["maybe"] else "<td></td>"
            for n in names)
        rows.append(f'<tr><th class="rdb-dish"><a href="{html.escape(d["href"], quote=True)}">'
                    f'{html.escape(d["title"])}</a><small>{html.escape(d["category"])}</small></th>{cells}</tr>')
    body = "\n".join(rows) or f'<tr><td colspan="{len(names) + 1}">No recipes with allergens listed yet.</td></tr>'
    (DOCS / "allergen-matrix.md").write_text(f"""---
hide:
  - toc
---

# Allergen matrix

The 14 allergens for every dish, built from each recipe's allergen line. Print it (landscape) for the pass or
for front of house.

<div class="rdb-matrix-key" markdown="0"><span class="rdb-m-yes">&#10004;</span> Contains
<span class="rdb-m-may">?</span> May contain (depends on an ingredient choice, e.g. the stock) &middot;
blank = not listed</div>

<div class="rdb-matrix-wrap" markdown="0">
<table class="rdb-matrix">
<thead><tr><th class="rdb-dish">Dish</th>{head}</tr></thead>
<tbody>
{body}
</tbody>
</table>
</div>

<p class="rdb-matrix-foot" markdown="0">RDB Recipes allergen matrix. Check bought-in products and any recipe changes
before relying on it. Printed: <span class="rdb-printdate"></span></p>

<style>@page {{ size: A4 landscape; margin: 10mm; }}</style>
""", encoding="utf-8")


def write_prep_list():
    (DOCS / "prep-list.md").write_text("""---
hide:
  - toc
---

# Prep and shopping list

Enter the covers (portions) for each dish you're making. The list adds everything up, scaled from each
recipe's 8 servings, and groups it by section.

<div id="rdb-prep" markdown="0"></div>

!!! tip "Seasoning"
    Items written as "to taste" are listed separately with no amount. Taste and adjust when scaling up a lot.
""", encoding="utf-8")


def write_costing_page():
    (DOCS / "costing.md").write_text("""---
hide:
  - toc
---

# Recipe costing

Cost per portion for every dish, and the selling price needed to hit your target gross profit (GP).
Each recipe page also shows its own costing under the ingredients.

<div id="rdb-costing-summary" markdown="0"></div>

## Ingredient prices

Prices come from `costing/ingredient-prices.csv` in your recipe folder. Rows marked **estimate** are rough
UK wholesale prices. Replace them with your supplier's prices and change the source column.

<div id="rdb-price-list" markdown="0"></div>
""", encoding="utf-8")


def write_tags_page():
    (DOCS / "tags.md").write_text("""---
hide:
  - toc
---

# Browse by tag

Tick tags to narrow the list. Dishes must match every tag you tick. Dietary tags such as
*gluten-free* and *dairy-free* are worked out from each recipe's allergens.

<div id="rdb-tags" markdown="0"></div>
""", encoding="utf-8")


def write_home(dishes):
    def count(section):
        return len([p for p in (DOCS / section).rglob("*.md") if p.name != "index.md"])
    cards = []
    for s in SECTIONS:
        n = count(s)
        noun = ("document" if s == "Kitchen Documents" else "recipe") + ("" if n == 1 else "s")
        cards.append(f'<a class="rdb-card rdb-card-section" href="{quote(s)}/index.html">'
                     f'<span class="rdb-num">{n:02d}</span><b>{s}</b><span>{BLURB[s]}</span>'
                     f'<em>{n} {noun}</em></a>')
    tools = [
        ("allergens.html", "Allergen finder", "Find the dishes that are safe for a guest's allergies.", True),
        ("allergen-matrix.html", "Allergen matrix", "All 14 allergens for every dish on one sheet, ready to print.", True),
        ("prep-list.html", "Prep and shopping list", "Pick dishes and covers, and get one combined list.", False),
        ("costing.html", "Recipe costing", "Cost per portion, and the selling price at your GP.", False),
        ("tags.html", "Browse by tag", "Vegetarian, gluten-free, technique and more.", False),
    ]
    menu = "\n".join(
        f'<a class="rdb-menu-item{" rdb-menu-item-alert" if alert else ""}" href="{h}"><b>{t}</b><i></i>'
        f'<span class="rdb-go">Open</span><small>{d}</small></a>' for h, t, d, alert in tools)
    recipes = sum(count(s) for s in SECTIONS if s != "Kitchen Documents")
    search_icon = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9.5 3A6.5 6.5 0 0 1 16 9.5c0 1.61-.59 3.09-1.56 4.23l.27.27h.79l5 5'
                   '-1.5 1.5-5-5v-.79l-.27-.27A6.52 6.52 0 0 1 9.5 16 6.5 6.5 0 0 1 3 9.5 6.5 6.5 0 0 1 9.5 3m0 2C7 5 5 7 5 9.5S7 14 9.5 14 14 12 14 9.5 12 5 9.5 5Z"/></svg>')
    (DOCS / "index.md").write_text(f"""---
title: Home
hide:
  - navigation
  - toc
---

<div class="rdb-home-hero" markdown="0">
<span class="rdb-eyebrow">Chef Night &middot; Recipe book</span>
<h1>RDB Recipes</h1>
<p>The recipes I created at college, plus my kitchen documents, in one place. Every dish is written for 8 covers.</p>
<label class="rdb-hero-search" for="__search">{search_icon}<span>Search recipes, ingredients or techniques</span><kbd>/</kbd></label>
<div class="rdb-stats">
<div><b>{recipes}</b><span>Recipes</span></div>
<div><b>{len(dishes)}</b><span>Dishes</span></div>
<div><b>{count("Kitchen Documents")}</b><span>Kitchen documents</span></div>
</div>
</div>

<h2 class="rdb-section-head">The menu <small>Browse by course</small></h2>

<div class="rdb-cards rdb-cards-sections" markdown="0">
{chr(10).join(cards)}
</div>

<h2 class="rdb-section-head">Kitchen tools <small>For service and planning</small></h2>

<div class="rdb-menu" markdown="0">
{menu}
</div>

<h2 class="rdb-section-head">Using this site</h2>

<div class="rdb-howto" markdown="0">
<div><b>Search</b>Press <kbd>/</kbd> or use the search box to find any recipe, ingredient or technique.</div>
<div><b>Change the servings</b>Every recipe is written for 8. Use the servings bar at the top of a recipe and every quantity, and the costing, updates.</div>
<div><b>Kitchen mode</b>Tap a method step to tick it off, and tap a time (e.g. <i>10 minutes</i>) to start a timer. <b style="display:inline;font-size:inherit">Screen on</b> stops your phone or tablet going to sleep.</div>
<div><b>Large text and Print</b>Buttons in the bottom right of every page.</div>
<div><b>Install on your phone</b>Browser menu &rarr; <i>Add to Home screen</i> (Android) or Share &rarr; <i>Add to Home Screen</i> (iPhone). Pages you've opened then work without signal.</div>
<div><b>Scaling tip</b>Seasoning, raising agents and gelatine don't always scale exactly, so taste and adjust when scaling up a lot.</div>
</div>
""", encoding="utf-8")


def write_data(dishes, prices):
    keep = ("title", "category", "href", "contains", "maybe", "tags", "autoTags", "ingredients", "page", "photo")
    data = {"base": BASE_SERVINGS, "allergens": list(ALLERGENS), "prices": prices,
            "dishes": [{k: d[k] for k in keep} for d in dishes if d["ingredients"] or d["allergenText"]]}
    (DOCS / "assets" / "rdb-data.js").write_text(
        "window.RDB = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")


def write_config(section_navs):
    tools = {"Kitchen tools": [{"Allergen finder": "allergens.md"}, {"Allergen matrix": "allergen-matrix.md"},
                               {"Prep and shopping list": "prep-list.md"}, {"Recipe costing": "costing.md"},
                               {"Browse by tag": "tags.md"}]}
    nav = [{"Home": "index.md"}] + section_navs + [tools]
    GEN_CONFIG.write_text(
        "# Generated by build.py: do not edit.\nINHERIT: mkdocs.yml\nnav: " + json.dumps(nav, ensure_ascii=False) + "\n",
        encoding="utf-8")


def write_service_worker():
    """Offline support: precache every page and file of the built site."""
    skip = {"sw.js", "sitemap.xml", "sitemap.xml.gz", "404.html"}
    files = sorted(p.relative_to(SITE).as_posix() for p in SITE.rglob("*")
                   if p.is_file() and p.name not in skip)
    digest = hashlib.sha256()
    for f in files:
        digest.update(f.encode())
        digest.update((SITE / f).read_bytes())
    version = digest.hexdigest()[:12]
    urls = json.dumps(["./"] + ["./" + quote(f) for f in files])
    template = (WEB / "sw-template.js").read_text(encoding="utf-8")
    (SITE / "sw.js").write_text(template.replace("__VERSION__", version).replace("__FILES__", urls), encoding="utf-8")


def main():
    copy_content()
    dishes = []
    section_navs = [build_folder(DOCS / s, s, s, dishes) for s in SECTIONS]
    write_allergen_finder(dishes)
    write_allergen_matrix(dishes)
    write_prep_list()
    write_costing_page()
    write_tags_page()
    write_home(dishes)
    write_data(dishes, read_prices())
    write_config(section_navs)
    if "--serve" in sys.argv:
        sys.exit(subprocess.call([sys.executable, "-m", "mkdocs", "serve", "-f", str(GEN_CONFIG)], cwd=WEB))
    code = subprocess.call([sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(GEN_CONFIG)], cwd=WEB)
    if code == 0:
        write_service_worker()
    sys.exit(code)


if __name__ == "__main__":
    main()
