"""Is a white patch in a cut-out character a piece of the page, or white cloth, shine or teeth?
The model that cuts characters out sees the whole picture at once, and a small gap is only a few dots then. Here it looks again from close by, twice.
When both looks say that it is page, it goes. When they don't agree a third look decides, and then a drawn line has to run all around the patch."""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import store

FILE = os.path.join(store.ENGINE, "models", "rembg", "isnet-anime.onnx")
MOST = 24  # patches in one picture, the largest first


def here():
    return os.path.isfile(FILE)


def _reader():
    import onnxruntime as ort
    o = ort.SessionOptions()
    o.intra_op_num_threads = max(2, min(14, (os.cpu_count() or 4) - 2))  # two are left for the window and the graphics card, which may be drawing
    o.enable_cpu_mem_arena = False  # its memory goes back when it is done
    return ort.InferenceSession(FILE, o, providers=["CPUExecutionProvider"])


def _figure(model, rgb):
    """How much each dot belongs to the character, 0 to 1. rgb: a square"""
    x = np.asarray(Image.fromarray(rgb).resize((1024, 1024), Image.BICUBIC), np.float32) / 255
    x = (x - np.array([.485, .456, .406], np.float32)).transpose(2, 0, 1)[None]
    got = model.run(None, {model.get_inputs()[0].name: x})[0][0, 0]
    return np.asarray(Image.fromarray(got).resize(rgb.shape[1::-1], Image.BILINEAR))


class Looks:
    """Views of parts of the picture. Patches that are near each other share one."""
    def __init__(self, page, model):
        self.page, self.model, self.had = page, model, []

    def at(self, x, y, m):
        """The view around a point, m dots to each side. -> (map, its left, its top)"""
        for size, cx, cy, got in self.had:
            if size == m and max(abs(cx - x), abs(cy - y)) < m * .4:
                return got
        h, w = self.page.shape[:2]
        l, t = max(0, x - m), max(0, y - m)
        part = self.page[t:min(h, y + m), l:min(w, x + m)]
        square = np.full((max(part.shape[:2]),) * 2 + (3,), 255, np.uint8)
        square[:part.shape[0], :part.shape[1]] = part
        got = _figure(self.model, square), l, t
        self.had.append((m, x, y, got))
        return got


def judge(views, line):
    """views(i): how much the patch is part of the character in look i. -> is it page?"""
    a = views(0)
    if a >= .97:  # clearly part of the character
        return False
    b = views(1)
    if max(a, b) < .5:
        return line >= .9 or line >= .6 and views(2) < .3
    if min(a, b) >= .25 or line < .95:
        return False
    return views(2) < .5


def find(im, model=None):
    """-> the mask of the patches that are page, or None"""
    px = np.asarray(im.convert("RGBA"))
    alpha = px[..., 3]
    if alpha.min() > 250 or not (model or here()):  # not cut out
        return None
    u, rgb = max(alpha.shape) / 2400, px[..., :3].astype(np.int16)
    low, high = rgb.min(-1), rgb.max(-1)
    lab, n = ndi.label((low >= 244) & (alpha > 200))
    if not n:
        return None
    size, places, body = np.bincount(lab.ravel()), ndi.find_objects(lab), (alpha > 200).sum()
    fit = [k for k in np.argsort(-size[1:], kind="stable") + 1 if 60 * u * u <= size[k] <= body * .02]
    r, lum, todo = round(14 * u) + 2, rgb.mean(-1), []
    for k in fit:  # shine on skin and folds of cloth have no line around them: no need to look at those
        sy, sx = places[k - 1]
        part = np.s_[max(0, sy.start - r):sy.stop + r, max(0, sx.start - r):sx.stop + r]
        me = lab[part] == k
        edge = me & ~ndi.binary_erosion(me)
        dark = ndi.minimum_filter(np.where(me, 255, np.where(alpha[part] > 128, lum[part], 0)), size=2 * max(2, round(5 * u)) + 1)[edge]
        line = (dark < 120).mean()
        if line >= .6:
            todo.append((k, part, me, line, (sx.start + sx.stop) // 2, (sy.start + sy.stop) // 2, max(sx.stop - sx.start, sy.stop - sy.start)))
    if not todo:
        return None
    a = alpha[..., None] / 255
    looks, out = Looks((px[..., :3] * a + 255 * (1 - a)).round().astype(np.uint8), model or _reader()), np.zeros(alpha.shape, bool)
    for k, part, me, line, x, y, e in todo[:MOST]:
        def view(i):
            m = round(max((300, 600, 430)[i] * u, e * (1.6, 3, 2.2)[i]))
            got, l, t = looks.at(x, y, m)
            sy, sx = places[k - 1]
            own = lab[max(t, sy.start):sy.stop, max(l, sx.start):sx.stop] == k
            seen = got[max(t, sy.start) - t:sy.stop - t, max(l, sx.start) - l:sx.stop - l]
            own = own[:seen.shape[0], :seen.shape[1]]
            return float(seen[own].mean()) if own.any() else 1.0
        if judge(view, line):
            soft = ndi.binary_propagation(me, mask=(low[part] >= 222) & (high[part] - low[part] < 26) & (alpha[part] > 128))  # a little darker towards the line
            if soft.sum() > me.sum() * (4 if max(view(0), view(1)) < .25 else 1.8):  # a light part of something larger, and half of it would stay
                continue
            out[part] |= soft
    return out if out.any() else None
