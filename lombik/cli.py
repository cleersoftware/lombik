"""lombik: build Flask + HTMX apps from the terminal."""
import subprocess
import sys
from pathlib import Path

import click

from . import __version__, generate
from .fields import HELP as FIELD_HELP
from .fields import parse
from .naming import plural, singular, to_snake
from .project import find_root, flask_env, run_flask

PASSTHROUGH = dict(ignore_unknown_options=True, allow_extra_args=True, help_option_names=[])


def ok(message):
    click.echo(click.style("✓ ", fg="green") + message)


def hint(message):
    click.echo(click.style("  " + message, dim=True))


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="lombik")
def cli():
    """Build Flask + HTMX apps from the terminal.

    \b
    Start:     lombik new shop
    Build:     lombik scaffold product name:str! price:decimal category:ref
    Undo:      lombik destroy product
    Run:       lombik run
    Admin:     lombik superuser | users | stats | errors | seed
    """


# ------------------------------------------------------------------ create
@cli.command("new")
@click.argument("name")
@click.option("--db", "database", type=click.Choice(["postgres", "mysql", "sqlite"]), default="postgres",
              show_default=True, help="Production database. Development always uses a local SQLite file.")
@click.option("--no-init", is_flag=True, help="Don't create the database and first migration.")
@click.option("--redis", is_flag=True, help="Add Redis (shared rate limits and cache) to requirements and docker-compose.")
def new(name, database, no_init, redis):
    """Create a new app in folder NAME."""
    target = Path.cwd() / name
    if target.exists():
        raise click.ClickException(f"{name} already exists.")
    app_name = Path(name).name.replace("_", " ").replace("-", " ").title()
    generate.create_app(target, app_name, database)
    ok(f"Created {name}/ ({database} in production, SQLite locally)")
    if redis:
        generate.add_redis(target)
        ok("Redis added: docker compose runs it; locally the app uses memory until you set REDIS_URL in .env")

    if not no_init:
        steps = (["db", "init"], ["db", "migrate", "-m", "initial"], ["db", "upgrade"])
        for step in steps:
            result = run_flask(step, root=target, quiet=True)
            if result.returncode != 0:
                click.echo((result.stderr or result.stdout).strip().splitlines()[-1:] or "", err=True)
                hint("Database setup didn't finish. Install the requirements, then run: lombik migrate")
                break
        else:
            ok("Database ready (dev.db + migrations/)")

    click.echo(f"""
Next:
  cd {name}
  pip install -r requirements-dev.txt
  lombik superuser
  lombik run

Then build something:
  lombik scaffold task title:str! done:bool due:date
""")


cli.add_command(new, "createapp")  # old name still works


@cli.group()
def add():
    """Add an optional service to an existing app."""


@add.command("redis")
@click.option("--no-install", is_flag=True, help="Only change the files, don't pip install redis.")
def add_redis(no_install):
    """Share rate limits and the cache across workers and servers.

    Without Redis everything still works: rate limits and the cache live in memory, per worker.
    """
    root = find_root()
    changes = generate.add_redis(root)
    for change in changes:
        ok(change)
    if not changes:
        ok("Redis is already set up")
    if not no_install:
        result = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "redis>=5.0"], capture_output=True, text=True)
        if result.returncode == 0:
            ok("Installed the redis package")
        else:
            hint("Couldn't pip install redis here. Run: pip install -r requirements.txt")
    hint("Production: docker compose up runs Redis for you, or set REDIS_URL from your host's Redis add-on.\n"
         "  Locally (optional): docker run -p 6379:6379 redis:7-alpine, then REDIS_URL=redis://localhost:6379/0 in .env")


@cli.command()
@click.option("-p", "--port", default=5000, show_default=True)
@click.option("--host", default="127.0.0.1", show_default=True)
def run(port, host):
    """Run the development server (auto reload + debugger)."""
    run_flask(["run", "--debug", "--port", str(port), "--host", host])


# ------------------------------------------------------------------ models
@cli.command(epilog=FIELD_HELP)
@click.argument("name")
@click.argument("fields", nargs=-1)
def model(name, fields):
    """Create a model:  lombik model product name:str! price:decimal

    Run `lombik migrate` afterwards (or use `lombik scaffold` to do it all)."""
    root = find_root()
    path, class_name = generate.write_model(root, name, [parse(f) for f in fields])
    ok(f"{class_name} in {path.relative_to(root)}")
    hint("Next: lombik migrate   (then lombik crud " + to_snake(class_name) + " for pages)")


