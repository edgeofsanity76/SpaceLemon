"""The themes: one JSON file, themes.json. A theme has ratings, and a rating has two lists of prompts

    {"format": 2,
     "positive": {"character": "masterpiece, best quality ...", "scene": "masterpiece, best quality, scenery ..."},
     "themes": {"adventure": {"PG": {"character": ["explorer outfit, holding map ..."], "scene": ["explorer outfit, standing on a cliff ..."]}}}}

    character   what somebody wears, does and how they stand, alone on a white page: for making characters, who keep their looks
    scene       a whole scene: the clothes, what they do, the place and the light

How somebody looks is never in this file. It belongs to the character, and the app puts it in front when it makes a picture. So a picture gets

    positive + the tags of the character + one of the prompts of the theme

and a character picture always has the words that keep somebody alone on a white page: white background, simple background, solo, full body. Solo is not in 18+ (wall.one).

What must not be in a picture is the same for every theme: the negative prompt in Advanced (store.negative).

The file that comes with the app is app/defaults/themes.json. One in the prompts folder takes its place: somebody makes that by importing or opening the file."""
import json
import os
import random
import re
import shutil
import threading
import time
from collections import deque
from functools import lru_cache

import invent
import mix
import published
import store
import wear

KINDS = ("character", "scene")
SEXES = ("women", "men")
POSES = 2  # so many tags for the pose from one press of the random button. More work against each other
VIEW = re.compile(r"^(?:from |looking |profile|three-quarter view)", re.I)
ALONE = "(full body, wide shot:1.2)"  # every character picture gets this, whatever the file says; wall.behind puts the white page and solo in front of it
POSITIVE = {"character": "(masterpiece:1.2), (best quality:1.2), (amazing quality:1.2)",
            "scene": "(masterpiece:1.2), (best quality:1.2), (amazing quality:1.2), scenery, detailed background"}
WHO = "1girl, solo, adult woman, (mature female:1.2)"  # for a man store._his makes 1boy of it, and so on
LONGEST, MOST = 2000, 200  # characters in a prompt, prompts in a list


@lru_cache(maxsize=60000)
def same(x):
    """A word without its weight and without a colour that the app may change."""
    x = re.sub(r"^\(+|(?::[\d.]+)?\)+$", "", x.strip()).strip().lower() if x.strip().startswith("(") else x.strip().lower()
    m = invent.DYED.match(x)
    rest = x[len(m[1]) + 1:] if m else x
    return rest if m and wear.PLAIN.match(rest) else x


def _heavy(x):
    """(red boots:1.2) -> ("red boots", 1.2)"""
    m = re.fullmatch(r"\(([^():]+):(\d*\.?\d+)\)", x.strip())
    return (m[1].strip(), float(m[2])) if m else (x.strip(), 1.0)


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


# ---------------------------------------------------------------- hair
LENGTH = re.compile(r"^(?:(?:very|absurdly|extra) )?(?:short|medium|long|(?:shoulder|chin|waist|hip|knee)[ -]length)(?:[ -]length)? hair$", re.I)
FRINGE = re.compile(r"^(?:(?:[\w-]+ )*(?:bangs|fringe)|hair (?:between eyes|over (?:one eye|eyes|both eyes)))$", re.I)
HAIRDO = re.compile(rf"^(?!.*\b(?:pubic|anal|armpit|body|own|hands?|wet|floating|flowers?|scarf|ribbon|bow|ornament|band|clip|pin|colou?rful|{mix.COLOUR})\b)(?:(?:[\w-]+ )*(?:hair|ponytail|pigtails|twintails|twin tails|braids?|cornrows|"
                    r"dreadlocks|locs|updo|curls|drills|ringlets|chignon|topknot|mohawk|afro|mullet|undercut|sidecut|pompadour|quiff|ahoge|sidelocks|buns?)|(?:[\w-]+ )*(?:bob|pixie|hime|wolf|bowl|buzz|crew) cut|inverted bob|hair (?:slicked back|pulled back|down|up|rings|bun))$", re.I)
CROPPED = re.compile(r"\b(?:pixie|bowl|buzz|crew|bob) cut$|\bbob$|^mohawk$", re.I)  # these are short, whatever the length says


