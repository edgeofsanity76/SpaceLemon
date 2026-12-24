"""Turns the lists of an older version into the themes of now, once (see convert). Nothing else reads those lists.

Before, a theme had text files with its tags, and a rating had its own, with a shared prompt:
    prompts/themes/*.txt             the tags that every picture of a theme had
    prompts/rules/<theme or rating> <name>.txt   how often each tag was used, from never to always. (men) for the men
    prompts/<rating>/rating.txt      the shared prompt, and rules.txt the tags, of ratings that came as a file
What was not in a file was worked out from the lists of outfits. Now every theme is one JSON file with its ratings in it, see rules.py.
What was always there is in the positive prompt of a rating, and what was never there in the negative one."""
import hashlib
import json
import os
import re
import shutil
import time
from collections import Counter
from functools import lru_cache

import invent
import mix
import pick
import store
import wear
from rules import HEAD, SHARE, VIEW, _empty, _heavy, bits, cap, same, table, weigh

LEVELS = ("never", "rarely", "normal", "regularly", "always")
WEIGHT = (0, 1, 3, 9, 0)
CHANCE = (0, .15, .45, .75, 1)  # only for files of an older version, where a group had a frequency too
NEVER, RARELY, NORMAL, REGULARLY, ALWAYS = range(5)
GROUPS = {"theme": ("world", "roles", "outfits", "tops", "bottoms", "shoes", "extras", "colours", "actions", "poses", "arms", "views", "faces", "props"),
          "rating": ("details", "actions", "poses", "arms", "views", "faces")}


def names():
    """The themes that these lists know."""
    d = mix.data()
    own = {m[1] for f in _listed(_rules()) if (m := re.fullmatch(r"theme (.+?)(?: \(men\))?\.txt", f))}
    return sorted(x for x in {t for t, _ in d.scenes} | {p["theme"] for p in d.people.values()} | set(d.themes) | own if x)


def _listed(d):
    return sorted(os.listdir(d)) if os.path.isdir(d) else []


def _rules():
    return os.path.join(store.settings()["prompts"], "rules")


# ---------------------------------------------------------------- what the lists of outfits say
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
        rows = [r for r in every if r.theme == name] or [r for g in mix.folders()[1:] for r in table(g, man).rows if r.theme == name]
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
    return os.path.join(_rules(), f"{kind} {name}{' (men)' if man else ''}.txt")


READY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "older_lists")  # what the last version with such lists brought


@lru_cache(maxsize=1)
def doing():
    """{theme: what a character can be doing in it}. These went into the actions of the themes that had no such list yet."""
    with open(os.path.join(READY, "activities.json"), encoding="utf-8") as f:
        return json.load(f)
OWN = [True]  # do the files of the person count? Not for what came with the app, on a computer where that could not be changed


def _ready(kind, name, man):
    p = os.path.join(READY, f"{kind} {name}{' (men)' if man else ''}.txt")
    if not os.path.isfile(p) and kind == "rating" and not man:
        p = os.path.join(store.settings()["prompts"], name, "rules.txt")
    return p if os.path.isfile(p) else None


def _used(kind, name, man):
    p = _path(kind, name, man)
    return p if os.path.isfile(p) and (OWN[0] or not _ready(kind, name, False)) else _ready(kind, name, man)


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


@lru_cache(maxsize=1)
def _theme_tags(stamp):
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
            every = [r for g in step if g in mix.folders() for r in table(g, man).rows]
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
    known = {same(t) for t in names()} | {same(x) for x, v in out["world"]["terms"].items() if v == ALWAYS}
    mild = _everywhere(man)
    for k in ("roles", "props"):
        g = out[k]
        keep = {x: v for x, v in g["terms"].items() if not (v and (same(x) in known or same(x) in mild or NOT_SPECIAL.match(x) or wear.BARE.match(x) or _look(x)))}
        have = {same(x) for x in keep}
        keep.update({x: NORMAL for x in theme_tags(name).get(k, []) if same(x) not in have and same(x) not in known and not (man and store.NOT_HIS.match(x))})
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
    out = {k: got.get(k) or _empty() for k in GROUPS[kind]}
    if kind == "theme":  # the words of the theme are the ones that are always there
        own = dict(map(_heavy, mix.tags(mix.data().themes.get(name, ""))))
        out["world"] = {**out["world"], "terms": {**{x: v for x, v in out["world"]["terms"].items() if v != ALWAYS}, **dict.fromkeys(own, ALWAYS)},
                        "force": {**{x: v for x, v in out["world"]["force"].items() if x not in own}, **{x: v for x, v in own.items() if v != 1}}}
        out = _tidy_theme(name, out, man)
        if not (p and _does(p, os.path.getmtime(p))):
            g, old = out["actions"], _phrases(name, man) if name in doing() else set()  # sentences from the first outfits: the model knows tags
            left = {x: v for x, v in g["terms"].items() if v == ALWAYS or x not in old}
            had = {same(x) for x in left}
            out["actions"] = {**g, "terms": {**left, **{x: NORMAL for x in doing().get(name, []) if same(x) not in had and not (man and store.NOT_HIS.match(x))}}}
        have, first = {same(x) for g in WORN for x in out[g]["terms"]}, _worn_above(name, man)[1]
        for g, more in late(name, man).items():
            new = {x: v for x, v in more.items() if same(x) not in have and first.get(same(x), ABOVE[0]) not in knows}
            if new:
                out[g] = {**out[g], "terms": {**out[g]["terms"], **new}}
    return out


