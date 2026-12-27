"""The themes: one JSON file each, with the ratings it can be drawn in. A rating says for women and for men

    positive    what every picture gets. {prompt} marks where the character and the picked tags go
    and groups of tags (tops, shoes, poses ...) to pick from: high, normal or low.

What must not be in a picture is the same for every theme: the negative prompt in Advanced (store.negative). Its tags are never picked either. Older files
have a negative prompt for each rating: it is not used.

A tag can have an influence, as in (red boots:1.2): how strongly it works in the picture. Each of the three
lists has its own chance to give a tag to a picture, and its tags take turns: see SHARE. A character has one pair of shoes and one pose, so then one list wins.

What comes with the app is in app/defaults/themes and can't be changed there. Everything else is in prompts/themes, and so are more ratings for a theme
that came with the app. Where the app is made, prompts/themes counts for everything. Lists of an older version: see older.py"""
import json
import os
import random
import re
import shutil
import threading
import time
from collections import Counter, OrderedDict
from functools import lru_cache

import invent
import mix
import published
import store
import wear

LEVELS = ("", "low", "normal", "high")
OLD_LEVELS = {"rarely": "low", "regularly": "high"}  # in files from before
SHARE = (0, .25, .5, .75)  # the chance of each list of a group to give a tag to a picture
CAPS = {"extras": 4, "colours": 3, "props": 2, "world": 3, "details": 12}  # the most words at a time; the other groups have one
STANCE = ("poses", "views", "faces", "arms")  # together these say how somebody stands and looks:
FEW = {"extras": 1, "colours": 2, "props": 1, "world": 1}  # what a random prompt gets of them: simple prompts give cleaner drawings
POSES = 2  # so many of them in one picture, and the expression. More work against each other
SETTING = re.compile(r"\b(?:waves|dunes|sun|sunlight|moon|sky|stars|clouds|(?:neon|city|soft|string|stage)? ?(?:lights?|lighting|signs?)|rays|spotlight|table|desk|counter|bar|floor|fireplace|furniture|pool|spa|hotel|home|windows?|panels|trail|path|rides|hammock|trees?|plants|cliffs?|shore|sand|snow|walls?|bed|couch|sofa)$", re.I)  # what stands around somebody. A character is drawn on a white page
PUPIL = re.compile(r"\b(?:students?|classmates?)\b|^pupils?$", re.I)  # only a role in PG. Heart-shaped pupils are eyes
LOW, NORMAL, HIGH = 1, 2, 3
WORN = ("outfits", "tops", "bottoms", "shoes", "extras")
ABOVE = ("nsfw+", "nsfw++")  # R and 18+
GROUPS = (("details", "What is shown", "How the body and the clothes show. The character's own build stays with the character."),
          ("hair", "Hair styles", "How new characters wear their hair in this theme: a length, a style and sometimes a fringe. The list of the mildest rating of the theme counts for all of them. Somebody who is there already keeps their own hair."),
          ("roles", "Roles", "Who the character is in this theme, such as knight or pirate."),
          ("outfits", "Whole outfits", "One piece that covers the body, such as a dress or a uniform. Takes the place of a top and a bottom."),
          ("tops", "Tops", "Shirts, jackets, armor for the upper body."),
          ("bottoms", "Bottoms", "Skirts, trousers, shorts."),
          ("shoes", "Shoes", "What they wear on their feet."),
          ("extras", "Accessories", "Hats, gloves, jewellery, belts, stockings."),
          ("colours", "Colours", "Given to clothes that have no colour of their own."),
          ("actions", "Actions", "The activities of the theme: what the character is doing. When nothing is chosen under Actions, one is picked from here."),
          ("faces", "Expressions", "The mood on the face."),
          ("poses", "Poses", "How the body stands, sits or lies."),
          ("arms", "Hands and arms", "Used when the action leaves the hands free."),
          ("views", "View", "Where we look from, and where the character looks."),
          ("props", "Other details", "Anything else that belongs to the theme."),
          ("world", "World and style", "The feel of the theme."))
KEYS = tuple(k for k, _, _ in GROUPS)
SEXES = ("women", "men")
VIEW = re.compile(r"^(?:from |looking |profile|three-quarter view)", re.I)
HEAD = re.compile(r"\s*-{2,}\s*([A-Za-z ]+?)\s*-{2,}\s*")


@lru_cache(maxsize=60000)
def same(x):
    """A word without its weight and without a colour that the app may change."""
    x = re.sub(r"^\(+|(?::[\d.]+)?\)+$", "", x.strip()).strip().lower() if x.strip().startswith("(") else x.strip().lower()
    m = invent.DYED.match(x)
    rest = x[len(m[1]) + 1:] if m else x
    return rest if m and wear.PLAIN.match(rest) else x


# ---------------------------------------------------------------- hair
LENGTH = re.compile(r"^(?:(?:very|absurdly|extra) )?(?:short|medium|long|(?:shoulder|chin|waist|hip|knee)[ -]length)(?:[ -]length)? hair$", re.I)
FRINGE = re.compile(r"^(?:(?:[\w-]+ )*(?:bangs|fringe)|hair (?:between eyes|over (?:one eye|eyes|both eyes)))$", re.I)
HAIRDO = re.compile(rf"^(?!.*\b(?:pubic|anal|armpit|body|own|hands?|wet|floating|flowers?|scarf|ribbon|bow|ornament|band|clip|pin|colou?rful|{mix.COLOUR})\b)(?:(?:[\w-]+ )*(?:hair|ponytail|pigtails|twintails|twin tails|braids?|cornrows|"
                    r"dreadlocks|locs|updo|curls|drills|ringlets|chignon|topknot|mohawk|afro|mullet|undercut|sidecut|pompadour|quiff|ahoge|sidelocks|buns?)|(?:[\w-]+ )*(?:bob|pixie|hime|wolf|bowl|buzz|crew) cut|inverted bob|hair (?:slicked back|pulled back|down|up|rings|bun))$", re.I)
CROPPED = re.compile(r"\b(?:pixie|bowl|buzz|crew|bob) cut$|\bbob$|^mohawk$", re.I)  # these are short, whatever the length says
AS_KNOWN = {"twin tails": "twintails", "bun": "hair bun", "buns": "double bun", "braided hair": "braid"}  # what the model knows them as


