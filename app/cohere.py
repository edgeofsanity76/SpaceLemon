"""The last stop of every prompt before it is drawn: only tags that can be true in one picture stay together.

Every tag that is known here says something about a few things, such as the body, the gaze or the mouth: which values are possible with it. 'crossed legs' allows
sitting and lying. Two tags go together when, for each thing, there is a value that both allow. The prompt is built up one tag at a time, the most important
first; a tag that leaves nothing possible stays out. So whatever comes out has no two tags that contradict each other, whatever went in.

What the person chose goes first and always stays. When two of their own tags contradict each other, both stay, and odd() tells the window about it."""
import random
import re
from functools import lru_cache

import invent
import mix
import rules
import store
import wear

bare = mix.bare


def split(text):
    """The tags of a prompt. A group with one weight, (a, b:1.2), is one piece."""
    out, deep, now = [], 0, ""
    for i, c in enumerate(re.sub(r"[|\r\n]+", ",", str(text or ""))):
        if c in "()" and not now.endswith("\\"):
            deep = max(0, deep + (1 if c == "(" else -1))
        if c == "," and not deep:
            out.append(now)
            now = ""
        else:
            now += c
    return [x.strip() for x in [*out, now] if x.strip()]


# ---------------------------------------------------------------- what a tag says
STAND, WALK, RUN, JUMP, DANCE, SIT, KNEEL, SQUAT, LIE, FOURS, FLOAT, CLIMB = "stand walk run jump dance sit kneel squat lie fours float climb".split()
UP = f"{STAND} {WALK} {RUN} {JUMP} {DANCE}"
LEFT = f"{UP} {SIT} {KNEEL} {SQUAT} {FLOAT} {CLIMB} {FOURS}"  # everything but lying

