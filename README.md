# RDB Recipes

The recipes I wrote at college, plus my kitchen reference documents, kept in one digital copy.

## Folders

| Folder | What goes in it |
|--------|-----------------|
| `New Content/` | Inbox: drop new recipes and documents here; they're typed up and filed automatically |
| `Apps/` | Appetisers / starters |
| `Entrees/` | Main courses |
| `Desserts/` | Desserts and pastry |
| `Sauces/` | Sauces, stocks, dressings |
| `Kitchen Documents/Classic Veg Cuts/` | Brunoise, julienne, macédoine, paysanne, jardinière, etc. |
| `Kitchen Documents/HACCP/` | HACCP plans, CCPs, logs |
| `Kitchen Documents/Allergens/` | Allergen matrices and the 14 allergens |
| `Kitchen Documents/Food Safety & Hygiene/` | Cleaning schedules, temperature records, hygiene |
| `templates/` | Blank recipe template |
| `tools/` | Recipe scaling tool and allergen document maker |
| `costing/` | Ingredient prices for recipe costing |
| `website/` | Builds the private recipe website (no recipes go here) |

## Servings rule

**Every recipe is written for 8 servings** (the college "Chef Night" standard). Write each new recipe using
`templates/recipe-template.md`, and put the ingredient quantities in the
table so they can be scaled.

## Scaling a recipe

Scale any recipe from 8 servings to however many you need:

```bash
python tools/scale_recipe.py "Sauces/hollandaise.md" 20
```

Add `--save` to keep a copy (e.g. `hollandaise-20-servings.md`).

## Allergen documents

Every recipe gets its own allergen document covering the 14 allergens:

```bash
python tools/allergen_sheet.py "Apps/Minestrone Soup.md" --into-recipe
```

This saves `Kitchen Documents/Allergens/Minestrone Soup - Allergens.md` and, with `--into-recipe`, adds the same allergen chart into the recipe itself.

Note: seasoning, raising agents (baking powder, yeast) and gelatine don't
always scale exactly. Taste and adjust when scaling up a lot.

## Website

The `website/` folder turns these folders into a private website with search,
a servings box and costing on every recipe, kitchen mode (step ticking, timers,
screen on), an allergen finder and printable allergen matrix, a prep and shopping
list builder, browse by tag, large text, printing, and phone install with offline use.
It rebuilds itself from the recipe folders, so there is nothing extra to update.

To preview it on this computer:

```bash
pip install -r website/requirements.txt
python website/build.py --serve
```

Then open http://127.0.0.1:8000.

