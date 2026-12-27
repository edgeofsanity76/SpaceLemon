"""Prompts in pieces: how somebody looks, what they wear, their pose, what they do, and everything else.
The window shows lists of booru tags for each piece instead of a box to type in. Every tag can have an influence: (red hair:1.2)."""
import functools
import random
import re
from functools import lru_cache

import invent
import mix
import names
import rules
import store
import wear

bare = mix.bare  # a tag without its influence
PARTS = ("look", "clothes", "pose", "actions", "special", "intimate")
INTIMATE = ("nsfw+", "nsfw++")
# Intimate details are about the body itself. What the clothes do, what shows through them or how something moves stays under special.
# Words that say what a part of the body is like: its size, shape, colour, hair or skin. Not what happens to it.
DESCRIBE = ("tiny|small|little|medium|large|big|huge|gigantic|enormous|long|short|thick|thin|wide|narrow|broad|full|plump|chubby|round|perky|pointy|saggy|sagging|"
            "flat|heavy|petite|curvy|slim|slender|toned|muscular|soft|firm|smooth|puffy|inverted|pink|dark|light|pale|brown|black|red|tan|tanned|freckled|"
            "hairy|excessive|bushy|trimmed|shaved|sparse|dense|natural|neat|messy|blonde|ginger|grey|gray|white")
BODILY = re.compile(r"^(?:(?:very |slightly )?(?:" + DESCRIBE + r")[ -])+(?P<part>breasts?|nipples?|areolae?|pubic hair|pubes|navel|belly|stomach|hips?|thighs?|butt|ass|buttocks|crotch|groin|pussy|vulva|labia|clitoris|"
                    r"penis|testicles|anus|skin|tan ?lines?|birthmarks?|moles?|freckles|abs|waist|body hair|armpit hair|armpits?)$", re.I)  # with a word that describes it: a part on its own says nothing
STATE = re.compile(r"\b(?:out|slip|peek|through|visible|exposed|lift(?:ed|ing)?|pull(?:ed|ing)?|aside|unbuttoned|unzipped|open|covered|bouncing|jiggle|bursting|grab\w*|squeez\w*|touch\w*|holding|press\w*|cleavage|outline)\b", re.I)


# what a character gets at random, one of them, whatever the theme is: the list of the owner of the app. The person can still choose any other detail of the body
AT_RANDOM = ("pubic hair", "female pubic hair", "sparse pubic hair", "excessive pubic hair", "pubic stubble", "stray pubic hair", "pubic hair peek", "shaped pubic hair", "heart-shaped pubic hair",
             "lightning bolt-shaped pubic hair", "mismatched pubic hair", "no pubic hair", "hairless", "shaved", "landing strip", "brazilian", "full bush", "trimmed pubic hair", "neatly trimmed pubic hair")
_RANDOM = {rules.same(x) for x in AT_RANDOM}


def at_random(man):
    return [x for x in AT_RANDOM if not (man and x.startswith("female"))]


SAME_PART = {"ass": "butt", "buttocks": "butt", "pubes": "pubic hair", "stomach": "belly", "tanlines": "tan lines", "tan line": "tan lines", "areolae": "areola"}


def body_part(x):
    """Which part of the body an intimate detail is about, so that one part is not described twice."""
    if rules.same(bare(x)) in _RANDOM:
        return "pubic hair"
    m = BODILY.match(bare(x))
    if not m:
        return ""
    p = m["part"].lower()
    p = SAME_PART.get(p, p)
    return SAME_PART.get(p, p if p.endswith(("ss", "is", "abs")) or p in ("tan lines", "body hair", "pubic hair", "armpit hair") else p.rstrip("s"))


def _anywhere(x):
    return bodily(x)


rules.KEEP_ANYWHERE = lambda x: _anywhere(x)


def bodily(x):
    """Is this tag a detail of the body, for the intimate details?"""
    x = bare(x)
    return rules.same(x) in _RANDOM or bool(BODILY.match(x)) and not STATE.search(x) and not wear.is_wear(x)  # ratings with a piece of their own for what the rating shows of the body: R and 18+
WHO = ("adult woman", "adult man", "adult female", "adult male", "male focus")  # the app puts these in by itself
HAIR = re.compile(r"(?:^bald$|\b(?:aqua|black|blonde|blue|brown|green|gr[ea]y|orange|pink|purple|red|white|silver|multicolored|two-tone|gradient|streaked|split-color)\b.*\bhair$)", re.I)
EYES = re.compile(r"(?:\beyes$|^heterochromia$)", re.I)
COLOURS = "black hair|brown hair|blonde hair|red hair|orange hair|pink hair|purple hair|blue hair|light blue hair|aqua hair|green hair|grey hair|white hair|multicolored hair|two-tone hair|gradient hair|streaked hair"
# (key, name, only one at a time, for women, for men)
LOOKS = (
    ("hair", "Hair colour", True, COLOURS, COLOURS + "|bald"),
    ("length", "Hair length", True, "short hair|medium hair|long hair|very long hair", "very short hair|short hair|medium hair|long hair"),
    ("style", "Hairstyle", False, "straight hair|wavy hair|curly hair|messy hair|ponytail|high ponytail|low ponytail|side ponytail|twintails|low twintails|braid|single braid|twin braids|side braid|crown braid|hair bun|double bun|bob cut|pixie cut|hime cut|wolf cut|"
     "undercut|half updo|twin drills|ahoge|sidelocks|afro|dreadlocks", "straight hair|wavy hair|curly hair|messy hair|spiked hair|hair slicked back|undercut|sidecut|buzz cut|mohawk|pompadour|low ponytail|ponytail|topknot|dreadlocks|afro|ahoge|sidelocks"),
    ("fringe", "Fringe", True, *["blunt bangs|swept bangs|parted bangs|crossed bangs|asymmetrical bangs|hair between eyes|hair over one eye"] * 2),
    ("eyes", "Eye colour", True, *["brown eyes|blue eyes|green eyes|grey eyes|yellow eyes|orange eyes|red eyes|pink eyes|purple eyes|aqua eyes|black eyes|heterochromia"] * 2),
    ("skin", "Skin", True, *["pale skin|fair skin|tan|dark skin|very dark skin|blue skin|green skin|grey skin|red skin|purple skin"] * 2),
    ("build", "Build", False, "toned|muscular female|abs|curvy|plump|tall female|mature female|narrow waist|wide hips|thick thighs|long legs|small breasts|medium breasts|large breasts|huge breasts|gigantic breasts",
     "toned male|muscular male|abs|plump|tall|broad shoulders|large pectorals|mature male|old man"),
    ("beard", "Beard", True, "", "stubble|beard|full beard|long beard|goatee|mustache|sideburns"),
    ("face", "Face", False, *["freckles|mole under eye|mole under mouth|scar on cheek|scar across eye|thick eyebrows|long eyelashes|eyeliner|tsurime|tareme|facial mark|glasses|round eyewear|eyepatch"] * 2),
    ("marks", "Body marks", False, *["tattoo|arm tattoo|back tattoo|body freckles|scar on arm|mechanical arms|prosthetic arm"] * 2),
    ("being", "Ears, horns, wings and tails", False, *["pointy ears|long pointy ears|cat ears|fox ears|wolf ears|rabbit ears|dog ears|horse ears|cow ears|demon horns|dragon horns|curled horns|antlers|fangs|cat tail|fox tail|wolf tail|demon tail|dragon tail|"
                                                         "angel wings|demon wings|dragon wings|fairy wings|bat wings|halo|scales"] * 2))
POSES = (("poses", "Body", "standing|standing on one leg|leaning forward|leaning back|leaning to the side|contrapposto|walking|running|jumping|sitting|crossed legs|indian style|seiza|kneeling|on one knee|squatting|lying|on back|on side|on stomach|stretching|fighting stance"),
         ("arms", "Hands and arms", "hand on own hip|hands on own hips|crossed arms|arms up|arms behind back|arms behind head|outstretched arms|hand on own chin|hand on own cheek|hand in own hair|hands in pockets|own hands together|finger to mouth|waving|salute|v|thumbs up|pointing"),
         ("views", "View", "looking at viewer|looking back|looking to the side|looking up|looking down|from side|from behind|from above|from below|profile"),
         ("faces", "Expression", "smile|light smile|grin|smirk|laughing|open mouth|parted lips|one eye closed|closed eyes|blush|shy|embarrassed|surprised|serious|determined|smug|pout|frown|angry|sad|expressionless|tongue out"))
