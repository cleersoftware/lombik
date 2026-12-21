"""`lombik destroy <model>`: undo a scaffold.

Removes the pages, templates and tests that `scaffold` / `crud` wrote, the menu
link, and (unless --keep-model) the model file, its import and the
relationships other models have to it. The database table is only dropped when
you run the migration it tells you about, so you can review it first.
"""
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import click

from .generate import NAV_MARKER, model_names, read_model_meta, resolve_model_file

PROTECTED = {"User", "Error"}


@dataclass
class Plan:
    class_name: str
    table: str
    module: str
    remove: list[Path] = field(default_factory=list)     # files and folders to delete
    edits: list[tuple[Path, str]] = field(default_factory=list)  # (file, description)
    blockers: list[str] = field(default_factory=list)    # reasons we should not continue

    @property
    def empty(self):
        return not self.remove and not self.edits


def _nav_line(root, module):
    base = root / "templates" / "base.html"
    if not base.exists():
        return None
    for line in base.read_text(encoding="utf-8").splitlines():
        if f"url_for('{module}_bp.index')" in line:
            return line
    return None


def _relationship_lines(path, class_name):
    """Lines in another model that point back at the class being removed."""
    pattern = re.compile(rf'^\s+\w+\s*=\s*db\.relationship\(\s*["\']{re.escape(class_name)}["\']')
    return [line for line in path.read_text(encoding="utf-8").splitlines() if pattern.match(line)]


def plan(root, name, keep_model=False):
    root = Path(root)
    class_name, table, _ = model_names(name)
    model_file = resolve_model_file(root, name)
    if model_file:
        meta = read_model_meta(model_file)
        class_name, table = meta["class"] or class_name, meta["table"] or table
    module = table
    p = Plan(class_name, table, module)

    if class_name in PROTECTED:
        p.blockers.append(f"{class_name} is part of lombik itself and can't be destroyed.")
        return p

    for path in (root / "blueprints" / module, root / "templates" / module,
                 root / "tests" / f"test_{module}.py", root / "tests" / f"test_{module}_api.py"):
        if path.exists():
            p.remove.append(path)
    if _nav_line(root, module):
        p.edits.append((root / "templates" / "base.html", "remove the menu link"))

    if keep_model:
        return p
    if not model_file:
        if p.empty:
            p.blockers.append(f"Nothing to destroy: no model or pages called {name}.")
        return p

    p.remove.append(model_file)
    init = root / "models" / "__init__.py"
    if init.exists() and re.search(rf"^from \.{re.escape(model_file.stem)} import ", init.read_text(encoding="utf-8"), re.M):
        p.edits.append((init, f"remove the import of {class_name}"))

    for other in sorted((root / "models").glob("*.py")):
        if other in (model_file, init):
            continue
        text = other.read_text(encoding="utf-8")
        if re.search(rf'ForeignKey\(\s*["\']{re.escape(table)}\.', text):
            p.blockers.append(f"models/{other.name} has a foreign key to {table}. Remove or change that column first.")
        elif _relationship_lines(other, class_name):
            p.edits.append((other, f"remove its relationship to {class_name}"))
    return p


def apply(root, p):
    root = Path(root)
    for path in p.remove:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    for path, _ in p.edits:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        if path.name == "base.html":
            nav = _nav_line(root, p.module)
            lines = [line for line in lines if line != nav]
        elif path.name == "__init__.py" and path.parent.name == "models":
            stem = [f for f in p.remove if f.suffix == ".py" and f.parent.name == "models"][0].stem
            lines = [line for line in lines if not line.startswith(f"from .{stem} import ")]
        else:
            drop = set(_relationship_lines(path, p.class_name))
            lines = [line for line in lines if line not in drop]
        path.write_text("\n".join(lines) + ("\n" if text.endswith("\n") else ""), encoding="utf-8")


def describe(root, p):
    root = Path(root)
    out = []
    for path in p.remove:
        out.append(click.style("  delete  ", fg="red") + str(path.relative_to(root)) + ("/" if path.is_dir() else ""))
    for path, what in p.edits:
        out.append(click.style("  edit    ", fg="yellow") + f"{path.relative_to(root)}: {what}")
    return "\n".join(out)


__all__ = ["plan", "apply", "describe", "NAV_MARKER"]
