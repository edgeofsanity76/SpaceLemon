"""Who a character is: age, height, measurements, what they like and where they live. It is made to go with the look, and saved with
the character. For a new character it works the other way round too: what the look does not say comes from the bio (tall, the figure,
the age), and what they like gives them something to do. All of them are adults."""
import os
import random
import re

import mix
import names
import quirk
import store
import work

PARTS = ("age", "height", "figure", "home", "work", "likes", "extra")
NAMES = {"age": "Age", "height": "Height", "figure": "Measurements", "likes": "Likes", "home": "Lives in", "work": "Profession", "extra": "Extra info"}
LONG = {"work": 60, "likes": 90, "home": 60, "extra": 120}
OLD = {"ancient", "desert_nights", "fantasy", "feudal_japan", "gothic", "medieval", "mythic", "pirate", "steampunk", "western", "beastkin"}
NEW = {"cyberpunk", "scifi", "wasteland", "superhero"}
# what they like, and what that looks like in a picture ("" when it can't be seen). any time, before cameras, today
LIKES = {"any": {"reading": "reading", "drawing": "holding sketchbook", "cooking": "holding frying pan", "baking": "", "painting": "holding paintbrush", "dancing": "dancing", "singing": "singing", "gardening": "holding flower pot", "sewing": "sewing",
                 "knitting": "knitting", "writing letters": "holding pen", "chess": "", "tea": "holding teacup", "fishing": "holding fishing rod", "juggling": "juggling", "long walks": "", "old maps": "", "swimming": "", "good company": "", "stargazing": "holding telescope", "cats": "", "riddles": ""},
         "old": {"the flute": "playing flute", "wood carving": "", "horse riding": "", "herbs": "", "archery": "", "folk tales": "", "candle making": ""},
         "new": {"photography": "holding camera", "guitar": "playing guitar", "violin": "playing violin", "video games": "holding game controller", "skateboarding": "holding skateboard", "weightlifting": "holding dumbbell", "coffee": "holding mug", "old films": "", "road trips": "", "vinyl records": "", "climbing": "", "crosswords": ""}}
# where they live, for a theme that belongs somewhere
CITIES = {"adventure": ("Queenstown, New Zealand", "Interlaken, Switzerland", "Banff, Canada", "Chiang Mai, Thailand"), "ancient": ("Athens, Greece", "Rome, Italy", "Syracuse, Italy", "Delphi, Greece"), "beach": ("Nice, France", "Phuket, Thailand", "Cebu, Philippines", "Sydney, Australia", "Honolulu, USA", "Barcelona, Spain"),
          "cyberpunk": ("Tokyo, Japan", "Seoul, South Korea", "Singapore, Singapore", "Osaka, Japan", "Los Angeles, USA", "Berlin, Germany"), "desert_nights": ("Granada, Spain", "Seville, Spain", "Palermo, Italy", "Santa Fe, USA"), "feudal_japan": ("Kyoto, Japan", "Kanazawa, Japan", "Nara, Japan"),
          "gothic": ("Prague, Czechia", "Whitby, England", "Edinburgh, Scotland", "Brasov, Romania"), "halloween": ("Salem, USA", "Whitby, England", "Sleepy Hollow, USA"), "fantasy": ("Hallstatt, Austria", "Reykjavik, Iceland", "Bruges, Belgium", "Inverness, Scotland"),
          "medieval": ("York, England", "Carcassonne, France", "Bruges, Belgium", "Tallinn, Estonia"), "motorsport": ("Monza, Italy", "Monte Carlo, Monaco", "Le Mans, France", "Silverstone, England"), "music": ("Nashville, USA", "Berlin, Germany", "Liverpool, England", "Vienna, Austria"),
          "mythic": ("Athens, Greece", "Reykjavik, Iceland", "Bergen, Norway"), "noir": ("Chicago, USA", "Los Angeles, USA", "New York, USA"), "pirate": ("Bristol, England", "Plymouth, England", "Cadiz, Spain", "Key West, USA"), "roaring_twenties": ("New York, USA", "Chicago, USA", "Paris, France", "Berlin, Germany"),
          "steampunk": ("London, England", "Manchester, England", "Glasgow, Scotland"), "swimwear": ("Rimini, Italy", "Gold Coast, Australia", "Miami, USA", "Ibiza, Spain", "Okinawa, Japan", "Bali, Indonesia"),
          "wasteland": ("Alice Springs, Australia", "Las Vegas, USA", "Coober Pedy, Australia"), "western": ("Tombstone, USA", "Dodge City, USA", "Santa Fe, USA", "Abilene, USA"), "winter_holiday": ("Innsbruck, Austria", "Tromso, Norway", "Zermatt, Switzerland", "Quebec City, Canada")}
