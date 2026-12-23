"""The flags of countries, drawn small for bios and cards. All of them are 3 by 2; coats of arms are simplified."""
import math
from functools import lru_cache

from PIL import Image, ImageDraw

import names
import work

W, H = 360, 240  # drawn large, and made smaller when used
R, B, G, Y, K, O, S = "#c8102e", "#012169", "#00843d", "#ffcd00", "#111111", "#ff7900", "#ffffff"


def _new(c=S):
    im = Image.new("RGB", (W, H), c)
    return im, ImageDraw.Draw(im)


def across(*rows):
    """Bands from top to bottom: colours, or (colour, how high)"""
    rows = [x if isinstance(x, tuple) else (x, 1) for x in rows]
    im, d = _new()
    at, all_ = 0, sum(x for _, x in rows)
    for c, n in rows:
        d.rectangle((0, H * at / all_, W, H * (at + n) / all_), fill=c)
        at += n
    return im, d


def down(*rows):
    """Bands from left to right"""
    rows = [x if isinstance(x, tuple) else (x, 1) for x in rows]
    im, d = _new()
    at, all_ = 0, sum(x for _, x in rows)
    for c, n in rows:
        d.rectangle((W * at / all_, 0, W * (at + n) / all_, H), fill=c)
        at += n
    return im, d


def star(d, x, y, r, c, n=5, inner=.38, turn=0):
    d.polygon([(x + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / n + turn), y - (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / n + turn)) for i in range(2 * n)], fill=c)


def ball(d, x, y, r, c):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c)


def nordic(back, cross, inner=None):
    im, d = _new(back)
    for c, t in ((cross, 26 if inner else 22), (inner, 13)):
        if c:
            d.rectangle((130 - t, 0, 130 + t, H), fill=c)
            d.rectangle((0, H / 2 - t, W, H / 2 + t), fill=c)
    return im, d


def england():
    im, d = _new()
    d.rectangle((W / 2 - 24, 0, W / 2 + 24, H), fill=R)
    d.rectangle((0, H / 2 - 24, W, H / 2 + 24), fill=R)
    return im, d


def scotland():
    im, d = _new("#005eb8")
    for a, b in (((-20, -13), (W + 20, H + 13)), ((-20, H + 13), (W + 20, -13))):
        d.line((*a, *b), fill=S, width=46)
    return im, d


def union():
    im, d = _new(B)
    for a, b in (((-20, -13), (W + 20, H + 13)), ((-20, H + 13), (W + 20, -13))):
        d.line((*a, *b), fill=S, width=48)
        d.line((*a, *b), fill=R, width=17)
    d.rectangle((W / 2 - 40, 0, W / 2 + 40, H), fill=S)
    d.rectangle((0, H / 2 - 40, W, H / 2 + 40), fill=S)
    d.rectangle((W / 2 - 24, 0, W / 2 + 24, H), fill=R)
    d.rectangle((0, H / 2 - 24, W, H / 2 + 24), fill=R)
    return im, d


def wales():
    im, d = across(S, "#00ab39")
    d.polygon([(82, 120), (96, 92), (120, 84), (112, 70), (134, 74), (150, 92), (146, 106), (170, 98), (182, 52), (200, 84), (226, 54), (232, 92), (262, 88), (244, 118), (268, 134), (292, 116), (286, 98), (312, 108), (300, 138), (276, 156),
               (262, 154), (270, 184), (288, 196), (252, 198), (238, 162), (196, 160), (204, 190), (218, 202), (182, 200), (172, 158), (150, 146), (124, 164), (98, 160), (118, 142), (126, 122), (104, 118)], fill="#d30731")
    return im, d


