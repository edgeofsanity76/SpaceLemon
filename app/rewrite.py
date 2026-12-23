"""The full prompt of a draft, changed by hand. The app builds the prompt anew for every drawing, so what is kept is the difference:
which tags the person took out, added or gave another influence. A comma inside brackets stays: (white background, simple background:1.2) is one tag."""
import re

import mix
import store

ADULT = re.compile(r"\badult (?:woman|man|female|male)\b", re.I)  # says that they are an adult: stays as it is


def parts(text):
    out, now, deep = [], "", 0
    for ch in text or "":
        deep = deep + 1 if ch in "([{" else max(0, deep - 1) if ch in ")]}" else deep
        if ch in ",\n" and not deep:
            out.append(now)
            now = ""
        elif ch != "\r":
            now += ch
    return [x.strip() for x in [*out, now] if x.strip()]


def key(tag):
    return mix.bare(tag).lower()


def difference(was, now):
    """{tag: how it is written now, or None when it was taken out}"""
    a, b = {key(x): x for x in parts(was)}, {key(x): x for x in parts(now)}
    out = {k: None for k in a if k not in b}
    out.update({k: x for k, x in b.items() if a.get(k) != x})
    return {k: x for k, x in out.items() if not ADULT.search(k)}


def put(text, changes):
    """The prompt with these differences. A tag that is not in it goes to the end."""
    out, left = [], {k: x for k, x in (changes or {}).items() if x and not ADULT.search(k)}
    for x in parts(text):
        k = key(x)
        if k not in (changes or {}) or ADULT.search(k):
            out.append(x)
        elif left.get(k):
            out.append(left.pop(k))
    return ", ".join([*out, *left.values()])


def check(text):
    """What the person wrote, as the model knows tags."""
    if text.count("(") != text.count(")"):
        raise store.Problem("A bracket is missing in the prompt. Every ( needs a ).")
    clean = ", ".join(re.sub(r"(?<=[^\W_])_+(?=[\w(])", " ", x) for x in parts(text))
    if not clean:
        raise store.Problem("The prompt is empty. Write what the character should look like first.")
    if store.YOUNG.search(store.booru(clean)) or store.YOUNG.search(clean):
        raise store.Problem("The prompt has a word for a child or teenager. These characters are adults only, so take it out.")
    return clean
