"""Poses: a stick figure of 18 points that the new sticker follows. Read from a picture, or drawn by hand in the window.

A pose is {"w", "h": the shape of the page, "points": 18 x [x, y] from 0 to 1 or None when that part is not seen, "strength"}."""
import os
import random
import re
import time

import cv2
import numpy as np
from PIL import Image

import store

MODEL = "noobaiXLControlnet_openposeModel.safetensors"
READER = os.path.join(store.ENGINE, "models", "pose", "dw-ll_ucoco_384.onnx")
DIR = os.path.join(store.DATA, "poses")
# 0 nose, 1 neck, 2-4 right arm, 5-7 left arm, 8-10 right leg, 11-13 left leg, 14-17 right eye, left eye, right ear, left ear
LIMBS = ((1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17))
COLOURS = ((255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170),
           (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85))
COCO = (0, None, 6, 8, 10, 5, 7, 9, 12, 14, 16, 11, 13, 15, 2, 1, 4, 3)  # where the reader puts each point
_session = None


def words(tags):
    """The tags of a pose, made safe."""
    import pick
    out = list(dict.fromkeys(x[:60] for x in pick.words(", ".join(str(x) for x in tags) if isinstance(tags, list) else "")))[:12]
    if store.YOUNG.search(", ".join(out)):
        raise store.Problem("The tags of the pose have a word for a child or teenager. These characters are adults only, so take it out.")
    return out


def check(p):
    """A pose from the window, made safe. None = no pose."""
    if not p:
        return None
    try:
        pts = [None if not q else [min(1.5, max(-.5, float(q[0]))), min(1.5, max(-.5, float(q[1])))] for q in p["points"]]
        w, h, s = float(p["w"]), float(p["h"]), float(p.get("strength") or .8)
    except (KeyError, TypeError, ValueError, IndexError):
        raise store.Problem("The pose could not be read. Choose it again.") from None
    if len(pts) != 18 or not (w > 0 and h > 0 and .2 < w / h < 5):
        raise store.Problem("The pose could not be read. Choose it again.")
    if sum(q is not None for q in pts) < 5:
        raise store.Problem("The pose needs at least 5 points.")
    return {"w": round(w), "h": round(h), "points": pts, "strength": min(1.2, max(.1, s)), "tags": words(p.get("tags"))}


def _look(rgb, box):
    """The reader's answer for one part of the picture: 133 points in pixels (17 of the body first, 68 of the face from 23 on), and how sure it is of each."""
    global _session
    if _session is None:
        import onnxruntime as ort
        if not os.path.isfile(READER):
            raise store.Problem("The pose reader is missing: " + READER)
        o = ort.SessionOptions()
        o.intra_op_num_threads = 4  # leaves the computer free while headshots are made
        _session = ort.InferenceSession(READER, o, providers=["CPUExecutionProvider"])
    W, H, (x0, y0, x1, y1) = 288, 384, box
    k = max((x1 - x0) / W, (y1 - y0) / H) * 1.25
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    m = np.array([[1 / k, 0, W / 2 - cx / k], [0, 1 / k, H / 2 - cy / k]])
    im = cv2.warpAffine(rgb, m, (W, H), flags=cv2.INTER_AREA if k > 1 else cv2.INTER_LINEAR, borderValue=(255, 255, 255))
    a = (im[..., ::-1].astype(np.float32) - (103.53, 116.28, 123.675)) / (57.375, 57.12, 58.395)
    sx, sy = _session.run(None, {"input": a.transpose(2, 0, 1)[None].astype(np.float32)})
    x, y, sure = sx[0].argmax(1) / 2, sy[0].argmax(1) / 2, np.minimum(sx[0].max(1), sy[0].max(1))
    return np.stack([(x - W / 2) * k + cx, (y - H / 2) * k + cy], 1), sure