WORLD = ("London, England", "Dublin, Ireland", "Edinburgh, Scotland", "Cardiff, Wales", "Paris, France", "Berlin, Germany", "Amsterdam, Netherlands", "Lisbon, Portugal", "Madrid, Spain", "Milan, Italy", "Stockholm, Sweden", "Warsaw, Poland", "New York, USA", "Chicago, USA", "Toronto, Canada",
         "Vancouver, Canada", "Oslo, Norway", "Vienna, Austria", "Zurich, Switzerland", "Brussels, Belgium", "Prague, Czechia", "Athens, Greece", "Melbourne, Australia", "Auckland, New Zealand",
         "Tokyo, Japan", "Osaka, Japan", "Seoul, South Korea", "Manila, Philippines", "Bangkok, Thailand", "Hanoi, Vietnam", "Kuala Lumpur, Malaysia", "Singapore, Singapore", "Jakarta, Indonesia")
# something odd about them. any time, before cameras, today, and for one theme
QUIRKS = {"any": ("Talks to plants and is sure they answer", "Never finishes the last bite of anything", "Hums when nervous, always the same tune", "Has a name for every hat", "Collects spoons and won't say why", "Laughs at jokes a minute too late", "Counts stairs out loud",
                  "Can't walk past a cat without a formal greeting", "Is always early, and always blames the weather", "Keeps a list of the best clouds", "Cheats at cards, badly", "Can fall asleep standing up", "Whistles perfectly but can't sing a note", "Apologises to furniture",
                  "Always carries a lucky button", "Refuses to eat anything green", "Gets lost in their own street", "Names every spider in the house", "Wins every staring contest", "Has never told the same story the same way twice", "Sneezes three times, never two",
                  "Is afraid of geese and nothing else", "Puts honey on everything", "Writes poems about soup", "Bows to the moon, just in case", "Remembers every birthday except their own", "Always wears odd socks, on purpose", "Argues with their own reflection, and loses"),
          "old": ("Owes money to a travelling bard", "Swears the well is haunted", "Trusts no horse with a white nose", "Reads tea leaves and is always wrong", "Has a crow that brings buttons", "Sleeps with one boot on"),
          "new": ("Has 43 unread books and just bought another", "Waves at every train", "Still uses a paper map", "Sets five alarms and sleeps through four", "Thanks the cash machine", "Knows every film quote, all slightly wrong", "Takes the stairs because the lift 'looks at them'", "Has a houseplant with its own calendar"),
          "adventure": ("Has a map with a hole exactly where the treasure is", "Keeps finding temples while looking for lunch"), "ancient": ("Argues with statues and claims to win", "Asks the oracle what is for dinner"), "beach": ("Has never once been in the sea above the knees", "Has a feud with one particular seagull"),
          "swimwear": ("Owns more sunglasses than socks", "Tests the water with one toe for ten minutes"),
          "beastkin": ("Chases their own tail when nobody is looking", "Purrs in important meetings"), "circus": ("Can juggle anything except balls", "Is afraid of clowns and works with nine"), "culinary": ("Salts food by ear", "Has a secret recipe that is just butter"),
          "cyberpunk": ("Has a toaster with a better computer than the police", "Pays for everything in coins"), "desert_nights": ("Has a camel that only listens to compliments", "Has wished for more sand by accident"), "fantasy": ("Once lost a bet to a goblin and still sends cheese every month", "Has a sword that sulks"),
          "feudal_japan": ("Writes a haiku about every meal", "Bows so low that things fall out of the sleeves"), "gothic": ("Has a pet bat called Gerald", "Finds sunny days suspicious"), "halloween": ("Keeps the decorations up all year", "Is on first-name terms with three ghosts"), "medieval": ("Has been banned from every jousting ring in the county", "Has a shield with a spelling mistake on it"),
          "military": ("Folds socks into perfect squares", "Salutes the coffee machine"), "motorsport": ("Drives very slowly to the shops", "Gives every engine a middle name"), "music": ("Tunes the doorbell twice a year", "Can only write songs in the bath"), "mythic": ("Is related to a river, on the mother's side", "Turned a rival into a duck and now feeds it"),
          "noir": ("Narrates their own life under their breath", "Always sits facing the door, even at the dentist"), "pirate": ("Gets seasick and blames the parrot", "Buried a treasure and forgot where"), "roaring_twenties": ("Knows the password to every club, and to none of their own doors", "Has danced on every table in town but one"),
          "scifi": ("Is teaching the ship's computer to tell jokes", "Has a rock from every planet and mixes them up"), "steampunk": ("Built a clock that is only right on Tuesdays", "Oils the teapot weekly"), "superhero": ("Keeps getting the cape caught in lifts", "Has a secret identity that everybody knows"),
          "wasteland": ("Collects garden gnomes from before the end", "Trades only in tinned peaches"), "western": ("Has a horse that answers to no name but Susan", "Has lost every duel at cards and won every other"), "winter_holiday": ("Builds snowmen with professions", "Has never skied down a hill facing forwards")}


