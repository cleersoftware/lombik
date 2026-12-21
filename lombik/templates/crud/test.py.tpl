from models import __CLASS__

URL = "/__MODULE__"
DATA = __SAMPLE__


def test_list(__CLIENT__):
    assert __CLIENT__.get(f"{URL}/").status_code == 200
    assert __CLIENT__.get(f"{URL}/?q=x&sort=-created_at&page=2").status_code == 200
__GUARD_TEST__

def test_create_edit_delete(__CLIENT__):
__SKIP__    assert __CLIENT__.get(f"{URL}/new").status_code == 200
    response = __CLIENT__.post(f"{URL}/new", data=DATA)
    assert response.status_code == 302, response.get_data(as_text=True)
    item = __CLASS__.query.one()

    assert __CLIENT__.get(f"{URL}/{item.id}").status_code == 200
    assert __CLIENT__.get(f"{URL}/{item.id}/edit").status_code == 200
    assert __CLIENT__.post(f"{URL}/{item.id}/edit", data=DATA).status_code == 302
    assert __CLIENT__.get(f"{URL}/export.csv").status_code == 200

    response = __CLIENT__.delete(f"{URL}/{item.id}/delete", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert __CLASS__.query.count() == 0

__INVALID_TEST__