"""Backs exactly behind the cards.

A printer never puts the second side of a sheet where the first one is: it is moved, turned a little, and often a little larger or smaller. That is nearly the same for every sheet,
so it can be measured once. The test sheet is printed on both sides and cut like the cards. On the back of two of its cards there are bars that start at another distance from the edge
each. The last bar that still touches the edge says how far off the cut is, for the printer, Design Space and the machine together. Every sheet of backs is then drawn the other way."""
import numpy as np
from PIL import Image, ImageDraw

DOTS = 300 / 25.4  # in a millimetre
MOST = 6  # mm. More than that is not the printer
INK, SOFT = (30, 30, 40), (120, 120, 135)


def pair(boxes):
    """The two cards that are furthest from each other: what is a little turned shows best there"""
    mid = [((a + c) / 2, (b + d) / 2) for a, b, c, d in boxes]
    if len(mid) < 2:
        return [0]
    return list(max(((i, j) for i in range(len(mid)) for j in range(i + 1, len(mid))), key=lambda x: np.hypot(mid[x[0]][0] - mid[x[1]][0], mid[x[0]][1] - mid[x[1]][1])))


def steps(sheet):
    """The numbers beside the bars, in mm. The first sheet finds it, the next ones are finer"""
    return [round(k * .5, 1) for k in range(-8, 9)] if sheet < 2 else [round(k * .2, 1) for k in range(-8, 9)]


# ---------------------------------------------------------------- the correction: z -> a * z + b, with z = x + iy in mm from the middle of the page
def _numbers(fix):
    a, b, c, d = fix or (1, 0, 0, 0)
    return complex(a, b), complex(c, d)


def learn(fix, boxes, read, page):
    """The next correction, from what was read on a sheet that was printed with this one. boxes: the two cards on the back, in dots. read: [from the left, from the top] in mm for each"""
    where = lambda x, y: ((x - page[0] / 2) / DOTS, (y - page[1] / 2) / DOTS)
    if len(boxes) == 1:
        a, b = 1, complex(*read[0])
    else:
        rows, want = [], []
        for (l, t, r, b_), (dx, dy) in zip(boxes, read):  # moved, larger, turned: dx = m + larger * x - turned * y, dy = n + larger * y + turned * x
            x, y = where(l, (t + b_) / 2)
            rows.append([1, 0, x, -y])
            x, y = where((l + r) / 2, t)
            rows.append([0, 1, y, x])
            want += [dx, dy]
        m, n, larger, turned = np.linalg.lstsq(np.array(rows, float), np.array(want, float), rcond=None)[0]
        if abs(larger) > .03 or abs(turned) > .04:
            return None  # nothing that a printer does
        a, b = complex(1 + larger, turned), complex(m, n)
    a0, b0 = _numbers(fix)
    a, b = a0 * a, a0 * b + b0  # what was measured was printed with the old correction already
    return [round(float(x), 6) for x in (a.real, a.imag, b.real, b.imag)]


def moved(im, fix):
    """A page with the correction in it"""
    a, b = _numbers(fix)
    if a == 1 and b == 0:
        return im
    cx, cy, b, back = im.width / 2, im.height / 2, b * DOTS, 1 / a
    e = complex(cx, cy) - back * (complex(cx, cy) + b)
    return im.transform(im.size, Image.AFFINE, (back.real, -back.imag, e.real, back.imag, back.real, e.imag), Image.BICUBIC, fillcolor="white")


# ---------------------------------------------------------------- the test sheet
def _bars(d, box, sheet, font, letter):
    """The bars on the back of one card, along its left and its top edge"""
    l, t, r, b = box
    w, h, mm, all_ = r - l, b - t, lambda v: v * DOTS, steps(sheet)
    wide = w > h
    y0, y1 = (t + mm(4), b - mm(4)) if wide else (t + mm(23), b - mm(4))  # along the longer side they start where the others end
    x0, x1 = (l + mm(26), r - mm(4)) if wide else (l + mm(4), r - mm(4))
    small = font(27)
    for i, v in enumerate(all_):
        text, thick = f"{v:+g}" if v else "0", 4 if v else 7
        y = y0 + (i + .5) * (y1 - y0) / len(all_)
        d.rectangle((l + mm(v), y - thick, l + mm(12), y + thick), fill=INK if v else (200, 28, 44))
        d.text((l + mm(12.8), y), text, font=small, fill=INK, anchor="lm")
        x, long = x0 + (i + .5) * (x1 - x0) / len(all_), 11 + 3 * (i % 2)
        d.rectangle((x - thick, t + mm(v), x + thick, t + mm(long)), fill=INK if v else (200, 28, 44))
        d.text((x, t + mm(long + .8)), text, font=small, fill=INK, anchor="mt")
    x, y = (l + r) / 2 + mm(9), (t + b) / 2 + mm(9)
    d.text((x, y), letter, font=font(190), fill=INK, anchor="mm")
    d.text((x, y + mm(10)), f"Test sheet {sheet}, back", font=font(30), fill=SOFT, anchor="mm")


def sheet_back(page, boxes, sheet, font):
    """The back of the test sheet, without a correction. boxes: where the cards are on it, in dots"""
    im = Image.new("RGB", page, "white")
    d = ImageDraw.Draw(im)
    for i, letter in zip(pair(boxes), "AB"):
        _bars(d, boxes[i], sheet, font, letter)
    return im


def example(font):
    """What to look for, on a card that is cut 1 mm too far to the right and 0.5 mm too high"""
    w, h, mm = 1039, 744, DOTS
    im = Image.new("RGB", (w + 200, h + 200), "white")
    _bars(ImageDraw.Draw(im), (100, 100, 100 + w, 100 + h), 1, font, "A")
    x, y = round(100 + 1 * mm), round(100 - .5 * mm)
    card, out = im.crop((x, y, x + round(56 * mm), y + round(46 * mm))), Image.new("RGB", (round(60 * mm), round(50 * mm)), (92, 122, 150))
    out.paste(card, (round(4 * mm), round(4 * mm)))
    return out