def hair_part(x):
    """"length", "fringe", "style" or None"""
    x = _heavy(x)[0]
    return "length" if LENGTH.match(x) else "fringe" if FRINGE.match(x) else "style" if HAIRDO.match(x) else None


# ---------------------------------------------------------------- the file
def path():
    """The themes of the person. When it is not there, those of the app count."""
    return os.path.join(store.settings()["prompts"], "themes.json")


COUNT = re.compile(r"^(?:[1-6]\+?(?:girls?|boys?)|solo|adult (?:woman|man|female|male)|(?:mature )?(?:fe)?male(?: focus)?|white background|simple background)$", re.I)


def of_character(x):
    """Is this about the character, and not about the theme? Hair, eyes, skin, build and who it is belong to them. A white page is what the app takes care of."""
    import pick
    x = _heavy(x)[0]
    return bool(COUNT.match(x) or pick.HAIR.search(x) or pick.EYES.search(x) and not re.match(r"(?:closed|half-closed|open|narrowed|wide|one eye) ", x, re.I) or hair_part(x) or re.fullmatch(r"(?:[\w-]+ )?(?:skin|breasts)|tan", x, re.I))


def _prompts(rows):
    """(the prompts of a list, what was left out because it belongs to the character)"""
    out, gone = [], []
    for text in rows:
        text = " ".join(str(text).split())
        rest = [x for x in bits(text) if x != store.MARK]
        hers = [x for x in rest if of_character(x)]
        gone += hers
        text = ", ".join(x for x in rest if x not in hers)
        if text and text not in out:
            out.append(text)
    return out, gone