@cli.command(epilog=FIELD_HELP)
@click.argument("name")
@click.argument("fields", nargs=-1)
@click.option("--public", "guard", flag_value="public", help="No login needed.")
@click.option("--admin", "guard", flag_value="admin", help="Admins and superusers only.")
@click.option("--no-nav", is_flag=True, help="Don't add a link to the menu.")
@click.option("--no-migrate", is_flag=True, help="Write files only.")
@click.option("--api", is_flag=True, help="Also generate a JSON API at /api/<module>/ (token auth).")
@click.option("--noui", "--no-ui", "noui", is_flag=True, help="No pages, templates or menu link: model, migration (and the API with --api).")
def scaffold(name, fields, guard, no_nav, no_migrate, api, noui):
    """Model + migration + full CRUD pages in one go.

    \b
    lombik scaffold task title:str! done:bool due:date
    lombik scaffold product name:str! price:decimal category:ref --admin
    lombik scaffold part name:str! sku:str:unique --api --noui    (JSON API only)
    """
    from . import crud

    root = find_root()
    path, class_name = generate.write_model(root, name, [parse(f) for f in fields])
    ok(f"Model {class_name} ({path.relative_to(root)})")
    if noui and not api:
        ok("No pages (--noui)")
        if not no_migrate:
            _migrate(root, f"add {plural(to_snake(class_name))}")
        hint("Add pages or an API later: lombik crud " + to_snake(class_name) + " [--api] [--noui]")
        return
    module, files = crud.generate(root, class_name, guard=guard or "login", nav=not no_nav, api=api, ui=not noui)
    if not noui:
        ok(f"Pages at /{module}/ ({len(files)} files, tests included)")
    if api:
        ok(f"JSON API at /api/{module}/  (token: lombik users token <email>)")
    if not no_migrate:
        _migrate(root, f"add {plural(to_snake(class_name))}")
    hint("Try: lombik seed " + to_snake(class_name) + " 20   then   lombik run")


@cli.command()
@click.argument("name")
@click.option("--public", "guard", flag_value="public", help="No login needed.")
@click.option("--admin", "guard", flag_value="admin", help="Admins and superusers only.")
@click.option("--no-nav", is_flag=True, help="Don't add a link to the menu.")
@click.option("--force", is_flag=True, help="Overwrite an existing module.")
@click.option("--api", is_flag=True, help="Also generate a JSON API (adds it to existing pages if they exist).")
@click.option("--noui", "--no-ui", "noui", is_flag=True, help="JSON API only, no pages (use with --api).")
def crud(name, guard, no_nav, force, api, noui):
    """List / search / sort / CSV / create / edit / delete pages for an existing model.

    Run it on a model that has only an API to add the pages, or with --api on
    one that has only pages to add the API. Existing files are left alone.
    """
    from . import crud as crud_generator

    root = find_root()
    module, files = crud_generator.generate(root, name, guard=guard or "login", nav=not no_nav, force=force,
                                            api=api, ui=not noui)
    parts = ([f"Pages at /{module}/"] if not noui else []) + ([f"JSON API at /api/{module}/"] if api else [])
    ok(" and ".join(parts))
    for f in files:
        hint(f)


@cli.command()
@click.argument("parent")
@click.argument("child")
@click.argument("kind", required=False, default="one-to-many",
                type=click.Choice(["one-to-many", "one-to-one", "many-to-many"]))
@click.option("--as", "field", help="Name of the link on the child, e.g. --as owner gives owner_id.")
def relate(parent, child, kind, field):
    """Link two existing models.

    \b
    lombik relate customer order                 a customer has many orders
    lombik relate user profile one-to-one
    lombik relate post tag many-to-many
    lombik relate user task --as assignee        task.assignee_id -> users
    """
    root = find_root()
    ok(generate.relate(root, parent, child, kind, field))
    hint("Next: lombik migrate")


@cli.command()
@click.argument("name")
@click.option("--keep-model", is_flag=True, help="Remove only the pages; keep the model and its table.")
@click.option("-y", "--yes", is_flag=True, help="Don't ask for confirmation.")
def destroy(name, keep_model, yes):
    """Undo a scaffold: pages, templates, tests, menu link and the model.

    \b
    lombik destroy part                 everything scaffold created
    lombik destroy part --keep-model    only the pages (lombik crud part brings them back)

    The table is dropped only when you run the migration shown at the end.
    """
    from . import destroy as d

    root = find_root()
    p = d.plan(root, name, keep_model=keep_model)
    if p.blockers:
        raise click.ClickException("\n".join(p.blockers))
    if p.empty:
        raise click.ClickException(f"Nothing to destroy for {name}.")
    click.echo(d.describe(root, p))
    if not yes:
        click.confirm("Go ahead?", abort=True)
    d.apply(root, p)
    ok(f"Destroyed {p.class_name if not keep_model else p.module + ' pages'}")
    if not keep_model:
        hint(f'Review, then drop the table with: lombik migrate "remove {p.table}"')


