{% extends "base.html" %}
{% from "macros.html" import sort_link, pagination %}
{% block title %}__PLURAL_TITLE__{% endblock %}
{% block content %}
<header class="page-header">
    <h1>__PLURAL_TITLE__</h1>
    <a href="{{ url_for('.create') }}" role="button" icon="plus">New __LOWER__</a>
</header>

<div class="toolbar">
    <input type="search" name="q" value="{{ request.args.get('q', '') }}" placeholder="Search…" aria-label="Search"
           hx-get="{{ url_for('.index') }}" hx-trigger="input changed delay:300ms, search"
           hx-target="#results" hx-select="#results" hx-swap="outerHTML" hx-push-url="true">
    <a href="{{ url_for('.export', q=request.args.get('q', '')) }}" hx-boost="false" icon="download">CSV</a>
</div>

<div id="results">
    <div class="table-wrap">
        <table>
            <thead>
                <tr>
                    {% for column in columns %}
                    <th>{% if column in sortable %}{{ sort_link(column) }}{% else %}{{ column | label }}{% endif %}</th>
                    {% endfor %}
                    <th></th>
                </tr>
            </thead>
            <tbody>
                {% for item in page.items %}
                <tr>
                    {% for column in columns %}
                    <td>{% if loop.first %}<a href="{{ url_for('.detail', id=item.id) }}">{{ item[column] | display }}</a>{% else %}{{ item[column] | display }}{% endif %}</td>
                    {% endfor %}
                    <td class="actions">
                        <a href="{{ url_for('.edit', id=item.id) }}">Edit</a>
                        <button type="button" hx-delete="{{ url_for('.delete', id=item.id) }}"
                                hx-confirm="Delete {{ item }}?" hx-target="closest tr" hx-swap="outerHTML swap:200ms">Delete</button>
                    </td>
                </tr>
                {% else %}
                <tr><td colspan="{{ columns | length + 1 }}" class="muted">
                    {% if request.args.get('q') %}Nothing matches “{{ request.args.get('q') }}”.{% else %}No __PLURAL_LOWER__ yet.{% endif %}
                </td></tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
    {{ pagination(page) }}
</div>
{% endblock %}
