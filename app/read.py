"""Reads booru tags from a picture, for the reference in Create and Scene. The model is an optional download; a picture this app made has its own words."""
import csv
import os
import re
import threading

import numpy as np
from PIL import Image

import invent
import mix
import pick
import rules
import store
import wall
import wear

FILES = [os.path.join(store.ENGINE, "models", "tagger", x) for x in ("wd-swinv2-tagger-v3.onnx", "wd-swinv2-tagger-v3.csv")]
SURE = .35  # how sure the reader has to be; for the rest, which is often about the drawing and not the character, a little more
MANY = {"actions": (.35, 3), "special": (.55, 8), "intimate": (.55, 8), "pose": (.35, 8), "clothes": (.35, 16), "look": (.35, 16)}
# about the file or the drawing as a whole, not about the character
JUNK = re.compile(r"^(?:solo(?: focus)?|[1-6]\+?(?:girls?|boys?|others?)|female focus|breasts|(?:upper|lower|full) body|cowboy shot|portrait|close-up|feet out of frame|head out of frame|cropped.*|out of frame|"
                  r".*\b(?:text|signature|watermark|username|logo|artist name|character name|copyright name|web address|commentary|border|virtual youtuber|page number)|dated|sticker|outline|white outline|outside border|"
                  r"official .*|alternate .*|adapted .*|original|highres|absurdres|cosplay|reference sheet|multiple views|variations|speech bubble|no humans|male focus|closed mouth|bare legs|thighs|jewelry|"
                  r"(?:\w+ )?(?:footwear|headwear)|(?:open|striped|plaid|torn) clothes)$", re.I)
CHILD = re.compile(r"^(?:child|loli|shota|toddler|baby|aged down|female child|male child|kindergarten uniform)$", re.I)
SIZES = re.compile(r"^(?:flat chest|(?:small|medium|large|huge|gigantic) breasts)$", re.I)
_lock, _model, _names = threading.Lock(), None, None


def here():
    return all(os.path.isfile(f) for f in FILES)


