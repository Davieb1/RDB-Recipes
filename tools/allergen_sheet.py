#!/usr/bin/env python3
"""Make an allergen document for a recipe, covering all 14 UK allergens.

Usage:
    python tools/allergen_sheet.py "Apps/Minestrone Soup.md"
    python tools/allergen_sheet.py "Apps/Minestrone Soup.md" --into-recipe

With --into-recipe the same chart is also written into the recipe itself, as an
"## Allergen chart" section just before "## Chef's Notes" (replacing any earlier one).

Writes "Kitchen Documents/Allergens/<recipe name> - Allergens.md" (one section per dish
if the recipe file holds several). Each allergen is marked Contains / May contain / No,
from the recipe's Allergens line, with the ingredients it comes from. Always read it
through: it is a starting point to check, not a replacement for checking labels.
"""
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "Kitchen Documents" / "Allergens"

# allergen: (words in the Allergens line, words in ingredient names that are a likely source)
ALLERGENS = {
    "Celery": (r"celery|celeriac", r"celery|celeriac|stock|bouillon|gravy|tomato juice"),
    "Cereals containing gluten": (r"gluten|wheat|barley|rye|oats|spelt",
                                  r"(?<!rice )(?<!gluten-free )flour|spaghetti|pasta|noodle|bread|crumb|couscous|semolina|barley|rye|oat|spelt|pastry|stock cube|roux|beer|broth mix|soup mix|curry powder|black pudding"),
    "Crustaceans": (r"crustaceans?|prawns?|shrimps?|crabs?|lobsters?|langoustines?", r"prawn|shrimp|crab|lobster|langoustine|crayfish"),
    "Eggs": (r"eggs?", r"egg|mayonnaise|meringue|hollandaise|aioli"),
    "Fish": (r"fish|anchov(?:y|ies)", r"fish|anchov|salmon|cod|haddock|tuna|worcestershire"),
    "Lupin": (r"lupin", r"lupin"),
    "Milk": (r"milk|dairy|butter|cream|cheese", r"(?<!coconut )milk|butter|(?<!coconut )cream|cheese|yoghurt|yogurt|parmesan|crème|ghee|chocolate"),
    "Molluscs": (r"molluscs?|mussels?|oysters?|squid|clams?|scallops?", r"mussel|oyster|squid|clam|scallop|octopus|whelk"),
    "Mustard": (r"mustard", r"mustard|curry powder"),
    "Tree nuts": (r"nuts?|almonds?|hazelnuts?|walnuts?|cashews?|pecans?|pistachios?|macadamias?", r"almond|hazelnut|walnut|cashew|pecan|pistachio|macadamia|pesto|praline|marzipan|chocolate"),
    "Peanuts": (r"peanuts?|groundnuts?", r"peanut|groundnut|satay"),
    "Sesame": (r"sesame", r"sesame|tahini"),
    "Soya": (r"soya?|soy", r"soy|tofu|edamame|chocolate|lecithin"),
    "Sulphur dioxide / sulphites": (r"sulphites?|sulfites?|sulphur dioxide", r"wine|vinegar|dried fruit|sulphite"),
}
MAYBE = re.compile(r"\(if\b|\bcheck\b|\bmay\b|\boptional\b", re.I)


def split_top_level(text):
    parts, depth, cur = [], 0, ""
    for ch in text:
        depth += ch == "("
        depth -= ch == ")" and depth > 0
        if ch in ",;" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    return [p.strip() for p in parts + [cur] if p.strip()]


def read_dishes(text):
    """Yield (dish name, allergen line, ingredient names) for each dish in the file."""
    dishes, cur, in_ing = [], None, False
    for line in text.splitlines():
        s = line.strip()
        if line.startswith("# "):
            cur = {"name": re.sub(r"^\d+\.\s*", "", line[2:].strip()), "allergens": None, "ings": []}
            dishes.append(cur)
            in_ing = False
        elif cur is None:
            continue
        elif line.startswith("## "):
            in_ing = s.lower() == "## ingredients"
        elif s.startswith("**Allergens:**"):
            cur["allergens"] = s[len("**Allergens:**"):].strip()
        elif in_ing and s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 3 and cells[0].lower() != "qty" and not re.fullmatch(r":?-+:?", cells[0]):
                cur["ings"].append(cells[2])
    return [d for d in dishes if d["allergens"] is not None]


