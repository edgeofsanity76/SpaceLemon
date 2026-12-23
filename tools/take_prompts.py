"""Before every release: makes the prompts and poses of an app that is in use the ones that are published.

    python tools/take_prompts.py "E:\\SpaceLemonStudio"

- the themes go to app/defaults/themes, with their ratings PG and PG13
- R and 18+ of every theme go to optional-prompts-18plus/themes (then run tools/pack_prompts.py, and see app/packs.py)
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
    out, above, n = os.path.join(to, "defaults"), os.path.join(TOP, "optional-prompts-18plus") if to == APP else os.path.join(to, "optional"), 0
    if os.path.isdir(os.path.join(store.settings()["prompts"], "rules")) and any(x.endswith(".txt") for x in os.listdir(os.path.join(store.settings()["prompts"], "rules"))):
        sys.exit("That app still has the lists of an older version. Start it once, so it makes themes of them.")
    all_ = rules.themes()
    for t, got in all_.items():
        text = json.dumps([[x[k] for k in ("positive", "groups")] for r in got.values() for x in r.values()], ensure_ascii=False)
        if store.YOUNG.search(store.booru(text)):
            sys.exit(f"The theme {t} has a word for a child or teenager.")
        if not {"sfw", "nsfw"} & set(got):
            sys.exit(f"The theme {t} has no PG and no PG13.")
    for d, which in ((os.path.join(out, "themes"), ("sfw", "nsfw")), (os.path.join(above, "themes"), rules.ABOVE)):
        shutil.rmtree(d, ignore_errors=True)
        for t, got in all_.items():
            if some := {r: x for r, x in got.items() if r in which}:
                write(os.path.join(d, t + ".json"), rules.written(rules.raw(t, some)))
                n += 1
    for r in rules.ABOVE:  # from before there were JSON files
        for f in store.FIXED:
            if os.path.isfile(p := os.path.join(above, r, f)):
                os.remove(p)
    print(len(all_), "themes in", n, "files")
    for a, b in {} if keep else plan(pose.saved()).items():
        pose.rename(a, b)
    poses(out)


def poses(out):
    """Only the poses. One without a plain name gets it here; in that app the names only change with the rest."""
    import pose
    import store
    rows, above = pose.saved(), []
    if not rows:
        sys.exit("There are no poses in that app.")
    names = plan(rows)
    shutil.rmtree(os.path.join(out, "poses"), ignore_errors=True)
    for x in rows:
        p, name = pose.check(x["pose"]), names.get(x["name"], x["name"])
        p.pop("strength")
        off = [r for r in store.RATINGS if r in store.ratings() and r not in x["ratings"]]
        if {"sfw", "nsfw"} <= set(off):
            above.append(name)
        write(os.path.join(out, "poses", name + ".json"), json.dumps({**p, "off": off}) + "\n")
    write(os.path.join(out, "poses.json"), json.dumps(sorted(names.get(x["name"], x["name"]) for x in rows), indent=0) + "\n")
    print(len(rows), "poses,", len(names), "of them with a new name,", len(above), "only for R and 18+")


if __name__ == "__main__":
    at = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(os.path.abspath(at[0]), os.path.abspath(at[1]) if len(at) > 1 else APP, "--poses" in sys.argv, "--keep-names" in sys.argv)
