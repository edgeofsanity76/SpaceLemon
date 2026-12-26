"""Finds faces, eyes, hands and other parts for the detailers.
One look at the whole picture, made small, misses hands and eyes of a few pixels. So every model looks several times: at the whole picture in two sizes,
at pieces of it from close by, and in a mirror. What is seen more than once, or very clearly once, counts.
When nothing is found, StudioTurn looks once more with the picture upside down."""
import numpy as np
from PIL import Image, ImageOps

CLEAR = .6  # seen so clearly that once is enough
MOST = 8  # parts in one picture
TURNED = 100  # number of the first look at a turned picture


def _over(a, b):
    """How much two boxes lie on each other: 1 when one is inside the other."""
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    return 0.0 if w <= 0 or h <= 0 else w * h / max(1e-6, min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])))


def _pieces(w, h, part=.72):
    """Squares that cover the picture and overlap, so nothing is only seen cut in two."""
    side = max(256, int(min(w, h) * part))
    def at(n):
        k = 1 if n <= side else int(np.ceil((n - side) / (side * .6))) + 1
        return [0] if k == 1 else [round(i * (n - side) / (k - 1)) for i in range(k)]
    return [(x, y, min(w, x + side), min(h, y + side)) for y in at(h) for x in at(w)]


def _looks(model, pictures, size, low):
    """[(how sure, box, name)] for each picture"""
    out = []
    for r in model.predict(pictures, conf=low, imgsz=size, verbose=False):
        out.append([(c, tuple(b), r.names[int(k)]) for c, b, k in zip(r.boxes.conf.tolist(), r.boxes.xyxy.tolist(), r.boxes.cls.tolist())])
    return out


def _mirrored(found, w):
    return [(c, (w - b[2], b[1], w - b[0], b[3]), n) for c, b, n in found]


WHOLE = ((640, False), (1024, False), (1024, True))  # size of the look, and in a mirror?
FACE = ((320, False), (320, True), (640, False), (640, True))  # for eyes, in a face from close by


def see(model, pil, low, whole=WHOLE, close=True):
    """Everything the model sees in all looks: [(how sure, box in pixels, name, number of the look)]"""
    w, h = pil.size
    seen, k = [], 0
    for size, flip in whole:
        got = _looks(model, [ImageOps.mirror(pil) if flip else pil], size, low)[0]
        seen += [(*x, k) for x in (_mirrored(got, w) if flip else got)]
        k += 1
    if close:
        at = _pieces(w, h)
        crops = [pil.crop(x) for x in at]
        for flip in (False, True):
            for (x0, y0, x1, y1), got in zip(at, _looks(model, [ImageOps.mirror(c) for c in crops] if flip else crops, 640, low)):
                edge = .01 * (x1 - x0)
                for c, b, n in _mirrored(got, x1 - x0) if flip else got:
                    cut = b[0] < edge and x0 > 0 or b[1] < edge and y0 > 0 or b[2] > x1 - x0 - edge and x1 < w or b[3] > y1 - y0 - edge and y1 < h
                    if not cut:  # what runs off a piece is seen whole in the next one
                        seen.append((c, (b[0] + x0, b[1] + y0, b[2] + x0, b[3] + y0), n, k))
                k += 1
    return seen


def agree(seen, threshold, votes=2):
    """The looks put together: [(how sure, box, name)], the surest first."""
    groups = []
    for x in sorted(seen, key=lambda x: -x[0]):
        g = next((g for g in groups if _over(g[0][1], x[1]) > .55), None)
        if g is None:
            groups.append([x])
        elif x[3] not in {y[3] for y in g}:  # one vote for each look
            g.append(x)
    out = []
    for g in groups:
        best = g[0][0]
        if best < threshold or best < CLEAR and sum(x[0] >= threshold * .6 for x in g) < votes:
            continue
        if not any(x[3] < len(WHOLE) or x[3] >= TURNED for x in g):  # only seen from close by, where a shoe can look like a hand
            continue
        size = (g[0][1][2] - g[0][1][0]) * (g[0][1][3] - g[0][1][1])
        top = [x for x in g if x[0] >= .6 * best and .6 < (x[1][2] - x[1][0]) * (x[1][3] - x[1][1]) / max(1, size) < 1.6]  # the average of the strong looks is a steadier box
        s = sum(x[0] for x in top)
        out.append((best, tuple(sum(x[0] * x[1][i] for x in top) / s for i in range(4)), g[0][2]))
    return sorted(out, reverse=True)[:MOST]


