from flask import render_template

from . import core_bp


@core_bp.get("/")
def home():
    return render_template("core/home.html")