def _find(rgb, box=None, every=False):
    """The points of the figure in a picture and how sure the reader is, or None. box: where to start looking; every: take more looks for an arm or a leg that is missing"""
    h, w = rgb.shape[:2]
    seen = None if box else np.abs(rgb.astype(int) - np.median(np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]), axis=0)).max(2) > 24
    if not box:
        ys, xs = np.nonzero(seen)
        box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) > 50 else (0, 0, w, h)
    best, looked, all_ = None, 0, []
    for wide in (.12, .3, .55):  # look again at only the part where somebody was found
        pts, sure = _look(rgb, box)
        ok = np.arange(len(sure)) < 17
        ok &= sure > .3
        if ok.sum() < 5:
            if best is None and not looked and box != (0, 0, w, h):  # something thin, such as a staff, may have made the part too large or too narrow
                looked, box = 1, (0, 0, w, h)
                continue
            break
        all_.append((pts, sure))
        if best is None or sure[:17].sum() > best[1][:17].sum():
            best = pts, sure
        (a, b), (c, d) = pts[ok].min(0), pts[ok].max(0)
        # an arm or a leg is missing: it is outside the points that were found, so the part gets wider instead of closer
        g = (.12 if ok.sum() >= 16 else wide + .1) * max(c - a, d - b)
        box = (max(0, a - g), max(0, b - g), min(w, c + g), min(h, d + g))
    return _together(rgb, best, all_) if every and best and (best[1][:17] <= .3).any() else best


# left and right, for a mirrored look
SWAP = [0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15]


def _together(rgb, best, looks):
    """Finds more of a figure that is not complete: every look sees something else. A point counts when one look is sure of it, or when two of them
    put it in the same place."""
    h, w = rgb.shape[:2]
    pts, sure = best[0].copy(), best[1].copy()
    there = pts[:17][sure[:17] > .3]
    (a, b), (c, d) = there.min(0), there.max(0)
    size = max(c - a, d - b)
    boxes = [(max(0, a - g), max(0, b - g), min(w, c + g), min(h, d + g)) for g in (.1 * size, .45 * size)] + [(0, 0, w, h)]
    looks = [(p[:17], s[:17]) for p, s in looks]
    for x0, y0, x1, y1 in boxes:
        looks.append(tuple(v[:17] for v in _look(rgb, (x0, y0, x1, y1))))
        p, s = _look(np.ascontiguousarray(rgb[:, ::-1]), (w - x1, y0, w - x0, y1))
        looks.append((np.stack([w - 1 - p[SWAP][:, 0], p[SWAP][:, 1]], 1), s[SWAP]))
    base = np.median(there, 0)
    good = [(p, s) for p, s in looks if (s > .3).sum() >= 5 and np.hypot(*(np.median(p[s > .3], 0) - base)) < .5 * size]  # the same person
    for i in np.nonzero(sure[:17] <= .3)[0]:
        seen = sorted(((float(s[i]), p[i]) for p, s in good if s[i] > .12), key=lambda v: -v[0])
        if seen and (seen[0][0] > .3 or sum(np.hypot(*(q - seen[0][1])) < .07 * size for _, q in seen) >= 3):
            pts[i], sure[i] = seen[0][1], max(seen[0][0], .31)
    return pts, sure


LONGEST = 15  # seconds to look for somebody small


def _near(rgb):
    """Somebody who is small in the picture: the reader only knows a person who fills what it looks at. So it looks at parts of the picture, each
    enlarged to the size it reads best, from large parts to small ones, until there is somebody."""
    (h, w), end = rgb.shape[:2], time.monotonic() + LONGEST
    for part in (.68, .42, .26, .16):
        H = part * max(h, min(w * 1.33, h * 1.6))  # what the reader sees is upright
        H = min(H, h)
        W, best = H * .75, []
        for y in np.linspace(0, h - H, max(1, int(np.ceil((h - H) / (H * .42))) + 1)):
            for x in np.linspace(0, max(0, w - W), max(1, int(np.ceil((w - W) / (W * .45))) + 1)):
                if time.monotonic() > end:
                    break
                box = (x, y, min(w, x + W), y + H)
                at = rgb[int(y):int(y + H):8, int(x):int(x + W):8]
                if at.size and at.std(axis=(0, 1)).max() > 6:  # nobody in an even part, such as the sky
                    pts, sure = _look(rgb, box)
                    ok = sure[:17] > .35
                    high = np.ptp(pts[:17][ok], axis=0).max() if ok.sum() > 1 else 0
                    if ok.sum() >= 9 and high > H * .35:
                        best.append((float(sure[:17][ok].sum()), box))
        for _, box in sorted(best, reverse=True)[:2]:
            got = _find(rgb, box, True)
            if got and (got[1][:17] > .3).sum() >= 9 and got[1][:17].mean() > .4:
                return got[0][:17], got[1][:17]
    return None


