import re

IRREGULAR = {
    "child": "children", "person": "people", "man": "men", "woman": "women", "mouse": "mice",
    "goose": "geese", "tooth": "teeth", "foot": "feet", "ox": "oxen", "sheep": "sheep", "deer": "deer",
    "fish": "fish", "series": "series", "species": "species", "news": "news", "knife": "knives",
    "wife": "wives", "life": "lives", "leaf": "leaves", "wolf": "wolves", "half": "halves",
    "shelf": "shelves", "hero": "heroes", "potato": "potatoes", "tomato": "tomatoes", "echo": "echoes",
    "photo": "photos", "piano": "pianos", "memo": "memos", "logo": "logos", "video": "videos",
    "studio": "studios", "status": "statuses", "bus": "buses", "quiz": "quizzes", "datum": "data",
    "index": "indices", "matrix": "matrices", "analysis": "analyses", "criterion": "criteria",
}
SINGULAR = {v: k for k, v in IRREGULAR.items()}


def to_snake(name):
    """"OrderItem", "order-item", "Order Item" -> "order_item"."""
    name = re.sub(r"[\s\-]+", "_", name.strip())
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return re.sub(r"_+", "_", name).lower().strip("_")


def to_camel(name):
    return "".join(part.capitalize() for part in to_snake(name).split("_"))


def _last(word):
    head, _, tail = word.rpartition("_")
    return (head + "_" if head else ""), tail


def plural(word):
    head, word = _last(word)
    lower = word.lower()
    if lower in IRREGULAR:
        return head + IRREGULAR[lower]
    if lower in SINGULAR:
        return head + word
    if lower.endswith("y") and len(lower) > 1 and lower[-2] not in "aeiou":
        return head + word[:-1] + "ies"
    if lower.endswith(("s", "x", "z", "ch", "sh")):
        return head + word + "es"
    return head + word + "s"


def singular(word):
    head, word = _last(word)
    lower = word.lower()
    if lower in SINGULAR:
        return head + SINGULAR[lower]
    if lower in IRREGULAR:
        return head + word
    if lower.endswith("ies") and len(lower) > 3:
        return head + word[:-3] + "y"
    if lower.endswith(("sses", "shes", "ches", "xes", "zes")):
        return head + word[:-2]
    if lower.endswith("s") and not lower.endswith(("ss", "us", "is")):
        return head + word[:-1]
    return head + word


def title(name):
    return to_snake(name).replace("_", " ").capitalize()
