"""The example library: a few characters to look at in a new app.

They come with every version, in app/examples: the pictures, and people.json with who they are. At the start they go into the
library Example. A new set takes the place of the older one, also after an update. The older pictures are then among the removed
ones of that library, so they can be brought back. What the person made there themselves stays.

people.json: {"set": the name of this set, "people": [{f, name, theme, look, bio}], "before": [the pictures of older sets]}"""
import json
import os
import shutil
import time

import bio
import mix
import store

FROM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples")


def _mark():
    return os.path.join(store.DATA, "example.json")


def new():
    """What has to be done: the set of this version, or None when it is there already."""
    p = os.path.join(FROM, "people.json")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf8") as f:
        got = json.load(f)
    return None if store.read_json(_mark(), {}).get("set") == got["set"] else got


def _place():
    """The folder of the library Example. None: the person took it out of the app."""
    x = next((x for x in store.libraries() if x["id"] == "example"), None)
    if x:
        return x["path"]
    return None if os.path.isfile(os.path.join(store.DATA, "settings.json")) else os.path.join(store.HOME, "libraries", "Example")


def pictures():
    """Puts the pictures in place. It comes before anything reads the libraries. -> the set, or None when there is nothing to do"""
    got, to = new(), _place()
    if not got or not to:
        return None
    away = os.path.join(store.DATA, "libraries", "example", "removed")
    now = {x["f"] for x in got["people"]}
    for rel in got["before"]:
        p = os.path.join(to, *rel.split("/"))
        if rel in now or not os.path.isfile(p):
            continue
        q = os.path.join(away, *rel.split("/"))
        if os.path.exists(q):
            q = f"{q[:-4]} ({int(time.time())}).png"
        os.makedirs(os.path.dirname(q), exist_ok=True)
        shutil.move(p, q)
        film = p[:-4] + ".webp"  # its animation goes along
        if os.path.isfile(film):
            shutil.move(film, q[:-4] + ".webp")
        for d in (os.path.dirname(p), os.path.dirname(os.path.dirname(p)), os.path.dirname(os.path.dirname(os.path.dirname(p)))):
            if os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
    for x in got["people"]:
        p = os.path.join(to, *x["f"].split("/"))
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copy2(os.path.join(FROM, *x["f"].split("/")), p)
    return got


def people(got):
    """The characters get their words and their bio, so they can be used in every theme. They belong to this library only."""
    names, born = [], []
    for x in got["people"]:
        words = store.prompt_at(os.path.join(FROM, *x["f"].split("/")), x["f"])["prompt"]
        if mix.learn(x["name"], x["theme"], "sfw", words, own=x["look"]):  # somebody of the person can have this name already, and stays who they are
            born.append(x["name"])
            bio.keep(x["name"], x["bio"], True)
        names.append(x["name"])
    f = store._people_file("example")
    with store.lock:
        s = store.read_json(f, {})
        if s.get("names") is not None:
            s["names"] = list(dict.fromkeys([*s["names"], *names]))
        s["born"] = list(dict.fromkeys([*(s.get("born") or []), *born]))
        store.write_json(f, {"names": None, **s})
    store.write_json(_mark(), {"set": got["set"]})
    store.library_changed()