def read(im, closer=False):
    """The pose of the (largest) person in a picture. closer: also somebody who is small in it, which takes longer"""
    im = im.convert("RGBA")
    page = Image.new("RGBA", im.size, "white")
    page.alpha_composite(im)
    whole = page = page.convert("RGB")
    if closer:
        page = page.copy()
    page.thumbnail((1600, 1600))
    rgb = np.asarray(page)
    h, w = rgb.shape[:2]
    best = None
    for turn in (0, 1, 3):  # the reader expects people upright, so somebody lying down is also looked at on either side
        got = _find(np.ascontiguousarray(np.rot90(rgb, turn)), every=closer)
        got = got and (got[0][:17], got[1][:17])
        if got and (best is None or got[1].sum() > best[1].sum() * 1.08):
            (x, y), sure = got[0].T, got[1]
            best = np.stack({0: (x, y), 1: (w - 1 - y, x), 3: (y, h - 1 - x)}[turn], 1), sure
    if closer and (best is None or (best[1] > .3).sum() < 10 or best[1].mean() < .42):
        whole.thumbnail((3000, 3000))
        got = _near(np.asarray(whole))
        if got and (best is None or got[1].sum() > best[1].sum()):
            best = got[0] * (w / whole.width), got[1]
    if best is None:
        raise store.Problem("No person was found in this picture. Try one with one clear figure, or draw the pose yourself.")
    pts, ok = best[0], best[1] > .3
    out = [None if i is None or not ok[i] else [float(pts[i][0] / w), float(pts[i][1] / h)] for i in COCO]
    if out[2] and out[5]:
        out[1] = [(out[2][0] + out[5][0]) / 2, (out[2][1] + out[5][1]) / 2]
    room = None
    if closer and any(out[i] is None for i in (3, 4, 6, 7, 9, 10, 12, 13)):  # a part is hidden or was not found: the page keeps what is around the figure in the picture
        at = np.array([[q[0] * w, q[1] * h] for q in out if q])
        (a, b), (c, d) = at.min(0), at.max(0)
        g = .5 * max(c - a, d - b)
        room = max(min(0, a), a - g), max(min(0, b), b - g), min(max(w, c), c + g), min(max(h, d), d + g)
    p, k, ox, oy = fit({"w": w, "h": h, "points": out, "strength": weight()}, room)
    return {"pose": p, "place": [round(v, 4) for v in (ox / p["w"], oy / p["h"], w * k / p["w"], h * k / p["h"])]}  # where the picture lies under the figure


def around(im, place):
    """Only the part of a picture that lies under the figure's page, for somebody who is small in it."""
    x, y, w, h = place
    a, b, c, d = -x / w * im.width, -y / h * im.height, (1 - x) / w * im.width, (1 - y) / h * im.height
    box = max(0, round(a)), max(0, round(b)), min(im.width, round(c)), min(im.height, round(d))
    return im.crop(box) if box[2] - box[0] > 20 and box[3] - box[1] > 20 else im


def across(tags, points, w=1, h=1):
    """Does this pose need a wide page? The tags say so: lying and the like is wide, standing and sitting are not. When they say neither, or it depends on where we look from, as with all fours, the figure tells"""
    from engine import LOW
    if store.level(", ".join(tags)):
        return True
    if any(store._UP.match(x) for x in tags) and not any(LOW.fullmatch(x) for x in tags):
        return False
    q = np.array([[x[0] * w, x[1] * h] for x in points if x])
    a, b = np.ptp(q, axis=0)
    return bool(a > b * 1.15)


EDGE = .97  # the picture keeps this little off the edge of the page
SMALL = .4  # somebody who would be smaller than this on the page is too small to draw: then the page shows the part around them