def _file():
    return os.path.join(store.settings()["prompts"], "bios.json")


def number(text, low, high):
    m = re.search(r"\d+(?:[.,]\d+)?", str(text or ""))
    v = float(m[0].replace(",", ".")) if m else None
    return v if v is not None and low <= v <= high else None


def cm(text):
    """A height in cm, from 172, 1.72 m or 5 ft 8."""
    text = str(text or "").strip().lower()
    if m := re.match(r"(\d)\s*(?:'|ft|feet|foot)\s*(\d{1,2})?", text):
        return round((int(m[1]) * 12 + int(m[2] or 0)) * 2.54)
    v = number(text, 1, 260)
    return None if v is None else round(v * 100 if v < 3 else v)


def sizes(text):
    """(chest, waist, hips) in cm. Small numbers are inches."""
    v = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", str(text or ""))][:3]
    return tuple(round(x * 2.54 if max(v) < 60 else x) for x in v) if len(v) == 3 else None


def check(b):
    """A bio as the person wrote it. What is empty stays empty."""
    import card  # it needs this module too
    b, out = b if isinstance(b, dict) else {}, {}
    for k in PARTS:
        out[k] = re.sub(r"\s+", " ", str(b.get(k) or "")).strip()[:LONG.get(k, 24)]
    if store.YOUNG.search(f"{out['likes']}, {out['home']}, {out['work']}, {out['extra']}, {out['age']}, {out['figure']}, {out['height']}") or any(int(x or y) < 18 for x, y in card.AGE.findall(f"{out['likes']}, {out['home']}, {out['work']}, {out['extra']}")):
        raise store.Problem("The bio says something about a child or teenager. These characters are adults only, so take it out.")
    if out["age"]:
        age = number(out["age"], 0, 9999)
        if age is None or age != int(age):
            raise store.Problem("The age is a whole number, such as 28.")
        if age < 18:
            raise store.Problem("The characters in this app are adults only, so the age is 18 or more.")
        out["age"] = str(int(age))
    if out["height"]:
        high = cm(out["height"])
        if not high or not 140 <= high <= 250:
            raise store.Problem("Write the height in cm, from 140 to 250, such as 172. Feet work too: 5 ft 8.")
        out["height"] = str(high)
    if out["figure"]:
        got = sizes(out["figure"])
        if not got or not all(45 <= x <= 200 for x in got):
            raise store.Problem("Write the measurements as chest, waist and hips in cm, such as 92-66-96.")
        out["figure"] = "-".join(map(str, got))
    return out


