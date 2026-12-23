"""The rules of themes and ratings: which words may be used in a prompt, and how often.

A character says how somebody looks. A theme says what they wear and do. A rating says how much is shown.
Every word of a theme or rating is in a group (tops, shoes, poses ...) and has a frequency: never, rarely, normal, regularly or always,
and an impact: how strongly it works in the picture, as in (red boots:1.2). How many words of a group are used follows from the words
themselves: a group with only rare words is seldom there. A character has one pair of shoes and one pose, so such words take turns.

Rules that nobody edited are worked out from the prompt lists, so new lists count at once. Edited ones are text files in prompts/rules."""
import os
import random
import re
import shutil
import time
from collections import Counter
from functools import lru_cache

import invent
import mix
import published
import store
import wear

LEVELS = ("never", "rarely", "normal", "regularly", "always")
WEIGHT = (0, 1, 3, 9, 0)
SHARE = (0, .03, .12, .45, 1)  # in which part of the pictures a word is meant to be. Rarely can be less in a group with many rare words
FULL = .8  # when the words of a group for one word add up to this, there is always one
CAPS = {"extras": 4, "colours": 3, "props": 2, "world": 3, "details": 12}  # the most words at a time; the other groups have one
STANCE = ("poses", "views", "faces", "arms")  # together these say how somebody stands and looks:
FEW = {"extras": 1, "colours": 2, "props": 1, "world": 1}  # what a random prompt gets of them: simple prompts give cleaner drawings
POSES = 2  # so many of them in one picture. More work against each other. What is under Always comes on top
CHANCE = (0, .15, .45, .75, 1)  # only for files of an older version, where a group had a frequency too
NEVER, RARELY, NORMAL, REGULARLY, ALWAYS = range(5)
GROUPS = {
    "theme": (("world", "World and style", "The feel of the theme. Words under Always are in every picture."),
              ("roles", "Roles", "Who the character is in this theme, such as knight or pirate."),
              ("outfits", "Whole outfits", "One piece that covers the body, such as a dress or a uniform. Takes the place of a top and a bottom."),
              ("tops", "Tops", "Shirts, jackets, armor for the upper body."),
              ("bottoms", "Bottoms", "Skirts, trousers, shorts."),
              ("shoes", "Shoes", "What they wear on their feet."),
              ("extras", "Accessories", "Hats, gloves, jewellery, belts, stockings."),
              ("colours", "Colours", "Given to clothes that have no colour of their own."),
              ("actions", "Actions", "What the character is doing in this theme."),
              ("poses", "Poses", "How the body stands, sits or lies."),
              ("arms", "Hands and arms", "Used when the action leaves the hands free."),
              ("views", "View", "Where we look from, and where the character looks."),
              ("faces", "Expressions", "The mood on the face."),
              ("props", "Other details", "Anything else that belongs to the theme.")),
    "rating": (("details", "What is shown", "How the body and the clothes show. The character's own build stays with the character."),
               ("actions", "Actions", "Takes the place of the theme's action when one is picked."),
               ("poses", "Poses", "Takes the place of the theme's pose when one is picked."),
               ("arms", "Hands and arms", "Takes the place of the theme's when one is picked."),
               ("views", "View", "Takes the place of the theme's when one is picked."),
               ("faces", "Expressions", "Takes the place of the theme's when one is picked."))}
VIEW = re.compile(r"^(?:from |looking |profile|three-quarter view)", re.I)
HEAD = re.compile(r"\s*-{2,}\s*([A-Za-z ]+?)\s*-{2,}\s*")


def same(x):
    """A word without its weight and without a colour that the app may change."""
    x = re.sub(r"^\(+|(?::[\d.]+)?\)+$", "", x.strip()).strip().lower() if x.strip().startswith("(") else x.strip().lower()
    m = invent.DYED.match(x)
    rest = x[len(m[1]) + 1:] if m else x
    return rest if m and wear.PLAIN.match(rest) else x


# ---------------------------------------------------------------- what the lists say
class Table:
    """All outfits of one rating, for women or men: what is in them, and which words go together."""
    def __init__(self, rating, man):
        d, self.rows, self.at = mix.data(), [], {}
        for (theme, g), scenes in d.scenes.items():
            for n, x in scenes.items() if g == rating else ():
                if bool(d.people.get(mix.base(n), {}).get("man")) == man:
                    row = invent.Row(n, mix.tags(x))
                    row.theme = theme
                    self.rows.append(row)
                    for w in {same(y) for y in mix.tags(x)}:
                        self.at.setdefault(w, set()).add(len(self.rows) - 1)
        self.seen = {}

    def fit(self, a, b):
        """How well two words go together: below 1 when the lists keep them apart."""
        k = (a, b) if a < b else (b, a)
        if k not in self.seen:
            x, y = self.at.get(a, ()), self.at.get(b, ())
            hope = len(x) * len(y) / max(1, len(self.rows))
            self.seen[k] = 1.0 if hope < 1 or a == b else (len(x & y) + .2) / (hope + .2)
        return self.seen[k]


_tables = {}


def table(rating, man):
    d = mix.data()
    if _tables.get("of") is not d:
        _tables.clear()
        _tables["of"] = d
    k = rating, bool(man)
    if k not in _tables:
        _tables[k] = Table(*k)
    return _tables[k]


def _heavy(x):
    """(red boots:1.2) -> ("red boots", 1.2)"""
    m = re.fullmatch(r"\(([^():]+):(\d*\.?\d+)\)", x.strip())
    return (m[1].strip(), float(m[2])) if m else (x.strip(), 1.0)


def weigh(x, v):
    return x if abs(v - 1) < .001 or not v else f"({x}:{v:g})"


def cap(kind, key):
    return 2 if (kind, key) == ("rating", "poses") else CAPS.get(key, 1)


def _empty():
    return {"on": True, "rare": SHARE[RARELY], "terms": {}, "force": {}}


def _levels(parts, amount):
    """{word: how often it is used compared with the others}, and how many of them there are in a picture -> (frequencies, what rarely is here)"""
    total = sum(parts.values()) or 1
    want = {x: min(1, amount * n / total) for x, n in parts.items()}
    if sure := {x: ALWAYS for x, p in want.items() if p >= .85}:
        terms, rare = _levels({x: n for x, n in parts.items() if x not in sure}, max(0, amount - sum(want[x] for x in sure)))
        return {x: sure.get(x) or terms[x] for x in parts}, rare
    a, b = (SHARE[RARELY] * SHARE[NORMAL]) ** .5, (SHARE[NORMAL] * SHARE[REGULARLY]) ** .5
    terms = {x: RARELY if p < a else NORMAL if p < b else REGULARLY for x, p in want.items()}
    # the steps are coarse: words close to the next one move, as long as the number of words in a picture gets closer to what it was
    here = lambda t: sum(SHARE[v] for v in t.values())
    for up in (1, -1):
        while True:
            can = {x: want[x] / SHARE[v] for x, v in terms.items() if RARELY <= v + up <= REGULARLY}
            if not can:
                break
            far = max(can.values()) if up > 0 else min(can.values())
            now = {**terms, **{x: terms[x] + up for x, r in can.items() if abs(r - far) < 1e-9}}
            if abs(here(now) - amount) >= abs(here(terms) - amount) or (here(terms) - amount) * up > 0:
                break
            terms = now
    few = sum(v == RARELY for v in terms.values())
    rest = (amount - sum(SHARE[v] for v in terms.values() if v != RARELY)) / few if few else SHARE[RARELY]
    return terms, round(min(SHARE[RARELY], max(.001, rest)), 4)


