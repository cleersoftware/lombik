from flask import render_template

from . import __MODULE___bp
from . import services


@__MODULE___bp.get("/")
def index():
    return render_template("__MODULE__/index.html", message=services.hello())