ACTIONS = (("", "Hold something", "holding flower|holding bouquet|holding book|holding cup|holding drink|holding phone|holding umbrella|holding bag|holding food|holding fruit|holding fan|holding gift|holding lantern|holding sword|holding staff|holding bow \\(weapon\\)|holding shield|holding microphone|holding camera"),
           ("", "Every day", "reading|writing|drinking|eating|cooking|cleaning|sleeping|shopping|gardening|bathing|selfie"),
           ("", "Music and art", "singing|dancing|playing guitar|playing piano|playing instrument|painting \\(action\\)|drawing \\(action\\)|taking picture"),
           ("", "Sport and adventure", "exercising|swimming|surfing|skateboarding|ice skating|riding bicycle|climbing|fishing|fighting|aiming|casting spell|flying|playing games|playing sports"),
           ("", "Friendly", "blowing kiss|beckoning|hugging object|hugging doll|adjusting eyewear|adjusting hair|playing with own hair"))
SPECIAL = (("", "Effects", "sparkle|glowing|light particles|petals|falling petals|falling leaves|snowflakes|bubble|fire|lightning|water drop|smoke|wind|wind lift|heart|star \\(symbol\\)|musical note|magic circle|aura|shiny skin|wet"),
           ("", "Animals beside them", "cat|dog|bird|rabbit|fox|horse|owl|snake|butterfly|dragon"),
           ("", "Drawing style", "pastel colors|limited palette|monochrome|sepia|sketch|lineart|flat color|watercolor \\(medium\\)|retro artstyle|1980s \\(style\\)|1990s \\(style\\)|art nouveau"),
           ("", "Light", "backlighting|sunlight|dappled sunlight"))
CLOTHES = (("", "Tops", "shirt|t-shirt|blouse|tank top|crop top|sweater|turtleneck|hoodie|corset"), ("", "Over it", "jacket|leather jacket|denim jacket|coat|trench coat|cardigan|vest|cloak|cape"),
           ("", "Bottoms", "jeans|pants|leggings|shorts|denim shorts|skirt|pleated skirt|long skirt|miniskirt"), ("", "Whole outfits", "dress|sundress|evening gown|kimono|jumpsuit|overalls|suit|armor|swimsuit"),
           ("", "Shoes and socks", "boots|thigh boots|sneakers|high heels|sandals|socks|kneehighs|thighhighs|pantyhose"), ("", "Hats and hair", "hat|witch hat|straw hat|baseball cap|beret|beanie|hood|crown|hairband|hair ribbon|hair flower"),
           ("", "Extras", "gloves|fingerless gloves|scarf|necktie|choker|necklace|earrings|bracelet|belt|sunglasses|backpack"))
FROM = {"hair": "look", "poses": "pose", "arms": "pose", "views": "pose", "faces": "pose", "actions": "actions", "roles": "special", "props": "special", "details": "special",
        "outfits": "clothes", "tops": "clothes", "bottoms": "clothes", "shoes": "clothes", "extras": "clothes", "clothes": "clothes"}


def words(text):
    return [x for x in mix.tags(store.booru(re.sub(r"[|\r\n]+", ",", str(text or ""))))]


def _listed(groups):
    return {x for g in groups for x in g[-1].split("|")}


STANCES = set("arm up|arm at side|arm behind back|arm behind head|arm support|own hands clasped|reaching|pointing at viewer|facing away|head tilt|knee up|leg up|wariza|yokozuwari".split("|"))  # read from pictures too
KNOWN = {**dict.fromkeys(_listed(SPECIAL), "special"), **dict.fromkeys(_listed(ACTIONS), "actions"), **dict.fromkeys(_listed(POSES) | STANCES, "pose"),
         **{x: "look" for g in LOOKS for t in g[3:] for x in t.split("|") if x}}


def sort(x, own=None):
    """Which piece a tag belongs to. own: {word: piece} from the prompt editor."""
    x = bare(x)
    low = x.lower()
    if low in WHO or mix.LOOK.match(x) or mix.BODY.match(x):
        return "look"
    if (wear.is_wear(x) or wear.ALSO.match(x) or wear.BARE.match(x)) and not invent.BUSY_WITH.match(x):  # making a coral necklace is something to do
        return "clothes"
    if own and (got := own.get(rules.same(x))):
        return got
    if low in KNOWN:
        return KNOWN[low]
    if rules.VIEW.match(x) or invent.FACE.match(x) or invent.STANCE.match(x):
        return "pose"
    return "actions" if invent.DOES.match(x) or rules.is_doing(x) else "special"


# What fits two boxes, whichever one somebody types it in
MOVES = {"running", "walking", "jumping", "stretching", "waving", "pointing", "salute", "crying", "sleeping", "laughing", "fighting stance", "leaning", "kneeling", "sitting"}
SEEN = re.compile(r"\b(?:pose|shot|portrait|close-up|upper body|full body|lower body|pov|dutch angle|foreshortening|tears|makeup smile)$", re.I)


def allowed(part, x, own=None):
    """May this tag be typed or chosen in this box? every, vary: the boxes of Multi, where pose and actions have none of their own."""
    if part == "figure":  # the tags of a saved pose: whatever goes with it
        return True
    x = bare(x)
    k, low = sort(x, own), x.lower()
    if part == "look":
        return k == "look"
    body = bodily(x)
    if part == "intimate":
        return body
    first = re.split(r" (?:with|of|and|in|on|under|over) ", x)[0]  # "neon jacket with lights" is a jacket
    worn = k == "clothes" or k in ("special", "look") and (sort(first) == "clothes" or any(r.search(first) for _, r in AT))
    if part == "clothes":
        return worn
    if part in ("pose", "actions"):
        return part in (k, sort(x)) or low in MOVES or part == "pose" and bool(SEEN.search(x))
    if part == "vary" and worn:
        return True
    return not body and not worn and k in (("special", "intimate") if part == "extras" else ("special", "pose", "actions"))


def home(x, own=None):
    """The box where a tag belongs."""
    k = sort(x, own)
    return k if k in ("look", "pose", "actions") else next((p for p in ("clothes", "intimate") if allowed(p, x, own)), "extras")


def sift(part, text, theme="", rating=""):
    """What was typed in a box: the tags that fit there, and where the others belong."""
    own = _own(theme, rating)
    names = [x for x in words(text) if not store.YOUNG.search(x)]
    good = [x for x in names if allowed(part, x, own)]
    return {"names": good, "home": {x: home(x, own) for x in names if x not in good}}


# Where a piece of clothing goes. Two pieces for the same place don't go together; a whole outfit takes the place of a top and a bottom
AT = tuple((k, re.compile(rf"\b(?:{w})$", re.I)) for k, w in (
    ("feet", "boots|heels|sandals|sneakers|shoes|footwear|loafers|slippers|stilettos|geta|flip-flops|high tops"),
    ("legs", "socks|kneehighs|thighhighs|pantyhose|tights|stockings"),
    ("under", "bra|panties|lingerie|thong|underwear|negligee|babydoll|chemise"),
    ("over", "jacket|coat|raincoat|blazer|cardigan|cape|cloak|capelet|poncho|parka|vest|waistcoat|haori|shawl"),
    ("full", "dress|gown|sundress|minidress|leotard|bodysuit|jumpsuit|catsuit|robes?|kimono|yukata|toga|uniform|costume|suit|spacesuit|pantsuit|overalls|wetsuit|bikini|swimsuit|armor"),
    ("top", "shirt|t-shirt|blouse|top|sweater|hoodie|turtleneck|corset|bustier|breastplate|tunic|halterneck|bandeau"),
    ("bottom", "skirt|miniskirt|pants|trousers|jeans|shorts|leggings|hakama|loincloth|sarong|swim trunks"),
    ("head", "hat|cap|beret|helmet|crown|tiara|circlet|hood|beanie|headdress|headscarf|bandana|fedora|tricorne|turban"),
    ("hands", "gloves|mittens|gauntlets"), ("neck", "choker|necklace|pendant|amulet"), ("throat", "scarf|necktie|bowtie|tie|ascot|neckerchief"), ("waist", "belt|sash|obi"), ("ears", "earrings?"), ("eyes", "goggles|sunglasses|glasses|eyewear")))
OUT = {"full": {"full", "top", "bottom", "under"}, "top": {"top", "full"}, "bottom": {"bottom", "full"}}


def place(x):
    """Where it is worn; what has no place of its own only goes with itself."""
    x = re.sub(r" \\\(.*", "", bare(x)).lower()
    return next((k for k, r in AT if r.search(x)), rules.same(x))