def _load():
    global _model
    if _model is None:
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = max(2, min(8, (os.cpu_count() or 4) // 2))  # the processor is enough, and the graphics card may be drawing
        with open(FILES[1], encoding="utf8", newline="") as f:
            names = [(r["name"], int(r["category"])) for r in csv.DictReader(f)]
        _model = ort.InferenceSession(FILES[0], o, providers=["CPUExecutionProvider"]), names
    return _model


def names():
    """Every tag the reader knows. Without the reader: none."""
    global _names
    if _names is None:
        if not here():
            return frozenset()
        with open(FILES[1], encoding="utf8", newline="") as f:
            _names = frozenset(r["name"].replace("_", " ") for r in csv.DictReader(f) if r["category"] == "0")
    return _names


def scores(im, least=SURE):
    """{tag: how sure}, only general tags: no names of characters."""
    im = im.convert("RGBA")
    side = max(im.size)
    page = Image.new("RGBA", (side, side), "white")
    page.alpha_composite(im, ((side - im.width) // 2, (side - im.height) // 2))
    with _lock:
        model, names = _load()
        way = model.get_inputs()[0]
        n = way.shape[1]
        a = np.asarray(page.convert("RGB").resize((n, n), Image.BICUBIC), np.float32)[..., ::-1][None]
        got = model.run(None, {way.name: np.ascontiguousarray(a)})[0][0]
    return {n.replace("_", " "): float(s) for (n, kind), s in zip(names, got) if kind == 0 and s >= least and re.search(r"[a-z]{2}", n)}


# what a pose is called: how the body, the arms and the head are placed, and where we look from. Not the expression, and not what is worn or held
POSE = frozenset("""standing|standing on one leg|leaning forward|leaning back|leaning to the side|contrapposto|walking|running|jumping|sitting|crossed legs|indian style|seiza|wariza|yokozuwari|kneeling|on one knee|squatting|lying|on back|on side|on stomach|
stretching|fighting stance|knees up|knee up|leg up|hugging own legs|reclining|head tilt|head rest|arm support|hand on own hip|hands on own hips|crossed arms|arms up|arm up|hands up|hand up|arms behind back|arm behind back|arms behind head|arm behind head|arms at sides|arm at side|
outstretched arms|outstretched arm|spread arms|reaching|hand on own chin|hand on own cheek|hand on own face|hand on own chest|hand in own hair|hand in pocket|hands in pockets|own hands together|own hands clasped|finger to mouth|waving|salute|thumbs up|pointing|pointing at viewer|
looking at viewer|looking back|looking to the side|looking up|looking down|looking ahead|facing away|from side|from behind|from above|from below|profile""".replace("\n", "").split("|"))
# done with only the body. In Create these are actions, but a pose keeps them
GESTURES = frozenset("""crawling|dancing|bowing|kicking|punching|flexing|shrugging|clapping|beckoning|shushing|waving arms|blowing kiss|cupping hands|covering face|covering own mouth|covering own eyes|covering own ears|covering one eye|shading eyes|stroking own chin|scratching head|scratching cheek|
playing with own hair|pointing up|pointing at self|pointing forward|reaching towards viewer|facing to the side|facing up|facing down|facing viewer|turning head|flying kick""".replace("\n", "").split("|"))


# more that says how the body is placed, in the words of the reader: "bent over", "arm around waist", "v arms", "head on hand"
PLACED = re.compile(r"^(?:all fours|bent over|hunched over|arched back|upside-down|midair|splits?|back-to-back|[vwm] (?:arms|legs)|(?:wide )?spread legs|legs? (?:up|lift|lock|wrap|hold|grab)|(?:arm|head|heel|foot)s? (?:up|down|back|lift|rest|held back|wrap|grab|hug)|"
                    r"(?:clenched|open|heart|locked) (?:hands?|arms)|head on (?:hand|pillow|chest|own .*)|arms? (?:around|across|on|over|above|under|between) .*|between (?:legs|thighs|fingers)|(?:\w+ )+position|[\w-]+ pose)$", re.I)
# sorted with the poses and the actions by how they are written, but it is a thing, an effect or a body part
THING = re.compile(r"^(?:feet|stool|v|holding|handsfree|handcuffs|handheld .*|hand (?:puppet|net|mirror|fan|bell|towel|wraps?|soap|cream).*|crossed bandaids|spreader bar|knees|gaping|melting|drawstring|rigging|drooling|bleeding|burning|fading|dithering|dissolving|evening|(?:early )?morning.*|snowing|rising sun.*|icing|pudding|dumpling|duckling|splashing|sidelighting|multitasking|imagining|misunderstanding|cheating .*|crossdressing|"
                   r"bulging eyes|from outside|crosshatching|hatching .*|plunging neckline|vanishing point|casing ejection|giving up the ghost|wrestling outfit|riding crop|smoking (?:pipe|gun)|warning sign|steering wheel|steaming body|dowsing rod|throwing knife|flying (?:fish|paper|button|teardrops)|incoming (?:gift|food)|"
                   r"(?:trading|sliding|folding|cooking|mixing|cutting|rolling|wading|gaming|milking|vending|magnifying|weighing|gatling) (?:cards?|doors?|fan|chair|pot|bowl|board|suitcase|pool|machine|glass|scale|gun)|drawing tablet|parasol|stripper pole|legs|"
                   r"(?:glowing|floating|falling|flaming|shooting|unmoving|vignetting|foreshortening|streaming|flying sweatdrops|lightning|washing machine|frying|playing (?:card|cards)|fitting room|sewing|watering can|drinking (?:glass|straw)|winding key|vaulting|wedding|swing$|earrings?|"
                   r"recording$|breathing fire|lighting|building|railing|ceiling|painting \(|drawing \(|string|spring|king|ring|wing|matching|missing|clothing|covering own eyes print|gleaming|sparkling|dripping|sleeping bag|swimming goggles|parking|crossing|living|dining|changing|training|racing|fishing (?:rod|line)|knitting needle|"
                   r"boxing (?:gloves|ring)|climbing (?:gear|harness)|hanging (?:light|plant|scroll).*|serving (?:cart|dome)|shopping (?:bag|cart|basket)|diving (?:mask|suit|helmet|regulator).*).*|.* print)$", re.I)
# written like a pose, but it says what is held, touched or looked at, or what somebody sits on. The next picture has other things in it
BESIDE = re.compile(r"^(?:holding|adjusting|carrying|wielding)\b|^hand(?:gun|kerchief|print|shake)|^hand (?:focus|grip|grab)$|^the pose$|^spread (?!legs|arms|fingers|toes)|^looking (?:over|outside)|^looking at (?!viewer|hand)|"
                    r"\b(?:hilt|headwear|eyewear|headphones|sleeves|clothes|shirt|phone|object|mirror|liquid|water|desk|table|glass|stairs|bench|rock|tree|chair|pillow)$|^(?:sitting on (?:face|shoulder)|head on chest|back-to-back)$", re.I)
ON = re.compile(r"^(sitting|standing|lying|kneeling|squatting|leaning|walking) (?:on|in|at|against|by) (?!one |own |side|back|stomach|ground|floor|wall|all )", re.I)  # "sitting on chair" is sitting
OTHERS = re.compile(r"another|on (?:lap|person)\b|\bduo$", re.I)  # needs a second person, and every picture has one character
SPICY = re.compile(r"\b(?:nude|naked|topless|bottomless|nipples?|breasts?|pussy|penis|testicles|anus|ass|crotch|privates|sex\w*|cum|ejaculat\w*|orgasm|masturbat\w*|handjob|paizuri|fingering|groping|humping|moaning|cowgirl|mating|straddling|licking|peeing|spanking|armpits?|"
                   r"spread legs|undress\w*|underwear|panties|bra|lingerie|condom)\b", re.I)  # never in PG and PG13, whatever a pose says
MOST = 12  # as many as a pose keeps


def _poses():
    """What the person's own lists call a pose, in any theme and rating."""
    out = set()
    for kind, names in (("theme", store.themes()), ("rating", store.ratings())):
        for name in names:
            for man in (False, True):
                for k, g in rules.rules(kind, name, man).items():
                    if k in ("poses", "arms", "views"):
                        out |= {rules.same(x) for x in g["terms"]}
    return out


def of_pose(x, own=()):
    """Does this tag say how the body, the arms, the legs or the head are placed, or where we look from? Not what is held or done, not the expression,
    and not what is worn. own: see _poses"""
    if store.YOUNG.search(x) or invent.FACE.match(x):
        return False
    if x.lower() in POSE or x.lower() in GESTURES:
        return True
    if JUNK.match(x) or THING.match(x) or BESIDE.search(x) or OTHERS.search(x) or wall.BACKDROP.match(x) or wall.COMPANY.match(x):
        return False
    return rules.same(x) in own or bool(PLACED.match(x)) or pick.sort(x) == "pose"


def only_pose(tags, own=None):
    """What is left of these tags for a pose, and what is not: ([], [])."""
    own, keep, left = _poses() if own is None else own, [], []
    for x in tags:
        m = ON.match(x)
        y = m[1] if m else x
        (keep if of_pose(y, own) else left).append(y)
    keep = list(dict.fromkeys(keep))
    return [x for x in keep if not any(y != x and y.startswith(x + " ") for y in keep)], left  # "standing on one leg" says more than "standing"


def pose_tags(im=None, prompt="", left=None):
    """The tags for the pose in a picture, the surest first. Without the reader: from the prompt, if it is known. left: gets the tags that are not of a pose"""
    if im is None or not here():
        keep, rest = only_pose([mix.bare(y) for y in pick.words(prompt)])
    else:
        got = scores(im)
        if any(CHILD.match(x) for x in got):
            raise store.Problem("This picture seems to show a child. The app only makes adults, so choose another picture.")
        keep, rest = only_pose(sorted(got, key=lambda x: -got[x]))
        if not {"nsfw+", "nsfw++"} & set(store.ratings()):
            rest += [x for x in keep if SPICY.search(x)]
            keep = [x for x in keep if not SPICY.search(x)]
        keep = [re.sub(r"(?<!\\)([()])", r"\\\1", x) for x in keep]
    if left is not None:
        left += [x for x in rest if pick.sort(x) in ("pose", "actions") or OTHERS.search(x)]
    return keep[:MOST]


def _too_much(rating):
    """What only a higher rating shows."""
    order = [x for x in store.RATINGS if x in store.ratings()]
    if rating not in order:
        return set()
    def shows(names):
        return {rules.same(x) for r in names for man in (False, True) for x in rules.rules("rating", r, man).get("details", {"terms": {}})["terms"]}
    at = order.index(rating)
    return shows(order[at + 1:]) - shows(order[:at + 1])


def sorted_out(got, rating=""):
    """The tags in the pieces of a prompt, the surest first. got: {tag: how sure}"""
    if any(CHILD.match(x) for x in got):
        raise store.Problem("This picture seems to show a child. The app only makes adults, so choose another picture.")
    high = _too_much(rating)
    keep = [x for x in sorted(got, key=lambda x: -got[x]) if not (JUNK.match(x) or wall.BACKDROP.match(x) or wall.COMPANY.match(x) or store.YOUNG.search(x) or rules.same(x) in high or rating == "sfw" and wear.BARE.match(x))]
    keep = [x for x in keep if not any(y != x and (y.endswith(" " + x) or y.startswith(x + " ")) for y in keep)]  # "red dress" says more than "dress", "denim shorts" more than "denim"
    single = [set(t.split("|")) for _, _, one, *both in pick.LOOKS if one for t in both if t]
    out, sizes = {k: [] for k in pick.PARTS}, 0
    for x in keep:
        part = pick.sort(x)
        least, most = MANY[part]
        if got[x] < least or len(out[part]) >= most:
            continue
        if part == "look":
            if SIZES.match(x):
                sizes += 1
                if sizes > 1 or x.lower() == "flat chest":
                    continue
            if any(x in s and s & set(out["look"]) for s in single):  # one hair colour, one eye colour
                continue
        out[part].append(re.sub(r"(?<!\\)([()])", r"\\\1", x))
    return out


def tags(path, rel="", rating=""):
    """{look, clothes, pose, actions, special, man} of a picture. rel: a picture of the library, whose words are known."""
    if rel:
        p = store.prompt_of(rel)
        if p["prompt"] and p["source"] == "picture":
            got = pick.cut(p["prompt"], name=os.path.basename(rel).split("_")[0])
            high = _too_much(rating)
            return {**{k: [x for x in v if rules.same(mix.bare(x)) not in high and not (rating == "sfw" and wear.BARE.match(mix.bare(x)))] for k, v in got.items()}, "man": store.man(p["prompt"])}
    if not here():
        return None
    with Image.open(path) as im:
        got = scores(im)
    him = ("1boy" in got or "male focus" in got) and "1girl" not in got
    return {**sorted_out(got, rating), "man": him}