def turned(model, pil, threshold):
    """Somebody who lies down: the face is looked for in the picture turned to either side."""
    w, h = pil.size
    seen = []
    for k, (how, back) in enumerate(((Image.ROTATE_90, lambda b: (w - b[3], b[0], w - b[1], b[2])), (Image.ROTATE_270, lambda b: (b[1], h - b[2], b[3], h - b[0])))):
        for n, size in enumerate((640, 1024)):
            seen += [(c, back(b), name, TURNED + 2 * k + n) for c, b, name in _looks(model, [pil.transpose(how)], size, threshold * .5)[0]]
    return agree(seen, threshold)


def her_face(faces, eyes, pil, found):
    """In a couple only one is detailed: the one with clear eyes, or else the larger face."""
    if len(found) < 2:
        return found[:1]
    wide = max(b[2] - b[0] for _, b, _ in found)
    def worth(x):
        c, b, _ = x
        g = .1 * (b[2] - b[0])
        got = _looks(eyes, [pil.crop((int(max(0, b[0] - g)), int(max(0, b[1] - g)), int(min(pil.width, b[2] + g)), int(min(pil.height, b[3] + g))))], 640, .1)[0]
        return sum(sorted((y[0] for y in got), reverse=True)[:2]) + (b[2] - b[0]) / wide + c
    return [max(found, key=worth)]


def find(part, model, faces, pil, threshold):
    """[(how sure, box, name)]. part: face or eyes (of one person), faces (of everybody), or anything else"""
    if part == "eyes":
        f = her_face(faces, model, pil, faces_of(faces, pil, .3))
        if f:  # a face from close by: eyes are large there
            _, b, _ = f[0]
            g = .25 * (b[2] - b[0])
            x0, y0, x1, y1 = (int(v) for v in (max(0, b[0] - g), max(0, b[1] - g), min(pil.width, b[2] + g), min(pil.height, b[3] + g)))
            seen = [(c, (e[0] + x0, e[1] + y0, e[2] + x0, e[3] + y0), n, k) for c, e, n, k in see(model, pil.crop((x0, y0, x1, y1)), threshold * .5, FACE, False)]
            seen += [(c, e, n, k + TURNED) for c, e, n, k in see(model, pil, threshold * .5, close=False) if b[0] < (e[0] + e[2]) / 2 < b[2] and b[1] < (e[1] + e[3]) / 2 < b[3]]
            return agree(seen, threshold)[:2]
        return agree(see(model, pil, threshold * .5), threshold)[:2]
    if part == "face":
        return her_face(model, faces, pil, faces_of(model, pil, threshold))
    if part == "faces":  # of everybody
        return faces_of(model, pil, threshold)
    return agree(see(model, pil, threshold * .5), threshold, 3)


def faces_of(model, pil, threshold):
    return agree(see(model, pil, threshold * .5), threshold) or turned(model, pil, threshold)


def picture(image):
    return Image.fromarray((image[0, :, :, :3].clamp(0, 1).cpu().numpy() * 255).round().astype(np.uint8))


def upside_down(part, model, faces, pil, threshold):
    """Another look with the picture turned by 180 degrees. -> (what is found, where it is in the turned picture; is the head upside down too?).
    A hand can be missed in somebody who stands. Then only the look is turned. When the head is upside down, the repair has to be done in the turned picture as well."""
    other = pil.transpose(Image.ROTATE_180)
    found = find(part, model, faces, other, threshold)
    if not found:
        return [], False
    if part in ("face", "faces"):  # no face was found the right way up
        return found, True
    if part == "eyes":  # a face is often found either way up, eyes are not: they say how the head is
        return found, found[0][0] >= CLEAR
    return found, faces is not None and not faces_of(faces, pil, .3) and bool(faces_of(faces, other, .3))


