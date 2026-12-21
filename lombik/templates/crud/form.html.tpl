{% extends "base.html" %}
{% from "macros.html" import render_form %}
{% block title %}{% if item %}Edit {{ item }}{% else %}New __LOWER__{% endif %}{% endblock %}
{% block content %}
<h1>{% if item %}Edit {{ item }}{% else %}New __LOWER__{% endif %}</h1>
{{ render_form(form, cancel=url_for('.detail', id=item.id) if item else url_for('.index')) }}
{% endblock %}
