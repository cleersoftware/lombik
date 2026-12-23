from datetime import timedelta

from flask import render_template_string

from application.strings import (initials, mask_email, normalize, plural, possessive, proper, random_code,
                                 random_words, sentence, singular, to_camel, to_snake, wordcount)
from application.utils import utc_now


def test_plural_and_singular():
    for one, many in [("car", "cars"), ("city", "cities"), ("day", "days"), ("box", "boxes"), ("church", "churches"),
                      ("child", "children"), ("person", "people"), ("knife", "knives"), ("sheep", "sheep"),
                      ("status", "statuses"), ("photo", "photos"), ("hero", "heroes")]:
        assert plural(one) == many
        assert singular(many) == one
    assert plural("Child") == "Children" and plural("CAR") == "CARS"
    assert plural("people") == "people" and singular("status") == "status"
    assert plural("") == "" and plural(None) == ""


def test_word_helpers():
    assert possessive("Anna") == "Anna's" and possessive("James") == "James'" and possessive(None) == ""
    assert proper("first_name") == "First Name"
    assert normalize("  Hello, World! ") == "hello_world"
    assert to_snake("OrderItem") == "order_item" and to_snake("order-item") == "order_item"
    assert to_camel("order_item") == "OrderItem"
    assert wordcount("one two  three") == 3 and wordcount("") == 0


def test_filters_in_templates(app):
    soon = utc_now() + timedelta(days=3, minutes=1)
    with app.test_request_context():
        out = render_template_string(
            "{{ 'car'|pluralize }}|{{ 'car'|pluralize(1) }}|{{ 'car'|pluralize([1, 2]) }}|{{ 'mice'|singularize }}|"
            "{{ 'James'|possessive }}|{{ 'first_name'|proper }}|{{ 'A b!'|normalize }}|{{ 'a b c'|wordcount }}|"
            "{{ when|timeuntil }}|{{ data|json_nosort(None) }}",
            when=soon, data={"b": 1, "a": 2})
    assert out == "cars|car|cars|mouse|James&#39;|First Name|a_b|3|in 3 days|{&#34;b&#34;: 1, &#34;a&#34;: 2}"


def test_time_filters(app):
    from application.filters import longdate, timeonly, timeuntil

    when = utc_now().replace(year=2026, month=3, day=4, hour=14, minute=30)
    with app.test_request_context():
        assert timeonly(when) == "14:30"
        assert longdate(when) == "Wednesday, March 04"
        assert timeuntil(utc_now() + timedelta(hours=30)) == "tomorrow"
        assert timeuntil(utc_now() + timedelta(minutes=10, seconds=5)) == "in 10 minutes"
        assert timeuntil(utc_now() - timedelta(hours=2, seconds=5)) == "2 hours ago"


def test_more_word_helpers():
    assert initials("Anna Kovács") == "AK" and initials("anna.kovacs") == "AK" and initials("") == ""
    assert sentence(["a", "b", "c"]) == "a, b and c" and sentence(["a", "b"], "or") == "a or b"
    assert sentence(["a"]) == "a" and sentence([]) == ""
    assert mask_email("anna@example.com") == "a***@example.com"


def test_random_words_and_codes():
    name = random_words()
    assert len(name.split("-")) == 2
    three = random_words(3, sep=" ", number=True).split(" ")
    assert len(three) == 4 and three[-1].isdigit() and 10 <= int(three[-1]) <= 99
    code = random_code(8)
    assert len(code) == 8 and not set(code) & set("01OIL")
    assert len({random_code() for _ in range(50)}) > 45


def test_number_filters():
    from datetime import timedelta as td

    from application.filters import duration, filesize, highlight, ordinal, percent

    assert [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 102, 111)] == \
        ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "102nd", "111th"]
    assert percent(0.256) == "26%" and percent(0.256, 1) == "25.6%"
    assert filesize(512) == "512 B" and filesize(1468006) == "1.5 MB" and filesize(2_000_000_000) == "2 GB"
    assert duration(3725) == "1h 2m" and duration(45) == "45s" and duration(td(days=2, hours=3)) == "2d 3h"
    assert str(highlight("Volvo <V70>", "v")) == "<mark>V</mark>ol<mark>v</mark>o &lt;<mark>V</mark>70&gt;"
    assert highlight("x", "") == "x"