def _group(per_row, least=1, most=1, amount=None):
    """The words of one group in every outfit -> the group. amount: how many words there are; otherwise counted."""
    seen = [[_heavy(w) for w in dict.fromkeys(x)] for x in per_row]
    counts, force = Counter(w for x in seen for w, _ in x), {}
    for w, v in {w: Counter(v for x in seen for y, v in x if y == w).most_common(1)[0][0] for w in {w for x in seen for w, v in x if v != 1}}.items():
        if v != 1:
            force[w] = v
    counts = {k: n for k, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if n >= least}
    always = {k for k, n in counts.items() if most > 1 and len(seen) >= 8 and n >= len(seen) * .95}
    if amount is None:
        amount = sum(min(most, sum(w not in always for w, _ in x)) for x in seen) / max(1, len(seen))
    terms, rare = _levels({k: n for k, n in counts.items() if k not in always}, amount)
    return {"on": True, "rare": rare, "terms": {k: ALWAYS if k in always else terms[k] for k in counts}, "force": {k: v for k, v in force.items() if k in counts}}


def _older(kind, key, g):
    """A group of a file from before: it had a frequency of its own, and a number of words at a time."""
    often, low, high = g.pop("often", NORMAL), g.pop("min", 1), g.pop("max", 1)
    free = {x: WEIGHT[v] for x, v in g["terms"].items() if v not in (NEVER, ALWAYS)}
    if key != "dress":
        one = cap(kind, key) == 1
        amount = 1 if key in ("tops", "bottoms") else CHANCE[often or NORMAL] * (1 if one else min(cap(kind, key), (low + high) / 2))
        terms, rare = _levels(free, min(amount, len(free)))
        g["terms"], g["rare"] = {x: terms.get(x, v) for x, v in g["terms"].items()}, rare
    g["on"] = often != NEVER
    return g


def _sort(words, *kinds):
    """Pose words, taken apart: (body, arms, view)"""
    out = [], [], []
    for x in words:
        out[2 if VIEW.match(x) else 1 if invent.ARMS.search(x) else 0].append(x)
    return out


def _look(x):
    return bool(mix.LOOK.match(x) or mix.BODY.match(x) or re.match(r"^(?:inverted bob|tusks)$", x, re.I))


def _clothes(row):
    out = {"outfits": [], "tops": [], "bottoms": [], "shoes": [], "extras": []}
    for x in row.worn:
        s = invent._slot(x)
        out[{"full": "outfits", "under": "outfits", "top": "tops", "bottom": "bottoms", "feet": "shoes"}.get(s, "extras")].append(same(x))
    return out


def _from_lists(kind, name, man):
    every = table("sfw", man).rows
    if kind == "theme":
        rows = [r for r in every if r.theme == name] or [r for g in store.ratings()[1:] for r in table(g, man).rows if r.theme == name]
        daily = [invent.Row("", x) for x in (invent.EVERYDAY_MEN if man else invent.EVERYDAY)]
        more = rows + (daily if len(rows) < 10 else [])  # poses and expressions fit everywhere, clothes do not
        rows = rows if len(rows) > 3 else more
        common = {w for w, at in table("sfw", man).at.items() if len({every[i].theme for i in at}) > 2}  # these belong to the rating
        worn, stand = [_clothes(r) for r in rows], [_sort(r.stance) for r in more]
        out = {k: _group([w[k] for w in worn], most=cap(kind, k), amount=1 if k in ("tops", "bottoms") else None) for k in ("outfits", "tops", "bottoms", "shoes", "extras")}
        dyes = [[m[1].lower() for x in r.worn if (m := invent.DYED.match(x))] for r in rows]
        out.update(roles=_group([[x for x in r.role if not wear.BARE.match(x) and not _look(x)] for r in rows]), faces=_group([r.face for r in more]), actions=_group([r.does for r in rows]),
                   poses=_group([x[0] for x in stand]), arms=_group([x[1] for x in stand]), views=_group([x[2] for x in stand]),
                   props=_group([[x for x in r.rest if same(x) not in common and not _look(x)] for r in rows if r.who], most=2),
                   colours=_group(dyes if any(dyes) else [["black", "white", "brown", "blue", "red"]], most=3, amount=2))
        out["colours"]["terms"] = {k: min(v, REGULARLY) for k, v in out["colours"]["terms"].items()}
        return out
    rows = table(name, man).rows
    if name == "sfw" or not rows:
        most = [[x for x in r.rest if len({every[i].theme for i in table("sfw", man).at.get(same(x), ())}) > 2 and not _look(x)] for r in every]
        return {"details": _group(most, 2, 2), **{k: _empty() for k in ("actions", "poses", "arms", "views", "faces")}}
    mild, stand, least = table("sfw", man).at, [_sort(r.stance) for r in rows], 3 if len(rows) > 99 else 1
    return {"details": _group([[x for x in (*r.role, *r.rest) if not _look(x) and (x in r.rest or same(x) not in mild)] for r in rows], least, 12),
            "actions": _group([[x for x in r.does if same(x) not in mild] for r in rows], least, 1), "poses": _group([x[0] for x in stand], least, 2),
            "arms": _group([x[1] for x in stand], least, 1), "views": _group([x[2] for x in stand], least, 1), "faces": _group([r.face for r in rows], least, 1)}


# ---------------------------------------------------------------- the files
def _path(kind, name, man):
    return os.path.join(store.settings()["prompts"], "rules", f"{kind} {name}{' (men)' if man else ''}.txt")


READY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults")


def _ready(kind, name, man):
    """The rules that came with the app or with the prompts of a rating, or None: then the prompt lists say how often."""
    p = os.path.join(READY, f"{kind} {name}{' (men)' if man else ''}.txt")
    if not os.path.isfile(p) and kind == "rating" and not man:
        p = os.path.join(store.settings()["prompts"], name, "rules.txt")
    return p if os.path.isfile(p) else None


def _used(kind, name, man):
    """The file with these rules, or None. What came with the app is not changed by a file of the person's own."""
    p = _path(kind, name, man)
    return p if os.path.isfile(p) and not published.fixed(kind, name) else _ready(kind, name, man)


