<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/cleersoftware/lombik/main/docs/logo/lombik-mark-dark.svg">
    <img src="https://raw.githubusercontent.com/cleersoftware/lombik/main/docs/logo/lombik-mark.svg" alt="lombik" width="96" height="96">
  </picture>
</p>

# Lombik

Build Flask + HTMX apps from the terminal. Lombik writes the boilerplate
(auth, CRUD pages, migrations, menus, drag & drop, email, security) so you only
write the parts that make your app *your app*.

- **Server-rendered.** Flask, Jinja and HTMX. No SPA and no build step.
- **Terminal-first.** Everything is a command. There's no admin UI to maintain.
- **Unstyled.** Templates are plain, semantic HTML. Bring Tailwind, Pico or
  your own CSS. The components style themselves through CSS variables.
- **Any database.** SQLite locally, Postgres or MySQL/MariaDB in production.
- **Secure by default.** CSRF, strict CSP, rate limits, lockouts, hashed tokens,
  secure cookies, security headers.

```bash
pip install lombik
lombik new shop
cd shop
lombik superuser
lombik scaffold product name:str! price:decimal in_stock:bool
lombik run
```

That's a working app with login, a products list (search, sort, pagination,
CSV export, inline delete), create/edit forms with validation, a menu link and
tests.

---

## Commands

| Command | What it does |
|---|---|
| `lombik new <name> [--db postgres\|mysql\|sqlite] [--redis]` | New app. Local dev uses SQLite; `--db` sets production (driver + docker-compose). `--redis` adds Redis. |
| `lombik run` | Dev server with reload and debugger. |
| `lombik scaffold <model> <fields...>` | Model + migration + CRUD pages + menu link + tests. `--api` adds a JSON API, `--noui` leaves out the pages. |
| `lombik model <model> <fields...>` | Just the model. |
| `lombik crud <model> [--api] [--noui]` | CRUD pages and/or an API for an existing model. Adds what's missing to a module that exists. |
| `lombik add redis` | Optional Redis for shared rate limits and cache: package, docker-compose service, `REDIS_URL`. |
| `lombik update [--dry-run]` | Bring an existing app's framework files up to the installed lombik. Never overwrites your edits. |
| `lombik destroy <model> [--keep-model]` | Undo a scaffold: pages, templates, tests, menu link and the model. Refuses if other models still point to it. |
| `lombik relate <parent> <child> [one-to-many\|one-to-one\|many-to-many] [--as name]` | Link two models. |
| `lombik module <name>` | Empty blueprint with a page. |
| `lombik page <module> <name>` | Add a page to a module. |
| `lombik migrate ["message"]` | Create and apply a migration from model changes. |
| `lombik upgrade` / `lombik rollback` | Apply or undo migrations. |
| `lombik superuser` | Create an owner account. |
| `lombik users [role\|status\|password\|token\|purge]` | Manage users and API tokens. |
| `lombik stats` | Rows per table, users, recent errors. |
| `lombik errors [show <id>\|clear]` | Unhandled exceptions, with tracebacks. |
| `lombik seed <model> [count]` | Fake data that respects types, choices and foreign keys. |
| `lombik routes` / `lombik shell` / `lombik test` | The usual. |

CRUD protection: logged-in users by default, `--admin` for admins only, `--public` for no login.

### Field types

```text
name:str         short text (name:str:100 sets the length)
body:text        long text
count:int        integer           big:bigint
ratio:float      float             price:decimal   (12,2 by default, price:decimal:10,3)
done:bool        checkbox
due:date         date              at:datetime     opens:time
meta:json        JSON
email:email      text + email validation           site:url
status:enum:draft,live,archived    a fixed list of choices (portable, no DB enum)
category:ref     link to Category (adds category_id + relationships)
owner:ref:user   link to another model under a different name
parent:ref:node  self reference (tree)
```

Add `!` for required (`title:str!`), `:unique` and `:index` as needed.

```bash
lombik scaffold category name:str! slug:str:unique --admin
lombik scaffold product name:str! price:decimal status:enum:draft,live category:ref
lombik relate product tag many-to-many
lombik seed product 50
```

---

## JSON API

Add `--api` to `scaffold` or `crud` to get a JSON API next to the pages:

