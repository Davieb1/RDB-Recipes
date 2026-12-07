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
- tools/ (holds scale_recipe.py)
- costing/ (holds ingredient-prices.csv, used by the website to cost recipes)
- website/ (builds the private recipe website from the folders above; no recipes go here. Its build output, website/docs and website/site, is not committed)

## 3. Recipe rules
- Every recipe is written for **4 servings**, using `templates/recipe-template.md`.
- Quantities go in the Ingredients table so they can be scaled with:
  `python tools/scale_recipe.py "<recipe file>" <servings>`
- Allergens must be listed.
- Tags are optional (`**Tags:**` line). A finished-dish photo is optional; name it `<recipe file name> - photo.jpg` and keep it beside the recipe.
- New ingredients can be priced in `costing/ingredient-prices.csv` (spelled as in the recipe). Missing prices are not an error.
- If I add a photo, scan, PDF or Word file of a recipe, type it into the template (converted to 4 servings if needed), save it in the right folder, and keep the original beside it.

## 4. What "correct" means
- It is in the right folder: `Apps/`, `Entrees/`, `Desserts/`, `Sauces/`, or the
  matching subfolder of `Kitchen Documents/`.
- Recipes are written for **4 servings** and follow `templates/recipe-template.md`,
  with quantities in the Ingredients table so `tools/scale_recipe.py` can scale them.
  Original scans/photos/PDFs of a recipe may sit alongside the typed version.
- Allergens are listed.
- Nothing private or unrelated (passwords, personal documents, system files such
  as `.DS_Store`, `Thumbs.db`, `desktop.ini` or `~$*` temp files).
- Never delete my files without asking.

## 5. Ongoing job: check and push automatically
Start this loop:

/loop 1h Check the RDB-Recipes folder on my Desktop for new or changed files. For each one, check it is correct using CLAUDE.md: right folder, 4 servings, template format, allergens listed, nothing personal or junk. Commit and push correct files to GitHub `main`, one clear commit message each (e.g. "Add beurre blanc (Sauces)"). Do not push anything incorrect. Tell me what is wrong, or fix it if the fix is obvious and tell me what you changed. Run `git pull` before each check.

## 6. Commits
One clear message per change, e.g. "Add beurre blanc (Sauces)".

## 7. Report back
When setup is done, tell me:
- where the folder is,
- whether the first push test worked,
- that the hourly check is running.
