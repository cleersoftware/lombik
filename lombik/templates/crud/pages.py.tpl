from flask import render_template, request, url_for

from application.crud import remove, save
__GUARD_IMPORT__from application.flash import Flash
from application.listing import listing, search
from application.responses import csv_response, htmx, is_htmx, redirect_to
from db import db
from models import __CLASS__

from . import __BP__
from .forms import __VAR___form

COLUMNS = [__COLUMNS__]  # shown in the list and the CSV export
DETAILS = [__DETAILS__]  # shown on the detail page
SEARCH = [__SEARCH__]  # searched with ?q=
SORTABLE = __CLASS__.__table__.columns.keys()
__GUARD__

@__BP__.get("/")
def index():
    page = listing(__CLASS__.query, SEARCH, default_sort="__SORT__")
    return render_template("__MODULE__/index.html", page=page, columns=COLUMNS, sortable=SORTABLE)


@__BP__.get("/export.csv")
def export():
    rows = search(__CLASS__.query, SEARCH).order_by(__CLASS__.__ORDER__)
    return csv_response(rows.yield_per(500), ["id"] + COLUMNS, "__MODULE__.csv")


@__BP__.route("/new", methods=["GET", "POST"])
def create():
    form = __VAR___form()
    if form.submitted():
        item = form.populate(__CLASS__())
        ok, error = save(item)
        if ok:
            Flash.ok("__TITLE__ created.")
            return redirect_to(url_for(".detail", id=item.id))
        form.error = error
    status = 422 if request.method == "POST" else 200
    return render_template("__MODULE__/form.html", form=form, item=None), status


@__BP__.get("/<id>")
def detail(id):
    item = db.get_or_404(__CLASS__, id)
    return render_template("__MODULE__/detail.html", item=item, fields=DETAILS)


@__BP__.route("/<id>/edit", methods=["GET", "POST"])
def edit(id):
    item = db.get_or_404(__CLASS__, id)
    form = __VAR___form(item)
    if form.submitted():
        form.populate(item)
        ok, error = save(item)
        if ok:
            Flash.ok("__TITLE__ saved.")
            return redirect_to(url_for(".detail", id=item.id))
        form.error = error
    status = 422 if request.method == "POST" else 200
    return render_template("__MODULE__/form.html", form=form, item=item), status


@__BP__.route("/<id>/delete", methods=["POST", "DELETE"])
def delete(id):
    item = db.get_or_404(__CLASS__, id)
    ok, error = remove(item)
    if is_htmx() and request.method == "DELETE":
        # Inline delete from the list: an empty 200 removes the row.
        return htmx(toast="__TITLE__ deleted." if ok else error, kind="ok" if ok else "error", status=200 if ok else 409)
    if not ok:
        Flash.error(error)
        return redirect_to(url_for(".detail", id=id))
    Flash.ok("__TITLE__ deleted.")
    return redirect_to(url_for(".index"))