```bash
lombik scaffold part name:str! sku:str:unique stock:int --api
lombik crud category --api          # add an API to pages that already exist
lombik users token ann@example.com  # personal token, shown once (--revoke to remove)
```

Building your own UI? `--noui` skips the pages, templates and menu link, so
nothing touches your `base.html`. You get the model, migration, API and its tests:

```bash
lombik scaffold part name:str! sku:str:unique --api --noui
lombik crud part                    # changed your mind: add the pages next to the API
```

| Method | URL | |
|---|---|---|
| GET | `/api/parts/?q=&sort=-created_at&page=2` | list, search, sort, paginate |
| GET | `/api/parts/<id>` | one record |
| POST | `/api/parts/` | create (validated by the same form as the HTML page) |
| PATCH | `/api/parts/<id>` | update only the fields you send |
| DELETE | `/api/parts/<id>` | delete |

Requests use `Authorization: Bearer lk_...`, never the session cookie, so the API is
safe from cross-site request forgery. Errors are JSON: `{"error": "...", "fields": {...}}`
with 401, 403, 404, 409 or 422. `--admin` modules require an admin's token.

## What a new app looks like

```text
shop/
  app.py                 create_app()
  config.py              every setting, read from .env
  db.py                  db, migrate and the Model base (uuid id, created_at, updated_at)
  application/           the runtime. It's your code now.
    auth.py              sign up, log in, lockout, password reset, change password, delete account
    forms.py             tiny forms: fields render, coerce and validate themselves
    listing.py           ?q= search, ?sort= sort, pagination for any query
    charts.py            per_day, per_month, count_by, sum_by + the chart() template helper
    filters.py           template filters: dates, words, numbers (see "Built-in helpers")
    strings.py           plural, possessive, initials, random_words, random_code ...
    calc.py              money, percentages, averages, moving averages
    crud.py              choices_for, save, remove, reorder (drag & drop)
    responses.py         Result, redirect_to, htmx(), csv_response
    api.py               token auth, JSON input/output for --api modules
    decorators.py        login_required, roles_required, admin_required, rate_limit, cached_page
    mail.py              send_email(): console, smtp, resend or memory backends
    commands.py          the terminal admin (users, stats, errors, seed)
  blueprints/            one folder per feature, registered automatically
  models/
  templates/             base.html, macros.html, auth/, errors/, emails/
  static/
    lombik/              lombik.js, charts.js, lombik.css, htmx (vendored, no CDN)
    css/app.css          your styles: replace freely
  tests/                 pytest, with logged-in client fixtures
  Dockerfile, docker-compose.yml, Procfile, .env, .env.example
```

---

## Built-in helpers

Small things every app ends up writing, already there.

**Template filters**

