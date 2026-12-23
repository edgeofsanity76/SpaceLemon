"""What comes with every version of the app: the words of the themes and ratings, and the poses.

They are in app/defaults, made by tools/take_prompts.py from the computer where the app is published. A new version
overwrites the older ones. So they can't be changed in the app: whoever wants something else makes a copy, and
copies are never touched. What somebody had changed before this was so becomes a copy by itself.

defaults/<theme or rating> <name>.txt   which words, and how often (rules.py)
defaults/published.json                 the words that are in every picture of a theme, and the shared prompts
defaults/poses/*.json                   the poses that a new character can get"""
import hashlib
import json
import os
import re
import shutil
from functools import lru_cache

import mix
import store

DEFAULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults")


@lru_cache(maxsize=4)
def _read(path, stamp):
    with open(path, encoding="utf8") as f:
        return json.load(f)


def everything():
    p = os.path.join(DEFAULTS, "published.json")
    return _read(p, os.path.getmtime(p)) if os.path.isfile(p) else {"themes": {}, "ratings": {}}


def here():
    """Is this the computer where the prompts are made? There they can be changed, and nothing overwrites them."""
    return bool(store.settings()["publisher"])


def _pack(name):
    """R and 18+ are not in the app. They are published too when their optional files are here."""
    return name in ("nsfw+", "nsfw++") and os.path.isfile(os.path.join(store.settings()["prompts"], name, "rules.txt"))


def fixed(kind, name):
    return not here() and (name in everything()[kind + "s"] or kind == "rating" and _pack(name))


def guard(kind, name):
    if fixed(kind, name):
        raise store.Problem(f"The {kind} {store.shown(name)} came with the app and can't be changed. Make a copy, and change that.")


def _free(kind, name):
    """A name for a copy."""
    used = {x.lower() for x in (*store.themes(), *store.ratings())}
    base, n = f"my_{name}"[:36] if kind == "theme" else "My " + store.shown(name), 1
    new = base
    while new.lower() in used:
        n += 1
        new = f"{base}_{n}" if kind == "theme" else f"{base} {n}"
    return new


def _same(a, b):
    text = lambda p: [x.rstrip() for x in open(p, encoding="utf-8-sig").read().splitlines() if x.strip() and not x.startswith("#")]
    return bool(b) and text(a) == text(b)


def mark(text):
    """The same as in tools/take_prompts.py"""
    return hashlib.sha256(re.sub(r"\W+", " ", text).strip().encode()).hexdigest()[:12]


def copies(names=None):
    """What the person had changed in something that is published goes on as a theme or rating of their own. -> the names of the copies"""
    import rules
    out, had = [], store.read_json(_record(), {}).get("ratings") or {}
    for kind in ("theme", "rating"):
        for name in list(store.themes() if kind == "theme" else store.ratings()):
            if names is not None and name not in names or names is None and not fixed(kind, name):
                continue
            files = {m: p for m in (False, True) if os.path.isfile(p := rules._path(kind, name, m))}
            other = {m: p for m, p in files.items() if not _same(p, rules._ready(kind, name, m))}
            said = rules.shared(name) if kind == "rating" else ""
            own = kind == "rating" and name in everything()["ratings"] and said not in (everything()["ratings"][name], had.get(name)) and mark(said) not in (everything().get("older") or {}).get(name, [])
            if other or own:
                new = _free(kind, name)
                if kind == "theme":
                    store.save_theme(new, mix.data().themes.get(name, "") or name, True)
                else:
                    os.makedirs(os.path.join(store.settings()["prompts"], new))
                    rules._save_shared(new, said)
                mix._looked = -9.0
                for m in (False, True):
                    rules._write(kind, new, m, {k: g if k != "world" else rules._loose(g) for k, g in rules.rules(kind, name, m, files.get(m)).items()},
                                 rules._worn_above(name, m)[1] if kind == "theme" else None)
                out.append(new)
            if files:
                rules._away(*files.values())
    return out


def _record():
    return os.path.join(store.DATA, "published.json")


def _sum(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()[:16]


def _files():
    return {os.path.relpath(os.path.join(d, f), DEFAULTS).replace("\\", "/"): _sum(os.path.join(d, f)) for d, _, fs in os.walk(DEFAULTS) for f in fs}


def poses(files, had):
    """The poses of this version. One that the person changed stays as it is, and one they removed does not come back. -> {name: fingerprint}"""
    import pose
    now = {f[6:]: x for f, x in files.items() if f.startswith("poses/")}
    os.makedirs(pose.DIR, exist_ok=True)
    for f, x in now.items():
        to = os.path.join(pose.DIR, f)
        if had.get(f) == _sum(to) if os.path.isfile(to) else f not in had:
            shutil.copyfile(os.path.join(DEFAULTS, "poses", f), to)
    for f, x in had.items():  # not in this version any more
        p = os.path.join(pose.DIR, f)
        if f not in now and os.path.isfile(p) and _sum(p) == x:
            pose.drop(f[:-5])
    return {**{f: x for f, x in had.items() if f in now}, **now}


def apply():
    """Once for every new version: the published prompts and poses take the place of the older ones."""
    if here():
        return []
    files, was, all_ = _files(), store.read_json(_record(), {}), everything()
    if was.get("files") == files:
        return []
    import rules
    with store.lock, mix.lock:
        mix._looked = -9.0
        made = copies()
        have = store.themes()
        for name, text in all_["themes"].items():
            if have.get(name) != text:
                mix.save_theme(name, text)
        for name, text in all_["ratings"].items():
            if name in store.ratings() and rules.shared(name) != text:
                rules._save_shared(name, text)
        mix._looked = -9.0
        store.write_json(_record(), {**was, "files": files, "ratings": all_["ratings"], "poses": poses(files, was.get("poses") or {})})
    return made


def got_pack(sum_):
    store.write_json(_record(), {**store.read_json(_record(), {}), "pack": sum_})


def newer_pack(sum_):
    """Are there newer prompts for R and 18+ than the ones that are here?"""
    return not here() and store.read_json(_record(), {}).get("pack") != sum_
