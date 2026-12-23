"""Generate a real app, build features with the CLI, then run the app's own tests."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

LOMBIK = [sys.executable, "-m", "lombik.cli"]


def run(args, cwd, input=None):
    env = os.environ.copy()
    env.pop("APP_ENV", None)
    result = subprocess.run(args, cwd=cwd, input=input, capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    base = tmp_path_factory.mktemp("apps")
    run(LOMBIK + ["new", "shop", "--db", "mysql"], base)
    return base / "shop"


def test_new_app_layout(project):
    for path in ("app.py", "config.py", ".env", ".env.example", "dev.db", "migrations/env.py",
                 "static/lombik/lombik.js", "static/lombik/htmx.min.js"):
        assert (project / path).exists(), path
    assert "PyMySQL" in (project / "requirements.txt").read_text()
    assert "mysql:8" in (project / "docker-compose.yml").read_text()
    assert "SECRET_KEY=" in (project / ".env").read_text()


def test_build_features_and_run_app_tests(project):
    run(LOMBIK + ["scaffold", "category", "name:str!", "--admin"], project)
    run(LOMBIK + ["scaffold", "product", "name:str!", "sku:str:40:unique", "price:decimal",
                  "status:enum:draft,live", "active:bool", "launch:date", "meta:json",
                  "notes:text", "category:ref", "--api"], project)
    run(LOMBIK + ["scaffold", "node", "label:str", "parent:ref:node", "--public"], project)
    run(LOMBIK + ["model", "tag", "name:str!"], project)
    run(LOMBIK + ["relate", "product", "tag", "many-to-many"], project)
    run(LOMBIK + ["relate", "user", "product", "--as", "owner"], project)
    run(LOMBIK + ["migrate", "tags and owners"], project)
    run(LOMBIK + ["crud", "tag", "--public", "--api"], project)
    run(LOMBIK + ["crud", "category", "--api"], project)   # adds an API next to existing admin pages
    assert (project / "blueprints" / "categories" / "api.py").exists()
    assert "categories_api_bp" in (project / "blueprints" / "categories" / "__init__.py").read_text()
    run(LOMBIK + ["module", "billing"], project)
    run(LOMBIK + ["page", "billing", "invoices"], project)

    # --noui: an API with no pages, templates or menu link
    run(LOMBIK + ["scaffold", "gadget", "name:str!", "size:int", "--api", "--noui"], project)
    assert not (project / "templates" / "gadgets").exists()
    assert not (project / "blueprints" / "gadgets" / "pages.py").exists()
    assert "gadgets_bp" not in (project / "templates" / "base.html").read_text()
    # ...then pages added later, next to the API that's already there
    run(LOMBIK + ["scaffold", "part", "label:str!", "--api", "--no-ui"], project)
    api_before = (project / "blueprints" / "parts" / "api.py").read_text()
    run(LOMBIK + ["crud", "part"], project)
    assert (project / "templates" / "parts" / "index.html").exists()
    assert (project / "blueprints" / "parts" / "api.py").read_text() == api_before
    assert "parts_bp = Blueprint" in (project / "blueprints" / "parts" / "__init__.py").read_text()
    # --noui without --api is just the model and its migration
    run(LOMBIK + ["scaffold", "widget", "name:str", "--noui"], project)
    assert (project / "models" / "widgets.py").exists() and not (project / "blueprints" / "widgets").exists()

    run(LOMBIK + ["seed", "category", "3"], project)
    run(LOMBIK + ["seed", "product", "10"], project)
    assert "products" in run(LOMBIK + ["stats"], project)
    routes = run(LOMBIK + ["routes"], project)
    assert "/billing/invoices" in routes and "/products/<id>/edit" in routes
    assert "/api/products/<id>" in routes and "/api/categories/" in routes
    assert "/api/gadgets/<id>" in routes and "/gadgets/" not in routes.replace("/api/gadgets/", "")
    assert "/parts/<id>/edit" in routes and "/api/parts/" in routes

    base = (project / "templates" / "base.html").read_text()
    assert "products_bp.index" in base and "billing_bp.index" in base and "parts_bp.index" in base

    output = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], project)
    assert "failed" not in output and "error" not in output.lower(), output


def test_admin_commands(project):
    run(LOMBIK + ["superuser", "--email", "o@example.com", "--username", "owner"], project,
        input="a long enough pass\na long enough pass\n")
    assert "o@example.com" in run(LOMBIK + ["users"], project)
    run(LOMBIK + ["users", "role", "o@example.com", "admin"], project)
    assert "admin" in run(LOMBIK + ["users"], project)
    run(LOMBIK + ["errors", "clear"], project)
    out = run(LOMBIK + ["users", "token", "o@example.com"], project)
    assert "lk_" in out
    run(LOMBIK + ["users", "token", "o@example.com", "--revoke"], project)


def test_rejects_bad_input(project):
    env = os.environ.copy()
    bad = subprocess.run(LOMBIK + ["model", "thing", "x:nope"], cwd=project, capture_output=True, text=True, env=env)
    assert bad.returncode != 0 and "Unknown type" in bad.stderr
    bad = subprocess.run(LOMBIK + ["module", "auth"], cwd=project, capture_output=True, text=True, env=env)
    assert bad.returncode != 0
    bad = subprocess.run(LOMBIK + ["crud", "nothing"], cwd=project, capture_output=True, text=True, env=env)
    assert bad.returncode != 0 and "No model" in bad.stderr


def test_destroy_undoes_a_scaffold(project):
    run(LOMBIK + ["scaffold", "crate", "label:str!", "weight:int"], project)
    assert (project / "blueprints" / "crates").exists()

    # pages only: the model stays
    run(LOMBIK + ["destroy", "crate", "--keep-model", "--yes"], project)
    assert not (project / "blueprints" / "crates").exists()
    assert (project / "models" / "crates.py").exists()
    assert "crates_bp.index" not in (project / "templates" / "base.html").read_text()

    # bring the pages back, then remove everything
    run(LOMBIK + ["crud", "crate"], project)
    run(LOMBIK + ["destroy", "crate", "--yes"], project)
    for path in ("blueprints/crates", "templates/crates", "tests/test_crates.py", "models/crates.py"):
        assert not (project / path).exists(), path
    assert "Crate" not in (project / "models" / "__init__.py").read_text()
    run(LOMBIK + ["migrate", "remove crates"], project)
    assert "/crates/" not in run(LOMBIK + ["routes"], project)


def test_destroy_refuses_when_other_models_depend_on_it(project):
    env = os.environ.copy()
    # products have a category_id foreign key to categories
    bad = subprocess.run(LOMBIK + ["destroy", "category", "--yes"], cwd=project, capture_output=True, text=True, env=env)
    assert bad.returncode != 0 and "foreign key" in bad.stderr
    bad = subprocess.run(LOMBIK + ["destroy", "user", "--yes"], cwd=project, capture_output=True, text=True, env=env)
    assert bad.returncode != 0 and "part of lombik" in bad.stderr


def test_add_redis_is_optional_and_idempotent(project):
    run(LOMBIK + ["add", "redis", "--no-install"], project)
    compose = (project / "docker-compose.yml").read_text()
    assert "redis:7-alpine" in compose and "REDIS_URL: redis://redis:6379/0" in compose
    assert "redis>=" in (project / "requirements.txt").read_text()
    assert "Redis is already set up" in run(LOMBIK + ["add", "redis", "--no-install"], project)
    assert compose == (project / "docker-compose.yml").read_text()
