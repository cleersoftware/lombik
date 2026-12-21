"""Jinja filters: {{ item.created_at | datetime }}, {{ 1234567 | number }} ..."""
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import g
from markupsafe import Markup

from application.utils import ensure_tz_aware, utc_now


def _local(dt):
    dt = ensure_tz_aware(dt)
    tz = getattr(g.get("user"), "timezone", None) or "UTC"
    try:
        return dt.astimezone(ZoneInfo(tz))
    except ZoneInfoNotFoundError:
        return dt


def datetime_filter(dt, fmt="%Y-%m-%d %H:%M"):
    return _local(dt).strftime(fmt) if isinstance(dt, datetime) else ("" if dt is None else dt)


def date_filter(dt, fmt="%Y-%m-%d"):
    if isinstance(dt, datetime):
        return _local(dt).strftime(fmt)
    return dt.strftime(fmt) if isinstance(dt, date) else ("" if dt is None else dt)


def timesince(dt):
    if not isinstance(dt, datetime):
        return ""
    seconds = int((utc_now() - ensure_tz_aware(dt)).total_seconds())
    future = seconds < 0
    seconds = abs(seconds)
    for unit, size in (("year", 31536000), ("month", 2592000), ("week", 604800), ("day", 86400),
                       ("hour", 3600), ("minute", 60)):
        if seconds >= size:
            n = seconds // size
            text = f"{n} {unit}{'s' if n != 1 else ''}"
            return f"in {text}" if future else f"{text} ago"
    return "just now"


def number(value, decimals=0):
    try:
        return f"{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return value


def compact(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return value
    for suffix, size in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(value) >= size:
            return f"{value / size:.1f}".rstrip("0").rstrip(".") + suffix
    return f"{value:g}"


def label(name):
    """"created_at" -> "Created at"."""
    name = name[:-3] if name.endswith("_id") else name
    return name.replace("_", " ").capitalize()


def display(value):
    """Human-friendly rendering of any column value (used by generated CRUD)."""
    if value is None or value == "":
        return Markup('<span class="muted">—</span>')
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, datetime):
        return datetime_filter(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (Decimal, float)):
        return number(value, 2)
    if isinstance(value, (list, tuple)) and not isinstance(value, str):
        return ", ".join(str(v) for v in value)
    text = str(value)
    return text if len(text) <= 120 else text[:117] + "…"


def register(app):
    app.add_template_filter(datetime_filter, "datetime")
    app.add_template_filter(date_filter, "date")
    app.add_template_filter(timesince)
    app.add_template_filter(number)
    app.add_template_filter(compact)
    app.add_template_filter(label)
    app.add_template_filter(display)
