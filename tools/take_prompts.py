"""Before every release: makes the prompts and poses of an app that is in use the ones that are published.

    python tools/take_prompts.py "E:\\SpaceLemonStudio"

- the theme file goes to app/defaults/themes.json, with the ratings PG and PG13. It says which others were left out
- the poses go to app/defaults/poses. In that app they first get plain names, such as Standing 1. 
- the negative prompt goes to app/defaults/negative.txt

With --poses only the last two, and nothing changes in that app. With --keep-names everything, but the poses in that app keep their names; for when it is open.

Characters, pictures and settings are not taken along. In that app "publisher": true has to be in data/settings.json:
there the prompts can be changed, and an update does not overwrite them."""
import json
import os
import re
import shutil
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(TOP, "app")
# what a pose is called: the first of these tags that it has
NAMES = ("lying", "all fours", "kneeling", "on one knee", "squatting", "crouching", "sitting", "standing on one leg", "leaning forward", "leaning back", "leg up", "arms up", "arm up",
         "arms behind head", "hands on own hips", "hand on own hip", "looking back", "from behind", "from side", "standing")


def generic(tags):
    """A plain name for a pose: Sitting, Kneeling, From behind."""
    return next((x for x in NAMES if x in (tags or [])), "pose").capitalize()


def plan(rows):
    """{name: new name}. A pose that has such a name already keeps it."""
    known = {x.capitalize() for x in (*NAMES, "pose")}
    fine = lambda name: (m := re.fullmatch(r"(.+) \d+", name)) and m[1] in known
    used, out = {x["name"].lower() for x in rows if fine(x["name"])}, {}
    for x in rows:
        if not fine(x["name"]):
            n, name = 1, generic(x["pose"].get("tags"))
            while f"{name} {n}".lower() in used:
                n += 1
            out[x["name"]] = f"{name} {n}"
            used.add(out[x["name"]].lower())
    return out


def write(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(value)


def main(home, to, only=False, keep=False):
    os.environ.update(STUDIO_HOME=home, STUDIO_DATA=os.path.join(home, "data"))
    sys.path.insert(0, APP)
    sys.dont_write_bytecode = True
    import pose
    import rules
    import store
    if not store.settings()["publisher"]:
        sys.exit('This is not the app where the prompts are made: "publisher" is not true in its data/settings.json.')
    if store.settings().get("negative"):
        write(os.path.join(to, "defaults", "negative.txt"), " ".join(store.settings()["negative"].split()) + "\n")
    if only:
        return poses(os.path.join(to, "defaults"))
    out = os.path.join(to, "defaults")
    got, _ = rules.check(rules.as_text())
    mild = {t: kept for t, x in got["themes"].items() if (kept := {store.shown(r): both for r, both in x.items() if r in ("sfw", "nsfw")})}
    if not mild:
        sys.exit("No theme of that app has a prompt for PG or PG13.")
    write(os.path.join(out, "themes.json"), rules.written({"format": 2, "positive": got["positive"], "themes": mild}))
    print(len(mild), "themes")
    if above := sorted({store.shown(r) for x in got["themes"].values() for r in x if r not in ("sfw", "nsfw")}):
        print("left out:", ", ".join(above))
    for a, b in {} if keep else plan(pose.saved()).items():
        pose.rename(a, b)
    poses(out)


def poses(out):
    """Only the poses. One without a plain name gets it here; in that app the names only change with the rest."""
    import pose
    import store
    rows = pose.saved()
    if not rows:
        sys.exit("There are no poses in that app.")
    names = plan(rows)
    shutil.rmtree(os.path.join(out, "poses"), ignore_errors=True)
    for x in rows:
        p, name = pose.check(x["pose"]), names.get(x["name"], x["name"])
        p.pop("strength")
        write(os.path.join(out, "poses", name + ".json"), json.dumps(p) + "\n")
    write(os.path.join(out, "poses.json"), json.dumps(sorted(names.get(x["name"], x["name"]) for x in rows), indent=0) + "\n")
    print(len(rows), "poses,", len(names), "of them with a new name")


if __name__ == "__main__":
    at = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(os.path.abspath(at[0]), os.path.abspath(at[1]) if len(at) > 1 else APP, "--poses" in sys.argv, "--keep-names" in sys.argv)
