# Ingredient prices

`ingredient-prices.csv` holds the price of each ingredient, used by the website to cost
every recipe (cost per portion and selling price at a target gross profit).

| Column | What to put |
|--------|-------------|
| `ingredient` | Exactly as written in the recipe's Ingredients table (capitals don't matter) |
| `unit` | What the price is for: `kg`, `L`, `each`, `sprig` or `pinch` |
| `price_gbp` | Price in pounds, excluding VAT |
| `source` | `estimate`, or your supplier's name once you've checked it |

Recipe quantities in `g` are costed against a `kg` price, and `ml` against an `L` price.

The starting prices are rough UK wholesale **estimates** (December 2026). Replace them with
your own supplier prices and change `source` from `estimate`. The website marks any
dish that is costed with estimated or missing prices.
