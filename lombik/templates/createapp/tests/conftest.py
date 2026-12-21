import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["APP_ENV"] = "test"

from app import create_app  # noqa: E402
from application import mail  # noqa: E402
from db import db  # noqa: E402

PASSWORD = "correct horse battery"


@pytest.fixture
def app():
    app = create_app("test")
    with app.app_context():
        db.create_all()
        mail.outbox.clear()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    from application.auth import create_user

    return create_user("ann", "ann@example.com", PASSWORD).data["user"]


@pytest.fixture
def admin(app):
    from application.auth import create_user

    return create_user("boss", "boss@example.com", PASSWORD, role="admin").data["user"]


def log_in(client, email, password=PASSWORD):
    return client.post("/auth/login", data={"email": email, "password": password})


@pytest.fixture
def auth_client(client, user):
    """A test client that is logged in as a normal user."""
    log_in(client, user.email)
    return client


@pytest.fixture
def api_headers(user):
    """Headers with a personal API token for a normal user."""
    from application.api import issue_token

    return {"Authorization": f"Bearer {issue_token(user)}"}


@pytest.fixture
def admin_api_headers(admin):
    from application.api import issue_token

    return {"Authorization": f"Bearer {issue_token(admin)}"}


@pytest.fixture
def admin_client(client, admin):
    log_in(client, admin.email)
    return client