def shared(rating):
    """The shared prompt of a rating, as its file has it."""
    return (mix.data().shared.get(rating) or mix.data().shared.get("sfw") or (store.COMMON, ""))[0]


# ---------------------------------------------------------------- into JSON
def _lists(theme, rating, man):
    """(what the theme said, what the rating said), each {group: {on, rare, terms, force}}"""
    g = {k: v for k, v in rules("rating", rating, man).items()}
    if theme in _old_ones():
        return for_rating(theme, rating, man), g
    # a theme that is JSON already gets a rating that came later: what it has in its strongest one until now
    import rules as now
    have = now.ratings(theme)
    got = now.of(theme, have[-1], man)
    t = {k: {**x, "terms": dict(x["terms"])} for k, x in got["groups"].items() if k != "details"}
    own = [x for x in bits(got["positive"]) if x not in bits(now.of("", have[-1], man)["positive"])]
    t["world"]["terms"] = {**t["world"]["terms"], **{_heavy(x)[0]: ALWAYS for x in own if "," not in x}}
    return t, g


def _old_ones():
    return _once("names", names)


_kept = {}


def _once(key, make):
    d = mix.data()
    if _kept.get("of") is not d:
        _kept.clear()
        _kept["of"] = d
    if key not in _kept:
        _kept[key] = make()
    return _kept[key]


def part(theme, rating, man, common=None):
    """One theme in one rating, for women or men, as rules.py has it now."""
    import rules as now
    t, g = _lists(theme, rating, man)
    keys = now.KEYS
    get = lambda level: [weigh(x, s[k]["force"].get(x, 1)) for s in (g, t) for k in keys if k in s and s[k]["on"] for x, v in s[k]["terms"].items() if v == level]
    key = lambda x: same(pick.bare(x))
    no = [x for x in get(NEVER)]
    nos = {key(x) for x in no}
    # ---- positive: the shared prompt, with what was always there
    common = common or shared(rating)
    row = list(dict.fromkeys(bits(store._his(common) if man else common)))
    single = {key(x): i for i, x in enumerate(row) if "," not in x}
    fresh, have = [], now.said(", ".join(row))
    for x in get(ALWAYS):
        k = key(x)
        if k in nos:
            continue
        if k in single:
            if _heavy(x)[1] > _heavy(row[single[k]])[1]:
                row[single[k]] = x
        elif k not in have:
            fresh.append(x)
            have.add(k)
    at = row.index(store.MARK) + 1 if store.MARK in row else 0
    row[at:at] = fresh
    if store.MARK not in row:
        row.insert(0, store.MARK)
    # ---- the groups: a tag that both had is as frequent as the rating said
    out = {}
    for k in keys:
        both = [s[k] for s in ((t, g) if k == "actions" else (g, t)) if k in s]
        if k == "actions" and rating in ("sfw", "nsfw") and t[k]["on"] and any(t[k]["terms"].values()):
            both = both[:1]  # what the theme does says more than what everybody does
        used = [s for s in both if s["on"]] or both
        terms, force, there = {}, {}, nos | have
        for s in used:
            for x, v in s["terms"].items():
                if v not in (NEVER, ALWAYS) and key(x) not in there:
                    there.add(key(x))
                    terms[x] = v
                    if x in s["force"]:
                        force[x] = s["force"][x]
        out[k] = {**_empty(), "on": any(s["on"] for s in both) or not terms, "rare": max([s["rare"] for s in used if RARELY in s["terms"].values()] or [SHARE[RARELY]]), "terms": terms, "force": force}
    # ---- negative: the one for everything, with what was never there
    neg = {}
    for x in (*bits(store.negative()), *no):
        if key(x) not in have:
            neg.setdefault(key(x), x)
    return {"positive": ", ".join(row), "negative": ", ".join(neg.values()), "groups": out}