# --------------------------------------------------------------- structure
@cli.command()
@click.argument("name")
@click.option("--no-nav", is_flag=True, help="Don't add a link to the menu.")
def module(name, no_nav):
    """Create an empty module (blueprint + page + template)."""
    root = find_root()
    name = generate.create_module(root, name, nav=not no_nav)
    ok(f"Module {name} at /{name}/")


@cli.command()
@click.argument("module")
@click.argument("name")
def page(module, name):
    """Add a page to a module:  lombik page billing invoices"""
    root = find_root()
    url = generate.create_page(root, module, name)
    ok(f"Page at {url}")


@cli.command()
@click.option("--dry-run", is_flag=True, help="Show what would change without writing anything.")
def update(dry_run):
    """Update this app's framework files to the installed lombik version.

    Files you never edited are replaced. Files you edited are kept; if lombik
    changed them too, the new version is saved next to them as <file>.lombik-new.
    """
    from . import __version__
    from . import update as up

    root = find_root()
    report = up.run(root, apply=not dry_run)
    verb = "Would" if dry_run else ""
    click.echo(f"lombik {report.from_version} -> {__version__}"
               + (" (no manifest found, assuming the app started from 5.0.0)" if report.assumed_baseline else ""))
    for label, items, colour in (("added", report.added, "green"), ("updated", report.updated, "green"),
                                 ("kept (your changes)", report.kept, None), ("left deleted", report.skipped_deleted, None)):
        for rel in items:
            click.echo(click.style(f"  {label:<20}", fg=colour) + rel)
    for rel in report.conflicts:
        click.echo(click.style("  merge needed        ", fg="yellow") + f"{rel}  (new version in {rel}{up.NEW_SUFFIX})")
    for change in report.model_changes:
        click.echo(click.style("  model               ", fg="cyan") + change)
    if report.requirements:
        hint("Add to requirements.txt: " + ", ".join(report.requirements))
    if not report.changed:
        ok("Already up to date.")
        return
    if dry_run:
        hint(f"{verb} change the files above. Run without --dry-run to apply.")
        return
    ok("Updated.")
    if report.model_changes:
        hint('Models changed: run lombik migrate "lombik update"')
    if report.conflicts:
        hint(f"Merge each *{up.NEW_SUFFIX} file into yours, then delete it.")
    hint("Then run: lombik test")


# ---------------------------------------------------------------- database
def _migrate(root, message):
    result = run_flask(["db", "migrate", "-m", message], root=root, quiet=True)
    output = (result.stdout or "") + (result.stderr or "")
    if result.returncode != 0:
        click.echo(output, err=True)
        raise click.ClickException("Migration failed. Fix the error above, then run: lombik migrate")
    if "No changes in schema detected" in output:
        hint("No model changes found.")
        return
    run_flask(["db", "upgrade"], root=root, check=True, quiet=True)
    ok(f"Migrated: {message}")


@cli.command()
@click.argument("message", required=False, default="update")
def migrate(message):
    """Create a migration from your model changes and apply it."""
    _migrate(find_root(), message)


@cli.command()
def upgrade():
    """Apply pending migrations (what production runs on deploy)."""
    run_flask(["db", "upgrade"], check=True)


@cli.command()
def rollback():
    """Undo the last migration."""
    run_flask(["db", "downgrade"], check=True)


# ---------------------------------------------- admin (runs inside the app)
def _passthrough(name, doc):
    @cli.command(name, context_settings=PASSTHROUGH, help=doc, add_help_option=False)
    @click.argument("args", nargs=-1, type=click.UNPROCESSED)
    def command(args):
        sys.exit(run_flask([name, *args]).returncode)

    return command


_passthrough("superuser", "Create a superuser account.")
_passthrough("users", "List users. Subcommands: role, status, password, purge.")
_passthrough("stats", "Rows per table, users and recent errors.")
_passthrough("errors", "Recent errors. Subcommands: show <id>, clear.")
_passthrough("seed", "Insert fake rows:  lombik seed product 50")
_passthrough("routes", "List every URL in the app.")
_passthrough("shell", "Python shell with the app loaded.")


@cli.command(context_settings=PASSTHROUGH, add_help_option=False)
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
def test(args):
    """Run the test suite (extra arguments go to pytest)."""
    root = find_root()
    sys.exit(subprocess.run([sys.executable, "-m", "pytest", *args], cwd=root, env=flask_env(root)).returncode)


if __name__ == "__main__":
    cli()