class Detector:
    kept = None  # (picture, threshold, what is in it), when StudioTurn looked already

    def __init__(self, part, model, other):
        self.part, self.model, self.other = part, model, other

    def look(self, image, threshold):
        """[(how sure, box, name)]"""
        kept, self.kept = self.kept, None
        if kept and kept[1] == threshold and kept[0].shape == image.shape and bool((kept[0] == image).all()):
            return kept[2]
        found = find(self.part, self.model, self.other, picture(image), threshold)
        print(f"[Detailer] {self.part}: " + (", ".join(f"{c:.2f}" for c, _, _ in found) or "not found"))
        return found

    def turn(self, image, threshold):
        """-> (the picture to repair, is it upside down?)"""
        found, h, w = self.look(image, threshold), *image.shape[1:3]
        if not found:
            found, down = upside_down(self.part, self.model, self.other, picture(image), threshold)
            print(f"[Detailer] {self.part}, upside down: " + (", ".join(f"{c:.2f}" for c, _, _ in found) or "not found"))
            if down:
                image = image.flip((1, 2))
                self.kept = image, threshold, found
                return image, True
            found = [(c, (w - b[2], h - b[3], w - b[0], h - b[1]), n) for c, b, n in found]
        self.kept = image, threshold, found
        return image, False

    def setAux(self, x):
        pass

    def detect(self, image, threshold, dilation, crop_factor, drop_size=1, detailer_hook=None):
        from impact import utils
        from impact.core import SEG
        h, w = image.shape[1:3]
        items = []
        if threshold < 1:
            for c, box, name in self.look(image, threshold):
                x0, y0, x1, y1 = (int(round(min(max(v, 0), m))) for v, m in zip(box, (w, h, w, h)))
                if min(x1 - x0, y1 - y0) <= max(1, drop_size):
                    continue
                grow, mask = max(0, int(dilation)), np.zeros((h, w), np.float32)
                mask[max(0, y0 - grow):y1 + grow, max(0, x0 - grow):x1 + grow] = 1
                box = (x0, y0, x1, y1)
                room = utils.make_crop_region(w, h, box, crop_factor)
                if detailer_hook is not None:
                    room = detailer_hook.post_crop_region(w, h, box, room)
                items.append(SEG(utils.crop_image(image, room), utils.crop_ndarray2(mask, room), np.float32(c), room, np.array(box, np.float32), name, None))
        segs = (h, w), items
        return detailer_hook.post_detection(segs) if detailer_hook is not None and hasattr(detailer_hook, "post_detection") else segs


class StudioDetector:
    RETURN_TYPES, FUNCTION, CATEGORY = ("BBOX_DETECTOR",), "run", "studio"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("STRING", {"default": "bbox/face_yolov8m.pt"}), "part": ("STRING", {"default": "part"})}, "optional": {"other": ("STRING", {"default": ""})}}

    def run(self, model, part, other=""):
        import nodes
        give = nodes.NODE_CLASS_MAPPINGS["UltralyticsDetectorProvider"]
        load = lambda x: getattr(give(), give.FUNCTION)(x)[0].bbox_model
        return (Detector(part, load(model), load(other) if other else None),)


class StudioTurn:
    """The picture for a detailer: upside down when its part can only be found that way, because the head is"""
    RETURN_TYPES, RETURN_NAMES, FUNCTION, CATEGORY = ("IMAGE", "BOOLEAN"), ("image", "upright"), "run", "studio"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"image": ("IMAGE",), "bbox_detector": ("BBOX_DETECTOR",), "threshold": ("FLOAT", {"default": .25, "min": 0.0, "max": 1.0, "step": .01})}}

    def run(self, image, bbox_detector, threshold):
        if len(image) != 1 or threshold >= 1:
            return image, True
        image, down = bbox_detector.turn(image, threshold)
        return image, not down


class StudioTurnBack:
    RETURN_TYPES, FUNCTION, CATEGORY = ("IMAGE",), "run", "studio"

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"image": ("IMAGE",), "upright": ("BOOLEAN", {"default": True})}}

    def run(self, image, upright):
        return (image if upright else image.flip((1, 2)),)


NODE_CLASS_MAPPINGS = {"StudioDetector": StudioDetector, "StudioTurn": StudioTurn, "StudioTurnBack": StudioTurnBack}
