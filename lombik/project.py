"""Finding the project, running its flask commands and loading its models."""
import importlib
import os
import subprocess
import sys
from pathlib import Path

import click


def find_root(start=None):
    """Walk up from the current folder to the app (the folder with app.py + blueprints/)."""
    here = Path(start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / "app.py").is_file() and (folder / "blueprints").is_dir():
            return folder
    raise click.ClickException("No lombik app here. Run this inside your project (the folder with app.py).")


def flask_env(root):
    env = os.environ.copy()
    env["FLASK_APP"] = "app.py"
    env.setdefault("PYTHONPATH", str(root))
    return env


def run_flask(args, root=None, check=False, quiet=False):
    root = root or find_root()
    result = subprocess.run(
        [sys.executable, "-m", "flask", *args],
        cwd=root,
        env=flask_env(root),
        capture_output=quiet,
        text=True,
    )
    if check and result.returncode != 0:
        if quiet:
            click.echo((result.stdout or "") + (result.stderr or ""), err=True)
        raise click.ClickException(f"`flask {' '.join(args)}` failed.")
    return result


def load_app(root):
    """Import the user's app in this process so we can look at its models."""
    root = str(root)
    os.chdir(root)
    if root not in sys.path:
        sys.path.insert(0, root)
    os.environ.setdefault("APP_ENV", "development")
    for name in list(sys.modules):
        if name in ("app", "config", "db", "models") or name.startswith(("models.", "application", "blueprints")):
            del sys.modules[name]
    module = importlib.import_module("app")
    db = importlib.import_module("db").db
    return module.app, db


def find_model(db, name):
    from .naming import singular, to_camel, to_snake

    wanted = {name, to_camel(singular(to_snake(name))), to_snake(name)}
    for mapper in db.Model.registry.mappers:
        model = mapper.class_
        table = getattr(model, "__tablename__", None)
        if model.__name__ in wanted or table in wanted:
            return model
    return None