# (words, {thing: the values that are possible with it}). For each thing the first row that matches counts
SAYS = [(re.compile(rf"^(?:{w})", re.I), {k: frozenset(v.split()) for k, v in what.items()}) for w, what in (
    # ---- the body
    (r"mid-step|walking|dynamic walking|turning$|strolling|marching", {"body": f"{WALK}"}),
    (r"running|racing\b(?! suit)|sprinting", {"body": RUN}),
    (r"jumping|leaping|hopping", {"body": JUMP}),
    (r"kicking|lunging", {"body": f"{STAND} {JUMP} {RUN}"}),
    (r"(?:pole |tap |belly |veil )?(?:dancing|dance)$|dynamic dance pose|pole pose|waltzing|arabesque|en pointe|ballet pose|spinning|twirling|hip movement", {"body": f"{DANCE} {STAND}"}),
    (r"sleeping|asleep|napping", {"body": f"{LIE} {SIT}", "eyes": "closed", "gaze": "none", "mood": "calm neutral", "mouth": "closed parted"}),
    (r"(?:lying|laying|reclining|lounging|sprawled) (?:on|in|across|over|against|down)\b.*\bback$|on (?:her |his |own )?back$|supine", {"body": LIE, "side": "back"}),
    (r"lying on (?:her |his |own )?stomach|on (?:her |his |own )?(?:stomach|belly)$|prone|face down", {"body": LIE, "side": "stomach"}),
    (r"lying on (?:her |his |own )?side$|on (?:her |his |own )?side$|fetal position", {"body": LIE, "side": "side"}),
    (r"lying|laying|reclining|sprawled|supine|planking|plank$", {"body": LIE}),
    (r"sunbathing|lounging|resting", {"body": f"{LIE} {SIT}"}),
    (r"relaxing", {"body": f"{LIE} {SIT} {STAND}"}),
    (r"sitting|seated|elegant sitting|wariza|yokozuwari|indian style|cross-legged|lotus position|hugging own legs|knees to chest|meditating|tea ceremony|on (?:chair|stool|throne)$", {"body": SIT}),
    (r"seiza", {"body": f"{SIT} {KNEEL}"}),
    (r"crossed legs|legs crossed|knees up|knees together", {"body": f"{SIT} {LIE}"}),
    (r"kneeling|on (?:one knee|own knees|knees)", {"body": KNEEL}),
    (r"crouching", {"body": f"{SQUAT} {KNEEL}"}),
    (r"squatting", {"body": SQUAT}),
    (r"(?:on )?all fours|crawling|downward dog|top-down bottom-up|bent over|jack-o' challenge", {"body": f"{FOURS}"}),
    (r"standing|casual standing|confident contrapposto|contrapposto|(?:[\w-]+ )*stance$|tree pose|warrior pose|bowing|curtse?ying|one leg (?:up|raised)|standing guard|leaning (?:on|against|toward)\b|leaning$|casual lean$|leaning to the side|saluting|salute$", {"body": STAND}),
    (r"legs apart|feet apart", {"body": f"{STAND} {SIT} {LIE}"}),
    (r"leg up|knee up|leg lift", {"body": f"{STAND} {DANCE} {SIT} {LIE} {JUMP}"}),
    (r"leaning forward", {"body": f"{STAND} {SIT} {KNEEL} {SQUAT}"}),
    (r"leaning back|arching back|arched back", {"body": f"{STAND} {SIT} {KNEEL} {LIE} {DANCE}"}),
    (r"riding\b|driving|steering|revving|rowing|checking console", {"body": SIT}),
    (r"skating|surfing|skiing|snowboarding|skateboarding", {"body": f"{STAND} {JUMP} {SQUAT}"}),
    (r"swimming|floating$|floating in\b.*|diving(?! \w)|underwater pose|flying|gliding|hovering|midair", {"body": f"{FLOAT} {JUMP}"}),
    (r"climbing|swinging on", {"body": CLIMB}),
    (r"cooking|serving|taking order|performing|striking anvil|forging|crowd surfing|stage performance|cheer(?:ing|leading)|celebrating|shooting pose|fighting(?! stance)|battle ready|stealth pose|dynamic pose|energetic pose|red carpet pose|posing by|"
     r"throwing|juggling|raising weapon|dual wielding|rocking out|splashing|patrolling|exploring|looking around", {"body": f"{UP} {FLOAT}"}),
    (r"reading|writing|painting|drawing design|examining\b|inspecting\b|checking\b|arranging|shelving|wiping|pouring|mixing|polishing|fixing", {"body": f"{STAND} {SIT} {KNEEL} {SQUAT} {LIE}"}),
    (r"hands? in (?:own )?pockets?", {"body": f"{STAND} {WALK} {SIT}"}),
    (r"playing (?:piano|drums|shamisen)|typing|studying|pottery|knitting|gazing into", {"body": f"{SIT} {STAND} {KNEEL}"}),
    (r"(?:drawing bow|aiming|nocking arrow|readying shot)", {"body": f"{STAND} {WALK} {KNEEL} {SQUAT} {JUMP}"}),
    (r"twisted torso|stretching|hip thrust", {"body": f"{STAND} {SIT} {KNEEL} {DANCE} {LIE}"}),
    (r"crossed legs|legs crossed|indian style|cross-legged|lotus position", {"legs": "crossed"}), (r"seiza|wariza|yokozuwari|kneeling", {"legs": "folded"}), (r"on one knee", {"legs": "one"}),
    (r"knees up|hugging own legs|knees to chest", {"legs": "up"}), (r"legs apart|feet apart|spread legs", {"legs": "apart up"}), (r"one leg (?:up|raised)|leg up|leg lift|knee up|arabesque", {"legs": "one apart"}),
    # ---- from where they are seen
    (r"from behind|back view|facing away|back turned", {"side_seen": "back"}),
    (r"from side|side view|profile$|side profile", {"side_seen": "side"}),
    (r"three-quarter view", {"side_seen": "side front"}),
    (r"facing viewer|straight-on|front view", {"side_seen": "front"}),
    (r"from above|high angle|bird's-eye view", {"height": "above"}),
    (r"from below|low angle|worm's-eye view", {"height": "below"}),
    # ---- how much of them is in the picture
    (r"full body|wide shot", {"frame": "all"}), (r"cowboy shot", {"frame": "most"}), (r"upper body", {"frame": "half"}), (r"portrait$|close-up|face focus|headshot", {"frame": "face half"}),
    # ---- where they look
    (r"looking at (?:viewer|camera)|smiling at viewer|eye contact|reaching towards viewer|pointing at viewer|winking at viewer", {"gaze": "viewer", "eyes": "open half one"}),
    (r"looking back|(?:looking )?over (?:own )?shoulder", {"gaze": "back", "eyes": "open half one", "side_seen": "back side"}),
    (r"looking up", {"gaze": "up", "eyes": "open half one"}),
    (r"looking down", {"gaze": "down", "eyes": "open half one closed"}),
    (r"looking (?:away|to the side|aside|afar|around|out\b.*|into\b.*|through\b.*|for\b.*|at\b.*|over\b.*)|gazing\b.*|watching\b.*|reading\b.*|observing|sightseeing|stargazing|studying|examining\b.*|inspecting\b.*|checking\b.*|writing\b.*|typing", {"gaze": "thing", "eyes": "open half"}),
    # ---- the eyes
    (r"closed eyes|eyes closed", {"eyes": "closed"}),
    (r"half-closed eyes|half-lidded|squinting|bedroom eyes|sleepy eyes|soft gaze", {"eyes": "half"}),
    (r"one eye closed|wink(?:ing)?$|blowing kiss", {"eyes": "one open"}),
    (r"wide-eyed|sparkling eyes|glowing eyes|intimidating stare", {"eyes": "open"}),
    (r"meditating", {"eyes": "closed half"}),
    # ---- the mouth
    (r"open mouth", {"mouth": "open"}),
    (r"closed mouth", {"mouth": "closed"}),
    (r"parted lips|biting (?:own )?lip", {"mouth": "parted"}),
    (r"tongue out|licking lips", {"mouth": "tongue"}),
    (r"pout(?:ing)?$|blowing kiss|whistling", {"mouth": "pout"}),
    (r"laughing|singing|shouting|yelling|cheering", {"mouth": "open"}),
    (r"(?:[\w-]+ )*grin$|showing fangs", {"mouth": "grin open"}),
    (r"(?:[\w-]+ )*(?:smile|smiling)(?: kindly| at viewer)?$|smirk$", {"mouth": "closed open grin"}),
    (r"serious\b.*|expressionless|frown(?:ing)?$|determined\b.*|focused\b.*|neutral$|concentrating", {"mouth": "closed parted"}),
    (r"surprised|shocked", {"mouth": "open parted"}),
    (r"drinking|sipping\b.*|eating\b.*|tasting|smoking|playing (?:flute|trumpet|harmonica)", {"mouth": "busy"}),
    # ---- the mood
    (r"(?:seductive|teasing|flirtatious|sultry|naughty) (?:smile|grin)|seductive$|flirtatious|bedroom eyes|sultry|teasing\b.*|sensual$", {"mood": "tease"}),
    (r"(?:mischievous|playful|cheeky) (?:smile|grin)|playful$|cheeky|mischievous", {"mood": "tease joy proud"}),
    (r"(?:confident) (?:smile|grin)|smirk$|smug", {"mood": "proud tease joy"}),
    (r"(?:gentle|soft|kind|warm|serene|relaxed|light|friendly) smile|smiling kindly", {"mood": "calm joy shy"}),
    (r"(?:[\w-]+ )*(?:smile|smiling)(?: at viewer)?$", {"mood": "calm joy shy proud tease"}),
    (r"grin$|laughing|happy|cheerful|excited|lively|energetic|joyful|full of life|playful energy|cheering|celebrating", {"mood": "joy proud tease"}),
    (r"calm$|peaceful\b.*|relaxed$|serene$|gentle(?: expression)?$|soft expression|caring$|soft gaze|friendly$", {"mood": "calm joy"}),
    (r"shy$|embarrassed|flustered|bashful", {"mood": "shy"}),
    (r"heavy blush", {"mood": "shy tease effort"}),
    (r"confident$|proud$|regal$|noble$", {"mood": "proud serious joy calm"}),
    (r"determined\b.*|serious\b.*|focused\b.*|fierce|intimidating\b.*|tough look|concentrating|intense$|competitive$", {"mood": "serious"}),
    (r"expressionless|neutral$", {"mood": "neutral"}),
    (r"sad$|crying|tearful|tears$|worried|scared|nervous|anxious|afraid", {"mood": "sad surprise"}),
    (r"angry|furious|frown(?:ing)?$|annoyed", {"mood": "angry serious"}),
    (r"surprised|shocked", {"mood": "surprise"}),
    (r"curious\b.*|thinking$|thoughtful", {"mood": "calm serious curious joy"}),
    (r"exertion|breathing$|panting", {"mood": "effort serious"}),
    (r"sleepy|tired", {"mood": "calm"}),
    (r"raised eyebrow", {"mood": "tease proud serious surprise curious"}),
    (r"pout(?:ing)?$", {"mood": "tease shy angry"}),
    # ---- the hair
    (r"(?:very )?short hair|pixie cut|buzz cut", {"length": "short"}), (r"medium hair", {"length": "medium"}), (r"(?:very )?long(?: wavy| straight| curly)? hair", {"length": "long"}),
    (r"bob cut", {"length": "short medium", "tied": "loose"}),
    (r"bald$", {"length": "none", "tied": "none", "curl": "none", "hair": "none"}),
    (r"(?:(?:high|low|side|short) )?ponytail|topknot", {"tied": "pony"}), (r"(?:low |short )?(?:twintails|twin tails|twin drills)|pigtails", {"tied": "twin"}),
    (r"(?:single |side |crown )?braid$|braided hair", {"tied": "braid"}), (r"twin braids", {"tied": "braids"}),
    (r"(?:messy |hair |double )?bun$|hair in bun", {"tied": "bun"}), (r"(?:[\w-]+ )*updo", {"tied": "bun up"}), (r"tied hair", {"tied": "pony twin braid braids bun up"}),
    (r"(?:flowing|loose|floating)(?: \w+)? hair|loose$|hair down", {"tied": "loose half"}), (r"half updo", {"tied": "half"}),
    (r"straight hair|sleek hair", {"curl": "straight"}), (r"(?:long )?wavy hair|styled waves", {"curl": "wavy"}), (r"curly hair|afro", {"curl": "curly"}), (r"dreadlocks", {"curl": "locks"}),
    (r"dark hair", {"hair": "black brown dark"}), (r"(?:multicolored|two-tone|gradient|streaked|colorful|dyed) hair", {"hair": "multi"}),
    # ---- the skin
    (r"pale skin|fair skin|white face makeup", {"skin": "light"}), (r"tan$|sun-kissed|tanned", {"skin": "tan"}), (r"(?:very )?dark skin", {"skin": "dark"}),
    (r"muscular\b.*|strong athletic build|defined abs", {"build": "strong"}), (r"plump|chubby", {"build": "soft"}), (r"skinny|petite", {"build": "slim"}),
    (r"flat chest", {"chest": "flat"}), *((rf"{w} breasts", {"chest": w}) for w in ("small", "medium", "large", "huge", "gigantic")),
    # ---- the time, the weather and the place
    (r"night$|(?:city|urban|starry|gothic|at) night|night (?:sky|out)|moonlight|midnight|full moon", {"time": "night"}), (r"starry sky", {"time": "night evening"}),
    (r"neon (?:lights?|signs?)|city lights|street lights|lanterns", {"time": "night evening"}),
    (r"evening\b(?! (?:dress|gown|wear|skirt|tones)).*|sunset|golden hour|dusk|orange sky", {"time": "evening"}),
    (r"sunrise|dawn|morning\b.*", {"time": "morning day"}),
    (r"daylight|sunny|blue sky|day$|noon", {"time": "day morning", "weather": "sun"}),
    (r"sunlight|dappled sunlight|soft sunlight|light rays|sunbeams?", {"time": "day morning evening", "weather": "sun snow"}),
    (r"(?:heavy )?rain(?:ing|y day)?$|wet street|puddles|storm", {"weather": "rain"}), (r"overcast|cloudy", {"weather": "rain snow cloud"}),
    (r"snow(?:ing|flakes?)?$|blizzard|standing in snow", {"weather": "snow cloud"}),
    (r"indoors?$", {"inside": "in"}), (r"outdoors?$", {"inside": "out"}))]

