"""Rate limits (default, per view, API) and caching (memoize, cached_page)."""
from flask import Blueprint, g
from flask_wtf.csrf import generate_csrf

from app import create_app
from application.decorators import cached_page, rate_limit
from application.extensions import cache, limit_api_blueprint
from db import db


def make_app(**settings):
    app = create_app("test", **settings)
    with app.app_context():
        db.create_all()
    return app


def test_every_page_has_a_default_limit():
    app = make_app(RATELIMIT_ENABLED=True, RATELIMIT_DEFAULT="2 per minute")
    client = app.test_client()
    assert [client.get("/").status_code for _ in range(2)] == [200, 200]
    response = client.get("/")
    assert response.status_code == 429
    assert b"Slow down" in response.data and int(response.headers["Retry-After"]) > 0
    # static files are never limited
    assert {client.get("/static/robots.txt").status_code for _ in range(5)} == {200}


def test_rate_limit_decorator():
    app = make_app(RATELIMIT_ENABLED=True)

    @app.get("/export")
    @rate_limit("1 per minute")
    def export():
        return "ok"

    client = app.test_client()
    assert client.get("/export").status_code == 200
    assert client.get("/export").status_code == 429


def test_api_is_limited_per_token_with_json():
    bp = Blueprint("limit_test_api", __name__, url_prefix="/api/limit-test")
    bp.get("/")(lambda: {"ok": True})
    limit_api_blueprint(bp)
    app = make_app(RATELIMIT_ENABLED=True, API_RATELIMIT="2 per minute")
    app.register_blueprint(bp)
    client = app.test_client()
    one, two = {"Authorization": "Bearer lk_one"}, {"Authorization": "Bearer lk_two"}
    assert [client.get("/api/limit-test/", headers=one).status_code for _ in range(2)] == [200, 200]
    blocked = client.get("/api/limit-test/", headers=one)
    assert blocked.status_code == 429 and blocked.json["error"] == "Too many requests"
    assert blocked.json["retry_after"] > 0
    assert client.get("/api/limit-test/", headers=two).status_code == 200  # another token, its own count


def test_memoize():
    app = make_app(CACHE_TYPE="SimpleCache")
    calls = []

    @cache.memoize(60)
    def slow_square(n):
        calls.append(n)
        return n * n

    with app.app_context():
        assert slow_square(4) == 16 and slow_square(4) == 16 and calls == [4]
        cache.delete_memoized(slow_square, 4)
        assert slow_square(4) == 16 and calls == [4, 4]


def test_cached_page_is_public_only_and_keeps_csrf_per_visitor(user):
    app = make_app(CACHE_TYPE="SimpleCache", WTF_CSRF_ENABLED=True)
    renders = []

    @app.get("/public")
    @cached_page(60)
    def public():
        renders.append(1)
        return f"<p>{len(renders)}</p><meta name='csrf-token' content='{generate_csrf()}'>"

    first, second = app.test_client(), app.test_client()
    a, b = first.get("/public").get_data(as_text=True), second.get("/public").get_data(as_text=True)
    assert len(renders) == 1 and "<p>1</p>" in a and "<p>1</p>" in b
    token = lambda html: html.split("content='")[1].split("'")[0]
    assert token(a) != token(b)  # each visitor gets their own token
    with second.session_transaction() as s:
        assert s.get("csrf_token")  # ...and it's the one in their session

    # logged-in users always get a fresh page
    with app.test_request_context():
        g.user = user
        public()
    assert len(renders) == 2
