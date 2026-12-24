"""Is a drawing what the prompt asked for? The tag reader looks at the colour of the hair and the eyes, and at what the character is holding.
Measured on 90 drawings: it called no colour wrong that was right. It does not see everything a character does ("adjusting headwear" scored 0 where it was plain to see), but the things they hold it finds.
When it is not sure, a drawing is right."""
import re

import mix
import read
import rules
import store

HAIR = ("black", "blonde", "brown", "red", "white", "grey", "silver", "blue", "aqua", "pink", "purple", "green", "orange")
# colours that shade into each other, or that the light makes of them: these are never called wrong
NEAR = {"hair": ({"grey", "white", "silver"}, {"red", "orange", "brown"}, {"black", "blue"}, {"blue", "aqua"}, {"aqua", "green"}, {"blue", "purple"}, {"pink", "purple"}, {"pink", "red"}, {"blonde", "brown"}, {"blonde", "orange"}, {"blonde", "white"}, {"black", "brown"}, {"black", "grey"}, {"black", "purple"}),
        "eyes": ({"blue", "aqua", "grey"}, {"aqua", "green"}, {"red", "orange", "brown", "yellow"}, {"red", "pink", "purple"}, {"black", "brown", "grey"}, {"blue", "purple"}, {"white", "grey", "silver"}, {"green", "yellow"})}
EYES = (*HAIR, "yellow")
MIXED = re.compile(r"multicolou?red|two-tone|gradient|streaked|colou?red (?:inner|tips)|heterochromia|highlights|split-color|monochrome|greyscale|sepia|sketch|lineart|closed eyes|blindfold", re.I)
SURE = .6    # so sure it is another colour
FAINT = .15  # and there is hardly any sign of the right one
GONE = .1    # what they should be holding is not there at all


def seen(im):
    """What the tag reader sees in a drawing: {tag: how sure}. Empty without the reader, or when that went wrong."""
    try:
        return read.scores(im, .05) if read.here() else {}
    except Exception as e:  # the check never stands in the way of a drawing
        print("the drawing was not read:", e)
        return {}


def _colour(words, got, what):
    names = EYES if what == "eyes" else HAIR
    want = {m[1] for x in words if (m := re.search(rf"\b({'|'.join(names)}) {what}$", x))}
    if not want:
        return ""
    seen, sure = max(((c, got.get(f"{c} {what}", 0)) for c in names), key=lambda x: x[1])
    if sure < SURE or max(got.get(f"{c} {what}", 0) for c in want) >= FAINT or seen in want or any(seen in n and n & want for n in NEAR[what]):
        return ""
    return f"The {what} {'look' if what == 'eyes' else 'looks'} {seen}, but the prompt says {' and '.join(sorted(want))}."


def wrong(got, prompt):
    """{what: a remark} for what is not as it was asked. got: {tag: how sure} of the drawing. What they hold has no remark: it is tried again, and then it is fine."""
    words = [mix.bare(x).lower() for x in mix.tags(prompt or "")]
    out = {}
    if not got:
        return out
    if not any(MIXED.search(x) for x in (*words, *(k for k, v in got.items() if v > .5))):
        for what in ("hair", "eyes"):
            said = _colour(words, got, what)
            if said:
                out[what] = said
    known = read.names()
    for x in words:
        if x.startswith("holding ") and rules.is_doing(x):
            ways = [y for y in (x.replace("\\", ""), re.sub(r"^holding ", "", x.replace("\\", ""))) if y in known]
            if ways and max(got.get(y, 0) for y in ways) < GONE:
                out["held"] = ""
    return out
