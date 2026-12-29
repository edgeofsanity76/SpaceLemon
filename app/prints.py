"""Things to print with the characters: a deck of playing cards, trading cards and a calendar. Everything is put together from pictures
that are saved already. Only the costumes of the playing cards are drawn by the engine."""
import calendar
import colorsys
import datetime
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import bio
import flags
import card
import heads
import lineup
import mix
import pick
import rules
import store
import wall
import wear

TO = os.path.join(store.DATA if os.environ.get("STUDIO_DATA") else store.HOME, "Cards and calendars")
KINDS = {"deck": "Playing cards", "trade": "Trading cards", "year": "Calendar"}
DPI = 300
EDGE = 30  # white around the picture of a card, in dots
CW, CH = 744, 1039  # 63 x 88 mm, the size of a poker card
PAPER = {"A4": (2480, 3508), "Letter": (2550, 3300)}
SUITS = (("S", "\u2660", (28, 28, 38), "Spades"), ("H", "\u2665", (200, 28, 44), "Hearts"), ("C", "\u2663", (28, 28, 38), "Clubs"), ("D", "\u2666", (200, 28, 44), "Diamonds"))
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
L, M, R = .27, .5, .73
PIPS = {2: [(M, 0), (M, 1)], 3: [(M, 0), (M, .5), (M, 1)], 4: [(L, 0), (R, 0), (L, 1), (R, 1)]}
PIPS[5] = PIPS[4] + [(M, .5)]
PIPS[6] = PIPS[4] + [(L, .5), (R, .5)]
PIPS[7] = PIPS[6] + [(M, .25)]
PIPS[8] = PIPS[7] + [(M, .75)]
PIPS[9] = [(x, y) for x in (L, R) for y in (0, 1 / 3, 2 / 3, 1)] + [(M, .5)]
PIPS[10] = PIPS[9][:8] + [(M, 1 / 6), (M, 5 / 6)]
RARE = {"Common": ((150, 158, 170), 50), "Rare": ((52, 122, 214), 30), "Epic": ((148, 74, 206), 15), "Legendary": ((222, 164, 38), 5)}
STATS = ("Strength", "Speed", "Wit", "Charm", "Luck")
MONTHS = {1: ("winter_holiday", "roaring_twenties"), 2: ("party", "roaring_twenties", "music"), 3: ("feudal_japan", "fantasy"), 4: ("fantasy", "mythic", "medieval"), 5: ("contemporary", "sports"), 6: ("motorsport", "adventure"),
          7: ("beach", "pirate"), 8: ("western", "beach", "desert_nights"), 9: ("work", "steampunk", "culinary"), 10: ("halloween", "gothic"), 11: ("noir", "gothic", "cyberpunk"), 12: ("winter_holiday", "party")}
TINT = {1: "#5b84b8", 2: "#c0567a", 3: "#d98aa6", 4: "#6fa65a", 5: "#4f9a7c", 6: "#d9a032", 7: "#2f9bb5", 8: "#cf7a34", 9: "#a8683c", 10: "#d0641c", 11: "#6d5a78", 12: "#a83240"}
ART = os.path.join(store.DATA, "prints")  # the characters in costume, which are not in Characters
# what the court cards and the jokers wear, with the colours of their suit
DRESS = {"K": ("king, gold crown, {0} royal robe, fur-trimmed cape, gold trim, brocade tunic, belt, boots, holding scepter", "king, gold crown, {0} royal coat, fur-trimmed cape, gold trim, pants, boots, holding scepter"),
         "Q": ("royal consort, gold circlet, {0} royal robe, long cape, gold trim, boots, holding rose", "queen, gold crown, {0} royal gown, long dress, long puffy sleeves, gold trim, necklace, holding rose"),
         "J": ("medieval squire, {0} beret, hat feather, {0} jacket, buttoned jacket, (closed clothes, fully covered chest:1.2), high collar, long sleeves, gold trim, belt, black pants, knee boots, holding sword", "medieval squire, {0} beret, hat feather, {0} jacket, buttoned jacket, (closed clothes, fully covered chest:1.2), high collar, long sleeves, gold trim, belt, black pants, knee boots, holding sword"),
         "*": ("jester, jester cap, bells, {0} harlequin costume, diamond pattern, ruff collar, long sleeves, striped pants, pointy shoes, juggling", "jester, jester cap, bells, {0} harlequin costume, diamond pattern, ruff collar, long sleeves, striped pants, pointy shoes, juggling")}
COVERED = "nsfw, (cleavage, cleavage cutout, open clothes, plunging neckline, see-through:1.4), bare legs, bare shoulders, midriff, navel, underboob, sideboob, highleg, leotard, revealing clothes, skirt lift, underwear"  # not in the costumes of a PG deck
MODEST = "(closed clothes, fully covered chest:1.2), high collar"  # the queen of a PG deck. The others wear enough already
BARE = re.compile(r"^(?:revealing clothes|sensitive|nsfw|cleavage)$", re.I)  # in the fixed words of some themes, also in PG
DYE = ("black", "red", "dark blue", "white")
MOST = 60  # trading cards in one go
lock = threading.RLock()


# ---------------------------------------------------------------- what was chosen
def _file():
    return os.path.join(store.DATA, "prints.json")


def _all():
    return store.read_json(_file(), {}).get(store.current()["id"] or "main") or {}


def _keep(plan):
    with lock:
        every = store.read_json(_file(), {})
        every.setdefault(store.current()["id"] or "main", {})[plan["kind"]] = plan
        store.write_json(_file(), every)
        used = {s.get("art") for x in every.values() for p in x.values() for s in p["slots"]}
        for x in os.listdir(ART) if os.path.isdir(ART) else []:  # costumes of a deck that is gone
            if x[:-4] not in used:
                try:
                    os.remove(os.path.join(ART, x))
                except OSError:  # it is being shown: the next time
                    pass
    return plan


def get(kind):
    plan = _all().get(kind)
    if not plan:
        raise store.Problem("There is nothing here yet. Press Make first.")
    return plan


def renamed(library, places):
    """Pictures got another place: a character has a new name."""
    with lock:
        every = store.read_json(_file(), {})
        for plan in (every.get(library or "main") or {}).values():
            for s in plan["slots"]:
                s["f"] = places.get(s.get("f"), s.get("f"))
        if every:
            store.write_json(_file(), every)


def _ratings(plan):
    """The ratings its pictures come from: one, or several when every card has a random one"""
    return plan.get("ratings") or [plan["rating"]]


def _pool(ratings, names=None):
    want = {store._plain(n) for n in names or []}
    out = [x for x in store.library() if x["rating"] in ratings and (not want or store._plain(x["name"]) in want)]
    if not out:
        raise store.Problem("There are no pictures for this. Choose another rating, theme or character.")
    return out


class Deal:
    """Gives out pictures at random. Everybody gets a turn before anybody comes back, and then it is another picture of them if there is one. The ratings take turns as well."""
    def __init__(self, pool, slots=(), r=random):
        self.pool, self.r, self.who, self.pics, self.born, self.rated = pool, r, {}, {}, set(), {}
        at = {x["f"]: x for x in pool}
        for s in slots:
            if x := at.get(s.get("f")):
                self.count(x)
            elif g := (s.get("born") or {}).get("rating"):
                self.rated[g] = self.rated.get(g, 0) + 1

    def count(self, x):
        self.who[x["name"]] = self.who.get(x["name"], 0) + 1
        self.pics[x["f"]] = self.pics.get(x["f"], 0) + 1
        self.rated[x["rating"]] = self.rated.get(x["rating"], 0) + 1

    def rating(self, ratings):
        """For somebody without a picture: the rating that had the fewest cards"""
        got = min(ratings, key=lambda g: (self.rated.get(g, 0), self.r.random()))
        self.rated[got] = self.rated.get(got, 0) + 1
        return got

    def new(self, x):
        return not self.who.get(x["name"])

    def take(self, *wishes, plain=False, pool=None):
        """pool: only from these pictures. wishes: tests, the best first. The first one that somebody new fits is used, then the first one that anybody fits. plain: rather a picture without a background"""
        pool = self.pool if pool is None else pool
        have = [[x for x in pool if w(x)] for w in wishes] + [pool]
        some = next((h for h in have if any(map(self.new, h))), None) or next(h for h in have if h)
        order = sorted(some, key=lambda x: (self.who.get(x["name"], 0), self.rated.get(x["rating"], 0), self.pics.get(x["f"], 0), self.r.random()))
        x = next((x for x in order[:8] if not scenic(x["f"])), order[0]) if plain else order[0]
        self.count(x)
        return x["f"]


def _is_man(x):
    return bool((mix.data().people.get(x["name"]) or {}).get("man"))


def _per(v):
    """How many cards go on a page. 0: as many as fit"""
    return _whole(v or 0, 0, 9, "Cards per page")