HOLDS = re.compile(r"^(?:holding(?! hands)|carrying|hugging|juggling|dual wielding|shuffling|swirling|sipping|stamping|pouring|mixing|spraying|sprinkling|raising weapon|drawing (?:bow|design)|aiming|nocking|fixing|cutting|petting|feeding|serving|smoking|drinking|eating|"
                   r"playing (?!in |cards$)|painting|writing|typing|reading|taking (?:picture|order|notes)|selfie|throwing|wiping|arranging|shelving|smelling|watering|cooking|knitting|striking|forging|tying|pulling|lifting|looking through binoculars|checking phone|singing into mic|steering|driving)\b", re.I)
GESTURE = re.compile(r"^(?:adjusting|waving|pointing|reaching|saluting|salute$|thumbs up|blowing kiss|beckoning|finger to mouth|v$|peace sign|clenched hands?|cupping|touching|grabbing|clapping|praying|casting|casting spell|magical gesture|mysterious gesture|dramatic gesture|"
                     r"elegant gesture|graceful gesture|caring gesture|dynamic arm pose|talking to hand|cheer pose|stretching$)|\b(?:arms?|hands?)\b(?! (?:guards?|warmers?|garters?|tattoo|fan|wraps))", re.I)
VAGUE = re.compile(r"^(?!pole |dynamic dance |ballet )(?:[\w-]+ ){1,2}(?:pose|stance)$|^posing$|^dynamic arm pose$", re.I)  # says little: one of these at most
BUSY = re.compile(r"^(?:reading|writing|painting|drawing design|examining|inspecting|checking|arranging|shelving|wiping|pouring|mixing|polishing|fixing|typing|studying|pottery|knitting|gazing|playing|aiming|readying|steering|driving|dancing|sleeping|cooking|serving|"
                  r"taking order|performing|striking|forging|patrolling|exploring|looking|celebrating|cheering|throwing|juggling|dual wielding)\b", re.I)  # what they do. It suggests a pose and does not name one
