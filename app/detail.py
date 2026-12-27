"""The detailers: each one finds a part of the picture with a detection model and redraws it as a close-up.
They run from top to bottom when a sticker is finished. The list is kept in data/detailers.json."""
import copy
import os
import re
import uuid

import store

FOLDER = os.path.join(store.ENGINE, "models", "ultralytics")
FILE = os.path.join(store.DATA, "detailers.json")
# built in: (detector node, prompt node, detailer node) in graph.json
FACE, EYES = "bbox/face_yolov8m.pt", "bbox/Eyes.pt"
NODES = {"face": ("24", "49", "25"), "eyes": ("26", "50", "27"), "hands": ("28", "55", "29")}
AMOUNT, SURE = .35, .25  # the standard: how much a part may change, and how sure the detector has to be
CAME = store.read_json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "defaults", "detailers.json"), {})  # what those that are built in start with, see tools/take_prompts.py
LIMITS = {"amount": (.05, 1.0), "confidence": (.05, .95), "room": (1.0, 8.0), "size": (256, 1280)}


def built_in(graph):
    out = []
    for k, (_, p, d) in NODES.items():
        a, b = graph[p]["inputs"], graph[d]["inputs"]
        out.append({"id": k, "name": k.capitalize(), "built_in": True, "on": True, "model": {"face": "bbox/face_yolov8m.pt", "eyes": "bbox/Eyes.pt", "hands": "bbox/hand_yolov8s.pt"}[k],
                    "prompt": "", "amount": AMOUNT, "confidence": SURE,
                    "room": b["bbox_crop_factor"], "size": int(b["guide_size"]), **CAME.get(k, {})})
    return out


