from flask import Blueprint

from application.api import api_token_required, form_input, issue_token, revoke_token, to_dict
from application.forms import CheckboxField, Form, InputField


def make_app_with_api(app):
    bp = Blueprint("probe_api_bp", __name__, url_prefix="/api/probe")

    @bp.get("/")
    @api_token_required
    def me():
        from flask import g
        return {"user": g.user.email}

    @bp.get("/admin")
    @api_token_required(admin=True)
    def admin_only():
        return {"ok": True}

    @bp.post("/echo")
    @api_token_required
    def echo():
        form = Form([InputField("name", required=True), InputField("n", type="number"), CheckboxField("on")]).bind(form_input())
        if not form.validate():
            return {"errors": form.errors}, 422
        return form.data

    app.register_blueprint(bp)
    return app.test_client()


def test_token_auth(app, user, api_headers):
    client = make_app_with_api(app)
    assert client.get("/api/probe/").status_code == 401
    assert client.get("/api/probe/", headers={"Authorization": "Bearer lk_wrong"}).status_code == 401
    assert client.get("/api/probe/", headers=api_headers).json == {"user": user.email}
    assert client.get("/api/probe/admin", headers=api_headers).status_code == 403
    revoke_token(user)
    assert client.get("/api/probe/", headers=api_headers).status_code == 401


def test_new_token_replaces_old(app, user):
    client = make_app_with_api(app)
    old = issue_token(user)
    new = issue_token(user)
    assert client.get("/api/probe/", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    assert client.get("/api/probe/", headers={"Authorization": f"Bearer {new}"}).status_code == 200


def test_json_body_is_validated_by_forms(app, api_headers):
    client = make_app_with_api(app)
    ok = client.post("/api/probe/echo", json={"name": "Ann", "n": 3, "on": True}, headers=api_headers)
    assert ok.json == {"name": "Ann", "n": 3, "on": True}
    bad = client.post("/api/probe/echo", json={"n": "x"}, headers=api_headers)
    assert bad.status_code == 422 and set(bad.json["errors"]) == {"name", "n"}


def test_api_errors_are_json(client):
    response = client.get("/api/nothing-here")
    assert response.status_code == 404 and "error" in response.json


def test_to_dict_serialises(app, user):
    data = to_dict(user, ["id", "email", "created_at"])
    assert data["email"] == user.email and "T" in data["created_at"]