def _arranged(r, own, paper):
    """How the cards lie on the pages for Cricut. own: the places that this set has already. The last ones that somebody made are there for every set"""
    if r.get("lie") != "own":
        return {"lie": _lie(r)}
    if r.get("own"):
        own = _own(r["own"], paper)
        store.save_settings(own_cards=own)
    own = own or store.settings().get("own_cards")
    return {"lie": "own", "own": own} if own else {"lie": "side"}


def _words(scene):
    """What stands behind a costume: "" a soft colour, "auto" a place that fits the theme of the character, or a place in words"""
    return " ".join(str(scene or "").split()).strip(" ,")[:600]


def behind(kind, scene):
    """The background of the costumes that are drawn from now on. What is drawn already stays."""
    with lock:
        plan = get(kind)
        if plan.get("scene", "") != _words(scene):
            plan["scene"] = _words(scene)
            _keep(plan)


def _theme(i, plan):
    """The theme that was chosen for this card, or "". The jokers belong to no suit: they only have one when all suits have the same."""
    if plan["kind"] != "deck":
        return plan["theme"]
    return plan["themes"][i // 13] if i < 52 else plan["themes"][0] if len(set(plan["themes"])) == 1 else ""


def _of_theme(i, plan, pool):
    """A theme that was chosen counts for every card: rather the same people once more than somebody from another theme."""
    theme = _theme(i, plan)
    return [x for x in pool if x["theme"] == theme] if theme else pool


def _wishes(kind, i, plan):
    """What a place would like to have."""
    if kind == "deck":
        sex = {11: lambda x: not _is_man(x), 12: _is_man}.get(i % 13 if i < 52 else -1)
        return [sex] if sex else []
    if plan["theme"]:
        return []
    return [(lambda t: lambda x: x["theme"] == t)(t) for t in MONTHS[i + 1]] if kind == "year" else []


def deal(kind, r):
    """A new deck, set or calendar. r: rating, theme, names, and what belongs to the kind. rating can be random: every card gets a picture with one of ratings"""
    if kind not in KINDS:
        raise store.Problem("Choose playing cards, trading cards or a calendar.")
    rating, names = str(r.get("rating") or "sfw"), [str(x) for x in r.get("names") or []]
    known = set(store.themes()) | {x["theme"] for x in store.library()}
    theme = lambda t: t if t in known else ""
    plan = {"kind": kind, "rating": rating, "theme": theme(r.get("theme")), "names": names, "name": " ".join(str(r.get("name") or "").split())[:60], "paper": r.get("paper") if r.get("paper") in PAPER else "A4", "per": _per(r.get("per")), **_arranged(r, None, r.get("paper") if r.get("paper") in PAPER else "A4")}
    if kind == "deck":
        t = (list(r.get("themes") or []) + [""] * 4)[:4]
        plan.update(every=bool(r.get("every")), costume=r.get("costume") is not False, scene=_words(r.get("scene")), themes=[theme(x) or plan["theme"] for x in t], back=_colour(r.get("back"), "#8c1d2f"))
        n = 54
    elif kind == "trade":
        n = _whole(r.get("count") or 9, 1, MOST, "How many cards")
        plan.update(back=_colour(r.get("back"), "#26315c"))
    else:
        n = 12
        plan.update(year=_whole(r.get("year") or _next_year(), 1900, 2200, "The year"), wide=bool(r.get("wide")))
    if rating == "random":
        plan["ratings"] = [x for x in store.known() if x in (r.get("ratings") or [])]
        if not plan["ratings"]:
            raise store.Problem("Tick at least one rating.")
    pool = _pool(_ratings(plan), names)
    if plan["theme"] and kind != "deck":
        pool = [x for x in pool if x["theme"] == plan["theme"]]
        if not pool:
            raise store.Problem("There are no pictures for this. Choose another rating, theme or character.")
    d, slots = Deal(pool), []
    if kind == "trade" and names:
        n = max(n, len({x["name"] for x in pool})) if not r.get("count") else n
    first = {i: k for k, i in enumerate(sorted(range(n), key=lambda i: kind == "deck" and rank(i) not in ("K", "Q")))}  # kings and queens choose first, or a jack takes the only man
    for i in sorted(range(n), key=first.get):
        if kind == "deck" and i < 52 and i % 13 < 10 and not plan["every"]:
            slots.append((i, {}))
            continue
        s = _someone(d, kind, i, plan)
        if kind == "trade":
            s["rare"] = random.choices(list(RARE), [v[1] for v in RARE.values()])[0]
        slots.append((i, s))
    plan["slots"] = [s for _, s in sorted(slots, key=lambda x: x[0])]
    return _keep(plan)


def _someone(d, kind, i, plan):
    """Who comes on this card. A king is a man and a queen is a woman: when there is nobody left for it, somebody new is made up."""
    who, pool = rank(i) if kind == "deck" and plan["costume"] else "", _of_theme(i, plan, d.pool)
    if who in ("K", "Q") and not any(_is_man(x) == (who == "K") and d.new(x) for x in pool):
        name = store.random_name([*d.born, *((s.get("born") or {}).get("name", "") for s in plan.get("slots", []))], who == "K")
        d.born.add(name)
        look = store.choose(store.LOOK_MAN if who == "K" else store.LOOK)
        return {"f": None, "costume": True, "born": {"name": name, "man": who == "K", "rating": d.rating(_ratings(plan)), "look": pick.in_tone(look, bio.tone(name, "", now=pick.skin(look)))}}
    if not pool:
        raise store.Problem(f"There is nobody else with a picture in the theme {_theme(i, plan)}. Choose another theme{f' for {SUITS[i // 13][3]}' if kind == 'deck' and i < 52 else ''}, or more characters.")
    return {"f": d.take(*_wishes(kind, i, plan), plain=kind != "year", pool=pool), **({"costume": True} if who else {})}


def rank(i):
    """K, Q or J, * for a joker, and "" for the other cards"""
    return "*" if i >= 52 else RANKS[i % 13] if i % 13 > 9 else ""


def costume(kind, i):
    """What the engine is asked for: the character of this card, dressed as a king, queen, jack or joker."""
    plan = get(kind)
    s, dye = plan["slots"][i], ("red and black", "purple and green")[i - 52] if i >= 52 else DYE[i // 13]
    x = next((x for x in store.library() if x["f"] == s["f"]), None) if s.get("f") else None
    rating = plan["rating"] if plan["rating"] != "random" else x["rating"] if x else (s.get("born") or {}).get("rating") or _ratings(plan)[0]
    same = {"rating": rating, "outfit": "mine", "posed": True, "clothes": False, "count": 1, "review": False, "crop": False, "shape": "portrait", **({"negative_how": "add", "negative_own": COVERED} if rating == "sfw" else {}), "print": {"kind": kind, "i": i, "who": _who(s)},
            **({"scene": plan["scene"], "create": True, "shot": "thigh"} if plan.get("scene") else {})}  # a place fills the card, so they are drawn from closer by. Without one, the figure is cut out and made to fit
    end, bare = ", standing, looking at viewer", rating != "sfw"
    if rank(i) == "Q" and not bare and not (s["born"]["man"] if s.get("born") else x and _is_man(x)):
        end = f", {MODEST}{end}"
    common = lambda *at: (lambda text: text if bare else wall.drop(text, BARE))(mix.shared(*at)[0])
    if b := s.get("born"):
        some = [t for t in (plan["themes"][i // 13], "medieval", *store.themes()) if t in store.themes()]
        theme = next((t for t in some if rating in rules.ratings(t)), some[0] if some else "")
        return {"label": f"{b['name']}, {rating}, {theme}, ", "theme": theme, "man": b["man"], "look": b["look"], "prompt": DRESS[rank(i)][0 if b["man"] else 1].format(dye) + end, "common": common(theme, rating, b["man"]), **same}
    if not x:
        raise store.Problem("The picture of this character is gone. Choose somebody else for this card.")
    p, had = mix.data().people.get(x["name"]), {}
    if not p:
        had = store.prompt_of(x["f"])
    look = p["look"] if p else pick.look(had.get("prompt") or "")
    man = p["man"] if p else store.man(had.get("prompt") or "")
    words = mix.join(look, DRESS[rank(i)][0 if man else 1].format(dye))
    # simple and fixed: a crown should not depend on what a theme likes
    return {"label": f"{x['name']}, {rating}, {x['theme']}, ", "theme": x["theme"], "man": man, "prompt": words + end, "common": common(x["theme"], rating, man), **same}


def _who(s):
    return s.get("f") or "new:" + (s.get("born") or {}).get("name", "")


def arrived(j, path):
    """A costume is drawn: it goes onto its card, unless somebody else is on it by now."""
    p = j["print"]
    os.makedirs(ART, exist_ok=True)
    with lock:
        plan = (store.read_json(_file(), {}).get(j.get("library") or "main") or {}).get(p["kind"])
        s = plan["slots"][p["i"]] if plan and p["i"] < len(plan["slots"]) else {}
        if not s.get("costume") or _who(s) != p["who"]:
            return False
        shutil.copyfile(path, os.path.join(ART, j["id"] + ".png"))
        s["art"] = j["id"]
        if (store.current()["id"] or "main") == (j.get("library") or "main"):
            _keep(plan)
        else:
            every = store.read_json(_file(), {})
            every[j.get("library") or "main"][p["kind"]] = plan
            store.write_json(_file(), every)
        return True


def _next_year():
    now = datetime.date.today()
    return now.year + (now.month > 6)


def _whole(v, low, high, what):
    try:
        n = int(str(v).strip())
    except ValueError:
        n = low - 1
    if not low <= n <= high:
        raise store.Problem(f"{what}: a whole number from {low} to {high}.")
    return n


def _colour(v, other):
    return v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v or "")) else other


def change(kind, r):
    """Something small: another picture or rarity on one card (i), or the name, paper, colour or year."""
    with lock:
        plan = get(kind)
        if r.get("i") is not None:
            i = int(r["i"])
            if not 0 <= i < len(plan["slots"]) or not plan["slots"][i]:
                raise store.Problem("There is no character on this card.")
            s = plan["slots"][i]
            if r.get("f"):
                store.sticker_path(r["f"])
                s["f"] = r["f"]
                for k in ("art", "costume", "born"):
                    s.pop(k, None)
                if r.get("costume"):
                    s["costume"] = True
            elif r.get("rare") in RARE:
                s["rare"] = r["rare"]
            else:
                pool = [x for x in _pool(_ratings(plan), plan["names"]) if x["f"] != s["f"]]
                if not pool:
                    raise store.Problem("There is no other picture for this card.")
                rare = s.get("rare")
                s = plan["slots"][i] = _someone(Deal(pool, plan["slots"]), kind, i, plan)
                if rare:
                    s["rare"] = rare
        if "per" in r:
            plan["per"] = _per(r["per"])
        if "lie" in r:
            plan.pop("upright", None)
            plan.update(_arranged(r, plan.get("own"), plan["paper"]))
        for k, to in (("name", lambda v: " ".join(str(v).split())[:60]), ("paper", lambda v: v if v in PAPER else "A4"), ("back", lambda v: _colour(v, plan.get("back"))), ("edge", lambda v: v if v in EDGES else EDGES[0]), ("wide", bool), ("year", lambda v: _whole(v, 1900, 2200, "The year"))):
            if k in r and (k in plan or k == "edge"):  # decks from before have no edge
                plan[k] = to(r[k])
        return _keep(plan)


def path(f):
    """The file of a picture: one of the library, or a costume that was made for a card."""
    return os.path.join(ART, f[5:] + ".png") if f.startswith("made:") else store.sticker_path(f)


def _where(plan, i):
    """What stands on this card: the costume when it is drawn, otherwise the picture."""
    art_ = plan["slots"][i].get("art")
    return "made:" + art_ if art_ and os.path.isfile(path("made:" + art_)) else _from(plan, i)


def _from(plan, i):
    """The picture on this card. One that moved, for example to another rating, is replaced by another one of the same character."""
    f = plan["slots"][i].get("f")
    if not f:
        return None
    lib = store.library()
    if any(x["f"] == f for x in lib):
        return f
    theme, name = f.split("/")[0], f.split("/")[1].replace("_", " ") if f.count("/") else ""
    same = [x for x in lib if x["name"] == name and x["rating"] in _ratings(plan)]
    return next((x["f"] for x in sorted(same, key=lambda x: x["theme"] != theme)), None)


def title(plan, i):
    if plan["kind"] == "year":
        return calendar.month_name[i + 1]
    if plan["kind"] == "trade":
        return f"Card {i + 1}"
    return "Joker" if i >= 52 else f"{ {'A': 'Ace', 'J': 'Jack', 'Q': 'Queen', 'K': 'King'}.get(RANKS[i % 13], RANKS[i % 13]) } of {SUITS[i // 13][3]}"


def show(plan):
    """What the window needs. key: changes when the card looks different"""
    if not plan:
        return None
    names, rest = {x["f"]: x["name"] for x in store.library()}, {k: v for k, v in plan.items() if k not in ("slots", "names", "made", "per", "upright", "lie", "own", *(() if plan["kind"] == "year" else ("paper",)), *(("name",) if plan["kind"] == "deck" else ()))}
    cards = []
    for i, s in enumerate(plan["slots"]):
        f, on = _from(plan, i), _where(plan, i)
        said = bio.saved(names[f]) if f in names and plan["kind"] == "trade" else None
        when = os.path.getmtime(path(on)) if on else 0
        cards.append({"i": i, "f": f, "name": (s.get("born") or {}).get("name") or names.get(f, ""), "title": title(plan, i), "rare": s.get("rare", ""), "costume": bool(s.get("costume")), "dressed": bool(on and on != f), "gone": bool(s) and not on and not s.get("born"), "key": hashlib.md5(json.dumps([rest, s, on, when, said, len(plan["slots"])]).encode()).hexdigest()[:12]})
    if plan["kind"] != "year":
        cards.append({"i": -1, "f": None, "name": "", "title": "The back", "rare": "", "costume": False, "dressed": False, "gone": False, "key": hashlib.md5(json.dumps(rest).encode()).hexdigest()[:12]})
    return {**{k: v for k, v in plan.items() if k not in ("slots", "made")}, "lie": _lie(plan), "own": plan.get("own") or store.settings().get("own_cards"), "cards": cards}


# ---------------------------------------------------------------- pictures
@lru_cache(maxsize=90)
def _art(path, when):
    with Image.open(path) as im:
        im = im.convert("RGBA")
    back = wear.scenic(im)
    if not back and (box := im.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()):
        im = im.crop(box)
    im.thumbnail((2600, 2600) if back else (1700, 1700), Image.LANCZOS)
    return im, back


def art(f):
    """(picture, has it a background?) of a character, without empty edges"""
    p = path(f)
    return _art(p, os.path.getmtime(p))


def scenic(f):
    try:
        return art(f)[1]
    except (OSError, store.Problem):
        return False


@lru_cache(maxsize=2000)
def _head(path, when):
    with heads.one:
        x0, y0, x1, y1 = heads.where(_art(path, when)[0])[0]
    return (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0


def head(f):
    p = path(f)
    return _head(p, os.path.getmtime(p))


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mixed(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


@lru_cache(maxsize=200)
def _main(path, when):
    """The colour a picture is about."""
    im = _art(path, when)[0]
    page = Image.new("RGBA", im.size, "white")
    page.alpha_composite(im)
    got = card.colours(page.convert("RGB"))
    return max(got, key=lambda c: (max(c) - min(c)) * (1 if sum(c) < 640 else .5), default=(90, 100, 130))


def tone(f, light, strong=.5):
    """The colour of a picture, as light as is asked."""
    p = path(f)
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in _main(p, os.path.getmtime(p))))
    return tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, light, min(s, strong)))


def shade(size, a, b):
    """From colour a at the top to colour b at the bottom."""
    k = Image.linear_gradient("L").resize(size)
    return Image.composite(Image.new("RGB", size, b), Image.new("RGB", size, a), k)


@lru_cache(maxsize=400)
def _font(name, size):
    return ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name), size)