def cities(theme):
    return CITIES.get(theme, WORLD)


def places(name, theme, look=""):
    """Where somebody with this name could live. When the look has a skin tone, the places where it is often seen go first."""
    some = names.homes(name, cities(theme), [*WORLD, *(c for x in CITIES.values() for c in x)])
    skin = next((x for x in names.SKINS if re.search(rf"(?<!very )\b{x}\b(?! ?lines?)", look or "", re.I)), "")
    return next(filter(None, ([x for x in some if names.common(skin, x, least)] for least in (2, 1))), some) if skin else some


def tone(name, theme, home="", now="", r=random):
    """The skin tone for somebody new, to go with where they live. now: the one that was made up before; it stays when it fits"""
    some = [home] if names.land(home) in names.SHADE else places(name, theme)
    return now if now and any(names.common(now, x) for x in some) else names.tone(r.choice(some), r)


def quirk_(theme, name=""):
    """Something odd that nobody else has. name: somebody without a bio, who keeps the same one"""
    own = [*QUIRKS.get(theme, ())] * 3
    return quirk.new([*QUIRKS["any"], *(QUIRKS["old"] if theme in OLD else () if theme in NEW else QUIRKS["new"]), *own], [b["extra"] for b in store.read_json(_file(), {}).values() if isinstance(b, dict) and b.get("extra")], name)


def invent(look, theme, man, r=random, name="", extra="", home=""):
    """A bio that goes with this look, and a home that goes with the name. extra: when there is one already. home: where the person said they live, for their work"""
    has = lambda p: re.search(p, look or "", re.I)
    b = {"age": r.randint(62, 74) if has(r"\bold (?:wo)?man\b|wrinkles") else r.randint(45, 56) if has(r"\bmature male\b") else r.choice((r.randint(22, 30), r.randint(25, 38), r.randint(30, 44)))}
    tall = has(r"\btall\b") or r.random() < .12
    if man:
        b["height"] = r.randint(190, 200) if tall else r.randint(171, 188)
        waist = r.randint(100, 112) if has(r"plump|chubby") else r.randint(78, 90)
        chest = waist + (r.randint(28, 36) if has(r"muscular|broad shoulders|pectorals") else r.randint(17, 26))
        hips = waist + r.randint(10, 16)
    else:
        b["height"] = r.randint(177, 187) if tall else r.randint(159, 175)
        waist = r.randint(80, 92) if has(r"plump|chubby") else r.randint(56, 59) if has(r"narrow waist") else r.randint(60, 73)
        size = next((k for k, p in ((3, r"(?:huge|gigantic) breasts"), (2, r"large breasts"), (1, r"medium breasts"), (0, r"small breasts|flat chest")) if has(p)), None)
        size = r.choices((0, 1, 2), (2, 5, 3))[0] if size is None else size
        chest = waist + (r.randint(13, 18), r.randint(20, 26), r.randint(28, 34), r.randint(37, 46))[size]
        hips = waist + (r.randint(32, 38) if has(r"wide hips|curvy|thick thighs|voluptuous") else r.randint(22, 29))
    b["figure"] = f"{chest}-{waist}-{hips}"
    pool = [*LIKES["any"], *(LIKES["old"] if theme in OLD else () if theme in NEW else LIKES["new"])]
    b["likes"] = ", ".join(r.sample(pool, 3))
    b["home"] = r.choice(places(name, theme, look))
    b["work"] = work.new(names.land(home or b["home"]), theme in OLD, r)
    b["extra"] = extra or quirk_(theme)
    return {k: str(b[k]) for k in PARTS}


def fill(b, look, theme, man, r=random, name=""):
    """What the person wrote, and the rest at random."""
    mine = check(b)
    new = invent(", ".join([look or "", *tags({k: mine[k] for k in ("height", "age", "figure")}, look, man)]), theme, man, r, name, mine["extra"], mine["home"])
    return {k: mine[k] or new[k] for k in PARTS}


