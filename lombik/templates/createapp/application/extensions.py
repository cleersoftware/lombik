from flask import g
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from db import db, migrate

csrf = CSRFProtect()


def _rate_limit_key():
    user = getattr(g, "user", None)
    return f"user:{user.id}" if user else get_remote_address()


limiter = Limiter(key_func=_rate_limit_key)


def register(app):
    proxies = app.config["TRUSTED_PROXIES"]
    if proxies:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies, x_host=proxies, x_prefix=proxies)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