def whole(got, tags=()):
    """The figure and its picture (see read) on an upright or a wide page, by the tags, with all of the picture on it."""
    from engine import PAGE
    p, (x, y, w, h) = got["pose"], got["place"]
    iw, ih = w * p["w"], h * p["h"]  # the picture, in the measure of the page it is on now
    at = [None if not q else ((q[0] * p["w"] - x * p["w"]), (q[1] * p["h"] - y * p["h"])) for q in p["points"]]
    W, H = PAGE["landscape" if across(list(tags), p["points"], p["w"], p["h"]) else "portrait"]
    k = min(W / iw, H / ih) * EDGE
    ox, oy = (W - iw * k) / 2, (H - ih * k) / 2
    q = np.array([c for c in at if c])
    (a, b), (c, d) = q.min(0), q.max(0)
    fw, fh = max(c - a, 1) * 1.35, max(d - b, 1) * 1.37  # with the hair, the hands and the feet
    if max(fw * k / W, fh * k / H) < SMALL:
        k = min(W / fw, H / fh)
        ox, oy = W / 2 - (a + c) / 2 * k, H / 2 - (b + d - .08 * (d - b)) / 2 * k
    return {**got, "pose": {**p, "w": W, "h": H, "points": [None if not c else [round((c[0] * k + ox) / W, 4), round((c[1] * k + oy) / H, 4)] for c in at]},
            "place": [round(v, 4) for v in (ox / W, oy / H, iw * k / W, ih * k / H)]}


def rename(old, new):
    (_, a), (new, b) = _file(old), _file(new)
    if not os.path.isfile(a):
        raise store.Problem("That pose was not found.")
    if os.path.exists(b) and os.path.normcase(a) != os.path.normcase(b):
        raise store.Problem(f"There is already a pose called {new}.")
    os.replace(a, b)


def change(name, p):
    """Another figure or other tags for a saved pose."""
    f, p = _file(name)[1], check(p)
    if not os.path.isfile(f):
        raise store.Problem("That pose was not found.")
    if not p:
        raise store.Problem("There is no pose to save.")
    was = store.read_json(f, None) or {}
    store.write_json(f, {**p, **{k: was[k] for k in ("off", "hand") if was.get(k)}})


def inside(im):
    """The points of the figure, from 0 to 1 of this very picture. None if nobody can be read."""
    try:
        got = read(im)
    except store.Problem:
        return None
    x, y, w, h = got["place"]
    return [None if not q else [round((q[0] - x) / w, 4), round((q[1] - y) / h, 4)] for q in got["pose"]["points"]]


def fit(p, room=None):
    """The figure in the middle of the page shape that suits it, with room around it for hair, hands and feet. Also how it was scaled and moved. room: what has to be on the page too"""
    q = np.array([[x[0] * p["w"], x[1] * p["h"]] for x in p["points"] if x])
    (a, b), (c, d) = q.min(0), q.max(0)
    if room:
        a, b, c, d = min(a, room[0]), min(b, room[1]), max(c, room[2]), max(d, room[3])
    w, h = max(c - a, 1), max(d - b, 1)
    head = foot = 0
    if not room:
        head = h * .14 if p["points"][0] else h * .05  # the top of the head is above the highest point
        foot = h * .06  # and shoes are below the lowest
    W, H = size((w * 1.35, (h + head + foot) * 1.14))
    k = min(W / (w * 1.35), H / ((h + head + foot) * 1.14))
    ox, oy = W / 2 - (a + c) / 2 * k, H / 2 - (b - head + d + foot) / 2 * k
    return {**p, "w": W, "h": H, "points": [None if not x else [round((x[0] * p["w"] * k + ox) / W, 4), round((x[1] * p["h"] * k + oy) / H, 4)] for x in p["points"]]}, k, ox, oy


def size(shape):
    """The drawing size that is closest to this shape."""
    from engine import SIZES
    return min(SIZES.values(), key=lambda s: abs(np.log(s[0] / s[1] * shape[1] / shape[0])))


def onto(p, W, H):
    """The same figure, as large as it was drawn or as large as fits, in the middle of a page of another shape."""
    k = min(W / p["w"], H / p["h"])
    ox, oy = (W - p["w"] * k) / 2, (H - p["h"] * k) / 2
    return {**p, "w": W, "h": H, "points": [None if not x else [(x[0] * p["w"] * k + ox) / W, (x[1] * p["h"] * k + oy) / H] for x in p["points"]]}


def draw(p, W, H):
    """The stick figure as the engine wants to see it."""
    im, t = np.zeros((H, W, 3), np.uint8), max(4, round(max(W, H) / 1024 * 8))
    q = [None if not x else (x[0] * W, x[1] * H) for x in p["points"]]
    for (a, b), c in zip(LIMBS, COLOURS):
        if q[a] and q[b]:
            (x0, y0), (x1, y1) = q[a], q[b]
            poly = cv2.ellipse2Poly((round((x0 + x1) / 2), round((y0 + y1) / 2)), (max(1, round(np.hypot(x1 - x0, y1 - y0) / 2)), t), round(np.degrees(np.arctan2(y1 - y0, x1 - x0))), 0, 360, 1)
            cv2.fillConvexPoly(im, poly, [round(v * .6) for v in c], cv2.LINE_AA)
    for x, c in zip(q, COLOURS):
        if x:
            cv2.circle(im, (round(x[0]), round(x[1])), t, c, -1, cv2.LINE_AA)
    return Image.fromarray(im)