def put_on(text, mine, theme="", rating="", man=False):
    """The clothes that somebody chose, together with those of the theme: a chosen piece takes the place of what the
    prompt has there, and everything else stays."""
    mine = words(mine)
    if not mine:
        return text
    at, had = {place(x) for x in mine}, words(text)
    gone = at.union(*(OUT.get(k, ()) for k in at))
    names = {rules.same(bare(x)) for x in mine}
    is_worn = lambda x: sort(x) == "clothes" and not wear.BARE.match(bare(x))
    left = [x for x in had if rules.same(bare(x)) not in names and not (is_worn(x) and place(x) in gone) and not (at & set(OUT) and wear.BARE.match(bare(x)))]
    more = []
    if any(is_worn(x) and place(x) == "full" for x in had) and rating in rules.ratings(theme):
        for a, b, k in (("top", "bottom", "bottoms"), ("bottom", "top", "tops")):  # the theme had one piece, such as a dress: now the other half is missing
            if a in at and b not in at and "full" not in at:
                d = rules.Draw(theme, rating, "|".join(sorted(names)), man)
                more = wear.colour(d.pick(d.g[k], need=True, want=lambda x: place(x) == b and not store.YOUNG.search(x)), "|".join(sorted(names)))
    return ", ".join([*left, *more, *mine])


def there(mine, text):
    """Which of these tags are in the prompt, whatever their influence is."""
    had = {rules.same(bare(x)) for x in words(text)}
    return [x for x in words(mine) if rules.same(bare(x)) in had]


def with_extras(text, mine):
    """The prompt with the extra details of the person behind it. One that is in it already gets the influence they gave it."""
    mine = list({rules.same(bare(x)): x for x in words(mine)}.values())
    names = {rules.same(bare(x)) for x in mine}
    return ", ".join([*(x for x in words(text) if rules.same(bare(x)) not in names), *mine])


def _own(theme, rating):
    out = {}
    for man in (False, True) if rating in rules.ratings(theme) else ():
        for k, g in rules.groups(theme, rating, man).items():
            if k in FROM:
                out.update({rules.same(x): "intimate" if k == "details" and rating in INTIMATE and bodily(x) else FROM[k] for x in g["terms"]})
    return out


def always(theme, rating):
    """The words that every picture of this theme and rating gets from its positive prompt. They need no box in Create. A pose stays: the person can have chosen it."""
    if rating not in rules.ratings(theme):
        return set()
    own = _own(theme, rating)
    return {x for man in (False, True) for x in rules.said(rules.of(theme, rating, man)["positive"]) if sort(x, own) != "pose"}


def cut(text, theme="", rating="", garment="", name=""):
    """A whole prompt in pieces. garment: the words of a saved outfit, which belong to the clothes whatever they say."""
    own, worn, out = _own(theme, rating), {x.lower() for x in words(garment)}, {k: [] for k in (*PARTS, "always")}
    sure = always(theme, rating)
    for x in words(text):
        if x.lower() not in ("{name}", name.lower()) and bare(x).lower() not in WHO:
            k = "clothes" if x.lower() in worn else "always" if rules.same(bare(x)) in sure else sort(x, own)
            if x not in out[k]:
                out[k].append(x)
    return out


def another(text, name, theme, rating, posed=False):
    """The same new character in another automatic outfit of the theme, and another pose unless the person chose it (posed). For drafts to choose from."""
    man, has = store.man(text), cut(text, theme, rating)
    new = cut(mix.outfit("", theme, rating, "auto", ", ".join(has["look"]))[1], theme, rating)
    if store.settings()["clothes"]:  # one set of colours that goes together
        new["clothes"] = wear.colour(new["clothes"], wear.key(name, theme) + str(random.random())) or new["clothes"]
    away = {x.lower() for k in ("clothes", *(() if posed else ("pose",))) for x in has[k]}
    rest = [x for x in words(text) if x.lower() not in away]
    return ", ".join(dict.fromkeys([*rest, *(() if posed else new["pose"]), *new["clothes"]]))


def groups(theme, rating, man):
    """The lists to choose from, for each piece."""
    got = {"look": [{"key": k, "name": n, "one": one, "tags": t.split("|")} for k, n, one, *both in LOOKS if (t := both[bool(man)])]}
    later = rating == "+"  # a new character: the intimate details of R and 18+, kept for later
    sets = [rules.groups(theme, r, man) for r in ([r for r in INTIMATE if r in rules.ratings(theme)] if later else [rating]) if r in rules.ratings(theme)]
    def some(key):
        rows = [(v, x) for s in sets for x, v in s[key]["terms"].items()]
        return list(dict.fromkeys(x for _, x in sorted(rows, key=lambda r: -r[0])))
    if hers := [x for r in rules.ratings(theme)[:1] for x, v in sorted(rules.groups(theme, r, man)["hair"]["terms"].items(), key=lambda y: -y[1])]:
        got["look"].insert(3, {"key": "hairdo", "name": "Hair styles of this theme", "one": False, "tags": hers})
    got["pose"] = [{"key": k, "name": n, "one": k != "poses", "tags": list(dict.fromkeys([*some(k), *t.split("|")]))} for k, n, t in POSES]
    plain = lambda rows: [{"key": "", "name": n, "one": False, "tags": t.split("|")} for _, n, t in rows]
    def fits(key, name, keep=lambda x: True):
        tags = [x for x in some(key) if keep(x)]
        return [{"key": key, "name": name, "one": False, "tags": tags}] if tags else []
    got["actions"] = fits("actions", "Fits the theme and rating") + plain(ACTIONS)
    close = rating in INTIMATE or later  # what the rating shows has a piece of its own
    got["special"] = fits("roles", "Role in this theme") + fits("props", "Details of this theme", lambda x: not store.PLACE.match(x)) + fits("details", "What this rating shows", lambda x: not (close and bodily(x))) + plain(SPECIAL)
    got["intimate"] = [{"key": "random", "name": "What the app picks from", "one": True, "tags": at_random(man)}, *fits("details", "Body details of this rating", lambda x: bodily(x) and rules.same(x) not in _RANDOM)] if close else []
    got["clothes"] = [g for key, name in (("outfits", "Whole outfits of this theme"), ("tops", "Tops of this theme"), ("bottoms", "Bottoms of this theme"), ("shoes", "Shoes of this theme"), ("extras", "Extras of this theme"))
                      for g in fits(key, name, lambda x: sort(x) == "clothes")] + plain(CLOTHES)
    own = _own(theme, rating)
    for part, rows in got.items():
        for g in rows:
            g["tags"] = [x for x in g["tags"] if not store.YOUNG.search(x) and (part != "special" or allowed("extras", x, own))]
        got[part] = [g for g in rows if g["tags"]]
    return got


NOTHING = .25  # so often nobody has anything to do: just a pose. With what does not go with the pose it is about a third
SECOND = .35  # so often somebody does a second thing, when there is one that goes with the first
MOST = {"pose": rules.POSES + 1, "actions": 3, "special": 6}  # tags from one press of the random button. Nobody can do more than three things at once
# which lists the tags of a piece come from, in this order, until there are enough
ORDER = {"pose": rules.STANCE, "actions": ("actions",) * 3, "special": ("props", "roles", "details", "props", "details", "props")}
ONCE = ("poses", "views", "roles")  # a second one works against the first
EYES = re.compile(r"\b(?:eyes?|eyebrows?|blush|wink|tears?|tongue|biting)\b", re.I)
# What the body is like belongs to the look. A random tag does not add fins, a tail or a snake body to somebody
# who was made without them: only a tag the person chose does.
BODY = re.compile(r"\b(?:fins?|wings?|tails?|horns?|halo|scales|tentacles?|feathers|fur|paws?|hooves|claws|gills|extra (?:arms|eyes)|one eye|third eye|"
                  r"cyclops|gorgon|medusa|harpy|phoenix|sphinx|titan|giant(?:ess)?|centaur|lamia|naga|mermaid|merfolk|slime girl|kitsune|fox|wolf|cat|dragon(?:ess)?|"
                  r"animal ears|\w+ ears|beastkin \w+|monster girl|snake hair|multiple arms)\b", re.I)
BOTH_ARMS = re.compile(r"\b(?:arms|hands|hugging|clasped|stretching|waving|salute)\b", re.I)
SPARE = "wind|sparkle|light particles|petals|falling petals|bubble|heart|musical note|sunlight|backlighting"  # goes with every theme


def _within(a, b):
    """nun and traditional nun: one says what the other says"""
    a, b = (f" {rules.same(bare(x))} " for x in (a, b))
    return a in b or b in a


def _beside(k, x, got):
    """Can this tag stand beside the ones that were drawn before? got: [(list, tag)]"""
    same = [y for g, y in got if g == k]
    if k == "faces":  # one for the mood and one for the eyes, not two smiles
        return all(bool(EYES.search(x)) != bool(EYES.search(y)) for y in same)
    if k == "arms":  # two only when each needs one hand
        return not same or not any(BOTH_ARMS.search(y) for y in (x, *same))
    return True


