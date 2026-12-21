"""Parse field specs like `title:str!`, `price:decimal`, `status:enum:draft,live`, `owner:ref:user`."""
import re
from dataclasses import dataclass, field

import click

TYPES = {
    "str": "str", "string": "str", "text": "text", "int": "int", "integer": "int", "bigint": "bigint",
    "float": "float", "decimal": "decimal", "money": "decimal", "bool": "bool", "boolean": "bool",
    "date": "date", "datetime": "datetime", "time": "time", "json": "json", "email": "email",
    "url": "url", "enum": "enum", "ref": "ref", "belongs_to": "ref",
}
MODIFIERS = {"required", "unique", "index"}

HELP = """\b
Field types:
  name:str        short text (name:str:100 sets the length)
  body:text       long text
  count:int       integer          big:bigint
  ratio:float     float            price:decimal   (12,2 by default)
  done:bool       checkbox
  due:date        date             at:datetime     time:time
  meta:json       JSON
  email:email     text with email validation       site:url
  status:enum:draft,live,archived  a fixed list of choices
  category:ref    link to the Category model (adds category_id)
  owner:ref:user  link to another model under a different name
Modifiers: add ! for required (title:str!), :unique, :index"""


@dataclass
class Field:
    name: str
    kind: str
    required: bool = False
    unique: bool = False
    index: bool = False
    length: int | None = None
    precision: tuple[int, int] = (12, 2)
    choices: list[str] = field(default_factory=list)
    target: str | None = None  # for refs: the model name

    @property
    def column(self):
        return f"{self.name}_id" if self.kind == "ref" else self.name


def parse(spec):
    required = "!" in spec
    parts = [p for p in spec.replace("!", "").split(":")]
    name = parts[0].strip()
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", name):
        raise click.BadParameter(f"{name!r} is not a valid field name (use lower_snake_case).")
    if name in ("id", "created_at", "updated_at"):
        raise click.BadParameter(f"{name} is added automatically.")
    kind = TYPES.get(parts[1].lower() if len(parts) > 1 and parts[1] else "str")
    if kind is None:
        raise click.BadParameter(f"Unknown type {parts[1]!r} in {spec!r}.\n\n{HELP}")

    f = Field(name=name, kind=kind, required=required)
    for extra in parts[2:]:
        extra = extra.strip()
        if not extra:
            continue
        if extra in MODIFIERS:
            setattr(f, extra, True)
        elif kind == "enum" and not f.choices:
            f.choices = [c.strip() for c in extra.split(",") if c.strip()]
        elif kind == "ref" and not f.target:
            f.target = extra
        elif kind in ("str", "email", "url") and extra.isdigit():
            f.length = int(extra)
        elif kind == "decimal" and re.fullmatch(r"\d+,\d+", extra):
            a, b = extra.split(",")
            f.precision = (int(a), int(b))
        else:
            raise click.BadParameter(f"Don't know what {extra!r} means in {spec!r}.\n\n{HELP}")
    if kind == "enum" and not f.choices:
        raise click.BadParameter(f"{spec!r}: list the choices, e.g. status:enum:draft,live")
    if kind == "ref" and not f.target:
        f.target = name
    return f


def column_code(f, table):
    """Python source for a db.Column (refs are handled by the model generator)."""
    args, kwargs = [], []
    if f.kind in ("str", "email", "url"):
        args.append(f"db.String({f.length or (500 if f.kind == 'url' else 255)})")
    elif f.kind == "enum":
        args.append(f"db.String({max(20, max(len(c) for c in f.choices))})")
    else:
        args.append({
            "text": "db.Text", "int": "db.Integer", "bigint": "db.BigInteger", "float": "db.Float",
            "decimal": f"db.Numeric({f.precision[0]}, {f.precision[1]})", "bool": "db.Boolean",
            "date": "db.Date", "datetime": "db.DateTime(timezone=True)", "time": "db.Time", "json": "db.JSON",
        }[f.kind])

    if f.kind == "bool":
        kwargs += ["nullable=False", "default=False"]
    elif f.kind == "enum":
        kwargs += ["nullable=False", f'default="{f.choices[0]}"']
    elif f.required:
        kwargs.append("nullable=False")
    if f.unique:
        kwargs.append("unique=True")
    if f.index:
        kwargs.append("index=True")
    if f.kind == "enum":
        kwargs.append("info={\"choices\": (" + ", ".join(f'"{c}"' for c in f.choices) + ",)}")
    elif f.kind in ("email", "url"):
        kwargs.append(f'info={{"input": "{f.kind}"}}')
    return f"    {f.name} = db.Column({', '.join(args + kwargs)})"