FLAT = {"sit", "kneel", "squat", "lie", "fours"}  # what fills a wide page
FACE = re.compile(r"^(?:.*\b(?:smile|smiling|grin|smirk|expression|eyebrow|look|mouth|lips|gaze)|happy|shy|embarrassed|flustered|surprised|serious|determined|smug|pout|frown|angry|sad|expressionless|neutral|laughing|wink|winking|one eye closed|closed eyes|calm|curious|focused|"
                  r"cheerful|playful|cheeky|excited|confident|thinking|teasing|flirtatious|peaceful|relaxed|bedroom eyes|half-lidded|worried|scared|nervous|tongue out|ahegao)$", re.I)

# ---- clothes: one piece for each place
OUTFIT = re.compile(r"\b(?:outfit|attire|garb|gear|costume|uniform|suit|jumpsuit|coveralls|scrubs|robes?|kimono|furisode|yukata|dress|gown|sundress|minidress|leotard|bodysuit|catsuit|wetsuit|spacesuit|overalls|toga|tunic dress|swimsuit|bikini|armor|tutu|"
                    r"(?:athletic|pool|surf|island|evening|summer|home|tavern|performance|desert|casual|elegant|bright|party|beach|sports)[ ]?wear|(?:casual|flowing|light|dark|futuristic|nature|night|outdoor|travel|trendy|work|ethereal|explorer|academy|medieval|traditional|colorful|chinese|winter|practical) clothes|"
                    r"smart casual|elegant casual|beachwear|sportswear|techwear|streetwear|haute couture|street fashion|draped fabric)$", re.I)