def draw(part, theme, rating, man, now="", others="", seed=None, many=None):
    """Tags for one piece at random, from the words of this theme and rating in the Prompts tab: what is used
    often comes up often, what is never used does not. They fit the other tags of the prompt, and differ from now.
    many: how many there should be; there can be fewer when the lists are short. None: what is right for this piece."""
    if part not in ("pose", "actions", "special", "intimate"):
        raise store.Problem("There is nothing to draw at random here.")
    if part == "intimate" and (rating == "+" or rating in INTIMATE):  # one of a fixed list, the same for every theme
        rows = at_random(man)
        rows = [x for x in rows if x not in map(bare, words(now))] or rows
        return [rules.turn(rows, lambda x: f"body {x}") if seed is None else random.Random(seed).choice(rows)]
    if part == "intimate":
        raise store.Problem("Intimate details are only for R and 18+.")
    if rating not in rules.ratings(theme):
        raise store.Problem("Choose a theme and a rating first.")
    d = rules.Draw(theme, rating, random.random() if seed is None else seed, bool(man), rules.spent() if seed is None else None)
    d.have += [rules.same(bare(x)) for x in words(others)]
    old = {rules.same(bare(x)) for x in words(now)}
    good = lambda x: rules.same(bare(x)) != rules.same(theme) and (part != "special" or rules.worn_with(x, others)) and not store.YOUNG.search(x) and not wear.BARE.match(x) and not BODY.search(x) and sort(x, own) == part
    own, got_ = _own(theme, rating), []

    def one(*groups, most=1, name=""):
        """From the first of these groups that has something. A group that is never used stays out."""
        groups = [g for g in groups if g and g["on"] and any(g["terms"].values())]
        if len(groups) > 1 and d.r.random() >= d.likely(groups[0]):
            groups.reverse()
        for g in groups:
            new = lambda x: good(x) and x not in [y for _, y in got_] and (not many or _beside(name, x, got_)) and not (body_part(x) and body_part(x) in {body_part(y) for _, y in got_}) and not any(_within(x, y) for _, y in got_)
            for want in (lambda x: new(x) and rules.same(x) not in old, new):  # something else than now, if there is
                if got := d.pick(g, most, need=True, want=want):
                    got_.extend((name, x) for x in got)
                    return got
        return []
    if man:  # the lists for men are short: what anybody can do or hold in this theme goes too
        hers = rules.groups(theme, rating, False)
        for k in ("actions", "props"):
            more = {x: v for x, v in hers[k]["terms"].items() if not store.NOT_HIS.match(x) and x not in d.g["roles"]["terms"]}
            d.g = {**d.g, k: {**d.g[k], "terms": {**more, **d.g[k]["terms"]}}}
    if many or part == "pose":
        many = max(2 if part == "pose" else 1, min(MOST[part], int(many or MOST[part])))
        order = ("poses", "faces", *d.r.sample(["views", "arms"], 2)) if part == "pose" else ORDER[part]  # the pose and the expression first, then one of the others
        for k in order * 2:  # the second time round for what another list did not have
            most = 1 if k in ONCE else 2 if k == "details" and part == "special" else MOST[part]  # special attributes are mostly of the theme: what the rating shows is at most two of them
            if len(got_) < many and sum(g == k for g, _ in got_) < most:
                one(d.g[k], name=k)
        got = [x for _, x in got_][:many]
    elif part == "actions":
        got = one(d.g["actions"])
        if got and d.r.random() < SECOND:
            before, good_ = list(got), good
            good = lambda x: good_(x) and at_once(x, before[0])
            got = [*before, *one(d.g["actions"])]
    else:  # something of the rating and something of the theme
        got = one(d.g["details"], most=2) + one(*d.r.sample([d.g["props"], d.g["roles"]], 2))
    if not got:
        raise store.Problem("This theme and rating have no words for this. Add some in the Prompts tab.")
    if seed is None:
        rules.use(got)
    return list(dict.fromkeys(map(d.heavy, got)))


# What takes the whole body does not go with a pose that is low or in the air, and nothing goes with hands that are busy
WHOLE = re.compile(r"^(?:climbing|swinging on|running|racing|riding|walking|jumping|double jumping|leaping|hopping|dancing|waltzing|tap dancing|belly dancing|surfing|crawling|crossing|doing|flying|landing|pouncing|"
                   r"stalking|skateboarding|skating|exercising|weightlifting|boxing|playing sports|charging|juggling|snorkeling|hula hooping|spinning (?:around|a hula)|rolling on|kicking|posing|stretching|balancing|steering|dodging|chasing|pitching|bowing (?!a )|stopping|lifting a car|paddling|sweeping|mopping|vacuuming)\b", re.I)
LOW = re.compile(r"\b(?:sitting|lying|on (?:back|side|stomach)|kneeling|squatting|crouching|seiza|wariza|indian style|knees up|one knee|crossed legs|reclining|all fours|sleeping|legs up|floating|fighting stance|lunging|standing on one leg)\b", re.I)


FREE = re.compile(r"^(?:looking|singing|laughing|talking|listening|whistling|winking|thinking|daydreaming|watching|shouting|whispering|sweating|breathing|smelling|licking|blushing|walking|strolling|floating)\b", re.I)


def at_once(a, b):
    """Can somebody do both? One of the two leaves the hands free, and neither takes the whole body in another way."""
    a, b = bare(a), bare(b)
    if _within(a, b) or _body(a) and _body(b) or FREE.match(a) and FREE.match(b) and a.split()[0].lower() == b.split()[0].lower():
        return False
    return any(FREE.match(x) and not WHOLE.match(y) and not REST.match(y) for x, y in ((a, b), (b, a)))


def doing(text, theme, rating, man, able=None, upright=False):
    """able: says whether there is a pose for it, when the app chooses the pose after this. Then the pose in the prompt is no reason to do nothing. Now and then it is
    two things that go together, with a comma. Something to do in this theme, at random, for a prompt that says nothing about it: 'mending a sail'. It fits the
    pose, and was not used yet if there is anything else. '' when the prompt has an action, or nothing fits."""
    if rating not in rules.ratings(theme):
        return ""
    had = cut(text, theme, rating)
    if had["actions"] or not able and any(BOTH_ARMS.search(x) or invent.BUSY.match(bare(x)) for x in had["pose"]):
        return ""
    d = rules.Draw(theme, rating, random.random(), bool(man), rules.spent())
    d.have += [rules.same(bare(x)) for x in words(text)]
    g = d.g["actions"]
    if not g["on"]:  # switched off in the prompt editor
        return ""
    if man:  # the lists for men are short
        hers = rules.groups(theme, rating, False)["actions"]["terms"]
        g = {**g, "terms": {**{x: v for x, v in hers.items() if not store.NOT_HIS.match(x)}, **g["terms"]}}
    low, own = not able and any(LOW.search(x) for x in had["pose"]), _own(theme, rating)
    both = {rules.same(x) for x in g["terms"] if sort(x, own) in ("pose", "clothes")}  # what is under Actions is an action, also when it is a pose or says something about the clothes. Then it takes the place of the pose
    good = lambda x: not store.YOUNG.search(x) and not (upright and store.level(x)) and not re.match(r"racing (?:driver|champion)", x, re.I) and not (low and WHOLE.match(x)) and not (rating == "sfw" and wear.BARE.match(x)) and (sort(x, own) == "actions" or rules.same(x) in both and not any(map(_body, had["pose"]))) and (not able or able(x))
    if got := d.pick(g, need=True, want=good):
        more = d.pick(g, need=True, want=lambda x: good(x) and at_once(x, got[0]), again=False) if random.random() < SECOND else []
        return ", ".join(map(d.heavy, (got[0], *more[:1])))
    return ""


def _body(x):
    """Does this tag say how the body is: standing, sitting, lying?"""
    a = alike(x)
    return bool(a) and a[0] == "body"


def one_way(says, act, theme, rating):
    """How they stand, without the pose itself when what they do is one already"""
    poses = {rules.same(x) for m in (False, True) for x in rules.groups(theme, rating, m)["poses"]["terms"]}
    if not any(rules.same(bare(x)) in poses or _body(x) for x in words(act)):
        return says
    return ", ".join(x for x in words(says) if rules.same(bare(x)) not in poses)


def added(text, more):
    """The prompt with these tags behind it, without the ones that are there already, also with another influence"""
    have = {rules.same(bare(x)) for x in words(text)}
    return ", ".join([*words(text), *(x for x in more if rules.same(bare(x)) not in have)])