def sheet_rows(dish):
    status = {}
    for part in split_top_level(dish["allergens"]):
        for name, (words, _) in ALLERGENS.items():
            if re.search(r"\b(?:" + words + r")\b", part, re.I):
                level = "May contain" if MAYBE.search(part) else "Contains"
                if status.get(name) != "Contains":
                    status[name] = level
    rows = []
    for name, (_, src) in ALLERGENS.items():
        found = list(dict.fromkeys(i for i in dish["ings"] if re.search(src, i, re.I)))
        st = status.get(name, "No")
        source = ", ".join(found) if found and st != "No" else ("bought-in products (e.g. stock cubes, sauces): check labels" if st == "May contain" else "")
        mark = {"Contains": "**Contains**", "May contain": "*May contain*", "No": "No"}[st]
        rows.append(f"| {name} | {mark} | {source} |")
    return rows


def add_to_recipe(recipe, dishes):
    """Write (or replace) an '## Allergen chart' section inside every dish of the recipe file.

    Each chart goes just before that dish's '## Chef's Notes' (or at the end of the dish
    if it has none), so a file holding several dishes gets one chart per dish."""
    lines = recipe.read_text(encoding="utf-8").splitlines()
    # remove every earlier chart section
    while "## Allergen chart" in lines:
        start = lines.index("## Allergen chart")
        end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith(("## ", "# ", "---"))), len(lines))
        del lines[start:end]
    sheet = f"`Kitchen Documents/Allergens/{recipe.stem} - Allergens.md`"
    by_name = {d["name"]: d for d in dishes}
    # dish sections: each '# ' heading up to the next '# ' heading
    heads = [i for i, l in enumerate(lines) if l.startswith("# ")] + [len(lines)]
    added = 0
    for start, end in reversed(list(zip(heads, heads[1:]))):
        d = by_name.get(re.sub(r"^\d+\.\s*", "", lines[start][2:].strip()))
        if not d:
            continue
        chart = ["## Allergen chart", "",
                 f"The 14 allergens for this {'dish' if len(dishes) > 1 else 'recipe'}. Full sheet: {sheet}.", "",
                 "| Allergen | Present | Comes from |", "|----------|---------|------------|"] + sheet_rows(d) + [""]
        at = next((i for i in range(start, end) if lines[i].strip() == "## Chef's Notes"), None)
        if at is None:  # no Chef's Notes: put it at the end of the dish, before any '---' divider
            at = end
            while at > start and lines[at - 1].strip() in ("", "---"):
                at -= 1
            chart = [""] + chart
        lines[at:at] = chart
        added += 1
    recipe.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Added {added} allergen chart{'s' if added != 1 else ''} to {recipe.relative_to(ROOT)}")


def main():
    args = [a for a in sys.argv[1:] if a != "--into-recipe"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    recipe = Path(args[0])
    if not recipe.is_absolute():
        recipe = ROOT / recipe
    dishes = read_dishes(recipe.read_text(encoding="utf-8"))
    if not dishes:
        sys.exit(f"No **Allergens:** line found in {recipe.name}")
    rel = recipe.relative_to(ROOT).as_posix()
    out = [f"# {recipe.stem}: allergen information", "",
           f"Recipe: `{rel}`  ",
           f"Prepared: {date.today():%d/%m/%Y}  ",
           "Covers the 14 allergens that UK food law requires businesses to declare.", ""]
    for d in dishes:
        if len(dishes) > 1:
            out += [f"## {d['name']}", ""]
        out += ["| Allergen | Present | Comes from |", "|----------|---------|------------|"] + sheet_rows(d) + [""]
        out += [f"Recipe allergen line: {d['allergens']}", ""]
    out += ["## Before serving", "",
            "- Check the labels of every bought-in product (stock cubes, sauces, bread, pasta): recipes change.",
            "- Any change to the recipe or a supplier means this sheet must be checked again.",
            "- Tell guests about cross-contamination risks in the kitchen where relevant.", "",
            "Checked by: ____________________  Date: ____________", ""]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / f"{recipe.stem} - Allergens.md"
    new_text = "\n".join(out)
    def body(t):  # everything except the "Prepared:" date line
        return [l for l in t.splitlines() if not l.startswith("Prepared:")]
    if target.exists() and body(target.read_text(encoding="utf-8")) == body(new_text):
        print(f"Unchanged {target.relative_to(ROOT)}")
    else:
        target.write_text(new_text, encoding="utf-8")
        print(f"Saved {target.relative_to(ROOT)}")
    if "--into-recipe" in sys.argv:
        add_to_recipe(recipe, dishes)


if __name__ == "__main__":
    main()