NOT_OUTFIT = re.compile(r"\b(?:suit (?:bottom|top|pants|jacket)|(?:racing|wet|diving)suit (?:top|bottoms?)|protective gear|turnout gear|apron dress shoes)$", re.I)
OUTER = re.compile(r"\b(?:jacket|blazer|coat|raincoat|cardigan|vest|waistcoat|haori|cape|cloak|parka|poncho|tailcoat|cover-up|hoodie under jacket)$", re.I)
APRON = re.compile(r"\b(?:apron|smock)$", re.I)
HAT = re.compile(r"\b(?:hat|cap|fedora|helmet|crown|tiara|beret|beanie|hood|headpiece|headdress|hard hat|visor|turban)$|^(?:dive mask|space helmet|visor up)$", re.I)
SHOES = re.compile(r"\b(?:boots|heels|sandals|sneakers|shoes|loafers|slippers|stilettos|geta|zori|okobo|flip[- ]flops|high tops|flats|oxfords|clogs|sabatons|greaves|skates|fins|flippers)$|^barefoot$|^(?:ballet slippers|pointe shoes)$", re.I)
TAIL = re.compile(r"^mer(?:maid|man)(?: tail)?$", re.I)
TOP = re.compile(r"\b(?:shirt|t-shirt|tee|blouse|top|sweater|hoodie|turtleneck|corset|bustier|breastplate|bandeau|camisole|jersey|polo|choli|bodice|tunic|fleece|rash guard|sports bra|bare chest|sleeves)$", re.I)
BOTTOM = re.compile(r"\b(?:skirt|miniskirt|pants|trousers|jeans|shorts|leggings|hakama|loincloth|sarong|slacks|chinos|joggers|sweatpants|breeches|chaps|bikini bottoms?|(?:suit|robe|lingerie|draped|wetsuit) bottoms?|swim trunks|mail)$", re.I)
SWIM = re.compile(r"\b(?:bikini|swimsuit|bikini (?:top|bottoms?)|board shorts|swim shorts|swim trunks|beachwear|flip[- ]flops|surf wear|pool wear)$", re.I)
SNOWY = re.compile(r"^(?:(?:[\w-]+ )?(?:ski|snow) (?:jacket|pants|boots|suit|goggles|poles)|winter clothes|earmuffs|mittens|(?:[\w-]+ )?parka)$", re.I)
BARE = re.compile(r"^(?:(?:completely )?(?:nude|naked)|(top|shirt|bottom)less(?: (?:male|female))?)$", re.I)
COVERS = {"full": {"full", "top", "bottom"}, "top": {"top"}, "bottom": {"bottom"}, "outer": {"outer"}, "apron": {"apron"}, "head": {"head"}, "feet": {"feet"}, "tail": {"bottom", "feet"}}


@lru_cache(20000)
def piece(x):
    """Which part of an outfit this is: full, outer, top, bottom, apron, feet, head, tail, or \"\""""
    b = bare(x)
    if m := BARE.match(b):
        return {"top": "top", "shirt": "top", "bottom": "bottom"}.get((m[1] or "").lower(), "full")
    if TAIL.match(b):
        return "tail" if "tail" in b.lower() else ""
    if wear.VERB.match(b) or re.search(r"\b(?:over|under|around|with)\b", b):
        return ""
    if SHOES.search(b):
        return "feet"
    if HAT.search(b):
        return "head"
    if APRON.search(b):
        return "apron"
    if OUTER.search(b) or re.search(r"\bopen (?:shirt|robe|kimono|hoodie)$", b, re.I):
        return "outer"
    if NOT_OUTFIT.search(b):
        return "top" if re.search(r"(?:top|jacket)$", b, re.I) else "bottom" if re.search(r"(?:pants|bottoms?)$", b, re.I) else ""
    return "top" if TOP.search(b) else "bottom" if BOTTOM.search(b) else "full" if OUTFIT.search(b) else ""


DYES = set("aqua black blonde blue brown green grey gray orange pink purple red white yellow silver gold golden violet teal turquoise crimson copper burgundy magenta maroon navy olive khaki beige tan cream ivory bronze brass rainbow multicolored colorful".split())
COLOUR = re.compile(r"^(?:(?:light|dark|pale|deep|bright|soft) )?(\w+)\b")


def one_piece(x, y):
    """Do these two say the same about one piece of clothing? leather boots and brown boots do, black boots and brown boots don't"""
    a, b = (bare(z).lower().split() for z in (x, y))
    dye = [m[1] for z in (x, y) if (m := COLOUR.match(bare(z).lower())) and m[1] in DYES]
    return a[-1] == b[-1] and piece(x) == piece(y) and len(set(dye)) < 2


@lru_cache(20000)
def says(x):
    """{thing: the values that this tag allows}"""
    b = bare(x).replace("\\", "")
    if "," in b:
        return {}
    out = {}
    if not wear.is_wear(b) and not piece(b):
        for word, what in SAYS:
            if any(k not in out for k in what) and word.match(b):
                out = {**what, **out}
        if m := re.match(r"^(\w+)(?:-\w+)? eyes$", b):
            if m[1].lower() in EYE_COLOURS:
                out["iris"] = frozenset([m[1].lower()])
        if m := re.match(r"^(?:light |dark )?(\w+) hair$", b):
            if m[1].lower() in HAIR_COLOURS:
                c = {"gray": "grey", "silver": "white", "ginger": "red"}.get(m[1].lower(), m[1].lower())
                out["hair"] = frozenset([c, "dark"] if c in ("black", "brown") else [c])
    if SWIM.search(b):
        out["warmth"] = frozenset(["hot"])
    elif SNOWY.match(b):
        out["warmth"] = frozenset(["cold"])
    if piece(b) == "tail":
        out["body"] = frozenset([SIT, LIE, FLOAT])
    return out


