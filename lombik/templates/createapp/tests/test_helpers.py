import pytest
from werkzeug.datastructures import MultiDict

from application.forms import CheckboxField, Form, InputField, SelectField, unique
from application.responses import csv_response
from config import database_url
from models import User


def test_database_url_normalisation():
    assert database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert database_url("mysql://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert database_url("mariadb://u:p@h/db") == "mysql+pymysql://u:p@h/db"
    assert database_url("sqlite:///x.db") == "sqlite:///x.db"
    assert database_url("").startswith("sqlite:///")


def make_form():
    return Form([
        InputField("name", required=True, max_length=5),
        InputField("age", type="number"),
        InputField("price", type="number", step="any"),
        InputField("born", type="date"),
        SelectField("color", choices=["red", "blue"]),
        CheckboxField("active"),
    ])


def test_form_coerces_and_validates(app):
    with app.test_request_context():
        form = make_form().bind(MultiDict({"name": "Ann", "age": "41", "price": "9.5", "born": "1990-05-01",
                                           "color": "red", "active": "1"}))
        assert form.validate()
        data = form.data
        assert data["age"] == 41 and data["price"] == 9.5 and data["active"] is True
        assert data["born"].year == 1990


@pytest.mark.parametrize("values,field", [
    ({"name": ""}, "name"),
    ({"name": "toolong"}, "name"),
    ({"name": "a", "age": "x"}, "age"),
    ({"name": "a", "color": "green"}, "color"),
    ({"name": "a", "born": "nope"}, "born"),
])
def test_form_errors(app, values, field):
    with app.test_request_context():
        form = make_form().bind(MultiDict(values))
        assert not form.validate()
        assert field in form.errors


def test_unique_validator(app, user):
    with app.test_request_context():
        form = Form([InputField("email", validators=[unique(User, "email")])]).bind(MultiDict({"email": user.email}))
        assert not form.validate()
        form = Form([InputField("email", validators=[unique(User, "email", user)])]).bind(MultiDict({"email": user.email}))
        assert form.validate()


def test_csv_escapes_formulas(app):
    with app.test_request_context():
        response = csv_response([{"a": "=1+1", "b": "ok"}], ["a", "b"])
        body = response.get_data(as_text=True)
    assert "'=1+1" in body