def here():
    """Is the part for poses installed?"""
    return os.path.isfile(os.path.join(store.ENGINE, "models", "controlnet", MODEL))


def put(g, j, folder):
    """Makes the first drawing of this sticker follow its pose."""
    p = j.get("pose")
    if not p or "13" not in g:
        return
    if not here():
        raise store.Problem("The model for poses is not here. Open Advanced, press Set up models, and tick Poses. Or take the pose off.")
    from engine import PAGE, SCENE
    if j.get("scene"):  # the same page as a scene without a pose
        PAGE = SCENE
    W, H = PAGE.get(j.get("shape")) or size((p["w"], p["h"]))
    if j.get("shape") in PAGE or abs(W / H * p["h"] / p["w"] - 1) > .01:  # drawn on a page of another shape: fitted, not stretched
        p = onto(p, W, H)
    name = j["id"] + "_pose.png"
    os.makedirs(folder, exist_ok=True)
    draw(p, W, H).save(os.path.join(folder, name))
    g["100"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": MODEL}}
    g["101"] = {"class_type": "LoadImage", "inputs": {"image": name}}
    g["102"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["10", 0], "negative": ["11", 0], "control_net": ["100", 0], "image": ["101", 0],
                                                                    "strength": p["strength"], "start_percent": 0.0, "end_percent": .85, "vae": ["3", 2]}}
    g["13"]["inputs"].update(positive=["102", 0], negative=["102", 1])
    # the page has the shape of the pose, and is not changed for another try
    g["12"] = {"class_type": "EmptyLatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}}
    g["13"]["inputs"]["extra_tries"] = 0


# ---------------------------------------------------------------- saved poses
def _file(name):
    name = " ".join(re.sub(r"[^\w +()-]+", " ", str(name or "")).split())[:40]
    if not name:
        raise store.Problem("Give the pose a name.")
    return name, os.path.join(DIR, name + ".json")


def weight():
    """How strongly pictures follow a saved pose, set in Advanced."""
    return min(1.1, max(.2, float(store.settings()["pose_weight"])))


def _levels():
    """{tag: the mildest rating that knows it}, from the words of the ratings and themes in Prompts. A theme is for every rating."""
    import rules
    out, order = {}, [x for x in store.RATINGS if x in store.ratings()]
    for name in store.themes():
        for man in (False, True):
            out.update({rules.same(x): 0 for g in rules.rules("theme", name, man).values() for x in g["terms"]})
    for n, name in enumerate(order):
        for man in (False, True):
            for g in rules.rules("rating", name, man).values():
                for x in g["terms"]:
                    out.setdefault(rules.same(x), n)
    return out


def suits(tags, levels=None):
    """The ratings that a pose with these tags goes with: the mildest one that knows all of them, and those above it.
    A tag that no list has says nothing, unless it is plainly not for PG and PG13."""
    import pick
    import read
    import rules
    levels, order, need = _levels() if levels is None and tags else levels or {}, [x for x in store.RATINGS if x in store.ratings()], 0
    for x in map(pick.bare, tags or []):
        need = max(need, levels.get(rules.same(x), 0), 2 if read.SPICY.search(x) else 0)
    return [x for x in store.ratings() if x not in order or order.index(x) >= need]


def stricter(tags, left, levels=None):
    """The ratings for a pose when something else in its picture is only for R and 18+, while its own tags would allow more. None: the tags decide."""
    now, whole_ = (set(suits(x, levels)) for x in (list(tags), [*tags, *left]))
    return [x for x in store.ratings() if x in whole_] if "nsfw" in now and "nsfw" not in whole_ else None


def saved(at=None):
    """The poses of the person. Those that came with the app are not among them: see defaults. auto: the ratings come from the tags, and nobody chose them"""
    levels = _levels() if at is None and os.path.isdir(DIR) and os.listdir(DIR) else {}
    out, s, at = [], weight(), at or DIR
    for f in sorted(os.listdir(at), key=lambda f: [int(x) if x.isdigit() else x for x in re.split(r"([0-9]+)", f[:-5].lower())]) if os.path.isdir(at) else []:
        if f.endswith(".json"):
            p = store.read_json(os.path.join(at, f), None)
            if p:
                off, hand = p.pop("off", None) or [], p.pop("hand", False)
                auto = at == DIR and not off and not hand
                out.append({"name": f[:-5], "pose": {**p, "strength": s}, "auto": auto, "ratings": suits(p.get("tags"), levels) if auto else [x for x in store.ratings() if x not in off]})
    return out


def defaults():
    """The poses for pictures where nobody chose one. They come with the app, and can't be changed or chosen. On the computer
    where they are made (published.here) they are the saved ones."""
    import published
    if published.here():
        return saved()
    now = store.read_json(os.path.join(published.DEFAULTS, "poses.json"), None)  # a new version is put over an old one, so poses of before can still be there
    return [x for x in saved(os.path.join(published.DEFAULTS, "poses")) if now is None or x["name"] in now]


_dealt = set()  # what was used lately, so that all of them get a turn


def _shape(p):
    """The figure around its middle, at one size, to compare it with others"""
    w, h = p.get("w") or 864, p.get("h") or 1152
    q = [(x[0] * w, x[1] * h) if x else None for x in p["points"][:14]]
    there = [x for x in q if x]
    if not there:
        return []
    mx, my = (sum(x[k] for x in there) / len(there) for k in (0, 1))
    size = max(max(abs(x - mx), abs(y - my)) for x, y in there) or 1
    return [((x[0] - mx) / size, (x[1] - my) / size) if x else None for x in q]


def _alike(a, b):
    """Two poses that look the same in a picture. a, b: from _shape"""
    both = [(x, y) for x, y in zip(a, b) if x and y]
    return len(both) >= 8 and sum(abs(x[k] - y[k]) for x, y in both for k in (0, 1)) / len(both) / 2 < .05


PREFER = .9  # in so many pictures the pose is one that goes with the rating, when there are any


def _wanted(rating, man):
    """What the lists of a rating say about poses and arms: {tag: how often}. 0 = never, also for the views. Which views it likes says little: most poses look at the viewer"""
    import rules
    if rating not in store.ratings():
        return {}
    g = rules.rules("rating", rating, man)
    return {rules.same(x): g[k]["rare"] if v == rules.RARELY else rules.SHARE[v] for k in ("views", "arms", "poses") if g[k]["on"] for x, v in g[k]["terms"].items() if k != "views" or v == rules.NEVER}


LIKED = 1.2  # what it is worth that a pose goes with the rating, next to pick.WORTH
CLOSE = .5  # poses that go with the prompt almost as well as the best one are as good


class Turns:
    """Deals out poses (rows) for pictures that are made together: every pose once, and only then again. One that looks like a pose that was dealt
    already comes after the others. used: the names that are taken from the start"""
    def __init__(self, rows, used=()):
        self.rows, self.shapes = rows, {x["name"]: _shape(x["pose"]) for x in rows}
        self.times, self.near, self.lists = dict.fromkeys(self.shapes, 0), set(), {}
        for name in used:
            self.take(name)

    def take(self, name):
        if name in self.times:
            self.times[name] += 1
            self.near |= {x for x, s in self.shapes.items() if _alike(s, self.shapes[name])}

    def fitting(self, rows, rating, man=False):
        """({what: the poses with it}, {what: how often}, the poses that the rating never wants). what: a tag from the lists of the rating, or '' for a pose
        that is not for milder ratings. These are up to half of the pictures. A tag that few poses have counts less, so that the same ones don't come back all the time"""
        import pick
        import rules
        if (rating, man) not in self.lists:
            self.lists[rating, man] = _wanted(rating, man)
        want, by, odds, never = self.lists[rating, man], {}, {}, []
        mild = {"nsfw": {"sfw"}, "nsfw+": {"sfw", "nsfw"}, "nsfw++": {"sfw", "nsfw"}}.get(rating, set())
        for x in rows:
            tags = [t for t in (rules.same(pick.bare(y)) for y in x["pose"].get("tags") or []) if t in want]
            if any(not want[t] for t in tags):
                never.append(x)
                continue
            for t in tags:
                by.setdefault(t, []).append(x)
                odds[t] = min(want[t], .05 * len(by[t]))
            if mild & set(store.ratings()) and not mild & set(x["ratings"]):
                by.setdefault("", []).append(x)
        if "" in by:
            part = min(.5, len(by[""]) / 40)
            odds[""] = part / (1 - part) * (sum(odds.values()) or 1)
        return by, odds, never

    def able(self, rating):
        """A function that says whether somebody can do this in one of the poses for the rating"""
        import pick
        tags = [x["pose"].get("tags") or [] for x in self.rows if rating in x["ratings"]]
        return lambda x: not tags or any(not pick.clash(x, t) for t in tags)

    def deal(self, rating, but=None, man=False, prompt=""):
        """The pose that goes best with the prompt: how they stand, what their hands do, where we look from. Among those that go equally well, one with
        tags from the lists of the rating, as often as the lists say, otherwise at random. None when there is none for this rating.
        but: the name of the one it has now"""
        rows = [x for x in self.rows if rating in x["ratings"] and x["name"] != but]
        if not rows:
            return None
        least = min(self.times[x["name"]] for x in rows)
        rows = [x for x in rows if self.times[x["name"]] == least]
        by, odds, never = self.fitting(rows, rating, man)
        rows = [x for x in rows if x not in never] or rows
        import pick
        acts = [x for x in pick.words(prompt) if pick.clash(x, ["standing", "arms up"]) or pick.clash(x, ["sitting"])]  # what does not go with every pose
        if acts:
            able = [x for x in rows if not any(pick.clash(a, x["pose"].get("tags") or []) for a in acts)]
            rows = able or rows
            by = {t: some for t, xs in by.items() if (some := [x for x in xs if x in able])} if able else by
        rows = [x for x in rows if x["name"] not in self.near] or rows
        liked = {x["name"] for x in by[random.choices(list(by), [odds[t] for t in by])[0]]} if by and random.random() < PREFER else set()
        asked = pick.stance(prompt)
        much = {x["name"]: pick.fits(asked, x["pose"].get("tags") or []) + LIKED * (x["name"] in liked) for x in rows}
        best = max(much.values())
        rows = [x for x in rows if much[x["name"]] > best - CLOSE]
        left = [x for x in rows if x["name"] not in _dealt]  # what earlier pictures did not have comes first
        if not left:
            _dealt.difference_update(x["name"] for x in rows)
            left = rows
        x = random.choice(left)
        _dealt.add(x["name"])
        self.take(x["name"])
        return {**check(x["pose"]), "name": x["name"]}


def allow(names, ratings, auto=False):
    """For which ratings the app may choose these poses by itself. auto: the ones that go with their tags"""
    files = [_file(x)[1] for x in names]
    if not all(os.path.isfile(f) for f in files):
        raise store.Problem("That pose was not found.")
    for f in files:
        p = store.read_json(f, None)
        if p:
            p.pop("off", None)
            p.pop("hand", None)
            if not auto:
                p.update(by_hand(ratings))
            store.write_json(f, p)


def keep(name, p, ratings=None):
    """ratings: the ones the person chose; None: they come from the tags"""
    name, f = _file(name)
    if os.path.exists(f):
        raise store.Problem(f"There is already a pose called {name}.")
    p = check(p)
    if not p:
        raise store.Problem("There is no pose to save.")
    store.write_json(f, {**p, **by_hand(ratings)})


def by_hand(ratings):
    return {"off": [x for x in store.ratings() if x not in ratings], "hand": True} if isinstance(ratings, list) else {}


def keep_all(rows):
    """Saves many poses. A name that is there already gets a number."""
    rows = [(_file(r.get("name") or "Pose")[0], check(r.get("pose")), r.get("ratings")) for r in rows]  # everything is checked before the first one is saved
    if not rows or not all(p for _, p, _ in rows):
        raise store.Problem("There is no pose to save.")
    used = {x["name"].lower() for x in saved()}
    for name, p, on in rows:
        new, n = name, 1
        while new.lower() in used:
            n += 1
            new = f"{name[:40 - len(str(n)) - 1].strip()} {n}"
        used.add(new.lower())
        keep(new, p, on)
    return len(rows)


def drop(name):
    f = _file(name)[1]
    if not os.path.isfile(f):
        raise store.Problem("That pose was not found.")
    d = os.path.join(store.DATA, "removed", "_poses")
    os.makedirs(d, exist_ok=True)
    os.replace(f, os.path.join(d, os.path.basename(f)))