EYE_COLOURS = {"brown", "blue", "green", "grey", "gray", "yellow", "orange", "red", "pink", "purple", "aqua", "black", "golden", "amber", "violet"}
HAIR_COLOURS = {"aqua", "black", "blonde", "blue", "brown", "green", "grey", "gray", "orange", "pink", "purple", "red", "white", "silver", "ginger"}

# ---------------------------------------------------------------- the place
# On the white page there is no place; with a background the place is said once, by the background
AT = re.compile(r"^(?:(?:city|urban|gothic) night|city(?: (?:lights|skyline|view|street))?|cityscape|skyline|street(?: background| lights)?|wet street|rooftop|beach|ocean(?: (?:waves|depths|adventure))?|sea|sand(?: dunes)?|dunes|desert(?: oasis)?|oasis|forest|jungle|enchanted forest|nature|wilderness|trees|palm trees|"
                r"mountain backdrop|mountains?|sky|clouds|stars|sun|outdoors?|indoors?|castle|temple|arena|gym|library|quiet library|office|kitchen|living room|bedroom|home|hotel|restaurant|cafe|bar|bar (?:setting|counter)|casino|mall|store|flower shop|garage|forge|clinic|"
                r"fire station|classroom|campus|school|college|university|spa|studio|(?:ink|creative|wellness) studio|stage(?: lights)?|spotlight|dance floor|nightclub|strip club|pool|ice rink|rink|coral(?: reef)?|starship window|space station|haunted mansion|"
                r"medieval tavern|tavern|alpine ski resort|ski resort|tropical island|paradise|wildlife park|western ranch|trail|windows?|fireplace|bookshelf|cobwebs|chalkboard|old furniture|neon (?:lights|signs)|lights|street scene|lively public square|elegant background|red carpet|"
                r"airplane|fire truck|race car|rides|puddles|evening(?: light(?:ing)?)?|soft lighting|overcast|cloudy(?: sky)?|blue sky|starry sky|moonlight|sunrise|dawn|dusk|golden hour|sunlight|light rays|sunset|night|panels|railing|bar counter|cafe table|restaurant table|wooden table|clothes rack|gym equipment|underwater|surrounded by blooms|ballet barre)$", re.I)

GOOD = re.compile(r"^(?:masterpiece|(?:best|amazing|high|good) quality|\d+k|very aesthetic|high resolution|ultra-detailed|absurdres|newest|1girl|1boy|solo|adult (?:woman|man|female|male)|male focus|mature (?:female|male)|sensitive|nsfw)$", re.I)
JUNK = re.compile(r"^(?:none|default|n/a|-)$", re.I)
# What a rating can't have, whatever list it comes from. The person's own words are not touched
ACTS = r"penis|cum\w*|sex|fellatio|cunnilingus|handjob|paizuri|masturbat\w*|testicles|erection|vaginal|anal|anus|dildo|vibrator|orgasm|ejaculat\w*|creampie|bukkake|bondage"
NEVER = {"sfw": re.compile(rf"\b(?:{ACTS}|pussy|vagina|nipples?|areolae?|areola slip|nude|naked|topless(?! male)|bottomless|breasts out|crotch|ahegao|no panties|nsfw)\b", re.I), "nsfw": re.compile(rf"\b(?:{ACTS})\b", re.I)}
ALONE = ("body", "legs", "side", "side_seen", "height", "gaze", "eyes", "mouth", "mood")  # what every person in a picture has for themselves

AROUND = ("time", "weather", "inside")  # what a background can say

WHY = {"body": "how they stand", "legs": "the legs", "side": "how they lie", "hands": "what the hands do", "side_seen": "from where they are seen", "height": "from where they are seen", "frame": "how much is in the picture", "gaze": "where they look", "eyes": "the eyes", "mouth": "the mouth", "mood": "the mood",
       "length": "how long the hair is", "tied": "the hairstyle", "curl": "the hair", "hair": "the hair colour", "iris": "the eye colour", "skin": "the skin", "build": "the build", "chest": "the build", "time": "the time of day", "weather": "the weather",
       "inside": "the place", "warmth": "the season", "full": "the outfit", "top": "the outfit", "bottom": "the outfit", "outer": "the outfit", "apron": "the outfit", "feet": "the shoes", "head": "the head", "vague": "the pose", "face": "the expression"}