def with_doing(text, x, posed=False):
    """The prompt with something to do in front. posed: the person chose the pose, so a plain 'standing' stays."""
    return ", ".join([x, *(y for y in words(text) if posed or bare(y).lower() != "standing")])


def still(act, text):
    """What of the things to do is in the prompt"""
    has = {bare(x): x for x in words(text)}
    return ", ".join(has[bare(x)] for x in words(act) if bare(x) in has)


def bared(text, theme, rating, parts, keep=()):
    """A prompt that was made at random without some of its pieces, such as the pose. keep: tags that the person chose"""
    c, keep = cut(text, theme, rating), {rules.same(bare(x)) for x in keep}
    away = {x for k in parts for x in c[k] if rules.same(bare(x)) not in keep}
    return ", ".join(x for x in words(text) if x not in away)


LOW = re.compile(r"\b(?:sitting|kneeling|on one knee|crawling|crouching|squatting|leaning forward|reaching (?:out|forward)|seiza|wariza|legs crossed|crossed legs|indian style)\b", re.I)


def stances(theme, rating, man, n=12, upright=False, wide=False):
    """Some ways to stand and look in this theme, to find one that there is a new pose for. upright: nothing that needs a wide page, such as lying.
    wide: what fills a wide page, because somebody who stands is small on it"""
    if wide:
        rows = [x for _ in range(4) for x in stances(theme, rating, man, n)]
        return ([x for x in rows if store.level(x) or LOW.search(x)] or ["sitting", "lying on side", "reclining"])[:n]
    rows = [rules.Draw(theme, rating, random.random(), bool(man), rules.spent()).stance(upright) for _ in range(n)]
    return [x for x in rows if not store.level(x)] or ["standing"] if upright else rows


_BUSY = re.compile(r"^(?:reading|typing|writing|steering|driving|playing|dancing|sleeping)", re.I)  # things to do. They suggest a pose and don't name one


BODIES = 10


def with_body(text, theme="", rating="", man=False, figure="", upright=False):
    """The prompt, with a tag for what the body does if there is none: standing, sitting, kneeling. Every picture has one. It comes from the theme and goes with the rest of the
    prompt. figure: what the stick figure does that this picture follows"""
    says = [(alike(x)[1], bool(_BUSY.match(bare(x)))) for x in stance(text) if alike(x)[0] == "body"]
    if any(not busy for _, busy in says):
        return text
    tag = figure
    if not tag and rating in rules.ratings(theme):
        d, looks = rules.Draw(theme, rating, random.random(), bool(man), rules.spent()), [*({b for k, b in x if k == "body"} for x in hints(text)), *({b} for b, _ in says if b != "leap")]
        d.have += [rules.same(bare(x)) for x in words(text)]
        good = lambda x: (a := alike(x)) and a[0] == "body" and not _BUSY.match(bare(x)) and not ODD.match(bare(x)) and not any(clash(y, [bare(x)]) for y in words(text)) and not (upright and store.level(bare(x)))
        rows = {rules.same(x): x for x in d.g["poses"]["terms"] if good(x) and rules.same(x) not in d.no} if d.g["poses"]["on"] else {}
        if d.g["poses"]["on"] and len(rows) < BODIES:  # a theme with few of them would have the same ones all the time
            rows = {**{rules.same(x): x for x in POSES[0][-1].split("|") if good(x) and rules.same(x) not in d.no}, **rows}
        if rows := [x for x in rows.values() if all(alike(x)[1] in y for y in looks if y)] or [*rows.values()]:
            tag = d.heavy(rules.turn(rows))
    if not tag:
        tag = {"sit": "sitting", "lie": "lying"}.get(says[0][0] if says else "", "standing")
    return ", ".join([*words(text), tag])


def suits(rows, act):
    """The ways to stand that go with what they do: somebody who sits on an edge does not stand"""
    good = [x for x in rows if stands(act, words(x)) and not any(clash(a, words(x)) for a in words(act))] if act else rows
    return good or rows


def idle(text, theme, man, rating=""):
    """A prompt that was made at random, without what the theme gave them to do: every picture gets something else to do."""
    if rating not in rules.ratings(theme):
        return text
    acts = {rules.same(x) for m in {False, bool(man)} for x in rules.groups(theme, rating, m)["actions"]["terms"]}
    return ", ".join(x for x in words(text) if rules.same(bare(x)) not in acts)


REST = re.compile(r"^(?:sleeping|bathing|swimming|floating|freediving)\b", re.I)
HANDS = re.compile(r"^(?:hugging|carrying|playing (?:\w+ )?(?:guitar|piano|instrument|violin|flute|drums|games)|taking picture|aiming|drawing bow|cooking|writing)\b", re.I)
TWO = re.compile(r"\b(?:arms (?:up|behind|crossed|at sides)|crossed arms|hands (?:on|in|up|behind)|own hands|outstretched arms|spread arms|heart hands|all fours|handstand)\b", re.I)


def clash(x, tags):
    """Can't somebody do this in a pose with these tags? Running does not go with a pose, sleeping not with standing, and both hands can't be busy twice."""
    x, tags = bare(x), [bare(t) for t in tags]
    if any(rules.same(x) == rules.same(t) for t in tags):
        return False
    if wear.is_wear(x):  # running shoes
        return False
    return bool(WHOLE.match(x) or REST.match(x) and any(store._UP.match(t) for t in tags) or (HANDS.match(x) or x.lower().startswith("holding ")) and any(TWO.search(t) for t in tags))


AT_THING = re.compile(r"^looking (?:at (?!viewer|another|camera)|through|around|out|for|into|over (?!own|shoulder))", re.I)  # something to do, not where the camera is


def doable(x, tags):
    """Can somebody do this in a pose with these tags? Walking and climbing go with a figure that is upright."""
    if not WHOLE.match(bare(x)) or wear.is_wear(bare(x)):
        return not clash(x, tags)
    body = {a[1] for t in tags if (a := alike(t)) and a[0] == "body"} or {"stand"}
    return body <= {"stand", "leap", "lean"} and not any(TWO.search(bare(t)) for t in tags)


def _placing(theme="", rating=""):
    """A function that says what a tag places: "body", "arms", "view" or None"""
    sort_of, kinds = lambda x: rules.same(bare(x)), {k: {rules.same(x) for g in POSES if g[0] == k for x in g[-1].split("|")} for k in ("poses", "arms", "views")}
    for man in (False, True) if rating in rules.ratings(theme) else ():
        for k in kinds:
            kinds[k] |= {rules.same(x) for x in rules.groups(theme, rating, man)[k]["terms"]}
    stances = {rules.same(x) for x in STANCES}

    def places(x):
        s, b = sort_of(x), bare(x)
        if wear.is_wear(b):  # running shoes
            return None
        if s in kinds["views"] or rules.VIEW.match(b) and not AT_THING.match(b):
            return "view"
        if s in kinds["poses"] or not (s in kinds["arms"] or s in stances or invent.STANCE.match(b)):
            return "body" if s in kinds["poses"] else None
        return "arms" if s in kinds["arms"] or invent.ARMS.search(b) else "body"
    return places


# What looks alike in a pose: (kind, name, words). The first that matches counts
ALIKE = [(kind, name, re.compile(rf"^(?:{words_})", re.I)) for kind, name, words_ in (
    ("body", "lie", r"lying|on (?:back|side|stomach)$|reclining|sleeping"), ("body", "squat", r"squatting|crouching"),
    ("body", "kneel", r"kneeling|on one knee|all fours"),
    ("body", "sit", r"sitting|wariza|yokozuwari|seiza|indian style|crossed legs|knees up|lotus position|hugging own legs|knees to chest|reading|typing|writing|steering|driving|playing (?:piano|drums)"),
    ("body", "leap", r"jumping|running|leaping|kicking|flying|midair|dancing"),
    ("body", "back", r"leaning back"), ("body", "lean", r"leaning|bent over"), ("body", "stand", r"standing|contrapposto|walking|legs apart|fighting stance|dynamic pose"),
    ("arms", "hip", r"hands? on (?:own )?hips?\b"), ("arms", "pocket", r"hands? in (?:own )?pockets?\b"), ("arms", "crossed", r"crossed arms|arms crossed"),
    ("arms", "behind", r"arms behind back"), ("arms", "head", r"arms behind head|hands? (?:on|in|behind) (?:own )?(?:head|hair)|adjusting (?:hair|head|hat)"),
    ("arms", "face", r"hands? (?:on|to|over) (?:own )?(?:face|cheeks?|chin|mouth)|finger to mouth|adjusting eyewear|blowing kiss|drinking|eating"),
    ("arms", "together", r"own hands (?:together|clasped)|hands (?:together|clasped)|heart hands|praying|hands on own chest"),
    ("arms", "out", r"outstretched|spread arms|reaching|pointing|selfie"), ("arms", "leg", r"hands? on (?:own )?(?:knees?|thighs?|legs?)|arm support"),
    ("arms", "up", r"arms? up|hands? up|waving|salut|peace sign|\bv$|beckoning|stretching|flexing|paw pose|claw pose|cheering|casting spell"),
    ("view", "back", r"from behind|looking back|facing away|(?:looking )?over (?:own )?shoulder|back$"), ("view", "side", r"from side|profile|three-quarter view|looking to the side|looking away|looking afar"),
    ("view", "front", r"looking at viewer|facing viewer|straight-on"))]
