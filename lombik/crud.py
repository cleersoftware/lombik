"""`lombik crud <model>`: generate list/search/sort/CSV/detail/create/edit/delete for a model.

It imports your app and reads the real SQLAlchemy model, so column types,
foreign keys, choices and relationships are all picked up.
"""
import json
from pathlib import Path

import click

from .generate import TEMPLATES, add_nav_link
from .naming import plural, title, to_snake
from .project import find_model, load_app

SKIP = {"id", "created_at", "updated_at"}
SENSITIVE = {"password", "password_hash", "reset_token_hash", "reset_token_expires_at",
             "failed_login_attempts", "locked_until", "delete_at", "api_key", "secret", "token"}


def _kind(column):
    from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, Float, Integer, Numeric, String, Text, Time

    t = column.type
    if column.info.get("choices"):
        return "choice"
    for cls, name in ((Boolean, "bool"), (BigInteger, "int"), (Integer, "int"), (Float, "float"),
                      (Numeric, "decimal"), (DateTime, "datetime"), (Date, "date"), (Time, "time"),
                      (JSON, "json"), (Text, "text"), (String, "str")):
        if isinstance(t, cls):
            if name == "str" and (column.info.get("input") == "email" or "email" in column.name):
                return "email"
            if name == "str" and column.info.get("input") == "url":
                return "url"
            return name
    return "str"


def _required(column):
    return not column.nullable and column.default is None and column.server_default is None


def _hidden(name):
    return name in SKIP or name in SENSITIVE or "token" in name or "password" in name


def inspect_model(model):
    from sqlalchemy import inspect

    mapper = inspect(model)
    fk_relationship = {}
    collections = []
    for rel in mapper.relationships:
        if rel.direction.name == "MANYTOONE" and len(rel.local_columns) == 1:
            fk_relationship[next(iter(rel.local_columns)).key] = rel
        elif rel.uselist:
            collections.append(rel.key)

    fields = []
    for column in model.__table__.columns:
        if column.primary_key or _hidden(column.name):
            continue
        info = {"name": column.key, "kind": _kind(column), "required": _required(column),
                "unique": bool(column.unique), "length": getattr(column.type, "length", None),
                "choices": list(column.info.get("choices") or []), "target": None, "relationship": None,
                "scale": getattr(column.type, "scale", None)}
        if column.foreign_keys:
            rel = fk_relationship.get(column.key)
            if rel is not None:
                info["target"] = rel.mapper.class_.__name__
                info["relationship"] = rel.key
            else:
                info["kind"] = "str"
        if info["kind"] == "bool":
            info["required"] = False
        fields.append(info)
    return fields, collections


def _field_code(f, class_name):
    name, kind = f["name"], f["kind"]
    args = [f'"{name}"', f'"{title(f["relationship"] or name)}"']
    if f["required"]:
        args.append("required=True")
    if f["unique"]:
        args.append(f'validators=[unique({class_name}, "{name}", item)]')

    if f["target"]:
        return "SelectField", f"        SelectField({', '.join(args)}, choices=choices_for({f['target']})),"
    if kind == "choice":
        choices = "[" + ", ".join(json.dumps(c) for c in f["choices"]) + "]"
        return "SelectField", f"        SelectField({', '.join(args)}, choices={choices}),"
    if kind == "bool":
        return "CheckboxField", f"        CheckboxField({', '.join(args)}),"
    if kind == "text":
        return "TextareaField", f"        TextareaField({', '.join(args)}),"
    if kind == "json":
        return "JsonField", f"        JsonField({', '.join(args)}),"
    extra = {
        "int": ['type="number"'],
        "float": ['type="number"', 'step="any"'],
        "decimal": ['type="number"', f'step="{"0." + "0" * ((f["scale"] or 2) - 1) + "1"}"'],
        "date": ['type="date"'], "datetime": ['type="datetime-local"'], "time": ['type="time"'],
        "email": ['type="email"'], "url": ['type="url"'],
    }.get(kind, [])
    if kind in ("str", "email", "url") and f["length"]:
        extra.append(f"max_length={f['length']}")
    return "InputField", f"        InputField({', '.join(args + extra)}),"


def _sample(f):
    kind = f["kind"]
    if kind == "choice":
        return f["choices"][0]
    sample = {
        "bool": "1", "int": "3", "float": "1.5", "decimal": "9.99", "date": "2026-01-02",
        "datetime": "2026-01-02T03:04", "time": "10:30", "json": '{"a": 1}', "text": "Some longer text.",
        "email": "someone@example.com", "url": "https://example.com",
    }.get(kind, "Example")
    return sample[: f["length"]] if f["length"] and kind == "str" else sample


