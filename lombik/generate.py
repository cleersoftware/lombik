"""File generators: new app, models, relationships, modules and pages."""
import re
import secrets
import shutil
from pathlib import Path

import click

from .fields import column_code
from .naming import plural, singular, title, to_camel, to_snake

TEMPLATES = Path(__file__).parent / "templates"
APP_TEMPLATE = TEMPLATES / "createapp"
MODULE_TEMPLATE = TEMPLATES / "module"
RESERVED = {"core", "auth", "application", "models", "static", "templates", "tests", "migrations",
            "blueprints", "config", "db", "app", "flask", "lombik"}
NAV_MARKER = "<!-- LOMBIK:NAV -->"

DRIVERS = {
    "sqlite": "",
    "postgres": "psycopg[binary]>=3.2",
    "mysql": "PyMySQL>=1.1\ncryptography>=42",
}

COMPOSE = {
    "postgres": """services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: app
    volumes:
      - dbdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 3s
      retries: 20

  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://app:app@db:5432/app
      SECRET_KEY: ${SECRET_KEY:?Set SECRET_KEY in .env}
      TRUSTED_PROXIES: "0"
    depends_on:
      db:
        condition: service_healthy

volumes:
  dbdata:
""",
    "mysql": """services:
  db:
    image: mysql:8.4
    environment:
      MYSQL_DATABASE: app
      MYSQL_USER: app
      MYSQL_PASSWORD: app
      MYSQL_ROOT_PASSWORD: root
    volumes:
      - dbdata:/var/lib/mysql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost", "-uapp", "-papp"]
      interval: 3s
      retries: 30

  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: mysql://app:app@db:3306/app
      SECRET_KEY: ${SECRET_KEY:?Set SECRET_KEY in .env}
      TRUSTED_PROXIES: "0"
    depends_on:
      db:
        condition: service_healthy

volumes:
  dbdata:
""",
    "sqlite": """services:
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: sqlite:////data/app.db
      SECRET_KEY: ${SECRET_KEY:?Set SECRET_KEY in .env}
      TRUSTED_PROXIES: "0"
    volumes:
      - appdata:/data

volumes:
  appdata:
""",
}

ENV_EXAMPLE = """# Copy to .env and fill in. Every setting is read in config.py.
APP_ENV=development            # development | production | test
APP_NAME={name}
SECRET_KEY=                    # python -c "import secrets; print(secrets.token_urlsafe(64))"

# Empty = SQLite file dev.db. Examples:
#   postgresql://user:pass@host:5432/db     mysql://user:pass@host:3306/db
DATABASE_URL=

# Email: console | smtp | resend
MAIL_BACKEND=console
MAIL_FROM=no-reply@example.com
# MAIL_SERVER=smtp.example.com
# MAIL_PORT=587
# MAIL_USERNAME=
# MAIL_PASSWORD=
# MAIL_USE_TLS=true
# RESEND_API_KEY=

# REDIS_URL=redis://localhost:6379/0   # optional: share rate limits and the cache across workers (lombik add redis)
# RATELIMIT_DEFAULT=300 per minute     # every page, per user or IP
# API_RATELIMIT=120 per minute         # JSON API, per token
# CACHE_SECONDS=300                    # default @cache.memoize timeout
# TRUSTED_PROXIES=1                    # reverse proxies in front of the app (default 1 in production)
# ALLOW_REGISTRATION=true
# SESSION_DAYS=30
"""


def _replace_in(path, old, new):
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(old, new), encoding="utf-8")