NEAR = {frozenset(x): v for x, v in ((("kneel", "squat"), .3), (("kneel", "sit"), .2), (("sit", "squat"), .2), (("leap", "stand"), .3), (("lean", "stand"), .3), (("back", "stand"), .3), (("back", "sit"), .3), (("up", "out"), .4), (("up", "face"), .3),
                                     (("up", "head"), .4), (("face", "head"), .3), (("behind", "head"), .2))}
WORTH = {"body": 3, "arms": 1.5, "view": .5}
# Things to do that don't name a pose, and what they look like most of the time
HINTS = [(re.compile(rf"^(?:{words_})", re.I), frozenset(x)) for words_, x in (
    (r"sunbathing|napping|dreaming|stargazing", (("body", "lie"), ("body", "back"))),
    (r"resting|relaxing|lounging|meditating|bathing|soaking|picnic|fishing", (("body", "sit"), ("body", "lie"), ("body", "back"))),
    (r"studying|working|riding|painting|drawing(?! (?:bow|sword|weapon))|knitting|gaming|playing (?:chess|cards|video game|games)", (("body", "sit"),)),
    (r"swimming|floating|diving|climbing|surfing|skating|fighting|playing(?! (?:chess|cards|video game|games|piano|drums))", (("body", "leap"), ("body", "stand"))),
    (r"investigating|searching|gathering|gardening|petting|examining|inspecting", (("body", "squat"), ("body", "lean"), ("body", "kneel"))),
    (r"exploring|looking (?:around|out)|talking|singing|confident|elegant|posing|shopping|serving|cooking|holding|carrying|guarding|celebrating|cheering|casting", (("body", "stand"),)),
    (r"celebrating|cheering|casting|singing", (("arms", "up"), ("arms", "out"))), (r"confident|posing|elegant", (("arms", "hip"), ("arms", "head"))),
    (r"looking (?:around|out)", (("view", "side"),)))]


@functools.lru_cache(4000)
def alike(x):
    """What a tag says about a pose: ("body", "sit"), or None"""
    x = bare(x)
    return None if wear.is_wear(x) else next(((kind, name) for kind, name, what in ALIKE if what.match(x)), None)


def stance(text):
    """The words of a prompt that say something about the pose."""
    return [x for x in words(text) if alike(x)]


def hints(text):
    """What the things to do in a prompt say about the pose, where it does not name one: [the kinds of pose that go with it]"""
    said = {alike(x)[0] for x in stance(text)}
    return [y for x in words(text) if not wear.is_wear(bare(x)) and not alike(x) for what, looks in HINTS if what.match(bare(x)) and (y := {z for z in looks if z[0] not in said})]


ODD = re.compile(r"^(?:all fours|bent over|top-down bottom-up|jack-o' challenge|handstand|upside-down|arched back)", re.I)  # nobody expects these when the prompt does not say so


@functools.lru_cache(64)
def _asks(text):
    """What fits needs to know about a prompt, which is the same for every pose"""
    return stance(text), hints(text), [rules.same(bare(x)) for x in words(text) if not alike(x)], _bold(words(text)) - {"breast", "breasts"}, any(ODD.match(bare(x)) for x in words(text))


def stands(text, tags):
    """Is the body in a pose with these tags as the prompt says? True when the prompt says nothing about it"""
    want = {alike(x) for x in stance(text) if alike(x)[0] == "body"}
    return not want or bool(want & ({a for x in tags if (a := alike(x)) and a[0] == "body"} or {("body", "stand")}))


def _bold(xs):
    import read
    return {y.lower() for x in xs for y in read.SPICY.findall(bare(x))}


def fits(text, tags):
    """How well a pose with these tags goes with a prompt: what it says about the body, the arms and the view counts most, then what the things to do suggest. More is better."""
    asked, hinted, others, bold, odd = _asks(text)
    has, names, much = [a for x in tags if (a := alike(x))], {rules.same(bare(x)) for x in tags}, 0
    body = {n for k, n in has if k == "body"} or {"stand"}  # it says nothing: they stand
    turned = ("view", "back") in has
    for x in asked:
        kind, name = alike(x)
        if rules.same(bare(x)) in names:
            much += WORTH[kind] * (4 if name == "back" and kind == "view" else 1)
        elif kind == "body":
            much += 3 * max(.7 if n == name else NEAR.get(frozenset((n, name)), 0) for n in body)
        elif kind == "view":
            much += (1.6 if name == "back" else .4) * ((kind, name) in has)
        else:
            much += 1.5 * max([.7 if n == name else NEAR.get(frozenset((n, name)), 0) for k, n in has if k == "arms"] or [0])
    much += 1.5 * sum(x in names for x in others)  # leg up, head tilt
    for looks in hinted:
        kind = next(iter(looks))[0]
        much += .4 * WORTH[kind] * bool(looks & {*has, *(("body", n) for n in body)})
    if turned and not any(alike(x) == ("view", "back") for x in asked):
        much -= 1  # nobody asked to see the back
    if not odd and any(ODD.match(bare(x)) for x in tags):
        much -= 4
    if not bold and _bold(tags):
        much -= 9  # the prompt has nothing like that
    kinds = {alike(x)[0] for x in asked}
    return much - .3 * sum(k in kinds and k != "view" and not any(alike(x) == (k, n) for x in asked) for k, n in set(has))


def _mild(tags, rating):
    """The tags of a pose that a picture of this rating can have"""
    import read
    return [x for x in tags if rating not in ("sfw", "nsfw") or not read.SPICY.search(bare(x))]


def with_pose(text, tags, theme="", rating="", posed=False, keep=()):
    """The prompt with the tags of the pose it follows. Where the two say something different, the pose counts: its tags take the place of how the body is placed there,
    and what can't be done in that pose goes. Where we look from only changes when the pose says something about it. posed: the person chose tags for the pose; those
    that say something the pose does not say stay. keep: tags that stay in any case"""
    tags = _mild(tags, rating)
    if not tags:
        return text
    places, names = _placing(theme, rating), {rules.same(bare(x)) for x in tags}
    has = {places(x) for x in tags} - {None}
    away = has if posed else has | {"body", "arms"}
    left = [x for x in words(text) if rules.same(bare(x)) not in names and (x in keep or places(x) not in away and doable(x, tags))]
    return ", ".join([*left, *tags])


PLAIN_POSE = re.compile(r"^(?:standing|sitting|lying|kneeling|squatting)$", re.I)


@functools.lru_cache(20000)
def _merged(says, tags):
    """(the tags of the theme that go with this pose, the tags of the pose that stay beside them)"""
    has = [a for x in tags if (a := alike(x))]
    body, arms, turned = {n for k, n in has if k == "body"} or {"stand"}, {n for k, n in has if k == "arms"}, ("view", "back") in has
    mine, away = [], set()
    for x in says:
        kind, name = alike(x) or ("", "")
        if not doable(x, tags):
            continue
        if AT_THING.match(bare(x)):
            away |= {t for t in tags if re.match(r"looking at viewer", bare(t), re.I)}
        elif kind == "body":
            if not any(n == name or NEAR.get(frozenset((n, name)), 0) >= .3 for n in body):
                continue
            away |= {t for t in tags if PLAIN_POSE.match(bare(t))}
        elif kind == "arms":
            if arms and name not in arms:
                continue
            away |= {t for t in tags if alike(t) == (kind, name)}
        elif kind == "view" or rules.VIEW.match(bare(x)):
            back = name == "back" or bool(re.match(r"back view", bare(x), re.I))
            if back != turned:
                continue
            if back or re.match(r"(?:looking|facing|profile|side view|over|three-quarter)", bare(x), re.I):  # two ways to look don't go together
                away |= {t for t in tags if alike(t) and alike(t)[0] == "view" and (back or alike(t)[1] == "front")}
        mine.append(x)
    names = {rules.same(bare(x)) for x in mine}
    return tuple(mine), tuple(t for t in tags if t not in away and rules.same(bare(t)) not in names)