def tags(b, look, man):
    """What the look does not say yet, from the bio."""
    has, out = (lambda p: re.search(p, look or "", re.I)), []
    high, age, size = cm(b.get("height")), number(b.get("age"), 18, 9999), sizes(b.get("figure"))
    if high and high >= (190 if man else 177) and not has(r"\btall\b"):
        out.append("tall" if man else "tall female")
    if size:
        chest, waist, hips = size
        if man:
            if chest - waist >= 28 and not has(r"shoulders|muscular|pectorals"):
                out.append("broad shoulders")
        else:
            more = chest - waist + (7 if waist >= 80 else 0)
            if not has(r"\bbreasts\b|flat chest"):
                out.append("small breasts" if more < 19 else "medium breasts" if more < 27 else "large breasts" if more < 36 else "huge breasts")
            if hips - waist >= 32 and not has(r"\bhips\b|curvy|voluptuous|pear"):
                out.append("wide hips")
            if waist < 60 and not has(r"\bwaist\b"):
                out.append("narrow waist")
        if waist >= (100 if man else 80) and not has(r"plump|chubby|toned|muscular|slim|slender|abs\b"):
            out.append("plump")
    if age and age >= 58 and not has(r"\bold (?:wo)?man\b|wrinkles"):
        out += ["old man"] if man else ["old woman", "wrinkles"]
    elif age and age >= 45 and man and not has(r"mature male"):
        out.append("mature male")
    return out


def refine(look, b, man):
    """The look with what the bio adds."""
    return ", ".join(x for x in (look, *tags(b, look, man)) if x)


def acts(b):
    """What they like, as something to do in a picture."""
    said, out = (b or {}).get("likes") or "", []
    for group in LIKES.values():
        for word, tag in group.items():
            if tag and tag not in out and re.search(rf"\b{re.escape(word)}\b", said, re.I):
                out.append(tag)
    return out


def saved(name):
    b = next((v for k, v in store.read_json(_file(), {}).items() if store._plain(k) == store._plain(name)), None)
    if not isinstance(b, dict):
        return None
    if "work" not in b and b.get("home"):  # from before there was work in a bio: the same one every time
        p = mix.data().people.get(name) or {}
        b = {**b, "work": work.new(names.land(b["home"]), p.get("theme") in OLD, random.Random(store._plain(name)))}
    return {k: str(b.get(k) or "") for k in PARTS}


def of(name, look="", theme="", man=False):
    """The bio of a character. Somebody without one gets the same one every time, made from how they look."""
    if b := saved(name):
        return b
    p = mix.data().people.get(name) or {"look": look, "theme": theme, "man": man}
    theme = p.get("theme") or theme
    return invent(p.get("look") or look, theme, p.get("man", man), random.Random(store._plain(name)), name, quirk_(theme, name))


def keep(name, b, first=False):
    """first: only when there is none yet"""
    b = check(b)
    with mix.lock:
        all_ = store.read_json(_file(), {})
        was = next((k for k in all_ if store._plain(k) == store._plain(name)), None)
        if was is not None and first or not any(b.values()):
            return
        all_.pop(was, None)
        all_[name] = b
        store.write_json(_file(), all_)


def rename(old, new):
    with mix.lock:
        all_ = store.read_json(_file(), {})
        was = next((k for k in all_ if store._plain(k) == store._plain(old)), None)
        if was is not None:
            all_[new] = all_.pop(was)
            store.write_json(_file(), all_)
        quirk.rename(old, new)


def lines(b):
    """[(what, how it is said)] for a card or a panel"""
    out = []
    for k in PARTS:
        v = b.get(k) or ""
        if k == "height" and (high := cm(v)):
            feet, inch = divmod(round(high / 2.54), 12)
            v = f"{high} cm ({feet} ft {inch})"
        elif k == "figure" and v:
            v += " cm"
        if v:
            out.append((NAMES[k], v))
    return out