@lru_cache(maxsize=400)
def _file(path, stamp):
    out, at, kind = {}, None, os.path.basename(path).partition(" ")[0]
    with open(path, encoding="utf-8-sig") as f:
        for line in f.read().splitlines():
            m = HEAD.fullmatch(line)
            if m:
                at = out.setdefault(m[1].lower(), _empty())
            elif at is not None and not line.lstrip().startswith("#"):
                key, _, rest = line.partition(":")
                key = key.strip().lower()
                if key == "how many":
                    n = [int(x) for x in re.findall(r"\d+", rest)][:2] or [1]
                    at["min"], at["max"] = min(n), max(n)
                elif key == "how often" and rest.strip().lower() in LEVELS:
                    at["often"] = LEVELS.index(rest.strip().lower())
                elif key == "in use":
                    at["on"] = rest.strip().lower() != "no"
                elif key == "rarely means":
                    n = re.search(r"\d*\.?\d+", rest)
                    at["rare"] = round(min(SHARE[RARELY], max(.001, float(n[0]) / 100)), 4) if n else SHARE[RARELY]
                elif key in LEVELS:
                    for x, v in map(_heavy, mix.tags(rest)):
                        at["terms"][x] = LEVELS.index(key)
                        if v != 1:
                            at["force"][x] = v
    return {k: _older(kind, k, g) if "often" in g or "min" in g else g for k, g in out.items()}


_made = {}


THEME_TAGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "theme_tags.json")
NOT_SPECIAL = re.compile(r"^(?:adult (?:wo|fe)?ma(?:n|le)|1girl|1boy|solo|male focus)$", re.I)
KEEP_ANYWHERE = lambda x: False  # pick.py: body details belong to the character, not to a theme


