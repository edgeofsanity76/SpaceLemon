"""What comes with every version of the app: the themes and the poses. They are in app/defaults, made by tools/take_prompts.py from the computer where
the app is published, and a new version brings its own.

defaults/themes.json       the themes (rules.py). A file of the person takes its place, and is never touched
defaults/negative.txt      the negative prompt of every picture (store.py)
defaults/negative_first.txt  what every negative prompt starts with (store.py)
defaults/poses/*.json      the poses of pictures where nobody chose one (pose.py)"""
import os

import store

DEFAULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults")
THEMES = os.path.join(DEFAULTS, "themes.json")


def here():
    """Is this the computer where the prompts are made? There the default poses can be changed, and nothing overwrites them."""
    return bool(store.settings()["publisher"])