class Picture:
    """What is known about the picture so far."""
    def __init__(self, two=False):
        self.two, self.can, self.by, self.names, self.held = two, {}, {}, {}, 0

    def against(self, x):
        """(what it does not go with: a thing, the tag) or None"""
        b = bare(x).lower()
        for k, v in self.of(x).items():
            if k in self.can and not v & self.can[k]:
                return k, self.by[k]
        for k in self.fills(x):
            if k in self.by and not (k.startswith("wear") and one_piece(x, self.by[k])):
                return k, self.by[k]
        return None

    def of(self, x):
        got = says(x)
        return {k: v for k, v in got.items() if k not in ALONE} if self.two else got

    def fills(self, x):
        """Places that only have room for one thing"""
        b, out = bare(x), set()
        if p := piece(x):
            out |= {f"wear {k}" for k in COVERS[p]}
        elif not self.two and not wear.is_wear(b):
            if HOLDS.match(b) or GESTURE.search(b) or re.match(r"sleeping|asleep", b, re.I):
                out.add("one hands")
            if VAGUE.match(b):
                out.add("one vague")
        return out

    def around(self, x):
        """A tag of the background. It says nothing about the person: floating islands is not a pose"""
        for k, v in says(x).items():
            if k in AROUND and v & self.can.get(k, v):
                self.can[k], self.by[k] = v & self.can.get(k, v), x
        self.names[rules.same(bare(x))] = x

    def add(self, x):
        for k, v in self.of(x).items():
            both = self.can.get(k, v) & v
            self.can[k] = both or v
            self.by[k] = x if k not in self.by or not both or len(v) <= len(both) else self.by[k]
        if "," in bare(x):  # (full body, wide shot:1.2)
            for y in split(bare(x)):
                for k, v in says(y).items():
                    if k == "frame" or k in AROUND:
                        self.can[k], self.by[k] = v & self.can.get(k, v) or v, y
        for k in self.fills(x):
            self.by.setdefault(k, x)
        self.names[rules.same(bare(x))] = x


def thing(k):
    return WHY.get(k.split()[-1], "the picture")


def _part_of(x, others):
    """Is this said by another tag already? skirt beside red skirt, standing beside standing on one leg"""
    b = bare(x).lower()
    for y in others:
        o = bare(y).lower()
        if o != b and "," not in o and (o.endswith(" " + b) and not re.search(r"\b(?:eyes|hair|skin)$", b) or re.match(r"\w+ing$", b) and o.startswith(b + " ")):
            return y
    return ""


def order(x):
    """Where a tag goes in the prompt: who, what they do, how they look, face, pose, clothes, things. Words about one thing stand together, which the model reads best."""
    b, p, s = bare(x), piece(x), says(x)
    if p:
        return 7 + ("full", "top", "outer", "bottom", "apron", "tail", "feet", "head").index(p) / 10
    if wear.is_wear(b):
        return 7.9
    if GOOD.match(b):
        return 0
    if set(s) & {"hair", "length", "tied", "curl", "iris", "skin", "build", "chest"}:
        return 3
    if FACE.match(b) or set(s) & {"mouth", "mood"} and not HOLDS.match(b):
        return 4
    if HOLDS.match(b):
        return 1
    if set(s) & {"body", "side", "side_seen", "height", "gaze"} or GESTURE.search(b) or VAGUE.match(b):
        return 5
    return 6 if x else 9


