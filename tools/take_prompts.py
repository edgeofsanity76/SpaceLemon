"""Before every release: makes the prompts and poses of an app that is in use the ones that are published.

    python tools/take_prompts.py "E:\\SpaceLemonStudio"

- the words of the themes, of PG and PG13, and the shared prompts go to app/defaults
- those of R and 18+ go to optional-prompts-18plus (then run tools/pack_prompts.py, and see app/packs.py)
- the poses go to app/defaults/poses. In that app they first get plain names, such as Standing 1. 
- the negative prompt goes to app/defaults/negative.txt

With --poses only the last two, and nothing changes in that app. With --keep-names everything, but the poses in that app keep their names; for when it is open.

Characters, pictures and settings are not taken along. In that app "publisher": true has to be in data/settings.json:
there the prompts can be changed, and an update does not overwrite them."""
import hashlib
import json
import os
import re
import shutil
import subprocess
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


def older():
    """The shared prompts of earlier versions, so that the app can tell them from what somebody wrote."""
    out = {}
    for r in ("sfw", "nsfw"):
        p = f"prompts/{r}/rating.txt"
        log = subprocess.run(["git", "-C", TOP, "log", "--format=%H", "--", p], capture_output=True, text=True).stdout.split()
        texts = [subprocess.run(["git", "-C", TOP, "show", f"{c}:{p}"], capture_output=True, text=True, encoding="utf8").stdout for c in log]
        out[r] = sorted({mark(m[1]) for t in texts if (m := re.search(r"--- COMMON PROMPT ---\s*\n(.+?)(?:\n\s*---|\s*\Z)", t, re.S))})
    return out


def mark(text):
    return hashlib.sha256(re.sub(r"\W+", " ", text).strip().encode()).hexdigest()[:12]


def write(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(value)


def main(home, to, only=False, keep=False):
    os.environ.update(STUDIO_HOME=home, STUDIO_DATA=os.path.join(home, "data"))
    sys.path.insert(0, APP)
    sys.dont_write_bytecode = True
    import mix
    import pose
    import read
    import rules
    import store
    if not store.settings()["publisher"]:
        sys.exit('This is not the app where the prompts are made: "publisher" is not true in its data/settings.json.')
    if store.settings().get("negative"):
        write(os.path.join(to, "defaults", "negative.txt"), " ".join(store.settings()["negative"].split()) + "\n")
    if only:
        return poses(os.path.join(to, "defaults"))
    d = mix.data()
    root = {mix.theme_of(f) for f in os.listdir(os.path.join(TOP, "prompts", "themes"))}
    themes = {t: d.themes[t] for t in sorted(d.themes) if t in root or os.path.isfile(rules._path("theme", t, False))}
    ratings = {r: rules.shared(r) for r in ("sfw", "nsfw")}
    out, found, ready = os.path.join(to, "defaults"), [], {}
    for f in sorted(os.listdir(os.path.dirname(rules._path("theme", "x", False)))):
        m = re.fullmatch(r"(theme|rating) (.+?)( \(men\))?\.txt", f)
        with open(os.path.join(os.path.dirname(rules._path("theme", "x", False)), f), encoding="utf-8-sig") as t:
            text = "\n".join(x.rstrip() for x in t.read().splitlines()) + "\n"
        if store.YOUNG.search(store.booru(text)):
            sys.exit(f"{f} has a word for a child or teenager.")
        if not m:
            continue
        if m[1] == "theme" and m[2] in themes or m[1] == "rating" and m[2] in ratings:
            if m[1] == "theme":  # the clothes of R and 18+ stay out of the app: they come with the optional files
                p, first = rules._path("theme", m[2], bool(m[3])), rules._worn_above(m[2], bool(m[3]))[1]
                stamp = os.path.getmtime(p)
                got = {k: {**g, "terms": {x: v for x, v in g["terms"].items() if k not in rules.WORN or first.get(rules.same(x)) not in rules.ABOVE}} for k, g in rules._file(p, stamp).items()}
                text = rules._text("theme", m[2], bool(m[3]), got, {x: r for x, r in first.items() if r == "nsfw"}, [x for x in ("nsfw",) if x in rules._knows(p, stamp)], rules._does(p, stamp))
            ready[f] = text
        elif m[1] == "rating" and m[2] in ("nsfw+", "nsfw++") and not m[3]:
            write(os.path.join(TOP, "optional-prompts-18plus", m[2], "rules.txt"), text)
        else:
            continue
        found.append(f)
    for f in os.listdir(out) if os.path.isdir(out) else ():
        if f.endswith(".txt") and f != "negative.txt":  # set up in an earlier version, and not any more
            os.remove(os.path.join(out, f))
    for f, text in ready.items():
        write(os.path.join(out, f), text)
    write(os.path.join(out, "published.json"), json.dumps({"themes": themes, "ratings": ratings, "older": older()}, indent=1, ensure_ascii=False) + "\n")
    print(len(themes), "themes,", len(found), "files with words")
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
