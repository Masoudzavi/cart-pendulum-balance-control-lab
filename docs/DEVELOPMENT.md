# Development

## Set up

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock     # Linux/macOS: .venv/bin/python
```

## Check

```
python -m pytest -q
node --test tests/js/*.test.mjs
python scripts/verify_data.py
```

## Independent checks

`validation/` re-derives the model and tests the stored results without importing the project; see its
README for the commands, dependencies, tolerances and limits.

## Build

```
python scripts/build_data.py        # datasets
python scripts/render_figures.py    # gallery figures
python scripts/build_site.py        # pages from content/ (needs Node for the equations)
```

The pages in `site/` are generated and committed; a test fails when they are out of date. Edit
`content/`, not the pages.

The browser check needs `pip install playwright` and an installed Edge or Chrome. It opens every page
at 390, 768 and 1440 px in both themes and operates the controls:

```
python tests/browser/smoke.py
python scripts/capture_hero.py      # README image
```

`verify_data.py` compares the committed files with their hashes and with a fresh rebuild. After a
change to a model, controller or scenario, run `python scripts/build_data.py` and commit the result.

The identifier scan in `tests/python/test_privacy.py` runs only when `STUDENT_ID_PATTERN` is set.
Otherwise it is reported as skipped, not passed.

## Rules

- Every result carries an evidence label (see `METHOD.md`).
- Numbers quoted in the documentation are tested against the datasets.
- A claim that something works has a test that can fail.
- Private course files, personal details and textbook pages stay out of the repository.

## Verification limits

The results are numerical simulations in Python and JavaScript. They have not been verified in
MATLAB or on hardware.

## AI assistance

An AI coding assistant was used to write code, tests and documentation under the author's
direction. The checks above are what the results rest on.
