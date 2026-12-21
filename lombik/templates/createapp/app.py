from flask import Flask
from dotenv import load_dotenv

load_dotenv()

import config  # noqa: E402
import models  # noqa: E402,F401  (registers every model with SQLAlchemy)
from application import commands, errors, extensions, filters, hooks, modules  # noqa: E402


def create_app(env=None):
    app = Flask(__name__)
    config.load(app, env)

    extensions.register(app)
    hooks.register(app)
    errors.register(app)
    filters.register(app)
    commands.register(app)
    modules.register(app)

    return app


app = create_app()