def font(size, name="segoeuib.ttf"):
    try:
        return _font(name, round(size))
    except OSError:
        return card.font(round(size), name.endswith("b.ttf"))


def fit(text, size, wide, name="segoeuib.ttf"):
    while size > 12 and font(size, name).getlength(text) > wide:
        size -= 1
    return font(size, name)


def window(f, w, h, a, b, near=.5):
    """A character who fills a frame: what does not fit is cut off, but never the head. near: how large the head may get, as a part of the shorter side"""
    im, back = art(f)
    if back:  # with a background: it fills the frame, with the head in view
        k = max(w / im.width, h / im.height)
        im = im.resize((max(w, round(im.width * k)), max(h, round(im.height * k))), Image.LANCZOS)
        x, y, _ = (v * k for v in head(f))
        left, top = min(max(0, round(x - w / 2)), im.width - w), min(max(0, round(y - h * .35)), im.height - h)
        return im.crop((left, top, left + w, top + h)).convert("RGB")
    page = shade((w, h), a, b).convert("RGBA")
    k, left, top = filled(im, head(f), w, h, near)
    x0, y0, x1, y1 = max(0, -left / k), max(0, -top / k), min(im.width, (w - left) / k), min(im.height, (h - top) / k)
    pic = im.crop((int(x0), int(y0), math.ceil(x1), math.ceil(y1)))
    pic = pic.resize((max(1, round(pic.width * k)), max(1, round(pic.height * k))), Image.LANCZOS)
    at = round(left + int(x0) * k), round(top + int(y0) * k)
    over = Image.new("RGBA", (w, h))
    over.paste(pic, at, pic)
    soft = Image.new("L", (w, h), 0)
    soft.paste(over.getchannel("A").point(lambda v: v // 3), (6, 8))
    dark = Image.new("RGBA", (w, h))
    dark.putalpha(soft.filter(ImageFilter.GaussianBlur(9)))
    page.alpha_composite(dark)
    page.alpha_composite(over)
    return page.convert("RGB")


def filled(im, face, w, h, near=.5):
    """(scale, left, top) that make a cut-out figure fill a frame, with the head in view."""
    (x, y, side), solid, s = face, np.asarray(im.getchannel("A"), np.float32), min(w, h)
    above = max(0, y - side / 2)
    high = 0 if above <= side * .6 else above - side * .35  # a hat is shown; a raised arm or a staff may be cut off
    k = h / im.height
    for _ in range(4):  # as wide as the body is in the part that is shown, without thin things such as a sword
        rows = np.cumsum(solid[int(high):max(int(high) + 1, math.ceil(high + h / k))].sum(0))
        l, r = (int(np.searchsorted(rows, rows[-1] * q)) for q in (.03, .97))
        k = max(min(w / max(1, r - l), near * s / side), min(h * .97 / (im.height - high), 1.24 * near * s / side))
    half = w / k / 2
    mid = min(max(x, l + half), r - half) if r - l > half * 2 else (l + r) / 2
    mid = min(max(mid, x + side * .55 - half), x - side * .55 + half) if side * 1.1 < half * 2 else x
    top = h * .03 - high * k
    return k, w / 2 - mid * k, max(top, h - im.height * k)


def rounded(im, r=38):
    """Round corners, as a card has them."""
    big = Image.new("L", (im.width * 2, im.height * 2), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), r * 2, fill=255)
    out = im.convert("RGBA")
    out.putalpha(big.resize(im.size, Image.LANCZOS))
    return out


# ---------------------------------------------------------------- playing cards
def both_ways(im, what, *at):
    """Puts something on a card twice: also upside down in the other corner."""
    im.paste(what, at, what)
    turned = what.rotate(180)
    im.paste(turned, (im.width - at[0] - what.width, im.height - at[1] - what.height), turned)


def sign(suit, size, colour):
    """The sign of a suit, cut out."""
    f = font(size * 1.5, "seguisym.ttf")
    im = Image.new("RGBA", (round(size * 2.4), round(size * 2.4)))
    ImageDraw.Draw(im).text((im.width / 2, im.height / 2), suit, font=f, fill=colour, anchor="mm")
    im = im.crop(im.getchannel("A").getbbox() or (0, 0, 1, 1))
    k = size / im.height
    return im.resize((max(1, round(im.width * k)), size), Image.LANCZOS)


def corner(rank, suit, colour):
    im = Image.new("RGBA", (104, 190))
    d = ImageDraw.Draw(im)
    f = fit(rank, 104, 92, "timesbd.ttf")
    d.text((52, 88), rank, font=f, fill=colour, anchor="ms")
    s = sign(suit, 62, colour)
    im.alpha_composite(s, ((104 - s.width) // 2, 108))
    return im


def framed(im, pic, c, tab):
    """The picture fills the card up to a small edge. The signs stand on tabs that are cut out of its corners."""
    m, (tw, th) = EDGE, tab
    big = Image.new("L", (CW * 2, CH * 2), 0)
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((m * 2, m * 2, (CW - m) * 2, (CH - m) * 2), 44, fill=255)
    for x0, y0, x1, y1 in ((-60, -60, tw, th), (CW - tw, CH - th, CW + 60, CH + 60)):
        d.rounded_rectangle((x0 * 2, y0 * 2, x1 * 2, y1 * 2), 44, fill=0)
    inner = big.filter(ImageFilter.MinFilter(9)).resize((CW, CH), Image.LANCZOS)
    im.paste(c, (0, 0), big.resize((CW, CH), Image.LANCZOS))
    page = Image.new("RGB", (CW, CH), c)
    page.paste(pic, (m, m))
    im.paste(page, (0, 0), inner)


def playing(plan, i):
    im = Image.new("RGB", (CW, CH), (255, 254, 250))
    d, f = ImageDraw.Draw(im), _where(plan, i)
    if i >= 52:
        c = (200, 28, 44) if i == 52 else (28, 28, 38)
        w, h = CW - 2 * EDGE, CH - 2 * EDGE
        framed(im, window(f, w, h, tone(f, .87), tone(f, .62)) if f else shade((w, h), (235, 235, 240), (200, 200, 210)), c, (96, 420))
        word = Image.new("RGBA", (80, 420))
        for k, ch in enumerate("JOKER"):
            ImageDraw.Draw(word).text((40, 40 + k * 72), ch, font=font(66, "timesbd.ttf"), fill=c, anchor="mm")
        both_ways(im, word, 10, 24)
        return im
    _, suit, c, _ = SUITS[i // 13]
    n, rank = i % 13 + 1, RANKS[i % 13]
    if plan["slots"][i]:
        w, h = CW - 2 * EDGE, CH - 2 * EDGE
        framed(im, window(f, w, h, tone(f, .87), tone(f, .62)) if f else shade((w, h), (235, 235, 240), (200, 200, 210)), c, (118, 212))  # once and upright, not mirrored
    elif n == 1:
        s = sign(suit, 330, c)
        im.paste(s, ((CW - s.width) // 2, (CH - s.height) // 2), s)
    else:
        s = sign(suit, 142, c)
        for x, y in PIPS[n]:
            p = s if y <= .5 else s.rotate(180)
            im.paste(p, (round(CW * x - s.width / 2), round(190 + (CH - 380) * y - s.height / 2)), p)
    both_ways(im, corner(rank, suit, c), 10, 22)
    return im


def pattern(c, w, h, step=62):
    """The net on the back of a card, in any size. It comes back every step dots, in both directions."""
    net = Image.new("RGB", (w, h), c)
    d, light, r = ImageDraw.Draw(net), mixed(c, (255, 255, 255), .82), 11
    for k in range(-(h // step + 1) * step, w + h + step, step):
        d.line((k, 0, k + h, h), fill=mixed(c, (255, 255, 255), .45), width=4)
        d.line((k - h % step, h, k - h % step + h, 0), fill=mixed(c, (255, 255, 255), .45), width=4)
    for y in range(-step, h + step, step // 2):
        for x in range(-step, w + step, step):
            cx = x + (step // 2 if (y // (step // 2)) % 2 else 0)
            d.ellipse((cx - r / 2, y - r / 2, cx + r / 2, y + r / 2), fill=light)
    return net


# The backs are one pattern over the whole area of the cards, or every card has a back of its own: with a frame, or with a pattern that runs over the edge
EDGES = ("sheet", "frame", "full")


def _edge(plan):
    return plan.get("edge") if plan.get("edge") in EDGES else EDGES[0]


def _net(mids, step=62):
    """-> (a place where the net has a point, how far its points are apart), so that every card gets the same piece of it, with a point in its middle"""
    mids = sorted(set(mids))
    gaps = np.diff(mids)
    if not len(gaps) or max(gaps) - min(gaps) > 12:  # one card, or places without a rhythm
        return mids[0], step
    gap = float(gaps.mean())
    return float(np.mean([m - i * gap for i, m in enumerate(mids)])), gap / max(1, round(gap / step))


def over(plan, boxes, size, more=60):
    """One pattern behind all cards, and 5 mm around them. Nothing in it can be out of the middle, so nobody sees when the printer is a little off."""
    left, top, right, bottom = (max(0, min(b[0] for b in boxes) - more), max(0, min(b[1] for b in boxes) - more),
                                min(size[0], max(b[2] for b in boxes) + more), min(size[1], max(b[3] for b in boxes) + more))
    (x, dx), (y, dy), w, h = _net([(b[0] + b[2]) / 2 for b in boxes]), _net([(b[1] + b[3]) / 2 for b in boxes]), right - left, bottom - top
    fx, fy = 62 / dx, 62 / dy
    net = pattern(rgb(plan["back"]), math.ceil(w * fx) + 310, math.ceil(h * fy) + 310)
    im = Image.new("RGB", size, "white")
    im.paste(net.transform((w, h), Image.Transform.AFFINE, (fx, 0, 124 + (left - x) * fx % 62, 0, fy, 124 + (top - y) * fy % 62), Image.Resampling.BICUBIC), (left, top))
    return im


def back(plan, more=0):
    """more: so many dots around the card, to print behind it"""
    c, (W, H) = rgb(plan["back"]), (CW + 2 * more, CH + 2 * more)
    light, full = mixed(c, (255, 255, 255), .82), _edge(plan) != "frame"
    im = Image.new("RGB", (W, H), (255, 254, 250))
    d = ImageDraw.Draw(im)
    if full:  # a point of the net is in the middle, so it is the same whichever way it is held
        x, y = 124 + -(CW // 2) % 62 - more, 124 + -(CH // 2) % 62 - more  # away from the edges of the net, where its lines end
        im.paste(pattern(c, CW + 310, CH + 310).crop((x, y, x + W, y + H)), (0, 0))
    else:
        m, net = 40, pattern(c, CW, CH)
        half = net.crop((0, 0, CW, CH // 2))  # the same whichever way it is held
        net.paste(half.rotate(180), (0, CH - CH // 2))
        im.paste(net.crop((m, m, CW - m, CH - m)), (m + more, m + more))
        d.rectangle((m + more, m + more, CW - m + more, CH - m + more), outline=c, width=6)
        d.rectangle((m + 18 + more, m + 18 + more, CW - m - 18 + more, CH - m - 18 + more), outline=light, width=4)
    if _edge(plan) == "sheet":  # nothing in the middle: it is a piece of the pattern
        return im
    x, y, a = W / 2, H / 2, 150
    d.ellipse((x - a, y - a, x + a, y + a), fill=c, outline=light, width=8)
    d.ellipse((x - a + 20, y - a + 20, x + a - 20, y + a - 20), outline=light, width=3)
    s = sign("\u2726", 170, (*light, 255))
    im.paste(s, (round(x - s.width / 2), round(y - s.height / 2)), s)
    return im


# ---------------------------------------------------------------- trading cards
def stats(name, look, rare):
    """Five numbers that stay the same for a character. The look and the rarity help a little."""
    r = random.Random("stats" + store._plain(name))
    out = {k: r.randint(28, 82) for k in STATS}
    for k, p in (("Strength", r"muscular|toned|abs|broad shoulders"), ("Speed", r"slim|slender|long legs|tail"), ("Wit", r"glasses|\bold\b|mature male"), ("Charm", r"freckles|mole|dimples|long eyelashes")):
        if re.search(p, look or "", re.I):
            out[k] += 14
    more = {"Rare": 4, "Epic": 9, "Legendary": 16}.get(rare, 0)
    return {k: min(99, v + more) for k, v in out.items()}


def trading(plan, i):
    f, rare = _where(plan, i), plan["slots"][i].get("rare") or "Common"
    c, x = RARE[rare][0], next((x for x in store.library() if x["f"] == f), None)
    im = shade((CW, CH), mixed(c, (255, 255, 255), .45), mixed(c, (0, 0, 0), .25))
    d = ImageDraw.Draw(im)
    if not x:
        d.text((CW / 2, CH / 2), "This picture is gone", font=font(40), fill="white", anchor="mm")
        return im
    p = mix.data().people.get(x["name"]) or {}
    who, dark = bio.of(x["name"], "", x["theme"], False), tone(f, .16, .45)
    e = 26
    d.rounded_rectangle((e, e, CW - e, CH - e), 24, fill=dark)
    d.text((e + 26, 72), x["name"], font=fit(x["name"], 46, CW - 2 * e - 190), fill="white", anchor="lm")
    stars = "\u2605" * (list(RARE).index(rare) + 1)
    d.text((CW - e - 24, 70), stars, font=font(32, "seguisym.ttf"), fill=mixed(c, (255, 255, 255), .35), anchor="rm")
    box = (e + 16, 112, CW - e - 16, 640)
    w, h = box[2] - box[0], box[3] - box[1]
    pic = window(f, w, h, tone(f, .84), tone(f, .55), .46)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=255)
    im.paste(pic, box[:2], mask)
    d.rounded_rectangle((box[0], box[1], box[2] - 1, box[3] - 1), 16, outline=c, width=5)
    if sign := flags.flag(who["home"], 48):  # in the corner of the picture
        im.paste(sign, (box[2] - 22 - sign.width, box[1] + 22), sign)
    theme = x["theme"].replace("_", " ").capitalize()
    d.rounded_rectangle((box[0] + 40, 618, box[2] - 40, 664), 23, fill=c)
    d.text((box[0] + 62, 641), theme, font=fit(theme, 27, 330), fill="white", anchor="lm")
    d.text((box[2] - 62, 641), rare, font=font(27), fill="white", anchor="rm")
    y, wide = 700, 176
    for k, v in stats(x["name"], p.get("look"), rare).items():
        d.text((e + 28, y), k, font=font(25, "segoeui.ttf"), fill=(226, 228, 236), anchor="lm")
        d.rounded_rectangle((e + 140, y - 7, e + 140 + wide, y + 7), 7, fill=mixed(dark, (255, 255, 255), .2))
        d.rounded_rectangle((e + 140, y - 7, e + 140 + wide * v / 100, y + 7), 7, fill=mixed(c, (255, 255, 255), .2))
        d.text((e + 140 + wide + 48, y), str(v), font=font(25), fill="white", anchor="rm")
        y += 39
    left, y = 432, 688
    room = CW - e - 24 - left
    said = [("Age", who["age"]), ("Height", f"{who['height']} cm" if who["height"] else ""), ("Lives in", who["home"]), ("Work", who["work"]), ("Likes", who["likes"])]
    size = 22
    while size > 17 and sum(len(card._lines(f"{k}: {v}", font(size, "segoeui.ttf"), room - 14)[:2]) for k, v in said if v) * size * 1.36 > 208:
        size -= 1
    for k, v in said:
        if v:
            small, thick = font(size, "segoeui.ttf"), font(size)
            rows = card._lines(f"{k}: {v}", small, room - 14)[:2]
            for n, row in enumerate(rows):
                if n == 0:
                    d.text((left, y), k + ":", font=thick, fill=mixed(c, (255, 255, 255), .5))
                    d.text((left + thick.getlength(k + ": "), y), row[len(k) + 1:].strip(), font=small, fill=(236, 238, 244))
                else:
                    d.text((left, y), row, font=small, fill=(236, 238, 244))
                y += round(size * 1.36)
    d.line((e + 28, 902, CW - e - 28, 902), fill=mixed(dark, (255, 255, 255), .3), width=2)
    if who["extra"]:
        size = 26
        while size > 17 and len(card._lines(who["extra"], font(size, "segoeuii.ttf"), CW - 2 * e - 60)) * size * 1.3 > 62:
            size -= 1
        g = font(size, "segoeuii.ttf")
        rows = card._lines(who["extra"], g, CW - 2 * e - 60)
        for n, row in enumerate(rows):
            d.text((CW / 2, 938 + (n - (len(rows) - 1) / 2) * size * 1.3), row, font=g, fill=(236, 238, 244), anchor="mm")
    d.text((e + 28, CH - e - 18), plan["name"], font=fit(plan["name"], 19, 470, "segoeui.ttf"), fill=mixed(dark, (255, 255, 255), .6), anchor="lm")
    d.text((CW - e - 28, CH - e - 18), f"{i + 1}/{len(plan['slots'])}", font=font(19), fill=mixed(dark, (255, 255, 255), .6), anchor="rm")
    return im


# ---------------------------------------------------------------- the calendar
def month(plan, i):
    W, H = PAPER[plan["paper"]]
    if plan["wide"]:
        W, H = H, W
    c, f = rgb(TINT[i + 1]), _where(plan, i)
    im = Image.new("RGB", (W, H), "white")
    d, m = ImageDraw.Draw(im), 110
    if plan["wide"]:
        box, area = (0, 0, round(W * .43), H), (round(W * .43) + m, m, W - m, H - m)
    else:
        box, area = (0, 0, W, round(H * .56)), (m, round(H * .56) + 80, W - m, H - m)
    w, h = box[2] - box[0], box[3] - box[1]
    a, b = mixed(c, (255, 255, 255), .72), mixed(c, (255, 255, 255), .28)
    im.paste(window(f, w, h, a, b, .3) if f else shade((w, h), a, b), box[:2])
    x0, y0, x1, y1 = area
    name = calendar.month_name[i + 1]
    d.text((x0, y0 + 70), name, font=font(170, "georgiab.ttf"), fill=mixed(c, (0, 0, 0), .3), anchor="lm")
    d.text((x1, y0 + 78), str(plan["year"]), font=font(110, "georgia.ttf"), fill=c, anchor="rm")
    top, cw = y0 + 210, (x1 - x0) / 7
    for k, t in enumerate(calendar.day_name):
        d.text((x0 + cw * (k + .5), top), t[:3], font=font(50), fill=c if k > 4 else (90, 92, 102), anchor="mm")
    top += 50
    weeks = calendar.Calendar(0).monthdayscalendar(plan["year"], i + 1)
    ch = (y1 - top) / 6 if not plan["wide"] else (y1 - top) / len(weeks)
    for r, week in enumerate(weeks):
        for k, day in enumerate(week):
            x, y = x0 + cw * k, top + ch * r
            if day:
                d.rounded_rectangle((x + 6, y + 6, x + cw - 6, y + ch - 6), 16, fill=mixed(c, (255, 255, 255), .84 if k > 4 else .94), outline=mixed(c, (255, 255, 255), .6), width=3)
                d.text((x + 32, y + 26), str(day), font=font(54), fill=mixed(c, (0, 0, 0), .25) if k > 4 else (60, 62, 72), anchor="la")
    return im


# ---------------------------------------------------------------- showing and saving
def draw(plan, i):
    if i == -1:
        return back(plan)
    if not 0 <= i < len(plan["slots"]):
        raise store.Problem("This card is not there any more.")
    return {"deck": playing, "trade": trading, "year": month}[plan["kind"]](plan, i)


@lru_cache(maxsize=160)
def _shown(kind, i, wide, key):
    im = draw(get(kind), i)
    if im.width > wide:
        im = im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS)
    out = io.BytesIO()
    (rounded(im, round(wide * .05)) if kind != "year" else im).save(out, "PNG", compress_level=3)
    return out.getvalue()


def image(kind, i, wide, key):
    return _shown(kind, i, min(1240, max(80, wide)), key)


def _grid(per):
    """(cards beside each other, rows) for so many upright cards on a page"""
    cols = per if per < 4 else 2 if per == 4 else 3
    return cols, math.ceil(per / cols)


def _page(cards, paper, per=9):
    """Up to nine cards in the middle of a page, with lines at the edge that show where to cut."""
    (W, H), (cols, rows) = PAPER[paper], _grid(per)
    im = Image.new("RGB", (W, H), "white")
    d, x0, y0 = ImageDraw.Draw(im), (W - cols * CW) // 2, (H - rows * CH) // 2
    for k, c in enumerate(cards):
        if c is not None:
            x, y = x0 + k % cols * CW, y0 + k // cols * CH
            im.paste(c, (x, y))
            d.rectangle((x, y, x + CW - 1, y + CH - 1), outline=(205, 205, 210), width=1)
    n = min(y0, x0, 125) - 20
    lines = [a for x in (x0 + k * CW for k in range(cols + 1)) for a in ((x, y0 - n, x, y0 - 12), (x, H - y0 + 12, x, H - y0 + n))]
    lines += [a for y in (y0 + k * CH for k in range(rows + 1)) for a in ((x0 - n, y, x0 - 12, y), (W - x0 + 12, y, W - x0 + n, y))]
    for a in lines:
        d.line(a, fill=(120, 120, 126), width=2)
    return im


def clear_page(cards, paper, per=9):
    """The same page on nothing: every page is as large as the paper, and every card is a piece of its own, with 3 mm between them."""
    (W, H), gap, (cols, rows) = PAPER[paper], 36, _grid(per)
    im = Image.new("RGBA", (W, H))
    x0, y0 = (W - cols * CW - (cols - 1) * gap) // 2, (H - rows * CH - (rows - 1) * gap) // 2
    for k, c in enumerate(cards):
        im.paste(rounded(c), (x0 + k % cols * (CW + gap), y0 + k // cols * (CH + gap)))
    return im


def _close_backs(plan, paper, per):
    """The backs for _page"""
    (W, H), (cols, rows) = PAPER[paper], _grid(per)
    x0, y0 = (W - cols * CW) // 2, (H - rows * CH) // 2
    if _edge(plan) != "sheet":
        return _page([back(plan)] * (cols * rows), paper, per)
    return over(plan, [(x0 + a * CW, y0 + b * CH, x0 + (a + 1) * CW, y0 + (b + 1) * CH) for a in range(cols) for b in range(rows)], (W, H))


def _pdf(pages, path):
    pages[0].save(path + ".part", "PDF", save_all=True, append_images=pages[1:], resolution=DPI, quality=92)
    os.replace(path + ".part", path)


def clean(t):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", t).strip(" .")


def _looks(plan, how):
    """Changes when an export would look different."""
    seen = []
    for i, s in enumerate(plan["slots"]):
        on, name = _where(plan, i), (_from(plan, i) or "/").split("/")[1].replace("_", " ")
        seen.append([on, os.path.getmtime(path(on)) if on else 0, s.get("rare"), bio.saved(name) if name and plan["kind"] == "trade" else None])
    return hashlib.md5(json.dumps([seen, *(plan.get(k) for k in ("paper", "back", "year", "wide")), *([plan["per"]] if plan.get("per") else []), _edge(plan), *(["corners", _how(plan)] if how == "cricut" else []), plan["name"] if plan["kind"] == "trade" else ""], default=str).encode()).hexdigest()


def _note(kind, how, got):
    """Remembers an export with its set. how: save or cricut"""
    with lock:
        plan = get(kind)
        plan["made"] = {**(plan.get("made") or {}), how: {"got": got, "at": time.time(), "looks": _looks(plan, how), "paper": plan["paper"]}}
        _keep(plan)
    return got


def made(kind, how):
    """The export that is there already, or nothing. same: it is of this set; otherwise it only has the same name. changed: the cards look different by now"""
    plan = get(kind)
    x = (plan.get("made") or {}).get(how)
    if x and os.path.isdir(x["got"]["folder"]):
        got = x["got"]
        for p in got.get("places") or []:  # lined up since
            p["lined"] = _lined(x["paper"], p)[1]
        return {"folder": got["folder"], "at": x["at"], "same": True, "changed": x["looks"] != _looks(plan, how), "got": got}
    to = _named(plan, " for Cricut" if how == "cricut" else "")
    have = [p for p in (to, *(f"{to} ({n})" for n in range(2, 100))) if os.path.isdir(p)]
    if not have:
        return {}
    last = max(have, key=os.path.getmtime)
    return {"folder": last, "at": os.path.getmtime(last), "same": False, "changed": False, "got": None}


def _named(plan, end=""):
    name = clean(plan["name"]) or (f"Calendar {plan['year']}" if plan["kind"] == "year" else KINDS[plan["kind"]])
    if len(_ratings(plan)) > 1:
        name += " - Mixed ratings"
    elif (only := _ratings(plan)[0]) != "sfw":
        name += f" - {card.SHOWN.get(only, store.slug(only))}"
    return os.path.join(TO, name + end)


def _new_folder(plan, end=""):
    """The place for a set that is saved. An earlier one stays."""
    first, n = _named(plan, end), 1
    to = first
    while os.path.exists(to):
        n += 1
        to = f"{first} ({n})"
    return to


# Print Then Cut: the largest picture inside the cutting marks is 18.29 x 26.97 cm on A4 and 18.90 x 25.25 cm on US Letter
# (help.cricut.com, "How large can I Print Then Cut?", August 2026). The marks also take a step out of every corner, as Design Space shows on the page:
# 3.35 cm along one side and 0.95 cm along the other, both ways. Measured on A4; the marks are the same on US Letter.
AREA = {"A4": (2160, 3185), "Letter": (2232, 2982)}  # in dots
LONG, SHORT = 396, 113
CUT = {"A4": {"side": 6, "up": 4, "diamond": 6}, "Letter": {"side": 4, "up": 4, "diamond": 4}}  # so many cards fit
LIES = ("side", "up", "diamond")  # on their side, upright, or on their side with one at the top, pairs in the middle and one at the bottom


def _lie(x):
    """How the cards lie on the pages for Cricut, in a plan or in a place. own: where the person put them"""
    return "own" if x.get("lie") == "own" and x.get("own") else x["lie"] if x.get("lie") in LIES else "up" if x.get("upright") else "side"


def _how(x):
    """The same, as _spots wants it: a name, or the places themselves"""
    return x["own"] if _lie(x) == "own" else _lie(x)


def _own(v, paper):
    """The places that a person chose for the cards of one page, checked: [left, top, upright (1 or 0)] in dots"""
    try:
        spots = [[int(x), int(y), int(bool(up))] for x, y, up in v]
    except (TypeError, ValueError):
        spots = []
    if not 1 <= len(spots) <= 12:
        raise store.Problem("Put at least one card on the page.")
    for i, a in enumerate(_boxes(spots)):
        for b in _boxes(spots)[:i]:
            if max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3]) < 24:
                raise store.Problem("Two cards touch each other. Leave at least 2 mm between them, so the machine can cut around each one.")
    if not _inside(spots, paper):  # made for other paper: in the middle, then
        x, y = _middle(_spots(spots, len(spots)), paper)
        spots = [[a + x, b + y, int(up)] for a, b, up in _spots(spots, len(spots))]
    if not _inside(spots, paper):
        raise store.Problem(f"Your arrangement does not fit in the part of {'US Letter' if paper == 'Letter' else paper} that Design Space can cut. Press Arrange, and move the cards away from the edges and corners or take one off.")
    return spots


def _boxes(spots):
    return [(x, y, x + _size(up)[0], y + _size(up)[1]) for x, y, up in spots]


def _inside(spots, paper):
    """Are all cards in the part of the paper that Design Space can cut?"""
    W, H = AREA[paper]
    for a, b, c, d in _boxes(spots):
        x, y = min(a, W - c), min(b, H - d)  # to the nearest side, and to the top or bottom
        if min(x, y) < 0 or x < LONG and y < SHORT or x < SHORT and y < LONG:
            return False
    return True


def _middle(spots, paper):
    """Where cards that start at 0, 0 have to start, to be in the middle of that part"""
    return tuple((all_ - max(b[k] for b in _boxes(spots))) // 2 for all_, k in zip(AREA[paper], (2, 3)))


def _corner(how, n, paper):
    """Where the picture of n cards starts on the paper, in dots from the left and from the top"""
    x, y = _middle(_spots(how, n), paper) if isinstance(how, str) else (min(s[k] for s in how[:n]) for k in (0, 1))
    return (PAPER[paper][0] - AREA[paper][0]) // 2 + x, (PAPER[paper][1] - AREA[paper][1]) // 2 + y


def _spots(lie, n):
    """(left, top, upright) for each of n cards, in dots. lie: a name, or places that somebody chose"""
    if not isinstance(lie, str):
        x0, y0 = min(s[0] for s in lie[:n]), min(s[1] for s in lie[:n])
        return [(x - x0, y - y0, bool(up)) for x, y, up in lie[:n]]
    if lie == "side":  # two or three stand above each other
        return [(0, k * 780, False) for k in range(n)] if n < 4 else [(k % 2 * 1080, k // 2 * 780, False) for k in range(n)]
    if lie == "up":
        return [(k % 2 * (CW + 30), k // 2 * (CH + 30), True) for k in range(n)]
    left = [540, 0, 1080, *([0, 1080] if n > 4 else []), 540][:n]
    x0 = min(left)
    return [(x - x0, y * 780, False) for x, y in zip(left, (0, 1, 1, 2, 2, 3) if n > 4 else (0, 1, 1, 2))]


def _size(up):
    return (CW, CH) if up else (CH, CW)


def _wide(lie, n):
    """How wide the places are together"""
    return max(x + _size(up)[0] for x, _, up in _spots(lie, n))


def _turn(im, up):
    return im if up else im.transpose(Image.ROTATE_90)


def cut_page(cards, lie="side", turned=False):
    """Cards with round corners and room around each of them, on nothing: Design Space then cuts along every card. turned: the other side of that sheet, so what was left is right"""
    spots = _spots(lie, len(cards))
    all_ = _wide(lie, len(cards))
    im = Image.new("RGBA", (all_, max(y + _size(up)[1] for _, y, up in spots)))
    for c, (x, y, up) in zip(cards, spots):
        im.paste(_turn(rounded(c), up), (all_ - x - _size(up)[0] if turned else x, y))
    return im.crop(im.getchannel("A").getbbox())  # Design Space takes empty edges off, and the width that is set has to be right


def test_page(n, lie="side"):
    """The front of the test sheet: cards in the same places as the real ones, that are printed and cut in the same way"""
    spots, cards = _spots(lie, n), []
    two = dict(zip(lineup.pair(_boxes(spots)), "AB"))
    for k, (_, _, up) in enumerate(spots):
        w, h = _size(up)
        im = Image.new("RGB", (w, h), "white")
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, w - 1, h - 1), 38, outline=(40, 40, 48), width=5)
        if k in two:
            d.text((w / 2, h / 2 - 40), two[k], font=font(260), fill=(40, 40, 48), anchor="mm")
        d.text((w / 2, h / 2 + 170), "Look at the back of this card" if k in two else "Not needed", font=font(36), fill=(40, 40, 48) if k in two else (150, 150, 160), anchor="mm")
        cards.append(im if up else im.transpose(Image.ROTATE_270))  # cut_page turns it back
    return cut_page(cards, lie)


def _behind(paper, n, left, top, lie):
    """Where the backs of n cards are on the other side, turned over like a page in a book, in dots. left, top: where the cards start on the front"""
    W = PAPER[paper][0]
    return [(W - left - x - _size(up)[0], top + y, W - left - x, top + y + _size(up)[1]) for x, y, up in _spots(lie, n)]


ROUND = 36  # dots around every back, 3 mm: the printer is not exactly the same for every sheet


def back_page(plan, n, left, top, lie="side", fix=None):
    """The other side of a sheet of cards: a back behind every card, with more around it. fix: how this printer has to be corrected"""
    im, boxes = Image.new("RGB", PAPER[plan["paper"]], "white"), _behind(plan["paper"], n, left, top, lie)
    if _edge(plan) == "sheet":
        return lineup.moved(over(plan, boxes, im.size), fix)
    wide, one = back(plan, ROUND), back(plan)
    for part, more in ((wide, ROUND), (one, 0)):  # first what is around them, so no card gets that of another one
        for x, y, r, b in boxes:
            im.paste(_turn(part, b - y > r - x), (x - more, y - more))
    return lineup.moved(im, fix)


def _spot(paper, x):
    """The name of what was measured for pages like this place"""
    if _lie(x) == "own":
        return f"{paper} own {hashlib.md5(json.dumps(x['own']).encode()).hexdigest()[:8]}"
    return f"{paper} {_lie(x)} {x.get('n')}"


def _lined(paper, x):
    """-> (what is known: fix and sheet, how: \"yes\", \"near\" when it was measured for other places on this paper, or \"\")"""
    known = store.settings().get("backs_at") or {}
    if at := known.get(_spot(paper, x)):
        return at, "yes"
    return ({**known[paper], "sheet": 1}, "near") if known.get(paper) else ({"fix": None, "sheet": 1}, "")


LINE_UP = "Line up the backs"  # a folder with the test sheet
AS_PICTURE = "Backs as a picture"


def line_up(kind, r):
    """The backs of an export, drawn so that they are behind the cards when this printer prints them. r: folder and place, both from the export; read: what the test sheet says, for each of its two cards
    [from the left, from the top] in mm; again: forget what was measured. -> the files, and the pages as pictures for the window to print"""
    plan, to = get(kind), folder(r.get("folder"))
    was = (plan.get("made") or {}).get("cricut")
    if was and os.path.normcase(os.path.realpath(was["got"]["folder"])) == os.path.normcase(to):  # an export from before other paper was chosen
        plan = {**plan, "paper": was["paper"]}
    x, paper = dict(r.get("place") or {}), plan["paper"]
    if _lie(x) == "own":
        x["own"] = _own(x["own"], paper)
    how = _how(x)
    n = len(how) if _lie(x) == "own" else min(CUT[paper][how], int(x.get("n") or 0))
    if n < 1:
        raise store.Problem("This export was made by an older version of the app. Press Export for Cricut and make a new one.")
    x["n"] = n
    boxes = _behind(paper, n, *_corner(how, n, paper), how)
    two, name = lineup.pair(boxes), _spot(paper, x)
    if r.get("again") or r.get("read"):
        with lock:
            known = dict(store.settings().get("backs_at") or {})
            if r.get("again"):
                known.pop(name, None)
                known.pop(paper, None)
            else:
                at = _lined(paper, x)[0]
                if int(r.get("sheet") or 0) != at["sheet"]:
                    raise store.Problem(f"These numbers are from another test sheet. The next one is test sheet {at['sheet']}: print and cut it, and type what you read there.")
                read = [[float(v) for v in row] for row in r["read"]]
                if len(read) != len(two) or any(len(row) != 2 or not all(abs(v) <= lineup.MOST for v in row) for row in read):
                    raise store.Problem(f"Type a number between -{lineup.MOST} and {lineup.MOST} in every box, as it is beside the bar.")
                fix = lineup.learn(at["fix"], [boxes[i] for i in two], read, PAPER[paper])
                if not fix:
                    raise store.Problem("These numbers can't be right: the back would be turned or stretched more than a printer does. Look again which card is A and which is B, and hold them with the letter upright.")
                known[name] = known[paper] = {"fix": fix, "sheet": at["sheet"] + 1}
            store.save_settings(backs_at=known)
    at, lined = _lined(paper, x)
    say, temp = clean(str(x.get("name") or "page 1")).lower(), os.path.join(store.DATA, "temp")
    os.makedirs(os.path.join(to, LINE_UP), exist_ok=True)
    os.makedirs(temp, exist_ok=True)
    page, test = back_page(plan, n, *_corner(how, n, paper), how, at["fix"]), lineup.moved(lineup.sheet_back(PAPER[paper], boxes, at["sheet"], font), at["fix"])
    out = {"folder": to, "file": f"Backs for {say}.pdf", "sheet": at["sheet"], "lined": lined, "cards": len(two), "w": PAPER[paper][0] / DPI * 2.54, "h": PAPER[paper][1] / DPI * 2.54}
    try:
        _pdf([page], os.path.join(to, out["file"]))
        _pdf([test], os.path.join(to, LINE_UP, "2 Back of the test sheet.pdf"))
    except PermissionError:
        raise store.Problem("The PDF with the backs is open in another program. Close it there and try again.") from None
    for key, im in (("backs", page), ("test", test), ("example", lineup.example(font))):
        out[key] = os.path.join(temp, f"print {key}.png")
        im.save(out[key], dpi=(DPI, DPI), compress_level=1)
    front = test_page(n, how)
    out["front"] = f"1 Front of the test sheet - SET WIDTH {front.width / DPI * 2.54:.2f}cm.png"
    front.save(os.path.join(to, LINE_UP, out["front"]), dpi=(DPI, DPI), compress_level=4)
    return out


def _laid(plan):
    """-> (how the cards lie, the same for _spots, how many are on a page, the name of the paper): the places that Design Space can cut"""
    paper, lie, how = plan["paper"], _lie(plan), _how(plan)
    if lie == "own":
        how = _own(how, paper)  # it can be from other paper
    most, name_ = len(how) if lie == "own" else CUT[paper][lie], "US Letter" if paper == "Letter" else paper
    per = most if lie == "own" else plan.get("per") or most
    if per > most:
        raise store.Problem(f"On {name_}, Design Space can print and cut at most {most} cards of this size on a page{ {'side': '', 'up': ' when they stand upright', 'diamond': ' in a diamond'}[lie]}. Choose {most} or fewer under Cards per page{', or cards on their side' if lie != 'side' and per <= CUT[paper]['side'] else ''}.")
    return lie, how, per, name_


SHEETS, BEHIND = ("jig", "cricut", "close", "one"), ("each", "apart", "none")
# The jig: a sheet of A4 lies on the mat in a frame, and the machine cuts six cards at these places, without marks. In dots from the top left corner of the paper:
# 1.46 and 10.60 cm from the left; 5.10, 11.73 and 18.30 cm from the top
JIG = [[x, y, 0] for y in (602, 1385, 2161) for x in (172, 1252)]
OVER = 15  # dots of the edge that go on around every card there: a sheet never lies exactly the same, and no white shows then


def _jig_page(cards):
    im = Image.new("RGB", PAPER["A4"], "white")
    for c, (x, y, up) in zip(cards, JIG):
        one = np.pad(np.asarray(_turn(c.convert("RGB"), up)), ((OVER, OVER), (OVER, OVER), (0, 0)), "edge")
        im.paste(Image.fromarray(one), (x - OVER, y - OVER))
    return im


def pdf(kind, r):
    """All cards in one PDF. r: sheet: jig (the places of JIG), cricut (the places of the pages for Cricut), close (side by side, up to nine) or one (every card is a page of its own size);
    backs: each (after every page, to print on both sides), apart (a PDF of their own) or none"""
    plan, sheet, backs = get(kind), r.get("sheet") if r.get("sheet") in SHEETS else "jig" if get(kind)["paper"] == "A4" else "cricut", r.get("backs") if r.get("backs") in BEHIND else "each"
    if kind == "year":
        raise store.Problem("Save set makes a PDF of a calendar.")
    paper, many = plan["paper"], len(plan["slots"])
    if sheet == "jig" and paper != "A4":
        raise store.Problem("The jig is for A4. Choose A4 under Paper, or other pages for the PDF.")
    lie, how, per, _ = _laid(plan) if sheet == "cricut" else ("", "", {"one": 1, "jig": len(JIG)}.get(sheet) or plan.get("per") or 9, "")
    with ThreadPoolExecutor(4) as pool:
        cards = list(pool.map(lambda i: draw(plan, i), range(many)))
    if sheet == "one":
        pages, other = [c.convert("RGB") for c in cards], back(plan)
    elif sheet == "jig":
        pages, other = [_jig_page(cards[k:k + per]) for k in range(0, many, per)], back_page(plan, per, JIG[0][0], JIG[0][1], JIG)
    elif sheet == "close":
        pages, other = [_page(cards[k:k + per], paper, per) for k in range(0, many, per)], _close_backs(plan, paper, per)
    else:
        (left, top), spots, pages = _corner(how, per, paper), _spots(how, per), []
        for k in range(0, many, per):
            im = Image.new("RGB", PAPER[paper], "white")
            for c, (x, y, up) in zip(cards[k:k + per], spots):
                one = _turn(rounded(c), up)
                im.paste(one, (left + x, top + y), one)
                ImageDraw.Draw(im).rounded_rectangle((left + x, top + y, left + x + one.width - 1, top + y + one.height - 1), 38, outline=(205, 205, 210), width=1)  # where to cut: most cards are light at the edge
            pages.append(im)
        other = back_page(plan, per, left, top, how)  # without the correction: that is for fronts that Design Space printed
    base, n = _named(plan), 1
    at = lambda: base + (f" ({n})" if n > 1 else "")
    while os.path.exists(at() + ".pdf") or backs == "apart" and os.path.exists(at() + " - Backs.pdf"):
        n += 1
    os.makedirs(TO, exist_ok=True)
    _pdf([y for x in pages for y in (x, other)] if backs == "each" else pages, at() + ".pdf")
    if backs == "apart":
        _pdf([other], at() + " - Backs.pdf")
    store.save_settings(cards_pdf_as={"sheet": sheet, "backs": backs})
    return {"file": at() + ".pdf", "folder": TO, "cards": many, "pages": len(pages), "sheet": sheet, "backs": backs}


def cricut(kind):
    """The cards as pages for Print Then Cut, and the backs: a PDF that is corrected for this printer, and a picture of the same size as the pages."""
    plan = get(kind)
    if kind == "year":
        raise store.Problem("A calendar has nothing to cut out. Save it and print the pages.")
    paper, many = plan["paper"], len(plan["slots"])
    lie, how, per, name_ = _laid(plan)
    W = PAPER[paper][0]
    cm = lambda dots: round(dots / DPI * 2.54, 2)
    with ThreadPoolExecutor(4) as pool:
        cards = list(pool.map(lambda i: draw(plan, i), range(many)))
        spare = -many % per if many > per else 0  # Design Space takes empty edges off and makes a smaller picture larger, so every page has to be full. A deck gets its jokers twice
        more = [*range(52, many), *range(many)] if kind == "deck" else range(many)
        cards += [cards[more[k % len(more)]] for k in range(spare)]
        to, files, places = _new_folder(plan, " for Cricut"), [], []
        os.makedirs(to)
        for n, im in enumerate(pool.map(lambda k: cut_page(cards[k:k + per], how), range(0, len(cards), per)), 1):
            files.append({"file": f"Page {n:02} - SET WIDTH {im.width / DPI * 2.54:.2f}cm.png", "w": cm(im.width), "h": cm(im.height)})
            im.save(os.path.join(to, files[-1]["file"]), dpi=(DPI, DPI), compress_level=4)
        n = min(per, many)  # every page is full, or there is only one
        x = {"cols": min(2, n), "rows": math.ceil(n / 2), "n": n, "lie": lie, **({"own": how} if lie == "own" else {}), "first": 1, "last": len(files), "w": files[0]["w"], "h": files[0]["h"]}
        left, top = _corner(how, n, paper)
        for y in files:
            y.update(x=cm(left), y=cm(top))
        places.append({**x, "lined": _lined(paper, x)[1]})
    backs, one, name = [], back(plan), lambda a, b: f"Page {a}" if a == b else f"Pages {a} to {b}"
    im = cut_page([one] * min(per, many), how, True)  # every page is full, or there is only one
    backs.append({"file": f"Backs for {name(1, len(files)).lower()} - SET WIDTH {im.width / DPI * 2.54:.2f}cm.png", "w": cm(im.width), "h": cm(im.height), "x": cm(W - left - im.width), "y": cm(top)})
    os.makedirs(os.path.join(to, AS_PICTURE))
    im.save(os.path.join(to, AS_PICTURE, backs[-1]["file"]), dpi=(DPI, DPI), compress_level=4)
    places[0]["name"] = name(1, len(files))
    line_up(kind, {"folder": to, "place": places[0]})
    return _note(kind, "cricut", {"folder": to, "cards": many, "spare": spare, "pages": len(files), "files": files, "backs": backs, "places": places, "paper": name_})


def save(kind):
    """Everything as pictures and as pages to print, in a folder of its own."""
    plan = get(kind)
    to, many = _new_folder(plan), len(plan["slots"])
    with ThreadPoolExecutor(4) as pool:
        cards = list(pool.map(lambda i: draw(plan, i), range(many)))
        os.makedirs(os.path.join(to, "Pictures"))

        def one(i):
            im = cards[i] if i >= 0 else back(plan)
            at = os.path.join(to, "Pictures", f"{i + 1:02} {clean(title(plan, i))}.png" if i >= 0 else "Back.png")
            (im if kind == "year" else rounded(im)).save(at, dpi=(DPI, DPI), compress_level=4)
        list(pool.map(one, range(0 if kind == "year" else -1, many)))
    if kind == "year":
        pages = cards
    else:
        per = plan.get("per") or 9
        full = [back(plan)] * math.prod(_grid(per))
        pages = [_page(cards[k:k + per], plan["paper"], per) for k in range(0, many, per)]
        _pdf([_close_backs(plan, plan["paper"], per)], os.path.join(to, "Backs to print.pdf"))
        os.makedirs(os.path.join(to, "Pages as pictures"))
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda x: clear_page(x[1], plan["paper"], per).save(os.path.join(to, "Pages as pictures", x[0] + ".png"), dpi=(DPI, DPI), compress_level=4),
                          [("Backs", full), *((f"Page {k // per + 1:02}", cards[k:k + per]) for k in range(0, many, per))]))
    _pdf(pages, os.path.join(to, "Pages to print.pdf"))
    return _note(kind, "save", {"folder": to, "cards": many, "pages": len(pages)})


def folder(p):
    p = os.path.realpath(p or TO)
    if os.path.normcase(p) != os.path.normcase(os.path.realpath(TO)) and not os.path.normcase(p).startswith(os.path.normcase(os.path.realpath(TO)) + os.sep) or not os.path.isdir(p):
        raise store.Problem("That folder was not found.")
    return p


def paper(p):
    """A PDF of cards, to open it"""
    if not str(p or "").lower().endswith(".pdf") or not os.path.isfile(p):
        raise store.Problem("That PDF was not found.")
    return os.path.join(folder(os.path.dirname(p)), os.path.basename(p))
