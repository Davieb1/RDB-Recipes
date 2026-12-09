#!/usr/bin/env python3
"""Scale an RDB recipe (written for 8 servings) to any number of servings.

Usage:
    python tools/scale_recipe.py "Sauces/hollandaise.md" 12
    python tools/scale_recipe.py "Sauces/hollandaise.md" 12 --save

Prints the scaled recipe. With --save, writes it next to the original as
"<name>-12-servings.md" instead of printing.
"""
import re
import sys
from fractions import Fraction
from pathlib import Path

BASE_SERVINGS = 8


def parse_qty(text):
    """Turn '200', '1.5', '1/2' or '1 1/2' into a Fraction. None if not a number."""
    text = text.strip()
    if not text:
        return None
    try:
        return sum(Fraction(part) for part in text.split())
    except (ValueError, ZeroDivisionError):
        return None


def format_qty(value):
    value = float(value)
    if value == int(value):
        return str(int(value))
    if value >= 10:
        return str(round(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def scale(text, servings):
    factor = Fraction(servings, BASE_SERVINGS)
    out = []
    in_ingredients = False
    for line in text.splitlines():
        if line.startswith("**Servings:**"):
            line = f"**Servings:** {servings} (scaled from {BASE_SERVINGS})"
        elif line.startswith("## "):
            in_ingredients = line.strip().lower() == "## ingredients"
        elif in_ingredients and line.startswith("|"):
            cells = line.split("|")
            qty = parse_qty(cells[1]) if len(cells) > 2 else None
            if qty is not None:
                cells[1] = f" {format_qty(qty * factor)} "
                line = "|".join(cells)
        out.append(line)
    return "\n".join(out) + "\n"


def main():
    args = [a for a in sys.argv[1:] if a != "--save"]
    if len(args) != 2 or not args[1].isdigit() or int(args[1]) < 1:
        print(__doc__)
        sys.exit(1)
    path, servings = Path(args[0]), int(args[1])
    result = scale(path.read_text(encoding="utf-8"), servings)
    if "--save" in sys.argv:
        target = path.with_name(f"{path.stem}-{servings}-servings.md")
        target.write_text(result, encoding="utf-8")
        print(f"Saved {target}")
    else:
        # Windows consoles default to an old character set: print accents and symbols safely
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(result)


if __name__ == "__main__":
    main()
