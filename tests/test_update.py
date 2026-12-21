"""lombik update: replaces untouched framework files, never overwrites your edits."""
import json

import pytest

from lombik import generate, update
from lombik.update import NEW_SUFFIX, fingerprint


@pytest.fixture
def app(tmp_path):
    target = tmp_path / "shop"
    generate.create_app(target, "Shop", "sqlite")
    return target


def set_base(app, rel, content, version=None):
    manifest = json.loads((app / ".lombik/manifest.json").read_text())
    (app / "probe").write_text(content)
    manifest["files"][rel] = fingerprint(app / "probe")
    (app / "probe").unlink()
    if version:
        manifest["version"] = version
    (app / ".lombik/manifest.json").write_text(json.dumps(manifest))


def test_fresh_app_is_up_to_date(app):
    assert (app / ".lombik/manifest.json").exists()
    report = update.run(app)
    assert not report.changed and not report.kept


def test_untouched_file_is_replaced(app):
    (app / "application/utils.py").write_text("OLD\n")
    set_base(app, "application/utils.py", "OLD\n")          # the user never edited it
    report = update.run(app)
    assert report.updated == ["application/utils.py"]
    assert "def utc_now" in (app / "application/utils.py").read_text()


def test_edited_file_is_kept_and_new_version_saved_next_to_it(app):
    (app / "application/mail.py").write_text("MINE\n")
    set_base(app, "application/mail.py", "OLD\n")           # lombik changed it, and so did the user
    report = update.run(app)
    assert report.conflicts == ["application/mail.py"]
    assert (app / "application/mail.py").read_text() == "MINE\n"
    assert "def send_email" in (app / ("application/mail.py" + NEW_SUFFIX)).read_text()
    # once handed over, the next update leaves the user's merge alone
    assert update.run(app).kept == ["application/mail.py"]


def test_new_files_are_added_and_deleted_files_stay_deleted(app):
    (app / "application/api.py").unlink()
    manifest = json.loads((app / ".lombik/manifest.json").read_text())
    del manifest["files"]["application/api.py"]
    (app / ".lombik/manifest.json").write_text(json.dumps(manifest))
    (app / "static/lombik/charts.js").unlink()               # deleted on purpose
    report = update.run(app)
    assert report.added == ["application/api.py"]
    assert report.skipped_deleted == ["static/lombik/charts.js"]
    assert not (app / "static/lombik/charts.js").exists()


def test_dry_run_writes_nothing(app):
    (app / "application/utils.py").write_text("OLD\n")
    set_base(app, "application/utils.py", "OLD\n")
    report = update.run(app, apply=False)
    assert report.updated == ["application/utils.py"]
    assert (app / "application/utils.py").read_text() == "OLD\n"


def test_upgrade_from_5_0_adds_the_token_column(app):
    users = app / "models/users.py"
    users.write_text(users.read_text().replace("    api_token_hash = db.Column(db.String(64), unique=True, index=True)\n", ""))
    set_base(app, "application/utils.py", (app / "application/utils.py").read_text(), version="5.0.0")
    report = update.run(app)
    assert report.model_changes and "api_token_hash" in users.read_text()
    assert update.run(app).model_changes == []              # only once


def test_apps_without_a_manifest_use_the_5_0_baseline(app):
    (app / ".lombik/manifest.json").unlink()
    report = update.run(app)
    assert report.assumed_baseline and report.from_version == "5.0.0"
    assert (app / ".lombik/manifest.json").exists()
    # every file that changed since 5.0.0 is identical to 5.1 here, so nothing conflicts
    assert report.conflicts == []
