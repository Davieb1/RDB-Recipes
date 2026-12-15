# RDB Recipes — rules for Claude

This folder (on the Desktop as "RDB-Recipes") is synced to https://github.com/Davieb1/RDB-Recipes (private, branch `main`).

## 1. Set up the folder (one time)
- Make sure the repo is cloned to my Desktop as a folder called `RDB-Recipes`, linked to GitHub.
  - If the folder already exists and is a git clone of that repo, run `git pull` to bring it up to date.
  - If it exists but is not a git clone, do not delete anything. Tell me what is in it and ask before changing it.
  - If it does not exist, clone the repo there.
- Check that git can push to the repo. If I need to sign in to GitHub, tell me exactly what to do.
- Read this `CLAUDE.md` and follow these rules from now on.

## 2. Folder structure (must always exist)
- New Content/ (the inbox: I drop new recipes and documents here; it should be empty after each check, apart from .gitkeep)
- Apps/
- Entrees/
- Desserts/
- Sauces/
- Kitchen Documents/
  - Classic Veg Cuts/
  - HACCP/
  - Allergens/
  - Food Safety & Hygiene/
  - (new subfolders are fine for new document types)
- templates/ (holds recipe-template.md)
- tools/ (holds scale_recipe.py and allergen_sheet.py)
- costing/ (holds ingredient-prices.csv, used by the website to cost recipes)
- website/ (builds the private recipe website from the folders above; no recipes go here. Its build output, website/docs and website/site, is not committed)

## 3. Recipe rules
- Every recipe is written for **8 servings** (the college "Chef Night" standard), using `templates/recipe-template.md`.
- **Standing rule for servings (always 8):**
  - If the original states its servings, convert the quantities to 8.
  - If the original does **not** say how many it serves, judge the yield from the amounts (e.g. 400 ml of stock for a soup is about 2 portions), scale to 8, and say in the recipe what you assumed (e.g. "The original made about 2 servings; quantities here are multiplied by 4 to make 8."). Do not hold the recipe back or ask: push it.
  - **Exception: batch items** such as ice cream, sorbet, stocks, doughs and pastes. Keep the quantities as written as one full batch, set Servings to 8, and add a note that it is a full batch that can be used across more than one service.
  - Things that don't scale evenly (bay leaves, spices, raising agents, gelatine) can be rounded sensibly; say so in the recipe.
- Quantities go in the Ingredients table so they can be scaled with:
  `python tools/scale_recipe.py "<recipe file>" <servings>`
- Allergens must be listed.
- **Very important: every recipe, and every dish in a recipe file, must have its allergen chart inside it** (an "## Allergen chart" section), plus an allergen document in `Kitchen Documents/Allergens/`. Both are made with `python tools/allergen_sheet.py "<recipe file>" --into-recipe`. A recipe without its chart is not correct: add the chart before pushing. Re-run the tool whenever a recipe's ingredients or allergens change.
- Tags are optional (`**Tags:**` line).
- **Every recipe should have a photo of the finished, plated dish** (my own photo, taken when I cook it; no AI or stock images). Save it beside the recipe as `<recipe file name> - photo.jpg`; the website shows it at the top of the recipe and on its card. For a file with several dishes, one photo of the plated dish is enough.
  - A missing photo does not stop a recipe being pushed, but every check lists the recipes still without one.
- New ingredients can be priced in `costing/ingredient-prices.csv` (spelled as in the recipe). Missing prices are not an error.
- If I add a photo, scan, PDF or Word file of a recipe, type it into the template (converted to 8 servings if needed), save it in the right folder, and keep the original beside it.

## 4. What "correct" means
- It is in the right folder: `Apps/`, `Entrees/`, `Desserts/`, `Sauces/`, or the
  matching subfolder of `Kitchen Documents/`.
- Recipes are written for **8 servings** and follow `templates/recipe-template.md`,
  with quantities in the Ingredients table so `tools/scale_recipe.py` can scale them.
  Original scans/photos/PDFs of a recipe may sit alongside the typed version.
- Allergens are listed.
- Nothing private or unrelated (passwords, personal documents, system files such
  as `.DS_Store`, `Thumbs.db`, `desktop.ini` or `~$*` temp files).
- Never delete my files without asking.

## 5. Ongoing job: check and push automatically
Run this check three times a day, at **12 pm, 4 pm and 8 pm** (UK time). Schedule it with cron `0 12,16,20 * * *`; the cloud check runs at the same times. It used to run every hour; three checks a day is enough.

The check: Check the RDB-Recipes folder on my Desktop for new or changed files. Run `git pull` first. Process everything in `New Content/` as below, then check any other new or changed files the same way. For each one, check it is correct using CLAUDE.md: right folder, 8 servings, template format, allergens listed, allergen chart inside every recipe, nothing personal or junk. Commit and push correct files to GitHub `main`, one clear commit message each (e.g. "Add beurre blanc (Sauces)"); the website rebuilds itself from the push. Do not push anything incorrect. Tell me what is wrong, or fix it if the fix is obvious and tell me what you changed.

### New Content inbox
For every file I put in `New Content/`:
1. Work out what it is (recipe or kitchen document) and which folder it belongs in (`Apps/`, `Entrees/`, `Desserts/`, `Sauces/`, or the right `Kitchen Documents/` subfolder).
2. Recipes: type it into `templates/recipe-template.md` (converted to 8 servings), list the allergens, and save it in that folder with the original (photo, scan, PDF, Word) beside it. Kitchen documents: move them to the right subfolder.
3. Make the allergen document and chart for each new recipe: `python tools/allergen_sheet.py "<recipe file>" --into-recipe`. This saves `Kitchen Documents/Allergens/<recipe name> - Allergens.md` and adds the same "Allergen chart" section into the recipe itself. Read both through and correct them if needed.
4. Move (not copy) the file out of `New Content/`, so the inbox ends up empty.
5. Commit and push (one commit per recipe, including its original and allergen document), which updates the website.
**Dish photos** dropped in `New Content/` (a picture of a finished dish, not of a written recipe): work out which recipe it shows from the file name, or from the picture if the name doesn't say. Convert it to JPG if needed (e.g. PNG or HEIC), shrink it to about 1600 px on the longest side, save it beside that recipe as `<recipe file name> - photo.jpg` (replacing any older photo only if I say so), remove the original from `New Content/`, and commit and push it ("Add photo of <dish> (<folder>)"). If it's unclear which dish it is, ask me first.

If servings are not stated, follow the standing rule for servings in section 3 and push. If anything else is unclear (missing amounts, unreadable text, which folder), type it up but do not push it: ask me first. If a file is still open in Word or another app, wait for the next check.

## 6. Commits
One clear message per change, e.g. "Add beurre blanc (Sauces)".

## 7. Report back
When setup is done, tell me:
- where the folder is,
- whether the first push test worked,
- that the checks (12 pm, 4 pm, 8 pm) are running.