def hair_part(x):
    """"length", "fringe", "style" or None"""
    x = _heavy(x)[0]
    return "length" if LENGTH.match(x) else "fringe" if FRINGE.match(x) else "style" if HAIRDO.match(x) else None


def _hair_apart(p):
    """A part of a file. Before hair had its own group, it was in what is shown: it goes to the group for hair, with the frequency it has."""
    was = p.get("details")
    if not isinstance(was, dict) or not isinstance(p.get("hair", {}), dict):
        return p
    hers = lambda x: isinstance(x, str) and "," not in x and hair_part(x)
    moved = {k: some for k in LEVELS[1:] if isinstance(was.get(k), list) and (some := [x for x in was[k] if hers(x)])}
    if not moved:
        return p
    hair = dict(p.get("hair") or {})
    here = {same(x) for k in LEVELS[1:] if isinstance(hair.get(k), list) for x in hair[k] if isinstance(x, str)}
    for k, some in moved.items():
        if isinstance(hair.get(k, []), list):
            hair[k] = [*hair.get(k, []), *(x for x in some if same(x) not in here)]
    return {**p, "details": {k: [x for x in v if not hers(x)] if k in moved else v for k, v in was.items()}, "hair": hair}


# ---------------------------------------------------------------- which words go together, from the lists of outfits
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


LOUD = (1,)  # the influence of a tag that was picked at random. It was 1 to 1.2 before, at random: with a dozen tags that all shout, the model listens to another one every time


def loud(x):
    return weigh(x, random.choice(LOUD))


def weigh(x, v):
    return x if abs(v - 1) < .001 or not v else f"({x}:{v:g})"


def cap(kind, key):
    return 2 if (kind, key) == ("rating", "poses") else CAPS.get(key, 1)


def _empty():
    return {"on": True, "terms": {}, "force": {}}


def bits(text):
    """The tags of a prompt. A few in one pair of brackets, as in (full body, wide shot:1.2), stay together."""
    return [x.strip() for x in re.findall(r"(?:\\[()]|\((?:\\[()]|[^()])*\)|[^,()\\])+", str(text or "")) if x.strip()]


def said(text):
    """The words in a prompt, each by itself: see same"""
    out = set()
    for x in bits(text):
        m = re.fullmatch(r"\((.*?)(?::[\d.]+)?\)", x)
        out |= {same(y) for y in (m[1].split(",") if m else [x]) if y.strip() and x != store.MARK}
    return out


# ---------------------------------------------------------------- the files
HOW = {"positive": "What every picture of this rating gets. {prompt} marks where the character and the tags that are picked go.",
       "levels": "How often a tag is picked: high (75% chance that a picture gets one of these), normal (50%) or low (25%). The tags of a list take turns. A list that is not there is empty.",
       "influence": "(tag:1.2) counts more, (tag:0.8) less.",
       "ratings": "Only the ratings that are here can be chosen for this theme. Take one out, and it is not offered.",
       "groups": {k: f"{n}. {tip}" for k, n, tip in GROUPS}}



def folder():
    return os.path.join(store.settings()["prompts"], "themes")


def _path(theme):
    return os.path.join(folder(), theme + ".json")


def _group(g):
    """A group in a file -> {on, terms: {word: 1, 2 or 3}, force: {word: influence}}"""
    out = _empty()
    out["on"] = g.get("in_use", True) is not False
    for v in (3, 2, 1):
        for x, much in map(_heavy, g.get(LEVELS[v]) or []):
            if x and x not in out["terms"]:
                out["terms"][x] = v
                if much != 1:
                    out["force"][x] = much
    return out


def _renamed(p):
    """A part of a file with the names the lists have now"""
    out = {}
    for k, g in p.items():
        if isinstance(g, dict) and any(x in g for x in OLD_LEVELS):
            new = {x: y for x, y in g.items() if x not in OLD_LEVELS}
            for x, y in OLD_LEVELS.items():
                if g.get(x):
                    new[y] = [*(new.get(y) or []), *g[x]]
            g = new
        out[k] = g
    return out


def _part(x):
    x = _hair_apart(_activities(_renamed(x)))
    return {"positive": x.get("positive") or "{prompt}", "groups": {k: _group(x.get(k) or {}) for k in KEYS}}


def _turned(part, man):
    """What a theme has only for women, for men, and the other way round"""
    if man:
        fits, words_ = (lambda x: not store.NOT_HIS.match(x)), store._his(part["positive"])
    else:
        fits, words_ = (lambda x: True), part["positive"]
        for a, b in ((r"\b1boy\b", "1girl"), (r"\bmale focus\b,? ?", ""), (r"\bmale\b", "female"), (r"\bman\b", "woman")):
            words_ = re.sub(a, b, words_, flags=re.I)
    return {**part, "positive": words_, "groups": {k: {**g, "terms": {x: v for x, v in g["terms"].items() if fits(x)}} for k, g in part["groups"].items()}}