def build(root, model, guard="login", api=False, ui=True):
    class_name = model.__name__
    snake = to_snake(class_name)
    module = plural(snake)
    bp = f"{module}_bp"
    fields, collections = inspect_model(model)
    columns = [c.key for c in model.__table__.columns]

    display = [f["relationship"] or f["name"] for f in fields]
    listed = [f["relationship"] or f["name"] for f in fields if f["kind"] not in ("text", "json")][:6] or display[:6]
    search = [f["name"] for f in fields if f["kind"] in ("str", "text", "email", "url", "choice") and not f["target"]]
    sort = "-created_at" if "created_at" in columns else columns[0]
    order = "created_at.desc()" if "created_at" in columns else f"{columns[0]}.asc()"

    used, field_lines = {"Form"}, []
    related_models = set()
    for f in fields:
        cls, line = _field_code(f, class_name)
        used.add(cls)
        field_lines.append(line)
        if f["unique"]:
            used.add("unique")
        if f["target"]:
            related_models.add(f["target"])
    imports = []
    if related_models:
        imports.append("from application.crud import choices_for")
    imports.append("from application.forms import " + ", ".join(sorted(used)))
    model_imports = sorted(related_models | ({class_name} if "unique" in used else set()))
    if model_imports:
        imports.append("from models import " + ", ".join(model_imports))

    guard_import, guard_code = "", ""
    if guard == "login":
        guard_import = "from application.decorators import login_required\n"
        guard_code = (f"\n\n@{bp}.before_request\n@login_required\ndef require_login():\n"
                      f'    """Every page here needs a logged-in user. Remove this to make the module public."""\n')
    elif guard == "admin":
        guard_import = "from application.decorators import admin_required\n"
        guard_code = (f"\n\n@{bp}.before_request\n@admin_required\ndef require_admin():\n"
                      f'    """Only admins and superusers. Swap for @login_required to open it to every user."""\n')
    else:
        guard_code = "\n"

    related = ""
    for key in collections:
        related += (f'\n<section>\n    <h2>{title(key)}</h2>\n    <ul>\n'
                    f'        {{% for obj in item.{key} %}}<li>{{{{ obj }}}}</li>{{% else %}}<li class="muted">None yet.</li>{{% endfor %}}\n'
                    f'    </ul>\n</section>\n')

    tokens = {
        "__CLASS__": class_name, "__MODULE__": module, "__BP__": bp, "__VAR__": snake,
        "__TITLE__": title(snake), "__LOWER__": title(snake).lower(),
        "__PLURAL_TITLE__": title(module), "__PLURAL_LOWER__": title(module).lower(),
        "__COLUMNS__": ", ".join(json.dumps(c) for c in listed),
        "__DETAILS__": ", ".join(json.dumps(c) for c in display),
        "__SEARCH__": ", ".join(json.dumps(c) for c in search),
        "__SORT__": sort, "__ORDER__": order,
        "__GUARD_IMPORT__": guard_import, "__GUARD__": guard_code,
        "__IMPORTS__": "\n".join(imports),
        "__FIELDS__": "\n".join(field_lines) if field_lines else "        # no editable columns yet",
        "__RELATED__": related,
    }

    # tests
    client = {"login": "auth_client", "admin": "admin_client"}.get(guard, "client")
    needs_parent = [f for f in fields if f["target"] and f["required"]]
    sample = {f["name"]: _sample(f) for f in fields if not f["target"]}
    guard_test = ""
    if guard in ("login", "admin"):
        guard_test = (f"\n\ndef test_needs_login(client):\n"
                      f'    assert client.get(f"{{URL}}/").status_code == 302\n')
    if guard == "admin":
        guard_test += (f"\n\ndef test_needs_admin(auth_client):\n"
                       f'    assert auth_client.get(f"{{URL}}/").status_code == 403\n')
    skip = ""
    if needs_parent:
        names = ", ".join(sorted({f["target"] for f in needs_parent}))
        skip = (f"    import pytest\n\n    pytest.skip(\"Create a {names} first, then fill in DATA "
                f"(and remove this line).\")\n")
    required = [f for f in fields if f["required"] and f["kind"] != "bool" and not f["target"]]
    invalid_test = ""
    if required:
        invalid_test = (f"\n\ndef test_invalid_form_is_rejected({client}):\n"
                        f'    response = {client}.post(f"{{URL}}/new", data={{}})\n'
                        f"    assert response.status_code == 422\n"
                        f"    assert {class_name}.query.count() == 0\n")
    test_tokens = {
        "__CLIENT__": client, "__SAMPLE__": json.dumps(sample, indent=4).replace("\n}", ",\n}") if sample else "{}",
        "__GUARD_TEST__": guard_test, "__SKIP__": skip, "__INVALID_TEST__": invalid_test,
    }

    def render(template, extra=None):
        text = (TEMPLATES / "crud" / template).read_text(encoding="utf-8")
        for key, value in {**tokens, **(extra or {})}.items():
            text = text.replace(key, value)
        return text

    api_bp = f"{module}_api_bp"
    init = "from flask import Blueprint\n\n"
    if ui:
        init += f'{bp} = Blueprint("{bp}", __name__)\n'
    if api:
        init += f'{api_bp} = Blueprint("{api_bp}", __name__, url_prefix="/api/{module}")\n'
    files = {f"blueprints/{module}/__init__.py": init}
    if ui or api:
        files[f"blueprints/{module}/forms.py"] = render("forms.py.tpl")  # the API validates with it too
    if ui:
        files.update({
            f"blueprints/{module}/pages.py": render("pages.py.tpl"),
            f"templates/{module}/index.html": render("index.html.tpl"),
            f"templates/{module}/detail.html": render("detail.html.tpl"),
            f"templates/{module}/form.html": render("form.html.tpl"),
            f"tests/test_{module}.py": render("test.py.tpl", test_tokens),
        })
    if api:
        headers = "admin_api_headers" if guard == "admin" else "api_headers"
        api_fields = ["id"] + [f["name"] for f in fields] + [c for c in ("created_at", "updated_at") if c in columns]
        api_invalid = ""
        if required:
            api_invalid = (f"\n\ndef test_invalid_input_is_rejected({headers}, client):\n"
                           f'    response = client.post(f"{{URL}}/", json={{}}, headers={headers})\n'
                           f"    assert response.status_code == 422\n"
                           f'    assert "fields" in response.json\n')
        extra = {"__API_BP__": api_bp, "__API_FIELDS__": ", ".join(json.dumps(c) for c in api_fields),
                 "__API_ADMIN__": "(admin=True)" if guard == "admin" else "",
                 "__HEADERS__": headers, "__INVALID_TEST__": api_invalid}
        api_code = render("api.py.tpl", extra)
        if not ui:
            api_code = api_code.replace("from .pages import SEARCH\n",
                                        "\nSEARCH = [" + tokens["__SEARCH__"] + "]  # searched with ?q=\n")
        files[f"blueprints/{module}/api.py"] = api_code
        files[f"tests/test_{module}_api.py"] = render("test_api.py.tpl", {**test_tokens, **extra})
    return module, files


