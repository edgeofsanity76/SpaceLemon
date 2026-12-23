"""Who a character is: age, height, measurements, what they like and where they live. It is made to go with the look, and saved with
the character. For a new character it works the other way round too: what the look does not say comes from the bio (tall, the figure,
the age), and what they like gives them something to do. All of them are adults."""
import os
import random
import re

import mix
import store

PARTS = ("age", "height", "figure", "likes", "home", "extra")
NAMES = {"age": "Age", "height": "Height", "figure": "Measurements", "likes": "Likes", "home": "Lives in", "extra": "Extra info"}
LONG = {"likes": 90, "home": 60, "extra": 120}
OLD = {"ancient", "desert_nights", "fantasy", "feudal_japan", "gothic", "medieval", "mythic", "pirate", "steampunk", "western", "beastkin"}
NEW = {"cyberpunk", "scifi", "wasteland", "superhero"}
# what they like, and what that looks like in a picture ("" when it can't be seen). any time, before cameras, today
LIKES = {"any": {"reading": "reading", "drawing": "holding sketchbook", "cooking": "holding frying pan", "baking": "", "painting": "holding paintbrush", "dancing": "dancing", "singing": "singing", "gardening": "holding flower pot", "sewing": "sewing",
                 "knitting": "knitting", "writing letters": "holding pen", "chess": "", "tea": "holding teacup", "fishing": "holding fishing rod", "juggling": "juggling", "long walks": "", "old maps": "", "swimming": "", "good company": "", "stargazing": "holding telescope", "cats": "", "riddles": ""},
         "old": {"the flute": "playing flute", "wood carving": "", "horse riding": "", "herbs": "", "archery": "", "folk tales": "", "candle making": ""},
         "new": {"photography": "holding camera", "guitar": "playing guitar", "violin": "playing violin", "video games": "holding game controller", "skateboarding": "holding skateboard", "weightlifting": "holding dumbbell", "coffee": "holding mug", "old films": "", "road trips": "", "vinyl records": "", "climbing": "", "crosswords": ""}}
# where they live, for a theme that belongs somewhere
CITIES = {"adventure": ("Cusco, Peru", "Nairobi, Kenya", "Kathmandu, Nepal", "Cairo, Egypt"), "ancient": ("Athens, Greece", "Rome, Italy", "Luxor, Egypt", "Alexandria, Egypt"), "beach": ("Rio de Janeiro, Brazil", "Sydney, Australia", "Honolulu, USA", "Barcelona, Spain"),
          "cyberpunk": ("Tokyo, Japan", "Seoul, South Korea", "Hong Kong, China", "Osaka, Japan"), "desert_nights": ("Marrakesh, Morocco", "Petra, Jordan", "Muscat, Oman", "Cairo, Egypt"), "feudal_japan": ("Kyoto, Japan", "Kanazawa, Japan", "Nara, Japan"),
          "gothic": ("Prague, Czechia", "Whitby, England", "Edinburgh, Scotland", "Brasov, Romania"), "halloween": ("Salem, USA", "Whitby, England", "Sleepy Hollow, USA"), "fantasy": ("Hallstatt, Austria", "Reykjavik, Iceland", "Bruges, Belgium", "Inverness, Scotland"),
          "medieval": ("York, England", "Carcassonne, France", "Bruges, Belgium", "Tallinn, Estonia"), "motorsport": ("Monza, Italy", "Monte Carlo, Monaco", "Le Mans, France", "Silverstone, England"), "music": ("Nashville, USA", "Berlin, Germany", "Liverpool, England", "Vienna, Austria"),
          "mythic": ("Athens, Greece", "Reykjavik, Iceland", "Varanasi, India", "Bergen, Norway"), "noir": ("Chicago, USA", "Los Angeles, USA", "New York, USA"), "pirate": ("Nassau, Bahamas", "Port Royal, Jamaica", "Havana, Cuba", "Bristol, England"), "roaring_twenties": ("New York, USA", "Chicago, USA", "Paris, France", "Berlin, Germany"),
          "steampunk": ("London, England", "Manchester, England", "Glasgow, Scotland"), "wasteland": ("Alice Springs, Australia", "Las Vegas, USA", "Coober Pedy, Australia"), "western": ("Tombstone, USA", "Dodge City, USA", "Santa Fe, USA", "Abilene, USA"), "winter_holiday": ("Innsbruck, Austria", "Tromso, Norway", "Zermatt, Switzerland", "Quebec City, Canada")}