def files():
    out = []
    for kind in ("bbox", "segm"):
        d = os.path.join(FOLDER, kind)
        for r, _, fs in os.walk(d):
            out += [kind + "/" + os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/") for f in fs if f.lower().endswith(".pt")]
    return sorted(out, key=str.lower)


def load(graph):
    saved, base = store.read_json(FILE, None), built_in(graph)
    if not isinstance(saved, list):
        return base
    saved = [_now(r, graph) for r in saved]
    return saved + [b for b in base if not any(x["id"] == b["id"] for x in saved)]


def _now(r, graph):
    """A detailer that was saved before its prompt took the place of the one of the picture. Words that somebody wrote were added to it then, and still are.
    Numbers that were the standard are the standard of today; others stay."""
    if "avoid" not in r and "own" not in r:
        return r
    own, r, said = r.get("own"), {k: v for k, v in r.items() if k not in ("avoid", "own")}, str(r.get("prompt") or "").strip(" ,")
    if r.get("built_in"):
        said = "" if said == graph[NODES[r["id"]][1]]["inputs"]["always_add"].strip(" ,") else said
    was = {"amount": .4, "confidence": .4}
    if r.get("built_in"):
        _, p, d = NODES[r["id"]]
        was = {"amount": graph[d]["inputs"]["denoise"], "confidence": graph[p]["inputs"]["confidence"]}
    r.update({k: v for k, v in (("amount", AMOUNT), ("confidence", SURE)) if r.get(k) == was[k]})
    return {**r, "prompt": f"{store.MARK}, {said}" if said and (r.get("built_in") or own) else said}


def save(rows, graph):
    """Checks the whole list before anything is written."""
    if not isinstance(rows, list) or len(rows) > 20:
        raise store.Problem("There can be at most 20 detailers.")
    base, have, out = {b["id"]: b for b in built_in(graph)}, files(), []
    for r in rows:
        b = base.get(r.get("id"))
        x = {"id": b["id"] if b else r.get("id") if re.fullmatch(r"[0-9a-f]{12}", str(r.get("id"))) else uuid.uuid4().hex[:12],
             "name": b["name"] if b else " ".join(str(r.get("name") or "").split())[:40], "built_in": bool(b), "on": bool(r.get("on", True)),
             "model": b["model"] if b else str(r.get("model") or ""),
             "prompt": str(r.get("prompt") or "").strip()[:4000]}
        if not x["name"]:
            raise store.Problem("Give the detailer a name.")
        if any(o["id"] == x["id"] or o["name"].lower() == x["name"].lower() for o in out):
            raise store.Problem(f"There is already a detailer called {x['name']}.")
        if not b and x["model"] not in have and x["on"]:
            raise store.Problem(f"Choose a detector file for {x['name']}.")
        if store.YOUNG.search(store.booru(x["prompt"])):
            raise store.Problem("The prompt has a word for a child or teenager. These characters are adults only, so take it out.")
        for k, (lo, hi) in LIMITS.items():
            try:
                x[k] = min(hi, max(lo, float(r.get(k))))
            except (TypeError, ValueError):
                raise store.Problem(f"Check the numbers of {x['name']}.") from None
        x["size"] = round(x["size"] / 8) * 8
        out.append(x)
    store.write_json(FILE, out)
    return load(graph)


def new_file(name):
    """Where an added detector goes. Nothing is ever overwritten."""
    name = re.sub(r"[^\w .+()-]+", "_", os.path.basename(str(name).replace("\\", "/"))).strip(" .")
    if not name.lower().endswith(".pt"):
        raise store.Problem("Choose a detection model that ends in .pt (a YOLO model).")
    p = os.path.join(FOLDER, "bbox", name)
    if os.path.exists(p) or os.path.exists(os.path.join(FOLDER, "segm", name)):
        raise store.Problem(f"There is already a detector called {name}.")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


HERS = re.compile(r"\b(?:breasts?|boobs?|areolae?|pussy|vagina|vulva|labia|clitor\w*)\b", re.I)


def negative():
    """Every detailer has the negative prompt of all pictures: the one in Advanced."""
    return store.avoided(store.negative())


SEEN = {"looking back", "looking at viewer", "smiling at viewer", "facing viewer", "looking over shoulder", "over shoulder", "looking to the side", "eye contact"}  # the face shows, also from behind


def hidden(part, prompt):
    """Can't this part be seen in this pose? A detector may still find something, such as a face in the back of a head."""
    tags = {re.sub(r":[\d.]+$", "", x.strip().strip("()")).strip() for x in store.booru(prompt).split(",")}
    return part in ("face", "eyes") and "from behind" in tags and not tags & SEEN or part == "eyes" and "closed eyes" in tags


def positive(r, now, him=False):
    """The prompt of a detailer: the one of the picture (now), or what was written for this detailer. There, {prompt} stands for the one of the picture."""
    own = r["prompt"].strip(" ,")
    if not own:
        return now
    if store.MARK in own:
        return ", ".join(x for x in (y.strip() for y in store.booru(own).replace(store.MARK, now).split(", ")) if x)
    return store.final_prompt(("adult man, male focus, " if him else "") + own, "{sticker}", "")[0]


def detector(model, part="part", other=""):
    """Finds a part for a detailer: see nodes/studio_detect"""
    return {"class_type": "StudioDetector", "inputs": {"model": model, "part": part, "other": other}}


def turn(g, n, image, find, sure):
    """When a part is not found, look again with the picture upside down. n: the detailer, find: its detector.
    -> (the picture for the detailer, whether it is upright, a function that gives the picture after it). Without the option nothing changes."""
    if not store.settings()["turn_detail"] or sure >= 1:
        return image, True, lambda done: done
    a, b = f"7{n}1", f"7{n}2"
    g[a] = {"class_type": "StudioTurn", "inputs": {"image": image, "bbox_detector": [find, 0], "threshold": sure}}

    def back(done):
        g[b] = {"class_type": "StudioTurnBack", "inputs": {"image": done, "upright": [a, 1]}}
        return [b, 0]
    return [a, 0], [a, 1], back


def apply(g, j, rows):
    """Puts the detailers of this sticker into the engine's work, in order. Returns {node: [name, number, of how many]}."""
    his = store.man(j["prompt"])
    rows = [r for r in rows if r["on"] and not (his and not r["built_in"] and HERS.search(r["name"] + ", " + r["prompt"]))]
    have, image, steps, template = files(), g["25"]["inputs"]["image"], {}, copy.deepcopy(g["29"])
    now = g["49"]["inputs"]["prompt"]
    for i, r in enumerate(rows):
        if r["model"] not in have:
            raise store.Problem(f"The detector file {r['model'].split('/')[-1]} of the detailer {r['name']} is missing. Put it back, or switch the detailer off.")
        if r["built_in"]:
            look, p, n = NODES[r["id"]]
            g[look] = detector(r["model"], r["id"], EYES if r["id"] == "face" else FACE if FACE in have else "")
            g[p], g[p + "1"] = ({"class_type": "CLIPTextEncode", "inputs": {"text": x, "clip": ["4", 0]}} for x in (positive(r, now, his), negative()))
            g[n]["inputs"].update(positive=[p, 0], negative=[p + "1", 0], bbox_threshold=1.0 if hidden(r["id"], now) else r["confidence"])  # 1.0: nothing is found, the picture stays as it is
        else:
            n, q = f"9{i:02}0", f"9{i:02}"
            look = q + "1"
            g[look] = detector(r["model"], other=FACE if FACE in have else "")
            g[q + "2"] = {"class_type": "CLIPTextEncode", "inputs": {"text": positive(r, now, his), "clip": ["4", 0]}}
            g[q + "3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": negative(), "clip": ["4", 0]}}
            g[n] = copy.deepcopy(template)
            g[n]["inputs"].update(positive=[q + "2", 0], negative=[q + "3", 0], bbox_detector=[q + "1", 0], bbox_threshold=r["confidence"], seed=j["seed"])
        image, _, back = turn(g, n, image, look, g[n]["inputs"]["bbox_threshold"])
        g[n]["inputs"].update(image=image, denoise=r["amount"], bbox_crop_factor=r["room"], guide_size=float(r["size"]),
                              max_size=float(max(r["size"], g[n]["inputs"]["max_size"])))
        image, steps[n] = back([n, 0]), [r["name"], i, len(rows)]
    for k, nodes in NODES.items():
        if not any(r["id"] == k for r in rows):
            for n in (*nodes, nodes[1] + "1"):
                g.pop(n, None)
    g["15"]["inputs"]["image"] = image
    return steps