# --------------------------------------------------------------------- app
def create_app(target, name, database):
    shutil.copytree(APP_TEMPLATE, target, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", "dev.db*", "migrations", ".pytest_cache", "instance", ".env"))

    driver = DRIVERS[database]
    _replace_in(target / "requirements.txt", "__DB_DRIVER__\n", driver + "\n" if driver else "")
    (target / "docker-compose.yml").write_text(COMPOSE[database], encoding="utf-8")
    _replace_in(target / "static" / "manifest.json", "My app", name)
    _replace_in(target / "README.md", "# My app", f"# {name}")
    (target / ".env.example").write_text(ENV_EXAMPLE.format(name=name), encoding="utf-8")
    from .update import write_manifest

    write_manifest(target)
    (target / ".env").write_text(
        "APP_ENV=development\n"
        f"APP_NAME={name}\n"
        f"SECRET_KEY={secrets.token_urlsafe(64)}\n"
        "DATABASE_URL=\n"
        "MAIL_BACKEND=console\n",
        encoding="utf-8",
    )


# ------------------------------------------------------------------- redis
REDIS_SERVICE = """  redis:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      retries: 20

"""


def add_redis(root):
    """Optional Redis: shared rate limits and cache. Returns the changes made (empty if already set up)."""
    root = Path(root)
    changes = []

    req = root / "requirements.txt"
    text = req.read_text(encoding="utf-8") if req.exists() else ""
    if not re.search(r"^redis\b", text, re.M | re.I):
        req.write_text(text.rstrip("\n") + "\nredis>=5.0\n", encoding="utf-8")
        changes.append("requirements.txt: redis")

    compose = root / "docker-compose.yml"
    if compose.exists():
        text = compose.read_text(encoding="utf-8")
        if "redis:" not in text and text.startswith("services:\n"):
            text = text.replace("services:\n", "services:\n" + REDIS_SERVICE, 1)
            text = re.sub(r"(\n(\s+)TRUSTED_PROXIES: [^\n]*\n)", r"\1\2REDIS_URL: redis://redis:6379/0\n", text, count=1)
            if "    depends_on:\n" in text:
                text = text.replace("    depends_on:\n", "    depends_on:\n      redis:\n        condition: service_healthy\n", 1)
            else:
                text = text.replace("    volumes:\n      - appdata", "    depends_on:\n      redis:\n"
                                    "        condition: service_healthy\n    volumes:\n      - appdata", 1)
            compose.write_text(text, encoding="utf-8")
            changes.append("docker-compose.yml: redis service, REDIS_URL for web")

    example = root / ".env.example"
    if example.exists():
        text = example.read_text(encoding="utf-8")
        if "\nREDIS_URL=" not in text:
            line = "REDIS_URL=redis://localhost:6379/0   # shared rate limits and cache (docker run -p 6379:6379 redis:7-alpine)"
            new = re.sub(r"^# ?REDIS_URL=.*$", line, text, count=1, flags=re.M)
            example.write_text(new if new != text else text.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
            changes.append(".env.example: REDIS_URL")
    return changes


# ------------------------------------------------------------------ models
def models_dir(root):
    return root / "models"


def model_names(name):
    """Return (ClassName, table/file name, snake singular) for any spelling of a model name."""
    snake = singular(to_snake(name))
    return to_camel(snake), plural(snake), snake


def resolve_model_file(root, name):
    """Find the file defining a model by class name, table name, singular or plural."""
    class_name, table, snake = model_names(name)
    folder = models_dir(root)
    for candidate in (table, snake, to_snake(name)):
        path = folder / f"{candidate}.py"
        if path.exists() and f"class {class_name}(" in path.read_text(encoding="utf-8"):
            return path
    for path in sorted(folder.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if re.search(rf"class\s+{class_name}\s*\(", text) or f'__tablename__ = "{table}"' in text:
            return path
    return None


def read_model_meta(path):
    text = path.read_text(encoding="utf-8")
    cls = re.search(r"class\s+(\w+)\s*\((?:db\.)?Model\)", text)
    table = re.search(r'__tablename__\s*=\s*["\']([^"\']+)["\']', text)
    pk = re.search(r"(\w+)\s*=\s*db\.Column\(\s*([^,\n]+)[^\n]*primary_key=True", text)
    return {
        "class": cls.group(1) if cls else None,
        "table": table.group(1) if table else None,
        "pk": pk.group(1) if pk else "id",
        "pk_type": pk.group(2).strip() if pk else "db.String(36)",
    }


def register_model(root, file_stem, class_name):
    init = models_dir(root) / "__init__.py"
    line = f"from .{file_stem} import {class_name}"
    text = init.read_text(encoding="utf-8") if init.exists() else ""
    if line not in text:
        init.write_text(text.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")


def _insert_after_marker(path, marker, code):
    text = path.read_text(encoding="utf-8")
    if marker not in text:
        return False
    text = text.replace(marker, marker + "\n" + code, 1)
    path.write_text(text, encoding="utf-8")
    return True


def _has_attr(path, attr):
    return re.search(rf"^\s+{re.escape(attr)}\s*=", path.read_text(encoding="utf-8"), re.M) is not None


def write_model(root, name, fields):
    class_name, table, snake = model_names(name)
    path = models_dir(root) / f"{table}.py"
    if path.exists():
        raise click.ClickException(f"models/{table}.py already exists.")

    columns, relationships, back_refs = [], [], []
    for f in fields:
        if f.kind != "ref":
            columns.append(column_code(f, table))
            continue
        if singular(to_snake(f.target)) == snake:
            target = {"class": class_name, "table": table, "pk": "id", "pk_type": "db.String(36)"}
            target_file = None
        else:
            target_file = resolve_model_file(root, f.target)
            if not target_file:
                raise click.ClickException(f"{f.name}:ref points to {to_camel(singular(f.target))}, which doesn't exist yet. "
                                           f"Create it first (lombik model {singular(to_snake(f.target))}).")
            target = read_model_meta(target_file)
        nullable = "nullable=False" if f.required else 'ondelete="SET NULL"'
        fk = f'db.ForeignKey("{target["table"]}.{target["pk"]}"' + ("" if f.required else f", {nullable}") + ")"
        columns.append(f"    {f.column} = db.Column({target['pk_type']}, {fk}, "
                       f"{'nullable=False, ' if f.required else ''}index=True)")

        if target_file is None:  # self reference, e.g. parent:ref:category
            children = "children" if f.name == "parent" else f"{plural(snake)}_as_{f.name}"
            relationships.append(
                f'    {f.name} = db.relationship("{class_name}", remote_side="{class_name}.id", '
                f'foreign_keys=[{f.column}], back_populates="{children}")')
            relationships.append(
                f'    {children} = db.relationship("{class_name}", foreign_keys=[{f.column}], back_populates="{f.name}")')
            continue

        back = plural(snake)
        if _has_attr(target_file, back) or any(b[1] == back and b[0] == target_file for b in back_refs):
            back = f"{plural(snake)}_as_{f.name}"
        relationships.append(
            f'    {f.name} = db.relationship("{target["class"]}", foreign_keys=[{f.column}], back_populates="{back}")')
        back_refs.append((target_file, back,
                          f'    {back} = db.relationship("{class_name}", foreign_keys="{class_name}.{f.column}", '
                          f'back_populates="{f.name}")'))

    label = next((f.name for f in fields if f.kind in ("str", "email") ), None)
    str_method = f"        return str(self.{label} or self.id)" if label else "        return str(self.id)"

    body = "\n".join(columns) if columns else "    # name = db.Column(db.String(255), nullable=False)"
    text = f'''from db import db, Model


class {class_name}(Model):
    __tablename__ = "{table}"

{body}
    # <LOMBIK:COLUMNS>
    # </LOMBIK:COLUMNS>

{chr(10).join(relationships) + chr(10) if relationships else ""}    # <LOMBIK:RELATIONSHIPS>
    # </LOMBIK:RELATIONSHIPS>

    def __str__(self):
{str_method}
'''
    path.write_text(text, encoding="utf-8")
    register_model(root, table, class_name)

    for target_file, attr, code in back_refs:
        if not _insert_after_marker(target_file, "# <LOMBIK:RELATIONSHIPS>", code):
            click.echo(f"  ! Add this to {target_file.name} yourself:\n{code}")
    return path, class_name


# ----------------------------------------------------------- relationships
def relate(root, parent_name, child_name, kind="one-to-many", field_name=None):
    parent_file = resolve_model_file(root, parent_name)
    child_file = resolve_model_file(root, child_name)
    if not parent_file or not child_file:
        raise click.ClickException("Both models must exist (lombik model <name>).")
    parent, child = read_model_meta(parent_file), read_model_meta(child_file)
    p_snake, c_snake = to_snake(parent["class"]), to_snake(child["class"])
    field_name = field_name or p_snake

    if kind in ("one-to-many", "one-to-one"):
        column = f"{field_name}_id"
        if _has_attr(child_file, column):
            raise click.ClickException(f"{child['class']}.{column} already exists.")
        unique = ", unique=True" if kind == "one-to-one" else ""
        _insert_after_marker(child_file, "# <LOMBIK:COLUMNS>",
                             f'    {column} = db.Column({parent["pk_type"]}, db.ForeignKey("{parent["table"]}.{parent["pk"]}", '
                             f'ondelete="SET NULL"){unique}, index=True)')
        back = plural(c_snake) if kind == "one-to-many" else c_snake
        if _has_attr(parent_file, back):
            back = f"{back}_as_{field_name}"
        uselist = "" if kind == "one-to-many" else ", uselist=False"
        _insert_after_marker(child_file, "# <LOMBIK:RELATIONSHIPS>",
                             f'    {field_name} = db.relationship("{parent["class"]}", foreign_keys=[{column}], '
                             f'back_populates="{back}")')
        _insert_after_marker(parent_file, "# <LOMBIK:RELATIONSHIPS>",
                             f'    {back} = db.relationship("{child["class"]}", foreign_keys="{child["class"]}.{column}", '
                             f'back_populates="{field_name}"{uselist})')
        return f"{parent['class']}.{back} <-> {child['class']}.{field_name} ({kind})"

    if kind == "many-to-many":
        table = f"{parent['table']}_{child['table']}"
        assoc = models_dir(root) / f"{table}.py"
        left, right = f"{p_snake}_id", f"{c_snake}_id"
        if not assoc.exists():
            assoc.write_text(f'''from db import db

# Link table for {parent["class"]} <-> {child["class"]}
{table} = db.Table(
    "{table}",
    db.Column("{left}", {parent["pk_type"]}, db.ForeignKey("{parent["table"]}.{parent["pk"]}", ondelete="CASCADE"), primary_key=True),
    db.Column("{right}", {child["pk_type"]}, db.ForeignKey("{child["table"]}.{child["pk"]}", ondelete="CASCADE"), primary_key=True),
)
''', encoding="utf-8")
            register_model(root, table, table)
        p_attr, c_attr = plural(c_snake), plural(p_snake)
        _insert_after_marker(parent_file, "# <LOMBIK:RELATIONSHIPS>",
                             f'    {p_attr} = db.relationship("{child["class"]}", secondary="{table}", back_populates="{c_attr}")')
        _insert_after_marker(child_file, "# <LOMBIK:RELATIONSHIPS>",
                             f'    {c_attr} = db.relationship("{parent["class"]}", secondary="{table}", back_populates="{p_attr}")')
        return f"{parent['class']}.{p_attr} <-> {child['class']}.{c_attr} (many-to-many)"

    raise click.ClickException("Type must be one-to-many, one-to-one or many-to-many.")


# ----------------------------------------------------------- modules/pages
def check_module_name(name):
    name = to_snake(name)
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in RESERVED:
        raise click.ClickException(f"'{name}' can't be used as a module name.")
    return name


def add_nav_link(root, endpoint, text, icon="list", guard="login"):
    base = root / "templates" / "base.html"
    if not base.exists() or NAV_MARKER not in base.read_text(encoding="utf-8"):
        click.echo(f"  (No {NAV_MARKER} in templates/base.html, so add a link to {endpoint} yourself.)")
        return
    if f"url_for('{endpoint}')" in base.read_text(encoding="utf-8"):
        return
    link = f'<a href="{{{{ url_for(\'{endpoint}\') }}}}" icon="{icon}">{text}</a>'
    if guard == "login":
        link = f"{{% if current_user %}}{link}{{% endif %}}"
    elif guard == "admin":
        link = f"{{% if current_user and current_user.is_admin %}}{link}{{% endif %}}"
    _replace_in(base, NAV_MARKER, f"{link}\n        {NAV_MARKER}")


def create_module(root, name, nav=True):
    name = check_module_name(name)
    folder = root / "blueprints" / name
    if folder.exists():
        raise click.ClickException(f"blueprints/{name} already exists.")
    tokens = {"__MODULE__": name, "__TITLE__": title(name)}
    for template in MODULE_TEMPLATE.rglob("*.tpl"):
        relative = template.relative_to(MODULE_TEMPLATE).with_suffix("")
        relative = Path(str(relative).replace("__MODULE__", name))
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        text = template.read_text(encoding="utf-8")
        for key, value in tokens.items():
            text = text.replace(key, value)
        target.write_text(text, encoding="utf-8")
    if nav:
        add_nav_link(root, f"{name}_bp.index", title(name), guard=None)
    return name


def create_page(root, module, page):
    module = to_snake(module)
    page = to_snake(page)
    pages = root / "blueprints" / module / "pages.py"
    if not pages.exists():
        raise click.ClickException(f"No module called {module} (create it with: lombik module {module}).")
    text = pages.read_text(encoding="utf-8")
    if re.search(rf"^def {page}\(", text, re.M):
        raise click.ClickException(f"{module}.{page} already exists.")
    if "render_template" not in text.split("\n\n")[0]:
        text = "from flask import render_template\n" + text
    url = page.replace("_", "-")
    text = text.rstrip("\n") + f'''


@{module}_bp.get("/{url}")
def {page}():
    return render_template("{module}/{page}.html")
'''
    pages.write_text(text, encoding="utf-8")
    template = root / "templates" / module / f"{page}.html"
    template.parent.mkdir(parents=True, exist_ok=True)
    if not template.exists():
        template.write_text(f'''{{% extends "base.html" %}}
{{% block title %}}{title(page)}{{% endblock %}}
{{% block content %}}
<h1>{title(page)}</h1>
<p>Edit <code>templates/{module}/{page}.html</code>.</p>
{{% endblock %}}
''', encoding="utf-8")
    return f"/{module}/{url}"
