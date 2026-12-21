# Lombik: notes for agents

Lombik is a CLI (`lombik/`) that generates Flask + HTMX apps from
`lombik/templates/createapp/`. Read README.md for the user-facing story. This
file is about working on Lombik itself, or building an app with it.

## Repository layout

```text
lombik/
  cli.py            click commands (new, run, scaffold, model, crud, relate, module, page, migrate, ...)
  generate.py       new app, models (+ refs), relate, module, page, nav links
  crud.py           CRUD generator: imports the user's app and inspects real SQLAlchemy models
  destroy.py        `lombik destroy`: plans, shows and removes what scaffold/crud created
  update.py         `lombik update`: manifest of framework files, safe three-way update
  baselines/        framework-file fingerprints of past releases (for apps without a manifest)
  fields.py         field spec parser (title:str!, status:enum:a,b, owner:ref:user)
  naming.py         plural/singular/snake/camel
  project.py        find project root, run `flask ...` in it, load its app
  templates/
    createapp/      the generated app (copied as-is by `lombik new`)
    crud/*.tpl      CRUD output (tokens like __CLASS__, __MODULE__, __BP__)
    module/**.tpl   `lombik module` output
tests/              CLI tests incl. an end-to-end run that executes the generated app's tests
```

## Rules of the generated app

- `application/` is the runtime. Keep it small and readable. Users own and edit it.
- Pages are thin. Logic goes in services that return `Result`.
- Templates are unstyled semantic HTML. Never add a CSS framework to templates.
  Components get their look from `--lk-*` variables in `static/lombik/lombik.css`.
- No CDNs: the CSP is `default-src 'self'`. Vendor assets into `static/`.
- Admin features are terminal commands (`application/commands.py`). There's no web admin.
- Every setting lives in `config.py` and comes from environment variables.
- Generated code must pass its own generated tests (`tests/test_end_to_end.py` checks this).
- `<!-- LOMBIK:NAV -->` in base.html and `# <LOMBIK:COLUMNS>` / `# <LOMBIK:RELATIONSHIPS>`
  in models are insertion markers. Keep them.

## Conventions in generated code

- Models subclass `db.Model` via `from db import Model` (uuid string id, created_at, updated_at).
- Choices are `db.String` columns with `info={"choices": (...)}` (no DB enums, portable).
- Forms: `Form([...], obj=item)`, then `form.submitted()`, then `form.populate(obj)`.
  An invalid POST re-renders with status 422 (HTMX swaps 422, not other 4xx/5xx).
- `redirect_to(url)` works for normal, boosted and HTMX requests.
  `reload=True` after login/logout so `<head>` (CSRF meta) refreshes.
- CRUD modules guard with a `before_request` + `@login_required` / `@admin_required`.

## Testing

```bash
pip install -e . pytest
pytest tests                                    # CLI + end-to-end
cd lombik/templates/createapp && pytest         # the app template on its own
```

UI components were checked with Playwright on desktop and phone viewports
(menus, bottom sheet, drawer, rail, kanban drag with touch and mouse).

## Releasing

1. Bump `__version__` in `lombik/__init__.py`.
2. Merge to `main`, then publish a GitHub release tagged `v<version>` (e.g. `v5.0.0`).
3. `.github/workflows/publish.yml` runs the tests, checks the tag matches the version,
   builds and uploads to PyPI with Trusted Publishing (no token).

`.github/workflows/ci.yml` runs both test suites on every pull request (Python 3.10, 3.12, 3.13).