def follow(text, says, act, tags, theme, rating, posed=False):
    """The prompt of a picture that follows a pose with these tags. says: how the theme suggests they stand; act: what they do. Both stay as far as the pose allows it. -> (prompt, tags for the pose)"""
    places, acts = _placing(theme, rating), words(act)
    stance_ = [x for x in words(says) if places(x)]
    mine, left = _merged((*acts, *stance_), tuple(tags))
    both, text = _mild([*(x for x in mine if x not in acts), *left] or tags, rating), added(text, [x for x in words(says) if x not in stance_])
    gone = [x for x in acts if x not in mine]
    text = ", ".join(x for x in words(text) if x not in gone)
    return with_pose(text, both, theme, rating, posed, [x for x in acts if x in mine]), both


def agrees(says, tags):
    """Can all of this be done in a pose with these tags?"""
    said_ = [x for x in words(says) if alike(x) or WHOLE.match(bare(x))]
    return len(_merged(tuple(said_), tuple(tags))[0]) == len(said_)


class _Not:
    """For wall.drop: what a shared prompt says about the pose, when the prompt of the picture says it already"""
    def __init__(self, prompt):
        self.places = _placing()
        self.said = [bare(x) for x in words(prompt)]
        self.has = {self.places(x) for x in self.said} - {None}

    def match(self, x):
        x = re.sub(r":[\d.]+$", "", x)
        return self.places(x) in self.has and x.lower() not in {y.lower() for y in self.said}


def give_way(common, prompt):
    """The shared prompt without a pose, arms or view that differ from those of the picture."""
    import wall
    return wall.drop(common, _Not(prompt))


def has_face(text, theme="", rating=""):
    """Does the text have an expression?"""
    known = {rules.same(x) for g in POSES if g[0] == "faces" for x in g[-1].split("|")}
    if rating in rules.ratings(theme):
        known |= {rules.same(x) for m in (False, True) for x in rules.groups(theme, rating, m)["faces"]["terms"]}
    return any(not rules.VIEW.match(x) and (rules.same(x) in known or invent.FACE.match(x)) for x in map(bare, words(text)))


HOLDS = re.compile(r"^(?:holding|carrying|adjusting|studying|looking (?:through|at (?!viewer|another|camera))|using|playing|clenched hands|cupping|examining|inspecting|polishing|pouring|stirring|typing|reading|writing|taking (?:notes|picture)|blowing kiss|hands? (?:on|in|near|up)|own hands?|arms? (?:up|crossed|behind|support))\b", re.I)
POSTURE = re.compile(r"\b(?:stance|pose)$|^mid-step$", re.I)
GAZE = re.compile(r"^(?:looking (?:at (?:viewer|another|camera)|back|away|up|down|to the side|afar|around)|smiling at viewer|facing (?:viewer|away)|(?:looking )?over (?:own )?shoulder|eye contact)$", re.I)
SMILES = re.compile(r"\b(?:smil(?:e|ing)|grin|smirk|wink(?:ing)?|laughing|expressionless|serious|frown|pout)\b|^one eye closed$", re.I)


def says_what(x, moods=frozenset()):
    """{kind: what a tag says about it}: how the body is, what the hands do, where they look, the mood"""
    b = bare(x)
    if wear.is_wear(b):
        return {}
    a, out = alike(x), {}
    if a and a[0] == "body" and not _BUSY.match(b):  # somebody who reads still sits or stands
        out["body"] = a[1]
    elif POSTURE.search(b):
        out["body"] = "stand"
    if HOLDS.match(b) or a and a[0] == "arms":
        out["hands"] = b.lower()
    if GAZE.match(b):
        out["gaze"] = b.lower()
    elif a and a[0] == "view":
        out["from"] = a[1]
    if SMILES.search(b) or not GAZE.match(b) and rules.same(b) in moods:
        out["mood"] = b.lower()
    return out


HAT = re.compile(r"\b(?:hat|cap|fedora|helmet|crown|tiara|beret|headband)$", re.I)


def piece(x):
    """Which part of an outfit this is: full, outer, top, bottom, feet, under, head, or \"\""""
    b = bare(x)
    if re.search(r"\barmor$", b, re.I):
        return "full"
    return "outer" if rules.OPEN.search(b) else "head" if HAT.search(b) else invent._slot(b).replace("neck", "")


def settled(text, common, theme, rating, keep=()):
    """(prompt, common) that fit together, as if one person had written them: one way to stand, one thing for the hands, one look, one mood and one outfit. What comes first in the
    prompt stays, and that is what they do. keep: what the person chose stays in any case, and then the rest makes way for it. A picture of two people can have two of everything."""
    if rating in mix.PAIR or rating not in rules.ratings(theme):
        return text, common
    got, keep = [rules.groups(theme, rating, m) for m in (False, True)], {rules.same(bare(x)) for x in keep}
    moods, roles = ({rules.same(x) for g in got for x in g[k]["terms"]} for k in ("faces", "roles"))
    rows, always, mild = words(text), words(common.replace(store.MARK, "")), rating in ("sfw", "nsfw")
    mine = lambda x: rules.same(bare(x)) in keep
    # ---- how they stand and look
    seen, out = {}, set()
    for x in sorted(rows, key=lambda x: (not mine(x), bool(POSTURE.search(bare(x))))):  # what the person chose goes first, and a word such as casual stance last
        what = says_what(x, moods)
        if not mine(x) and any(k in seen and (k != "body" or seen[k] != v) for k, v in what.items()):
            out.add(x)
            continue
        seen = {**what, **seen}
    # ---- who they are: the theme says it already
    if any(rules.same(bare(x)) in roles for x in always):
        out |= {x for x in rows if rules.same(bare(x)) in roles and not mine(x)}
    # ---- what they wear: the clothes the theme always has go first in PG and PG13. Above that those of the rating do
    fixed, worn = {p for x in always if (p := piece(x))}, {p for x in rows if (p := piece(x))}
    chosen = {p for x in rows if mine(x) and (p := piece(x))}
    over = lambda parts: parts | ({"full", "outer", "top", "bottom"} if "full" in parts else {"full"} if parts & {"top", "bottom"} else set())
    if mild and not chosen:
        out |= {x for x in rows if piece(x) in over(fixed) - {"under", ""}}
    elif gone := over(chosen or worn) - {"under", ""}:
        a, mark, b = common.partition(store.MARK)
        less = lambda part: ", ".join(x for x in words(part) if piece(x) not in gone)
        common = ", ".join(x for x in (less(a), mark, less(b)) if x)
    left = [x for x in rows if x not in out]
    if mild and not store.man(text):
        left = covered(left, words(common), theme, rating)
    return ", ".join(left), common


def covered(rows, always, theme, rating):
    """In PG and PG13 a woman with a skirt or trousers wears something above it as well"""
    parts = [piece(x) for x in [*rows, *always]]
    if "bottom" not in parts or {"full", "top"} & set(parts):
        return rows
    g = rules.groups(theme, rating)
    known = [rules.same(x) for k in ("tops", "outfits") for x in g[k]["terms"] if piece(x) not in ("bottom", "feet", "head", "outer") and not re.search(r"harness|topless|bare|casual|sleek|cape|cloak|apron|sleeves|accents|pads|collar|scarf|jewel", x, re.I)]
    if any(rules.same(bare(x)).endswith(y) for x in rows for y in known):  # a jersey or a crop top
        return rows
    tops = [x for x in g["tops"]["terms"] if piece(x) == "top"] or ["shirt"]
    at = next((i for i, x in enumerate(rows) if piece(x) == "bottom"), len(rows))
    return [*rows[:at], random.choice(tops), *rows[at:]]


def with_face(text, theme, rating, man, also=""):
    """The prompt with an expression: every picture has one. It comes from the theme, or from the general list when the theme has none.
    also: what else goes with it, such as the prompt that all pictures share"""
    if has_face(f"{text}, {also}", theme, rating):
        return text
    got = []
    if rating in rules.ratings(theme):
        d = rules.Draw(theme, rating, random.random(), bool(man), rules.spent())
        d.have += [rules.same(bare(x)) for x in words(text)]
        got = [d.heavy(x) for x in d.face()]
    if not got:
        no = rules.never()
        rows = next(g[-1] for g in POSES if g[0] == "faces").split("|")
        got = [rules.loud(rules.turn([x for x in rows if rules.same(x) not in no] or rows, lambda x: f"face {x}"))]
    return ", ".join([*words(text), *got])