WORLD = ("London, England", "Dublin, Ireland", "Edinburgh, Scotland", "Cardiff, Wales", "Paris, France", "Berlin, Germany", "Amsterdam, Netherlands", "Lisbon, Portugal", "Madrid, Spain", "Milan, Italy", "Stockholm, Sweden", "Warsaw, Poland", "New York, USA", "Chicago, USA", "Toronto, Canada",
         "Mexico City, Mexico", "Buenos Aires, Argentina", "Cape Town, South Africa", "Lagos, Nigeria", "Istanbul, Turkey", "Mumbai, India", "Seoul, South Korea", "Tokyo, Japan", "Melbourne, Australia", "Auckland, New Zealand")
# and in what kind of home
HOMES = {"adventure": ("a tent full of maps", "a cabin at the edge of the jungle"), "ancient": ("a white villa by the sea", "a house near the temple"), "beach": ("a beach house", "a flat above the surf shop"), "beastkin": ("a den in the forest", "a treehouse"),
         "circus": ("a painted wagon", "a trailer behind the big top"), "culinary": ("a flat above the bakery", "a house with a large kitchen"), "cyberpunk": ("a neon-lit tower block", "a loft above the night market"), "desert_nights": ("a house beside the oasis", "a house with a roof garden"),
         "fantasy": ("a cottage at the edge of the forest", "a tower by the lake"), "feudal_japan": ("a wooden house by the river", "a house below the castle"), "gothic": ("an old manor", "a flat beside the cathedral"), "halloween": ("a crooked house on the hill",),
         "medieval": ("a house inside the town walls", "a stone house by the mill"), "military": ("the barracks", "a small house near the base"), "music": ("a loft with a rehearsal room", "a tour bus, most of the year"), "mythic": ("a temple on the mountain",), "noir": ("a rented room above a bar", "a flat by the harbour"),
         "pirate": ("a cabin on the ship", "a room above the harbour inn"), "roaring_twenties": ("a grand hotel", "an apartment above the jazz club"), "scifi": ("a flat beside the spaceport", "a glass tower"), "steampunk": ("a workshop full of gears", "a house beside the airship dock"), "superhero": ("a penthouse above the city",),
         "wasteland": ("an old bus in the desert", "a shelter behind the dunes"), "western": ("a small wooden house", "a room above the saloon"), "winter_holiday": ("a chalet in the snow", "a cabin beside a frozen lake")}
TODAY = ("a flat in the centre", "a small house by the water", "a cottage with a garden", "a loft in the old town", "a houseboat", "a quiet street")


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
    if store.YOUNG.search(f"{out['likes']}, {out['home']}, {out['extra']}, {out['age']}, {out['figure']}, {out['height']}") or any(int(x or y) < 18 for x, y in card.AGE.findall(f"{out['likes']}, {out['home']}, {out['extra']}")):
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


def invent(look, theme, man, r=random):
    """A bio that goes with this look."""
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
    b["home"] = r.choice(CITIES.get(theme, WORLD))
    b["extra"] = "Lives in " + r.choice(HOMES.get(theme, TODAY))
    return {k: str(b[k]) for k in PARTS}


def fill(b, look, theme, man, r=random):
    """What the person wrote, and the rest at random."""
    mine = check(b)
    new = invent(", ".join([look or "", *tags({k: mine[k] for k in ("height", "age", "figure")}, look, man)]), theme, man, r)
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
    return {k: str(b.get(k) or "") for k in PARTS} if isinstance(b, dict) else None


def of(name, look="", theme="", man=False):
    """The bio of a character. Somebody without one gets the same one every time, made from how they look."""
    if b := saved(name):
        return b
    p = mix.data().people.get(name) or {"look": look, "theme": theme, "man": man}
    return invent(p.get("look") or look, p.get("theme") or theme, p.get("man", man), random.Random(store._plain(name)))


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
