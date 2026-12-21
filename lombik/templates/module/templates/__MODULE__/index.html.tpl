{% extends "base.html" %}
{% block title %}__TITLE__{% endblock %}
{% block content %}
<h1>__TITLE__</h1>
<p>{{ message }}</p>
<p>Edit <code>blueprints/__MODULE__/pages.py</code> and <code>templates/__MODULE__/index.html</code>.
   Add pages with <code>lombik page __MODULE__ &lt;name&gt;</code>.</p>
{% endblock %}