def check(text):
    """The text of a theme file -> (what it says, [notes for the person]). Says in plain words what is wrong with it."""
    def once(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise store.Problem(f'"{k}" is in the file twice in the same place. Put the two together, or give one another name.')
            out[k] = v
        return out
    try:
        got = json.loads(str(text or "").lstrip("\ufeff"), object_pairs_hook=once)
    except ValueError as e:
        at = f" Look at line {e.lineno}." if isinstance(e, json.JSONDecodeError) else ""
        raise store.Problem(f"This is not a JSON file that can be read.{at}") from None
    if isinstance(got, dict) and "themes" not in got and "ratings" in got or isinstance(got, dict) and isinstance(got.get("themes"), (list, dict)) and any(
            isinstance(x, dict) and "ratings" in x for x in (got["themes"].values() if isinstance(got["themes"], dict) else got["themes"])):
        raise store.Problem("This is a theme file of an older version, with lists of tags. The themes now have whole prompts: theme, then rating, then character and scene. Export a theme in Advanced to see what a file looks like.")
    if not isinstance(got, dict) or not isinstance(got.get("themes"), dict) or not got["themes"]:
        raise store.Problem('There are no themes in this file. It needs "themes", with the name of each theme and its ratings below that.')
    out, gone, empty = {"positive": dict(POSITIVE), "themes": {}}, [], []
    head = got.get("positive")
    if head is not None:
        if not isinstance(head, dict) or any(k not in KINDS or not isinstance(v, str) for k, v in head.items()):
            raise store.Problem('"positive" needs "character" and "scene", each with its words between quotes.')
        out["positive"].update({k: " ".join(v.replace(store.MARK, "").split()).strip(" ,") for k, v in head.items()})
    for t, rates in got["themes"].items():
        name = store.slug(t.replace(" ", "_")).lower()
        if not name:
            raise store.Problem("A theme in this file has no name.")
        if name in out["themes"]:
            raise store.Problem(f"The theme {name} is in the file twice.")
        if not isinstance(rates, dict):
            raise store.Problem(f'The theme {t} needs its ratings, such as "PG", with "character" and "scene" in each.')
        here = {}
        for r, both in rates.items():
            if store.inner(r) not in store.RATINGS:
                raise store.Problem(f"The theme {t} has a rating that the app does not know: {r}. It can be {', '.join(map(store.shown, store.RATINGS))}.")
            if not isinstance(both, dict) or any(k not in KINDS for k in both):
                raise store.Problem(f'{t}, {r}: this needs "character" and "scene", and nothing else.')
            mine = {}
            for k in KINDS:
                rows = both.get(k, [])
                rows = [rows] if isinstance(rows, str) else rows
                if not isinstance(rows, list) or any(not isinstance(x, str) for x in rows):
                    raise store.Problem(f'{t}, {r}, {k}: this has to be a prompt between quotes, or a list of them.')
                if len(rows) > MOST or any(len(x) > LONGEST for x in rows):
                    raise store.Problem(f"{t}, {r}, {k}: the most is {MOST} prompts, each of {LONGEST} characters.")
                mine[k], out_ = _prompts(rows)
                gone += out_
            if young := next((m[0] for x in (t, *mine["character"], *mine["scene"]) if (m := store.YOUNG.search(x.replace("_", " ")))), ""):
                raise store.Problem(f'{t}, {r}: "{young}" is a word for a child or teenager. The characters of this app are adults only, so take it out.')
            if any(mine.values()):
                here[store.inner(r)] = mine
        if here:
            out["themes"][name] = {r: here[r] for r in _order(here)}
        else:
            empty.append(t)
    if not out["themes"]:
        raise store.Problem("There are no prompts in this file.")
    if store.YOUNG.search(" ".join(out["positive"].values())):
        raise store.Problem('"positive" has a word for a child or teenager. The characters of this app are adults only, so take it out.')
    notes = []
    if gone:
        names = list(dict.fromkeys(gone))
        notes.append(f"Left out, because it belongs to the character and not to a theme: {', '.join(names[:12])}{f' and {len(names) - 12} more' if len(names) > 12 else ''}.")
    if empty:
        notes.append(f"Without a prompt, so left out: {', '.join(empty)}.")
    return out, notes


@lru_cache(maxsize=4)
def _file(p, stamp):
    with open(p, encoding="utf-8-sig") as f:
        return check(f.read())[0]


_all, _key, _looked, _lock, trouble = None, None, -9.0, threading.RLock(), ""


def _load():
    """The file that counts now. Looks at most once a second whether it changed. One that can't be read leaves what was there before; trouble says what is wrong."""
    global _all, _key, _looked, trouble
    if _all and time.monotonic() - _looked < 1:
        return _all
    with _lock:
        p = path() if os.path.isfile(path()) else published.THEMES
        key = p, os.path.getmtime(p)
        if key != _key:
            try:
                _all, trouble = _file(*key), ""
            except (OSError, store.Problem) as e:
                trouble = str(e)
                print("themes", os.path.basename(p), type(e).__name__, e)
                _all = _all or _file(published.THEMES, os.path.getmtime(published.THEMES))
            _key = key
        _looked = time.monotonic()
        return _all


def again():
    global _looked
    _looked = -9.0


def themes():
    """{theme: {rating: {"character": [prompt], "scene": [prompt]}}}. Not to be changed by the one who asks."""
    return _load()["themes"]


def _order(names):
    return [r for r in store.RATINGS if r in names]


def ratings(theme=None):
    """The ratings of one theme, or all there are."""
    if theme is not None:
        return list(themes().get(theme, ()))
    return _order({r for x in themes().values() for r in x})


def prompts(theme, rating, kind="character", man=False):
    """The prompts to choose from. For a man those that say nothing only a woman wears; when all of them do, without those words."""
    rows = themes().get(theme, {}).get(rating, {}).get(kind, [])
    if not man:
        return list(rows)
    good = [x for x in rows if not any(HERS.match(_heavy(y)[0]) for y in bits(x))]
    return [_his(x) for x in good or (y for y in (", ".join(b for b in bits(x) if not HERS.match(_heavy(b)[0])) for x in rows) if y)]


HERS = re.compile(store.NOT_HIS.pattern.replace("|gloves", "") + r"|^.*\b(?:swimsuit|sundress|blouse|hairband|tiara|bonnet|wrap skirt|high heels)$", re.I)  # anybody wears gloves with a uniform


def _his(text):
    for a, b in store.HIS:
        text = re.sub(a, b, text, flags=re.I)
    return text


_lately = {}


def one(theme, rating, kind="character", man=False, but=""):
    """One of the prompts at random: one that was not used in the last pictures, and not but, if there is another."""
    rows = prompts(theme, rating, kind, man)
    if not rows:
        raise store.Problem(f"The theme {theme.replace('_', ' ')} has no {kind} prompt for {store.shown(rating)}. Add one to the theme file, or choose another theme.")
    last = _lately.setdefault((theme, rating, kind, bool(man)), deque(maxlen=MOST))
    old = [x for x in last if x in rows]
    age = {x: len(old) - 1 - old[::-1].index(x) if x in old else -1 for x in rows}  # -1: not used lately
    left = [x for x in rows if x != but] or rows
    got = random.choice([x for x in left if age[x] == min(age[y] for y in left)])
    last.append(got)
    return got


def positive(kind="character"):
    """The words in front of every picture, with the place where the character goes."""
    return ", ".join(x for x in (_load()["positive"][kind], ALONE if kind == "character" else "", WHO, store.MARK) if x)


def make(theme, rating, seed, man=False):
    """A character prompt of the theme for a seed: the same one, as long as the file stays the same. '' when there is none."""
    rows = prompts(theme, rating, "character", man) or prompts(theme, "sfw", "character", man)
    return random.Random(f"{theme}|{rating}|{seed}").choice(rows) if rows else ""


def is_doing(x):
    """Is this something somebody holds in one of the prompts?"""
    return same(x) in _held(id(_load()), _key)


@lru_cache(maxsize=2)
def _held(_, key):
    return frozenset(same(b) for t in themes().values() for both in t.values() for rows in both.values() for x in rows for b in bits(x) if b.lower().startswith("holding "))


def words_of(theme):
    """The name of a theme in words, to find what belongs to it"""
    return set(re.findall(r"[a-z0-9]+", theme.lower()))


# ---------------------------------------------------------------- the file for the person
def written(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def as_text(names=None):
    """The themes as a file. names: only these"""
    got = _load()
    return written({"format": 2, "positive": got["positive"], "themes": {t: {store.shown(r): both for r, both in x.items()} for t, x in got["themes"].items() if not names or t in names}})


def own():
    """The path of the person's own file. Made from what is there now when there is none yet."""
    p = path()
    if not os.path.isfile(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        mix.write(p, as_text())
        again()
    return p


def _away():
    """The person's own file into data/removed, not deleted."""
    if os.path.isfile(path()):
        to = os.path.join(store.DATA, "removed", "themes_" + time.strftime("%Y%m%d_%H%M%S") + f"_{random.randrange(1000):03d}")
        os.makedirs(to, exist_ok=True)
        shutil.move(path(), os.path.join(to, "themes.json"))


def take(text, go=False, merge=False):
    """Themes from a file. go: take them over, not only say what is in it. merge: the themes that are here and not in the file stay."""
    got, notes = check(text)
    now = _load()
    new, stay = got["themes"], [t for t in now["themes"] if t not in got["themes"]]
    if go:
        if merge:
            new = {**now["themes"], **new}
        with _lock:
            _away()
            os.makedirs(os.path.dirname(path()), exist_ok=True)
            mix.write(path(), written({"format": 2, "positive": got["positive"], "themes": {t: {store.shown(r): both for r, both in new[t].items()} for t in sorted(new)}}))
            again()
    return {"notes": notes, "others": stay, "themes": [{"name": t, "new": t not in now["themes"], "ratings": [store.shown(r) for r in x], "character": sum(len(b["character"]) for b in x.values()), "scene": sum(len(b["scene"]) for b in x.values())}
                                                       for t, x in got["themes"].items()]}


def reset():
    """Back to the themes of the app"""
    with _lock:
        _away()
        again()


def listing():
    got = themes()
    return {"file": path() if os.path.isfile(path()) else "", "trouble": trouble, "count": len(got), "ratings": ratings(), "character": sum(len(b["character"]) for x in got.values() for b in x.values()), "scene": sum(len(b["scene"]) for x in got.values() for b in x.values())}


@lru_cache(maxsize=4)
def _never(negative):
    return said(negative)


def never():
    """The tags of the negative prompt that every picture gets."""
    return _never(store.led(store.negative()))


GARMENT = re.compile(r"\b(bikini|leotard|sweater|shirt|skirt|dress|pants|panties|bra|kimono|swimsuit|jacket|coat|shorts|apron|stockings|pantyhose|thighhighs|hoodie|robe|towel|uniform|leggings|jeans|blouse|corset|bodysuit|tank top|crop top)s?\b", re.I)


def worn_with(x, clothes):
    """A word about a garment only goes with an outfit that has it"""
    return all(re.search(rf"\b{m}", clothes, re.I) for m in {g.lower() for g in GARMENT.findall(x)})
