"""`lombik update`: bring an existing app up to date with the installed lombik.

lombik owns a small set of framework files in every app (application/,
static/lombik/, templates/macros.html, ...). When an app is created, a fingerprint
of each one is stored in .lombik/manifest.json. On update, for each file:

    unchanged by you      -> replaced with the new version
    changed by you        -> kept; if lombik changed it too, the new version is
                             written next to it as <file>.lombik-new for you to merge
    new in lombik         -> added
    deleted by you        -> left deleted

Your models, blueprints, templates, config and data are never touched, except
for small, listed model additions a release needs (e.g. a new column), which
are inserted at the # <LOMBIK:COLUMNS> marker and need a migration.
"""
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

TEMPLATE = Path(__file__).parent / "templates" / "createapp"
BASELINES = Path(__file__).parent / "baselines"
MANIFEST = Path(".lombik") / "manifest.json"
NEW_SUFFIX = ".lombik-new"


def tracked(rel):
    return ((rel.startswith("application/") and rel.endswith(".py"))
            or rel.startswith("static/lombik/")
            or rel in ("templates/macros.html", "templates/errors/error.html", "tests/conftest.py"))


def fingerprint(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def template_files():
    out = {}
    for path in sorted(TEMPLATE.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            rel = path.relative_to(TEMPLATE).as_posix()
            if tracked(rel):
                out[rel] = path
    return out


def write_manifest(root, files=None, version=__version__):
    """Record the framework files of a freshly generated (or updated) app."""
    root = Path(root)
    if files is None:
        files = {rel: fingerprint(root / rel) for rel in template_files() if (root / rel).exists()}
    target = root / MANIFEST
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps({"version": version, "files": dict(sorted(files.items()))}, indent=1) + "\n", encoding="utf-8")


def read_manifest(root):
    path = Path(root) / MANIFEST
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), False
    # Apps created before the manifest existed: assume they started from 5.0.0.
    return json.loads((BASELINES / "5.0.0.json").read_text(encoding="utf-8")), True


# ---- one-off changes a release needs in files the user owns ---------------- #
def _add_api_token_column(root, apply):
    users = Path(root) / "models" / "users.py"
    if not users.exists():
        return None
    text = users.read_text(encoding="utf-8")
    if "api_token_hash" in text or "# <LOMBIK:COLUMNS>" not in text:
        return None
    if apply:
        line = "    api_token_hash = db.Column(db.String(64), unique=True, index=True)"
        users.write_text(text.replace("# <LOMBIK:COLUMNS>", "# <LOMBIK:COLUMNS>\n" + line, 1), encoding="utf-8")
    return "models/users.py: add User.api_token_hash (for --api tokens)"


STEPS = [("5.0.1", _add_api_token_column)]


def _version(v):
    return tuple(int(x) for x in v.split(".")[:3])


@dataclass
class Report:
    from_version: str
    assumed_baseline: bool
    added: list = field(default_factory=list)
    updated: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)
    kept: list = field(default_factory=list)
    skipped_deleted: list = field(default_factory=list)
    model_changes: list = field(default_factory=list)
    requirements: list = field(default_factory=list)

    @property
    def changed(self):
        return bool(self.added or self.updated or self.conflicts or self.model_changes)


def run(root, apply=True):
    root = Path(root)
    manifest, assumed = read_manifest(root)
    base = manifest.get("files", {})
    report = Report(manifest.get("version", "5.0.0"), assumed)
    new_manifest = dict(base)

    for rel, source in template_files().items():
        target = root / rel
        new = fingerprint(source)
        old = base.get(rel)
        if not target.exists():
            if old is None:
                report.added.append(rel)
                if apply:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())
                new_manifest[rel] = new
            else:
                report.skipped_deleted.append(rel)
            continue
        current = fingerprint(target)
        if current == new:
            new_manifest[rel] = new
            continue
        if old is not None and current == old:
            report.updated.append(rel)
            if apply:
                target.write_bytes(source.read_bytes())
            new_manifest[rel] = new
        elif old == new:
            report.kept.append(rel)  # you changed it, lombik didn't
        else:
            report.conflicts.append(rel)
            if apply:
                target.with_name(target.name + NEW_SUFFIX).write_bytes(source.read_bytes())
            new_manifest[rel] = new  # next time, your merged file counts as "changed by you"

    for version, step in STEPS:
        if _version(report.from_version) < _version(version):
            change = step(root, apply)
            if change:
                report.model_changes.append(change)

    have = (root / "requirements.txt").read_text(encoding="utf-8").lower() if (root / "requirements.txt").exists() else ""
    for line in (TEMPLATE / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        name = line.split(">=")[0].split("==")[0].split("[")[0].strip().lower()
        if line and not line.startswith("__") and name not in have:
            report.requirements.append(line)

    if apply:
        write_manifest(root, new_manifest)
    return report
