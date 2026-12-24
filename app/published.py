"""What comes with every version of the app: the themes with their ratings, and the poses.

They are in app/defaults, made by tools/take_prompts.py from the computer where the app is published, and are read from there. So a new version
brings its own, and they can't be changed in the app: whoever wants something else makes a copy, and copies are never touched.

defaults/themes/*.json     the themes (rules.py). R and 18+ are not in the app: they come with the optional files (packs.py)
defaults/negative.txt      the negative prompt of what has no theme (store.py)
defaults/negative_first.txt  what every negative prompt starts with (store.py)
defaults/poses/*.json      the poses of pictures where nobody chose one (pose.py)"""
import os

import store

DEFAULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults")
THEMES = os.path.join(DEFAULTS, "themes")


def shipped():
    """{theme: {rating: ...}} of what came with the app"""
    import rules
    return {t: rules._file(*x) for t, x in rules._found(THEMES).items()}


def here():
    """Is this the computer where the prompts are made? There they can be changed, and nothing overwrites them."""
    return bool(store.settings()["publisher"])


def fixed(theme):
    return not here() and os.path.isfile(os.path.join(THEMES, theme + ".json"))


def guard(theme):
    if fixed(theme):
        raise store.Problem(f"The theme {theme} came with the app and can't be changed. Make a copy, and change that.")


def _record():
    return os.path.join(store.DATA, "published.json")


def got_pack(sum_):
    store.write_json(_record(), {**store.read_json(_record(), {}), "pack": sum_})


def newer_pack(sum_):
    """Are there newer files for R and 18+ than the ones that are here?"""
    return not here() and store.read_json(_record(), {}).get("pack") != sum_