def waiting():
    """The files that are to be turned into JSON."""
    root = store.settings()["prompts"]
    out = [os.path.join(d, f) for d in (os.path.join(root, "themes"), _rules()) for f in _listed(d) if f.lower().endswith(".txt")]
    out += [p for r in mix.folders() for f in store.FIXED if os.path.isfile(p := os.path.join(root, r, f))]
    p = os.path.join(store.DATA, "themes.json")
    return out + ([p] if os.path.isfile(p) else [])


def _edited(kind, name):
    return any(os.path.isfile(_path(kind, name, m)) for m in (False, True))


def convert():
    """Every theme becomes a JSON file with its ratings. The old files go to data/removed. -> what became a copy, since it was changed in something that came with the app"""
    import published
    import rules as now
    files, copies = waiting(), []
    if not files:
        return copies
    with store.lock, mix.lock:
        now._again()
        came, here = published.shipped(), published.here()
        root, rates, themes = store.settings()["prompts"], mix.folders(), dict.fromkeys([*names(), *now.themes()])
        said = {r: shared(r) if r not in OLD_TEXT or os.path.isfile(os.path.join(root, r, "rating.txt")) else OLD_TEXT[r] for r in rates}
        mine = [] if here else [r for r in rates if _ready("rating", r, False) and _edited("rating", r) or r in OLD_SHARED and mark(said[r]) not in OLD_SHARED[r]]
        free = lambda x, used, gap: next(y for n in range(1, 999) if (y := x if n == 1 else f"{x}{gap}{n}").lower() not in used)
        twins = {r: free("My " + store.shown(r).replace("+", " plus"), {x.lower() for x in rates}, " ") for r in mine}
        for r in mine:  # as it came, for the rating itself
            if r in OLD_SHARED:
                said[r] = OLD_TEXT[r]
        todo = []
        for t in themes:
            fixed = t in came and not here
            have = now._file(now._path(t), os.path.getmtime(now._path(t))) if os.path.isfile(now._path(t)) else {}
            got = dict(have)
            for r in rates:
                if r not in have and not (fixed and r in came[t]):
                    OWN[0] = here
                    got[r] = {s: part(t, r, bool(i), said[r]) for i, s in enumerate(now.SEXES)}
            for r, twin in twins.items():
                OWN[0] = True
                got[twin] = {s: part(t, r, bool(i)) for i, s in enumerate(now.SEXES)}
            if here:
                got = {**{r: x for r, x in came.get(t, {}).items() if r not in rates}, **got}  # there this file counts for all of the theme
            if got.keys() - have.keys() - came.get(t, {}).keys() or got.keys() & set(rates) - have.keys():
                todo.append((t, got))
            if fixed and _edited("theme", t):
                OWN[0] = True
                name = free(f"my_{t}"[:36], {x.lower() for x in themes}, "_")
                todo.append((name, {r: {s: part(t, r, bool(i), said[r]) for i, s in enumerate(now.SEXES)} for r in rates}))
                copies.append(name)
        OWN[0] = True
        copies += twins.values()
        for t, got in todo:
            now.write(t, {r: got[r] for r in now._order(got)})
        to = os.path.join(store.DATA, "removed", "before_json_" + time.strftime("%Y%m%d_%H%M%S"))
        for p in files:
            q = os.path.join(to, os.path.relpath(p, root) if p.startswith(root + os.sep) else os.path.basename(p))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.move(p, q)
        now._again()
    return copies


def mark(text):
    return hashlib.sha256(re.sub(r"\W+", " ", text).strip().encode()).hexdigest()[:12]


with open(os.path.join(READY, "published.json"), encoding="utf8") as _f:
    _was = json.load(_f)
OLD_TEXT = _was["ratings"]  # the shared prompts that came with the last version that had them
OLD_SHARED = {r: {mark(x), *_was.get("older", {}).get(r, [])} for r, x in OLD_TEXT.items()}