@lru_cache(maxsize=1)
def _theme_tags(stamp):
    import json
    with open(THEME_TAGS, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def theme_tags(theme):
    """Roles and special attributes that belong to a theme, from theme_tags.json: {roles: [...], props: [...]}"""
    try:
        return _theme_tags(os.path.getmtime(THEME_TAGS)).get(theme, {})
    except (OSError, ValueError):
        return {}


WORN = ("outfits", "tops", "bottoms", "shoes", "extras")
ABOVE = ("nsfw+", "nsfw++")  # R and 18+
MARKED = "# Only from the rating "  # in the file of a theme: the clothes that are not for milder pictures
STEPS = (("nsfw",), ABOVE)  # PG13 first, then R and 18+ together
DOES = "# With the activities of the theme."  # the same for those: what is not in such a file was taken out
KNOWS = "# With the clothes of: "  # in a file that was saved with them: what is not there was taken out


def _worn_above(theme, man):
    """({group: {word: frequency}}, {word: the first rating that has it}) of what a theme wears above PG only"""
    d = mix.data()
    if _made.get("of") is not d:
        _made.clear()
        _made["of"] = d
    k = "late", theme, bool(man)
    if k not in _made:
        p = _ready("theme", theme, man)
        if not p and not any(t == theme for t, _ in d.scenes) and os.path.isfile(_path("theme", theme, man)):
            p = _path("theme", theme, man)  # a theme that somebody made: its own file says it
        base = _file(p, os.path.getmtime(p)) if p else _from_lists("theme", theme, man)
        marked, knows = (_marked(p, os.path.getmtime(p)), _knows(p, os.path.getmtime(p))) if p else ({}, ())
        have = {same(x) for g in WORN for x in base.get(g, _empty())["terms"] if same(x) not in marked}
        out, first = {g: {} for g in WORN}, {}
        for g in WORN:
            for x, v in base.get(g, _empty())["terms"].items():
                if same(x) in marked:
                    out[g][x], first[same(x)] = v, marked[same(x)]
        for step in STEPS:
            if marked and step[0] in knows:  # the file has them, and what is not there was taken out
                continue
            every = [r for g in step if g in store.ratings() for r in table(g, man).rows]
            own = [_clothes(r) for r in every if r.theme == theme]
            for g in WORN:
                if own:
                    got = _group([w[g] for w in own], 1, cap("theme", g), 1 if g in ("tops", "bottoms") else None)["terms"]
                else:  # a theme without outfits of its own for them: the most used ones that many themes have
                    many = {}
                    for r in every:
                        for x in _clothes(r)[g]:
                            many.setdefault(x, []).append(r.theme)
                    got = dict.fromkeys(sorted((x for x, ts in many.items() if len(set(ts)) > 4 and same(x) not in have), key=lambda x: (-len(many[x]), x))[:4], NORMAL)
                for x, v in got.items():
                    if not (same(x) in have or same(x) in first or wear.BARE.match(x) or store.YOUNG.search(x) or man and store.NOT_HIS.match(x)):
                        out[g][x], first[same(x)] = min(v, REGULARLY), step[0]
        _made[k] = out, first
    return _made[k]


def late(theme, man=False):
    """What a theme wears above PG only: {group: {word: frequency}}. It is in the theme, and milder pictures leave it out."""
    return _worn_above(theme, man)[0]


def _too_much(theme, rating, man=False):
    """The clothes of a theme that are not for this rating."""
    if rating in ABOVE:
        return set()
    first = _worn_above(theme, man)[1]
    return {same(x) for g in late(theme, man).values() for x in g if not (rating == "nsfw" and first.get(same(x)) == "nsfw")}


def dressed_for(theme, rating, man=False):
    """Does this theme have clothes for this rating, above those of PG?"""
    if rating not in ("nsfw", *ABOVE):
        return False
    return bool({same(x) for g in late(theme, man).values() for x in g} - _too_much(theme, rating, man))


@lru_cache(maxsize=200)
def _knows(path, stamp):
    """The ratings whose clothes were in this file when it was saved."""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    m = re.search(rf"^{re.escape(KNOWS)}(.*)$", text, re.M)
    return {x.strip() for x in m[1].split(",")} if m else set(ABOVE) if "# With the clothes of R and 18+." in text else set()


@lru_cache(maxsize=200)
def _marked(path, stamp):
    """{word: the first rating it is for}: the clothes in this file that PG pictures leave out"""
    with open(path, encoding="utf-8-sig") as f:
        return {same(x): r for r, xs in re.findall(rf"^{re.escape(MARKED)}(\S+): (.*)$", f.read(), re.M) for x in xs.split(", ") if x}


@lru_cache(maxsize=200)
def _does(path, stamp):
    with open(path, encoding="utf-8-sig") as f:
        return DOES in f.read()


def _phrases(theme, man):
    """What the outfits that came with the app have as actions and is no booru tag, such as 'following big footprints'."""
    d = mix.data()
    if _made.get("of") is not d:
        _made.clear()
        _made["of"] = d
    k = "phrases", theme, bool(man)
    if k not in _made:
        known = {t for t, _, _ in store._tags()}
        _made[k] = {x for x in _from_lists("theme", theme, man)["actions"]["terms"] if x.lower() not in known}
    return _made[k]


def for_rating(theme, rating, man=False):
    """The rules of a theme for a picture of this rating."""
    out, no = rules("theme", theme, man), _too_much(theme, rating, man)
    return {k: {**g, "terms": {x: v for x, v in g["terms"].items() if same(x) not in no}} if k in WORN else g for k, g in out.items()} if no else out


def _tidy_theme(name, out, man):
    """Roles and special attributes of a theme: only what belongs to it. Words of a rating, of the look,
    the name of a theme and the like go; the theme's own roles and attributes are added where they are missing."""
    names = {same(t) for t in store.themes()} | {same(x) for x, v in out["world"]["terms"].items() if v == ALWAYS}
    mild = _everywhere(man)
    for k in ("roles", "props"):
        g = out[k]
        keep = {x: v for x, v in g["terms"].items() if not (v and (same(x) in names or same(x) in mild or NOT_SPECIAL.match(x) or wear.BARE.match(x) or _look(x)))}
        have = {same(x) for x in keep}
        keep.update({x: NORMAL for x in theme_tags(name).get(k, []) if same(x) not in have and same(x) not in names and not (man and store.NOT_HIS.match(x))})
        out[k] = {**g, "on": g["on"] or not os.path.isfile(_path("theme", name, man)), "terms": keep}  # switched off in the editor stays off
    return out


def _everywhere(man):
    """Words that are used in many themes: they belong to a rating, not to a theme"""
    d = mix.data()
    if _made.get("of") is not d:
        _made.clear()
        _made["of"] = d
    k = ("everywhere", bool(man))
    if k not in _made:
        every = table("sfw", man).rows
        _made[k] = {w for w, at in table("sfw", man).at.items() if len({every[i].theme for i in at}) > 2}
    return _made[k]


def used_in(theme, man=False):
    """Every word used in the prompts of this theme, in any rating. Empty for a theme without prompts."""
    d = mix.data()
    if _made.get("of") is not d:
        _made.clear()
        _made["of"] = d
    k = ("used", theme, bool(man))
    if k not in _made:
        _made[k] = {same(x) for r in store.ratings() for row in table(r, man).rows if row.theme == theme for x in (*row.role, *row.rest, *row.worn, *row.does)}
    return _made[k]


def fitting(theme, rating, man=False):
    """The rules of a rating, with only those details that are used in prompts of this theme. A theme without prompts keeps them all."""
    g = rules("rating", rating, man)
    used = used_in(theme, man) if theme in store.themes() else set()
    if not used:
        return g
    d = g["details"]
    return {**g, "details": {**d, "terms": {x: v for x, v in d["terms"].items() if same(x) in used or KEEP_ANYWHERE(x)}}}


def rules(kind, name, man=False, path=None):
    """{group: {on, rare, terms: {word: frequency}, force: {word: impact}}}. Not to be changed by the one who asks."""
    p = path or _used(kind, name, man)
    knows = _knows(p, os.path.getmtime(p)) if p else set()
    if p:
        got = _file(p, os.path.getmtime(p))
    else:
        d = mix.data()
        if _made.get("of") is not d:
            _made.clear()
            _made["of"] = d
        k = kind, name, bool(man)
        if k not in _made:
            _made[k] = _from_lists(*k)
        got = _made[k]
    out = {k: got.get(k) or _empty() for k, _, _ in GROUPS[kind]}
    if kind == "theme":  # the words of the theme are the ones that are always there
        own = dict(map(_heavy, mix.tags(mix.data().themes.get(name, ""))))
        out["world"] = {**out["world"], "terms": {**{x: v for x, v in out["world"]["terms"].items() if v != ALWAYS}, **dict.fromkeys(own, ALWAYS)},
                        "force": {**{x: v for x, v in out["world"]["force"].items() if x not in own}, **{x: v for x, v in own.items() if v != 1}}}
        out = _tidy_theme(name, out, man)
        if not (p and _does(p, os.path.getmtime(p))):
            g, old = out["actions"], _phrases(name, man) if name in store.DOING else set()  # sentences from the first outfits: the model knows tags
            left = {x: v for x, v in g["terms"].items() if v == ALWAYS or x not in old}
            had = {same(x) for x in left}
            out["actions"] = {**g, "terms": {**left, **{x: NORMAL for x in store.DOING.get(name, []) if same(x) not in had and not (man and store.NOT_HIS.match(x))}}}
        have, first = {same(x) for g in WORN for x in out[g]["terms"]}, _worn_above(name, man)[1]
        for g, more in late(name, man).items():
            new = {x: v for x, v in more.items() if same(x) not in have and first.get(same(x), ABOVE[0]) not in knows}
            if new:
                out[g] = {**out[g], "terms": {**out[g]["terms"], **new}}
    return out


def edited(kind, name):
    return not published.fixed(kind, name) and any(os.path.isfile(_path(kind, name, m)) for m in (False, True))


def _check(kind, name):
    if kind not in GROUPS:
        raise store.Problem("There are rules for themes and for ratings.")
    if name not in (store.themes() if kind == "theme" else store.ratings()):
        raise store.Problem(f"The {kind} {name} was not found.")


def words(text):
    """What somebody typed -> words that can go into the rules."""
    out = [" ".join(re.sub(r"[|{}\[\]\r\n#]", " ", x).split())[:80] for x in re.split(r"[,\n]", store.booru(str(text or "")))]
    out = list(dict.fromkeys(x for x in out if x))
    if any(store.YOUNG.search(x) for x in out):
        raise store.Problem("These characters are adults only. Take out the word for a child or teenager.")
    return out


def clean(kind, groups):
    out = {}
    for k, _, _ in GROUPS[kind]:
        g = (groups or {}).get(k) or {}
        terms, force, given = {}, {}, g.get("force") or {}
        for x, v in (g.get("terms") or {}).items():
            for w, much in map(_heavy, words(x)):
                if w:
                    terms[w] = max(0, min(4, int(v)))
                    much = round(max(.1, min(2, float(given.get(x) or much))), 2)
                    force.pop(w, None)
                    if much != 1:
                        force[w] = much
        out[k] = {"on": bool(g.get("on", True)), "rare": round(max(.001, min(SHARE[RARELY], float(g.get("rare") or SHARE[RARELY]))), 4), "terms": terms, "force": force}
    return out


def save(kind, name, man, groups, marks=None):
    _check(kind, name)
    published.guard(kind, name)
    now = clean(kind, groups)
    with mix.lock:
        if kind == "theme":
            world = [weigh(x, now["world"]["force"].get(x, 1)) for x, v in now["world"]["terms"].items() if v == ALWAYS]
            if world != mix.tags(mix.data().themes.get(name, "")):
                mix.save_theme(name, ", ".join(world))
            now["world"] = _loose(now["world"])
        _write(kind, name, man, now, marks)


def _loose(g):
    """Without the words that are always there: those are in the file of the theme."""
    terms = {x: v for x, v in g["terms"].items() if v != ALWAYS}
    return {**g, "terms": terms, "force": {x: v for x, v in g["force"].items() if x in terms}}


REVEALING = (("nsfw", re.compile(r".*\bsee-through\b.*|lace bra|no shirt|no bra", re.I)), (ABOVE[0], re.compile(r"no panties|reverse bunny ?suit|(?:topless|bottomless)(?! male)", re.I)))


def _revealing(groups):
    """{word: the first rating it is for}: in a theme that is new here, only these are kept out of the milder pictures"""
    return {same(x): r for r, what in REVEALING for g in WORN for x in groups.get(g, _empty())["terms"] if what.fullmatch(x)}


def _text(kind, name, man, groups, marks, knows, does):
    lines = [f"# The rules of the {kind} {name}, for {'men' if man else 'women'}. The editor in the app writes this file.", "# Every word is in the line of its frequency. (word:1.2) has more impact, (word:0.8) less. In use: no leaves the whole group out."]
    if knows:
        lines.append(KNOWS + ", ".join(knows))
    worn = sorted({same(x) for g in WORN for x in groups.get(g, _empty())["terms"]} & set(marks))
    lines += [f"{MARKED}{r}: {', '.join(xs)}" for r in ("nsfw", *ABOVE) if (xs := [x for x in worn if marks[x] == r])]
    if does:
        lines.append(DOES)
    for k, g in groups.items():
        lines += ["", f"--- {k.upper()} ---", f"in use: {'yes' if g['on'] else 'no'}", f"rarely means: {g['rare'] * 100:.2f}%"]
        for i in range(4, -1, -1):
            row = [weigh(x, g["force"].get(x, 1)) for x, v in g["terms"].items() if v == i]
            if row:
                lines.append(f"{LEVELS[i]}: {', '.join(row)}")
    return "\n".join(lines) + "\n"


def _write(kind, name, man, groups, marks=None):
    """marks: for a copy of a theme, the clothes in it that are not for every rating"""
    p, theme = _path(kind, name, man), kind == "theme"
    knows = [r for r in ("nsfw", *ABOVE) if r in store.ratings()] if theme and (marks is not None or any(late(name, man).values())) else []
    if marks is None:
        marks = _worn_above(name, man)[1] if theme else {}
    os.makedirs(os.path.dirname(p), exist_ok=True)
    mix.write(p, _text(kind, name, man, groups, marks, knows, theme and name in store.DOING))


def _away(*paths):
    """Into data/removed, not deleted."""
    to = os.path.join(store.DATA, "removed", "prompts_" + time.strftime("%Y%m%d_%H%M%S") + f"_{random.randrange(1000):03d}")
    for p in paths:
        if os.path.exists(p):
            os.makedirs(to, exist_ok=True)
            shutil.move(p, os.path.join(to, os.path.basename(p)))
    mix._looked = -9.0


def reset(kind, name, man):
    """Back to what came with the app."""
    _check(kind, name)
    published.guard(kind, name)
    _away(_path(kind, name, man))


# ---------------------------------------------------------------- ratings or themes in one text file, to edit somewhere else
PART = re.compile(r"\s*={2,}\s*(theme\s+)?(.+?)\s*-\s*(women|men|shared prompt)\s*={2,}\s*", re.I)
ABOUT = """# The {0}s of SpaceLemon Studio, to edit and import again: Prompts, {1}s, Import {0}s.
# Move a tag to another line to use it more or less often: always, regularly, normal, rarely, never. Tags are separated by commas.
# (tag:1.2) has more impact, (tag:0.8) less. A tag you take out is gone after the import. "in use: no" leaves the whole group out.
# A {0} or a group that is not in the file stays as it is, so you can delete the parts you don't want to change.{2}
# Keep the lines with === and --- as they are.
#
# The groups:
"""


def _lists(kind, name, man):
    out = []
    marks = _worn_above(name, man)[1] if kind == "theme" else {}
    got = rules(kind, name, man)
    for r in ("nsfw", ABOVE[0]) if marks else ():
        if only := list(dict.fromkeys(x for g in WORN for x in got[g]["terms"] if marks.get(same(x)) in ((r,) if r == "nsfw" else ABOVE))):
            out.append(f"# Only in pictures from {store.shown(r)} on: {', '.join(only)}")
    for k, g in got.items():
        out += ["", f"--- {k.upper()} ---", f"in use: {'yes' if g['on'] else 'no'}", f"rarely means: {g['rare'] * 100:.2f}%"]
        out += [f"{LEVELS[i]}: {', '.join(weigh(x, g['force'].get(x, 1)) for x, v in g['terms'].items() if v == i)}".rstrip() for i in range(4, -1, -1)]
    return out


def as_text(kind="rating", names=None):
    """The words of the ratings, with their shared prompts, or of the themes in one text. names: only these"""
    if kind not in GROUPS:
        raise store.Problem("Only ratings and themes can be exported.")
    every = list(store.ratings() if kind == "rating" else store.themes())
    names = every if names is None else [x for x in every if x in names]
    if not names:
        raise store.Problem(f"Choose at least one {kind}.")
    out = [ABOUT.format(kind, kind.capitalize(), f"\n# A {kind} with a new name is made when you import the file." + (" It needs at least one tag in the always line of WORLD." if kind == "theme" else "")) + "\n".join(f"# {k.upper()} = {n}. {tip}" for k, n, tip in GROUPS[kind])]
    if kind == "theme":
        out.append("# The always line of WORLD is the same for women and men.")
    for r in names:
        title = store.shown(r) if kind == "rating" else f"Theme {r}"
        if kind == "rating":
            out += [f"\n=== {title} - shared prompt ===", shared(r)]
        for man in (False, True):
            out += [f"\n=== {title} - {'men' if man else 'women'} ===", *_lists(kind, r, man)]
    return "\n".join(out) + "\n"


def _from_text(text):
    """-> {("rating" or "theme", name, "women", "men" or "shared prompt"): {group: rules} or the prompt}. Stops at a line that it can't place, so that nothing is lost unseen."""
    if "\ufffd" in text:
        raise store.Problem("Some letters in this file can't be read. Save it as UTF-8 in your editor, and try again.")
    out, part, group, level = {}, None, None, None
    themes = {x.lower().replace(" ", "_"): x for x in store.themes()}
    for n, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
        def wrong(why):
            return store.Problem(f"Line {n}: {why} Nothing was changed. The line is: {line.strip()[:80]}")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if m := PART.fullmatch(line):
            name = m[2].strip()
            part, group, level = ("theme", themes.get(name.lower().replace(" ", "_")) or store.slug(name).lower()[:40], m[3].lower()) if m[1] else ("rating", store.inner(name), m[3].lower()), None, None
            if m[1] and part[2] == "shared prompt":
                raise wrong("a theme has no shared prompt.")
            if part in out:
                raise wrong("this part is in the file twice.")
            out[part] = "" if part[2] == "shared prompt" else {}
        elif line.lstrip().startswith("=="):
            raise wrong("this should look like === PG - women ===.")
        elif part is None:
            raise wrong("there is no line such as === PG - women === above it.")
        elif part[2] == "shared prompt":
            out[part] = f"{out[part]} {line.strip()}".strip()
        elif m := HEAD.fullmatch(line):
            key, level = m[1].lower(), None
            if key not in {k for k, _, _ in GROUPS[part[0]]}:
                raise wrong("this group is not known.")
            if key in out[part]:
                raise wrong("this group is there twice for the same rating.")
            group = out[part][key] = _empty()
        elif group is None:
            raise wrong("there is no line such as --- POSES --- above it.")
        else:
            key, colon, rest = line.partition(":")
            key = key.strip().lower()
            if key == "in use":
                group["on"], level = rest.strip().lower() not in ("no", "off", "false"), None
                continue
            if key == "rarely means":
                much, level = re.search(r"\d*[.,]?\d+", rest), None
                if not much:
                    raise wrong("this needs a number, such as 3%.")
                group["rare"] = min(SHARE[RARELY], max(.001, float(much[0].replace(",", ".")) / 100))
                continue
            if colon and key in LEVELS:
                level = LEVELS.index(key)
            elif level is None or re.fullmatch(r"[a-z][a-z ]*", key) and colon:
                raise wrong("it should begin with always, regularly, normal, rarely or never.")
            else:
                rest = line  # the tags of the line above go on
            for x, v in map(_heavy, words(rest)):
                if x in group["terms"] and group["terms"][x] != level:
                    raise wrong(f"{x} is there with two frequencies.")
                group["terms"][x] = level
                if v != 1:
                    group["force"][x] = v
    if not out:
        raise store.Problem("There are no ratings or themes in this file. Export them first, and edit that file.")
    return out


def from_text(text, go=False):
    """What a file with ratings or themes changes. go: do it. The files as they were go to data/removed.
    -> {"rows": [{kind, name, part, added, gone, moved: words, other: is anything else different, fresh: is it new here}], "left": why something is left out}"""
    rows, left, todo, world, fresh, made = [], [], [], {}, [], []
    fixed_ones = lambda g: {x: g["world"]["force"].get(x, 1) for x, v in g["world"]["terms"].items() if v == ALWAYS}
    parts = _from_text(str(text or ""))
    new_themes = {n for k, n, _ in parts if k == "theme"}
    for (kind, name, part), got in parts.items():
        title = store.shown(name) if kind == "rating" else name
        first = name not in (store.themes() if kind == "theme" else store.ratings())  # what is not here yet is made
        if first and kind == "rating":
            if name in new_themes:
                raise store.Problem(f"{title} can't be the name of a rating and of a theme. Nothing was changed.")
            name = _rating_name(name)
            if name not in made:
                made.append(name)
        elif first and name not in fresh:
            if not re.search("[a-z]", name) or store.YOUNG.search(name.replace("_", " ")) or name in {store.slug(x).lower() for x in store.ratings()}:
                raise store.Problem(f"A new theme can't be called {name or 'that'}. Use letters, not the name of a rating, and no word for a child or teenager. Nothing was changed.")
            fresh.append(name)
        if published.fixed(kind, name):
            left.append(f"{title} came with the app and is read-only.")
            continue
        row = {"kind": kind, "name": name, "part": part, "added": [], "gone": [], "moved": [], "other": False, "fresh": first}
        if part == "shared prompt":
            if not got or not first and " ".join(got.split()) == " ".join(shared(name).split()):
                continue
            if store.YOUNG.search(store.booru(got)):
                raise store.Problem("These characters are adults only. Take out the word for a child or teenager in the shared prompt.")
            row["other"] = True
            todo.append((kind, name, None, got))
        else:
            now = _from_lists(kind, name, part == "men") if first else rules(kind, name, part == "men")
            new, old = clean(kind, {**now, **got}), clean(kind, {**now, **{k: _empty() for k in got}} if first else now)
            for k in got:
                a, b = old[k], new[k]
                row["added"] += [x for x in b["terms"] if x not in a["terms"]]
                row["gone"] += [x for x in a["terms"] if x not in b["terms"]]
                row["moved"] += [x for x, v in b["terms"].items() if x in a["terms"] and (a["terms"][x], a["force"].get(x, 1)) != (v, b["force"].get(x, 1))]
                row["other"] |= a["on"] != b["on"] or abs(a["rare"] - b["rare"]) > 1e-4
            if not (row["added"] or row["gone"] or row["moved"] or row["other"]):
                continue
            if kind == "theme" and fixed_ones(new) != fixed_ones(old):  # these are one list for women and men
                if world.setdefault(name, fixed_ones(new)) != fixed_ones(new):
                    raise store.Problem(f"The always line of WORLD in the theme {name} is not the same for women and men. It is one list for both, so write the same in both. Nothing was changed.")
            todo.append((kind, name, part == "men", new))
        rows.append(row)
    for name in fresh:
        if not world.get(name):
            raise store.Problem(f"The theme {name} is new, so its WORLD group needs at least one tag in the always line. Nothing was changed.")
        if store.YOUNG.search(store.booru(", ".join(world[name]))):
            raise store.Problem(f"These characters are adults only. Take the word for a child or teenager out of the theme {name}. Nothing was changed.")
    if go and todo:
        to, root = os.path.join(store.DATA, "removed", "lists_" + time.strftime("%Y%m%d_%H%M%S") + f"_{random.randrange(1000):03d}"), store.settings()["prompts"]
        where = os.path.join(root, "themes")
        for kind, name, man, got in todo:
            old = {os.path.basename(p): p for p in ([os.path.join(where, x) for x in os.listdir(where) if mix.theme_of(x) == name] if name in world and os.path.isdir(where) else [])}
            old |= {f"shared prompt {name}.txt": os.path.join(root, name, "rating.txt")} if man is None else {os.path.basename(p): p for p in [_path(kind, name, man)]}
            for x, p in old.items():
                if os.path.isfile(p) and not os.path.exists(os.path.join(to, x)):
                    os.makedirs(to, exist_ok=True)
                    shutil.copy2(p, os.path.join(to, x))
        for name in made:
            os.makedirs(os.path.join(root, name))
            _save_shared(name, next((got for k, n, man, got in todo if n == name and k == "rating" and man is None), None) or shared("sfw"))
        for name in fresh:
            store.save_theme(name, ", ".join(weigh(x, v) for x, v in world[name].items()), True)
        for kind, name, man, got in todo:
            if man is None:
                if name not in made:
                    save_shared(name, got)
                continue
            if kind == "theme" and name in world:
                g, both = got["world"], world[name]
                got["world"] = {**g, "terms": {**{x: v for x, v in g["terms"].items() if v != ALWAYS and x not in both}, **dict.fromkeys(both, ALWAYS)},
                                "force": {**{x: v for x, v in g["force"].items() if x in g["terms"] and g["terms"][x] != ALWAYS and x not in both}, **{x: v for x, v in both.items() if v != 1}}}
            save(kind, name, man, got, _revealing(got) if name in fresh else None)
    return {"rows": rows, "left": list(dict.fromkeys(left))}


def shared(rating):
    """The shared prompt of a rating, as its file has it."""
    return (mix.data().shared.get(rating) or mix.data().shared.get("sfw") or (store.COMMON, ""))[0]


def save_shared(rating, prompt):
    _check("rating", rating)
    published.guard("rating", rating)
    _save_shared(rating, prompt)


def _save_shared(rating, prompt):
    prompt = " ".join(str(prompt or "").split())[:6000]
    if not prompt:
        raise store.Problem("Write what every picture of this rating should have.")
    if store.YOUNG.search(store.booru(prompt)):
        raise store.Problem("These characters are adults only. Take out the word for a child or teenager.")
    if "{prompt}" not in prompt:
        prompt = "{prompt}, " + prompt
    mix.write(os.path.join(store.settings()["prompts"], rating, "rating.txt"), f"# What every {rating} picture gets. {{prompt}} marks where the character goes.\n\n--- COMMON PROMPT ---\n{prompt}\n")


def _rating_name(name):
    """The name for a rating that is not here yet. Stops when it can't have this one."""
    name = " ".join(str(name or "").split())
    if store.inner(name) not in (name, *store.ratings()):  # one of the standard ratings that is not here, such as R
        name = store.inner(name)
    if not re.fullmatch(r"[^\W_][\w+ -]{0,39}", name) or store.YOUNG.search(re.sub(r"[_-]", " ", name)) or name.lower() in (*mix.KEEP, "con", "nul", "aux", "prn"):
        raise store.Problem("Give the rating a name with letters and numbers.")
    if store.slug(name).lower() in {store.slug(x).lower() for x in store.ratings()} or store.inner(name) != name or name.lower() in store.themes():
        raise store.Problem(f"There is already a rating or theme called {name}.")
    return name


def new(kind, name, like):
    """A new theme or rating, with the rules of another one to start from."""
    _check(kind, like)
    if kind == "theme":
        name = store.save_theme(name, mix.data().themes.get(like, "") or str(name), True)
    else:
        name = _rating_name(name)
        both = shared(like)
        os.makedirs(os.path.join(store.settings()["prompts"], name))
        _save_shared(name, both)
    for man in (False, True):
        _write(kind, name, man, {k: g if k != "world" else _loose(g) for k, g in rules(kind, like, man).items()}, _worn_above(like, man)[1] if kind == "theme" else None)
    return name


def may_remove(kind, name):
    """Only what the person made: the ones that came with lists of characters or outfits stay."""
    d = mix.data()
    if published.fixed(kind, name):
        return False
    if kind == "rating":
        return name not in store.RATINGS and not any(g == name for _, g in d.scenes)
    return not any(t == name for t, _ in d.scenes) and not any(p["theme"] == name for p in d.people.values())


def remove(kind, name):
    _check(kind, name)
    if not may_remove(kind, name):
        raise store.Problem(f"The {kind} {name} has prompt lists, so it stays. Only a {kind} you made can be removed.")
    root = store.settings()["prompts"]
    if kind == "rating":
        gone = [os.path.join(root, name)]
    else:
        d = os.path.join(root, "themes")
        gone = [os.path.join(d, f) for f in os.listdir(d) if mix.theme_of(f) == name] if os.path.isdir(d) else []
        old = os.path.join(store.DATA, "themes.json")
        saved = store.read_json(old, {})
        if saved.pop(name, None) is not None:
            store.write_json(old, saved)
    _away(*gone, _path(kind, name, False), _path(kind, name, True))


# ---------------------------------------------------------------- using them
def fit(scene, theme, rating, man):
    """An outfit from the lists, made to follow the rules: without what is never there, with what is always there."""
    sets = [rules("theme", theme, man), rules("rating", rating, man)]
    no = {same(x) for s in sets for k, g in s.items() for x, v in g["terms"].items() if v == NEVER}
    out = [x for x in mix.tags(scene) if same(x) not in no]
    have = {same(x) for x in out}
    for s, kind, name in zip(sets, ("theme", "rating"), (theme, rating)):
        if _used(kind, name, man):
            much = {same(x): v for g in s.values() for x, v in g["force"].items()}
            out = [weigh(x, much.get(same(x), 1)) if _heavy(x)[1] == 1 else x for x in out]
            # without a file the rules come from the lists, and the lists are right as they are
            out += [weigh(x, g["force"].get(x, 1)) for k, g in s.items() if g["on"] and k not in ("world", "colours") for x, v in g["terms"].items() if v == ALWAYS and same(x) not in have]
    return ", ".join(dict.fromkeys(out))


OPEN = re.compile(r"\b(?:jacket|blazer|coat|vest|cardigan|haori|open [\w-]+)$", re.I)
UNDER = re.compile(r"\b(?:shirt|top|blouse|sweater|hoodie|bra|dress|gown|corset|bodysuit|leotard|bodice|tunic|turtleneck|t-shirt|robe|kimono|swimsuit|bikini|jumpsuit|overalls|sarashi|breastplate|armor|suit|uniform|costume|sash)$", re.I)


class Draw:
    def __init__(self, theme, rating, seed, man):
        self.pg = rating == "sfw"
        self.r, self.theme, self.rating = random.Random(f"{theme}|{rating}|{seed}"), for_rating(theme, rating, man), fitting(theme, rating, man)
        self.table, self.have = table(rating if table(rating, man).rows else "sfw", man), []
        self.no = {same(x) for s in (self.theme, self.rating) for k, g in s.items() for x, v in g["terms"].items() if v == NEVER}

        self.force = {same(x): v for s in (self.theme, self.rating) for g in s.values() for x, v in g["force"].items()}

    def heavy(self, x):
        return weigh(x, self.force.get(same(x), 1))

    @staticmethod
    def part(g, ok):
        """How many of these words belong in one picture, going by their frequencies."""
        return sum((g["rare"] if v == RARELY else SHARE[v]) for v in ok.values() if v != ALWAYS)

    def likely(self, g):
        """How likely it is that this group is used."""
        terms = {x: v for x, v in g["terms"].items() if v}
        return 0 if not g["on"] or not terms else 1 if ALWAYS in terms.values() else min(1, self.part(g, terms))

    def pick(self, g, most=1, need=False, want=None, keep=True, own=False):
        """Words of one group: all that are always there, and as many of the others as their frequencies say. own: each word by its own frequency, also when it is one at most. need: at least one, if there is any."""
        if not g["on"]:
            return []
        r, ok = self.r, {x: v for x, v in g["terms"].items() if v and (same(x) not in self.no) and (not want or want(x))}
        out, left = [x for x, v in ok.items() if v == ALWAYS], [x for x, v in ok.items() if v != ALWAYS]
        total = self.part(g, ok)
        odds_of = lambda x: g["rare"] if ok[x] == RARELY else SHARE[ok[x]]
        if most == 1 and not own:
            n = 0 if out else int(need or total >= FULL or r.random() < total)
        else:
            n = min(most, sum(r.random() < odds_of(x) * min(1, most / max(total, .001)) for x in left))
            n = max(n, int(need and not out))
        self.have += map(same, out) if keep else ()
        while n > 0 and left:
            odds = []
            for x in left:
                k, w = same(x), 1.0
                for y in self.have:
                    fit = self.table.fit(k, y)
                    w *= fit * fit if fit < 1 else fit
                odds.append(odds_of(x) * min(2.5, max(1e-4, w)))
            x = r.choices(left, odds)[0]
            left.remove(x)
            out.append(x)
            if keep:
                self.have.append(same(x))
            n -= 1
        return out

    def either(self, k):
        return self.pick(self.rating[k]) or self.pick(self.theme[k])

    def face(self):
        """Every picture has an expression, unless both lists are empty or not in use."""
        return self.either("faces") or self.pick(self.rating["faces"], need=True) or self.pick(self.theme["faces"], need=True)

    def few(self, out):
        """Not more than two tags for how somebody stands and looks: the pose itself first, then one of the others. The expression always stays."""
        sure = {x for s in (self.theme, self.rating) for k in STANCE for x, v in s[k]["terms"].items() if v == ALWAYS}
        rest = [(k, x) for k in STANCE for x in out[k] if x not in sure]
        room = max(0, POSES - sum(x in sure for k in STANCE for x in out[k]))
        first, others = rest[:1] if rest and rest[0][0] == "poses" else [], rest
        others = others[len(first):]
        self.r.shuffle(others)
        keep = (first + others)[:room]
        for k in STANCE:
            out[k] = [x for x in out[k] if k == "faces" or x in sure or (k, x) in keep]

    def make(self):
        r, t, g = self.r, self.theme, self.rating
        out = {"roles": self.pick(t["roles"])}
        bare = lambda x: bool(wear.BARE.match(x))
        out["poses"], out["views"], out["faces"] = self.either("poses"), self.either("views"), self.face()
        busy = any(invent.BUSY.match(x) for x in out["poses"])
        out["actions"] = [] if busy else self.either("actions")
        out["arms"] = [] if out["actions"] else self.either("arms")
        self.few(out)
        details = self.pick(g["details"], 1 if self.pg else 4, own=True, want=lambda x: not (self.pg and bare(x)))
        out["details"] = details
        out["props"], out["world"] = self.pick(t["props"], FEW["props"], own=True, want=lambda x: not store.PLACE.match(x)), self.pick(t["world"], FEW["world"], own=True, want=lambda x: t["world"]["terms"][x] != ALWAYS)
        # ---- clothes
        worn = []
        if not any(map(bare, details)):  # what is worn comes from the theme
            some = lambda k: t[k]["on"] and any(t[k]["terms"].values())
            if some("outfits") and (r.random() < self.likely(t["outfits"]) or not some("tops") and not some("bottoms")):
                worn = self.pick(t["outfits"], need=True)
            else:
                worn = [x for k in ("tops", "bottoms") for x in self.pick(t[k], need=True)]
            worn += self.pick(t["shoes"]) + self.pick(t["extras"], FEW["extras"], own=True)
        worn = list(dict.fromkeys(worn))
        if self.pg and any(OPEN.search(x) for x in worn) and not any(UNDER.search(x) and not OPEN.search(x) for x in worn):  # nobody wears only a jacket in PG
            worn.insert(0, "shirt")
        # ---- colours: a few that go through the whole outfit
        dyes = self.pick(t["colours"], FEW["colours"], need=True, keep=False)
        out["colours"] = dyes
        out["clothes"] = [f"{r.choice(dyes)} {x}" if dyes and not x.lower().startswith("no ") and wear.PLAIN.match(x) and not wear.TONE.search(x) else x for x in worn]
        on = " ".join(out["clothes"])
        shod = any(invent._slot(x) == "feet" for x in out["clothes"])
        out["details"] = [x for x in out["details"] if worn_with(x, on) and not (shod and same(x) == "barefoot")]  # no bikini pull without a bikini
        return out


# Who they are, what they wear, then the expression, what they do and how they stand, and last the view:
# the order of Danbooru-trained models such as Illustrious (subject, appearance, clothes, pose, composition)
ORDER = ("world", "roles", "clothes", "props", "details", "faces", "actions", "poses", "arms", "views")

GARMENT = re.compile(r"\b(bikini|leotard|sweater|shirt|skirt|dress|pants|panties|bra|kimono|swimsuit|jacket|coat|shorts|apron|stockings|pantyhose|thighhighs|hoodie|robe|towel|uniform|leggings|jeans|blouse|corset|bodysuit|tank top|crop top)s?\b", re.I)


def worn_with(x, clothes):
    """A word about a garment only goes with an outfit that has it"""
    return all(re.search(rf"\b{m}", clothes, re.I) for m in {g.lower() for g in GARMENT.findall(x)})


def make(theme, rating, seed, man=False):
    """(whose role it is, the outfit). The same seed gives the same outfit, as long as the rules stay the same."""
    d = Draw(theme, rating, seed, man)
    got = d.make()
    role = got["roles"][:1]
    people = mix.data().people
    who = next((r.who for r in table("sfw", man).rows if role and r.theme == theme and [_heavy(x)[0] for x in r.role] == role and r.who in people), "")
    return who, ", ".join(dict.fromkeys(d.heavy(x) for k in ORDER for x in got[k]))


def shares(theme, rating, man, n=100):
    """How often every word really comes up, out of 100 pictures: {word: percent}"""
    seen = {}
    for i in range(n):
        for k, ws in Draw(theme, rating, f"share{i}", man).make().items():
            for x in {same(w) for w in ws}:
                seen.setdefault(x, set()).add(i)
    only = _too_much(theme, rating, man)
    if only:  # what only higher ratings wear is counted there
        top = next((r for r in (*ABOVE, "nsfw") if r in store.ratings()), rating)
        for i in range(n):
            for x in only & {same(w) for k in Draw(theme, top, f"share{i}", man).make().values() for w in k}:
                seen.setdefault(x, set()).add(i)
    out = {}
    for k, name in (("theme", theme), ("rating", rating)):
        for g, v in rules(k, name, man).items():
            for x, f in v["terms"].items():
                out[x] = max(out.get(x, 0), 100 if g == "world" and f == ALWAYS else round(100 * len(seen.get(same(x), ())) / n))
    return out


def listing():
    return {"themes": [{"name": t, "edited": edited("theme", t), "own": may_remove("theme", t), "fixed": published.fixed("theme", t)} for t in store.themes()],
            "ratings": [{"name": r, "edited": edited("rating", r), "own": may_remove("rating", r), "fixed": published.fixed("rating", r)} for r in store.ratings()]}


def look(kind, name, man):
    _check(kind, name)
    got, both = rules(kind, name, man), shared(name) if kind == "rating" else ""
    return {"groups": [{"key": k, "name": n, "tip": tip, "on": got[k]["on"], "rare": got[k]["rare"], "terms": [{"text": x, "level": v, "force": got[k]["force"].get(x, 1)} for x, v in got[k]["terms"].items()]} for k, n, tip in GROUPS[kind]],
            "prompt": both, "edited": os.path.isfile(_path(kind, name, man)), "own": may_remove(kind, name), "fixed": published.fixed(kind, name), "publisher": published.here()}
