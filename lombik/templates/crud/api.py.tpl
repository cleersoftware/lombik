"""JSON API for __PLURAL_LOWER__: /api/__MODULE__/

Authenticate with a personal token:  lombik users token you@example.com
    curl -H "Authorization: Bearer lk_..." http://127.0.0.1:5000/api/__MODULE__/
"""
from application.api import api_token_required, error, form_input, to_dict
from application.crud import remove, save
from application.extensions import csrf
from application.listing import listing
from db import db
from models import __CLASS__

from . import __API_BP__
from .forms import __VAR___form
from .pages import SEARCH

FIELDS = [__API_FIELDS__]

# Token auth only (no cookies), so cross-site request forgery doesn't apply here.
csrf.exempt(__API_BP__)


@__API_BP__.before_request
@api_token_required__API_ADMIN__
def require_token():
    """Every endpoint here needs `Authorization: Bearer <token>`."""


@__API_BP__.get("/")
def index():
    """?q=search  &sort=field or -field  &page=2"""
    page = listing(__CLASS__.query, SEARCH, default_sort="__SORT__")
    return {"items": [to_dict(item, FIELDS) for item in page.items],
            "page": page.page, "pages": page.pages, "total": page.total}


@__API_BP__.get("/<id>")
def show(id):
    return to_dict(db.get_or_404(__CLASS__, id), FIELDS)


@__API_BP__.post("/")
def create():
    form = __VAR___form()
    if not form.bind(form_input()).validate():
        return error("Invalid data.", 422, form.errors)
    item = form.populate(__CLASS__())
    ok, message = save(item)
    if not ok:
        return error(message, 409)
    return to_dict(item, FIELDS), 201


@__API_BP__.patch("/<id>")
def update(id):
    """Send only the fields you want to change."""
    item = db.get_or_404(__CLASS__, id)
    form = __VAR___form(item)
    if not form.bind(form_input(form)).validate():
        return error("Invalid data.", 422, form.errors)
    form.populate(item)
    ok, message = save(item)
    if not ok:
        return error(message, 409)
    return to_dict(item, FIELDS)


@__API_BP__.delete("/<id>")
def delete(id):
    ok, message = remove(db.get_or_404(__CLASS__, id))
    if not ok:
        return error(message, 409)
    return "", 204
