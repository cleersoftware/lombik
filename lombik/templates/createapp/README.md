# My app

Built with [Lombik](https://pypi.org/project/lombik/): Flask + HTMX, from the terminal.

```bash
pip install -r requirements-dev.txt
lombik superuser                 # create your account
lombik run                       # http://127.0.0.1:5000
```

## Build

```bash
lombik scaffold task title:str! done:bool due:date    # model + migration + pages + tests
lombik model note body:text! && lombik migrate        # just a model
lombik relate user task --as owner                    # link models
lombik module billing && lombik page billing invoices # your own pages
lombik seed task 30                                   # fake data
lombik test
```

## Operate

```bash
lombik users | stats | errors | routes | shell
lombik users role ann@example.com admin
```

## Where things are

- `config.py`: settings (read from `.env`, see `.env.example`)
- `blueprints/<feature>/`: `pages.py` (routes), `forms.py`, `services.py`
- `templates/`: plain HTML (`base.html` has the menu, `macros.html` has the form/table helpers)
- `static/css/app.css`: your styles. `static/lombik/` holds the components (override the `--lk-*` variables)
- `application/`: auth, forms, listing, mail, security. It's yours to change.

## Deploy

`docker compose up --build`, or push the Dockerfile to Railway/Render/Fly with
`SECRET_KEY` and `DATABASE_URL` set. Migrations run on start.