| | |
|---|---|
| `{{ order.created_at \| datetime }}` `\| date` `\| timeonly` `\| longdate` | `2026-03-04 14:30`, `2026-03-04`, `14:30`, `Wednesday, March 04` (in the user's time zone) |
| `{{ order.created_at \| timesince }}` `{{ task.due \| timeuntil }}` | `3 hours ago`, `in 2 days`, `tomorrow` |
| `{{ "car" \| pluralize }}` `{{ "car" \| pluralize(cars) }}` `{{ "mice" \| singularize }}` | `cars`, `car`/`cars` by count, `mouse` |
| `{{ name \| possessive }}` `\| proper` `\| label` `\| initials` | `James'`, `First Name`, `First name`, `AK` |
| `{{ tags \| sentence }}` `{{ email \| mask_email }}` `{{ text \| wordcount }}` | `red, green and blue`, `a***@example.com`, `128` |
| `{{ "Hello, World!" \| normalize }}` | `hello_world` |
| `{{ row.name \| highlight(request.args.q) }}` | the search term in `<mark>`, safely escaped |
| `{{ 1234567 \| number }}` `\| compact` `{{ 3 \| ordinal }}` | `1,234,567`, `1.2M`, `3rd` |
| `{{ 0.256 \| percent }}` `{{ size \| filesize }}` `{{ 3725 \| duration }}` | `26%`, `1.4 MB`, `1h 2m` |
| `{{ settings \| json_nosort }}` | pretty JSON, keys kept in order |

**In Python**

```python
from application.strings import plural, singular, possessive, initials, sentence, random_words, random_code
random_words()                  # "brave-otter"   (invite links, project names, demo data)
random_code(6)                  # "K7QX2M"        (vouchers, order references: no 0/O or 1/I/L)

from application.calc import round_money, add_tax, split_evenly, percent_change, moving_average, cumulative
add_tax(100, 0.21)              # Decimal("121.00")
split_evenly(100, 3)            # [33.34, 33.33, 33.33], always adds up
percent_change(80, 100)         # 0.25  ->  {{ change | percent }}
moving_average(per_day(Order), 7)   # smooth a chart series
cumulative(per_month(User))         # users over time
```

They're plain files in `application/`, so read them, change them, add your own.

---

## Components (lombik.js)

One script, no dependencies. The elements are standard custom elements, so they
keep working after HTMX swaps. They have no hard-coded look: override the
`--lk-*` variables (or the `.lk-*` classes) in your CSS.

### `<top-menu>`

```html
<top-menu brand="Shop" href="/" logo="/static/logo.svg" autohide>
  <a href="/" icon="home">Home</a>
  <a href="/products/" icon="box">Products</a>
  <menu-group label="More" icon="grid">
    <a href="/reports">Reports</a>
    <a href="/settings">Settings</a>
  </menu-group>
  <a href="/auth/login" end>Log in</a>
</top-menu>
```

The menu is sticky and highlights the current page. Without a `logo`, the brand shows its initial in a soft rounded square (`mark="AC"` picks the letters). Groups open as
flyouts. It becomes a hamburger with a slide-down panel on phones, or whenever
the links don't fit. `autohide` hides it on scroll down. `end` pushes items to
the right.

### `<side-menu>`

```html
<side-menu brand="Shop" href="/">
  <a href="/" icon="dashboard">Dashboard</a>
  <menu-group label="Catalog" icon="folder">
    <a href="/products/">Products</a>
    <a href="/categories/">Categories</a>
  </menu-group>
  <a href="/auth/account" icon="settings" end>Account</a>
</side-menu>
```

On desktop it's a fixed sidebar that collapses to an icon rail (remembered) and
expands while hovered. The page content shifts with it automatically. On phones
you get a top bar with a hamburger and a swipe-to-close drawer. Groups are
animated accordions that open themselves when they contain the current page.
Links without an icon get a letter badge in the rail.

### `<drop-down>`

```html
<drop-down align="end">
  <button>Options</button>
  <div>
    <a href="/edit" icon="edit">Edit</a>
    <button hx-delete="/x" icon="trash">Delete</button>
  </div>
</drop-down>
```

It uses the top layer, so it's never clipped by `overflow` or `z-index`. It
flips and shifts to stay on screen. On phones it opens as a bottom sheet. Esc,
outside click and item click close it, and it has arrow-key navigation.
`hover` opens it on hover with a mouse.

### Icons

Add `icon="name"` to any link or button. Built-in names: home, dashboard, grid,
list, users, user, settings, folder, file, inbox, mail, bell, search, plus,
edit, trash, logout, login, menu, close, chevron-*, chart, calendar, clock,
star, heart, check, info, alert, lock, key, globe, cart, card, box, tag,
message, help, book, filter, download, upload, external, panel, grip, moon,
sun, building, briefcase, map, image, link, more, activity, database, shield,
zap ([Lucide](https://lucide.dev), ISC). Add your own:
`lombik.icons.rocket = '<path d="..."/>'`.

### Drag & drop

```html
<!-- Kanban: same sortable name = cards move between columns. Saving needs no JS. -->
<form hx-post="/tasks/reorder/todo" hx-trigger="sorted" hx-swap="none">
  <ul sortable="board">
    {% for task in todo %}
    <li><input type="hidden" name="id" value="{{ task.id }}">{{ task.title }}</li>
    {% endfor %}
  </ul>
</form>
```

```python
from application.crud import reorder

@tasks_bp.post("/reorder/<status>")
def reorder_tasks(status):
    reorder(Task, request.form.getlist("id"), status=status)   # sets position (+ status)
    return htmx(toast="Saved")
```

- **Feel:** cards lift and scale up, tilt with your speed, cast a growing
  shadow, and settle back with a little bounce. Siblings animate out of the way.
- **Layouts:** vertical lists, horizontal rows, grids and tables (`<tr>`).
- **Modes:** `sortable-mode="swap"` swaps slots (grids), `sortable-handle=".grip"`
  drags only from a handle, `data-no-drag` pins a child.
- **Free dragging:** `<div draggable-free save-as="note-1">` remembers where it was dropped.
- **Touch and keyboard:** press and hold to drag on touch, so scrolling still
  works. Auto-scrolls near edges. Keyboard: Space, then the arrow keys, then Space.
- **Events:** `drag:start`, `drag:end` and `sorted`, all with
  `{item, from, to, oldIndex, newIndex, order}`.

### Charts

`<bar-chart>`, `<line-chart>` and `<donut-chart>` take plain JSON (label → value).
They animate in, show tooltips and follow the theme (`--lk-chart-1` … `--lk-chart-6`).

```python
from application.charts import per_day, count_by

return render_template("stats.html",
    orders=per_day(Order),                               # last 14 days, zeros filled
    pallets=per_day(Order, value=Order.pallets, days=7), # sums instead of counts
    status=count_by(Order.status))
```

```jinja
{{ chart("bar", orders) }}
{{ chart("line", {"Inbound": per_day(Inbound), "Outbound": per_day(Outbound)}, unit="pal") }}
{{ chart("donut", status) }}
```

Or write the tag yourself: `<bar-chart data='{"Mon": 12, "Tue": 18}'>`. Use `src="/stats.json" refresh="30"`
for a chart that loads and refreshes its own data. The helpers group in Python, so they behave the same
on SQLite, Postgres and MySQL.

### Toasts and dialogs

- **From the server:** `Flash.ok("Saved")` before a redirect, or
  `return htmx(toast="Saved")` from an HTMX endpoint.
- **From JS:** `lombik.toast("Copied", "info")`.
- **Errors:** failed HTMX requests show a toast automatically.
- **Dialogs:** `<button data-open="confirm">` opens `<dialog id="confirm">`,
  `data-close` closes it, and a `<dialog data-autoopen>` returned by HTMX opens itself.

---

## Writing features by hand

```python
# blueprints/billing/pages.py
from flask import render_template, request, url_for
from application.decorators import login_required
from application.forms import Form, InputField, SelectField
from application.responses import redirect_to

@billing_bp.route("/invoices/new", methods=["GET", "POST"])
@login_required
def new_invoice():
    form = Form([
        InputField("amount", type="number", step="0.01", required=True),
        SelectField("currency", choices=["EUR", "USD"]),
    ])
    if form.submitted():                      # POST + bind + validate
        invoice = form.populate(Invoice())    # clean, typed values
        ...
        return redirect_to(url_for(".invoices"))
    return render_template("billing/new.html", form=form), 422 if request.method == "POST" else 200
```

```jinja
{% from "macros.html" import render_form %}
{{ render_form(form, cancel=url_for('.invoices')) }}
```

Pages stay thin. Put logic in `services.py` and return `Result(success, data, message)`.

---

## Updating an existing app

```bash
pip install -U lombik
lombik update --dry-run    # see what would change
lombik update
lombik migrate "lombik update"   # only if it says models changed
lombik test
```

lombik owns a few framework files in your app (`application/`, `static/lombik/`,
`templates/macros.html`, `tests/conftest.py`) and remembers how they looked when it
wrote them (`.lombik/manifest.json`, commit it). On update:

- **Files you never edited** are replaced with the new version.
- **Files you edited** are kept. If lombik changed them too, the new version is written
  next to yours as `<file>.lombik-new` for you to merge.
- **New files** are added. Files you deleted stay deleted.

Your models, pages, templates and config are yours and aren't touched, apart from small
listed additions a release needs (5.0.1 adds `User.api_token_hash`). Apps made with 5.0
have no manifest; `update` then compares against the 5.0.0 files.

## Databases

`DATABASE_URL` accepts `sqlite:///…`, `postgres://…`, `postgresql://…`,
`mysql://…` and `mariadb://…`. The right driver is selected automatically
(psycopg 3 / PyMySQL). Locally it falls back to `dev.db`. Constraint names are
fixed, so migrations made on SQLite apply cleanly to Postgres and MySQL. Choices
are stored as strings, not database enums, so changing them never needs a
tricky migration.

## Security

- **Forms:** CSRF on every form and HTMX request (the token is sent as a header automatically).
- **Headers:** strict Content-Security-Policy (everything is served from your
  domain), X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, and
  HSTS in production.
- **Sessions:** signed cookies (HttpOnly, SameSite=Lax, Secure in production)
  that work with any number of workers. Changing a password logs out every
  other session.
- **Rate limits:** every page has a default limit per user or IP (300 a minute),
  login and password pages much stricter ones, and the JSON API a limit per token
  (120 a minute). Too many requests get a 429 "Slow down" page, or JSON with
  `retry_after` from the API. See "Rate limits and caching".
- **Login:** account lockout, timing-safe checks and generic errors, so nobody
  can probe which emails have accounts.
- **Password reset:** tokens are random, single use, expire after 30 minutes,
  and only their SHA-256 is stored.
- **Redirects and exports:** `?next=` only allows same-site paths. CSV exports
  neutralise spreadsheet formulas.
- **Production:** refuses to start without `SECRET_KEY` and `DATABASE_URL`.
  `ProxyFix` is set through `TRUSTED_PROXIES`.
- **Errors:** unhandled exceptions are stored (`lombik errors`) and never shown to users.

Using a CDN or analytics? Allow it in `CONTENT_SECURITY_POLICY` (`config.py` or `.env`).

## Rate limits and caching

```python
from application.decorators import rate_limit, cached_page
from application.extensions import cache

@reports_bp.post("/export")
@login_required
@rate_limit("5 per minute")          # per user, or per IP when logged out; per="ip" to always use the IP
def export(): ...

@core_bp.get("/pricing")
@cached_page(300)                    # public pages: served from the cache for 5 minutes
def pricing(): ...

@cache.memoize(600)                  # any function, cached per argument
def team_stats(team_id): ...

cache.delete_memoized(team_stats, team.id)   # clear it when the data changes
```

`@cached_page` only caches for visitors who aren't logged in, and only successful
GET requests, so nobody ever sees someone else's page. Each visitor still gets
their own CSRF token, so forms on a cached page keep working. For data that
belongs to one user, cache the function with `@cache.memoize` instead.

Change the defaults in `.env`: `RATELIMIT_DEFAULT=300 per minute`,
`API_RATELIMIT=120 per minute`, `CACHE_SECONDS=300`. Caching is off in tests.

**Redis is optional.** Without it, rate limits and the cache are kept in memory,
which is right for development and fine for a single server. In memory, though,
each worker keeps its own counts and cache, and both reset on restart. To share
them across workers and servers:

```bash
lombik add redis          # adds the redis package, a Redis service in docker-compose.yml and REDIS_URL
lombik new shop --redis   # or start with it
```

Then set `REDIS_URL` (your host's Redis add-on, or `docker compose up` runs one).
If Redis goes down, the app keeps working: rate limits fall back to memory, and
cached functions simply run uncached.

## Deploying

```bash
docker compose up --build     # app + the database you picked, migrations run on start
```

The `Dockerfile` runs `flask db upgrade` and then gunicorn as a non-root user,
which works on Railway, Render, Fly and similar hosts. Set `SECRET_KEY` and
`DATABASE_URL`. The `Procfile` covers Heroku-style hosts. Optionally set
`REDIS_URL` (`lombik add redis`) so rate limits and the cache are shared by
every worker and server.

## Upgrading from 4.x

Version 5 is a rewrite. Here's what changed:

- **Web UI:** the web admin panel, web terminal and themes are gone. Use the
  terminal commands instead. Charts are now `<bar-chart>`, `<line-chart>` and
  `<donut-chart>` with simple JSON data.
- **Styling:** templates no longer ship Tailwind classes, and the `<dropdown>`
  tag is now `<drop-down>`.
- **Commands:** `lombik createapp` still works and is an alias of `lombik new`.
  `lombik db -m` is now `lombik migrate`.

MIT licensed. Contributions welcome.