def corner(back):
    im, d = _new(back)
    im.paste(union()[0].resize((W // 2, H // 2), Image.LANCZOS), (0, 0))
    return im, d


def australia():
    im, d = corner(B)
    star(d, 90, 184, 36, S, 7, .45)
    for x, y, r in ((270, 38, 17), (228, 104, 17), (270, 204, 17), (312, 88, 17)):
        star(d, x, y, r, S, 7, .45)
    star(d, 290, 130, 9, S)
    return im, d


def new_zealand():
    im, d = corner(B)
    for x, y, r in ((270, 46, 19), (230, 102, 19), (270, 196, 23), (310, 92, 17)):
        star(d, x, y, r + 6, S)
        star(d, x, y, r - 1, R)
    return im, d


def usa():
    im, d = across(*(("#b22234", S) * 7)[:13])
    d.rectangle((0, 0, 150, H * 7 / 13), fill="#3c3b6e")
    for row in range(9):
        for k in range(6 - row % 2):
            star(d, 14 + 24.5 * k + 12.2 * (row % 2), 13 + 12.9 * row, 6.5, S)
    return im, d


def canada():
    im, d = down((R, 1), (S, 2), (R, 1))
    half = [(0, -88), (15, -58), (33, -68), (26, -20), (47, -44), (52, -30), (78, -34), (68, -8), (80, 0), (42, 32), (47, 46), (6, 40), (8, 82), (0, 82)]
    d.polygon([(180 + x, 122 + y) for x, y in half] + [(180 - x, 122 + y) for x, y in reversed(half)], fill=R)
    return im, d


def mexico():
    im, d = down("#006341", S, R)
    d.arc((146, 84, 214, 160), 20, 160, fill="#5c8a3a", width=7)
    d.polygon([(158, 120), (166, 92), (184, 80), (200, 88), (190, 96), (204, 116), (190, 134), (172, 136)], fill="#8a5a2b")
    return im, d


def brazil():
    im, d = _new("#009739")
    d.polygon([(180, 24), (336, 120), (180, 216), (24, 120)], fill="#fedd00")
    ball(d, 180, 120, 54, B)
    d.arc((106, 106, 262, 262), 232, 308, fill=S, width=9)
    for x, y in ((160, 134), (180, 146), (200, 138), (172, 158), (194, 156), (152, 118)):
        ball(d, x, y, 3, S)
    return im, d


def argentina():
    im, d = across("#6cace4", S, "#6cace4")
    star(d, 180, 120, 30, "#ffb81c", 16, .62)
    ball(d, 180, 120, 17, "#ffb81c")
    return im, d


def south_africa():
    im, d = across("#e03c31", "#001489")
    d.line((0, 0, 150, 120, W, 120), fill=S, width=82, joint="curve")
    d.line((0, H, 150, 120, W, 120), fill=S, width=82, joint="curve")
    d.polygon([(0, 28), (130, 120), (0, 212)], fill="#ffb81c")
    d.line((-20, -14, 150, 120, W, 120), fill="#007749", width=48, joint="curve")
    d.line((-20, H + 14, 150, 120, W, 120), fill="#007749", width=48, joint="curve")
    d.polygon([(0, 46), (104, 120), (0, 194)], fill="#ffb81c")
    d.polygon([(0, 62), (82, 120), (0, 178)], fill=K)
    return im, d


def kenya():
    im, d = across((K, 6), (S, 1), ("#a6192e", 6), (S, 1), ("#006300", 6))
    d.line((130, 30, 230, 210), fill=S, width=6)
    d.line((230, 30, 130, 210), fill=S, width=6)
    d.ellipse((148, 46, 212, 194), fill="#a6192e")
    d.polygon([(148, 86), (164, 120), (148, 154)], fill=K)
    d.polygon([(212, 86), (196, 120), (212, 154)], fill=K)
    d.rectangle((177, 62, 183, 178), fill=S)
    ball(d, 180, 120, 11, S)
    return im, d


def morocco():
    im, d = _new("#c1272d")
    p = [(180 + 58 * math.sin(2 * math.pi * i / 5), 124 - 58 * math.cos(2 * math.pi * i / 5)) for i in (0, 2, 4, 1, 3, 0, 2)]
    d.line(p, fill="#006233", width=11, joint="curve")
    return im, d


def egypt():
    im, d = across("#ce1126", S, K)
    d.polygon([(180, 88), (192, 96), (208, 92), (204, 138), (190, 134), (190, 152), (170, 152), (170, 134), (156, 138), (152, 92), (168, 96)], fill="#c09300")
    return im, d


def jordan():
    im, d = across(K, S, "#007a3d")
    d.polygon([(0, 0), (180, 120), (0, 240)], fill="#ce1126")
    star(d, 60, 120, 17, S, 7, .5)
    return im, d


def oman():
    im, d = across(S, "#db161b", "#008000")
    d.rectangle((0, 0, 92, H), fill="#db161b")
    d.line((28, 22, 64, 58), fill=S, width=7)
    d.line((64, 22, 28, 58), fill=S, width=7)
    d.rectangle((42, 26, 50, 66), fill=S)
    return im, d


def crescent(d, x, y, r, c, back, off, small):
    ball(d, x, y, r, c)
    ball(d, x + off, y, small, back)


def turkey():
    im, d = _new("#e30a17")
    crescent(d, 130, 120, 60, S, "#e30a17", 15, 48)
    star(d, 214, 120, 31, S, turn=-math.pi / 2)
    return im, d


def india():
    im, d = across("#ff9933", S, "#138808")
    d.ellipse((147, 87, 213, 153), outline="#000080", width=5)
    for i in range(12):
        a = math.pi * i / 12
        d.line((180 - 30 * math.cos(a), 120 - 30 * math.sin(a), 180 + 30 * math.cos(a), 120 + 30 * math.sin(a)), fill="#000080", width=2)
    ball(d, 180, 120, 6, "#000080")
    return im, d


def nepal():
    im, d = _new("#e9e9ee")
    d.polygon([(96, 8), (262, 118), (166, 118), (262, 232), (96, 232)], fill="#003893")
    d.polygon([(106, 26), (232, 108), (146, 108), (242, 222), (106, 222)], fill="#dc143c")
    ball(d, 142, 82, 17, S)
    ball(d, 142, 74, 16, "#dc143c")
    star(d, 146, 176, 25, S, 12, .6)
    return im, d


def china():
    im, d = _new("#ee1c25")
    star(d, 62, 62, 36, "#ffff00")
    for x, y, t in ((122, 26, .4), (146, 50, .1), (146, 84, -.3), (122, 108, .4)):
        star(d, x, y, 13, "#ffff00", turn=t)
    return im, d


def korea():
    im, d = _new()
    a = math.degrees(math.atan2(2, 3))
    ball(d, 180, 120, 56, "#cd2e3a")
    d.pieslice((124, 64, 236, 176), a, a + 180, fill="#0047a0")
    ux, uy = math.cos(math.radians(a)) * 28, math.sin(math.radians(a)) * 28
    ball(d, 180 - ux, 120 - uy, 28, "#cd2e3a")
    ball(d, 180 + ux, 120 + uy, 28, "#0047a0")
    for x, y, t, gaps in ((74, 50, 1, ()), (286, 190, 1, (0, 1, 2)), (286, 50, -1, (0, 2)), (74, 190, -1, (1,))):
        q = math.radians(-56.3 * t)
        for k in (-1, 0, 1):
            cx, cy = x + math.sin(-q) * 15 * k * 1, y + math.cos(q) * 15 * k * 1
            cx, cy = x + math.cos(q + math.pi / 2) * 15 * k, y + math.sin(q + math.pi / 2) * 15 * k
            for m, n in (((-27, -3), (3, 27)) if k + 1 in gaps else ((-27, 27),)):
                d.line((cx + math.cos(q) * m, cy + math.sin(q) * m, cx + math.cos(q) * n, cy + math.sin(q) * n), fill=K, width=10)
    return im, d


def japan():
    im, d = _new()
    ball(d, 180, 120, 70, "#bc002d")
    return im, d


def portugal():
    im, d = down(("#046a38", 2), ("#da291c", 3))
    ball(d, 144, 120, 42, "#ffe900")
    d.polygon([(122, 96), (166, 96), (166, 128), (144, 150), (122, 128)], fill=S, outline="#da291c", width=6)
    d.rectangle((138, 108, 150, 126), fill="#002d72")
    return im, d


def spain():
    im, d = across(("#aa151b", 1), ("#f1bf00", 2), ("#aa151b", 1))
    d.rounded_rectangle((92, 94, 134, 150), 10, fill="#aa151b", outline="#8a6d00", width=4)
    d.rectangle((113, 98, 130, 120), fill=S)
    d.rectangle((98, 80, 128, 92), fill="#c8961e")
    return im, d


def switzerland():
    im, d = _new("#da291c")
    d.rectangle((156, 48, 204, 192), fill=S)
    d.rectangle((108, 96, 252, 144), fill=S)
    return im, d


def czechia():
    im, d = across(S, "#d7141a")
    d.polygon([(0, 0), (180, 120), (0, 240)], fill="#11457e")
    return im, d


def greece():
    im, d = across(*(("#0d5eaf", S) * 5)[:9])
    q = H * 5 / 9
    d.rectangle((0, 0, q, q), fill="#0d5eaf")
    d.rectangle((q * .4, 0, q * .6, q), fill=S)
    d.rectangle((0, q * .4, q, q * .6), fill=S)
    return im, d


def cuba():
    im, d = across("#002a8f", S, "#002a8f", S, "#002a8f")
    d.polygon([(0, 0), (190, 120), (0, 240)], fill="#cb1515")
    star(d, 64, 120, 34, S)
    return im, d


def jamaica():
    im, d = _new("#009b3a")
    d.polygon([(0, 24), (0, 216), (146, 120)], fill=K)
    d.polygon([(W, 24), (W, 216), (214, 120)], fill=K)
    d.line((-20, -13, W + 20, H + 13), fill="#fed100", width=42)
    d.line((-20, H + 13, W + 20, -13), fill="#fed100", width=42)
    return im, d


def bahamas():
    im, d = across("#00778b", "#ffc72c", "#00778b")
    d.polygon([(0, 0), (190, 120), (0, 240)], fill=K)
    return im, d


def philippines():
    im, d = across("#0038a8", "#ce1126")
    d.polygon([(0, 0), (208, 120), (0, 240)], fill=S)
    star(d, 69, 120, 42, "#fcd116", 8, .5)
    for x, y in ((18, 32), (18, 208), (180, 120)):
        star(d, x, y, 13, "#fcd116", turn=math.pi / 2)
    return im, d


def vietnam():
    im, d = _new("#da251d")
    star(d, 180, 126, 74, "#ffff00")
    return im, d


def singapore():
    im, d = across("#ee2536", S)
    crescent(d, 62, 60, 42, S, "#ee2536", 17, 40)
    for i in range(5):
        a = 2 * math.pi * i / 5
        star(d, 112 + 25 * math.sin(a), 60 - 25 * math.cos(a), 10, S)
    return im, d


def malaysia():
    im, d = across(*["#cc0001", S] * 7)
    d.rectangle((0, 0, 180, H * 8 / 14), fill="#010066")
    crescent(d, 72, 69, 48, "#ffcc00", "#010066", 16, 42)
    star(d, 122, 69, 37, "#ffcc00", 14, .55)
    return im, d


FLAGS = {
    "england": england, "scotland": scotland, "wales": wales, "ireland": lambda: down("#169b62", S, "#ff883e"), "france": lambda: down("#002654", S, "#ce1126"), "germany": lambda: across(K, "#dd0000", "#ffce00"),
    "netherlands": lambda: across("#ae1c28", S, "#21468b"), "belgium": lambda: down(K, "#fdda24", "#ef3340"), "portugal": portugal, "spain": spain, "italy": lambda: down("#009246", S, "#ce2b37"), "monaco": lambda: across("#ce1126", S),
    "switzerland": switzerland, "austria": lambda: across("#ed2939", S, "#ed2939"), "czechia": czechia, "poland": lambda: across(S, "#dc143c"), "romania": lambda: down("#002b7f", "#fcd116", "#ce1126"), "greece": greece,
    "estonia": lambda: across("#0072ce", K, S), "sweden": lambda: nordic("#006aa7", "#fecc02"), "norway": lambda: nordic("#ba0c2f", S, "#00205b"), "iceland": lambda: nordic("#02529c", S, "#dc1e35"),
    "finland": lambda: nordic(S, "#002f6c"), "denmark": lambda: nordic("#c8102e", S), "usa": usa, "canada": canada, "mexico": mexico, "cuba": cuba, "jamaica": jamaica, "bahamas": bahamas, "brazil": brazil, "argentina": argentina,
    "peru": lambda: down("#d91023", S, "#d91023"), "south africa": south_africa, "nigeria": lambda: down("#008753", S, "#008753"), "kenya": kenya, "morocco": morocco, "egypt": egypt, "jordan": jordan, "oman": oman, "turkey": turkey,
    "india": india, "nepal": nepal, "china": china, "south korea": korea, "japan": japan, "philippines": philippines, "vietnam": vietnam, "singapore": singapore, "malaysia": malaysia, "australia": australia, "new zealand": new_zealand,
    # not among the places of the app, but people can write them
    "united kingdom": union, "hungary": lambda: across("#ce2939", S, "#477050"), "bulgaria": lambda: across(S, "#00966e", "#d62612"), "ukraine": lambda: across("#0057b7", "#ffd700"), "lithuania": lambda: across("#fdb913", "#006a44", "#c1272d"),
    "latvia": lambda: across(("#9e3039", 2), (S, 1), ("#9e3039", 2)), "luxembourg": lambda: across("#ef3340", S, "#00a3e0"), "russia": lambda: across(S, "#0039a6", "#d52b1e"), "colombia": lambda: across(("#fcd116", 2), ("#003893", 1), ("#ce1126", 1)),
    "thailand": lambda: across(("#a51931", 1), (S, 1), ("#2d2a4a", 2), (S, 1), ("#a51931", 1)), "indonesia": lambda: across("#ce1126", S), "ivory coast": lambda: down(O, S, "#009e60"),
}


def land(home):
    x = names.land(home)
    return "united kingdom" if x in ("uk", "united kingdom", "great britain") else work.SAME.get(x, x)


@lru_cache(maxsize=256)
def _flag(country, high):
    im = FLAGS[country]()[0].resize((round(high * 1.5), high), Image.LANCZOS)
    k = 4
    mask = Image.new("L", (im.width * k, high * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width * k - 1, high * k - 1), high * k // 9, fill=255)
    line = Image.new("L", mask.size, 0)
    ImageDraw.Draw(line).rounded_rectangle((0, 0, im.width * k - 1, high * k - 1), high * k // 9, outline=70, width=k)  # a white edge can be seen on white
    im.paste((0, 0, 0), (0, 0), line.resize(im.size, Image.LANCZOS))
    im.putalpha(mask.resize(im.size, Image.LANCZOS))
    return im


def flag(home, high=24):
    """The flag for a home such as "Kyoto, Japan", or None"""
    country = land(home)
    return _flag(country, max(8, min(240, int(high)))) if country in FLAGS else None
