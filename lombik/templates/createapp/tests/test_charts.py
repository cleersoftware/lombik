from datetime import timedelta

from application.charts import chart, count_by, per_day, per_month, sum_by
from application.utils import utc_now
from db import db
from models import User


def test_per_day_fills_zeros(app, user):
    data = per_day(User, days=7)
    assert len(data) == 7
    assert list(data.values())[-1] == 1  # the user created today
    assert sum(data.values()) == 1


def test_per_day_sums_and_skips_old_rows(app, user):
    user.created_at = utc_now() - timedelta(days=30)
    db.session.commit()
    assert sum(per_day(User, days=7).values()) == 0
    assert sum(per_day(User, value=User.failed_login_attempts).values()) == 0
    assert len(per_month(User, months=3)) == 3


def test_count_and_sum_by(app, user, admin):
    assert count_by(User.role) == {"user": 1, "admin": 1}
    assert sum_by(User.role, User.failed_login_attempts) == {"user": 0.0, "admin": 0.0}


def test_chart_markup_is_escaped():
    html = str(chart("bar", {"<b>": 1}, unit="pal", height=200))
    assert html.startswith("<bar-chart ")
    assert "&lt;b&gt;" in html and 'unit="pal"' in html and 'height="200"' in html
