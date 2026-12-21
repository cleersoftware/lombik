from models import __CLASS__

URL = "/api/__MODULE__"
DATA = __SAMPLE__


def test_needs_a_token(client):
    assert client.get(f"{URL}/").status_code == 401


def test_list(__HEADERS__, client):
    response = client.get(f"{URL}/?q=x&sort=-created_at", headers=__HEADERS__)
    assert response.status_code == 200
    assert {"items", "page", "pages", "total"} <= set(response.json)


def test_create_read_update_delete(__HEADERS__, client):
__SKIP__    created = client.post(f"{URL}/", json=DATA, headers=__HEADERS__)
    assert created.status_code == 201, created.get_data(as_text=True)
    item_id = created.json["id"]

    assert client.get(f"{URL}/{item_id}", headers=__HEADERS__).json["id"] == item_id
    assert client.patch(f"{URL}/{item_id}", json={}, headers=__HEADERS__).status_code == 200
    assert client.delete(f"{URL}/{item_id}", headers=__HEADERS__).status_code == 204
    assert __CLASS__.query.count() == 0
    assert client.get(f"{URL}/{item_id}", headers=__HEADERS__).status_code == 404
__INVALID_TEST__
