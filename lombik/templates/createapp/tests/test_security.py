from app import create_app
from conftest import log_in


def test_security_headers(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_csrf_is_enforced():
    app = create_app("test")
    app.config["WTF_CSRF_ENABLED"] = True
    with app.app_context():
        response = app.test_client().post("/auth/login", data={"email": "a@b.co", "password": "x"})
    assert response.status_code == 400


def test_session_cookie_flags(client, user):
    response = log_in(client, user.email)
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_htmx_errors_become_toasts(client):
    response = client.get("/does-not-exist", headers={"HX-Request": "true"})
    assert response.status_code == 404
    assert "toast" in response.headers["HX-Trigger"]


def test_health(client):
    assert client.get("/health").json["ok"] is True


def test_production_requires_secrets(monkeypatch):
    import pytest

    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app("production")


def test_unhandled_errors_are_logged_not_leaked(app):
    from models import Error

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internals")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert b"secret internals" not in response.data
    assert Error.query.one().message == "secret internals"