def generate(root, name, guard="login", nav=True, force=False, api=False, ui=True):
    if not ui and not api:
        raise click.ClickException("Nothing to generate: --noui needs --api (or use `lombik model` for just the model).")
    if api and not (Path(root) / "application" / "api.py").exists():
        raise click.ClickException("This app predates --api. Run `lombik update` first to add application/api.py.")
    _, db = load_app(root)
    model = find_model(db, name)
    if model is None:
        raise click.ClickException(f"No model called {name}. Create it with: lombik model {name} title:str!")
    module, files = build(root, model, guard, api=api, ui=ui)
    root = Path(root)
    init_rel = f"blueprints/{module}/__init__.py"
    if (root / init_rel).exists() and not force:
        # The module exists: add only what's missing (an API next to pages, or pages next to an API),
        # leaving every file that's already there untouched.
        missing = {k: v for k, v in files.items() if k != init_rel and not (root / k).exists()}
        if not missing:
            raise click.ClickException(f"blueprints/{module} already exists (use --force to overwrite).")
        init = root / init_rel
        text = init.read_text(encoding="utf-8")
        added = [l for l in files[init_rel].splitlines() if "= Blueprint(" in l and l.split(" =")[0] not in text]
        if added:
            init.write_text(text.rstrip("\n") + "\n" + "\n".join(added) + "\n", encoding="utf-8")
        files = missing
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if nav and ui and f"blueprints/{module}/pages.py" in files:
        add_nav_link(root, f"{module}_bp.index", title(module), guard=guard if guard != "public" else None)
    return module, list(files)