@lru_cache(maxsize=2000)
def _file(path, stamp):
    """{rating: {"women": part, "men": part}}. A file that can't be read counts for nothing: it stays as it is."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            got = json.load(f)["ratings"]
        out = {}
        for r, x in got.items():
            both = {s: _part(x[s]) for s in SEXES if x.get(s)}
            if both:
                out[store.inner(r)] = {s: both.get(s) or _turned(both[SEXES[not i]], bool(i)) for i, s in enumerate(SEXES)}
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print("theme", os.path.basename(path), type(e).__name__, e)
        return {}


_all, _key, _looked, _lock = {}, None, -9.0, threading.RLock()


def _found(d):
    if not os.path.isdir(d):
        return {}
    return {x.name[:-5]: (x.path, x.stat().st_mtime_ns) for x in os.scandir(d) if x.name.endswith(".json") and not store.YOUNG.search(x.name.replace("_", " "))}


def themes():
    """{theme: {rating: {"women": part, "men": part}}}. A part: {positive, groups}. Looks for changed files at most once a second. Not to be changed by the one who asks."""
    global _all, _key, _looked
    if _key and time.monotonic() - _looked < 1:
        return _all
    with _lock:
        came, own, here = _found(published.THEMES), _found(folder()), published.here()
        if here:
            came = {t: x for t, x in came.items() if t not in _out()}
        key = tuple(sorted(came.items())), tuple(sorted(own.items())), here
        if key != _key:
            out = {}
            for t in sorted({*came, *own}):
                a, b = (_file(*x[t]) if t in x else {} for x in (came, own))
                got = (b or a) if here else {**b, **a}
                if got := {r: got[r] for r in _order(got)}:
                    out[t] = got
            _all, _key = out, key
            _seen.clear()
        _looked = time.monotonic()
        return _all


def _out(change=None):
    """Themes that came with the app and were removed where the prompts are made. The next version comes without them; until then this list keeps them away."""
    p = os.path.join(store.DATA, "themes_removed.json")
    out = set(store.read_json(p, []))
    if change is not None and change != out:
        store.write_json(p, sorted(change))
        out = change
    return out


def _again():
    global _looked
    _looked = -9.0
    mix._looked = -9.0


def _order(names):
    return [r for r in store.RATINGS if r in names] + sorted((r for r in names if r not in store.RATINGS), key=str.lower)


_seen = {}  # what was worked out from the themes as they are now


def _once(key, make):
    all_ = themes()
    with _lock:
        if _seen.get("of") is not all_:  # the themes changed, maybe while somebody else was still working something out
            _seen.clear()
            _seen["of"] = all_
        if key in _seen:
            return _seen[key]
    got = make(all_)
    with _lock:
        if _seen.get("of") is all_:
            _seen[key] = got
    return got


def ratings(theme=None):
    """The ratings of one theme, or all there are."""
    if theme is not None:
        return list(themes().get(theme, ()))
    return _once("ratings", lambda all_: _order({r for x in all_.values() for r in x}))


def of(theme, rating, man=False):
    """{positive, groups} of a theme in a rating. For a theme that is gone, such as one of an old picture: what most themes have in this rating."""
    got = themes().get(theme, {}).get(rating)
    return got[SEXES[bool(man)]] if got else _once(("plain", rating, bool(man)), lambda all_: _plain(all_, rating, SEXES[bool(man)]))


def groups(theme, rating, man=False):
    """{group: {on, terms: {word: 1 to 3}, force: {word: influence}}}"""
    return of(theme, rating, man)["groups"]


def _plain(all_, rating, sex):
    rows = [x[rating][sex] for x in all_.values() if rating in x] or [next(iter(x.values()))[sex] for x in all_.values()]
    out = {"positive": store.COMMON.replace("{sticker}", store.MARK), "groups": {k: _empty() for k in KEYS}}
    for k in ("positive",) if rows else ():
        count, first = Counter(x for p in rows for x in dict.fromkeys(bits(p[k]))), {}
        for p in rows:
            for x in bits(p[k]):
                first.setdefault(x, len(first))
        most = {x for x, n in count.items() if n > len(rows) / 2 or x == store.MARK}
        lead = max(rows, key=lambda p: len(most & set(bits(p[k]))))  # in the order of the one that has most of them
        out[k] = ", ".join(x for x in dict.fromkeys(bits(lead[k])) if x in most)
    return out


def own_words(theme):
    """What the positive prompt of a theme says that those of most other themes do not."""
    r = next(iter(themes().get(theme, ())), None)
    return [x for x in bits(of(theme, r)["positive"]) if x not in bits(of("", r)["positive"])] if r else []


def every(rating, keys=KEYS, sexes=SEXES):
    """All words that any theme has in this rating, in these groups."""
    return _once(("every", rating, tuple(keys), tuple(sexes)), lambda all_: frozenset(same(x) for t in all_.values() if rating in t for s in sexes for k in keys for x in t[rating][s]["groups"][k]["terms"]))


def is_doing(x):
    """Is this one of the activities of any theme?"""
    return same(x) in _once("doing", lambda all_: frozenset(same(x) for t in all_.values() for both in t.values() for p in both.values() for x in p["groups"]["actions"]["terms"]))


def _raw(part):
    out = {"positive": part["positive"]}
    for k in KEYS:
        g = part["groups"][k]
        if g["terms"]:
            out[k] = {**({} if g["on"] else {"in_use": False}), **{LEVELS[v]: row for v in (3, 2, 1) if (row := [weigh(x, g["force"].get(x, 1)) for x, n in g["terms"].items() if n == v])}}
    return out


def raw(theme, got, how=False):
    """A theme as it is in a file. how: with the explanation, for somebody who is going to edit it"""
    return {"format": 1, "theme": theme, **({"help": HOW} if how else {}), "ratings": {store.shown(r): {s: _raw(x[s]) for s in SEXES} for r, x in got.items()}}


def written(value):
    """JSON that people can read: a list of tags is one line."""
    text = json.dumps(value, ensure_ascii=False, indent=2)
    return re.sub(r"\[\n\s+((?:\"(?:[^\"\\]|\\.)*\",?\n\s+)+)\]", lambda m: "[" + " ".join(x.strip() for x in m[1].strip().split("\n")) + "]", text) + "\n"


def write(theme, got, to=None):
    p = os.path.join(to, theme + ".json") if to else _path(theme)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    mix.write(p, written(raw(theme, got)))
    if not to and theme in _out():
        _out(_out() - {theme})
    _again()


def _away(*paths, name="themes_"):
    """Into data/removed, not deleted."""
    to = os.path.join(store.DATA, "removed", name + time.strftime("%Y%m%d_%H%M%S") + f"_{random.randrange(1000):03d}")
    for p in paths:
        if os.path.exists(p):
            os.makedirs(to, exist_ok=True)
            shutil.move(p, os.path.join(to, os.path.basename(p)))
    _again()


# ---------------------------------------------------------------- changing them
def _check(theme, rating=None):
    if theme not in themes():
        raise store.Problem(f"The theme {theme} was not found.")
    if rating is not None and rating not in themes()[theme]:
        raise store.Problem(f"The theme {theme} has no rating {store.shown(rating)}.")
    published.guard(theme)


def _apart(text):
    out = [" ".join(re.sub(r"[|{}\[\]\r\n#]", " ", x).split())[:80] for x in re.split(r"[,\n]", store.booru(str(text or "")))]
    return list(dict.fromkeys(x for x in out if x))


def words(text):
    """What somebody typed -> words that can go into the rules."""
    out = _apart(text)
    if any(store.YOUNG.search(x) for x in out):
        raise store.Problem("These characters are adults only. Take out the word for a child or teenager.")
    return out


def prompt(text):
    """A positive prompt that somebody wrote, made ready to be kept."""
    text = " ".join(str(text or "").split()).strip(" ,")[:6000]
    if store.YOUNG.search(store.booru(text)):
        raise store.Problem("These characters are adults only. Take out the word for a child or teenager.")
    return text if store.MARK in text else f"{store.MARK}, {text}".strip(" ,")


def clean(given):
    """{group: {on, terms, force}} from the window."""
    out = {}
    for k in KEYS:
        g = (given or {}).get(k) or {}
        terms, force, much_ = {}, {}, g.get("force") or {}
        for x, v in (g.get("terms") or {}).items():
            for w, much in map(_heavy, words(x)):
                if w:
                    terms[w] = max(1, min(3, int(v)))
                    much = round(max(.1, min(2, float(much_.get(x) or much))), 2)
                    force.pop(w, None)
                    if much != 1:
                        force[w] = much
        out[k] = {"on": bool(g.get("on", True)), "terms": terms, "force": force}
    return out


def save(theme, rating, man, given=None, positive=None):
    """Changes one part. What is None stays as it is."""
    with mix.lock:
        _check(theme, rating)
        got, s = dict(themes()[theme]), SEXES[bool(man)]
        now = got[rating][s]
        got[rating] = {**got[rating], s: {"positive": now["positive"] if positive is None else prompt(positive),
                                          "groups": now["groups"] if given is None else clean(given)}}
        write(theme, got)


def _theme_name(name):
    name = store.slug(str(name or "")).lower()[:40]
    if not re.search("[a-z]", name):
        raise store.Problem("Give the theme a name with letters.")
    if store.YOUNG.search(name.replace("_", " ")):
        raise store.Problem("These characters are adults only. Take the word for a child or teenager out of the name.")
    if name in {store.slug(x).lower() for x in (*store.known(), *store.SHOWN.values())} or name in ("con", "nul", "aux", "prn"):
        raise store.Problem(f"A theme can't be called {name}.")
    return name


def _rating_name(name):
    """The name of a rating as the app writes it: one that is here, or a new one."""
    name = " ".join(str(name or "").split())
    name = next((x for x in store.known() if name.lower() in (x.lower(), store.shown(x).lower())), store.inner(name))
    if not re.fullmatch(r"[^\W_][\w+ -]{0,39}", name) or store.YOUNG.search(re.sub(r"[_-]", " ", name)) or name.lower() in (*mix.KEEP, "con", "nul", "aux", "prn"):
        raise store.Problem("Give the rating a name with letters and numbers.")
    if name not in store.known() and store.slug(name).lower() in {store.slug(x).lower() for x in (*store.known(), *themes())}:
        raise store.Problem(f"There is already a rating or theme called {name}.")
    return name


def new(name, like):
    """A new theme that starts as a copy of another one."""
    with mix.lock:
        if like not in themes():
            raise store.Problem(f"The theme {like} was not found.")
        name = _theme_name(name)
        if name in themes():
            raise store.Problem(f"There is already a theme called {name}.")
        write(name, themes()[like])
        return name


def add_rating(theme, name, like_theme, like):
    """Another rating for a theme, that starts as a copy of one from this or another theme."""
    with mix.lock:
        _check(theme)
        name = _rating_name(name)
        if name in themes()[theme]:
            raise store.Problem(f"The theme {theme} has {store.shown(name)} already.")
        if like not in themes().get(like_theme, {}):
            raise store.Problem("Choose a rating to start with.")
        got = {**themes()[theme], name: themes()[like_theme][like]}
        write(theme, {r: got[r] for r in _order(got)})
        return name


def _keep_known(names):
    """Pictures of a rating that no theme has any more stay in the library."""
    more = [r for r in names if r not in store.RATINGS and r not in store.settings().get("ratings", [])]
    if more:
        store.save_settings(ratings=[*store.settings().get("ratings", []), *more])


def _copy_away(theme):
    """What a theme was like before a big change goes into data/removed."""
    p = _path(theme)
    if os.path.isfile(p):
        to = os.path.join(store.DATA, "removed", "themes_" + time.strftime("%Y%m%d_%H%M%S") + f"_{random.randrange(1000):03d}")
        os.makedirs(to, exist_ok=True)
        shutil.copy2(p, to)


def remove_rating(theme, rating):
    with mix.lock:
        _check(theme, rating)
        if len(themes()[theme]) < 2:
            raise store.Problem("A theme needs at least one rating. Remove the theme instead.")
        _copy_away(theme)
        _keep_known([rating])
        write(theme, {r: x for r, x in themes()[theme].items() if r != rating})


def may_remove(theme):
    """What came with the app stays, and so does a theme with characters or outfits of its own. Where the prompts are made every theme can go, but not the last one."""
    if published.here():
        return len(themes()) > 1
    d = mix.data()
    return not published.fixed(theme) and os.path.isfile(_path(theme)) and not os.path.isfile(os.path.join(published.THEMES, theme + ".json")) and not any(t == theme for t, _ in d.scenes) and not any(p["theme"] == theme for p in d.people.values())


def remove(theme):
    with mix.lock:
        _check(theme)
        if not may_remove(theme):
            if published.here():
                raise store.Problem("This is the last theme. Make or import another one first.")
            raise store.Problem(f"The theme {theme} came with the app or has characters, so it stays. Only a theme you made can be removed.")
        _keep_known(themes()[theme])
        if os.path.isfile(os.path.join(published.THEMES, theme + ".json")):
            _out(_out() | {theme})
        _away(_path(theme))


# ---------------------------------------------------------------- themes in one file, to edit somewhere else
def as_text(names=None):
    """One theme as it is in its file, or several in a list."""
    all_ = themes()
    names = list(all_) if names is None else [x for x in all_ if x in names]
    if not names:
        raise store.Problem("Choose at least one theme.")
    if len(names) == 1:
        return written(raw(names[0], all_[names[0]], True))
    return written({"format": 1, "help": HOW, "themes": [{k: v for k, v in raw(x, all_[x]).items() if k != "format"} for x in names]})


def _activities(p):
    """In a file the group actions can be called activities too. When both are there they become one, and a tag that is in both has the frequency it has in actions."""
    more, now = p.get("activities"), p.get("actions", {})
    if not isinstance(more, dict) or not isinstance(now, dict):
        return p
    here = {same(x) for k in LEVELS[1:] if isinstance(now.get(k), list) for x in now[k] if isinstance(x, str)}
    both = dict(now)
    for k, v in more.items():
        if k in LEVELS[1:] and isinstance(v, list) and isinstance(both.get(k, []), list):
            both[k] = [*both.get(k, []), *(x for x in v if not isinstance(x, str) or same(x) not in here)]
        elif k in LEVELS[1:] or k != "in_use":
            both[k] = v  # not right, and whoever reads it says so
        else:
            both.setdefault(k, v)
    return {**{k: v for k, v in p.items() if k != "activities"}, "actions": both}


def _json(text):
    """The text of a file -> what is in it. Text around it, as in a chat, and a comma too many do no harm."""
    text = str(text or "").lstrip("\ufeff").strip()
    if m := re.search(r"[\[{].*[\]}]", text, re.S):
        text = m[0]
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError as e:
        try:
            return json.loads(re.sub(r",(\s*[\]}])", r"\1", text), strict=False)
        except json.JSONDecodeError:
            pass
        line = (text.splitlines() or [""])[e.lineno - 1] if e.lineno <= len(text.splitlines()) else ""
        raise store.Problem(f"This file can't be read as JSON. Line {e.lineno}: {e.msg}. The line is: {line.strip()[:80]}. A comma or a bracket is usually missing there.") from None


_LEVEL = {"always": "high", "regular": "high", "rare": "low", **OLD_LEVELS, **{x: x for x in LEVELS[1:]}}
_SEX = {"women": "women", "woman": "women", "female": "women", "men": "men", "man": "men", "male": "men"}
_GROUP = {**{n.lower(): k for k, n, _ in GROUPS}, **{k: k for k, _, _ in GROUPS}, "activities": "activities", "colors": "colours"}


def _grown_only(text, young):
    """A prompt without the parts that have a word for a child or teenager. These characters are adults only, whatever a file says."""
    out = []
    for x in str(text or "").split(","):
        if m := store.YOUNG.search(store.booru(x)):
            young.append(m[0].lower())
            if x.count("(") == x.count(")"):
                continue
            x = store.YOUNG.sub("", x)
        out.append(x)
    text = ",".join(out)
    return "" if store.YOUNG.search(store.booru(text)) else text


def _read_part(p, young, odd):
    """One part of a file with all that can be used from it. odd: gets the names of groups that the app does not have"""
    out = {}
    for k, g in p.items():
        key = _GROUP.get(str(k).strip().lower())
        if key is None:
            if str(k).lower() not in ("positive", "negative"):  # files from before had a negative prompt: it is not used
                odd.append(str(k)[:40])
            continue
        g = g if isinstance(g, dict) else {"normal": g}
        now = out.setdefault(key, {})
        for level, tags in g.items():
            level = str(level).strip().lower()
            if level == "in_use":
                now[level] = bool(tags)
            elif level in _LEVEL and isinstance(tags, (list, str)):
                for x in _apart(", ".join(y for y in ([tags] if isinstance(tags, str) else tags) if isinstance(y, str))):
                    if m := store.YOUNG.search(x):
                        young.append(m[0].lower())
                    else:
                        now.setdefault(_LEVEL[level], []).append(x)
    return {**out, "positive": _grown_only(p.get("positive") if isinstance(p.get("positive"), str) else "", young)}


def _from_text(text, twice=None, left=None):
    """What a file with themes has: {theme: {rating: {"women": part, "men": part}}}. Nothing stops it but a file that can't be read, or one with no theme at all: what can't be used is left out.
    left: a list that gets what was left out, in words. twice: a list that gets (theme, tag) of what was there more than once with another frequency; the higher one counts."""
    got, left, young, odd = _json(text), [] if left is None else left, [], []
    every_ = got if isinstance(got, list) else got.get("themes") if isinstance(got, dict) and "themes" in got else [got]
    if isinstance(every_, dict):
        every_ = [{"theme": k, **v} if isinstance(v, dict) else v for k, v in every_.items()]
    out = {}
    for x in every_ if isinstance(every_, list) else []:
        if not isinstance(x, dict) or not isinstance(x.get("ratings"), dict):
            left.append(f"{str(x.get('theme') or 'A theme')[:40]} has no ratings." if isinstance(x, dict) else "Something that is not a theme.")
            continue
        try:
            name, rows = _theme_name(x.get("theme") or x.get("name")), {}
        except store.Problem as e:
            left.append(f"One theme: {e}")
            continue
        for r, both in x["ratings"].items():
            both = both if isinstance(both, dict) else {}
            sexes = {_SEX[str(k).strip().lower()]: v for k, v in both.items() if str(k).strip().lower() in _SEX and isinstance(v, dict)}
            if not sexes and any(str(k).strip().lower() in ("positive", *_GROUP) for k in both):  # the groups are there without women or men
                sexes = {"women": both}
            try:
                rating = _rating_name(r)
            except store.Problem:
                sexes = {}
            if not sexes:
                left.append(f"{name}: the rating {str(r)[:40]} could not be used.")
                continue
            parts = {}
            for s, p in sexes.items():
                p, given = _hair_apart(_activities(_read_part(p, young, odd))), {}
                for k in KEYS:
                    g, terms, force = p.get(k) or {}, {}, {}
                    for level in LEVELS[1:]:
                        for y, much in map(_heavy, words(", ".join(g.get(level) or []))):
                            if terms.setdefault(y, LEVELS.index(level)) != LEVELS.index(level):
                                if twice is not None:
                                    twice.append((name, y))
                                terms[y] = max(terms[y], LEVELS.index(level))
                            if much != 1:
                                force[y] = much
                    given[k] = {"on": g.get("in_use", True), "terms": terms, "force": force}
                parts[s] = {"positive": prompt(p["positive"]), "groups": clean(given)}
            rows[rating] = {s: parts.get(s) or _turned(parts[SEXES[not i]], bool(i)) for i, s in enumerate(SEXES)}
        if rows:
            out[name] = {r: rows[r] for r in _order(rows)}
    if young:
        left.append(f"{', '.join(dict.fromkeys(young))} (adults only).")
    if odd:
        left.append(f"Groups the app does not have: {', '.join(dict.fromkeys(odd))}.")
    if not out:
        raise store.Problem("There are no themes in this file. Export one to see what it looks like." + (f" Left out: {' '.join(list(dict.fromkeys(left))[:3])}" if left else ""))
    return out


def from_text(text, go=False, remove_=()):
    """What a file with themes changes. go: do it. A theme in the file takes the place of the one that is here, with all its ratings; other themes stay, unless they are in remove_.
    -> {"rows": [{name, rating, part: women or men, added, gone, moved: words, prompts: does the positive prompt change, other: is anything else different, what: "" , "new theme", "new rating" or "removed"}], "left": why something is left out, "names": the themes in the file, "others": those that are not in it and can be removed, "twice": tags that were there with two frequencies}"""
    rows, left, todo, twice = [], [], {}, []
    with mix.lock:
        file = _from_text(text, twice, left)
        for name, got in file.items():
            if published.fixed(name):
                left.append(f"{name} came with the app and is read-only. Give it another name in the file to have your own.")
                continue
            now, n = themes().get(name, {}), len(rows)
            for r in _order({**now, **got}):
                if r not in got:
                    rows.append({"name": name, "rating": r, "part": "", "added": [], "gone": [], "moved": [], "prompts": [], "other": False, "what": "removed"})
                    continue
                for s in SEXES:
                    b, a = got[r][s], now[r][s] if r in now else {"positive": "", "groups": {k: _empty() for k in KEYS}}
                    terms = lambda p: {(k, x): (v, g["force"].get(x, 1)) for k, g in p["groups"].items() for x, v in g["terms"].items()}
                    old, new_ = terms(a), terms(b)
                    row = {"name": name, "rating": r, "part": s, "added": [x for k, x in new_ if (k, x) not in old], "gone": [x for k, x in old if (k, x) not in new_],
                           "moved": [x for (k, x), v in new_.items() if (k, x) in old and old[k, x] != v], "prompts": ["positive"] if bits(a["positive"]) != bits(b["positive"]) else [],
                           "other": any(g["terms"] and g["on"] != a["groups"][k]["on"] for k, g in b["groups"].items()) and r in now,
                           "what": "new theme" if not now else "new rating" if r not in now else ""}
                    if row["added"] or row["gone"] or row["moved"] or row["prompts"] or row["other"] or row["what"]:
                        rows.append(row)
            if len(rows) > n:
                todo[name] = got
        for name, got in todo.items() if go else ():
            _copy_away(name)
            _keep_known([r for r in themes().get(name, {}) if r not in got])
            write(name, got)
        for name in remove_ if go else ():
            if name not in file and name in themes() and may_remove(name):
                remove(name)
        others = [t for t in themes() if t not in file and may_remove(t)]
    return {"rows": rows, "left": left, "names": list(file), "others": others, "twice": sorted({y for _, y in twice}, key=str.lower)}


# ---------------------------------------------------------------- using them
_never = lru_cache(maxsize=4)(lambda text: frozenset(said(text)))


def never():
    """The tags of the negative prompt that every picture gets."""
    return _never(store.led(store.negative()))


def dressed_for(theme, rating, man=False):
    """Does this theme have clothes for this rating?"""
    return rating in ratings(theme) and any(groups(theme, rating, man)[k]["terms"] for k in WORN)


def fit(scene, theme, rating, man):
    """An outfit from the lists, made to follow the theme: without what must not be there. What is always there is in the positive prompt."""
    got = of(theme, rating, man)
    no, much = never(), {same(x): v for g in got["groups"].values() for x, v in g["force"].items()}
    out = [x for x in mix.tags(scene) if same(x) not in no]
    return ", ".join(dict.fromkeys(weigh(x, much.get(same(x), 1)) if _heavy(x)[1] == 1 else x for x in out))


OPEN = re.compile(r"\b(?:jacket|blazer|coat|vest|cardigan|haori|open [\w-]+)$", re.I)


UNDER = re.compile(r"\b(?:shirt|top|blouse|sweater|hoodie|bra|dress|gown|corset|bodysuit|leotard|bodice|tunic|turtleneck|t-shirt|robe|kimono|swimsuit|bikini|jumpsuit|overalls|sarashi|breastplate|armor|suit|uniform|costume|sash)$", re.I)


# Every tag has its turn: one that was in a picture does not come back before the others of its list (high, normal or low)
# that could be picked in its place were used too.
# What was used is one list for all themes and ratings, and is kept when the app closes.
_spent, _kept = None, 0.0


def _used_file():
    return os.path.join(store.DATA, "used_tags.json")


def spent():
    """The tags that had their turn"""
    global _spent
    if _spent is None:
        got = store.read_json(_used_file(), [])
        _spent = {x for x in got if isinstance(x, str)} if isinstance(got, list) else set()
    return _spent


def use(tags):
    """These tags are in a picture now."""
    global _kept
    new = {same(_heavy(x)[0]) for x in tags} - spent()
    if not new:
        return
    spent().update(new)
    if time.monotonic() - _kept > 3:
        _kept = time.monotonic()
        try:
            store.write_json(_used_file(), sorted(spent().copy()))
        except OSError:
            pass


def turn(rows, key=lambda x: x):
    """One of these at random that was not used yet. When all were, it starts again."""
    left = [x for x in rows if same(key(x)) not in spent()]
    if not left:
        spent().difference_update(same(key(x)) for x in rows)
        left = list(rows)
    got = random.choice(left)
    use([key(got)])
    return got


def stood(text, theme, rating):
    """The tags of a prompt that say what somebody does, how they stand and how they look, as the theme has them"""
    known = {same(x) for m in (False, True) for k in (*STANCE, "actions") for x in groups(theme, rating, m)[k]["terms"]} if rating in ratings(theme) else ()
    return [x for x in bits(text) if same(_heavy(x)[0]) in known]


class Draw:
    """spent: the tags that had their turn and are not picked now; None: every pick is on its own, so the same seed always gives the same"""
    def __init__(self, theme, rating, seed, man, spent=None):
        self.spent, self.mine, self.took = spent, set(), {"worn": [], "stood": []}
        self.pg = rating == "sfw"
        got = of(theme, rating, man)
        self.r, self.g = random.Random(f"{theme}|{rating}|{seed}"), got["groups"]
        self.table, self.have = table(rating if table(rating, man).rows else "sfw", man), []
        self.no = never() | said(got["positive"])  # what must not be there, and what is there already
        self.no |= {same(x) for k in ("poses", "views") for x in self.g[k]["terms"] if store.FRAMING.match(x)}  # the page decides that; these are always taken out of a prompt
        if not self.pg:
            self.no |= {same(x) for g in self.g.values() for x in g["terms"] if PUPIL.search(x)}
        self.force = {same(x): v for g in self.g.values() for x, v in g["force"].items()}
        self.name, self.varies = f"{theme}|{rating}|{seed}", True

    def heavy(self, x):
        """The tag with its influence: the one it has in the theme, or else one at random. The same seed gives the same."""
        own = self.force.get(same(x), 1)
        return weigh(x, random.Random(f"{self.name}|{x.lower()}").choice(LOUD) if own == 1 and self.varies else own)

    @staticmethod
    def even(rows):
        """How much each list counts when a picture has room for one more tag: high most, low least. A list counts for less when it is short, so that a tag under normal
        never comes up more often than one under high. rows: {level: its tags}"""
        out = {}
        for v in (HIGH, NORMAL, LOW):
            if n := len(rows[v]):
                out[v] = min([SHARE[v], *(w * n / len(rows[u]) * SHARE[v] / SHARE[u] for u, w in out.items())])
        return out

    @staticmethod
    def likely(g):
        """How likely it is that this group is used: that at least one of its lists gives a tag."""
        none = 1
        for v in set(g["terms"].values()):
            none *= 1 - SHARE[v]
        return 1 - none if g["on"] else 0

    def pick(self, g, most=1, need=False, want=None, keep=True, again=True):
        """Words of one group. Each of its lists has its chance to add one, and that says how many there are. Which list they come from goes by even().
        In a list, the words that were not used yet go first, and of these those that go with the rest. need: at least so many, if there are any. again: False when nothing is
        better than one that was used already."""
        if not g["on"]:
            return []
        r, ok = self.r, {x: v for x, v in g["terms"].items() if same(x) not in self.no and (not want or want(x))}
        rows = {v: [x for x in ok if ok[x] == v] for v in (HIGH, NORMAL, LOW)}
        count, much, out = sum(r.random() < SHARE[v] for v in rows if rows[v]), self.even(rows), []
        n = max(min(most, count), int(need))
        while n > 0:
            free = {v: [x for x in rows[v] if x not in out] for v in rows}
            new = {v: [x for x in free[v] if self.spent is None or same(x) not in self.spent and same(x) not in self.mine] for v in rows}
            can = [v for v in rows if (free if again else new)[v]]
            if not can:
                break
            v = r.choices(can, [much[x] for x in can])[0]
            rest = new[v]
            if not rest:  # all of this list were used: they start again
                self.spent.difference_update(map(same, rows[v]))
                rest = [x for x in free[v] if same(x) not in self.mine] or free[v]
            odds = []
            for x in rest:
                k, w = same(x), 1.0
                for y in self.have:
                    fit = self.table.fit(k, y)
                    w *= fit * fit if fit < 1 else fit
                odds.append(min(2, max(.1 if v == HIGH else 1e-4, w)))
            x = r.choices(rest, odds)[0]
            self.mine.add(same(x))
            out.append(x)
            if keep:
                self.have.append(same(x))
            n -= 1
        return out

    def face(self):
        """Every picture has an expression, unless the list is empty or not in use."""
        return self.pick(self.g["faces"], need=True)

    def hair(self):
        """How somebody new wears their hair: {length, style, fringe: a tag}. What the list has none of is not in it. One length is a hint: then not everybody has it"""
        lengths = sum(hair_part(x) == "length" for x in self.g["hair"]["terms"])
        out = {}
        for part in ("style", "length", "fringe"):
            if got := self.pick(self.g["hair"], need=part == "style" or part == "length" and lengths > 1, want=lambda x: hair_part(x) == part, keep=False):
                out[part] = got[0]
        if CROPPED.search(_heavy(out.get("style", ""))[0]) and "length" in out:
            out["length"] = "short hair"
        return out

    def few(self, out):
        """Not more than two tags for how somebody stands: the pose itself first, then the hands or the view. The expression is not one of them and always stays."""
        rest = [(k, x) for k in STANCE if k != "faces" for x in out[k]]
        first, others = rest[:1] if rest and rest[0][0] == "poses" else [], rest
        others = others[len(first):]
        self.r.shuffle(others)
        keep = (first + others)[:POSES]
        for k in STANCE:
            out[k] = [x for x in out[k] if k == "faces" or (k, x) in keep]

    def stance(self, upright=False):
        """One way to stand and look: the pose, then the expression, the hands and the view. upright: nothing that needs a wide page, such as lying"""
        out = {k: self.pick(self.g[k], want=(lambda x: not store.level(x)) if upright else None) for k in ("poses", "views")}
        out["faces"] = self.face()
        out["arms"] = [] if any(invent.BUSY.match(x) for x in out["poses"]) else self.pick(self.g["arms"])
        self.few(out)
        return ", ".join(self.heavy(x) for k in STANCE for x in out[k])

    def make(self):
        r, g = self.r, self.g
        out = {"roles": self.pick(g["roles"])}
        bare = lambda x: bool(wear.BARE.match(x))
        out["poses"], out["views"], out["faces"] = self.pick(g["poses"]), self.pick(g["views"]), self.face()
        busy = any(invent.BUSY.match(x) for x in out["poses"])
        out["actions"] = [] if busy else self.pick(g["actions"])
        import pick  # needs this one itself
        out["arms"] = self.pick(g["arms"]) if not busy and all(pick.FREE.match(x) for x in out["actions"]) else []  # only when the hands are free
        self.few(out)
        details = self.pick(g["details"], 1 if self.pg else 4, want=lambda x: not (self.pg and bare(x)))
        out["details"] = details
        out["props"], out["world"] = self.pick(g["props"], FEW["props"], want=lambda x: not store.PLACE.match(x) and not SETTING.search(x)), self.pick(g["world"], FEW["world"])
        # ---- clothes
        worn = []
        if not any(map(bare, details)):
            some = lambda k: g[k]["on"] and bool(g[k]["terms"])
            whole, two = self.likely(g["outfits"]), (self.likely(g["tops"]) + self.likely(g["bottoms"])) / 2
            whole = min(whole, whole / (whole + two) if some("tops") and some("bottoms") else 1)  # a longer list of dresses does not mean that nobody wears a skirt
            if some("outfits") and (r.random() < whole or not some("tops") and not some("bottoms")):
                worn = self.pick(g["outfits"], need=True)
            else:
                worn = [x for k in ("tops", "bottoms") for x in self.pick(g[k], need=True)]
            worn += self.pick(g["shoes"]) + self.pick(g["extras"], FEW["extras"])
        worn = list(dict.fromkeys(worn))
        if self.pg and any(OPEN.search(x) for x in worn) and not any(UNDER.search(x) and not OPEN.search(x) for x in worn):  # nobody wears only a jacket in PG
            worn.insert(0, "shirt")
        # ---- colours: a few that go through the whole outfit
        self.took["worn"], self.took["stood"] = [*out["roles"], *out["props"], *out["world"], *worn], [x for k in (*STANCE, "actions") for x in out[k]]
        dyes = self.pick(g["colours"], 3 if r.random() < .3 else FEW["colours"], need=2, keep=False)
        out["colours"], out["clothes"], n = dyes, [], 0
        for x in worn:
            if dyes and not x.lower().startswith("no ") and wear.PLAIN.match(x) and not wear.TONE.search(x):
                dye = dyes[n % len(dyes)] if n < 2 else r.choice(dyes)  # the first two pieces never have the same one
                x, n = f"{dye} {x}", n + 1
                self.took["worn"].append(dye)
            out["clothes"].append(x)
        on = " ".join(out["clothes"])
        shod = any(invent._slot(x) == "feet" for x in out["clothes"])
        goes = lambda x: worn_with(x, on) and not (shod and same(x) == "barefoot")  # no bikini pull without a bikini
        out["details"] = [x for x in details if goes(x)]
        if lost := len(details) - len(out["details"]):  # another one in its place
            out["details"] += self.pick(g["details"], lost, need=True, want=lambda x: goes(x) and not bare(x) and x not in details)
        self.took["worn"] += out["details"]
        return out


# Who they are, what they wear, then the expression, what they do and how they stand, and last the view:
# the order of Danbooru-trained models such as Illustrious (subject, appearance, clothes, pose, composition)
ORDER = ("world", "roles", "clothes", "props", "details", "faces", "actions", "poses", "arms", "views")


GARMENT = re.compile(r"\b(bikini|leotard|sweater|shirt|skirt|dress|pants|panties|bra|kimono|swimsuit|jacket|coat|shorts|apron|stockings|pantyhose|thighhighs|hoodie|robe|towel|uniform|leggings|jeans|blouse|corset|bodysuit|tank top|crop top)s?\b", re.I)


def worn_with(x, clothes):
    """A word about a garment only goes with an outfit that has it"""
    return all(re.search(rf"\b{m}", clothes, re.I) for m in {g.lower() for g in GARMENT.findall(x)})


_before = OrderedDict()  # {(theme, rating, seed, man): what had its turn when this outfit was made}, so that it can be made again


def make(theme, rating, seed, man=False):
    """(whose role it is, the outfit). The same seed gives the same outfit, as long as the rules stay the same."""
    was = _before.get((theme, rating, str(seed), bool(man)))
    d = Draw(theme, rating, seed, man, None if was is None else set(was))
    got = d.make()
    role = got["roles"][:1]
    people = mix.data().people
    who = next((r.who for r in table("sfw", man).rows if role and r.theme == theme and [_heavy(x)[0] for x in r.role] == role and r.who in people), "")
    return who, ", ".join(dict.fromkeys(d.heavy(x) for k in ORDER for x in got[k]))


def varied(theme, rating, man):
    """The seed of a new outfit at random, of tags that were not used yet. How they stand and what they do is settled later, and counts as used when it is in the picture: see stood."""
    with mix.lock:
        seed, own = random.randrange(1, 10 ** 9), {same(x) for g in of(theme, rating, man)["groups"].values() for x in g["terms"]}
        _before[theme, rating, str(seed), bool(man)] = frozenset(own & spent())
        while len(_before) > 300:
            _before.popitem(last=False)
        d = Draw(theme, rating, str(seed), man, spent())
        d.make()
        use(d.took["worn"])
    return seed


def shares(theme, rating, man, n=100):
    """({word: percent}, {group: {level: percent}}): how often every word really comes up, out of 100 pictures, and how often any word of that column does. 100: the positive prompt has it. -1: the negative prompt has it. -2: something that stands around somebody, which a
    character does not get"""
    no, sure = never(), said(of(theme, rating, man)["positive"])
    seen, had, all_, cols = Counter(), set(), groups(theme, rating, man), Counter()
    lists = [((k, v), {same(x) for x, y in g["terms"].items() if y == v}) for k, g in all_.items() for v in (HIGH, NORMAL, LOW)]
    for i in range(n):  # one picture after the other, as they are really made
        d = Draw(theme, rating, f"share{i}", man, had)
        d.make()
        has = {same(w) for w in (*d.took["worn"], *d.took["stood"], *d.hair().values())}
        seen.update(has)
        cols.update(at for at, tags in lists if has & tags)
        had |= has
    known = lambda k, x: -1 if same(x) in no else 100 if same(x) in sure else -2 if k == "props" and (store.PLACE.match(x) or SETTING.search(x)) else round(100 * seen[same(x)] / n)
    return {x: known(k, x) for k, g in all_.items() for x in g["terms"]}, {k: {v: round(100 * cols[k, v] / n) for v in (HIGH, NORMAL, LOW)} for k in all_}


def listing():
    return {"themes": [{"name": t, "ratings": list(x), "own": may_remove(t), "fixed": published.fixed(t)} for t, x in themes().items()], "publisher": published.here()}


def look(theme, rating, man):
    if rating not in themes().get(theme, {}):
        raise store.Problem(f"The theme {theme} has no rating {store.shown(rating)}.")
    got = of(theme, rating, man)
    return {"groups": [{"key": k, "name": n, "tip": tip, "on": got["groups"][k]["on"], "terms": [{"text": x, "level": v, "force": got["groups"][k]["force"].get(x, 1)} for x, v in got["groups"][k]["terms"].items()]} for k, n, tip in GROUPS],
            "positive": got["positive"], "own": may_remove(theme), "fixed": published.fixed(theme), "publisher": published.here()}
