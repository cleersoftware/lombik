{% extends "base.html" %}
{% block title %}{{ item }}{% endblock %}
{% block content %}
<p><a href="{{ url_for('.index') }}">← __PLURAL_TITLE__</a></p>
<header class="page-header">
    <h1>{{ item }}</h1>
    <div class="actions">
        <a href="{{ url_for('.edit', id=item.id) }}" role="button" icon="edit">Edit</a>
        <form method="post" action="{{ url_for('.delete', id=item.id) }}" hx-confirm="Delete {{ item }}?">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
            <button type="submit" icon="trash">Delete</button>
        </form>
    </div>
</header>

<dl class="details">
    {% for field in fields %}
    <dt>{{ field | label }}</dt>
    <dd>{{ item[field] | display }}</dd>
    {% endfor %}
</dl>
__RELATED__{% endblock %}
