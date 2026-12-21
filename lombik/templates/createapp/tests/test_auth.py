from application import mail
from db import db
from models import User

from conftest import PASSWORD, log_in


def test_register_logs_in(client, app):
    response = client.post("/auth/register", data={
        "username": "zed", "email": "Zed@Example.com", "password": PASSWORD,
    })
    assert response.status_code == 302
    assert User.query.filter_by(email="zed@example.com").one()
    assert client.get("/auth/account").status_code == 200


def test_register_rejects_weak_password(client):
    response = client.post("/auth/register", data={"username": "zed", "email": "z@example.com", "password": "short"})
    assert response.status_code == 200
    assert b"at least" in response.data
    assert User.query.count() == 0


def test_register_can_be_disabled(client, app):
    app.config["ALLOW_REGISTRATION"] = False
    assert client.get("/auth/register").status_code == 404


def test_login_and_logout(client, user):
    assert log_in(client, user.email).status_code == 302
    assert client.get("/auth/account").status_code == 200
    client.post("/auth/logout")
    assert client.get("/auth/account").status_code == 302


def test_wrong_password_is_generic(client, user):
    response = log_in(client, user.email, "wrong password!!")
    assert b"Invalid email or password" in response.data
    response = log_in(client, "nobody@example.com", "wrong password!!")
    assert b"Invalid email or password" in response.data


def test_lockout_after_failed_attempts(client, user):
    for _ in range(5):
        log_in(client, user.email, "wrong password!!")
    response = log_in(client, user.email)  # right password, but locked
    assert b"Too many attempts" in response.data


def test_next_param_cannot_redirect_offsite(client, user):
    response = client.post("/auth/login?next=//evil.example", data={"email": user.email, "password": PASSWORD})
    assert response.headers["Location"] == "/"
    response = client.post("/auth/login?next=/auth/account", data={"email": user.email, "password": PASSWORD})
    assert response.headers["Location"] == "/auth/account"


def test_password_reset_flow(client, user):
    client.post("/auth/forgot-password", data={"email": user.email})
    assert len(mail.outbox) == 1
    link = mail.outbox[0]["html"].split('href="')[1].split('"')[0]
    path = link.replace("http://localhost", "")

    assert client.get(path).status_code == 200
    new_password = "a brand new password"
    assert client.post(path, data={"password": new_password}).status_code == 302
    assert log_in(client, user.email, new_password).status_code == 302
    # the link only works once
    assert client.get(path).status_code == 302


def test_forgot_password_does_not_reveal_accounts(client):
    response = client.post("/auth/forgot-password", data={"email": "ghost@example.com"}, follow_redirects=True)
    assert b"If that account exists" in response.data
    assert mail.outbox == []


def test_password_change_logs_out_other_sessions(app, user):
    first, second = app.test_client(), app.test_client()
    log_in(first, user.email)
    log_in(second, user.email)
    response = first.post("/auth/account/password", data={
        "current_password": PASSWORD, "new_password": "another long password",
    })
    assert response.status_code == 302
    assert first.get("/auth/account").status_code == 200   # this session continues
    assert second.get("/auth/account").status_code == 302  # the other one is out


def test_delete_account(auth_client, user):
    response = auth_client.post("/auth/account/delete", data={"password": PASSWORD})
    assert response.status_code == 302
    assert db.session.get(User, user.id).status == "deleted"
    assert auth_client.get("/auth/account").status_code == 302