def placed(text, theme="", rating=""):
    """Does the text say how the body is placed, or where we look from?"""
    return with_pose(text, ["looking at viewer", "from side"], theme, rating) != ", ".join([*words(text), "looking at viewer", "from side"])


def without(text, x):
    """The prompt without this tag."""
    return ", ".join(y for y in words(text) if rules.same(bare(y)) != rules.same(bare(x))) if x else text


def only_bodily(text):
    """The tags that may be intimate details: they describe a part of the body."""
    return list(dict.fromkeys(x for x in words(text) if bodily(x) and not store.YOUNG.search(x)))


def born(man):
    """The intimate detail of a new character, at random. It is saved with the character and goes into R and 18+."""
    return draw("intimate", "", "+", man)[0] if any(r in store.ratings() for r in INTIMATE) else ""


@lru_cache(maxsize=1)
def _sorted():
    return {t: sort(t) for t, _, _ in store._tags() if not store.YOUNG.search(t)}


def find(part, q, limit=40):
    """Booru tags that fit one box, the most used first."""
    of, out = _sorted(), []
    for x in store.tags(q, 10 ** 6):
        if part == "figure" and not store.YOUNG.search(store.booru(x["tag"])) or x["tag"] in of and allowed(part, x["tag"]):
            out.append(x)
            if len(out) == limit:
                break
    return out


# ---------------------------------------------------------------- how a saved character looks does not change any more
def locked(name):
    """Is there a saved picture of this character, in any library?"""
    return bool(str(name or "").strip()) and store.pictured(name)


def check_look(look):
    """A new character needs at least hair and eyes."""
    have = [bare(x) for x in words(look)]
    if not any(HAIR.search(x) for x in have) or not any(EYES.search(x) and mix.LOOK.match(x) for x in have):
        raise store.Problem("Choose at least a hair colour and an eye colour, or press Random look.")


def look(text):
    """The look in a prompt, with the words that say who it is."""
    return ", ".join(x for x in words(text) if bare(x).lower() in WHO or sort(x) == "look")


def _group(x):
    x = bare(x).lower()
    return next((g[0] for g in LOOKS if any(x in t.split("|") for t in g[3:])), "hair" if HAIR.search(x) else "eyes" if EYES.search(x) else x)


ONE = {g[0] for g in LOOKS if g[2]}  # groups that take a single tag, such as hair colour


def skin(text):
    """The skin tone in a prompt, or ''."""
    return next((bare(x).lower() for x in words(text) if _group(x) == "skin"), "")


def toned(look, before="", tone=""):
    """The look of a new character always has a skin tone: the one they had before, this one, or one at random."""
    had = next((x for x in words(before) if _group(x) == "skin"), "")
    return mix.toned(look, had or tone or random.choice(names.SKINS[:4]))


def in_tone(look, tone):
    """The look with this skin tone in place of the one it has."""
    return ", ".join(tone if _group(x) == "skin" and bare(x).lower() in names.SKINS else x for x in words(look))


def hairdo(theme, man, look):
    """This random look with the hair as they wear it in the theme, when the theme says something about that. The colour stays."""
    r = next(iter(rules.ratings(theme)), None)  # always the mildest one, so that the hair does not depend on the rating
    d = r and rules.Draw(theme, r, random.random(), bool(man), rules.spent())
    if not d or not d.g["hair"]["on"] or not (got := d.hair()):
        return look
    d.varies = False  # how somebody looks is saved with them and is the same in every picture
    rules.use(got.values())
    new = [d.heavy(x) if (y := rules.AS_KNOWN.get(x.lower(), x)) == x else rules.weigh(y, d.force.get(rules.same(x), 1)) for k in ("length", "style", "fringe") if (x := got.get(k))]
    left = [x for x in words(look) if rules.hair_part(x) not in got]
    at = next((i + 1 for i, x in enumerate(left) if _group(x) == "hair"), len(left))
    return ", ".join([*left[:at], *new, *left[at:]])


def new_look(theme, man):
    """A look at random with the hair of the theme. Every colour, build and so on has its turn before one comes back"""
    text = store.LOOK_MAN if man else store.LOOK
    return hairdo(theme, man, re.sub(r"\{([^{}]*\|[^{}]*)\}( \w+)?", lambda m: rules.turn(m[1].split("|"), lambda x: f"look {x}{m[2] or ''}") + (m[2] or ""), text))


def complete(chosen, man, theme=""):
    """One of several new characters: what was chosen for all of them, and the rest at random. theme: whose hair styles are used"""
    _group = lambda x: rules.hair_part(x) or globals()["_group"](x)
    mine, rest = [x for x in words(chosen) if bare(x).lower() not in WHO], words(new_look(theme, man))
    if any(_group(x) == "length" and not re.match(r"(?:very )?short", bare(x), re.I) for x in mine):  # no pixie cut for the long hair that was chosen
        rest = [x for x in rest if not rules.CROPPED.search(bare(x))]
    last = {_group(x): x for x in mine if _group(x) in ONE}  # two hair colours for all of them: the last one counts
    mine = [x for x in mine if _group(x) not in ONE or last[_group(x)] is x]
    have = {_group(x) for x in mine}
    return toned(", ".join([*(x for x in rest if bare(x).lower() in WHO), *mine, *(x for x in rest if bare(x).lower() not in WHO and _group(x) not in have)]))


def spread(chosen, names, man, r=random, at=None):
    """Several new characters, with the chosen tags shared out among them. Tags of one group take turns,
    such as red, blonde and black hair; each character gets one tag of every group that was chosen.
    A group with a single tag goes to everybody. Everything else is random. at: {name: theme}"""
    by = {}
    for x in words(chosen):
        if bare(x).lower() not in WHO:
            by.setdefault(_group(x), []).append(x)
    deal = {}
    for g, tags in by.items():
        order = []
        while len(order) < len(names):  # each tag once before any comes back, in a random order
            s = tags[:]
            r.shuffle(s)
            order += s
        deal[g] = order
    return {n: complete(", ".join(deal[g][i] for g in deal), man, (at or {}).get(n, "")) for i, n in enumerate(names)}


SHARED = (("hair", 3), ("eyes", 3), ("build", 2))  # how many tags of each group are shared out


def together(share, man, now=""):
    """Random tags for the look of several new characters. same: three things they have in common.
    spread: a few hair colours, eye colours and builds, to share out. Something else than now, if there is."""
    old, many, got = {bare(x).lower() for x in words(now)}, share == "spread", {}
    for i in range(400):
        if many and all(len(got.get(g, [])) >= n for g, n in SHARED):
            break
        look_ = [x for x in words(store.choose(store.LOOK_MAN if man else store.LOOK)) if bare(x).lower() not in WHO and x != "mature female" and _group(x) != "skin"]  # every woman gets that one, and the skin tone follows from where each of them lives
        if not many:
            got = random.sample(list({_group(x): x for x in look_}.values()), 3)
            if i > 20 or not old & {x.lower() for x in got}:
                return got
            continue
        for x in look_:
            row, most = got.setdefault(_group(x), []), dict(SHARED).get(_group(x), 0)
            if len(row) < most and x not in row and (i > 300 or x.lower() not in old):
                row.append(x)
    return [x for g, _ in SHARED for x in got.get(g, [])]


def _look_set(j):
    return {bare(x).lower() if not mix.WEIGHT.search(x) else x.strip().lower() for x in words(j.get("look") or look(j.get("prompt") or "")) if bare(x).lower() not in WHO}


def rivals(j, jobs):
    """Pictures of a new character that are not saved and have another look than j. Once j is finished
    and saved, that look is fixed, so they could never be saved. A character with saved pictures has none:
    the server already holds every picture of them to that look."""
    if j.get("kind") or j.get("whole") or j.get("old") or not j.get("title") or locked(j["title"]):
        return []
    mine, name = _look_set(j), j["title"].strip().lower()
    return [x["id"] for x in jobs if x is not j and not x.get("kind") and not x.get("whole") and not x.get("old")
            and (x.get("title") or "").strip().lower() == name and _look_set(x) != mine]


def hold(prompt, look):
    """The prompt with exactly this look: tags that would change it are taken out."""
    c, keep = cut(prompt), [x for x in words(look)]
    more = [x for x in c["look"] if bare(x).lower() not in {bare(y).lower() for y in keep} and any(k.search(bare(x)) for k in mix.TRAITS.values()) and not any(k.search(bare(x)) and k.search(bare(y)) for k in mix.TRAITS.values() for y in keep)]
    rest = [x for x in words(prompt) if bare(x).lower() not in WHO and sort(x) != "look"]
    return mix.join(", ".join(keep + more), ", ".join(rest))