def settle(text, common, theme="", rating="", keep=(), look=(), pose=(), act=(), scene=None, need=True, shape=""):
    """-> (prompt, common, [(tag that was left out, what it is about, the tag it does not go with)]). keep: what the person chose. look: how the character looks.
    pose: the tags of the figure they follow. act: what they do. scene: the background; "" is the white page, None is not known. need: every picture has a pose and an expression. shape: wide or tall, if the pose has to go with that"""
    two = _two(text, common, rating)
    same = lambda x: rules.same(bare(x))
    mine, looks, posed, acts = ({same(x) for x in y} for y in (keep, look, pose, act))
    a, mark, b = str(common or "").replace("{sticker}", store.MARK).replace("{prompt}", store.MARK).partition(store.MARK)
    fixed = [*((x, "a") for x in split(a)), *((x, "b") for x in split(b))]
    rows = [*((x, "text") for x in split(text)), *fixed]
    mild = rating in ("sfw", "nsfw")
    own = {w for w in re.findall(r"[a-z]+", re.sub(r"^\d+_", "", str(theme).lower()))}
    named = lambda x: bool(own) and set(re.findall(r"[a-z]+", bare(x).lower())) == own  # coffee shop, in the theme coffee_shop
    dressed = any(same(x) in mine and piece(x) in ("full", "top", "bottom") for x, _ in rows)

    def rank(i):
        x, at = rows[i]
        s, p = says(x), piece(x)
        if same(x) in mine:
            return 0
        if GOOD.match(bare(x)):
            return 1
        if same(x) in looks:
            return 2
        if at != "text":
            if "body" in s and p != "tail":
                return 6.2  # dancing in the theme of a dancer: how this picture is posed goes first
            if p in ("full", "top", "bottom", "outer", "apron", "head", "feet"):
                return 3 if mild and not dressed else 7.5  # in PG and PG13 the clothes of the theme go first, above that those of the rating
            return 8 if set(s) <= {"mood", "mouth"} and s else 3
        if same(x) in posed:
            return 5.5 if s and set(s) <= {"gaze", "eyes"} else 4 + .5 * bool(VAGUE.match(bare(x)))
        if same(x) in acts:
            return 5
        if FACE.match(bare(x)):
            return 6.5
        if p:
            return 7
        if VAGUE.match(bare(x)):
            return 6.8
        if set(s) & {"body", "side_seen", "gaze"}:
            return 6
        return 8 if set(s) <= {"mood"} and s else 7

    known = rating in rules.ratings(theme)
    roles = {rules.same(x) for m in (False, True) for x in rules.groups(theme, rating, m)["roles"]["terms"]} if known else set()
    who = next((x for x, _ in fixed if same(x) in roles), "")  # the theme says who they are already
    now, stay, gone = Picture(two), set(), []
    if scene:  # the background goes before everything but the person's own words
        for x in split(scene):
            now.around(x)
    for i in sorted(range(len(rows)), key=lambda i: (rank(i), i)):
        x, at = rows[i]
        b, r = bare(x), rank(i)
        if r == 0 or "," in b:
            if r or same(x) not in now.names:
                now.add(x)
                stay.add(i)
            continue
        if who and at == "text" and same(x) in roles and not two:
            gone.append((x, "who they are", who))
            continue
        if JUNK.match(b):
            gone.append((x, "", ""))
            continue
        if rating in NEVER and NEVER[rating].search(b):
            gone.append((x, "the rating", ""))
            continue
        if AT.match(b) and scene is not None and not named(x):
            gone.append((x, "the place", split(scene)[0] if scene else "white background"))
            continue
        if same(x) in now.names:
            if at != "text" and GOOD.match(b):  # adult woman is said in both, and the theme keeps it
                stay.add(i)
            continue
        if at == "text" and (y := _part_of(x, [rows[k][0] for k in range(len(rows)) if k != i and (k in stay or rows[k][1] == "text" and rank(k) <= r)])) and not now.against(y):
            continue
        if bad := now.against(x):
            gone.append((x, thing(bad[0]), bad[1]))
            continue
        now.add(x)
        stay.add(i)
    # ---- what is missing now
    more = []
    if need and not two and known:
        stands = lambda x: "body" in says(x) and not HOLDS.match(bare(x)) and not GESTURE.search(bare(x)) and not BUSY.match(bare(x))  # drawing bow leaves open how they stand
        if not any(stands(rows[i][0]) and rows[i][1] == "text" for i in stay):
            more += _found(now, theme, rating, text, "poses", lambda x: stands(x) and not piece(x) and not (shape == "tall" and store.level(bare(x))) and not (shape == "wide" and not FLAT & says(x)["body"]), "standing|sitting|walking|kneeling|lying|contrapposto|leaning forward|floating")
        if "back" in now.can.get("side_seen", ()) and len(now.can["side_seen"]) == 1 and "gaze" not in now.can and not now.against("looking back"):
            now.add("looking back")
            more.append("looking back")  # otherwise the face is not in the picture
        if not any(FACE.match(bare(rows[i][0])) or "mouth" in says(rows[i][0]) for i in stay if rows[i][1] == "text"):
            more += _found(now, theme, rating, text, "faces", lambda x: FACE.match(bare(x)), "light smile|smile|serious|calm|parted lips")
    kept = [rows[i][0] for i in range(len(rows)) if i in stay and rows[i][1] == "text"]
    if mild and not two and not store.man(text):
        kept = _covered(kept, [rows[i][0] for i in stay if rows[i][1] != "text"], theme, rating)
    kept = sorted([*kept, *more], key=lambda x: 3 if same(x) in looks and not piece(x) else order(x))
    sides = [", ".join(rows[i][0] for i in range(len(rows)) if i in stay and rows[i][1] == k) for k in ("a", "b")]
    return ", ".join(kept), ", ".join(x for x in (sides[0], mark, sides[1]) if x), gone


def _two(text, common, rating):
    """Are there two people in it? Then only what the whole picture shares has to agree."""
    import wall
    return rating in mix.PAIR or not wall.one(rating, str(common or ""), str(text or ""))


def _found(now, theme, rating, text, kind, good, spare):
    """A tag of the theme that goes with the rest of the picture"""
    terms = rules.groups(theme, rating, bool(store.man(text)))[kind]["terms"]
    for rows in (list(terms), spare.split("|")):
        fit = [x for x in rows if good(x) and not (rating in NEVER and NEVER[rating].search(x)) and not now.against(x) and not store.YOUNG.search(x)]
        if fit:
            x = rules.turn(fit)
            now.add(x)
            return [x]
    return []


def _covered(rows, always, theme, rating):
    """In PG and PG13 a woman with a skirt or trousers wears something above it as well"""
    parts = {piece(x) for x in [*rows, *always]}
    if "bottom" not in parts or {"full", "top"} & parts or rating not in rules.ratings(theme):
        return rows
    tops = [x for x in rules.groups(theme, rating)["tops"]["terms"] if piece(x) == "top" and not re.search(r"bare|sleeves", x, re.I)] or ["shirt"]
    return [*rows, random.choice(tops)]


def odd(text, common="", rating="", scene=""):
    """[(a tag, what it is about, the tag before it that it contradicts)]: for a prompt that somebody wrote or changed themselves"""
    now, out, back = Picture(_two(text, common, rating)), [], {rules.same(bare(x)) for x in split(scene)}
    for x in split(scene):
        now.around(x)
    for x in split(text):
        if GOOD.match(bare(x)) or rules.same(bare(x)) in back:
            continue
        if bad := now.against(x):
            if rules.same(bare(x)) != rules.same(bare(bad[1])):
                out.append((x, thing(bad[0]), bad[1]))
        now.add(x)
    return out
