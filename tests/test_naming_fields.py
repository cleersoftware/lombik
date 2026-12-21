import click
import pytest

from lombik.fields import column_code, parse
from lombik.naming import plural, singular, to_camel, to_snake


@pytest.mark.parametrize("word,expected", [
    ("task", "tasks"), ("category", "categories"), ("box", "boxes"), ("person", "people"),
    ("status", "statuses"), ("order_item", "order_items"), ("day", "days"),
])
def test_plural_and_singular(word, expected):
    assert plural(word) == expected
    assert singular(expected) == word


def test_case_conversion():
    assert to_snake("OrderItem") == "order_item"
    assert to_snake("order-item") == "order_item"
    assert to_camel("order_item") == "OrderItem"


def test_parse_fields():
    f = parse("title:str!")
    assert (f.name, f.kind, f.required) == ("title", "str", True)
    f = parse("code:str:20:unique")
    assert f.length == 20 and f.unique
    f = parse("status:enum:draft,live")
    assert f.choices == ["draft", "live"]
    f = parse("owner:ref:user")
    assert (f.target, f.column) == ("user", "owner_id")
    assert parse("name").kind == "str"
    assert parse("price:decimal:10,3").precision == (10, 3)


@pytest.mark.parametrize("spec", ["Bad:str", "x:nope", "s:enum", "id:int", "x:str:what"])
def test_parse_rejects(spec):
    with pytest.raises(click.BadParameter):
        parse(spec)


def test_column_code():
    assert column_code(parse("title:str!"), "t") == "    title = db.Column(db.String(255), nullable=False)"
    assert "default=False" in column_code(parse("done:bool"), "t")
    assert 'info={"choices": ("a", "b",)}' in column_code(parse("s:enum:a,b"), "t")
