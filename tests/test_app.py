"""Checks that need no graphics card, no model files and no engine. Run: python -m unittest discover tests -v"""
import asyncio
import base64
import copy
import hashlib
import random
import http.server
import importlib.util
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import zipfile
from urllib.parse import urlsplit

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["STUDIO_DATA"] = os.path.join(TMP.name, "data")
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HOME, "app"))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy import ndimage as ndi  # noqa: E402
import animate  # noqa: E402
import bio  # noqa: E402
import care  # noqa: E402
import card  # noqa: E402
import clips  # noqa: E402
import closer  # noqa: E402
import cohere  # noqa: E402
import duo  # noqa: E402
import rename  # noqa: E402
import renew  # noqa: E402
import older  # noqa: E402
import published  # noqa: E402
import quirk  # noqa: E402
import flags  # noqa: E402
import work  # noqa: E402
import around  # noqa: E402
import blend  # noqa: E402
import example  # noqa: E402
import group  # noqa: E402
import detail  # noqa: E402
import face  # noqa: E402
import gaps  # noqa: E402
import heat  # noqa: E402
import main  # noqa: E402
import mix  # noqa: E402
import names  # noqa: E402
import read  # noqa: E402
import pose  # noqa: E402
import packs  # noqa: E402
import pick  # noqa: E402
import prints  # noqa: E402
import parts  # noqa: E402
import rules  # noqa: E402
import sheets  # noqa: E402
import store  # noqa: E402
import style  # noqa: E402
import timing  # noqa: E402
import upgrade  # noqa: E402
import vision  # noqa: E402
import wall  # noqa: E402
import wardrobe  # noqa: E402
import wear  # noqa: E402


# most tests change prompts, as on the computer where they are made. What the themes and settings are that come with the app is up to that computer, so the tests have their own: only Content looks at the real ones
SHIPPED, published.THEMES = published.THEMES, os.path.join(HOME, "tests", "themes")
store.save_settings(publisher=True, auto_pose=False, pose_weight=.5, tags={"pose": 2, "actions": 1, "special": 3, "intimate": 2})


def part(positive="{prompt}", **groups):
    """One rating of a theme, for women or men, with only these tags: {group: {tag: how often}}"""
    return {"positive": positive, "groups": {k: {**rules._empty(), "terms": groups.get(k, {})} for k in rules.KEYS}}


def themes(**names):
    """Only these themes: {theme: {rating: part}}"""
    rules._seen.clear()
    all_ = {t: {r: {s: p for s in rules.SEXES} for r, p in x.items()} for t, x in names.items()}
    return mock.patch.object(rules, "themes", lambda: all_)


class Content(unittest.TestCase):
    """What comes with the app."""

    def test_example_library(self):
        with open(os.path.join(example.FROM, "people.json"), encoding="utf8") as f:
            got = json.load(f)
        pics = [os.path.relpath(os.path.join(d, x), example.FROM).replace(os.sep, "/") for d, _, fs in os.walk(example.FROM) for x in fs if x.endswith(".png")]
        self.assertEqual(sorted(pics), sorted(x["f"] for x in got["people"]))
        self.assertEqual(len({x["name"] for x in got["people"]}), 10)
        self.assertFalse(set(pics) & set(got["before"]))
        for x in got["people"]:
            theme, name, rating, _ = x["f"].split("/")
            self.assertEqual((theme, name, rating), (x["theme"], x["name"].replace(" ", "_"), "sfw"))
            self.assertIn(theme, store.themes())
            self.assertFalse(store.YOUNG.search(x["look"]))
            self.assertTrue(all(x["bio"][k] for k in bio.PARTS), x["bio"])
            self.assertGreaterEqual(int(x["bio"]["age"]), 20)

    def test_new_examples_take_the_place_of_the_old_ones(self):
        with open(os.path.join(example.FROM, "people.json"), encoding="utf8") as f:
            got = json.load(f)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "DATA", os.path.join(d, "data")), mock.patch.object(store, "HOME", d), mock.patch.object(mix, "learn", return_value=True) as learn, mock.patch.object(bio, "keep") as kept:
            to = os.path.join(d, "libraries", "Example")
            mine = os.path.join(to, "pirate", "Corsa_Redwake", "sfw", "Corsa_Redwake_sfw_pirate_00002_.png")
            for p in (*(os.path.join(to, x) for x in got["before"]), mine):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                Image.new("RGB", (4, 4)).save(p)
            store.write_json(store._people_file("example"), {"names": ["Corsa Redwake"], "gone": []})
            rows = [{"id": "", "name": "x", "path": os.path.join(d, "x")}, {"id": "example", "name": "Example", "path": to}]
            with mock.patch.object(store, "libraries", lambda: rows):
                example.people(example.pictures())
                self.assertIsNone(example.pictures())  # only once
            there = {os.path.relpath(os.path.join(a, x), to).replace(os.sep, "/") for a, _, fs in os.walk(to) for x in fs}
            self.assertEqual(there, {x["f"] for x in got["people"]} | {"pirate/Corsa_Redwake/sfw/Corsa_Redwake_sfw_pirate_00002_.png"})  # what somebody made there stays
            away = os.path.join(d, "data", "libraries", "example", "removed")
            self.assertEqual(sum(len(fs) for _, _, fs in os.walk(away)), len(got["before"]))
            s = store.read_json(store._people_file("example"), {})
            self.assertEqual((len(s["names"]), len(s["born"]), learn.call_count, kept.call_count), (11, 10, 10, 10))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "DATA", d), mock.patch.object(store, "HOME", d), mock.patch.object(store, "libraries", lambda: [{"id": "", "name": "x", "path": d}]):
            self.assertEqual(example._place(), os.path.join(d, "libraries", "Example"))  # a new install
            store.write_json(os.path.join(d, "settings.json"), {})
            self.assertIsNone(example._place())  # somebody took it out of the app

    def test_release_notes_are_about_this_version(self):
        read = lambda f: open(os.path.join(HOME, f), encoding="utf8")
        with read("VERSION") as v, read("RELEASE_NOTES.md") as n:
            self.assertIn(f"SpaceLemon-Studio-{v.read().strip()}.zip", n.read())

    def test_detailers_have_the_negative_of_all(self):
        """Built in or not, for her, for him and in every style, and for a scene with two: the one in Advanced and nothing else."""
        import duo
        import style
        with open(os.path.join(HOME, "app", "graph.json"), encoding="utf8") as f:
            graph = json.load(f)
        rows = [*detail.load(graph), dict(detail.load(graph)[0], id="0123456789ab", name="Shoes", built_in=False, prompt="shoes", avoid="zz old")]
        self.assertFalse([r for r in detail.built_in(graph) if "avoid" in r])
        store.save_negative("zz fog")
        self.addCleanup(store.save_negative, "")
        want = f"{store.FIRST}, zz fog, {store.AGE_NEGATIVE}"
        for prompt in ("adult woman, red hair, green eyes", "adult man, male focus, red hair, green eyes"):
            for look in ("", "chibi", "ink"):
                g = copy.deepcopy(graph)
                for n in ("49", "50", "55"):
                    g[n]["inputs"]["prompt"] = prompt
                with mock.patch.object(detail, "files", lambda: [r["model"] for r in rows]):
                    steps = detail.apply(g, {"prompt": prompt, "seed": 1}, style.details(look, rows))
                self.assertEqual(len(steps), 4)
                for n in steps:
                    self.assertEqual(g[g[n]["inputs"]["negative"][0]]["inputs"]["text"], want, (prompt, look, n))
            for r in rows:
                self.assertEqual(duo._parts({}, r, prompt, store.man(prompt))[1], want)

    def test_guidance(self):
        with open(os.path.join(HOME, "app", "graph.json"), encoding="utf8") as f:
            g = json.load(f)
        self.assertEqual([g[n]["inputs"]["cfg"] for n in ("13", "25", "27", "29")], [4.0, 3.0, 3.0, 3.0])

    def test_guidance_is_a_choice(self):
        """Advanced has a CFG for characters, backgrounds, detailers and inpaint. What is not changed stays usual."""
        self.assertEqual(store.cfg(), store.usual_cfg())
        try:
            store.save_cfg("character", 6)
            store.save_cfg("scene", "7.5")
            store.save_cfg("detail", 99)
            self.assertEqual(store.cfg(), {**store.usual_cfg(), "character": 6.0, "scene": 7.5, "detail": 12.0})
            g = {"13": {"inputs": {"model": ["3", 0], "cfg": 4.0}}}
            wall.calm(g, "13")
            self.assertEqual((g["13"]["inputs"]["cfg"], wall.together()), (7.5, 8.5))
            store.save_cfg("scene", None)
            self.assertEqual(store.cfg()["scene"], store.usual_cfg()["scene"])
            for bad in (("other", 5), ("scene", "x")):
                self.assertRaises(store.Problem, store.save_cfg, *bad)
        finally:
            store.save_settings(cfg={})

    def test_detailers_use_the_prompt_of_the_picture(self):
        """An empty prompt is the one of the picture. Another one takes its place, or adds to it with {prompt}."""
        with open(os.path.join(HOME, "app", "graph.json"), encoding="utf8") as f:
            graph = json.load(f)
        with mock.patch.object(detail, "CAME", {}):
            rows = detail.load(graph)
        self.assertEqual([(r["prompt"], r["amount"], r["confidence"]) for r in rows], [("", .35, .25)] * 3)
        own = dict(rows[0], id="0123456789ab", name="Breasts", built_in=False)

        def work(prompt, *say):
            g = copy.deepcopy(graph)
            for n in ("49", "50", "55"):
                g[n]["inputs"]["prompt"] = prompt
            with mock.patch.object(detail, "files", lambda: [r["model"] for r in rows]):
                steps = detail.apply(g, {"prompt": prompt, "seed": 1}, [{**r, "prompt": x} for r, x in zip(rows, say or ("", "", ""))] + [own])
            return g, steps, [g[g[n]["inputs"]["positive"][0]]["inputs"]["text"] for n in steps]
        him, her = "1boy, solo, adult man, male focus, grey hair, stubble, red jacket", "1girl, solo, adult woman, red hair, red dress"
        g, steps, said = work(him)
        self.assertEqual(([x[0] for x in steps.values()], said), (["Face", "Eyes", "Hands"], [him] * 3))  # nothing for her on him
        g, steps, said = work(her, "", "zz eyes", "{prompt}, zz nails")
        self.assertEqual((said[0], said[2], said[3]), (her, her + ", zz nails", her))
        self.assertTrue("zz eyes" in said[1] and "adult woman" in said[1] and "red dress" not in said[1])
        self.assertIn("adult man", work(him, "zz face", "", "")[2][0])
        for prompt, face_, eyes in (("adult man, from behind", 1.0, 1.0), ("adult woman, from behind, looking back", .4, .4), ("adult woman, closed eyes", .4, 1.0)):
            g = work(prompt)[0]
            self.assertEqual((g["25"]["inputs"]["bbox_threshold"] == 1, g["27"]["inputs"]["bbox_threshold"] == 1), (face_ == 1, eyes == 1), prompt)
        # saved by an older version: the standard words go, and what somebody wrote is still added
        add = graph["49"]["inputs"]["always_add"]
        old = [{**rows[0], "prompt": add, "avoid": "x", "own": True}, {**rows[2], "prompt": "zz nails", "avoid": "x", "own": True}, {**own, "prompt": "zz a", "own": False}, {**own, "prompt": "", "own": True}]
        self.assertEqual([detail._now(r, graph)["prompt"] for r in old], ["", "{prompt}, zz nails", "zz a", ""])
        for amount, sure, want in ((graph["25"]["inputs"]["denoise"], graph["49"]["inputs"]["confidence"], (.35, .25)), (.2, .6, (.2, .6))):  # what somebody chose stays
            r = detail._now({**old[0], "amount": amount, "confidence": sure}, graph)
            self.assertEqual((r["amount"], r["confidence"]), want)
        self.assertFalse([r for r in old if {"own", "avoid"} & set(detail._now(r, graph))])

    def test_white_between_the_hair_goes_and_shine_stays(self):
        im = Image.new("RGBA", (900, 2000))
        d = ImageDraw.Draw(im)
        d.rectangle((200, 900, 700, 1900), fill=(250, 250, 252, 255))  # white clothes
        d.ellipse((200, 100, 700, 900), fill=(150, 60, 40, 255), outline=(30, 15, 10, 255), width=8)
        d.ellipse((330, 380, 570, 700), fill=(240, 200, 180, 255))
        d.ellipse((225, 500, 275, 620), fill="white", outline=(30, 15, 10, 255), width=7)  # a gap, with its drawn line
        d.ellipse((430, 220, 480, 250), fill="white")  # shine: no line
        out = np.asarray(gaps.clean(im) or im) if gaps.find(im, (200, 130, 700, 630)) is None else None
        mask = gaps.find(im, (200, 130, 700, 630))
        self.assertIsNone(out)
        self.assertTrue(mask[560, 250])
        self.assertFalse(mask[235, 455])
        self.assertFalse(mask[900:].any())

    def test_a_closer_look_finds_gaps_between_arm_and_body(self):
        im = Image.new("RGBA", (900, 2000))
        d = ImageDraw.Draw(im)
        d.rectangle((200, 100, 700, 1900), fill=(240, 200, 180, 255), outline=(30, 15, 10, 255), width=8)
        for y in (300, 700, 1100):  # a gap, a button, and one where the looks don't agree
            d.ellipse((300, y, 380, y + 90), fill="white", outline=(30, 15, 10, 255), width=7)
        d.ellipse((500, 1500, 560, 1560), fill="white")  # shine: no line around it
        seen = []

        def figure(model, rgb):
            seen.append(rgb.shape)
            return np.full(rgb.shape[:2], .5, np.float32)
        with mock.patch.object(closer, "_figure", figure):
            self.assertIsNone(closer.find(im, object()))
            self.assertEqual(len(seen), 6)  # two looks at each of the three with a line
        far = lambda y: lambda self, x, at, m: (np.full((2 * m, 2 * m), 0. if abs(at - y) < 60 else 1., np.float32), max(0, x - m), max(0, at - m))
        with mock.patch.object(closer.Looks, "at", far(345)):
            mask = closer.find(im, object())
        self.assertTrue(mask[345, 340])
        self.assertFalse(mask[600:].any())
        looks = lambda *v: lambda i: v[i]
        self.assertTrue(closer.judge(looks(.1, .1, 1), .95))
        self.assertFalse(closer.judge(looks(.1, .1, 1), .7))
        self.assertTrue(closer.judge(looks(.02, .97, .1), 1))
        self.assertFalse(closer.judge(looks(.02, .97, .9), 1))
        self.assertFalse(closer.judge(looks(.02, .97, .1), .8))  # shine on a shoe
        self.assertFalse(closer.judge(looks(1, 1, 0), 1))

    def test_white_in_loops_at_the_outline_goes_too(self):
        im = Image.new("RGBA", (900, 2000))
        d = ImageDraw.Draw(im)
        line = (110, 35, 10, 255)
        d.rectangle((300, 850, 600, 1900), fill=(40, 120, 130, 255))
        d.ellipse((200, 100, 700, 900), fill=(235, 130, 40, 255), outline=line, width=6)
        d.ellipse((330, 380, 570, 700), fill=(240, 200, 180, 255))
        d.ellipse((370, 470, 420, 500), fill="white", outline=(30, 15, 10, 255), width=5)  # an eye
        d.ellipse((165, 480, 225, 600), fill=(170, 80, 20, 255), outline=line, width=3)  # a thin strand in shadow
        d.ellipse((177, 492, 213, 588), fill="white", outline=line, width=3)
        d.ellipse((675, 480, 730, 595), fill=(170, 80, 20, 255), outline=line, width=3)
        d.ellipse((687, 492, 723, 588), fill=(250, 243, 222, 255), outline=line, width=3)  # the page, drawn a little darker
        mask = gaps.find(im, (200, 130, 700, 630))
        self.assertTrue(mask[540, 195])
        self.assertTrue(mask[540, 705])
        self.assertFalse(mask[485, 395])
        self.assertFalse(mask[900:].any())

    def test_hand_drawn_timing_keeps_the_length_and_holds_still_moments(self):
        with tempfile.TemporaryDirectory() as t:
            for part, first in (("part_1", 0), ("part_2", 16)):
                os.makedirs(os.path.join(t, part))
                pics = []
                for i in range(16):
                    im = Image.new("RGBA", (200, 200))
                    ImageDraw.Draw(im).rectangle((20 + max(0, first + i - 16) * 5, 50, 60 + max(0, first + i - 16) * 5, 150), fill=(200, 40, 40, 255))
                    pics.append(im)
                keep = timing.pick([np.asarray(x.convert("RGB")) for x in pics], "drawn")
                self.assertEqual(timing.pick([np.asarray(x.convert("RGB")) for x in pics], ""), list(range(16)))  # an even pace keeps every drawing
                for i in keep:
                    pics[i].save(os.path.join(t, part, f"{i:04}.png"))
                with open(os.path.join(t, part, "length.txt"), "w") as f:
                    f.write("16")
            p = os.path.join(t, "a.webp")
            n = timing.finish(t, ["part_1", "part_2"], p)
            stay = []
            with Image.open(p) as im:
                self.assertEqual(im.size[1], 117)  # cut to what is seen in any drawing, with a little room
                for i in range(im.n_frames):
                    im.seek(i)
                    im.load()
                    stay.append(im.info["duration"])
            self.assertEqual(sum(stay), 2000)
            self.assertLess(n, 20)
            self.assertGreater(stay[0], stay[-3])  # the still start is held, the fast end is not

    def test_a_better_version_follows_and_one_movement_is_made_again(self):
        with tempfile.TemporaryDirectory() as t:
            pic = os.path.join(t, "p.png")
            Image.new("RGBA", (300, 700), (200, 40, 40, 255)).save(pic)
            j = {"id": "x", "old": "a", "prompt": "She waves.\nShe winks.", "adds": "", "rate": 16, "seconds": 3, "seed": 1, "loop": False, "quality": "quick"}
            with mock.patch.object(animate, "picture", return_value=pic):
                animate.graph(j, t, "up")
                self.assertEqual((j["seeds"], j["film"]), ([1, 2], ["part_1", "part_2"]))
                g, steps = animate.graph(one := {**j, "quality": "high", "follow": j["lay"]}, t, "up")
                again, _ = animate.graph({**j, "redo": {"part": 2, "line": "She bows.", "seed": 77, "name": "part_2_new"}}, t, "up")
            kinds = [x["class_type"] for x in g.values()]
            self.assertEqual((kinds.count("StudioFollow"), kinds.count("KSamplerAdvanced")), (2, 2))  # only the second model draws
            self.assertEqual(one["lay"]["page"], j["lay"]["page"])
            self.assertEqual(set(steps), set(g))
            for made in (g, again):  # every connection leads somewhere
                for x in made.values():
                    for v in x["inputs"].values():
                        if isinstance(v, list):
                            self.assertIn(v[0], made)
            self.assertEqual([x["inputs"]["name"] for x in again.values() if "skip_last" in x["inputs"]], ["part_2_new"])
            self.assertIn(77, [x["inputs"].get("noise_seed") for x in again.values()])

    def test_an_animation_as_a_video_or_gif(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(clips.export, "TO", t):
            p = os.path.join(t, "a.webp")
            a, b = Image.new("RGBA", (60, 120)), Image.new("RGBA", (60, 120))
            a.paste((255, 0, 0, 255), (10, 10, 40, 110)), b.paste((0, 0, 255, 255), (20, 10, 50, 110))
            a.save(p, "PNG", save_all=True, append_images=[b], duration=100, loop=0)
            with Image.open(clips.run(p, "Ann", {"kind": "gif", "height": "480", "back": ""})) as im:
                self.assertEqual((im.n_frames, im.height), (2, 480))
                self.assertEqual(im.convert("RGBA").getpixel((2, 2))[3], 0)
            self.assertRaises(store.Problem, clips.run, p, "Ann", {"kind": "gif", "height": "480", "back": "red"})

    def test_only_a_release_of_this_app_is_installed(self):
        good = "https://github.com/edgeofsanity76/SpaceLemon/releases/download/v1.4.0/SpaceLemon-Studio-1.4.0.zip"
        self.assertTrue(renew.allowed(good))
        for x in (good.replace("edgeofsanity76", "someone"), good.replace("https", "http"), "http://127.0.0.1:1/a.zip", good + "?x=1"):
            self.assertFalse(renew.allowed(x))
        self.assertGreater(renew.number("1.10.0"), renew.number("1.9.2"))

    def test_backup_collections_and_removed_pictures(self):
        with tempfile.TemporaryDirectory() as t:
            lib = store.settings()["library"]
            p = os.path.join(lib, "zz", "Back Up", "sfw", "a.png")
            os.makedirs(os.path.dirname(p))
            Image.new("RGBA", (9, 9), (1, 2, 3, 255)).save(p)
            rel = "zz/Back Up/sfw/a.png"
            try:
                care.collect("Pack", [rel], True)
                self.assertEqual(care.collections()["Pack"], [rel])
                store.moved(rel, "zz/b.png")
                self.assertEqual(care.collections()["Pack"], ["zz/b.png"])
                care.drop_collection("Pack")
                care.backup(t)
                self.assertFalse(care.NOW["error"])
                self.assertEqual(care.look(t)["missing"], 0)
                self.assertRaises(store.Problem, care._place, lib)  # not inside what is copied
                store.remove(rel)
                gone = [x for x in care.removed() if x["name"] == "Back Up"]
                self.assertEqual(len(gone), 1)
                self.assertEqual(care.look(t)["missing"], 1)
                care.bring_back(t, False)
                self.assertTrue(os.path.isfile(p))
                self.assertRaises(store.Problem, care.clear, "library")
            finally:
                shutil.rmtree(os.path.join(lib, "zz"), ignore_errors=True)

    def test_sequences_and_quality_of_an_animation(self):
        self.assertEqual(animate.parts("She waves.\n\n She winks. "), ["She waves.", "She winks."])
        self.assertRaises(store.Problem, animate.parts, "\n".join(["She waves."] * 5))
        self.assertRaises(store.Problem, animate.parts, " \n ")
        self.assertRaises(store.Problem, animate.parts, "She waves.\nA schoolgirl winks.")
        with tempfile.TemporaryDirectory() as t:
            pic = os.path.join(t, "p.png")
            Image.new("RGBA", (300, 700), (200, 40, 40, 255)).save(pic)
            j = {"id": "x", "old": "a", "prompt": "She waves.\nShe winks.", "adds": "", "rate": 16, "seconds": 3, "seed": 1, "loop": False}
            with mock.patch.object(animate, "picture", return_value=pic):
                quick, _ = animate.graph({**j, "quality": "quick"}, t, "up")
                g, steps = animate.graph(one := {**j, "quality": "high"}, t, "up")
            self.assertEqual(one["film"], ["part_1", "part_2"])
            self.assertNotIn("StudioFaces", [x["class_type"] for x in quick.values()])
            self.assertEqual([x["class_type"] for x in g.values()].count("StudioFaces"), 2)
            self.assertIn("end_image", g["1012"]["inputs"])  # it leads back to the picture, where the next movement begins
            self.assertNotIn("end_image", g["2012"]["inputs"])
            with Image.open(os.path.join(t, "x_sharp.png")) as im:
                self.assertEqual(im.size, (1920, 3120))
            self.assertEqual(set(steps), set(g))
            self.assertLessEqual(max(a + b for _, a, b in steps.values()), animate.LAST[1] + .01)
            for x in g.values():  # every connection leads somewhere
                for v in x["inputs"].values():
                    if isinstance(v, list):
                        self.assertIn(v[0], g)

    def test_ready_made_animations_for_each_rating(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(animate.store, "settings", lambda: {"prompts": t}), mock.patch.object(animate.store, "known", lambda: ["sfw", "nsfw", "nsfw+", "nsfw++"]), mock.patch.object(animate.store, "ratings", lambda: ["sfw", "nsfw", "nsfw+", "nsfw++"]):
            with open(os.path.join(t, "animations.txt"), "w", encoding="utf8") as f:  # a list from before, with a line of the person's own
                f.write("[sfw] | My own PG words.\n[nsfw+] | My R words.\nWave | She waves.\nGiggle | She giggles.\nMy bow [nsfw] | She bows.\n")
            pg, r = [x["name"] for x in animate.presets("sfw")], [x["name"] for x in animate.presets("nsfw+")]
            self.assertIn("Peace sign", pg)
            self.assertNotIn("Hip sway", pg)
            self.assertIn("Hip sway", r)
            self.assertNotIn("Giggle", pg + r)  # the old ready-made ones are gone
            self.assertIn("My bow", [x["name"] for x in animate.presets("nsfw")])
            self.assertEqual((animate.adds("sfw"), animate.adds("nsfw+")), ("My own PG words.", "My R words."))
            for x in animate.presets():
                self.assertLessEqual(len(x["prompt"].split()), 16, x)
            animate.add_preset("Spin", "She spins round.", ["nsfw++"])
            self.assertIn("Spin", [x["name"] for x in animate.presets("nsfw++")])
            self.assertNotIn("Spin", [x["name"] for x in animate.presets("sfw")])
            with mock.patch.object(animate, "_item", lambda f: {"rating": "sfw"}):
                self.assertIn(animate.pick_one("x", {}), [x["prompt"] for x in animate.presets("sfw")])

    def test_close_up_goes_back_where_it_came_from(self):
        fake = {n: mock.MagicMock() for n in ("torch", "comfy", "comfy.model_management", "comfy.utils", "folder_paths")}
        with mock.patch.dict(sys.modules, fake):
            spec = importlib.util.spec_from_file_location("film", os.path.join(HOME, "app", "nodes", "studio_film", "__init__.py"))
            film = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(film)
        box = film.square([(100, 60, 50), (110, 64, 52), (400, 400, 300)], 640, 1040)  # the last one is a wrong find
        self.assertLess(box[2] * 640, 110)
        self.assertLess(box[0] * 640, 75)
        self.assertIsNone(film.square([], 640, 1040))
        y, x = np.mgrid[0:1040, 0:640]
        page = np.dstack([x / 640, y / 1040, (np.sin(x / 9) + 1) / 2]).astype(np.float32)
        self.assertLess(np.abs(film.paste(page, film.crop(page, box, 720), box) - page).max(), .04)
        # a hand that picked up a tint gets its own colour back; the face may have new colours
        skin, pink = (.85, .63, .5), (.95, .45, .55)
        one, a = np.full((200, 200, 3), skin, np.float32), np.ones((200, 200), np.float32)
        known, two = film.palette(one, a), one.copy()
        two[120:160, 20:60] = two[20:60, 80:120] = pink
        out = film.true_colours(two, a, known, (.3, 0, .4, .4))
        near = lambda p, q: float(np.abs(film.lab(p)[..., 1:] - film.lab(np.full_like(p, q))[..., 1:]).max())
        self.assertLess(near(out[135:145, 35:45], skin), 8)
        self.assertLess(near(out[35:45, 95:105], pink), 1)
        self.assertLess(np.abs(out[180:] - one[180:]).max(), .02)

    def test_wallpaper_keeps_the_picture(self):
        with tempfile.TemporaryDirectory() as t:
            im = Image.new("RGBA", (300, 600))
            ImageDraw.Draw(im).rectangle((50, 20, 250, 580), fill=(10, 200, 30, 255))
            page = around.lay(im, 1920, 1080, "full", .73)
            x0, y0, x1, y1 = page.getchannel("A").getbbox()
            self.assertAlmostEqual((x0 + x1) / 2 / 1920, .73, delta=.01)
            self.assertGreater(y1 - y0, 900)
            keep, hold, free = (Image.open(os.path.join(t, f)).convert("RGB") for f in around.save(im, t, "a", 1920, 1080, "full", .73, ""))
            mid = (x0 + x1) // 2, (y0 + y1) // 2
            self.assertEqual((keep.getpixel(mid), hold.getpixel(mid)[0], free.getpixel(mid)[0]), ((10, 200, 30), 255, 0))
            self.assertEqual((hold.getpixel((5, 5))[0], free.getpixel((5, 5))[0]), (0, 255))
            wide = around.lay(Image.new("RGB", (900, 1200), "red"), 2560, 1080, "thigh", .5).getchannel("A")  # with its own background: whole, and soft at the sides only
            self.assertEqual((wide.getpixel((1280, 0)), wide.getpixel((1280, 540)), wide.getpixel((100, 540))), (255, 255, 0))
            for p in (keep, hold, free):
                p.close()

    @staticmethod
    def figures(n):
        out = []
        for i in range(n):
            im = Image.new("RGBA", (260, 600))
            ImageDraw.Draw(im).rectangle((40, 10, 220, 590), fill=(20 * i + 5, 200, 30, 255))
            out.append(im)
        return out

    def test_a_group_fits_every_page(self):
        with mock.patch.object(group.heads, "where", lambda im: ((40, 0, 140, 100), .9)), mock.patch.object(group.gaps, "clean", lambda im: None):
            for n in (2, 5, 12):
                g = group.Group(self.figures(n))
                self.assertEqual(sum(len(r) for r in g.rows(3)), n)
                for w, h in ((1344, 768), (768, 1344), (1984, 576)):
                    page = g.lay(w, h, "full")
                    x0, y0, x1, y1 = page.getchannel("A").getbbox()
                    self.assertTrue(x0 > 0 and y0 > 0 and x1 < w and y1 < h, (n, w, h, page.getbbox()))
                    seen = {page.getpixel((x, y))[0] for x in range(0, w, 4) for y in range(0, h, 4) if page.getpixel((x, y))[3]}
                    self.assertTrue({20 * i + 5 for i in range(n)} <= seen, (n, w, h))  # nobody is hidden

    def test_a_group_is_nobodys_headshot(self):
        with tempfile.TemporaryDirectory() as t:
            src = os.path.join(t, "a.png")
            Image.new("RGBA", (40, 60)).save(src)
            lib = os.path.join(t, "lib")
            os.makedirs(lib)
            with mock.patch.object(store, "settings", lambda: {"library": lib, "ratings": []}), mock.patch.object(store, "known", lambda: ["sfw"]), \
                    mock.patch.object(store, "own", lambda f: os.path.join(t, f)):
                one = store.add_to_library(src, "Ann_Reed_sfw_western", "western", "sfw", {"prompt": "red hair"})
                two = store.add_to_library(src, "Ann_Reed_sfw_western", "western", "sfw", {"prompt": "red hair", "group": [{"f": one, "name": "Ann Reed"}]})
                os.utime(os.path.join(lib, *two.split("/")), (2e9, 2e9))
                self.assertEqual([x["f"] for x in store.library() if x.get("head")], [one])

    def test_a_group_is_painted_into_the_scene(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(group.heads, "where", lambda im: ((40, 0, 140, 100), .9)), \
                mock.patch.object(blend.face, "ready", lambda m: True), mock.patch.object(blend.face, "portrait", lambda im, to: None):
            j = {"id": "a", "w": 1920, "h": 1080, "shot": "full", "phase": "draft", "seed": 1, "model": "m", "full": "beach", "full_negative": "x", "empty": "beach", "prompt": "beach", "rating": "sfw",
                 "group": [{"f": str(i), "name": f"N{i}", "text": f"look{i}", "man": i == 1, "box": [0, 0, 1, 1], "pose": [[.5, .1 + .04 * k] for k in range(18)]} for i in range(3)]}
            os.makedirs(os.path.join(t, "a"))
            for im, p in zip(self.figures(3), group.who(j, t)):
                im.save(p)
            for phase in ("draft", "finish", "full"):
                g, steps = blend.graph(copy.deepcopy(main.eng.GRAPH), {**j, "phase": phase, "draft": "draft.png"}, t, t, blend.detail.load(main.eng.GRAPH), lambda x: x)
                for n, x in g.items():
                    for v in x["inputs"].values():
                        if isinstance(v, list) and len(v) == 2 and isinstance(v[1], int):
                            self.assertIn(v[0], g, (phase, n))
                texts = " | ".join(str(x["inputs"].get("text")) for x in g.values())
                if phase != "finish":  # by then everybody is in the picture
                    self.assertEqual([f"look{i}" in texts for i in range(3)], [True] * 3)
                    self.assertEqual(sum(s[0].startswith("Drawing N") for s in steps.values()), 3)
                    self.assertTrue(all(os.path.isfile(os.path.join(t, f"a_bones{i}.png")) for i in range(3)))

    def test_instructions_for_ideas(self):
        with mock.patch.object(vision.store, "settings", lambda: {"ideas": {"nsfw": "Only calm movements."}}), mock.patch.object(vision.store, "known", lambda: ["sfw", "nsfw"]), \
                mock.patch.object(animate, "suggest", lambda f, r: "An adult woman with red hair. She waves."), mock.patch.object(animate, "_item", lambda f: {"rating": f}):
            a, b = vision.choose("sfw", {"mouth": True, "seconds": 4}), vision.write("nsfw", {}, "She waves")
            self.assertTrue(vision.STANDARD["sfw"] in a and vision.STILL in a and "4 second clip" in a and "Follow this before" not in a)
            self.assertIn("Only calm movements.", vision.choose("sfw", {"rating": "nsfw"}))  # another rating for the animation than for the picture
            self.assertTrue("Only calm movements." in b and "Follow this before" in b and vision.STILL not in b and "She waves" in b)
            self.assertEqual(vision.looks("sfw"), "An adult woman with red hair.")
            self.assertRaises(store.Problem, vision.write, "sfw", {}, "A schoolgirl waves")
            self.assertRaises(store.Problem, vision.keep, {"rules": {"nsfw": "like a child"}})

    def test_ideas_from_a_picture_are_read(self):
        two = ["She throws the staff up high.", "She kneels down to the cat."]
        self.assertEqual(vision.actions('ok {"pose": "A mage", "actions": ["%s", "%s"]} bye' % tuple(two)), ("Pose: A mage.", two))
        self.assertEqual(vision.actions('{"pose": "A mage", "actions": ["%s", "%s", "She ' % tuple(two)), ("Pose: A mage.", two))  # cut short
        self.assertEqual(vision.actions('{"actions": ["A child runs up to her.", "%s"]}' % two[0])[1], two[:1])
        for bad in ("", "{}", '{"actions": []}', "[1]"):
            self.assertRaises(store.Problem, vision.actions, bad)
        who = "An adult woman with red hair."
        out = vision.written('{"main": "She throws the staff up high.", "end": "She catches it.", "follow": "Her hair flies up."', who)
        self.assertEqual(out, who + " She throws the staff up high. She catches it. Her hair flies up.")
        for bad in ("{}", '{"main": "She nods."}', '{"main": "She throws the staff up high and laughs like a child."}'):
            self.assertRaises(store.Problem, vision.written, bad, who)

    def test_a_group_goes_through_the_checks(self):
        with tempfile.TemporaryDirectory() as t:
            rows = []
            for i, (name, theme, rating) in enumerate((("Ann Reed", "western", "sfw"), ("Bea Holt", "pirate", "nsfw"), ("Cat Moor", "pirate", "sfw"))):
                self.figures(3)[i].save(os.path.join(t, f"{i}.png"))
                rows.append({"f": f"{i}.png", "name": name, "theme": theme, "rating": rating})
            Image.new("RGB", (50, 50)).save(os.path.join(t, "full.png"))
            rows.append({"f": "full.png", "name": "Dee Lane", "theme": "western", "rating": "sfw"})
            with mock.patch.object(store, "library", lambda: rows), mock.patch.object(store, "sticker_path", lambda f: os.path.join(t, f)):
                r = {"files": ["0.png", "1.png", "2.png"], "together": True, "width": 1920, "height": 1080, "scene": "beach", "count": 2}
                a = wall.jobs(r)
                self.assertEqual((len(a), a[0]["kind"], a[0]["theme"], a[0]["rating"], a[0]["title"]), (2, "wall", "pirate", "nsfw", "Ann Reed and 2 others"))
                b = wall.jobs({**r, "into": "scene", "shape": "portrait"})[0]
                self.assertEqual((b.get("kind"), b["title"], b["theme"], b["scene"], len(b["group"])), (None, "Ann Reed", "western", "beach", 3))
                for bad in (["0.png"], ["0.png", "full.png"]):
                    with self.assertRaises(store.Problem):
                        wall.jobs({**r, "files": bad})

    def test_prompts_cover_every_rating(self):
        for t in store.themes():
            self.assertEqual(rules.ratings(t)[:2], ["sfw", "nsfw"], t)
        self.assertGreater(len(mix.data().people), 100)

    def test_characters_are_adults(self):
        """Words for young people may only stand where they are kept out: in the lists of what to avoid."""
        for d, _, fs in os.walk(os.path.join(HOME, "prompts")):
            for f in fs:
                with open(os.path.join(d, f), encoding="utf8") as h:
                    for n, line in enumerate(h, 1):
                        if store.YOUNG.search(line):
                            self.assertIn("(child, loli, shota, teen, aged down, childlike:1.4)", line, f"{f} line {n}")

    def test_nothing_private(self):
        bad = re.compile(r"[A-Z]:\\\\?Users\\\\?\w+|[\w.]+@(gmail|outlook|hotmail|yahoo)\.\w+", re.I)
        for top in ("app", "prompts", "tools", "engine_parts"):
            for d, _, fs in os.walk(os.path.join(HOME, top)):
                for f in fs:
                    if f.endswith((".py", ".cs", ".txt", ".json", ".md", ".xaml", ".ps1", ".js")):
                        with open(os.path.join(d, f), encoding="utf8", errors="replace") as h:
                            self.assertIsNone(bad.search(h.read()), os.path.join(d, f))


class Older(unittest.TestCase):
    """Libraries of an older version, and characters that get another name."""

    def setUp(self):
        self.was, self.dir = store.settings(), tempfile.mkdtemp(dir=TMP.name)
        self.lib, self.lists = os.path.join(self.dir, "library"), os.path.join(self.dir, "prompts")
        for f, text in {"characters/01_beach.txt": "--- CHARACTERS ---\nAnna O'Berg, lifeguard | (freckles), red hair, green eyes\nAnna O'Bergman | black hair, blue eyes\n",
                        "sfw/01_beach.txt": "--- OUTFITS ---\nAnna O'Berg | beach, (smile), standing, white shirt, blue shorts\nAnna O'Bergman | red dress\n", "themes/01_beach.txt": "sunny\n"}.items():
            p = os.path.join(self.lists, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf8") as t:
                t.write(text)
        self.old = self.draw("beach/Anna_O_Berg/sfw/Anna_O_Berg_sfw_beach_lifeguard_00001_.png")
        self.other = self.draw("beach/Anna_O_Bergman/sfw/Anna_O_Bergman_sfw_beach_00001_.png")
        self.extra = self.draw("beach/Nobody_Known/sfw/Nobody_Known_sfw_beach_00001_.png")
        self.before = {f: store.read_json(store.own(f), None) for f in ("faces.json", "favourites.json", "clothes.json", "characters.json", "upgrade.json")}
        store.save_settings(library=self.lib, prompts=self.lists, wallpapers=os.path.join(self.dir, "walls"), libraries=[{"id": "", "name": "Mine", "path": self.lib}])
        mix._looked = -9.0

    def tearDown(self):
        store.save_settings(**{k: self.was[k] for k in ("library", "prompts", "wallpapers")}, libraries=self.was.get("libraries") or [])
        for f, x in self.before.items():
            p = store.own(f)
            if x is not None:
                store.write_json(p, x)
            elif os.path.exists(p):
                os.remove(p)
        p = os.path.join(store.DATA, "upgrade_lists.json")
        if os.path.exists(p):
            os.remove(p)
        mix._looked = -9.0

    def draw(self, rel):
        p = os.path.join(self.lib, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        Image.effect_noise((40, 60), 50).convert("RGBA").save(p, dpi=(300, 300))
        os.utime(p, (1.6e9, 1.6e9))
        return rel

    def test_an_older_library_is_upgraded_once(self):
        p = store.sticker_path(self.old)
        pixels = Image.open(p).tobytes()
        self.assertGreater(upgrade.lists(), 0)
        self.assertEqual(upgrade.lists(), 0)
        mix._looked = -9.0
        self.assertIn("(freckles:1.1)", mix.data().people["Anna O'Berg"]["look"])
        self.assertTrue(os.path.isfile(os.path.join(store.DATA, "before_upgrade", "characters", "01_beach.txt")))
        got = upgrade.library(store.libraries()[0])
        self.assertEqual((got["written"], got["unknown"], got["failed"]), (2, 1, 0))
        self.assertIsNone(upgrade.library(store.libraries()[0]))
        x = store.prompt_of(self.old)
        self.assertEqual(x["source"], "picture")
        self.assertIn("(smile:1.1)", x["prompt"])
        self.assertNotIn("beach", x["prompt"].split(", "))
        with Image.open(p) as im:
            self.assertEqual(im.tobytes(), pixels)
            self.assertAlmostEqual(im.info["dpi"][0], 300, 0)
        self.assertEqual(int(os.path.getmtime(p)), 1600000000)
        self.assertEqual(store.prompt_of(self.extra)["source"], "none")

    def test_the_example_library_has_its_prompts(self):
        root = example.FROM
        for d, _, fs in os.walk(root):
            for f in [x for x in fs if x.endswith(".png")]:
                with Image.open(os.path.join(d, f)) as im:
                    words = json.loads(im.info["spacelemon"])["prompt"]
                got = pick.cut(words)
                self.assertTrue(got["look"] and got["clothes"] and got["pose"], f)
                self.assertEqual(words, upgrade.clean(words))

    def test_a_character_gets_another_name(self):
        store.write_json(store.own("faces.json"), {"anna o berg": self.old, "anna o bergman": self.other})
        store.write_json(store.own("favourites.json"), {"pictures": [self.old], "people": ["anna o berg"]})
        store.write_json(store.own("clothes.json"), {"anna o berg|beach": self.old})
        store.write_json(store.own("characters.json"), {"names": ["Anna O'Berg"], "born": ["Anna O'Berg"]})
        name, places, made = rename.rename("Anna O Berg", " Bea  Lund ")
        new = "beach/Bea_Lund/sfw/Bea_Lund_sfw_beach_lifeguard_00001_.png"
        self.assertEqual((name, places[""]), ("Bea Lund", {self.old: new}))
        self.assertTrue(os.path.isfile(store.sticker_path(new)))
        self.assertTrue(os.path.isfile(store.sticker_path(self.other)))
        self.assertEqual(store.read_json(store.own("faces.json"), {}), {"bea lund": new, "anna o bergman": self.other})
        self.assertEqual(store.read_json(store.own("favourites.json"), {}), {"pictures": [new], "people": ["bea lund"]})
        self.assertEqual(store.read_json(store.own("clothes.json"), {}), {"bea lund|beach": new})
        self.assertEqual(store.read_json(store.own("characters.json"), {}), {"names": ["Bea Lund"], "born": ["Bea Lund"]})
        mix._looked = -9.0
        self.assertEqual(set(mix.data().people), {"Bea Lund", "Anna O'Bergman"})
        self.assertEqual(mix.data().people["Bea Lund"]["job"], "lifeguard")
        self.assertIn("Bea Lund", mix.data().scenes[("beach", "sfw")])
        self.assertEqual(store.prompt_of(new)["source"], "list")
        j = {"library": "", "title": "Anna O Berg", "stem": "Anna_O_Berg_sfw_beach", "old": self.old, "face_of": "made:anna_o_berg.png", "prompt": "red hair"}
        self.assertTrue(rename.draft(j, "Anna O Berg", name, places, made))
        self.assertEqual(j, {"library": "", "title": "Bea Lund", "stem": "Bea_Lund_sfw_beach", "old": new, "face_of": "made:bea_lund.png", "prompt": "red hair"})
        rename.rename("Bea Lund", "BEA Lund")  # only other capitals
        self.assertIn("BEA_Lund", os.listdir(os.path.join(self.lib, "beach")))

    def test_names_that_are_refused(self):
        for new in ("", "  ", "123", "Anna O'Bergman", "Nobody Known", "A/B", "Bea, nurse", "Schoolgirl Bea", "Anna O Berg"):
            with self.assertRaises(store.Problem, msg=new):
                rename.rename("Anna O Berg", new)
        with self.assertRaises(store.Problem):
            rename.rename("Somebody Else", "Bea Lund")

    def test_a_picture_in_use_keeps_everything_as_it_was(self):
        real = os.rename

        def busy(a, b):
            if a.endswith("_lifeguard_00001_.png"):
                raise PermissionError(a)
            real(a, b)
        with mock.patch.object(rename.os, "rename", busy), mock.patch.object(rename.time, "sleep"):
            with self.assertRaises(store.Problem):
                rename.rename("Anna O Berg", "Bea Lund")
        self.assertTrue(os.path.isfile(store.sticker_path(self.old)))
        self.assertIn("Anna O'Berg", mix.data().people)


class Models(unittest.TestCase):
    def test_list_of_files(self):
        ids = [p["id"] for p in parts.LIST]
        self.assertEqual(len(ids), len(set(ids)))
        for p in parts.LIST:
            self.assertIn(p["need"], ("needed", "recommended", "optional"))
            for f in p["files"]:
                self.assertTrue(parts._allowed(f["url"]), f["url"])
                self.assertEqual(urlsplit(f["page"]).scheme, "https")
                self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
                self.assertGreater(f["size"], 0)
                self.assertTrue(f["licence"])
                parts.path(f)
        self.assertEqual({p["id"] for p in parts.LIST if p["need"] == "needed"}, {"model", "basics", "detailers"})
        self.assertEqual(next(p for p in parts.LIST if p["id"] == "video")["need"], "optional")

    def test_default_detailers_are_on_and_their_files_are_in_the_first_setup(self):
        graph = store.read_json(os.path.join(HOME, "app", "graph.json"), {})
        rows = detail.load(graph)
        self.assertEqual([x["name"] for x in rows], ["Face", "Eyes", "Hands"])
        needed = {f["to"] for p in parts.LIST if p["need"] == "needed" for f in p["files"]}
        for x in rows:
            self.assertTrue(x["on"], x["name"])
            self.assertIn("ultralytics/" + x["model"], needed)

    def test_the_graphics_card_is_cleared_when_nothing_is_drawn(self):
        import engine
        E, sent, left = engine.Engine(), [], [0]
        E.jobs.clear()

        async def post(path, body):
            sent.append((path, body))
            return 200, None

        async def get(path):
            return {"exec_info": {"queue_remaining": left[0]}}
        E.post, E.get = post, get

        def after(s):
            with mock.patch.object(engine.time, "time", lambda: 1000 + s):
                asyncio.run(E.clear())
            return len(sent)
        self.assertEqual([after(0), after(engine.IDLE - 1), after(engine.IDLE), after(engine.IDLE * 9)], [0, 0, 1, 1])  # once is enough
        self.assertEqual(sent, [("/free", {"unload_models": True})])
        E.jobs["a"] = {"id": "a", "status": "waiting"}
        self.assertEqual(after(1000), 1)
        E.parked["a"] = {}  # the queue is paused
        self.assertEqual([after(1001), after(1062)], [1, 2])
        E.jobs.clear()
        E.rest, left[0] = 1, 1  # something else is at work
        self.assertEqual(after(2000), 2)

    def test_the_standard_lora(self):
        import loras
        with tempfile.TemporaryDirectory() as d, mock.patch.object(loras, "folder", lambda: d):
            for mine, there, want in (([], False, []), ([], True, [.8]), ([{**loras.STANDARD, "on": False}], True, []), ([{**loras.STANDARD, "strength": .5}], True, [.5])):
                if there:
                    open(os.path.join(d, loras.STANDARD["file"]), "w").close()
                with mock.patch.object(store, "settings", lambda: {"loras": mine}):
                    self.assertEqual([x["strength"] for x in loras.chosen("")], want)
        f = next(f for p in parts.LIST for f in p["files"] if f["to"] == "loras/" + loras.STANDARD["file"])
        self.assertTrue(f["sign_in"])

    def test_other_sites_are_refused(self):
        for u in ("http://huggingface.co/x", "https://example.com/x", "https://huggingface.co.example.com/x", "file:///c:/x"):
            self.assertFalse(parts._allowed(u), u)

    def test_files_stay_in_the_models_folder(self):
        with self.assertRaises(store.Problem):
            parts.path({"to": "../../../outside.txt"})

    def test_nothing_without_a_yes(self):
        for agreed in (None, False, "yes", 1):
            with self.assertRaises(store.Problem):
                parts.download(["model"], agreed)

    def test_another_illustrious_model_works(self):
        d = os.path.join(TMP.name, "models")
        os.makedirs(d, exist_ok=True)
        head = json.dumps({"conditioner.embedders.1.model.x": {"dtype": "F16", "shape": [1], "data_offsets": [0, 2]}}).encode()
        with open(os.path.join(d, "someIllustrious_v1.safetensors"), "wb") as f:
            f.write(len(head).to_bytes(8, "little") + head + b"\0\0")
        with open(os.path.join(d, "broken.safetensors"), "wb") as f:
            f.write(b"nothing")
        store.save_settings(model_folders=[d])
        try:
            self.assertEqual(store.model(), "someIllustrious_v1.safetensors")
            self.assertTrue(face.fits(os.path.join(d, "someIllustrious_v1.safetensors")))
            with open(os.path.join(d, store.DEFAULT_MODEL), "wb") as f:  # the WAI model goes first when it is there
                f.write(b"x")
            self.assertEqual(store.model(), store.DEFAULT_MODEL)
            os.remove(os.path.join(d, store.DEFAULT_MODEL))
        finally:
            store.save_settings(model_folders=[])
        self.assertEqual(store.usable(), "")


class Downloads(unittest.TestCase):
    """The transfer itself, with a site on this computer."""

    @classmethod
    def setUpClass(cls):
        cls.body, cls.asked, cls.cut = os.urandom(3_000_000), [], True

        class Site(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/signin":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.end_headers()
                    self.wfile.write(b"<html>")
                    return
                at = int((re.match(r"bytes=(\d+)-", self.headers.get("Range") or "") or [0, 0])[1])
                cls.asked.append(at)
                self.send_response(206 if at else 200)
                self.send_header("Content-Length", str(len(cls.body) - at))
                self.end_headers()
                if cls.cut:  # the line breaks once, in the middle
                    cls.cut = False
                    self.wfile.write(cls.body[:1_500_000])
                    return
                self.wfile.write(cls.body[at:])
        cls.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.site.serve_forever, daemon=True).start()
        cls.was = parts.LIST, parts.ROOT, parts.TRY
        parts.ROOT, parts.TRY = os.path.join(TMP.name, "got"), "test"
        os.makedirs(parts.ROOT, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        parts.LIST, parts.ROOT, parts.TRY = cls.was
        cls.site.shutdown()

    def get(self, path, right=True):
        f = {"to": "x" + path + ".bin", "url": f"http://127.0.0.1:{self.site.server_port}{path}", "page": "https://huggingface.co/x", "licence": "x", "size": len(self.body),
             "sha256": hashlib.sha256(self.body).hexdigest() if right else "0" * 64}
        parts.LIST = [{"id": "t", "name": "t", "need": "optional", "about": "", "files": [f]}]
        parts.download(["t"], True)
        end = time.time() + 40
        while parts.NOW["busy"] and time.time() < end:
            time.sleep(.05)
        return f

    def test_continues_after_a_break(self):
        f = self.get("/ok")
        self.assertEqual(parts.NOW["error"], "")
        self.assertTrue(parts.here(f))
        self.assertEqual(len(self.asked), 2)
        self.assertGreater(self.asked[1], 0)

    def test_wrong_checksum_is_not_used(self):
        type(self).cut = False
        f = self.get("/wrong", right=False)
        self.assertIn("not the file it should be", parts.NOW["error"])
        self.assertFalse(os.path.exists(parts.path(f)) or os.path.exists(parts.path(f) + ".part"))

    def test_sign_in_page_is_not_a_file(self):
        f = self.get("/signin")
        self.assertIn("sign in", parts.NOW["error"])
        self.assertFalse(parts.here(f))


class Wallpapers(unittest.TestCase):
    def test_sizes(self):
        for _, rows in wall.SIZES:
            for w, h, _ in rows:
                wall.check(w, h)
                bw, bh = wall.base(w, h)
                self.assertEqual((bw % 64, bh % 64), (0, 0))
                self.assertLess(abs(bw / bh / (w / h) - 1), .06, (w, h))
        for w, h in ((100, 100), (6000, 1000), (5120, 700), (640, 2000)):
            with self.assertRaises(store.Problem):
                wall.check(w, h)


class Server(unittest.TestCase):
    """The app's own server, without the engine."""

    def test_only_its_own_window_may_use_it(self):
        from aiohttp.test_utils import TestClient, TestServer

        async def go():
            main.HOSTS.clear()
            async with TestClient(TestServer(main.app)) as c:
                main.HOSTS.add(f"127.0.0.1:{c.port}")
                for path in ("/api/state", "/api/parts", "/api/advanced", "/api/libraries", "/api/library", "/api/themes", "/api/wallpapers", "/api/setup"):
                    r = await c.get(path)
                    self.assertEqual(r.status, 200, path)
                self.assertFalse((await (await c.get("/api/parts")).json())["ready"])
                self.assertEqual((await c.get("/api/state", headers={"Origin": "https://example.com"})).status, 403)
                self.assertEqual((await c.post("/api/parts/download", json={"ids": ["model"], "agreed": True})).status, 403)
                r = await c.post("/api/parts/download", json={"ids": ["model"]}, headers={"X-Studio": "1"})
                self.assertEqual(r.status, 400)
                main.THERE = lambda: False  # its window was closed: the next window must start its own server
                try:
                    self.assertEqual((await c.get("/api/state")).status, 503)
                finally:
                    main.THERE = lambda: True
        asyncio.run(go())


class Packs(unittest.TestCase):
    """Importing prompt files for ratings."""
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.prompts = os.path.join(self.dir, "prompts")
        for p, t in {"sfw/rating.txt": "--- COMMON PROMPT ---\n1girl, adult woman, {prompt}\n--- NEGATIVE ---\nchild, lowres\n", "sfw/01_beach.txt": "Ann Lee | sun hat, smile\n"}.items():
            self.put(os.path.join(self.prompts, p), t)
        self.was = store.settings
        now = {**store.settings(), "prompts": self.prompts}
        store.settings = lambda: now

    def tearDown(self):
        store.settings = self.was
        shutil.rmtree(self.dir, ignore_errors=True)

    def put(self, p, text):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf8") as f:
            f.write(text)
        return p

    def zip(self, files):
        p = os.path.join(self.dir, "pack.zip")
        with zipfile.ZipFile(p, "w") as z:
            for k, v in files.items():
                z.writestr(k, v)
        return p

    def read(self, rel):
        with open(os.path.join(self.prompts, rel), encoding="utf8") as f:
            return f.read()

    def test_a_zip_adds_a_new_rating(self):
        """Also a pack of an older version, with a shared prompt for a rating: every theme gets that rating."""
        z = self.zip({"My pack/nsfw+/rating.txt": "--- COMMON PROMPT ---\n1girl, adult woman, {prompt}, zz glow\n--- NEGATIVE ---\nchild, teen\n", "My pack/nsfw+/01_beach.txt": "Ann Lee | red coat\nEve Orr | blue coat\n", "My pack/read me.txt": "hello"})
        seen = packs.look([z])
        self.assertIn(("nsfw+", 2, 2, True), [(r["name"], r["files"], r["prompts"], r["new"]) for r in seen["ratings"]])
        self.assertEqual(store.ratings(), ["sfw", "nsfw"])  # looking changes nothing
        self.assertEqual(packs.take([z])["prompts"], 2)
        self.assertEqual(store.ratings(), ["sfw", "nsfw", "nsfw+"])
        for t in ("beach", "fantasy"):
            self.assertIn("zz glow", rules.of(t, "nsfw+")["positive"])
        self.assertFalse([f for _, _, fs in os.walk(self.prompts) for f in fs if f == "rating.txt"])

    def test_a_zip_with_themes(self):
        one = lambda words: json.dumps({"theme": "zz moon", "ratings": {"PG": {"women": {"positive": words, "negative": "", "tops": {"normal": ["shirt"]}}}}})
        z = self.zip({"Pack/themes/zz_moon.json": one("moon base")})
        self.assertEqual([(r["name"], r["files"], r["prompts"]) for r in packs.look([z])["ratings"]], [("sfw", 1, 1)])
        self.assertEqual(packs.take([z])["files"], 1)
        self.assertEqual(rules.of("zz_moon", "sfw")["positive"], "{prompt}, moon base")
        packs.take([self.zip({"Pack/themes/zz_moon.json": one("other")})])
        self.assertEqual(rules.of("zz_moon", "sfw")["positive"], "{prompt}, moon base")  # the person's own stays

    def test_own_lines_stay_unless_replaced(self):
        z = self.zip({"sfw/beach.txt": "ann lee |  Sun hat, smile\nEve Orr | blue coat\n"})
        self.assertEqual(packs.look([z])["ratings"][0]["there"], 1)
        self.assertEqual(packs.take([z])["prompts"], 1)
        self.assertEqual(self.read("sfw/01_beach.txt").splitlines(), ["Ann Lee | sun hat, smile", "Eve Orr | blue coat"])
        self.assertEqual(packs.take([z])["files"], 0)
        packs.take([z], replace=True)
        kept = [f for d, _, fs in os.walk(os.path.join(store.DATA, "removed")) for f in fs if "prompts_" in d]
        self.assertIn("01_beach.txt", kept)

    def test_loose_files_need_a_rating(self):
        p = self.put(os.path.join(self.dir, "Downloads", "04_western.txt"), "Ann Lee | brown hat\n")
        self.assertEqual(packs.look([p])["ratings"][0]["name"], "")
        self.assertEqual(packs.look([os.path.dirname(p)])["ratings"][0]["name"], "")  # a folder is not a rating just because it has text in it
        for r in ("", "../x", "Downloads"):
            with self.assertRaises(store.Problem):
                packs.take([p], r)
        packs.take([p], "nsfw")
        self.assertIn("brown hat", self.read("nsfw/04_western.txt"))

    def test_adults_only(self):
        z = self.zip({"nsfw/01_beach.txt": "Ann Lee | red coat\nEve Orr | teenager, blue coat\n", "nsfw/02_school_kids.txt": "Ann Lee | coat\n", "teen/rating.txt": "--- COMMON PROMPT ---\nx\n", "teen/a.txt": "Ann Lee | coat\n"})
        self.assertEqual(packs.look([z])["left"], 1)
        packs.take([z], "nsfw")
        self.assertNotIn("teenager", self.read("nsfw/01_beach.txt"))
        self.assertNotIn("teen", os.listdir(self.prompts))

    def test_nothing_lands_outside_the_prompts_folder(self):
        packs.take([self.zip({"../../nsfw/..\\..\\evil.txt": "Ann Lee | coat\n", "nsfw/a.exe": "x", "C:/nsfw/b.txt": "Ann Lee | hat\n"})], "nsfw")
        every = [os.path.relpath(os.path.join(d, f), self.dir) for d, _, fs in os.walk(self.dir) for f in fs]
        self.assertTrue(all(x.startswith("prompts") or x == "pack.zip" for x in every), every)
        self.assertFalse([x for x in every if x.endswith(".exe")])

    def test_other_files_are_refused(self):
        bad = self.put(os.path.join(self.dir, "bad.zip"), "not a zip")
        for p in (bad, self.put(os.path.join(self.dir, "x.txt"), "just a letter"), os.path.join(self.dir, "none.zip")):
            with self.assertRaises(store.Problem):
                packs.look([p])

    def test_the_app_comes_with_two_ratings(self):
        have = {x for x in os.listdir(os.path.join(HOME, "prompts")) if os.path.isdir(os.path.join(HOME, "prompts", x))}
        self.assertEqual(have - {"characters", "themes"}, {"sfw", "nsfw"})

    def test_the_optional_pack_can_be_imported(self):
        sys.path.insert(0, os.path.join(HOME, "tools"))
        import pack_prompts
        with zipfile.ZipFile(pack_prompts.ZIP) as z:
            self.assertEqual({n: z.read(n) for n in z.namelist()}, pack_prompts.files(), "run tools/pack_prompts.py")
        seen = packs.look([pack_prompts.ZIP])
        self.assertEqual([r["name"] for r in seen["ratings"]], ["nsfw+", "nsfw++"])
        self.assertEqual(seen["left"], 0)
        packs.take([pack_prompts.ZIP])
        self.assertEqual(store.ratings(), ["sfw", "nsfw", "nsfw+", "nsfw++"])


class RandomLook(unittest.TestCase):
    def test_new_characters_without_a_prompt(self):
        """Everybody gets a look of their own, without clothes in it, and always an adult."""
        looks = {store.choose(store.LOOK) for _ in range(40)}
        self.assertGreater(len(looks), 30)
        for x in looks:
            self.assertNotIn("{", x)
            self.assertIn("mature female", mix.split(x, "Ann Lee")[0])
            store.final_prompt(x, "", "")


class Background(unittest.TestCase):
    def test_marked_part(self):
        """The flat background goes, shaded white clothes and everything outside the mark stay."""
        import numpy as np
        from PIL import Image
        import edit
        px = np.full((300, 300, 4), 255, np.uint8)
        px[60:240, 60:240, :3] = 20  # a figure with a dark line around it
        px[70:230, 70:150, :3] = np.linspace(215, 255, 160)[:, None, None]  # white clothes, with a shadow
        px[100:130, 180:210, :3] = 255  # a gap
        mark = np.zeros((300, 300, 4), np.uint8)
        mark[80:290, 40:260] = 255
        new = np.asarray(edit.unback(Image.fromarray(px, "RGBA"), Image.fromarray(mark, "RGBA")))
        self.assertEqual(new[115, 195, 3], 0)
        self.assertEqual(new[280, 150, 3], 0)
        self.assertTrue((new[80:220, 75:145, 3] == 255).all())
        self.assertTrue((new[:80] == px[:80]).all())
        page = np.asarray(edit.unback(Image.fromarray(px, "RGBA"), Image.fromarray(mark, "RGBA"), solid=True))
        self.assertTrue((page[..., 3] == 255).all())
        with self.assertRaises(store.Problem):
            edit.unback(Image.fromarray(px, "RGBA"), Image.fromarray(mark * 0, "RGBA"))


class Shapes(unittest.TestCase):
    def test_level_poses_are_wide(self):
        for x in ("lying", "red hair, on back, smile", "lying on stomach", "lying down", "on her side", "(lying on back, coat:1.2)", "sleeping", "reclining on a couch", "face down", "sunbathing", "doing push-ups"):
            self.assertTrue(store.level(x), x)
        for x in ("standing", "weapon on back", "sleeping, sitting", "sitting on stool", "hand on side", "backpack on back", "leaning back", "underlying glow", ""):
            self.assertFalse(store.level(x), x)

    def test_larger_page(self):
        """Another try gets more room in the same shape, and never too much."""
        import engine
        for w, h in [*engine.PAGE.values(), *engine.SIZES.values()]:
            last = w * h
            for n in range(1, engine.TRIES + 1):
                W, H = engine.larger(w, h, n)
                self.assertTrue(last <= W * H <= engine.MOST * 1.02, (w, h, n, W, H))
                self.assertLess(abs(W / H / (w / h) - 1), .01)
                self.assertEqual((W % 8, H % 8), (0, 0))
                last = W * H

    def test_best_try_in_the_right_size(self):
        import engine
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as d:
            old, engine.DRAFTS = engine.DRAFTS, d
            try:
                os.makedirs(os.path.join(d, "a"))
                j = {"id": "a", "shape": "landscape"}
                for n, foot in enumerate((600, 300, 700, 400)):  # how wide the figure is where it leaves the page
                    w, h = engine.larger(1344, 896, n)
                    im = Image.new("RGB", (w, h), "white")
                    ImageDraw.Draw(im).rectangle((500, 200, 500 + foot, h), fill="navy")
                    im.save(os.path.join(d, "a", f"{n}.png"))
                    more, name = engine.Engine.settle(j, f"{n}.png")
                    self.assertEqual(more, n < 3)
                self.assertEqual(name, "1.png")
                with Image.open(os.path.join(d, "a", name)) as im:
                    self.assertEqual(im.size, (1344, 896))
            finally:
                engine.DRAFTS = old

    def test_white_border(self):
        """The page is larger than what is painted. A figure counts as cut off at the edge of what is painted, and the picture that is kept has one border."""
        import engine
        import wall
        from PIL import Image, ImageDraw
        b, page = wall.BORDER, (864, 1152)
        g = {"12": {"class_type": "EmptyLatentImage", "inputs": {"width": 864, "height": 1152, "batch_size": 1}}, "13": {"inputs": {}}, "101": {}}
        with tempfile.TemporaryDirectory() as d:
            fig = os.path.join(d, "p.png")
            Image.new("RGB", page, "red").save(fig)
            self.assertTrue(wall.white(g, True, fig))
            with Image.open(fig) as im:
                self.assertEqual((im.size, im.getpixel((b - 1, 300)), im.getpixel((b + 1, 300))), (wall.framed(*page), (0, 0, 0), (255, 0, 0)))
        self.assertEqual((g["67"]["inputs"]["width"], g["67"]["inputs"]["height"], g["68"]["inputs"]["width"], g["68"]["inputs"]["height"]), (*wall.framed(*page), *(v + 2 * wall.FADE for v in page)))
        self.assertEqual(g["13"]["inputs"]["latent_image"], ["72", 0])
        g["13"]["inputs"]["model"] = ["201", 0]
        wall.fade(g)
        self.assertEqual((g["77"]["inputs"]["model"], g["13"]["inputs"]["model"]), (["201", 0], ["77", 0]))
        self.assertFalse(wall.white({"13": {"inputs": {}}}, True))  # nothing is painted into a white page: no border
        for foot, more in ((700, False), (1152 + 10, False), (1152 + wall.FADE, True)):  # a little into the border is not cut off
            with tempfile.TemporaryDirectory() as d, mock.patch.object(engine, "DRAFTS", d):
                os.makedirs(os.path.join(d, "a"))
                im = Image.new("RGB", wall.framed(*page), "white")
                ImageDraw.Draw(im).rectangle((b + 100, b + 200, b + 700, b + foot - 1), fill="navy")
                im.save(os.path.join(d, "a", "0.png"))
                self.assertEqual(engine.Engine.settle({"id": "a", "border": True}, "0.png")[0], more)
        big = engine.larger(*page, 2)
        im = Image.new("RGB", wall.framed(*big), "white")
        ImageDraw.Draw(im).rectangle((b, b, b + big[0] - 1, b + big[1] - 1), fill="navy")
        out = wall.frame(im, *page, True)
        self.assertEqual((out.size, out.getpixel((b - 2, 500)), out.getpixel((b + 2, 500))), (wall.framed(*page), (255, 255, 255), (0, 0, 128)))

    def test_background_never_asks_for_a_white_page(self):
        common = "1girl, (solo:1.0), adult_woman, (full_body, wide_shot:1.2), (white_background, simple_background:1.2), {prompt}, elf, masterpiece"
        with_, _ = wall.behind("red hair, green dress", common, "", "forest glade, flowers", rating="sfw")
        self.assertIn("forest glade", with_)
        for x in ("white background", "simple background", "white_background"):
            self.assertNotIn(x, with_)
        without, _ = wall.behind("red hair, green dress", common, "", "", rating="sfw")
        self.assertTrue(without.startswith(wall.WHITE))
        self.assertEqual(without.replace("_", " ").count("white background"), 1)

    def test_one_person_only(self):
        """Two people: drawn again up to three times, with another seed. One person who is cut off is still better than two."""
        import engine
        import people
        from PIL import Image, ImageDraw

        def drawn(d, n, foot=0):
            im = Image.new("RGB", (1344, 896), "white")
            ImageDraw.Draw(im).rectangle((500, 200, 700 + foot, 896 if foot else 700), fill="navy")
            im.save(os.path.join(d, "a", f"{n}.png"))
            return f"{n}.png"
        for fits, seen, feet, steps, best, pair in ((True, [1, 1, 0], [0, 0, 0], [1, 1, 0], "2.png", False), (True, [1, 1, 1, 1], [0] * 4, [1, 1, 1, 0], "0.png", True),
                                                    (False, [1, 0], [0, 400], [1, 0], "1.png", False), (True, [0], [0], [0], "0.png", False)):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(engine, "DRAFTS", d), mock.patch.object(people, "several", mock.Mock(side_effect=[bool(x) for x in seen])):
                os.makedirs(os.path.join(d, "a"))
                j = {"id": "a", "shape": "landscape"}
                for n, foot in enumerate(feet):
                    more, name = engine.Engine.settle(j, drawn(d, n, foot), fits)
                    self.assertEqual(more, bool(steps[n]), (seen, n))
                    self.assertEqual(j["page"], [1344, 896])
                self.assertEqual((name, j["pair"], j.get("pairs", 0), j.get("try", 0)), (best, pair, sum(steps), 0))
        new = {"mode": "new", "scene": ""}
        self.assertTrue(engine.Engine.may_check({**new, "crop": True}))
        for x in ({"mode": "redraw"}, {"scene": "beach"}, {"kind": "wear"}):
            self.assertFalse(engine.Engine.may_check({**new, **x}))

    def test_drawing_is_what_was_asked(self):
        import match
        import read
        known = frozenset(("cup", "holding cup", "adjusting headwear"))
        with mock.patch.object(read, "names", lambda: known):
            for got, prompt, what in (
                    ({"blue hair": .9, "green eyes": .8}, "(black hair:1.1), green eyes", set()),  # blue light on black hair
                    ({"blonde hair": .9, "green eyes": .8}, "long hair, black hair, green eyes", {"hair"}),
                    ({"blonde hair": .9, "black hair": .3}, "black hair", set()),
                    ({"blonde hair": .5}, "black hair", set()),  # not sure
                    ({"red eyes": .9, "red hair": .9}, "light blue eyes, red hair", {"eyes"}),
                    ({"red eyes": .9, "heterochromia": .8}, "blue eyes", set()),
                    ({"blonde hair": .9}, "black hair, multicolored hair", set()),
                    ({"blonde hair": .9}, "long hair", set()),
                    ({"cup": .6, "solo": .9}, "holding cup", set()),
                    ({"solo": .9}, "holding cup, smile", {"held"}),
                    ({"solo": .9}, "adjusting headwear", set()),  # only things they hold
                    ({"solo": .9}, "holding feather", set()),  # the reader does not know this one
                    ({}, "black hair, holding cup", set())):  # no reader
                self.assertEqual(set(match.wrong(got, prompt)), what, (got, prompt))
        self.assertIn("blonde, but the prompt says black", match.wrong({"blonde hair": .9}, "black hair")["hair"])

    def test_wrong_drawing_is_made_again(self):
        """The wrong hair: twice. Nothing in the hand: once. Then the best one is used, and only the hair gets a remark."""
        import engine
        import match
        import people
        from PIL import Image, ImageDraw
        hair, doing = {"hair": "The hair looks blue."}, {"held": ""}
        for seen, steps, best, left in (([hair, {}], [1, 0], "1.png", {}), ([hair, hair, hair], [1, 1, 0], "0.png", hair), ([doing, doing], [1, 0], "0.png", doing),
                                        ([doing, {}], [1, 0], "1.png", {}), ([{**hair, **doing}, doing], [1, 0], "1.png", doing), ([{}], [0], "0.png", {})):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(engine, "DRAFTS", d), mock.patch.object(people, "several", lambda *a: False), mock.patch.object(match, "seen", lambda im: {}), \
                    mock.patch.object(match, "wrong", mock.Mock(side_effect=[dict(x) for x in seen])):
                os.makedirs(os.path.join(d, "a"))
                j = {"id": "a", "shape": "landscape", "prompt": "x"}
                for n, step in enumerate(steps):
                    im = Image.new("RGB", (1344, 896), "white")
                    ImageDraw.Draw(im).rectangle((500, 200, 700, 700), fill="navy")
                    im.save(os.path.join(d, "a", f"{n}.png"))
                    more, name = engine.Engine.settle(j, f"{n}.png")
                    self.assertEqual(more, bool(step), (seen, n))
                self.assertEqual((name, j["wrong"]), (best, left))

    def test_people_are_counted(self):
        import numpy
        import people
        import pose
        import read
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (1344, 896), "white")
        ImageDraw.Draw(im).rectangle((200, 200, 400, 800), fill="navy")
        ImageDraw.Draw(im).rectangle((800, 200, 1000, 800), fill="navy")
        with mock.patch.object(read, "here", lambda: True):
            for got, two in (({"solo": .95}, False), ({"2girls": .7, "multiple girls": .6}, True), ({"solo": .8, "multiple views": .5}, False), ({}, False)):
                with mock.patch.object(read, "scores", lambda im: got):
                    self.assertEqual(people.several(im), two, got)
            with mock.patch.object(read, "scores", mock.Mock(side_effect=OSError("x"))):
                self.assertFalse(people.several(im))
        for sure, two in ((.8, True), (.1, False)):
            with mock.patch.object(read, "here", lambda: False), mock.patch.object(pose, "READER", __file__), mock.patch.object(pose, "_find", lambda rgb: (numpy.zeros((133, 2)), numpy.full(133, sure))):
                self.assertEqual(people.several(im), two)
        self.assertEqual(people._apart(Image.new("RGB", (300, 300), "white")), 0)

    def test_a_little_cut_off(self):
        """Only the missing strip is drawn, once; the rest of the picture is not touched."""
        import edit
        import engine
        import numpy as np
        from PIL import Image, ImageDraw
        for side, box in {"bottom": (300, 400, 380, 1344), "top": (300, 0, 380, 900), "left": (0, 600, 500, 660), "right": (400, 600, 896, 660)}.items():
            with tempfile.TemporaryDirectory() as d, mock.patch.object(engine, "DRAFTS", d), mock.patch.object(engine, "INPUT", d):
                os.makedirs(os.path.join(d, "a"))
                im = Image.new("RGB", (896, 1344), "white")
                ImageDraw.Draw(im).rectangle(box, fill="navy")
                im.save(os.path.join(d, "a", "0.png"))
                j = {"id": "a"}
                more, _ = engine.Engine.settle(j, "0.png")
                self.assertTrue(more and j["grow"] and not j.get("try"), side)
                with Image.open(os.path.join(d, "a_wide.png")) as wide, Image.open(os.path.join(d, "a_strip.png")) as strip:
                    page, mark = np.asarray(wide).astype(int), np.asarray(strip)
                self.assertLess(abs(page.shape[1] / page.shape[0] - 896 / 1344), .01)
                self.assertLess((mark > 0).mean(), .15)
                done = page.copy()
                done[mark > 0] = 250  # drawn: background that is not quite white
                Image.fromarray(done.astype(np.uint8)).save(os.path.join(d, "a", "1.png"))
                more, name = engine.Engine.settle(j, "1.png")
                self.assertEqual((more, name), (False, "1.png"), side)
                self.assertFalse(os.path.isfile(os.path.join(d, "a_wide.png")))
                with Image.open(os.path.join(d, "a", name)) as out:
                    self.assertEqual(out.size, (896, 1344))
                    self.assertFalse(engine.cut_sides(out))

    def test_another_shape_gives_room(self):
        import engine
        self.assertGreater(1 / 1.4, engine.other_shape(960, 1280, {"bottom": .5})[0] / engine.other_shape(960, 1280, {"bottom": .5})[1])
        W, H = engine.other_shape(896, 1344, {"left": .5})
        self.assertGreater(W / H, 896 / 1344)
        self.assertEqual(engine.other_shape(960, 1280, {"left": .5, "top": .5}), (960, 1280))

    def test_size_for_the_pose(self):
        """Upright characters get the size that keeps the page white, a scene its larger one, and every size is one the model can draw without a rest."""
        import engine
        for text, want in {"standing, red hair": "portrait", "sitting, chair": "portrait", "red hair": "portrait", "(lying:1.1), dress": "landscape", "on back, legs up": "square", "bent over, boots": "square", "bent over, from behind": "portrait", "split": "landscape"}.items():
            self.assertEqual(engine.shape_of(text), want, text)
        some = lambda text, figure=None: [engine.shape_of(text, n, figure) for n in range(200)]
        got = some("sitting, (spread legs:1.1)")
        self.assertTrue(70 < got.count("landscape") < 130)  # about half, and the same seed always gives the same
        self.assertEqual(set(got), {"portrait", "landscape"})
        self.assertEqual(got, some("sitting, (spread legs:1.1)"))
        self.assertEqual(set(some("standing, spread legs")) | set(some("sitting")), {"portrait"})
        self.assertEqual(set(some("lying, on back, spread legs")), {"square", "landscape"})
        self.assertEqual(set(some("lying, legs up, spread legs")), {"square"})
        for theme in store.themes():
            self.assertEqual(set(some(f"{', '.join(rules.own_words(theme))}, sitting, spread legs")), {"portrait", "landscape"}, theme)
        tall, broad = [[.4, .1], [.6, .9]], [[.1, .3], [.9, .8]]
        self.assertEqual(set(some("spread legs", {"w": 832, "h": 1216, "points": tall})), {"portrait"})
        self.assertEqual(set(some("spread legs", {"w": 832, "h": 1216, "points": broad})), {"portrait", "landscape"})
        self.assertEqual(set(some("spread legs", {"w": 1344, "h": 896, "points": broad})), {"landscape"})
        self.assertEqual((engine.SIZES["portrait"], engine.PAGE["portrait"], engine.SIZES["landscape"]), ((960, 1280), (960, 1280), (1280, 960)))
        self.assertTrue(all(max(s) >= 1280 for s in engine.ROOM))
        self.assertEqual({round(max(s) / min(s), 3) for s in (*engine.PAGE.values(), *engine.SCENE.values(), *duo.PAGE.values())}, {1.333})
        for w, h in [*engine.ROOM, *engine.PAGE.values(), *engine.SCENE.values(), *(engine.larger(*s, n) for s in engine.ROOM for n in range(4))]:
            self.assertEqual((w % 32, h % 32), (0, 0), (w, h))
            self.assertTrue(990_000 <= w * h <= engine.MOST * 1.03, (w, h))

    def test_older_pose_is_not_stretched(self):
        """A pose saved on 960 x 1280 is drawn on the upright page of today with the same proportions, and a scene keeps its larger page."""
        import engine
        import pose
        pts = [[.5, .1], [.8, .5]] + [None] * 16
        for more, page in (({}, engine.SIZES["portrait"]), ({"scene": "beach", "shape": "portrait"}, engine.SCENE["portrait"])):
            seen = []
            g = {"10": {}, "11": {}, "12": {}, "3": {}, "13": {"inputs": {}}}
            with tempfile.TemporaryDirectory() as d, mock.patch.object(os.path, "isfile", lambda x: True), mock.patch.object(pose, "draw", lambda p, W, H: seen.append((p, W, H)) or Image.new("RGB", (8, 8))):
                pose.put(g, {"id": "a", "pose": {"w": 960, "h": 1280, "strength": .8, "points": pts}, **more}, d)
            p, W, H = seen[0]
            self.assertEqual((W, H), page)
            self.assertEqual((g["12"]["inputs"]["width"], g["12"]["inputs"]["height"]), page)
            dx, dy = (p["points"][1][0] - p["points"][0][0]) * W, (p["points"][1][1] - p["points"][0][1]) * H
            self.assertAlmostEqual(dx / dy, .3 * 960 / (.4 * 1280), 3)

    def test_pose_on_another_shape(self):
        import pose
        p = {"w": 896, "h": 1344, "strength": .8, "points": [[.5, .1], [.5, .9]] + [None] * 16}
        q = pose.onto(p, 1344, 896)
        self.assertAlmostEqual(q["points"][0][0], .5)
        self.assertAlmostEqual(q["points"][1][1], .9)


class Men(unittest.TestCase):
    def test_who_is_a_man(self):
        for text, want in {"adult man, red hair": True, "Male_Focus, beard": True, "1boy, solo, hat": True, "1boy, red hair": False, "red hair, smile": False, "": False}.items():
            self.assertEqual(store.man(text), want, text)

    def test_shared_prompt_of_a_man(self):
        c, n = mix.shared("noir", "sfw", True)
        full, neg = store.final_prompt("adult man, beard, black suit", c, n)
        for x in ("1boy", "solo", "adult man", "(mature male:1.2)", "beard"):
            self.assertIn(x, full.split(", "))
        self.assertNotRegex(full, r"1girl|woman|female|long gloves|victory rolls|revealing")
        self.assertEqual(neg, f"{store.led(n)}, {store.AGE_NEGATIVE}")
        woman = store.final_prompt("red hair", *mix.shared("noir", "sfw"))[0].split(", ")
        self.assertTrue({"1girl", "(solo:1.3)", "adult female", "adult woman"} <= set(woman))
        with self.assertRaises(store.Problem):
            store.final_prompt("adult man, young boy", c, n)

    def test_men_and_women_keep_their_own_outfits(self):
        d = mix.data()
        men = {n for n, p in d.people.items() if p["man"]}
        self.assertGreater(len(men), 100)
        for t in store.themes():
            for man in (True, False):
                self.assertTrue(all((mix.base(n) in men) == man for n in mix.outfits(t, "sfw", man)), t)
        m = mix.mix("", "pirate", "nsfw", text="adult man, red hair")
        self.assertTrue(m["man"] and not m["lent"] and m["scene"])  # the theme has clothes of its own for this rating

    def test_no_shirt_stays_with_the_outfit(self):
        import animate
        import wear
        text = "adult man, smile, topless male, red shorts"
        self.assertEqual(wear.parts(text)[0], ["topless male", "red shorts"])
        self.assertEqual(animate._worn({"prompt": text}), ["red shorts"])
        self.assertNotIn("topless male", wear.dress(text, ["white shirt", "blue jeans"]))
        for (t, r), rows in mix.data().scenes.items():
            for n, x in rows.items():
                if "topless male" in mix.tags(x):
                    self.assertTrue(mix.data().people[mix.base(n)]["man"], n)

    def test_names_and_movements(self):
        import animate
        self.assertIn(store.random_name(man=True).split()[0], [x for s in names.SETS for x in s.men])
        self.assertEqual(animate._his("An adult woman. She turns her head and winks with her eyes; it suits her."), "An adult man. He turns his head and winks with his eyes; it suits him.")


class CameWith(unittest.TestCase):
    """What the app starts with: the settings of the one where the versions are made."""

    def test_settings(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "DATA", d), mock.patch.object(published, "_record", lambda: os.path.join(d, "published.json")), mock.patch.object(wall, "follow", lambda was: "x"):
            now = store.settings()
            self.assertEqual({k: now[k] for k in store.CAME}, store.CAME)
            self.assertEqual((now["publisher"], now["loras"], now["negative"]), (False, [], ""))
            store.save_settings(crop=True)
            self.assertEqual(store.read_json(os.path.join(d, "settings.json"), {}), {"crop": True})  # nothing that nobody changed
            old = {"pose_weight": .5, "tags": {"pose": 2, "actions": 1, "special": 3, "intimate": 2}, "crop": True, "four": False}
            store.write_json(os.path.join(d, "settings.json"), old)  # 1.8 wrote everything down
            published.follow()
            self.assertEqual(store.read_json(os.path.join(d, "settings.json"), {}), {"crop": True, "four": False})
            self.assertEqual(store.settings()["pose_weight"], store.CAME["pose_weight"])
            store.save_settings(pose_weight=.8)
            published.follow()
            self.assertEqual(store.settings()["pose_weight"], .8)  # a choice stays
            with mock.patch.object(store, "CAME", {**store.CAME, "pose_weight": .6}):
                published.follow()
            self.assertEqual(store.settings()["pose_weight"], .8)

    def test_detailers(self):
        with open(os.path.join(HOME, "app", "graph.json"), encoding="utf8") as f:
            rows = detail.built_in(json.load(f))
        self.assertEqual(set(detail.CAME), {x["id"] for x in rows})
        for x in rows:
            self.assertTrue(all(a <= x[k] <= b for k, (a, b) in detail.LIMITS.items()), x)
            self.assertEqual({k: x[k] for k in detail.CAME[x["id"]]}, detail.CAME[x["id"]])

    def test_backgrounds_follow(self):
        """New ones come into the list, and what somebody changed, wrote or took out stays that way."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "settings", lambda: {"prompts": d}):
            p = os.path.join(d, "backgrounds.txt")
            with open(os.path.join(HOME, "app", "older_lists", "backgrounds.txt"), encoding="utf8") as f:
                old = f.read()
            names = lambda: {x["name"]: x for x in wall.scenes()}
            for text, was in ((old.replace("Scene and", "Create and"), None), (old, None)):
                with open(p, "w", encoding="utf8") as f:
                    f.write(text)
                self.assertEqual(wall.follow(was), wall.READY)
                with open(p, encoding="utf8") as f:
                    self.assertEqual(f.read(), wall.READY)
            rows = [x for x in old.splitlines() if not x.startswith("Gym ")]
            with open(p, "w", encoding="utf8") as f:
                f.write("\n".join(x.replace("coffee, ", "").replace("cafe, indoors", "cafe, zz") for x in rows) + "\nMine [beach] | zz place\n")
            wall.follow()
            got = names()
            self.assertNotIn("Gym", got)
            self.assertEqual((got["Mine"]["prompt"], got["Coffee shop"]["prompt"][:8]), ("zz place", "cafe, zz"))
            self.assertIn("beach_day", got["Beach at sunset"]["themes"])
            self.assertIn("Coral reef", got)
            with open(p, encoding="utf8") as f:
                was = f.read()
            wall.follow(wall.READY)
            with open(p, encoding="utf8") as f:
                self.assertEqual(f.read(), was)

    def test_every_theme_has_its_own(self):
        rows = wall.scenes()
        self.assertEqual(len(rows), len([x for x in wall.READY.splitlines() if x.strip() and x[0] != "#"]))  # no name twice
        self.assertFalse([x for x in rows if store.YOUNG.search(x["prompt"])])
        for t in (x[:-5] for x in os.listdir(SHIPPED)):
            self.assertGreaterEqual(sum(t in x["themes"] for x in rows), 5, t)
        for t in store.themes():
            self.assertGreaterEqual(sum(t in x["themes"] for x in rows), 3, t)
        self.assertTrue(all("pirate" in x["themes"] for x in wall.fitting("pirate_queens", rows)))
        self.assertTrue(all(not x["themes"] for x in wall.fitting("zebra", rows)))
        self.assertTrue(all(x["themes"] for x in wall.offered() if x["name"] in ("Saloon", "Oasis", "Bakery kitchen")))

    def test_the_list_that_comes_back_is_the_same(self):
        with open(os.path.join(HOME, "prompts", "backgrounds.txt"), encoding="utf8") as f:
            self.assertEqual(f.read(), wall.READY)


class FindByTags(unittest.TestCase):
    HAVE = {"a": {"long red hair", "glasses", "witch hat"}, "b": {"red hair", "holding bow (weapon)"}, "c": {"blue hair", "glasses", "chat"}}

    def test_find(self):
        import find
        with mock.patch.object(find, "index", lambda: self.HAVE):
            for text, want in {"red hair": "ab", "red_hair, glasses": "a", "red hair, -glasses": "b", "(glasses:1.2)": "ac", "hat": "a", "-hat": "bc", "blu": "c", "blu, glasses": "",
                               "bow (weapon)": "b", "-gla": "abc", "": "abc", ",": "abc", "nothing": ""}.items():
                self.assertEqual("".join(find.pictures(text)), want, text)
            self.assertEqual(find.tags("-gla"), [{"tag": "glasses", "n": 2}])
            self.assertEqual(find.tags("r"), [])

    def test_plain(self):
        import find
        self.assertEqual([find.plain(x) for x in ("(Long_Hair:1.2)", "bow \\(weapon\\)", "((smile))", "1girl")], ["long hair", "bow (weapon)", "smile", "1girl"])


class Retry(unittest.TestCase):
    def test_restart(self):
        """The same picture starts again at the front of the queue, and nobody sees it as stopped meanwhile."""
        import asyncio
        import engine
        E, calls = engine.Engine(), []
        E.ready = True
        j = {"id": "a", "status": "working", "phase": "draft", "onward": True, "try": 2, "prompt_id": "p1", "seed": 5, "kind": None}
        E.jobs, E.frames = {"a": j}, {"a": (7, "", b"")}

        async def get(path):
            return {"queue_running": [[0, "p1"]], "queue_pending": []}

        async def post(path, data):
            calls.append((path, data))
            self.assertIn(j["status"], engine.LIVE)
            return 200, {"prompt_id": "p2"}
        E.get, E.post = get, post
        E.client = "c"
        with mock.patch.object(E, "build", lambda j: {}), mock.patch.object(E, "may_check", lambda j: False), mock.patch.object(engine.parts, "need", lambda: None):
            asyncio.run(E.restart(j))
        self.assertEqual([c[0] for c in calls], ["/interrupt", "/prompt"])
        self.assertTrue(calls[1][1]["front"])
        self.assertEqual((j["prompt_id"], j["status"], j["phase"]), ("p2", "waiting", "full"))
        self.assertNotEqual(j["seed"], 5)
        self.assertNotIn("try", j)
        self.assertNotIn("sending", j)
        self.assertFalse(E.frames)

    def test_only_what_is_being_drawn(self):
        import engine
        may = engine.Engine.may_restart
        self.assertTrue(may({"status": "working", "phase": "draft"}))
        self.assertTrue(may({"status": "working", "phase": "finish", "onward": True}))
        self.assertFalse(may({"status": "working", "phase": "finish"}))
        self.assertFalse(may({"status": "waiting", "phase": "draft"}))
        self.assertFalse(may({"status": "working", "phase": "edit", "kind": "edit"}))


class Running(unittest.TestCase):
    """What is being drawn, what comes next, and the cards that draw only when they are asked to."""
    def queue(self, E, running, pending):
        calls = []

        async def get(path):
            return {"queue_running": [[0, x] for x in running], "queue_pending": [[n, x] for n, x in enumerate(pending)]}

        async def post(path, data):
            calls.append((path, data))
            if path == "/queue":
                pending[:] = [x for x in pending if x not in data["delete"]]
                return 200, {}
            new = data["name"] + "+"
            pending.insert(0, new)
            return 200, {"prompt_id": new}
        E.get, E.post = get, post
        return calls

    def test_what_is_wanted_next_goes_first(self):
        import asyncio
        import engine
        E, line = engine.Engine(), ["b", "c", "d"]
        E.ready = True
        E.jobs = {x: {"id": x, "status": "working" if x == "a" else "waiting", "phase": "draft", "prompt_id": x, "kind": None} for x in "abcd"}
        E.bodies = {x: {"name": x} for x in "abcd"}
        E.drawing = "a"
        self.queue(E, ["a"], line)
        asyncio.run(E.first(["c", "d", "a", "nobody"]))
        self.assertEqual(line, ["c+", "d+", "b"])
        self.assertEqual([E.jobs[x]["prompt_id"] for x in "abcd"], ["a", "b", "c+", "d+"])
        self.assertEqual(sorted("abcd", key=lambda x: E.place(E.jobs[x])), ["a", "c", "d", "b"])

    def test_a_copy_of_the_clothes_brings_its_first_picture_along(self):
        import asyncio
        import engine
        E, line = engine.Engine(), ["b", "lead"]
        E.ready = True
        E.jobs = {"b": {"id": "b", "status": "waiting", "prompt_id": "b"}, "lead": {"id": "lead", "status": "waiting", "prompt_id": "lead"}, "held": {"id": "held", "status": "waiting", "after": "lead"}}
        E.bodies = {"b": {"name": "b"}, "lead": {"name": "lead"}}
        self.queue(E, [], line)
        asyncio.run(E.first(["held"]))
        self.assertEqual(line, ["lead+", "b"])
        self.assertTrue(E.jobs["held"]["soon"])

    def test_a_scene_is_drawn_once(self):
        """The check for a cut-off figure needs a white page, so in a scene it always failed and drew it five times."""
        from engine import Engine
        self.assertFalse(Engine.near({"scene": {"tags": "beach"}, "shot": "full"}))
        self.assertTrue(Engine.near({"scene": {"tags": "beach"}, "shot": "upper"}))
        self.assertTrue(Engine.near({"scene": {"tags": "beach"}, "create": True, "crop": True}))
        self.assertFalse(Engine.near({"scene": {"tags": "beach"}, "create": True, "crop": False}))
        self.assertTrue(Engine.near({"crop": True}))
        self.assertFalse(Engine.may_check({"mode": "new", "scene": {"tags": "beach"}}))

    def test_cards_draw_when_asked(self):
        import asyncio
        import main
        asks, E = [], mock.Mock(stops=0)
        plan = {"slots": [{"costume": False}, {"costume": True}, {"costume": True, "art": "x"}, {"costume": True}]}

        class Ask:
            def __init__(self, **r):
                self.r, self.match_info = r, {"kind": "deck"}

            async def json(self):
                return self.r

        async def generate(a):
            asks.append(a)
            if stop:
                main.HALTED["deck"] = main.HALTED.get("deck", 0) + 1
            return [{"id": str(a)}]
        E.generate, E.live, E.jobs = generate, lambda: [], {}
        E.cancel, E.stop_all = mock.AsyncMock(), mock.AsyncMock()
        stop = False
        with mock.patch.object(main, "E", E), mock.patch.object(main.prints, "deal", lambda *a: plan), mock.patch.object(main.prints, "change", lambda *a: plan), mock.patch.object(main.prints, "get", lambda k: plan), mock.patch.object(main.prints, "show", lambda p: {}), mock.patch.object(main.prints, "costume", lambda k, i: i):
            asyncio.run(main.make_prints(Ask()))
            asyncio.run(main.change_prints(Ask(i=1, f="somebody.png")))
            self.assertEqual(asks, [])  # choosing never starts the graphics card
            asyncio.run(main.draw_prints(Ask()))
            self.assertEqual(asks, [1, 3])
            asyncio.run(main.draw_prints(Ask(i=2)))
            self.assertEqual(asks, [1, 3, 2])
            self.assertRaises(store.Problem, asyncio.run, main.draw_prints(Ask(i=0)))
            stop = True  # Stop while the first one is being sent
            asyncio.run(main.draw_prints(Ask()))
            self.assertEqual(asks, [1, 3, 2, 1])


class Detector(unittest.TestCase):
    """Several looks at a picture are put together."""
    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(store.__file__), "nodes"))
        import studio_detect
        self.d = studio_detect
        self.addCleanup(sys.path.pop, 0)

    def test_looks_agree(self):
        d, hand, shoe = self.d, (100, 100, 160, 160), (400, 900, 460, 960)
        got = d.agree([(.4, hand, "hand", 0), (.35, (98, 102, 158, 163), "hand", 1), (.3, shoe, "hand", 2), (.9, (700, 700, 760, 760), "hand", 4)], .25)
        self.assertEqual(len(got), 1)  # the shoe was seen once, and the last one only from close by
        self.assertAlmostEqual(got[0][1][0], 99, delta=1)
        self.assertEqual(d.agree([(.4, hand, "hand", 0), (.35, hand, "hand", 0)], .25), [])  # one look counts once
        self.assertEqual(len(d.agree([(.8, hand, "hand", 0)], .25)), 1)  # so clear that once is enough

    def test_pieces_cover_the_picture(self):
        at = self.d._pieces(1536, 2048)
        seen = np.zeros((2048, 1536), bool)
        for x0, y0, x1, y1 in at:
            seen[y0:y1, x0:x1] = True
        self.assertTrue(seen.all())
        self.assertLess(len(at), 10)

    def test_it_looks_again_upside_down(self):
        import torch
        d, box = self.d, (10, 20, 30, 50)
        image = torch.zeros(1, 200, 100, 3)
        image[0, 0, 0] = 1  # the corner says which way up it is
        up = lambda pil: pil.getpixel((0, 0))[0] > 128
        for part, sees, faces, want in (("part", False, True, (False, (70, 150, 90, 180))),  # a hand of somebody who stands: only the look was turned
                                        ("part", False, False, (True, box)), ("face", False, False, (True, box)), ("eyes", False, True, (True, box)), ("part", True, True, (False, box))):
            looks = []

            def find(part, model, other, pil, threshold):
                looks.append(up(pil))
                return [(.8, box, "x")] if up(pil) == sees else []
            with mock.patch.object(d, "find", find), mock.patch.object(d, "faces_of", lambda m, pil, t: [1] if up(pil) == faces else []), mock.patch("builtins.print"):
                x = d.Detector(part, "model", "other")
                got, upright = d.StudioTurn().run(image, x, .25)
                n = len(looks)
                self.assertEqual((not upright, tuple(x.look(got.clone(), .25)[0][1])), want)
                self.assertEqual((n, len(looks)), (1 if sees else 2, n))  # the detailer does not look again
                self.assertTrue(bool((d.StudioTurnBack().run(got, upright)[0] == image).all()))
        with mock.patch.object(d, "find", lambda *a: []), mock.patch("builtins.print"):
            self.assertTrue(d.StudioTurn().run(image, d.Detector("face", 1, 2), .25)[1])  # nothing at all: the picture stays

    def test_looking_upside_down_can_be_switched_off(self):
        with open(os.path.join(os.path.dirname(store.__file__), "graph.json"), encoding="utf8") as f:
            start = json.load(f)
        self.assertTrue(store.settings()["turn_detail"])
        on = {**store.settings()}
        for turn in (True, False):
            on["turn_detail"], g = turn, json.loads(json.dumps(start))
            g["49"]["inputs"]["prompt"] = "red hair, closed eyes"
            rows = [{**r, "on": True} for r in detail.load(g) if r["built_in"]]
            rows.append({**rows[-1], "id": "a" * 12, "name": "Shoes", "built_in": False})
            with mock.patch.object(detail, "files", lambda: [r["model"] for r in rows]), mock.patch.object(store, "settings", lambda: on):
                steps = detail.apply(g, {"prompt": "red hair", "seed": 1}, rows)
            self.assertEqual(sum(x["class_type"] == "StudioTurn" for x in g.values()), 3 if turn else 0)  # not for eyes that are closed
            self.assertEqual(list(steps), ["25", "27", "29", "9030"])
            links = [v[0] for x in g.values() for v in x["inputs"].values() if isinstance(v, list)]
            self.assertEqual([x for x in links if x not in g and x not in start and x not in ("9", "56")], [])
            self.assertEqual(g["15"]["inputs"]["image"], ["790302", 0] if turn else ["9030", 0])
            self.assertEqual(g["27"]["inputs"]["image"], ["7252", 0] if turn else ["25", 0])

    def test_every_detailer_uses_it(self):
        with open(os.path.join(os.path.dirname(store.__file__), "graph.json"), encoding="utf8") as f:
            g = json.load(f)
        g["49"]["inputs"]["prompt"] = "red hair"
        rows = [{**r, "on": True} for r in detail.load(g) if r["built_in"]]
        with mock.patch.object(detail, "files", lambda: [r["model"] for r in rows]):
            detail.apply(g, {"prompt": "red hair", "seed": 1}, rows)
        self.assertEqual({n: (g[n]["class_type"], g[n]["inputs"]["part"]) for n in ("24", "26", "28")}, {"24": ("StudioDetector", "face"), "26": ("StudioDetector", "eyes"), "28": ("StudioDetector", "hands")})


class DeleteLibrary(unittest.TestCase):
    def test_with_and_without_its_pictures(self):
        gone = []

        def recycle(paths):  # not the real recycle bin
            for p in paths:
                if os.path.exists(p):
                    gone.append(p)
                    shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            return []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(store, "DATA", os.path.join(d, "data")), mock.patch.object(store, "HOME", d), mock.patch.object(store, "recycle", recycle):
            os.makedirs(os.path.join(d, "data"))
            rows = [{"id": i, "name": n, "path": os.path.join(d, n)} for i, n in (("", "Mine"), ("aa", "Keep"), ("bb", "Drop"), ("cc", "Inside"))]
            rows[3]["path"] = os.path.join(d, "Keep", "western")
            for x in rows[:3]:
                os.makedirs(os.path.join(x["path"], "western", "Ann_Reed", "sfw"))
                for n in ("western/Ann_Reed/sfw/a.png", "western/Ann_Reed/sfw/a.webp", "holiday.jpg", "western/notes.txt"):
                    with open(os.path.join(x["path"], n), "w") as f:
                        f.write("x")
            for i in ("aa", "bb"):
                os.makedirs(os.path.join(d, "data", "libraries", i, "sheets"))
            store.save_settings(libraries=rows, library=rows[0]["path"])
            self.assertRaises(store.Problem, store.delete_library, "", True)  # it is open
            self.assertRaises(store.Problem, store.delete_library, "aa", True)  # another library is inside it
            store.delete_library("aa")
            self.assertTrue(os.path.isfile(os.path.join(d, "Keep", "western", "Ann_Reed", "sfw", "a.png")))
            self.assertFalse(os.path.exists(os.path.join(d, "data", "libraries", "aa")))
            store.delete_library("bb", True)
            left = [f for _, _, fs in os.walk(os.path.join(d, "Drop")) for f in fs]
            self.assertEqual(sorted(left), ["holiday.jpg", "notes.txt"])  # what the app did not make stays
            self.assertFalse(os.path.exists(os.path.join(d, "Drop", "western", "Ann_Reed")))
            self.assertTrue(os.path.isfile(os.path.join(d, "Mine", "western", "Ann_Reed", "sfw", "a.png")))
            store.delete_library("cc")
            self.assertEqual([x["id"] for x in store.libraries()], [""])
            self.assertRaises(store.Problem, store.delete_library, "")  # the last one


class FullPrompt(unittest.TestCase):
    """The full prompt beside a picture is what the model was given."""
    def job(self, **more):
        import wall
        full, neg = wall.behind("adult woman, red hair, green eyes, (blue dress:1.2)", "1girl, solo, {prompt}", store.negative("", ""), more.get("scene"), "", "full")
        return {"id": "a", "stem": "x", "title": "Zora Quillfeather", "prompt": "red hair", "full": full, "full_negative": neg, "phase": "draft", "mode": "new", "seed": 5, "model": "m.safetensors", "rating": "sfw", "face": "off", "crop": False, **more}

    def test_the_finish_draws_the_whole_picture_over(self):
        """The draft, resized by 1.5, drawn again at 0.35 with the prompt of the picture. Then the detailers."""
        import engine
        E, first = engine.Engine(), []
        with mock.patch.object(engine.detail, "apply", lambda g, j, rows: first.append(g["25"]["inputs"]["image"]) or {}):
            for more in ({}, {"scene": "beach"}, {"crop": True}, {"phase": "full"}):
                j = self.job(**{"phase": "finish", "draft": "x.png", **more})
                g = E.build(j)
                self.assertEqual((g["19"]["class_type"], g["19"]["inputs"]["scale_by"], g["19"]["inputs"]["upscale_method"]), ("ImageScaleBy", 1.5, "lanczos"))
                self.assertEqual(g["19"]["inputs"]["image"], ["13" if more.get("phase") else "71", 0])
                k = g["43"]["inputs"]
                self.assertEqual((k["denoise"], k["seed"], k["latent_image"], g["42"]["inputs"]["pixels"], g["44"]["inputs"]["samples"]), (.35, 5, ["42", 0], ["19", 0], ["43", 0]))
                self.assertEqual(k["cfg"], store.cfg()["scene" if more.get("scene") else "character"])
                self.assertIn("(blue dress:1.2)", g["10"]["inputs"]["text"])
                self.assertFalse({"17", "18"} & set(g))
                self.assertEqual(first.pop(), ["44", 0])
                self.assertFalse([n for n, x in g.items() for v in x["inputs"].values() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) and v[0] not in g])  # nothing asks for a step that is gone
            g = E.build(self.job(phase="finish", draft="x.png", print={"kind": "deck"}))  # small on a card
            self.assertNotIn("43", g)
            self.assertEqual((g["18"]["inputs"]["image"], first.pop()), (["71", 0], ["19", 0]))

    def test_light_steps_are_short(self):
        """What is only drawn over a little gets fewer steps. The drawing itself keeps all of them, so a draft and its picture stay the same"""
        import engine
        E = engine.Engine()
        every = {r["model"]: "" for r in engine.detail.load(engine.GRAPH)}
        for more in ({"phase": "finish", "draft": "x.png"}, {"phase": "full"}, {"phase": "draft"}):
            with mock.patch.object(engine.detail, "files", lambda: every):
                g = E.build(self.job(**more))
            if "13" in g:
                self.assertEqual(g["13"]["inputs"]["steps"], 28)
            if more["phase"] != "draft":
                self.assertEqual(g["43"]["inputs"]["steps"], 12)
                for x in g.values():
                    if x["class_type"] == "FaceDetailer":
                        self.assertEqual(x["inputs"]["steps"], min(20, max(8, math.ceil(28 * x["inputs"]["denoise"]) + 2)))
        k = {"43": {"class_type": "KSampler", "inputs": {"steps": 24, "denoise": .95}}, "13": {"class_type": "KSampler", "inputs": {"steps": 28, "denoise": .2}}}
        self.assertEqual([x["inputs"]["steps"] for x in engine.few(k, {}).values()], [24, 28])

    def test_what_was_sent_is_kept(self):
        import engine
        E = engine.Engine()
        for more in ({}, {"crop": True}, {"style": next(iter(engine.style.STYLES))}, {"scene": "beach"}):
            j = self.job(**more)
            guess = E.asked(j)  # a picture from before it was kept
            self.assertFalse(guess["exact"])
            g = E.build(j)
            self.assertEqual((g["10"]["inputs"]["text"], g["11"]["inputs"]["text"]), (j["sent"]["prompt"], j["sent"]["negative"]), more)
            now = E.asked(j)
            self.assertTrue(now["exact"])
            self.assertEqual((guess["prompt"], guess["negative"]), (now["prompt"], now["negative"]), more)
            self.assertIn("(blue dress:1.2)", now["prompt"])
            j.update(phase="finish", draft="x.png", full="something else")  # finishing goes on with the same drawing
            with mock.patch.object(engine.detail, "apply", lambda g, j, rows: {}):  # its model files are not here
                E.build(j)
            self.assertEqual(E.asked(j)["prompt"], now["prompt"])

    def test_it_stays_with_the_picture(self):
        from PIL.PngImagePlugin import PngInfo
        with tempfile.TemporaryDirectory() as d:
            for name, meta, want in (("a", {"prompt": "red hair", "sent": {"prompt": "1girl, red hair", "negative": "bad"}}, "1girl, red hair"), ("b", {"prompt": "red hair"}, None)):
                info, path = PngInfo(), os.path.join(d, name + ".png")
                info.add_itxt("spacelemon", json.dumps(meta))
                Image.new("RGB", (8, 8)).save(path, pnginfo=info)
                with mock.patch.object(store, "sticker_path", lambda rel: path):
                    self.assertEqual((store.sent_of("x") or {}).get("prompt"), want)


class PickFromFour(unittest.TestCase):
    """A new character is chosen from four drafts, each with a face, an outfit and something to do of its own."""
    ASK = {"label": "Zora Quillfeather, sfw, fantasy, ", "theme": "fantasy", "rating": "sfw", "look": "red hair, long hair, green eyes, fair skin", "prompt": "sitting, blue dress, brown boots", "common": "1girl, solo, {prompt}", "four": True, "vary": True, "outfit": "auto"}

    def made(self, d, **more):
        import asyncio
        import engine
        E = engine.Engine()
        E.ready = True

        async def send(j, phase, again=False):
            j.update(status="review", phase=phase, prompt_id=None, draft="x.png")
        E.send, E.keep_note = send, lambda j: None
        with mock.patch.object(engine, "DRAFTS", d), mock.patch.object(engine, "INPUT", d), mock.patch.object(engine.parts, "need", lambda: None), mock.patch.object(store, "models", lambda: ["m.safetensors"]), mock.patch.object(store, "model", lambda: "m.safetensors"):
            asyncio.run(E.generate({**self.ASK, **more}))
        return E, list(E.jobs.values())

    def test_four_different_ones(self):
        import pick
        with tempfile.TemporaryDirectory() as d:
            _, all_ = self.made(d)
            self.assertEqual((len(all_), len({j["four"] for j in all_}), {j["phase"] for j in all_}), (4, 1, {"draft"}))
            self.assertEqual(len({j["face_new"]["seed"] for j in all_}), 4)
            self.assertEqual(len({j["seed"] for j in all_}), 4)
            self.assertGreaterEqual(len({tuple(pick.cut(j["prompt"], "fantasy", "sfw")["clothes"]) for j in all_}), 3)
            for j in all_:  # the look is what was asked, and everybody has clothes
                got = pick.cut(j["prompt"], "fantasy", "sfw")
                self.assertTrue({"red hair", "long hair", "green eyes", "fair skin"} <= set(got["look"]), j["prompt"])
                self.assertTrue(got["clothes"], j["prompt"])
            _, all_ = self.made(d, vary=False)  # an outfit the person chose
            for j in all_:
                self.assertTrue({"blue dress", "brown boots"} <= set(pick.words(j["prompt"])), j["prompt"])
            _, all_ = self.made(d, posed=True, clothing="yellow scarf")  # what the person chose is in all of them
            for j in all_:
                self.assertTrue({"sitting", "yellow scarf"} <= set(pick.words(j["prompt"])), j["prompt"])
            _, all_ = self.made(d, four=False, count=2)
            self.assertEqual((len(all_), {j.get("four") for j in all_}, len({j["face_new"]["seed"] for j in all_})), (2, {None}, 1))

    def test_a_random_rating_for_every_picture(self):
        import engine
        import pick
        import rules
        used = {}
        got = [engine.deal_rating(["a", "b", "c"], used) for _ in range(9)]
        self.assertTrue(all(set(got[i:i + 3]) == {"a", "b", "c"} for i in (0, 3, 6)))
        ask = {"rating": "random", "ratings": ["sfw", "nsfw"], "prompt": "zz of the form", "outfit": "auto"}
        with tempfile.TemporaryDirectory() as d:
            _, all_ = self.made(d, **ask)
            self.assertEqual((sorted(j["rating"] for j in all_), len({j["four"] for j in all_})), (["nsfw", "nsfw", "sfw", "sfw"], 1))
            for j in all_:
                self.assertEqual(j["title"], "Zora Quillfeather")
                self.assertIn(f"_{store.slug(j['rating'])}_fantasy", j["stem"])
                self.assertEqual(j["common"], store.choose(mix.shared("fantasy", j["rating"], False)[0]))  # the positive prompt of its own rating
                self.assertTrue({"red hair", "long hair", "green eyes", "fair skin"} <= set(pick.cut(j["prompt"], "fantasy", j["rating"])["look"]), j["prompt"])
                self.assertNotIn("zz of the form", j["prompt"])
            _, all_ = self.made(d, **ask, four=False, count=5, seed="70", posed=True, pose_own=["sitting"], chosen={"pose": ["sitting"], "actions": []}, clothing="yellow scarf")
            self.assertEqual((len(all_), [j["seed"] for j in all_]), (5, [70, 71, 72, 73, 74]))
            self.assertLessEqual(abs(sum(1 if j["rating"] == "sfw" else -1 for j in all_)), 1)
            self.assertEqual(all_[0]["rating"], "sfw")  # the mildest guides the others
            for j in all_:
                self.assertTrue({"sitting", "yellow scarf"} <= {pick.bare(x) for x in pick.words(j["prompt"])}, j["prompt"])
            _, all_ = self.made(d, **{**ask, "ratings": ["nsfw"]}, four=False, count=2)
            self.assertEqual({j["rating"] for j in all_}, {"nsfw"})
            with self.assertRaises(store.Problem):
                self.made(d, **{**ask, "ratings": ["other"]})
            # many at once: one of the ticked ratings for each picture
            _, all_ = self.made(d, label="", four=False, names=["Ada Reed", "Bo Finch", "Cy Marsh"], themes=["fantasy", "beach"], ratings=["sfw", "nsfw"], rating_turns=True, count=2, prompt="")
            self.assertEqual((len(all_), sum(j["rating"] == "sfw" for j in all_)), (12, 6))
            self.assertEqual(len([1 for a, b in zip(all_, all_[1:]) if (a["title"], a["theme"]) != (b["title"], b["theme"])]), 5)  # one after the other
            many = [f"{a} {b}" for a in ("Ada", "Bea", "Cleo", "Dana") for b in ("Reed", "Finch", "Marsh", "Holt", "Lane")]
            for same in (True, False):
                _, all_ = self.made(d, label="", four=False, names=many, themes=["fantasy"], ratings=["sfw", "nsfw"], rating_turns=True, prompt="", clothes=same)
                self.assertEqual([j["title"] for j in all_], many)
                self.assertTrue(all({a["rating"], b["rating"]} == {"sfw", "nsfw"} for a, b in zip(all_[::2], all_[1::2])))  # mixed from the start
            _, all_ = self.made(d, label="", four=False, names=["Ada Reed"], themes=["fantasy"], ratings=["sfw", "nsfw"], count=2, prompt="")
            self.assertEqual(len(all_), 4)  # every ticked rating

    def test_every_pose_is_used_once_before_one_comes_back(self):
        import collections
        import random
        import pose
        rng = random.Random(4)
        some = lambda: [[rng.random(), rng.random()] for _ in range(18)]
        rows = [{"name": f"P{n}", "pose": {"w": 832, "h": 1216, "points": some(), "tags": []}} for n in range(10)]
        moved = [[x * .9 + .03, y * .9 + .05] for x, y in rows[0]["pose"]["points"]]
        rows.append({"name": "Same as P0", "pose": {**rows[0]["pose"], "points": moved}})
        with mock.patch.object(pose, "_dealt", {f"P{n}" for n in range(3, 10)}):  # earlier pictures had these
            for _ in range(20):
                t = pose.Turns(rows)
                got = [t.deal()["name"] for _ in range(22)]
                self.assertEqual(len(set(got[:11])), 11)
                self.assertEqual(set(collections.Counter(got).values()), {2})  # the second round has every pose once more
                self.assertIn(got[10], ("P0", "Same as P0"))  # the one that looks like another comes last
            self.assertIsNone(pose.Turns([]).deal())
            for _ in range(20):  # another pose for one picture: not one that the others have
                self.assertEqual(pose.Turns(rows, [f"P{n}" for n in range(1, 8)] + ["Same as P0"]).deal("", "P8")["name"], "P9")

    def test_every_picture_says_what_the_body_does(self):
        import pick
        import pose
        body = lambda text: [x for x in pick.words(text) if ((pick.alike(x) or ("",))[0] == "body" or "body" in cohere.says(x) and not cohere.HOLDS.match(pick.bare(x))) and not pick._BUSY.match(pick.bare(x))]
        up = [[.5, .1], [.5, .2], [.4, .2], [.35, .35], [.35, .5], [.6, .2], [.65, .35], [.65, .5], [.45, .5], [.45, .7], [.45, .9], [.55, .5], [.55, .7], [.55, .9], None, None, None, None]
        sat = [*up[:9], [.3, .52], [.3, .75], [.55, .5], [.7, .52], [.7, .75], None, None, None, None]
        flat = [x and [x[1], x[0]] for x in up]
        self.assertEqual([pose.body({"w": 1000, "h": 1000, "points": x}) for x in (up, sat, flat, [None, *up[1:8], *[None] * 10])], ["standing", "sitting", "lying", "standing"])
        for text, want in (("red hair, sitting on edge", "red hair, sitting on edge"), ("red hair, (kneeling:1.2)", "red hair, (kneeling:1.2)")):
            self.assertEqual(pick.with_body(text, "fantasy", "sfw"), want)  # it is there
        self.assertEqual(pick.with_body("red hair, reading", "no such theme", "sfw"), "red hair, reading, sitting")
        for theme in ("fantasy", "pirate", "no such theme"):
            for text in ("red hair", "red hair, looking back, from below", "red hair, arms up", "red hair, running shoes"):
                self.assertEqual(len(body(pick.with_body(text, theme, "sfw"))), 1, (theme, text))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "here", lambda: True):
            figure = {"w": 832, "h": 1216, "strength": .5, "points": sat, "tags": []}
            for more in ({}, {"stand": "saved"}, {"pose_own": ["arms up"], "posed": True, "prompt": "arms up, blue dress"}, {"scene": "a forest"}, {"pose": figure}, {"extra": "looking at viewer"}):
                E, all_ = self.made(d, **{"four": False, "vary": False, "count": 5, "prompt": "blue dress", **more})
                for j in all_:
                    self.assertTrue(body(j["prompt"]) and body(j["full"]), (more, j["prompt"]))
                    self.assertTrue("pose" not in more or body(j["prompt"]) == ["sitting"], j["prompt"])
                    if "scene" not in more:
                        self.assertTrue(body(E.other_pose(j, pick.without(j["prompt"], body(j["prompt"])[0]))))

    def test_regenerate_adds_a_pose_tag_to_an_older_draft(self):
        import asyncio
        import engine
        import pick
        import pose
        body = lambda text: [x for x in pick.words(text) if (pick.alike(x) or ("",))[0] == "body"]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "here", lambda: True):
            for more, has in (({"stood": True}, True), ({"old": "a.png", "stood": True}, True), ({"old": "a.png", "mode": "redraw", "stood": True}, False)):  # drawn over a picture: that one has the pose
                E, (j,) = self.made(d, four=False, vary=False, count=1, stand="", prompt="blue dress")
                bare = ", ".join(x for x in pick.words(j["prompt"]) if x not in body(j["prompt"]))
                j.update(stand="", prompt=bare, status="review", **more)
                self.assertFalse(E.stands_freely(j))
                with mock.patch.object(engine.parts, "need", lambda *a: None), mock.patch.object(engine, "INPUT", d), mock.patch.object(E, "send", mock.AsyncMock()):
                    asyncio.run(E.again(j, j["prompt"], None, True))
                self.assertEqual((bool(body(j["prompt"])), bool(body(j["full"])) or not has), (has, True), (more, j["prompt"]))

    def test_a_character_can_be_wide(self):
        """Automatic: the pose decides. Landscape: poses that fill the page go first"""
        import engine
        import pick
        import pose
        import detail
        flat = {"w": 1216, "h": 832, "strength": .5, "points": [[.1 + n * .04, .5] for n in range(18)], "tags": ["lying", "on back"]}
        rows = [{"name": "F", "pose": flat}, {"name": "T", "pose": {**flat, "w": 832, "h": 1216, "tags": ["standing"]}}]
        self.assertEqual([x["name"] for x in pose.wide(rows)], ["F"])
        self.assertEqual(pose.wide(rows[1:]), rows[1:])
        for theme in ("fantasy", "pirate"):
            got = pick.stances(theme, "sfw", False, 12, False, True)
            self.assertTrue(got and all(store.level(x) or pick.WIDE.search(x) for x in got), got)
        one = {"four": False, "vary": False, "count": 6}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "here", lambda: True):
            for more in ({}, {"create": True, "scene": "auto"}):
                _, all_ = self.made(d, **one, **more, shape="landscape", stand="saved")
                self.assertEqual({(j["shape"], j.get("upright")) for j in all_}, {("landscape", None)})
                self.assertTrue(all(store.level(j["prompt"]) or pick.WIDE.search(j["prompt"]) for j in all_), [j["prompt"] for j in all_])
            E, all_ = self.made(d, **one, prompt="lying, on side, blue dress", posed=True, pose_own=["lying", "on side"])
            self.assertEqual({(j["shape"], j.get("upright")) for j in all_}, {("", None)})
            self.assertEqual({engine.shape_of(j["full"], j["seed"]) for j in all_}, {"landscape"})
            _, all_ = self.made(d, **one, prompt="standing, blue dress", posed=True, pose_own=["standing"])
            self.assertEqual({engine.shape_of(j["full"], j["seed"]) for j in all_}, {"portrait"})
            self.assertTrue(all(j["face_new"] for j in all_))  # everybody new gets a face first
        self.assertTrue(detail.hidden("face", "red hair, from behind"))
        self.assertFalse(detail.hidden("face", "red hair, from behind, looking at viewer"))

    def test_portrait_is_always_upright(self):
        """When it is chosen: whatever the pose or the settings; and the app gives no lying pose. That goes for characters who are there already too, and for a picture with a background."""
        import asyncio
        import engine
        import pose
        up, wide = engine.SIZES["portrait"], engine.SIZES["landscape"]
        flat = {"w": 1216, "h": 832, "strength": .5, "points": [[.1 + n * .04, .5] for n in range(18)], "tags": ["lying", "on back"]}
        tall = {"w": 832, "h": 1216, "strength": .5, "points": [[.5, .1 + n * .04] for n in range(18)], "tags": ["standing"]}
        rows = [{"name": f"F{n}", "pose": {**flat, "name": f"F{n}"}} for n in range(6)] + [{"name": "T", "pose": {**tall, "name": "T"}}]
        self.assertEqual([x["name"] for x in pose.tall(rows)], ["T"])
        page = lambda j: engine.PAGE.get(j.get("shape")) or engine.page_of(j, wide if j["pose"] and j["pose"]["w"] > j["pose"]["h"] else up)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "here", lambda: True), mock.patch.object(pose, "defaults", lambda: rows), mock.patch.object(store, "prompt_of", lambda f: {"prompt": "red hair"}), mock.patch.object(store, "sticker_path", lambda f: f):
            before = store.settings()["auto_pose"]
            store.save_settings(auto_pose=True)
            try:
                for ask in ({"stand": "saved"}, {"pose": flat}, {"prompt": "lying, blue dress", "posed": True, "pose_own": ["lying"]}, {"look": None, "label": "", "names": ["Zora Quillfeather"], "themes": ["fantasy"], "ratings": ["sfw"], "prompt": "", "face": "off", "four": False, "vary": False, "count": 4}):
                    E, all_ = self.made(d, **{**ask, "shape": "portrait"})
                    self.assertEqual({page(j) for j in all_}, {up}, ask)
                    self.assertFalse(any(j.get("shape") or E.free(j) for j in all_), ask)
                E, all_ = self.made(d, stand="saved", shape="portrait")
                self.assertEqual({j["pose"]["name"] for j in all_}, {"T"})
                with mock.patch.object(engine.parts, "need", lambda *a: None), mock.patch.object(engine, "INPUT", d), mock.patch.object(E, "send", mock.AsyncMock()):
                    for _ in range(5):
                        asyncio.run(E.again(all_[0], all_[0]["prompt"], None, True))
                        self.assertEqual((all_[0]["pose"]["name"], page(all_[0])), ("T", up))
                _, all_ = self.made(d, four=False, vary=False, count=100, old="fantasy/A/sfw/A_sfw_fantasy_00001_.png", look="-", face="off", negative_how="", prompt="red hair, blue dress", stand="saved", shape="portrait")
                self.assertEqual({(page(j), j["upright"], j["scene"], j.get("create")) for j in all_}, {(up, True, "", None)})
                there = {"four": False, "vary": False, "count": 8, "look": "-", "face": "off", "stand": "saved", "shape": "portrait"}
                E, all_ = self.made(d, **there, create=True, scene="auto")  # in Create, with a background of the theme
                self.assertTrue(all(page(j) == up and j["create"] and j["scene"] for j in all_))
                self.assertGreater(len({j["scene"] for j in all_}), 1)
                self.assertIn(all_[0]["scene"].split(", ")[0], all_[0]["full"])
                self.assertNotIn("white background", all_[0]["full"])
                _, all_ = self.made(d, **there, create=True, scene="old barn, hay")
                self.assertEqual({j["scene"] for j in all_}, {"old barn, hay"})
                _, all_ = self.made(d, **{**there, "shape": "landscape"}, scene="old barn, hay")  # the same in Scene
                self.assertEqual({(page(j), j.get("create"), j.get("upright")) for j in all_}, {(wide, None, None)})
            finally:
                store.save_settings(auto_pose=before)

    def test_a_character_keeps_no_pose(self):
        """Only the look and the body stay with somebody. A picture made from a saved one gets another way to stand, and the lists do not remember the first."""
        import pick
        import pose
        body = lambda text: [x for x in pick.words(text) if (pick.alike(x) or ("",))[0] == "body"]
        was = {"prompt": "adult woman, red hair, blue dress, kneeling, arms up", "negative_how": "", "negative_own": "", "pose": {"tags": ["kneeling", "arms up"]}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "here", lambda: True), mock.patch.object(store, "prompt_of", lambda f: was), mock.patch.object(store, "sticker_path", lambda f: f):
            ask = {"four": False, "vary": False, "count": 6, "old": "fantasy/A/sfw/A_sfw_fantasy_00001_.png", "look": "-", "face": "off", "negative_how": "", "prompt": was["prompt"], "stand": "saved"}
            _, all_ = self.made(d, **ask)
            self.assertGreater(len({", ".join(body(j["prompt"])) for j in all_}), 1)
            for j in all_:
                self.assertTrue({"red hair", "blue dress"} <= set(pick.words(j["prompt"])) and body(j["prompt"]), j["prompt"])
                self.assertFalse(j["stood"])
            _, all_ = self.made(d, **{**ask, "prompt": "adult woman, red hair, sitting", "pose_own": ["sitting"]})  # the person chose this one
            self.assertEqual({tuple(body(j["prompt"])) for j in all_}, {("sitting",)})
        with mock.patch.object(mix, "_add") as put:
            mix.learn("Zed Zedson", "fantasy", "sfw", "adult woman, red hair, blue dress, smile, kneeling, arms up, running")
        self.assertEqual([c.args[2] for c in put.call_args_list][1], "Zed Zedson | adult woman, blue dress")

    def test_poses_are_off_until_the_person_wants_them(self):
        import engine
        import pick
        import pose
        rows = [{"name": "One", "pose": {"w": 832, "h": 1216, "strength": .8, "points": [[.5, .1 + n / 30] for n in range(18)], "tags": ["kneeling"]}}]
        self.assertFalse(store.settings()["auto_pose"])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "defaults", lambda: rows), mock.patch.object(pose, "here", lambda: True):
            E, all_ = self.made(d, stand="saved", four=False, vary=False, count=6)
            self.assertEqual(([j["pose"] for j in all_], {j["stand"] for j in all_}), ([None] * 6, {"words"}))
            self.assertGreater(len({tuple(j["says"]) for j in all_}), 2)  # still another way to stand in every picture
            for j in all_:
                self.assertTrue(set(j["says"]) <= set(pick.words(j["prompt"])), j["prompt"])
                was = j["says"]
                j["prompt"] = E.other_pose(j, j["prompt"])
                self.assertNotEqual(j["says"], was)
                self.assertTrue(j["pose"] is None and set(j["says"]) <= set(pick.words(j["prompt"])) and E.stands_freely(j))
            text = E.other_pose(j, j["prompt"] + ", crossed arms")  # the person says how they stand
            self.assertEqual(("crossed arms" in text, E.stands_freely(j)), (True, False))
            _, (j,) = self.made(d, stand="saved", four=False, vary=False, count=1, pose_own=["sitting"], posed=True)
            self.assertEqual((j["pose"], j["stood"], "sitting" in pick.words(j["prompt"])), (None, True, True))
            _, (j,) = self.made(d, stand="saved", four=False, vary=False, count=1, pose=rows[0]["pose"])  # one that was chosen is used
            self.assertEqual(j["pose"]["tags"], ["kneeling"])
        self.assertEqual(pick.suits(["standing, smile", "sitting, smile"], "sitting on edge"), ["sitting, smile"])

    def test_a_new_picture_follows_a_saved_pose(self):
        import asyncio
        import pick
        import pose
        import rewrite
        import store
        import engine
        p = {"w": 832, "h": 1216, "strength": .8, "points": [[.5, .1], [.5, .2], [.4, .2], [.35, .35], [.35, .5], [.6, .2], [.65, .35], [.65, .5], [.45, .5], [.45, .7], [.45, .9], [.55, .5], [.55, .7], [.55, .9], None, None, None, None]}
        tags = {"One": "kneeling", "Two": "squatting", "Three": "arms up", "Four": "on one knee", "Five": "lying"}
        on = {**store.settings(), "auto_pose": True}
        with mock.patch.object(store, "settings", lambda: dict(on)), tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "DIR", os.path.join(d, "poses")), mock.patch.object(store, "DATA", d), mock.patch.object(pose, "here", lambda: True), mock.patch.object(published, "here", lambda: True):
            pose._dealt.clear()
            E, all_ = self.made(d, stand="saved")  # there is no saved pose yet: the prompt decides
            self.assertEqual([j["pose"] for j in all_], [None] * 4)
            pose.keep_all([{"name": n, "pose": {**p, "tags": [t]}} for n, t in tags.items()])
            E, all_ = self.made(d, stand="saved")
            self.assertGreater(len({j["pose"]["name"] for j in all_}), 1)  # one that fits can come back before one that does not
            for j in all_:
                own = pick.alike(tags[j["pose"]["name"]])  # the word of the theme for the same thing may be there instead
                self.assertTrue(own in [pick.alike(x) for x in pick.words(j["prompt"])] and j["pose"]["strength"] == .5, j["pose"]["tags"])  # beside it is what the theme suggests, such as a view
                self.assertEqual([x for x in pick.words(j["prompt"]) if x in tags.values()], [x for x in j["pose"]["tags"] if x in tags.values()])
                self.assertTrue(set(j["pose"]["tags"]) <= set(pick.words(j["prompt"])), (j["pose"]["tags"], j["prompt"]))
                self.assertNotIn("sitting", pick.words(j["prompt"]))
                j["status"] = "review"
            with mock.patch.object(engine.parts, "need", lambda: None), mock.patch.object(engine, "INPUT", d), mock.patch.object(E, "again", mock.AsyncMock()) as again:
                asyncio.run(E.four_again(all_[0]["four"]))
            self.assertEqual(again.await_count, 4)
            for c in again.await_args_list:  # none is right: other poses too, and the old one leaves the prompt
                j, text = c.args
                self.assertEqual([x for x in pick.words(text) if x in tags.values()], [x for x in j["pose"]["tags"] if x in tags.values()])
            async def redraw(j, prompt, **more):
                with mock.patch.object(engine.parts, "need", lambda: None), mock.patch.object(engine, "INPUT", d), mock.patch.object(E, "send", mock.AsyncMock()):
                    j["status"] = "review"
                    await E.again(j, prompt, **more)
            j = all_[0]
            for _ in range(12):  # Regenerate: never the same pose twice in a row
                was = j["pose"]["name"]
                j["edits"] = {rewrite.key(j["pose"]["tags"][0]): f"({j['pose']['tags'][0]}:1.3)"}
                asyncio.run(redraw(j, j["prompt"], stand=True))
                self.assertNotIn(j["pose"]["name"], (was, "Off"))
                self.assertTrue(set(j["pose"]["tags"]) <= set(pick.words(j["prompt"])))
                self.assertIn(j["pose"]["tags"][0], j["full"])
                self.assertEqual(j["edits"], {})
            was = j["pose"]
            asyncio.run(redraw(j, j["prompt"]))  # another face only
            self.assertEqual(j["pose"], was)
            asyncio.run(redraw(j, j["prompt"] + ", red hat", stand=True))
            self.assertTrue(j["pose"] and "red hat" in j["prompt"])
            asyncio.run(redraw(j, pick.without(j["prompt"], j["pose"]["tags"][0]) + ", crossed arms", stand=True))  # the person says how they stand
            self.assertEqual((j["pose"], j.get("stand")), (None, None))
            self.assertIn("crossed arms", j["prompt"])
            _, (j, *_) = self.made(d, pose=p, stand="saved")
            asyncio.run(redraw(j, j["prompt"], stand=True))  # a pose that was set stays
            self.assertEqual(j["pose"]["points"], p["points"])
            own = {**p, "tags": ["crossed arms"]}
            for ask, want in (({"pose": own}, ["crossed arms"]), ({"stand": ""}, None), ({"extra": "sitting"}, None)):  # what the person chose goes first
                _, all_ = self.made(d, **{"stand": "saved", **ask})
                self.assertEqual([(j["pose"] or {}).get("tags") for j in all_], [want] * 4, ask)
            one = {"four": False, "vary": False, "count": 1, "stand": "saved"}
            stands = lambda j: [x for x in pick.words(j["prompt"]) if x in (*tags.values(), "sitting")]
            has = lambda j: [x for x in j["pose"]["tags"] if x in (*tags.values(), "sitting")]
            _, (j,) = self.made(d, **one, pose_own=["smile"], posed=True, prompt="sitting, smile, blue dress")  # only an expression was chosen: the pose is still up to the app
            for _ in range(6):
                self.assertEqual((stands(j), "smile" in pick.words(j["prompt"])), (has(j), True))
                was = j["pose"]["name"]
                asyncio.run(redraw(j, j["prompt"], stand=True))
                self.assertNotEqual(j["pose"]["name"], was)
            _, (j,) = self.made(d, **one, pose_own=["sitting"], posed=True)  # this one was chosen, and stays
            for _ in range(3):
                self.assertEqual((j["pose"], stands(j), j["stood"], j["pose_own"]), (None, ["sitting"], True, ["sitting"]))
                asyncio.run(redraw(j, j["prompt"], stand=True))
            j.pop("stood"), j.pop("pose_own")  # a draft from before the app kept that: another try gets a pose
            j.update(activity="holding lantern", prompt=j["prompt"] + ", holding lantern")
            asyncio.run(redraw(j, j["prompt"], stand=True))
            self.assertEqual((stands(j), j["stand"]), (has(j), "saved"))
            self.assertEqual("holding lantern" in j["prompt"], j["activity"] == "holding lantern")  # it stays when the new pose allows it
            self.assertEqual(j["activity"] == "", "arms up" in j["pose"]["tags"])
            for k, v in (("old", "a.png"), ("scene", "forest"), ("duo", {"name": "B"}), ("mode", "redraw")):
                self.assertFalse(E.stands_freely({"mode": "new", k: v}), k)
        self.assertTrue(pick.placed("red hat, (sitting:1.1)"))
        self.assertFalse(pick.placed("red hat, umbrella"))

    def test_solo_is_only_for_the_milder_ratings(self):
        import wall
        common = "(1girl:1.1), (solo:1.3), adult woman, {prompt}, masterpiece"
        for rating in ("", "sfw", "nsfw", "nsfw+"):
            full = wall.behind("red hair, coat, 1boy, couple", common, "", "", rating=rating)[0]
            self.assertTrue(full.startswith("(white background, simple background:1.1), (1girl, solo:1.1)"), full)
            self.assertNotIn("couple", full)
        for rating in ("nsfw++", "ZZ mine"):
            self.assertIn("(1girl, solo:1.1)", wall.behind("red hair, coat", common, "", "", rating=rating)[0])  # the theme says solo
            self.assertNotIn("solo", wall.behind("red hair, coat", common.replace("(solo:1.3), ", ""), "", "", rating=rating)[0])  # it does not
            for scene in ("", "forest"):
                full, neg = wall.behind("red hair, coat, solo, adult woman, 1boy, couple, adult man", common, "blurry", scene, rating=rating)
                tags = [x.strip(" ()").split(":")[0] for x in full.split(",")]
                self.assertNotIn("solo", tags)
                self.assertTrue({"1girl", "1boy", "couple"} <= set(tags) or scene, full)
                self.assertIn("childlike", neg)
            his = wall.behind("adult man, coat, 1girl", common, "", "", rating=rating)[0]
            self.assertTrue("adult male" in his and "adult woman" in his, his)  # both are adults
            hers = wall.behind("red hair, coat, 1boy", common, "", "", rating=rating)[0]
            self.assertTrue("adult female" in hers and "adult man" in hers, hers)
            self.assertRaises(store.Problem, wall.behind, "coat, teenager", common, "", "", rating=rating)
        self.assertTrue(store.man("coat, adult man, adult woman"))
        self.assertFalse(store.man("coat, adult woman, 1boy, adult man"))

    def test_an_empty_actions_box_gets_one_from_the_theme(self):
        import pick
        import rules
        rules._looked = -9.0  # another test may have left its own themes behind for a second
        theirs = {rules.same(x) for m in (False, True) for x in rules.groups("pirate", "sfw", m)["actions"]["terms"]}
        for i in range(40):
            text = pick.idle(rules.make("pirate", "sfw", i)[1], "pirate", False, "sfw")
            act = pick.doing(text, "pirate", "sfw", False, lambda x: pick.doable(x, ["standing"]))
            self.assertTrue(act, text)
            self.assertTrue(all(rules.same(pick.bare(x)) in theirs for x in pick.words(act)), act)
            self.assertLessEqual(len(pick.words(act)), 2)
            self.assertLessEqual(len(pick.draw("actions", "pirate", "sfw", False, seed=i)), 2)
        self.assertTrue(pick.at_once("holding cup", "singing"))
        self.assertFalse(pick.at_once("holding cup", "holding sword") or pick.at_once("sitting", "walking"))
        self.assertEqual(pick.still("singing, holding cup", "red hat, (singing:1.1)"), "(singing:1.1)")  # as it is in the prompt

    def test_the_pose_fits_the_prompt(self):
        import pick
        import pose
        tags = {"A": ["standing", "hand on own hip"], "B": ["sitting", "looking at viewer"], "C": ["wariza"], "D": ["standing", "from behind", "looking back"], "E": ["lying", "on side"], "F": ["running"], "G": ["standing", "hands up"]}
        rows = [{"name": n, "pose": {"w": 832, "h": 1216, "points": [[.5, .1 + i / 30 * (1 + k / 9)] for i in range(18)], "tags": t}} for k, (n, t) in enumerate(tags.items())]
        with mock.patch.object(pose, "_alike", lambda a, b: False):
            for text, want in (("red hat, sitting", "B"), ("contrapposto, hand on own hip", "A"), ("from behind, standing", "D"), ("on stomach", "E"), ("running, park", "F"), ("standing, waving, running shoes", "G"), ("red hat, sunbathing", "E"), ("casting", "G")):
                for _ in range(6):
                    pose._dealt.clear()
                    self.assertEqual(pose.Turns(rows).deal(text)["name"], want, text)
            t = pose.Turns(rows)
            self.assertEqual([t.deal("sitting")["name"] for _ in range(4)], ["B", "C", "B", "C"])  # the best one, then the next best, and never one that does not sit
            self.assertTrue(pose.Turns(rows).able()("running"))
            self.assertTrue(pose.Turns(rows[:1]).able()("running"))  # a figure that stands will do
            self.assertFalse(pose.Turns(rows[1:3]).able()("running"))
        self.assertIn("running shoes", pick.with_pose("running shoes, running, red hat", ["sitting"]))

    def test_a_batch_has_all_kinds_of_poses(self):
        import pick
        up = [[.5, .1], [.5, .2], [.4, .2], [.35, .35], [.35, .5], [.6, .2], [.65, .35], [.65, .5], [.45, .5], [.45, .7], [.45, .9], [.55, .5], [.55, .7], [.55, .9], None, None, None, None]
        one = lambda n, tag: {"name": f"P{n}", "pose": {"w": 832, "h": 1216, "points": [x and [x[0] + n * .02 * (i % 3), x[1]] for i, x in enumerate(up)], "tags": [tag]}}
        rows = [one(0, "jumping"), *(one(n, "standing") for n in range(1, 9))]
        with mock.patch.object(pose, "_alike", lambda a, b: False):
            pose._dealt.clear()
            t = pose.Turns(rows)
            got = [t.choose("red hair", ["jumping", "standing"]) for _ in range(9)]
            self.assertEqual((got[0][0]["name"], got[0][1], len({x["name"] for x, _ in got})), ("P0", "jumping", 9))  # the only jumping pose comes once, not nine times
            self.assertEqual({t.choose("red hair, jumping", ["standing"])[0]["name"] for _ in range(3)}, {"P0"})  # what the person says counts
        bare = pick.bared("adult woman, red hair, blue dress, standing, smile, hand on own hip", "fantasy", "sfw", ("pose",), ["smile"])
        self.assertEqual(bare, "adult woman, red hair, blue dress, smile")

    def test_random_outfits_differ(self):
        for i in range(60):
            got = rules.Draw("fantasy", "sfw", i, False).make()
            dyed = [d for x in got["clothes"] for d in got["colours"] if x.startswith(d + " ")]
            self.assertTrue(len(dyed) < 2 or len(set(dyed)) > 1, got["clothes"])
        worn = [rules.make("fantasy", "sfw", str(rules.varied("fantasy", "sfw", False)))[1] for _ in range(20)]
        self.assertGreater(len(set(worn)), 16)
        self.assertFalse([a for a, b in zip(worn, worn[1:]) if a == b])

    def test_only_the_prompt_decides_about_the_pose(self):
        import pick
        import rules
        up = [[.5, .1], [.5, .2], [.4, .2], [.35, .35], [.35, .5], [.6, .2], [.65, .35], [.65, .5], [.45, .5], [.45, .7], [.45, .9], [.55, .5], [.55, .7], [.55, .9], None, None, None, None]
        def one(n, *tags):
            return {"name": n, "pose": {"w": 832, "h": 1216, "points": [x and [x[0] + (int(n[1:]) % 7) * .03 * (i % 3), x[1]] for i, x in enumerate(up)], "tags": list(tags)}}
        pose._dealt.clear()
        rows = [one(f"P{n}", "standing") for n in range(10)] + [one(f"P{n}", "standing", "zz bad") for n in range(10, 20)]
        with mock.patch.object(rules, "never", lambda: {rules.same("zz bad")}):  # it is in the negative prompt
            self.assertFalse([x for _ in range(60) if "zz bad" in (x := pose.Turns(rows).deal())["tags"]])
        arms = [one("P1", "standing", "crossed arms"), one("P2", "standing")]
        self.assertEqual({pose.Turns(arms).deal("red hair, holding sword")["name"] for _ in range(20)}, {"P2"})
        self.assertEqual(pose.Turns(arms[:1]).deal("red hair, holding sword")["name"], "P1")
        bold = [one("P1", "standing", "holding underwear"), one("P2", "standing", "arms up")]  # only for a prompt that has something like it
        self.assertEqual({pose.Turns(bold).deal("medium breasts, standing")["name"] for _ in range(20)}, {"P2"})
        self.assertEqual({pose.Turns(bold).deal("standing, holding underwear")["name"] for _ in range(20)}, {"P1"})
        odd = [one("P1", "all fours", "looking at viewer"), one("P2", "standing")]
        self.assertEqual([{pose.Turns(odd).deal(x)["name"] for _ in range(20)} for x in ("red hair, looking at viewer", "all fours")], [{"P2"}, {"P1"}])
        self.assertEqual(pick.hints("sunbathing, sitting"), [])  # it says how they sit
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "DIR", d):  # saved when poses had ratings
            store.write_json(os.path.join(d, "Old.json"), {**rows[0]["pose"], "strength": .5, "off": ["sfw"], "hand": True})
            got = pose.saved()[0]
            self.assertEqual((set(got), {"off", "hand"} & set(got["pose"])), ({"name", "pose"}, set()))

    def test_several_get_a_skin_tone_from_home(self):
        import names
        import pick
        ask = {"label": "", "look": None, "four": False, "man": False, "themes": ["fantasy"], "ratings": ["sfw"], "outfit": "auto", "clothing": "", "names": ["Amara Okafor", "Astrid Lindqvist", "Zora Quill"]}
        with tempfile.TemporaryDirectory() as d:
            for prompt in ("", "red hair, green eyes"):
                for _ in range(4):
                    _, all_ = self.made(d, **ask, prompt=prompt)
                    for j in all_:
                        self.assertTrue(names.SHADE[names.land(j["bio"]["home"])].get(pick.skin(j["prompt"])), (j["title"], j["bio"]["home"], j["prompt"]))
            _, all_ = self.made(d, **ask, prompt="red hair, green eyes, pale skin")  # the person chose it
            self.assertEqual({pick.skin(j["prompt"]) for j in all_}, {"pale skin"})

    def test_several_get_the_intimate_details_that_were_chosen(self):
        import pick
        ask = {"label": "", "look": None, "four": False, "man": False, "prompt": "red hair, green eyes", "themes": ["fantasy"], "ratings": ["sfw"], "outfit": "auto", "clothing": ""}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pick, "born", lambda *a: "freckled skin"):
            _, all_ = self.made(d, **ask, names=["Zora Quill", "Zelda Quill"], intimate="(small navel:1.3), red dress")
            self.assertEqual([j["intimate"] for j in all_], ["(small navel:1.3)"] * 2)
            self.assertFalse([j for j in all_ if "navel" in j["prompt"]])  # not in PG
            _, all_ = self.made(d, **ask, names=["Zora Quill", "Zelda Quill"])
            self.assertEqual([j["intimate"] for j in all_], ["freckled skin"] * 2)

    def test_new_characters_get_the_chosen_rating(self):
        ask = {"label": "", "look": None, "four": False, "man": False, "prompt": "red hair, green eyes", "themes": ["moon"], "outfit": "auto", "clothing": "", "names": ["Zora Quill"], "intimate": "small navel"}
        one = part("1girl, solo, adult woman, {prompt}", outfits={"silver dress": 2}, shoes={"boots": 2}, poses={"standing": 2}, faces={"smile": 2})
        self.addCleanup(rules._seen.clear)
        with themes(moon={r: one for r in store.RATINGS}), tempfile.TemporaryDirectory() as d:
            _, all_ = self.made(d, **ask, ratings=list(store.RATINGS))
            self.assertEqual(sorted(j["rating"] for j in all_), sorted(store.RATINGS))
            for rating in store.RATINGS:
                _, (j, *_) = self.made(d, theme="moon", rating=rating, label=f"Zora Quill, {rating}, moon", intimate="small navel")
                self.assertEqual((j["rating"], j["intimate"], "small navel" in j["full"]), (rating, "small navel", rating in ("nsfw+", "nsfw++")))
                self.assertTrue("white background" in j["full"] and "adult woman" in j["full"])
                self.assertNotIn("navel", j["bio_of"])  # kept apart from the look

    def test_the_full_prompt_of_a_draft_can_be_changed(self):
        import asyncio
        import engine
        with tempfile.TemporaryDirectory() as d:
            E, all_ = self.made(d)
            j = all_[0]
            j.update(status="review", prompt="adult woman, red hair, long hair, green eyes, fair skin, jeans", scene="")
            j["sent"] = {"prompt": "(white background, simple background:1.2), 1girl, adult female, adult woman, red hair, long hair, green eyes, fair skin, jeans", "negative": "", "second": ""}
            full = "(white background, simple background:1.4), adult woman, red hair, long hair, green eyes, fair skin, (skirt:1.2), blue_scarf, (snow, ice:1.1)"
            with mock.patch.object(engine.parts, "need", lambda: None):
                asyncio.run(E.again(j, full=full))
                self.assertEqual(j["prompt"], "adult woman, red hair, long hair, green eyes, fair skin, (skirt:1.2), blue scarf")
                g = {n: {"class_type": "CLIPTextEncode", "inputs": {"text": x}} for n, x in (("10", j["sent"]["prompt"]), ("11", "bad"))}
                with mock.patch.object(E, "plan", lambda j: g), mock.patch.object(engine.loras, "put", lambda g, j: g), mock.patch.object(engine.loras, "chosen", lambda *a: []):
                    E.build(j)
                self.assertEqual(j["sent"]["prompt"], "(white background, simple background:1.4), adult female, adult woman, red hair, long hair, green eyes, fair skin, (skirt:1.2), blue scarf, (snow, ice:1.1)")
                j["status"] = "review"
                for bad in (full + ", teen", full + ", (hat", "", "adult woman, jeans"):
                    with self.assertRaises(store.Problem):
                        asyncio.run(E.again(j, full=bad))
                with mock.patch.object(E, "known", lambda j: True):  # saved: the look stays
                    for bad in (full.replace("red hair", "blue hair"), full.replace("green eyes, ", "")):
                        with self.assertRaisesRegex(store.Problem, "stays the same"):
                            asyncio.run(E.again(j, full=bad))

    def test_choosing_one(self):
        import asyncio
        import engine
        import store
        with tempfile.TemporaryDirectory() as d:
            E, (a, b, c, e) = self.made(d)
            c["status"] = "working"
            with mock.patch.object(engine, "DRAFTS", d), mock.patch.object(engine, "INPUT", d), mock.patch.object(E, "get", mock.AsyncMock(return_value={"queue_running": []})), mock.patch.object(E, "post", mock.AsyncMock()), mock.patch.object(engine.parts, "need", lambda: None):
                asyncio.run(E.choose(b))
                self.assertEqual((b["chosen"], b["phase"]), (True, "finish"))
                self.assertEqual({x["id"] for x in E.jobs.values()}, {a["id"], b["id"], e["id"]})  # the one that was being drawn is stopped, the others wait
                with self.assertRaises(store.Problem):
                    asyncio.run(E.choose(b))
                was = a["face_new"]["seed"], a["prompt"], b["face_new"]["seed"]
                asyncio.run(E.four_again(a["four"]))
                self.assertNotEqual(a["face_new"]["seed"], was[0])
                self.assertEqual(b["face_new"]["seed"], was[2])


class ReadingTags(unittest.TestCase):
    GOT = {"1girl": .99, "solo": .98, "red hair": .9, "brown hair": .4, "long hair": .9, "green eyes": .8, "dress": .9, "blue dress": .8, "boots": .7, "sitting": .8, "smile": .9, "holding book": .7,
           "simple background": .9, "outdoors": .5, "english text": .8, "medium breasts": .5, "large breasts": .6, "owl": .7, "leaf": .4, "bow (weapon)": .9, "holding": .9, "brown footwear": .8}

    def test_pieces(self):
        """Each tag goes to its own piece, with one hair colour, and nothing about the page or the file."""
        import read
        got = read.sorted_out(self.GOT, "sfw")
        self.assertEqual(got["look"], ["red hair", "long hair", "green eyes", "large breasts"])
        self.assertEqual(got["clothes"], ["blue dress", "boots"])
        self.assertEqual(set(got["pose"]), {"sitting", "smile"})
        self.assertEqual(got["actions"], ["holding book"])
        self.assertIn("owl", got["special"])
        self.assertIn(r"bow \(weapon\)", sum(got.values(), []))
        for x in ("solo", "outdoors", "english text", "leaf", "simple background"):
            self.assertNotIn(x, sum(got.values(), []))

    def test_adults_only(self):
        import read
        import store
        with self.assertRaises(store.Problem):
            read.sorted_out({**self.GOT, "child": .5})

    def test_rating(self):
        """A picture that shows more than the chosen rating only gives the words that fit it."""
        import read
        self.assertNotIn("nude", sum(read.sorted_out({"nude": .9, "red hair": .9}, "sfw").values(), []))

    def test_without_the_model(self):
        import read
        old, read.FILES = read.FILES, ["nowhere.onnx"]
        try:
            self.assertIsNone(read.tags("x.png"))
        finally:
            read.FILES = old


class Backgrounds(unittest.TestCase):
    P, C, N = "red hair, coat, boots", "1girl, solo, adult woman, (white background, simple background:1.2), {prompt}, masterpiece", "scenery, blurry"

    def test_prompt(self):
        """The background takes the place of the white page; without one only the words for one character get stronger."""
        import store
        import wall
        full, neg = wall.behind(self.P, self.C, self.N, "beach, palm tree")
        self.assertIn("beach, palm tree", full)
        self.assertIn("red hair", full)
        self.assertNotIn("white background", full)
        self.assertEqual(neg, f"{store.led(self.N)}, {store.AGE_NEGATIVE}")
        plain, no = store.final_prompt(self.P, self.C, self.N)
        alone, never = wall.behind(self.P, self.C, self.N, "")
        self.assertEqual(alone, "(white background, simple background:1.1), (1girl, solo:1.1), thick outlines, " + plain.replace("1girl, solo, ", "", 1).replace("(white background, simple background:1.2), ", ""))
        self.assertEqual(never, no)
        near, _ = wall.behind(self.P, self.C, self.N, "beach", "night", "upper")
        self.assertIn("upper body", near)
        self.assertIn("moonlight", near)
        self.assertNotIn("full body", near)
        with self.assertRaises(store.Problem):
            wall.behind(self.P, self.C, self.N, "teenager in a park")

    def test_create_is_one_character_on_white(self):
        """Whatever the words say: no other people, no place, always solo on a white page."""
        import wall
        full, _ = wall.behind("red hair, 1boy, (2girls, coat:1.2), outdoors, city background, (blue sky:1.1), boots", "1girl, adult woman, {prompt}, masterpiece, detailed background", self.N, "")
        self.assertTrue(full.startswith("(white background, simple background:1.1), (1girl, solo:1."), full)
        self.assertEqual(full.count("white background"), 1)
        self.assertIn("(coat:1.2)", full)
        for x in ("1boy", "2girls", "outdoors", "city background", "blue sky", "detailed background"):
            self.assertNotIn(x, full)
        his, neg = wall.behind("adult man, male focus, black hair, coat, multiple boys", self.C, self.N, "")
        self.assertTrue("1boy" in his and "solo" in his and "white background" in his)
        self.assertEqual(neg, f"{store.led(self.N)}, {store.AGE_NEGATIVE}")
        self.assertNotIn("multiple boys", his)
        self.assertIn("white background", wall.behind("red hair, coat", "", "", "")[0])

    def test_washed_out_drafts_are_mended(self):
        import wall
        j = {"full": "(white background, plain background, simple background:1.5), (1girl, solo:1.5), red hair", "full_negative": "(scenery, detailed background, architecture, building, landscape, indoors, outdoors:1.2), blurry"}
        wall.mend(j)
        self.assertEqual(j, {"full": "(white background, simple background:1.1), (1girl, solo:1.1), red hair", "full_negative": "blurry"})
        wall.mend(k := {"full": "forest, red hair"})
        self.assertEqual(k, {"full": "forest, red hair"})

    def test_themes_are_simple(self):
        """A theme says what it is in a few words. A list of decorations in every picture fights with the outfit and makes it fussy."""
        for t in store.themes():
            words = [x for x in rules.own_words(t) if x in rules.bits(rules.of(t, "sfw")["positive"]) and x in rules.bits(rules.of(t, "nsfw")["positive"])]
            self.assertTrue(1 <= len(words) <= 5, (t, words))

    def test_create_has_no_scenery(self):
        """What stands around somebody goes, wherever it is written. What they wear, hold or are stays."""
        import pick, rules, store, wall
        full, neg = wall.behind("red hair, castle, city walker, (palm tree, starry sky print:1.2), on bed, snow boots, beach ball, enchanted forest, holding sword", "1girl, adult woman, {prompt}, (medieval:1.3), throne room, masterpiece", "scenery, blurry", "")
        for x in ("castle", "palm tree", "on bed", "forest", "throne room"):
            self.assertNotIn(x, full)
        for x in ("city walker", "(starry sky print:1.2)", "snow boots", "beach ball", "holding sword", "(medieval:1.3)"):
            self.assertIn(x, full)
        self.assertTrue(store.whole(full, neg)[0].startswith("(white background, "))
        self.assertIn("castle", wall.behind("red hair, castle", self.C, self.N, "hills")[0])  # Scene keeps its places
        for t in store.themes():
            self.assertFalse([x for i in range(9) for x in rules.Draw(t, "sfw", i, False).make()["props"] if store.PLACE.match(x)], t)
        self.assertEqual([x for x in pick.KNOWN if store.PLACE.match(x)], [])

    def test_a_character_is_painted_into_a_white_page(self):
        import wall
        for w, h, x, y in ((864, 1152, 259, 173), (1152, 864, 173, 259)):  # the wide ends of a lying figure get as much room as head and feet
            empty = {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}}
            g = {"3": {}, "12": dict(empty), "13": {"inputs": {"latent_image": ["12", 0], "seed": 5, "extra_tries": 4}}}
            wall.white(g)
            self.assertEqual((g["66"], g["62"]["inputs"]["color"], g["62"]["inputs"]["width"], g["62"]["inputs"]["height"]), (empty, 0xffffff, w, h))
            self.assertEqual((g["65"]["inputs"]["left"], g["65"]["inputs"]["top"]), (x, y))
            self.assertEqual(g["13"]["inputs"], {"latent_image": ["12", 0], "seed": 5, "extra_tries": 0, "denoise": wall.AMOUNT})
            used = {v[0] for n in g.values() for v in n.get("inputs", {}).values() if isinstance(v, list)}
            self.assertLessEqual(used, set(g))
        g = {"13": {"inputs": {"latent_image": ["61", 0]}}, "61": {}}  # a picture that is redrawn starts from itself
        wall.white(g)
        self.assertEqual(set(g), {"13", "61"})

    def test_places_of_a_theme_do_not_get_to_create(self):
        """The positive prompt of a theme may name its place. What is worn, held or done stays."""
        import wall
        full, _ = wall.behind("red hair, coat, pocket square", "1girl, adult woman, {prompt}, (ski resort:1.2), alpine ski resort, (garage:1.2), garage worker, (underwater:1.3), ice rink, bar setting, "
                              "flower shop, surrounded by blooms, (ski poles:1.2), masterpiece", self.N, "")
        for x in ("resort", "garage:", "underwater", "rink", "setting", "shop", "blooms"):
            self.assertNotIn(x, full)
        for x in ("pocket square", "garage worker", "(ski poles:1.2)"):
            self.assertIn(x, full)

    def test_create_stresses_one_character(self):
        """1girl or 1boy and solo come first with weight, once."""
        import wall
        for words, who in (("red hair, coat", "1girl"), ("adult man, male focus, red hair, coat", "1boy")):
            full, neg = wall.behind(words, self.C, "blurry, 2girls, (multiple girls, text:1.2), multiple views", "")
            self.assertTrue(full.startswith(f"{wall.WHITE}, ({who}, solo:1."), full)
            self.assertEqual((full.count(who), full.count("solo")), (1, 1))
            self.assertEqual(neg, f"{store.led('2girls, (multiple girls, text:1.2), multiple views')}, {store.AGE_NEGATIVE}")
            self.assertIn("adult man" if who == "1boy" else "adult woman", full)
            whole, never = store.whole(full, neg)  # and the words for the whole body leave it alone
            self.assertTrue(whole.startswith(f"{wall.WHITE}, ({who}, solo:1."), whole)
            self.assertEqual(never, neg)
        self.assertNotIn("solo:1.", wall.behind(self.P, self.C, self.N, "forest")[0])  # a scene stays as it was

    def test_saved_whole_and_never_cropped(self):
        import engine
        j = {"id": "a", "stem": "x", "mode": "new", "scene": "beach", "crop": True, "page": [896, 1344]}
        self.assertFalse(engine.Engine.may_retry(j))
        g = engine.Engine.behind({"13": {"inputs": {"model": ["3", 0], "cfg": 5.5}}, "15": {"inputs": {"image": ["29", 0]}}, "37": {}}, j)
        self.assertNotIn("15", g)
        self.assertEqual((g["37"]["class_type"], g["37"]["inputs"]["images"]), ("SaveImage", ["29", 0]))
        self.assertTrue(engine.Engine.may_retry({"mode": "new", "scene": "", "crop": False}))
        self.assertFalse(engine.Engine.may_retry({"mode": "new", "scene": "", "crop": True}))

    def test_scenic(self):
        import wear
        from PIL import Image
        self.assertTrue(wear.scenic(Image.new("RGB", (300, 400), (40, 90, 160))))
        self.assertFalse(wear.scenic(Image.new("RGB", (300, 400), "white")))
        self.assertFalse(wear.scenic(Image.new("RGBA", (300, 400), (40, 90, 160, 0))))


class AnimationPrompts(unittest.TestCase):
    LOOK = "orange hair, ponytail, holding a lantern, standing, red coat, white shirt, boots"

    def test_from_the_picture(self):
        """Looks, what she holds, steps in order and a change of the face, also when the prompt does not say what happens."""
        import wan
        text = wan.write(known=self.LOOK, clothes=["red coat", "white shirt", "boots"], loop=False)
        for part in ("An adult woman with an orange ponytail", "wearing a red coat, a white shirt and boots", "is standing", "holding a lantern", "First, she", "Then she", "Finally, "):
            self.assertIn(part, text)
        self.assertEqual(text, wan.write(known=self.LOOK, clothes=["red coat", "white shirt", "boots"], loop=False))
        self.assertGreater(len({wan.write(known=self.LOOK, pick=n) for n in range(12)}), 3)

    def test_length_and_own_words(self):
        import wan
        short, long = (wan.write(known=self.LOOK, seconds=n) for n in (2, 5))
        self.assertLess(len(short.split()), len(long.split()))
        self.assertLessEqual(len(wan.write(known=self.LOOK, clothes=["red coat", "white shirt", "boots"], seconds=5, room=70).split()), 70)
        own = wan.write(idea="She waves at the viewer.", known=self.LOOK)
        self.assertIn("She waves at the viewer.", own)
        self.assertEqual(wan.write(idea=own, known=self.LOOK), own)

    def test_reads_well(self):
        import wan
        for known in ("red hair, hair bun, sitting, holding up a beaker", "black hair, determined", "", "blue hair, looking back, white jacket"):
            text = wan.write(known=known)
            for bad in (",,", "  ", " ,", "{", "of strands"):
                self.assertNotIn(bad, text)
        self.assertIn("holding a beaker", wan.write(known="red hair, hair bun, sitting, holding up a beaker"))

    def test_scores(self):
        import wan
        self.assertIn("motion score: 3.0", wan.scores("She dances on the spot."))
        self.assertIn("motion score: 2.5", wan.scores("She sleeps."))
        self.assertIn("motion score: 3.0", wan.scores("She waves."))


class AnimationLoras(unittest.TestCase):
    def test_names(self):
        import loras
        for name, want in {"Spin_high_noise.safetensors": "high", "12Low noise-Wind.safetensors": "low", "WindHighWan2_2.safetensors": "high", "Walk-22-L-e8.safetensors": "low", "Turn_HN_75.safetensors": "high",
                           "slow_motion.safetensors": "", "highlight.safetensors": "", "Flower glow.safetensors": ""}.items():
            self.assertEqual(loras.half(name)[0], want, name)

    def test_each_half_gets_its_own_file(self):
        import loras
        old = loras.files
        loras.files = lambda kind="sdxl": dict.fromkeys(["12High noise-Wind.safetensors", "40Low noise-Wind.safetensors", "Spin.safetensors", "Jump_low_noise.safetensors"] if kind == "wan" else [], "")
        try:
            got = loras.pairs()
            self.assertEqual(sorted(got), ["12High noise-Wind.safetensors", "Jump_low_noise.safetensors", "Spin.safetensors"])
            g = {n: {"class_type": "UNETLoader", "inputs": {}} for n in "12"}
            g.update({"5": {"class_type": "M", "inputs": {"model": ["1", 0]}}, "6": {"class_type": "M", "inputs": {"model": ["2", 0]}}})
            loras.put_video(g, {"loras": [{"file": f, "strength": .8, "words": ""} for f in sorted(got)]})

            def chain(node):
                out, n = [], g[node]["inputs"]["model"][0]
                while g[n]["class_type"] != "UNETLoader":
                    out.append(g[n]["inputs"]["lora_name"])
                    n = g[n]["inputs"]["model"][0]
                return n, out[::-1]
            self.assertEqual(chain("5"), ("1", ["12High noise-Wind.safetensors", "Spin.safetensors"]))
            self.assertEqual(chain("6"), ("2", ["40Low noise-Wind.safetensors", "Jump_low_noise.safetensors", "Spin.safetensors"]))
        finally:
            loras.files = old


class Deleting(unittest.TestCase):
    A, B, C = "medieval/Vera_Lindqvist/sfw/Vera_Lindqvist_sfw_medieval_00001_.png", "beach/Vera_Lindqvist/sfw/Vera_Lindqvist_sfw_beach_00001_.png", "medieval/Ada_Thorn/sfw/Ada_Thorn_sfw_medieval_00001_.png"

    def setUp(self):
        import sheets
        from PIL import Image
        self.d = tempfile.TemporaryDirectory()
        self.lib = os.path.join(self.d.name, "library")
        real = store.settings()
        for p in (mock.patch.object(store, "DATA", os.path.join(self.d.name, "data")), mock.patch.object(store, "settings", lambda: {**real, "library": self.lib})):
            p.start()
            self.addCleanup(p.stop)
        for f in (self.A, self.B, self.C):
            os.makedirs(os.path.dirname(self.at(f)), exist_ok=True)
            Image.new("RGBA", (40, 60), (200, 30, 30, 255)).save(self.at(f))
        store.library_changed()
        self.addCleanup(store.library_changed)
        self.sheet = sheets.save({"name": "One", "slots": [{"sticker": self.C}, {"sticker": self.A}]})["id"]

    def tearDown(self):
        self.d.cleanup()

    def at(self, f):
        return os.path.join(self.lib, *f.split("/"))

    def on(self):
        import sheets
        return [x and x["sticker"] for x in sheets.get(self.sheet)["slots"][:2]]

    def test_pictures(self):
        import care
        r = care.delete([self.A, self.B])
        self.assertEqual((r["n"], len(r["stay"])), (1, 1))  # one is on a sheet
        self.assertTrue(os.path.isfile(self.at(self.A)) and not os.path.isfile(self.at(self.B)))
        r = care.delete([self.A], off_sheets=True)
        self.assertEqual(self.on(), [self.C, None])
        care.undo_delete(r["kept"])
        self.assertEqual(self.on(), [self.C, self.A])
        self.assertTrue(os.path.isfile(self.at(self.A)))
        r = care.delete([self.C], off_sheets=True, good=True)
        self.assertEqual((r["n"], r["kept"]), (1, []))
        self.assertNotIn("Ada Thorn", [x["name"] for x in care.removed()])

    def test_a_character(self):
        import care
        here = lambda: "Vera Lindqvist" in store.people_of(store.current())
        everybody = {n: {} for n in ("Vera Lindqvist", "Ada Thorn")}
        with mock.patch.object(mix, "data", lambda: type("D", (), {"people": everybody})()):
            self.assertTrue(here())
            r = care.delete([], "Vera Lindqvist", off_sheets=True)
            self.assertEqual(r["n"], 2)
            self.assertFalse(here())
            self.assertTrue(store.stranger("Vera Lindqvist"))  # the name is free for somebody new
            self.assertIn("Ada Thorn", store.people_of(store.current()))
            self.assertTrue(os.path.isfile(self.at(self.C)))
            care.undo_delete(r["kept"], "Vera Lindqvist")
            self.assertTrue(here())
            self.assertEqual(self.on(), [self.C, self.A])
            care.delete([], "Vera Lindqvist", off_sheets=True)
            care.put_back([x["f"] for x in care.removed()][:1])  # one picture is back, so is she
            self.assertTrue(here())
            care.delete([], "Vera Lindqvist", off_sheets=True)
            store.add_person("Vera Lindqvist", True)
            self.assertTrue(here())


class EmptyStart(unittest.TestCase):
    def test_a_new_install_has_nobody(self):
        was = store.DATA, store.settings()["library"]
        with tempfile.TemporaryDirectory() as d:
            try:
                store.DATA = os.path.join(d, "data")
                name = next(iter(mix.data().people))
                self.assertTrue(store.start_empty())
                self.assertEqual([len(store.people_of({**x, "path": d})) for x in store.libraries()], [0] * len(store.libraries()))
                self.assertTrue(store.stranger(name))
                store.add_person(name, False)
                self.assertEqual(list(store.people_of(store.libraries()[0])), [name])
                self.assertFalse(store.stranger(name))
                self.assertFalse(store.start_empty())
                store.set_people("", "*")
                self.assertGreater(len(store.people_of(store.libraries()[0])), 2000)
            finally:
                store.DATA = was[0]

    def test_who_used_it_before_keeps_everybody(self):
        was = store.DATA
        with tempfile.TemporaryDirectory() as d:
            try:
                store.DATA = d
                os.makedirs(os.path.join(d, "heads"))
                self.assertFalse(store.start_empty())
                self.assertGreater(len(store.people_of(store.libraries()[0])), 2000)
            finally:
                store.DATA = was


class Pieces(unittest.TestCase):
    """Prompts are chosen from lists of tags, and how a saved character looks stays the same."""

    def test_adult_female_or_adult_male_in_every_prompt(self):
        for text, common, word, other in (("red hair, smile", "", "adult female", "adult male"), ("red hair", "1girl, solo, masterpiece", "adult female", "adult male"), ("adult female, red hair", "{sticker}", "adult female", "adult male"),
                                          ("adult man, male focus, brown hair", store.COMMON, "adult male", "adult female"), ("adult male, beard", "", "adult male", "adult female")):
            full = store.final_prompt(text, common, "")[0]
            self.assertEqual((full.count(word), full.count(other)), (1, 0), full)
        self.assertTrue(store.man("adult male, beard"))
        self.assertFalse(store.man("adult female, red hair"))

    def test_own_clothes_go_together_with_the_theme(self):
        was = "adult woman, red hair, smile, white shirt, brown vest, blue skirt, black boots, straw hat"
        on = lambda mine, text=was: pick.words(pick.put_on(text, mine, "pirate", "sfw"))
        self.assertEqual(pick.put_on(was, "", "pirate", "sfw"), was)
        self.assertEqual(on("(red boots:1.2)"), ["adult woman", "red hair", "smile", "white shirt", "brown vest", "blue skirt", "straw hat", "(red boots:1.2)"])
        self.assertEqual(on("green dress"), ["adult woman", "red hair", "smile", "brown vest", "black boots", "straw hat", "green dress"])
        self.assertEqual(on("scarf"), [*pick.words(was), "scarf"])
        self.assertEqual(on("red boots", ", ".join(on("red boots"))), on("red boots"))  # a second time changes nothing
        half = on("grey hoodie", "adult woman, blue dress, black boots")  # the dress goes, so the theme brings something for the legs
        self.assertNotIn("blue dress", half)
        self.assertEqual(sum(pick.place(x) == "bottom" for x in half), 1, half)

    def test_every_listed_tag_goes_to_its_own_piece(self):
        for man in (False, True):
            for part, rows in pick.groups("fantasy", "sfw", man).items():
                for g in rows:
                    self.assertTrue(g["tags"], g["name"])
                    for x in g["tags"]:
                        self.assertNotRegex(x, store.YOUNG)
                        if not g["key"] or part == "look":
                            self.assertEqual(pick.sort(x), part, x)

    def test_nothing_gets_lost(self):
        for i in range(40):
            p = mix.mix("", "pirate", "sfw", f"auto:{i}", store.choose(store.LOOK))["prompt"]
            c = pick.cut(p, "pirate", "sfw")
            self.assertEqual(sorted(x for k in (*pick.PARTS, "always") for x in c[k]), sorted(set(x for x in pick.words(p) if x not in pick.WHO)))
            self.assertTrue(c["clothes"] and c["look"])

    def test_influence(self):
        c = pick.cut("adult woman, (red hair:1.2), green eyes, (holding sword:0.8), (smile:1.4), red coat, (sparkle:1.2), holding bow \\(weapon\\)")
        self.assertEqual((c["look"], c["actions"], c["pose"], c["clothes"], c["special"]), (["(red hair:1.2)", "green eyes"], ["(holding sword:0.8)", "holding bow \\(weapon\\)"], ["(smile:1.4)"], ["red coat"], ["(sparkle:1.2)"]))
        self.assertEqual(mix.split("(red hair:1.2), standing")[0], "(red hair:1.2)")
        self.assertEqual(pick.cut("making a coral necklace, string bikini")["actions"], ["making a coral necklace"])

    def test_the_optional_prompts_need_a_yes_and_the_right_file(self):
        before = store.ratings()
        with mock.patch.object(packs.urllib.request, "urlopen", return_value=io.BytesIO(b"something else")) as web:
            with self.assertRaises(store.Problem):
                packs.get_extra(None)
            web.assert_not_called()
            with self.assertRaises(store.Problem):
                packs.get_extra(True)
        self.assertEqual(store.ratings(), before)

    def test_the_fingerprint_is_that_of_the_zip(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "optional-prompts-18plus", "SpaceLemon-optional-prompts-18plus.zip"), "rb") as h:
            raw = h.read()
        self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (packs.EXTRA["size"], packs.EXTRA["sha256"]))

    def test_random_tags_fit_the_theme_and_rating(self):
        for theme, man in (("fantasy", False), ("pirate", True)):
            for part, keys in (("pose", ("poses", "arms", "views", "faces")), ("actions", ("actions",)), ("special", ("details", "props", "roles"))):
                mine = {x for k in keys for x in rules.groups(theme, "sfw", man)[k]["terms"]}
                if man:  # and what anybody can do in this theme
                    mine |= {x for k in keys if k in ("actions", "props") for x in rules.groups(theme, "sfw", False)[k]["terms"] if not store.NOT_HIS.match(x)}
                seen, now = set(), ""
                for i in range(25):
                    got = pick.draw(part, theme, "sfw", man, now, seed=i)
                    self.assertTrue(got and {mix.bare(x) for x in got} <= mine, (part, got))
                    self.assertTrue(part != "pose" or pick.has_face(", ".join(got), theme, "sfw"), got)
                    now = ", ".join(got)
                    seen.add(now)
                self.assertGreater(len(seen), 3)
        with self.assertRaises(store.Problem):
            pick.draw("look", "fantasy", "sfw", False)

    def test_intimate_details_describe_the_body(self):
        for x in ("excessive pubic hair", "puffy nipples", "(large areolae:1.1)", "wide hips", "dark brown nipples", "very long pubic hair"):
            self.assertTrue(pick.bodily(x), x)
        self.assertEqual({pick.body_part(x) for x in ("puffy nipples", "large nipple", "(dark nipples:1.1)")}, {"nipple"})
        self.assertEqual(pick.body_part("round ass"), pick.body_part("big butt"))
        self.assertEqual(pick.body_part("excessive pubic hair"), "pubic hair")
        for x in ("nipples", "navel", "nipples through clothes", "wet skin", "spread thighs", "glowing skin", "breasts out", "bouncing breasts", "red dress"):
            self.assertFalse(pick.bodily(x), x)

    def test_intimate_details_only_for_r_and_18(self):
        p = part(details={"small navel": 2, "small navel peek": 2})
        self.addCleanup(rules._seen.clear)
        with themes(fantasy={r: p for r in store.RATINGS}):
            self.assertEqual(pick.cut("small navel, small navel peek", "fantasy", "nsfw+")["intimate"], ["small navel"])  # a part of the body, not what the clothes do
            self.assertEqual(pick.cut("small navel", "fantasy", "nsfw")["special"], ["small navel"])
            self.assertEqual([g["tags"] for g in pick.groups("fantasy", "nsfw++", False)["intimate"]], [list(pick.AT_RANDOM), ["small navel"]])
            self.assertIn(["small navel peek"], [g["tags"] for g in pick.groups("fantasy", "nsfw++", False)["special"]])
            self.assertEqual(pick.groups("fantasy", "nsfw", False)["intimate"], [])
        self.assertRaises(store.Problem, pick.draw, "intimate", "fantasy", "sfw", False)

    def test_always_tags_have_no_box(self):
        """What the positive prompt says anyway is not offered again."""
        self.addCleanup(rules._seen.clear)
        with themes(pirate={"sfw": part("adult woman, {prompt}, (pirate:1.3), tricorne")}):
            got = pick.cut("adult woman, (pirate:1.3), tricorne, smile, standing", "pirate", "sfw")
        self.assertEqual(got["always"], ["(pirate:1.3)", "tricorne"])
        self.assertNotIn("tricorne", got["clothes"] + got["special"] + got["look"])

    def test_library_is_read_again_after_a_change(self):
        calls = []
        with mock.patch.object(store, "_read_library", lambda: calls.append(1) or [{"f": "a.png", "theme": "t"}]), mock.patch.object(store, "settings", lambda: {"library": "x"}), mock.patch.object(store, "known", lambda: ["sfw"]):
            store.library_changed()
            a = store.library()
            a[0]["f"] = "changed by the caller"
            self.assertEqual(store.library()[0]["f"], "a.png")  # a copy each time, and read once
            self.assertEqual(len(calls), 1)
            store.library_changed()
            store.library()
            self.assertEqual(len(calls), 2)
        store.library_changed()

    def test_special_attributes_fit_the_theme(self):
        self.assertFalse(rules.worn_with("bikini pull", "nun habit, long dress"))
        self.assertTrue(rules.worn_with("bikini pull", "red bikini"))
        for t in store.themes():
            for man in (False, True):
                for g in rules.groups(t, "sfw", man).values():
                    self.assertFalse([x for x in g["terms"] if store.YOUNG.search(x)], t)
        self.assertEqual(rules.ORDER[:3], ("world", "roles", "clothes"))

    def test_extras(self):
        self.assertEqual(pick.with_extras("red hair, smile, red coat", "holding lantern, (smile:1.2), Holding Lantern"), "red hair, red coat, Holding Lantern, (smile:1.2)")
        self.assertEqual(pick.with_extras("red hair, smile", ""), "red hair, smile")
        self.assertEqual(pick.there("(holding lantern:1.3), black cat", "red hair, holding lantern"), ["(holding lantern:1.3)"])
        self.assertTrue(any(x["tag"] == "freckles" for x in pick.find("look", "freckles")))
        self.assertTrue(any(x["tag"] == "lantern" for x in pick.find("extras", "lantern")))

    def test_every_look_has_a_skin_tone(self):
        tones = {"pale skin", "fair skin", "tan", "dark skin"}
        self.assertEqual(mix.toned("adult woman, red hair"), "adult woman, red hair, fair skin")
        for had in ("red hair, (dark skin:1.1)", "red hair, tan", "red hair, dark-skinned female", "green skin, horns", "fox ears, body fur", ""):
            self.assertEqual(mix.toned(had), had)
        self.assertTrue(mix.toned("red hair, shiny skin").endswith("fair skin"))
        self.assertTrue(mix.toned("red hair, tan lines").endswith("fair skin"))
        self.assertIn(pick.words(pick.toned("red hair, blue eyes"))[-1], tones)
        self.assertEqual(pick.toned("red hair, blue eyes", "red hair, tan, dress"), "red hair, blue eyes, tan")
        for man in (False, True):
            for _ in range(30):
                self.assertEqual(sum(x in tones for x in pick.words(pick.complete("red hair", man))), 1)
                self.assertIn("dark skin", pick.words(pick.complete("dark skin", man)))
        self.assertEqual(pick.sort("fair skin"), "look")

    def test_every_theme_has_activities(self):
        """They are in the theme itself, under actions, and nowhere else."""
        for t in store.themes():
            for man in (False, True):
                acts = rules.groups(t, "sfw", man)["actions"]["terms"]
                self.assertGreater(len(acts), 5, (t, man))
                own = pick._own(t, "sfw")
                for x in acts:
                    self.assertTrue(rules.is_doing(x), x)
                    self.assertFalse(store.YOUNG.search(x) or store.PLACE.match(x) or wear.BARE.match(x), x)
                self.assertTrue(any(pick.sort(x, own) == "actions" for x in acts), t)
        self.assertFalse(rules.is_doing("red boots"))

    def test_what_is_remembered_belongs_to_the_themes_of_now(self):
        """The themes change while somebody is still working something out from the ones before."""
        rules._again()
        def slow(all_):
            with mock.patch.object(rules, "themes", lambda: {"other": {}}):
                self.assertEqual(rules._once("zz_test", lambda x: list(x)), ["other"])
            return "before"
        self.assertEqual(rules._once("zz_test", slow), "before")
        self.assertIn("beach", rules._once("zz_test", lambda x: list(x)))
        with mock.patch.object(rules, "themes", lambda: {}):
            self.assertFalse(rules.is_doing("holding whistle"))
        self.assertTrue(rules.is_doing("holding whistle"))

    def test_a_new_activity_is_known_everywhere(self):
        self.assertEqual(pick.sort("stealth pose"), "special")
        got = copy.deepcopy(rules.themes()["beach"])
        got["sfw"]["women"]["groups"]["actions"]["terms"] = {"stealth pose": 2}
        rules.write("zz_new", got)
        try:
            self.assertEqual(pick.sort("stealth pose"), "actions")
            self.assertEqual(pick.bare(pick.doing("adult woman, red hair", "zz_new", "sfw", False)), "stealth pose")
        finally:
            rules._away(rules._path("zz_new"))

    def test_activities_in_a_file_are_the_actions(self):
        part = {"positive": "1girl, {prompt}", "negative": "bad", "actions": {"normal": ["reading", "waving"]}, "activities": {"regularly": ["reading", "holding map"], "rarely": ["dancing"], "rarely_percent": 2}}
        read_ = lambda p: rules._from_text(json.dumps({"theme": "zz_file", "ratings": {"PG": {"women": p}}}))["zz_file"]["sfw"]["women"]["groups"]["actions"]
        both = read_(part)
        self.assertEqual(both["terms"], {"reading": 2, "waving": 2, "holding map": 3, "dancing": 1})
        self.assertEqual(read_({k: v for k, v in part.items() if k != "actions"})["terms"], {"reading": 3, "holding map": 3, "dancing": 1})
        self.assertEqual(rules._part(part)["groups"]["actions"]["terms"], both["terms"])
        self.assertNotIn("activities", rules._raw({**part, "groups": rules._part(part)["groups"]}))
        self.assertEqual(read_({**part, "activities": {"normal": "running"}})["terms"], {"reading": 2, "waving": 2, "running": 2})

    def test_random_prompts_are_simple(self):
        for theme in store.themes():
            for i in range(12):
                got = rules.Draw(theme, "sfw", str(i), False).make()
                self.assertTrue(len(got["poses"]) < 2 and len(got["props"]) < 2 and sum(map(len, got.values())) - len(got["colours"]) <= 14, (theme, got))

    def test_a_jacket_in_pg_has_a_shirt_under_it(self):
        for theme in store.themes():
            for i in range(25):
                on = rules.Draw(theme, "sfw", f"j{i}", False).make()["clothes"]
                self.assertTrue(not any(rules.OPEN.search(x) for x in on) or any(rules.UNDER.search(x) and not rules.OPEN.search(x) for x in on), (theme, on))

    def test_nothing_is_said_twice(self):
        full = store.final_prompt("adult woman, red hair, mature female, red hair, (smile:1.2)", "1girl, solo, adult woman, (mature female:1.2), {sticker}, smile", "")[0]
        self.assertEqual([full.count(x) for x in ("adult woman", "mature female", "red hair", "(smile:1.2)")], [1, 1, 1, 1], full)

    def test_nothing_chosen_under_actions_is_something_of_the_theme(self):
        seen, theirs = [], {rules.same(x) for x in rules.groups("pirate", "sfw")["actions"]["terms"]}
        for i in range(9):
            x = pick.doing("adult woman, red hair, red coat, standing", "pirate", "sfw", False)
            rules.use(pick.words(x))
            self.assertTrue(x and all(rules.same(pick.bare(y)) in theirs for y in pick.words(x)), x)
            seen += map(pick.bare, pick.words(x))
        for _ in range(40):
            self.assertFalse(pick.WHOLE.match(pick.doing("adult woman, sitting", "pirate", "sfw", False)))
        for text in ("adult woman, reading", "adult woman, arms up", "adult woman, jumping"):  # an action, both hands, the whole body
            self.assertEqual(pick.doing(text, "pirate", "sfw", False), "", text)
        self.assertTrue(pick.doing("adult man, standing", "pirate", "sfw", True))
        self.assertEqual(pick.doing("adult woman", "no such theme", "sfw", False), "")
        self.assertEqual(pick.with_doing("adult woman, red coat, standing, smile", "(mending a sail:1.3)"), "(mending a sail:1.3), adult woman, red coat, smile")
        self.assertEqual(pick.with_doing("adult woman, standing", "mending a sail", True), "mending a sail, adult woman, standing")
        self.assertEqual(pick.idle("adult woman, red coat, (holding map:1.2), waving", "pirate", False, "sfw"), "adult woman, red coat, waving")
        self.assertEqual(pick.without("adult woman, (mending a sail:1.2), standing", "mending a sail"), "adult woman, standing")
        self.assertEqual(pick.without("adult woman, standing", ""), "adult woman, standing")

    def test_intimate_details_go_into_pictures_above_pg(self):
        with mock.patch.object(mix, "intimate_for", lambda name, rating, man=False, new="": ["small navel", "(freckled skin:0.8)"] if rating != "sfw" and name == "Ann Reed" else []):
            self.assertEqual(mix.with_intimate("adult woman, red hair", "Ann Reed", "nsfw"), "adult woman, red hair, (small navel:1.2), (freckled skin:0.8)")
            self.assertEqual(mix.with_intimate("adult woman, small navel, red hair", "Ann Reed", "nsfw"), "adult woman, red hair, (small navel:1.2), (freckled skin:0.8)")
            again = mix.with_intimate("adult woman, (small navel:1.4), red hair", "Ann Reed", "nsfw")
            self.assertEqual(again, "adult woman, (small navel:1.4), red hair, (freckled skin:0.8)")
            self.assertEqual(mix.with_intimate(again, "Ann Reed", "nsfw"), again)
            self.assertEqual(mix.with_intimate("adult woman, red hair", "Ann Reed", "sfw"), "adult woman, red hair")
            self.assertEqual(mix.with_intimate("adult woman", "Bea Holt", "nsfw"), "adult woman")

    def test_only_the_body_is_an_intimate_detail(self):
        self.assertEqual(pick.only_bodily("wide hips, red dress, (small navel:1.3), waving, wide hips, blue hair, navel, black cat"), ["wide hips", "(small navel:1.3)"])
        self.assertEqual(pick.only_bodily(None), [])
        for q in ("wide", "hair", "red", "small"):
            self.assertTrue(all(pick.bodily(x["tag"]) for x in pick.find("intimate", q)))
        self.assertIn("wide hips", [x["tag"] for x in pick.find("intimate", "wide")])

    def test_every_box_takes_its_own_tags(self):
        right = {"look": "red hair, freckles, cat ears, wide hips, tattoo", "clothes": "red boots, space helmet, neon jacket with lights, sunglasses, glasses, crown", "pose": "sitting, smile, from behind, crossed arms, dynamic pose, cowboy shot, running",
                 "actions": "reading, holding lantern, dancing, running", "intimate": "wide hips, small navel", "extras": "black cat, sparkle, umbrella, a big red balloon, backlighting"}
        for part, text in right.items():
            self.assertEqual(pick.sift(part, text), {"names": pick.words(text), "home": {}}, part)
        self.assertEqual(pick.sift("extras", "red hair, red boots, sitting, reading, small navel, black cat"),
                         {"names": ["black cat"], "home": {"red hair": "look", "red boots": "clothes", "sitting": "pose", "reading": "actions", "small navel": "intimate"}})
        for part in ("look", "clothes", "pose", "actions", "intimate"):
            self.assertEqual(pick.sift(part, "black cat"), {"names": [], "home": {"black cat": "extras"}})
        self.assertEqual(pick.sift("every", "smile, reading, black cat, red hair, red boots, small navel")["names"], ["smile", "reading", "black cat"])
        self.assertEqual(pick.sift("vary", "smile, reading, black cat, red hair, red boots, small navel")["names"], ["smile", "reading", "black cat", "red boots"])

    def test_every_offered_tag_may_be_chosen(self):
        for theme in ("fantasy", "pirate", "scifi"):
            own = pick._own(theme, "sfw")
            for man in (False, True):
                for part, rows in pick.groups(theme, "sfw", man).items():
                    for g in rows:
                        for x in g["tags"]:
                            self.assertTrue(pick.allowed("extras" if part == "special" else part, x, own), (part, x))

    def test_intimate_details_are_saved_once(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(mix, "_intimate_file", lambda: os.path.join(t, "i.json")), mock.patch.object(mix, "data", lambda: mock.Mock(people={"Ann Reed": {}})):
            mix.learn("Ann Reed", "fantasy", "nsfw+", "red hair", close="wide hips")
            self.assertEqual(mix.intimate("Ann Reed"), ["wide hips"])
            mix.learn("Ann Reed", "fantasy", "nsfw+", "red hair", close="small navel")
            self.assertEqual(mix.intimate("Ann Reed"), ["wide hips"])

    def test_new_characters_get_details_at_random(self):
        """One of a fixed list, whatever the theme is."""
        now = mock.patch.object(store, "ratings", lambda: list(store.RATINGS))
        now.start()
        self.addCleanup(now.stop)
        self.assertEqual({pick.born(False) for _ in range(1500)}, set(pick.AT_RANDOM))
        self.assertEqual(set(pick.AT_RANDOM) - {pick.born(True) for _ in range(1500)}, {"female pubic hair"})
        self.assertEqual(len(pick.AT_RANDOM), 19)
        self.assertEqual(pick.only_bodily(", ".join(pick.AT_RANDOM)), list(pick.AT_RANDOM))  # each of them can be saved
        for x in pick.AT_RANDOM:
            for rating in store.ratings():
                self.assertEqual(mix.intimate_for("Nobody Here", rating, new=x), [x] if rating in pick.INTIMATE else [])
            self.assertNotEqual(pick.draw("intimate", "", "+", False, now=x), [x])
        with mock.patch.object(store, "ratings", lambda: ["sfw", "nsfw"]):  # without R and 18+ there are none
            self.assertEqual(pick.born(False), "")

    def test_intimate_details_stay_with_the_character(self):
        self.addCleanup(rules._seen.clear)
        p = {"sfw": part(), "nsfw": part(details={"zz mild": 1}), "nsfw+": part(details={"zz mild": 1, "zz more": 1}), "nsfw++": part(details={"zz more": 1, "zz most": 2})}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(mix.store, "settings", lambda: {"prompts": t}), themes(fantasy=p):
            mix.keep_intimate("Ann Reed", "zz mild, zz more, zz most, zz own, schoolgirl")
            self.assertEqual(mix.intimate("Ann Reed"), ["zz mild", "zz more", "zz most", "zz own"])
            self.assertEqual(mix.intimate_for("Ann Reed", "sfw"), [])
            self.assertEqual(mix.intimate_for("Ann Reed", "nsfw"), [])  # only R and 18+
            self.assertEqual(mix.intimate_for("Ann Reed", "nsfw+"), ["zz mild", "zz more", "zz own"])
            self.assertEqual(mix.intimate_for("Ann Reed", "nsfw++"), ["zz more", "zz most", "zz own"])
            mix.rename_intimate("ann reed", "Ann Hale")
            self.assertEqual(mix.intimate("Ann Reed"), [])
            self.assertEqual(len(mix.intimate("Ann Hale")), 4)

    def test_random_tags_leave_the_body_alone(self):
        for theme in ("mythic", "fantasy", "beastkin"):
            for part in ("actions", "special"):
                for i in range(15):
                    try:
                        got = pick.draw(part, theme, "sfw", False, seed=i, many=3)
                    except store.Problem:
                        continue
                    self.assertFalse([x for x in got if pick.BODY.search(x)], (theme, part, got))
        for x in ("fins", "mythic harpy", "fox ears", "black wings", "mythic cyclops"):
            self.assertTrue(pick.BODY.search(x), x)
        for x in ("holding sword", "mythic goddess of war", "smile", "sparkle", "crown"):
            self.assertFalse(pick.BODY.search(x), x)

    def test_as_many_random_tags_as_wanted(self):
        for theme, man in (("fantasy", False), ("beach", True), ("contemporary", False)):
            for part, most in pick.MOST.items():
                if part == "intimate":  # only for R and 18+
                    continue
                for many in range(1, 8):
                    for i in range(6):
                        got = pick.draw(part, theme, "sfw", man, seed=i, many=many)
                        self.assertEqual(len({rules.same(x) for x in got}), len(got))
                        self.assertTrue(1 <= len(got) <= min(max(many, 2) if part == "pose" else many, most), (theme, part, many, got))  # the expression is always there  # fewer when the theme has no more that fit
                        roles = set(rules.groups(theme, "sfw", man)["roles"]["terms"])
                        self.assertLessEqual(len(roles & {mix.bare(x) for x in got}), 1)
        self.assertFalse(pick._beside("faces", "light smile", [("faces", "grin")]))
        self.assertTrue(pick._beside("faces", "closed eyes", [("faces", "grin")]))
        self.assertFalse(pick._beside("arms", "hand on own hip", [("arms", "hugging own legs")]))
        self.assertTrue(pick._beside("arms", "hand on own hip", [("arms", "hand in own hair")]))

    def test_build_tags_are_a_look(self):
        self.assertEqual(pick.sort("gigantic breasts"), "look")

    def test_spread_shares_the_tags_out(self):
        names = ["A", "B", "C", "D", "E", "F"]
        got = pick.spread("red hair, blonde hair, black hair, green eyes", names, False, random.Random(3))
        hairs = [next(c for c in ("red hair", "blonde hair", "black hair") if c in got[n]) for n in names]
        self.assertEqual(sorted(hairs), sorted(["red hair", "blonde hair", "black hair"] * 2))  # each twice, in turn
        for n in names:
            self.assertIn("green eyes", got[n])  # alone in its group: everybody
            self.assertEqual(sum(c in got[n] for c in ("red hair", "blonde hair", "black hair")), 1)
            self.assertTrue(got[n].startswith("adult woman"))

    def test_rivals_are_drafts_of_a_new_character_with_another_look(self):
        a = {"id": "a", "title": "Nova Quill", "prompt": "adult woman, red hair, green eyes, smile, sitting", "look": "adult woman, red hair, green eyes"}
        b = {"id": "b", "title": "nova quill", "prompt": "adult woman, blue hair, green eyes, standing", "look": ""}
        c = {"id": "c", "title": "Nova Quill", "prompt": "adult woman, red hair, green eyes, running, red coat", "look": ""}  # same look, another theme
        d = {"id": "d", "title": "Nova Quill", "kind": "anim", "prompt": "blue hair"}
        e = {"id": "e", "title": "Other One", "prompt": "adult woman, blue hair"}
        self.assertEqual(pick.rivals(a, [a, b, c, d, e]), ["b"])
        self.assertEqual(pick.rivals(d, [a, b, c, d, e]), [])

    def test_same_for_all_keeps_one_hair_colour(self):
        got = pick.complete("red hair, blonde hair", False)
        self.assertIn("blonde hair", got)
        self.assertNotIn("red hair", got)
        self.assertIn("(red hair:1.2)", store.final_prompt("(red hair:1.2), green eyes", "", "")[0])

    def test_clothes_of_a_saved_outfit_stay_together(self):
        self.assertEqual(pick.cut("red hair, smile, green thing, gold sun", garment="green thing, gold sun")["clothes"], ["green thing", "gold sun"])

    def test_the_look_is_held(self):
        out = pick.hold("blue hair, red eyes, pointy ears, red coat, smile", "adult woman, (red hair:1.2), green eyes")
        self.assertEqual(out, "adult woman, (red hair:1.2), green eyes, pointy ears, red coat, smile".replace("adult woman", "red coat, adult woman").replace("ears, red coat", "ears"))
        self.assertIn("male focus", pick.hold("blue hair, smile", "adult man, male focus, black hair"))

    def test_a_look_needs_hair_and_eyes(self):
        for bad in ("", "red hair", "green eyes", "long hair, hair between eyes", "freckles"):
            with self.assertRaises(store.Problem, msg=bad):
                pick.check_look(bad)
        for good in ("red hair, green eyes", "(red hair:1.2), (green eyes:0.8)", "bald, brown eyes"):
            pick.check_look(good)

    def test_random_look_is_made_of_listed_tags(self):
        for look, man in ((store.LOOK, False), (store.LOOK_MAN, True)):
            listed = {x for g in pick.groups("", "", man)["look"] for x in g["tags"]}
            for _ in range(60):
                x = store.choose(look)
                pick.check_look(x)
                self.assertFalse([y for y in pick.words(x) if y not in listed and y not in pick.WHO])

    def test_random_tags_for_several_new_ones(self):
        for man in (False, True):
            listed = {x for g in pick.groups("", "", man)["look"] for x in g["tags"]}
            for _ in range(30):
                same = pick.together("same", man)
                self.assertEqual((len(same), len({pick._group(x) for x in same})), (3, 3), same)
                deal = pick.together("spread", man)
                count = lambda g: sum(pick._group(x) == g for x in deal)
                self.assertEqual([count(g) for g, _ in pick.SHARED], [n for _, n in pick.SHARED], deal)
                self.assertEqual(len(set(deal)), len(deal))
                self.assertLessEqual({*same, *deal}, listed)
                self.assertFalse(set(deal) & set(pick.together("spread", man, ", ".join(deal))) - {x for x in deal if pick._group(x) == "build"})
                people = pick.spread(", ".join(deal), ["A", "B", "C"], man)
                self.assertEqual(len({next(x for x in pick.words(p) if pick._group(x) == "hair") for p in people.values()}), 3)

    def test_many_new_ones_share_what_was_chosen(self):
        for man in (False, True):
            for _ in range(30):
                got = pick.words(pick.complete("(red hair:1.2), glasses", man))
                self.assertIn("(red hair:1.2)", got)
                self.assertEqual(sum(bool(pick.HAIR.search(pick.bare(x))) for x in got), 1)
                pick.check_look(", ".join(got))
                self.assertEqual(store.man(", ".join(got)), man)

    def test_search_stays_in_its_piece(self):
        self.assertIn("red hair", [x["tag"] for x in pick.find("look", "red ha")])
        self.assertFalse([x for x in pick.find("special", "hair") if pick.sort(x["tag"]) == "look"])
        self.assertFalse([x for x in pick.find("special", "child")])

    def test_saved_characters_are_locked(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "pirate", "Red_Tester", "sfw"))
            with mock.patch.object(store, "libraries", lambda: [{"id": "", "name": "x", "path": d}]):
                self.assertTrue(pick.locked("Red Tester"))
                self.assertFalse(pick.locked("Blue Tester"))
                self.assertFalse(pick.locked(""))

    def test_the_chosen_look_is_what_is_remembered(self):
        was, at = store.settings()["prompts"], tempfile.mkdtemp(dir=TMP.name)
        shutil.copytree(was, os.path.join(at, "p"))
        store.save_settings(prompts=os.path.join(at, "p"))
        self.addCleanup(store.save_settings, prompts=was)
        mix.learn("Pick Tester", "pirate", "sfw", "pointy ears, red hair, green eyes, smile, red coat", own="adult woman, (red hair:1.2), green eyes, fair skin")
        self.assertEqual(mix.person("Pick Tester")["look"], "adult woman, (red hair:1.2), green eyes, fair skin")


class Looks(unittest.TestCase):
    def test_random_look_has_no_clothes_or_pose(self):
        for look, man in ((store.LOOK, False), (store.LOOK_MAN, True)):
            for _ in range(60):
                x = store.choose(look)
                self.assertNotIn("{", x)
                self.assertEqual(set(x.split(', ')) - set(mix.look_of(x).split(', ')) - {'hairclip', 'hair ribbon', 'earrings', 'glasses', 'stud earrings'}, set())
                self.assertEqual(store.man(x), man)

    def test_look_of_a_whole_prompt(self):
        self.assertEqual(mix.look_of("{name}, black hair, green eyes, smile, red jacket, boots, standing"), "black hair, green eyes")


class Creating(unittest.TestCase):
    """Styles, two characters in a scene, and the character card."""

    ONE = "adult woman, long hair, red hair, orange eyes, blue jacket, brown pants, boots, standing, smile"
    MAN = "adult man, male focus, short hair, black hair, beard, white shirt, green vest, black pants"

    def test_styles(self):
        for k in style.STYLES:
            full, avoid = style.put(k, self.ONE, "blurry")
            self.assertNotEqual(full, self.ONE)
            self.assertIn("red hair", full)
            self.assertIn("blurry", avoid)
            self.assertTrue(os.path.isfile(os.path.join(style.PICTURES, k + ".jpg")), k)
        self.assertEqual(style.put("", self.ONE, "blurry"), (self.ONE, "blurry"))

    def test_chibi_is_pg_only(self):
        style.check("chibi", "sfw", self.ONE)
        for rating in ("nsfw", "nsfw+", "nsfw++"):
            with self.assertRaises(store.Problem):
                style.check("chibi", rating, self.ONE)
            with self.assertRaises(store.Problem):
                style.check("", rating, self.ONE + ", chibi")

    def other(self, man):
        return {"act": "holding hands", **duo.person(self.MAN if man else self.ONE.replace("red", "green"), "western", "sfw", False, "")}

    def test_two_keep_their_own_words(self):
        a, b, avoid = duo.words(self.ONE, "western", "sfw", self.other(False), "beach", "", "full", "blurry, 2girls")
        self.assertTrue("red hair" in a and "red hair" not in b and "green hair" in b and "green hair" not in a)
        for x in (a, b):
            self.assertIn("2girls", x)
            self.assertIn("beach", x)
            self.assertIn("holding hands", x)
        self.assertEqual(avoid, f"{store.FIRST}, 2girls, {store.AGE_NEGATIVE}")

    def test_two_counts(self):
        a, b, avoid = duo.words(self.ONE, "western", "sfw", self.other(True), "beach", "", "full", "blurry")
        self.assertTrue("1girl, 1boy" in a and "1girl, 1boy" in b)
        self.assertEqual(avoid, f"{store.FIRST}, {store.AGE_NEGATIVE}")
        self.assertTrue("beard" in b and "beard" not in a)
        self.assertIn("2boys", duo.words(self.MAN, "western", "sfw", self.other(True), "beach", "", "full", "blurry")[0])

    def test_two_adults_only(self):
        with self.assertRaises(store.Problem):
            duo.words(self.ONE, "western", "sfw", {**self.other(False), "act": "playing with a child"}, "beach", "", "full", "")

    def test_bio_goes_with_the_look(self):
        r = random.Random(4)
        for i in range(200):
            tall, man = bio.invent("adult woman, tall female, large breasts, wide hips", "fantasy", False, r), bio.invent("adult man, muscular male", "western", True, r)
            self.assertGreaterEqual(int(tall["height"]), 177)
            self.assertEqual(bio.tags(tall, "adult woman, tall female, large breasts, wide hips, narrow waist", False), [])  # nothing against what the look says
            for b in (tall, man):
                self.assertGreaterEqual(int(b["age"]), 22)
                self.assertEqual(bio.check(b), b)
                self.assertRegex(b["home"], r"^[A-Z][\w ]+, [A-Z][\w ]+$")  # city, country
            self.assertFalse({"video games", "coffee", "photography"} & set(tall["likes"].split(", ")))
        self.assertGreaterEqual(int(bio.invent("old man", "noir", True, r)["age"]), 60)

    def test_work_goes_with_the_country(self):
        for home in {x for g in (bio.WORLD, *bio.CITIES.values()) for x in g}:
            land = home.rsplit(", ", 1)[1]
            self.assertIn(land, work.JOBS)
            self.assertIsNotNone(flags.flag(home), home)
            self.assertEqual(flags.flag(home, 40).size, (60, 40))
        for rows in (work.ANY, *work.JOBS.values()):
            for x in rows:
                self.assertEqual(bio.check({"work": x.rstrip("*")})["work"], x.rstrip("*"))
        of = lambda land: {x.rstrip("*") for x in work.JOBS[land]}
        for _ in range(60):
            self.assertIn(bio.fill({"home": "Osaka, Japan"}, "", "beach", False)["work"].lower(), {x.lower() for x in of("Japan")})
            self.assertFalse(work.new("japan", True).lower() + "*" in work.JOBS["Japan"])  # nothing of our time in a theme of long ago
        self.assertEqual(bio.fill({"work": "Spy"}, "", "", False)["work"], "Spy")
        self.assertTrue(work.new("atlantis"))
        self.assertIsNone(flags.flag("Poseidonis, Atlantis"))
        self.assertIsNotNone(flags.flag("Leeds, UK"))

    def test_extra_info_is_never_the_same(self):
        got = [bio.invent("adult woman", ("fantasy", "scifi", "")[i % 3], False)["extra"] for i in range(400)]
        self.assertEqual(len({quirk._plain(x) for x in got}), 400)
        for x in got:
            self.assertEqual(bio.check({"extra": x})["extra"], x)
        a, b = bio.of("Zz Quirk One", "red hair", "beach"), bio.of("Zz Quirk Two", "red hair", "beach")
        self.assertNotEqual(a["extra"], b["extra"])
        self.assertEqual(bio.of("Zz Quirk One", "red hair", "beach"), a)  # somebody who is there keeps it
        self.assertEqual(bio.fill({"extra": "Owns a boat"}, "", "beach", False)["extra"], "Owns a boat")
        for k, xs in quirk.PARTS.items():
            self.assertEqual(len(set(xs)), len(xs), k)
        self.assertLessEqual(max(len(re.sub(r"\{(\w+)\}", lambda m: max(quirk.PARTS[m[1]], key=len), x)) for x in quirk.LINES), bio.LONG["extra"])

    def test_bio_shapes_the_look(self):
        self.assertEqual(bio.refine("adult woman, red hair", {"age": "30", "height": "182", "figure": "88-64-90"}, False), "adult woman, red hair, tall female, medium breasts")
        self.assertEqual(bio.tags({"height": "165", "figure": "88-64-90"}, "medium breasts", False), [])
        self.assertEqual(bio.tags({"age": "50", "height": "195", "figure": "120-85-98"}, "", True), ["tall", "broad shoulders", "mature male"])
        for x in (x for g in bio.QUIRKS.values() for x in g):
            self.assertEqual(bio.check({"extra": x})["extra"], x)  # it fits, and says nothing that is not allowed
        for group in bio.LIKES.values():
            for x in group.values():
                self.assertTrue(not x or pick.sort(x) == "actions", x)

    def test_bio_is_checked(self):
        got = bio.check({"age": " 28 ", "height": "5 ft 8", "figure": "36 26 38", "likes": "tea"})
        self.assertEqual((got["age"], got["height"], got["figure"], got["home"]), ("28", "173", "91-66-97", ""))
        self.assertEqual(bio.check({"height": "1.72 m"})["height"], "172")
        for bad in ({"age": "17"}, {"age": "28.5"}, {"age": "old"}, {"height": "90"}, {"figure": "90-60"}, {"likes": "schoolgirl"}, {"home": "with teenagers"}, {"extra": "She is 16 years old"}):
            self.assertRaises(store.Problem, bio.check, bad)

    def test_bio_is_saved_once_and_renamed(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(bio, "_file", lambda: os.path.join(d, "bios.json")):
            one = bio.of("Ann Reed", "adult woman, red hair", "fantasy")
            self.assertEqual(one, bio.of("Ann Reed", "adult woman, red hair", "fantasy"))  # nothing saved: still the same every time
            bio.keep("Ann Reed", {**one, "age": "31"}, True)
            bio.keep("ann reed", {**one, "age": "44"}, True)
            self.assertEqual(bio.saved("Ann Reed")["age"], "31")
            bio.keep("Ann Reed", {**one, "age": "44"})
            bio.rename("Ann Reed", "Bea Holt")
            self.assertEqual((bio.saved("Ann Reed"), bio.saved("Bea Holt")["age"]), (None, "44"))

    def test_characters_over_several_sheets(self):
        have = {n: [n + "1", n + "2"] for n in "abcde"}
        for _ in range(30):
            got = sheets.deal(have, 3, 3)
            self.assertEqual([len(x) for x in got], [3, 3, 3])
            who = [[f[0] for f in x] for x in got]
            self.assertTrue(all(len(set(x)) == 3 for x in who), who)
            self.assertEqual(len(set(who[0] + who[1][:2])), 5, who)  # everybody once before anybody twice
            self.assertEqual(len({f for x in got for f in x}), 9)  # and then another picture
        self.assertEqual(sheets.share(list("abcdefg"), 3), [["a", "b", "c"], ["d", "e"], ["f", "g"]])

    def test_names_on_a_sheet(self):
        page = {"w": 21, "h": 29.7}
        plain, named = sheets.layout(page, 5), sheets.layout(page, 5, True)
        self.assertLess(named[1], plain[1])
        self.assertLessEqual(named[1] * sheets.tall(5, True), 29.7)
        for sticker in (True, False):
            im = sheets.label("Ann Reed", 5, 4, "#ffffff", sticker)
            self.assertIsNotNone(im.getbbox())
            self.assertLessEqual(im.width, sheets.px(4))
        self.assertLessEqual(sheets.label("Wilhelmina Featherstonehaugh-Cholmondeley", 5, 4, "#ffffff", True).width, sheets.px(4))

    def _prints(self, d, folks):
        """A small library: folks is [(name, theme, man)]"""
        os.makedirs(os.path.join(d, "lib"))
        lib = []
        for n, (name, theme, _) in enumerate(folks):
            p = os.path.join(d, "lib", f"{n}.png")
            im = Image.new("RGBA", (300, 900))
            ImageDraw.Draw(im).ellipse((60, 20, 240, 880), fill=(200, 60 + n * 9 % 150, 80, 255))
            im.save(p)
            lib.append({"f": f"{theme}/{name.replace(' ', '_')}/sfw/{n}.png", "name": name, "theme": theme, "rating": "sfw", "t": n, "path": p})
        at = {x["f"]: x["path"] for x in lib}
        men = {n: {"name": n, "man": m, "look": "red hair", "theme": t} for n, t, m in folks}
        for a, b, c in ((prints.store, "library", lambda: [dict(x) for x in lib]), (prints.store, "sticker_path", lambda f: at[f]), (prints.store, "themes", lambda: {"western": "", "beach": "", "halloween": "", "medieval": ""}), (prints.mix, "data", lambda: mock.Mock(people=men, themes={})),
                        (prints, "_file", lambda: os.path.join(d, "prints.json")), (prints, "ART", os.path.join(d, "art")), (prints, "TO", os.path.join(d, "out")), (prints.heads, "where", lambda im: ((100, 20, 200, 120), 1)), (bio, "_file", lambda: os.path.join(d, "bios.json"))):
            m = mock.patch.object(a, b, c)
            m.start()
            self.addCleanup(m.stop)

    def test_many_poses_at_once(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "DIR", os.path.join(d, "poses")), mock.patch.object(pose.store, "DATA", d):
            p = {"w": 832, "h": 1216, "strength": .8, "points": [[.5, .1 + n / 30] for n in range(18)], "tags": ["sitting", "crossed legs", "sitting"]}
            self.assertEqual(pose.keep_all([{"name": "Dance", "pose": p}, {"name": "dance", "pose": p}, {"name": "x" * 60, "pose": p}, {"name": "x" * 60, "pose": p}]), 4)
            self.assertEqual(pose.keep_all([{"name": "Dance", "pose": p}]), 1)
            names = [x["name"].lower() for x in pose.saved()]
            self.assertEqual(names, ["dance", "dance 2", "dance 3", "x" * 38 + " 2", "x" * 40])
            self.assertEqual(pose.saved()[0]["pose"]["tags"], ["sitting", "crossed legs"])
            self.assertRaises(store.Problem, pose.keep_all, [{"name": "a", "pose": p}, {"name": "b", "pose": None}])
            self.assertRaises(store.Problem, pose.keep_all, [{"name": "a", "pose": {**p, "tags": ["teenager"]}}])
            self.assertEqual(len(pose.saved()), 5)  # all of them or none
            self.assertEqual(pose.check({k: v for k, v in p.items() if k != "tags"})["tags"], [])  # saved by an older version

    def test_a_saved_pose_is_changed(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pose, "DIR", os.path.join(d, "poses")), mock.patch.object(pose.store, "DATA", d):
            p = {"w": 832, "h": 1216, "strength": .8, "points": [[.5, .1 + n / 30] for n in range(18)], "tags": ["sitting"]}
            pose.keep_all([{"name": "One", "pose": p}, {"name": "Two", "pose": p}])
            pose.change("One", {**p, "tags": ["standing"]})
            self.assertRaises(store.Problem, pose.rename, "One", "Two")
            pose.rename("One", "one")
            pose.rename("one", "Three")
            self.assertEqual({x["name"]: x["pose"]["tags"] for x in pose.saved()}, {"Three": ["standing"], "Two": ["sitting"]})
            for wrong in (lambda: pose.change("Four", p), lambda: pose.rename("Four", "Five"), lambda: pose.change("Two", None)):
                self.assertRaises(store.Problem, wrong)

    def test_somebody_small_is_found(self):
        """The reader only knows a person who fills what it looks at, so it looks at parts of the picture."""
        im = np.asarray(Image.effect_noise((1600, 800), 90).convert("RGB"))
        who = (1150, 400, 1330, 760)

        def look(rgb, box):
            x0, y0, x1, y1 = box
            big = (who[3] - who[1]) / (y1 - y0)
            seen = big > .5 and x0 <= who[0] and x1 >= who[2] and y0 <= who[1] and y1 >= who[3]
            return np.stack([np.resize(np.linspace(who[0], who[2], 17), 133), np.resize(np.linspace(who[1], who[3], 17), 133)], 1), np.full(133, .9 if seen else .1)
        with mock.patch.object(pose, "_look", look):
            self.assertIsNone(pose._find(im))
            pts, sure = pose._near(im)
            self.assertTrue(who[0] <= pts[:, 0].min() and pts[:, 1].max() <= who[3])
        self.assertEqual(pose.around(Image.new("RGB", (1000, 500)), [-2, -1, 4, 3]).size, (250, 166))
        self.assertEqual(pose.around(Image.new("RGB", (100, 200)), [.1, .1, .8, .8]).size, (100, 200))

    def test_the_whole_figure_is_read(self):
        """An arm that the first look misses is looked for again, and the page keeps the picture around a figure with a part missing."""
        body = np.stack([np.tile([300., 420.], 9)[:17], np.linspace(100, 900, 17)], 1)

        def look(rgb, box):
            close = box[3] - box[1] < 950
            sure = np.full(133, .9)
            sure[9] = .1 if close else .5  # a hand, only seen from further away
            sure[10] = .2  # the other one is never clear, but always in the same place
            sure[15] = 0  # a foot that is not there
            pts = np.zeros((133, 2))
            pts[:17] = body
            if rgb is not im:  # the mirrored look
                pts[:17] = body[pose.SWAP] * (-1, 1) + (rgb.shape[1] - 1, 0)
                sure[:17] = sure[:17][pose.SWAP]
            return pts, sure
        im = np.full((1000, 800, 3), 255, np.uint8)
        im[100:900, 300:420] = 0
        with mock.patch.object(pose, "_look", look):
            pts, sure = pose._find(im, every=True)
            self.assertTrue(sure[9] > .3 and sure[10] > .3 and sure[15] < .3)
            self.assertTrue(np.allclose(pts[[9, 10]], body[[9, 10]], atol=1.5))
        p = {"w": 1000, "h": 1000, "strength": .8, "points": [[.5, .3 + n / 60] for n in range(18)]}
        tight, k, ox, oy = pose.fit(p)
        loose, K, OX, OY = pose.fit(p, (200, 100, 800, 900))
        self.assertLess(K, k)
        for x, y in ((200, 100), (800, 900)):
            self.assertTrue(0 <= x * K + OX <= loose["w"] and 0 <= y * K + OY <= loose["h"])

    def test_all_of_the_picture_is_on_the_page(self):
        up = [[.5 + (n % 3 - 1) * .1, .1 + n * .045] for n in range(18)]
        flat = [[y, x] for x, y in up]
        for iw, ih in ((1000, 1500), (1600, 900), (700, 2000), (1000, 1000)):
            for points, tags, shape in ((up, ["standing"], (960, 1280)), (flat, ["lying", "on back"], (1280, 960)), (up, ["lying"], (1280, 960)), (flat, ["sitting"], (960, 1280)), (up, [], None), (up, ["all fours"], None), (flat, ["looking at viewer"], None if iw < ih else (1280, 960))):
                got = pose.whole({"pose": {"w": iw, "h": ih, "strength": .5, "points": points}, "place": [0, 0, 1, 1]}, tags)
                p, (x, y, w, h) = got["pose"], got["place"]
                if shape:
                    self.assertEqual((p["w"], p["h"]), shape)
                if iw == ih or (iw > ih) == (p["w"] > p["h"]):  # on a page of the other shape somebody can be too small
                    self.assertTrue(x >= 0 and y >= 0 and x + w <= 1.001 and y + h <= 1.001, got["place"])
                self.assertTrue(all(0 < q[0] < 1 and 0 < q[1] < 1 for q in p["points"]))
                self.assertAlmostEqual(w * p["w"] / (h * p["h"]), iw / ih, delta=.02)
                for a, b in zip(points, p["points"]):  # still on the same spot of the picture
                    self.assertAlmostEqual((b[0] - x) / w, a[0], delta=.002)
                    self.assertAlmostEqual((b[1] - y) / h, a[1], delta=.002)
        small = pose.whole({"pose": {"w": 1600, "h": 900, "strength": .5, "points": [[.5 + a * .1, .5 + b * .2] for a, b in up]}, "place": [0, 0, 1, 1]}, ["standing"])
        ys = [q[1] for q in small["pose"]["points"]]
        self.assertGreater(max(ys) - min(ys), .5)  # somebody tiny is drawn large enough
        self.assertTrue(all(0 < q[0] < 1 and 0 < q[1] < 1 for q in small["pose"]["points"]))

    def test_the_tags_of_a_pose(self):
        text = "adult woman, red hair, smile, standing, (arms up:1.2), looking at viewer, holding book, blue dress"
        got = pick.words(pick.with_pose(text, ["sitting", "crossed legs"]))
        self.assertEqual(got, ["adult woman", "red hair", "smile", "looking at viewer", "holding book", "blue dress", "sitting", "crossed legs"])
        self.assertNotIn("looking at viewer", pick.with_pose(text, ["sitting", "from side"]))
        self.assertEqual(pick.with_pose(text, []), text)
        # where the two differ the pose counts, also over what the person chose
        self.assertEqual(pick.with_pose("red hair, standing, arms up, dancing", ["sitting"], posed=True), "red hair, arms up, sitting")
        self.assertEqual(pick.with_pose("red hair, holding sword, sleeping", ["standing", "hand on own hip"]), "red hair, holding sword, standing, hand on own hip")
        self.assertEqual(pick.with_pose("red hair, holding sword", ["standing", "crossed arms"]), "red hair, standing, crossed arms")
        self.assertEqual(pick.with_pose("red hair, running", ["running"]), "red hair, running")
        full = wall.behind("red hair, sitting", "1girl, solo, (standing, thick outlines:1.2), looking back, {prompt}, masterpiece", "", "")[0]
        self.assertNotIn("standing", full)
        self.assertTrue(all(x in full for x in ("sitting", "thick outlines:1.2", "looking back", "masterpiece")), full)
        self.assertIn("(arms up:1.2)", pick.with_pose(text, ["sitting"], posed=True))
        self.assertEqual([x for x in read.POSE if not pick.allowed("pose", x)], [])
        with mock.patch.object(read, "here", lambda: True):
            with mock.patch.object(read, "scores", lambda im: {"standing": .9, "standing on one leg": .8, "blue dress": .9, "smile": .9, "arms up": .5}):
                self.assertEqual(read.pose_tags("picture"), ["standing on one leg", "arms up"])
            with mock.patch.object(read, "scores", lambda im: {"child": .5, "standing": .9}):
                self.assertRaises(store.Problem, read.pose_tags, "picture")
        self.assertEqual(read.pose_tags(None, text), ["standing", "arms up", "looking at viewer"])

    def test_many_kinds_of_pose_tags_are_read(self):
        seen = {"arm around waist": .9, "bent over": .8, "holding sword": .7, "holding": .9, "reading": .7, "sitting on chair": .6, "head on hand": .6, "smile": .9, "red dress": .9, "blue eyes": .9, "sword": .9, "feet": .8, "morning": .5, "glowing eyes": .5, "hand on another's head": .6, "arm at side": .4}
        with mock.patch.object(read, "here", lambda: True), mock.patch.object(read, "scores", lambda im: seen):
            self.assertEqual(set(read.pose_tags("picture")), {"arm around waist", "bent over", "sitting", "head on hand", "arm at side"})
        self.assertTrue(read.of_pose("zz curl", {"zz curl"}))
        for x in ("holding weapon", "handgun", "selfie", "trembling", "sparkling eyes", "reading", "hand on hilt", "looking at phone"):
            self.assertFalse(read.of_pose(x), x)
        self.assertEqual(pose.words(["sitting", "holding sword"]), ["sitting", "holding sword"])  # what a person adds stays
        self.assertFalse(read.of_pose("red dress"))
        self.assertNotIn("underwear", pick.with_pose("adult woman, standing", ["holding underwear", "sitting"], rating="nsfw"))
        self.assertIn("underwear", pick.with_pose("adult woman, standing", ["holding underwear", "sitting"], rating="nsfw+"))

    def test_prompts_are_only_shown_where_the_app_is_made(self):
        import main
        with mock.patch.object(published, "here", lambda: False):
            self.assertRaises(store.Problem, asyncio.run, main.asked(mock.Mock(query={"f": "x"})))

    def test_the_skin_tone_fits_the_home(self):
        every = [*bio.WORLD, *names.CITIES, *(c for x in bio.CITIES.values() for c in x)]
        self.assertEqual([c for c in every if names.land(c) not in names.SHADE], [])
        self.assertEqual([x for s in names.SETS for x in s.lands if x.lower() not in names.SHADE], [])
        for home in every:  # every country has more than one, and what is drawn now and then need not be what stays
            self.assertGreaterEqual(sum(v > 0 for v in names.SHADE[names.land(home)].values()), 2)
            self.assertTrue(any(names.common(x, home) for x in names.SKINS))
        self.assertLessEqual({names.tone("Lagos, Nigeria") for _ in range(60)}, {"dark skin", "very dark skin"})
        self.assertLessEqual({bio.tone("Amara Okafor", "western") for _ in range(60)}, {"dark skin", "very dark skin"})  # the name says where
        self.assertLessEqual({bio.tone("Astrid Lindqvist", "", now="dark skin") for _ in range(60)}, {"pale skin", "fair skin", "tan"})
        self.assertEqual(bio.tone("Astrid Lindqvist", "", "Lagos, Nigeria", "dark skin"), "dark skin")  # the home that was filled in counts more
        self.assertEqual(bio.tone("Astrid Lindqvist", "", now="blue skin"), "blue skin")
        for _ in range(40):  # nobody knows this name: the home goes with the skin tone, and a tone the person chose with a name stays possible
            self.assertTrue(names.common("dark skin", bio.invent("dark skin", "beach", False, name="Zed Qwerty")["home"]))
        self.assertEqual(names.land(bio.invent("dark skin", "", False, name="Astrid Lindqvist")["home"]), "sweden")
        self.assertEqual(pick.in_tone("adult woman, red hair, fair skin, freckles", "tan"), "adult woman, red hair, tan, freckles")
        self.assertEqual(pick.in_tone("adult woman, blue skin", "tan"), "adult woman, blue skin")
        for _ in range(20):
            self.assertFalse(pick.skin(", ".join(pick.together("same", False))))

    def test_where_somebody_new_is_from(self):
        for home in {x for g in (bio.WORLD, *bio.CITIES.values()) for x in g}:
            self.assertIn(names.land(home), names.NEW)
        for i in range(200):
            theme, man = random.choice([*bio.CITIES, ""]), i % 2 > 0
            name = names.new(set(), man, "", bio.cities(theme) if i % 3 else ())
            self.assertIn(names.land(bio.invent("", random.choice([*bio.CITIES, ""]), man, name=name)["home"]), names.NEW, name)
        self.assertEqual(names.land(bio.invent("", "western", False, name="Amara Okafor")["home"]), "nigeria")  # somebody who is there already stays who they are

    def test_default_poses_of_an_older_version_are_not_used(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(published, "DEFAULTS", d), mock.patch.object(published, "here", lambda: False):
            os.makedirs(os.path.join(d, "poses"))
            for x in ("New 1", "Old 1"):
                store.write_json(os.path.join(d, "poses", x + ".json"), {"w": 832, "h": 1216, "points": [[.5, .1 + n * .04] for n in range(18)], "off": []})
            self.assertEqual(len(pose.defaults()), 2)
            store.write_json(os.path.join(d, "poses.json"), ["New 1"])
            self.assertEqual([x["name"] for x in pose.defaults()], ["New 1"])
        with mock.patch.object(published, "here", lambda: False):
            folder = os.path.join(published.DEFAULTS, "poses")
            self.assertEqual({x["name"] + ".json" for x in pose.defaults()}, set(os.listdir(folder)))

    def test_every_picture_has_an_expression(self):
        for theme in store.themes():
            for rating in ("sfw", "nsfw"):
                for man in (False, True):
                    self.assertTrue(rules.Draw(theme, rating, f"{theme}{man}", man).make()["faces"], (theme, rating, man))
        self.assertGreater(len(pick.words(pick.with_face("adult woman, red hair, standing, looking to the side", "pirate", "sfw", False))), 4)
        for x in ("smile", "(kind smile:1.2)", "angry"):
            self.assertEqual(pick.with_face(f"adult woman, {x}", "pirate", "sfw", False), f"adult woman, {x}")
        self.assertEqual(pick.with_face("adult woman", "pirate", "sfw", False, "1girl, light smile"), "adult woman")

    def test_names_fit_the_home(self):
        lands, last = [x for s in names.SETS for x in s.lands], [x.lower() for s in names.SETS for x in s.last]
        self.assertEqual((len(lands), len(last)), (len(set(lands)), len(set(last))))  # a last name tells one place
        every = [*bio.WORLD, *names.CITIES, *(c for x in bio.CITIES.values() for c in x)]
        self.assertEqual([c for c in every if not names.from_(c)], [])
        for s in names.SETS:
            self.assertTrue(any(names.land(c) in [x.lower() for x in s.lands] for c in every), s.lands)
            self.assertFalse([x for x in (*s.women, *s.men, *s.last) if not re.fullmatch("[A-Za-z]+", x)])
        for theme in (*bio.CITIES, "contemporary"):
            for man in (False, True):
                name = store.random_name(man=man, theme=theme)
                home = bio.invent("", theme, man, name=name)["home"]
                self.assertIn(home, bio.cities(theme))
                self.assertIs(names.of(name), names.from_(home))
        self.assertIn(store.random_name(home="Kyoto, Japan").split()[1], names.from_("x, Japan").last)
        self.assertEqual(names.land(bio.invent("", "western", False, name="Vera Lindqvist")["home"]), "sweden")
        self.assertIn(bio.invent("", "western", False, name="Zed Qwerty")["home"], bio.CITIES["western"])
        self.assertEqual(bio.fill({"home": "The moon"}, "", "western", False, name="Vera Lindqvist")["home"], "The moon")  # what the person wrote stays

    def test_a_deck_of_cards(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)] + [(f"Dot {c}", "western", False) for c in "abcdefgh"])
            p = prints.deal("deck", {"rating": "sfw", "themes": ["beach", "", "", ""]})
            self.assertEqual([i for i, s in enumerate(p["slots"]) if s], [10, 11, 12, 23, 24, 25, 36, 37, 38, 49, 50, 51, 52, 53])
            kings, queens = [p["slots"][i] for i in (12, 25, 38, 51)], [p["slots"][i] for i in (11, 24, 37, 50)]
            self.assertIn("Cy_Marsh", str(kings[0]["f"]))  # the only man from the beach
            self.assertTrue(all("Bea_Holt" in p["slots"][i]["f"] or "Cy_Marsh" in p["slots"][i]["f"] for i in (10, 11)))
            new = [k["born"] for k in kings if k.get("born")]
            self.assertTrue(len(new) == 3 and all(b["man"] for b in new) and len({b["name"] for b in new}) == 3)
            self.assertFalse(any("Cy_Marsh" in str(q["f"]) for q in queens))
            self.assertEqual(prints.title(p, 11), "Queen of Spades")
            for themes in (["beach"] * 4, ["beach", "western", "beach", "western"]):  # a theme that was chosen counts for every card, also when the same people come back
                full = prints.deal("deck", {"rating": "sfw", "costume": False, "every": True, "themes": themes})
                of = [s["f"].split("/")[0] for s in full["slots"]]
                self.assertEqual(of[:52], [t for t in themes for _ in range(13)])
                self.assertTrue(themes[0] != themes[1] or of[52:] == ["beach"] * 2)
                self.assertEqual(prints.change("deck", {"i": 3})["slots"][3]["f"].split("/")[0], "beach")
            self.assertRaises(store.Problem, prints.deal, "deck", {"rating": "sfw", "every": True, "themes": ["western"] * 4, "names": ["Bea Holt"]})
            plain = prints.deal("deck", {"rating": "sfw", "costume": False, "every": True})
            self.assertTrue(all(s["f"] and not s.get("costume") for s in plain["slots"]))
            self.assertEqual(len({s["f"] for s in plain["slots"][:11]} | {s["f"] for s in plain["slots"][11:22]}), 11)
            for i in (-1, 0, 9, 12, 53):
                self.assertEqual(prints.draw(plain, i).size, (prints.CW, prints.CH))

    def test_a_costume_can_have_a_background(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch.object(prints.mix, "shared", lambda *a: ("{prompt}", "")):
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False)])
            prints.deal("deck", {"rating": "sfw"})
            self.assertNotIn("scene", prints.costume("deck", 11))
            prints.behind("deck", " auto ")
            a = prints.costume("deck", 11)
            self.assertEqual((a["scene"], a["create"], a["shape"], a["rating"]), ("auto", True, "portrait", "sfw"))
            self.assertIn("cleavage", a["negative_own"])
            with mock.patch.object(prints.mix, "shared", lambda *a: ("1girl, revealing clothes, sensitive, {prompt}, best quality", "")):
                queen = prints.costume("deck", 11)
                self.assertEqual(queen["common"], "1girl, {prompt}, best quality")  # nothing revealing on a PG card
                self.assertIn("fully covered chest", queen["prompt"])
            prints.behind("deck", "")
            self.assertNotIn("scene", prints.costume("deck", 11))
            self.assertEqual(prints.show(prints.deal("deck", {"rating": "sfw", "scene": "throne room, candles"}))["scene"], "throne room, candles")
            self.assertEqual(prints.costume("deck", 12)["scene"], "throne room, candles")

    def test_a_random_rating_for_every_card(self):
        """The ratings take turns, everybody still comes before anybody comes back, and a costume has the rating of its card."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            folks = [(f"Dot {c}", "western", c in "ab") for c in "abcdefghijkl"]
            self._prints(d, folks)
            every = [{**x, "f": x["f"].replace("/sfw/", f"/{g}/"), "rating": g} for x in prints.store.library() for g in ("sfw", "nsfw", "nsfw+")]
            with mock.patch.object(prints.store, "library", lambda: [dict(x) for x in every]), mock.patch.object(prints.store, "sticker_path", lambda f: os.path.join(d, "lib", f.split("/")[-1])):
                ask = {"rating": "random", "ratings": ["sfw", "nsfw", "nsfw+"]}
                for _ in range(5):
                    t = prints.deal("trade", {**ask, "count": 24})
                    of = [s["f"].split("/")[2] for s in t["slots"]]
                    self.assertEqual({of.count(g) for g in ask["ratings"]}, {8})
                    self.assertGreater(len(set(of[:8])), 1)
                    self.assertEqual(len({s["f"].split("/")[1] for s in t["slots"][:12]}), 12)
                two = prints.deal("trade", {**ask, "ratings": ["sfw", "nsfw"], "count": 12})
                self.assertEqual({s["f"].split("/")[2] for s in two["slots"]}, {"sfw", "nsfw"})
                self.assertNotIn("/nsfw+/", prints.change("trade", {"i": 3})["slots"][3]["f"])
                self.assertTrue(prints._new_folder(two).endswith("Mixed ratings"))
                self.assertFalse(prints._new_folder(prints.deal("trade", {**ask, "ratings": ["sfw"], "count": 2})).endswith("ratings"))
                p = prints.deal("deck", ask)
                self.assertTrue([s for s in p["slots"] if s.get("born")])
                with mock.patch.object(prints.mix, "shared", lambda *a: ("{prompt}", "")):
                    for i, s in enumerate(p["slots"]):
                        if s:
                            a, g = prints.costume("deck", i), s["born"]["rating"] if s.get("born") else s["f"].split("/")[2]
                            self.assertEqual((a["rating"], f", {g}, " in a["label"], "negative_own" in a), (g, True, g == "sfw"))
                self.assertRaises(store.Problem, prints.deal, "deck", {"rating": "random", "ratings": []})

    def test_a_figure_fills_its_card(self):
        def look(size, face, w, h, near=.5, thin=0):
            im = Image.new("RGBA", size)
            ImageDraw.Draw(im).rectangle((thin, 0, size[0], size[1]), fill="red")
            ImageDraw.Draw(im).rectangle((0, size[1] // 2, thin, size[1] // 2 + 6), fill="red")  # a sword
            k, left, top = prints.filled(im, face, w, h, near)
            x, y, s = face
            self.assertTrue(0 <= left + (x - s / 2) * k and left + (x + s / 2) * k <= w and top + (y - s / 2) * k >= 0, "the head is cut off")
            return k, left, top, left + size[0] * k, top + size[1] * k
        for size, face in (((400, 1400), (200, 110, 200)), ((900, 1000), (450, 130, 230)), ((420, 1500), (210, 420, 190))):
            _, _, top, _, end = look(size, face, 684, 979)
            self.assertGreaterEqual(end, 979)
            self.assertLess(top, 60)
        k, left, _, right, _ = look((400, 1400), (200, 110, 200), 684, 979)
        self.assertGreater(right - left, 684 * .94)
        self.assertGreater(look((900, 1400), (650, 110, 200), 684, 979, thin=500)[0], 1.4)  # the sword does not make the body small
        look((1500, 500), (200, 200, 260), 684, 979)  # somebody lying down

    def test_a_costume_goes_onto_its_card(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False)])
            p = prints.deal("deck", {"rating": "sfw"})
            with mock.patch.object(prints.mix, "shared", lambda *a: ("{prompt}", "")):
                asked = [prints.costume("deck", i) for i in (10, 11, 12, 53)]
            for a, word in zip(asked, ("squire", "queen", "king", "jester")):
                self.assertIn(word, a["prompt"])
                self.assertFalse(store.YOUNG.search(a["prompt"]))
            self.assertTrue(asked[2]["man"] and asked[2]["look"])  # a new man: he needs a look
            self.assertIn("cleavage", asked[1]["negative_own"])
            pic, job = os.path.join(d, "lib", "0.png"), {"id": "abc", "library": store.current()["id"], "print": asked[1]["print"]}
            self.assertTrue(prints.arrived(job, pic))
            self.assertEqual(prints._where(prints.get("deck"), 11), "made:abc")
            other = next(x["f"] for x in prints.store.library() if x["f"] != p["slots"][11].get("f"))
            prints.change("deck", {"i": 11, "f": other, "costume": True})
            self.assertFalse(prints.arrived(job, pic))  # somebody else is on the card by now
            self.assertEqual(os.listdir(os.path.join(d, "art")), [])

    def test_trading_cards_and_calendar(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "halloween", True)])
            t = prints.deal("trade", {"rating": "sfw", "count": 5, "name": "First"})
            self.assertEqual(len({s["f"] for s in t["slots"][:3]}), 3)
            self.assertEqual(prints.stats("Ann Reed", "", "Common"), prints.stats("ann reed", "", "Common"))
            self.assertGreater(sum(prints.stats("Ann Reed", "", "Legendary").values()), sum(prints.stats("Ann Reed", "", "Common").values()))
            self.assertEqual(prints.change("trade", {"i": 1, "rare": "Epic"})["slots"][1]["rare"], "Epic")
            y = prints.deal("year", {"rating": "sfw", "year": "2028"})
            self.assertIn("halloween", y["slots"][9]["f"])
            self.assertIn("beach", y["slots"][6]["f"])
            for wide in (False, True):
                w, h = prints.month({**y, "wide": wide}, 1).size
                self.assertEqual(w > h, wide)
            got = prints.save("trade")
            self.assertEqual((got["cards"], got["pages"], len(os.listdir(os.path.join(got["folder"], "Pictures")))), (5, 1, 6))
            self.assertTrue(os.path.isfile(os.path.join(got["folder"], "Backs to print.pdf")))
            self.assertRaises(store.Problem, prints.folder, d)
            self.assertRaises(store.Problem, prints.cricut, "year")
            cut = prints.cricut("trade")
            self.assertEqual((cut["cards"], cut["pages"], cut["paper"]), (5, 1, "A4"))
            self.assertTrue(cut["folder"].endswith("First for Cricut"))
            with Image.open(os.path.join(cut["folder"], cut["files"][0]["file"])) as im:
                self.assertIn(f"SET WIDTH {im.width / 300 * 2.54:.2f}cm", cut["files"][0]["file"])
                parts, sizes = ndi.label(np.asarray(im.getchannel("A")) > 128)[0], (prints.CH, prints.CW)
                self.assertEqual([(s[1].stop - s[1].start, s[0].stop - s[0].start) for s in ndi.find_objects(parts)], [sizes] * 5)  # every card by itself, at its own size
            place = cut["places"][0]
            self.assertEqual((place["name"], place["cols"], place["rows"], place["lined"]), ("Page 1", 2, 3, ""))
            self.assertAlmostEqual(cut["files"][0]["x"] * 2 + place["w"], 21, delta=.05)
            self.assertEqual((len(cut["backs"]), cut["backs"][0]["w"], cut["backs"][0]["h"]), (1, cut["files"][0]["w"], cut["files"][0]["h"]))
            with Image.open(os.path.join(cut["folder"], cut["files"][0]["file"])) as im, Image.open(os.path.join(cut["folder"], prints.AS_PICTURE, cut["backs"][0]["file"])) as other:
                self.assertTrue(cut["backs"][0]["file"].startswith("Backs for page 1 - SET WIDTH"))
                self.assertEqual((other.size, other.mode, other.info["dpi"]), (im.size, im.mode, im.info["dpi"]))
                self.assertEqual(other.getchannel("A").tobytes(), im.getchannel("A").transpose(Image.FLIP_LEFT_RIGHT).tobytes())  # five cards: turned over, a back is behind every one
            made, send = os.path.join(cut["folder"], "Backs for page 1.pdf"), {"folder": cut["folder"], "place": place}
            os.remove(made)
            at = prints.line_up("trade", send)
            self.assertEqual((at["sheet"], at["lined"], at["cards"], os.path.isfile(made)), (1, "", 2, True))
            self.assertTrue(at["front"] in os.listdir(os.path.join(cut["folder"], prints.LINE_UP)))
            at = prints.line_up("trade", {**send, "sheet": 1, "read": [[1, -.5], [1, -.5]]})
            self.assertEqual((at["sheet"], at["lined"], store.settings()["backs_at"]["A4 side 5"]["fix"]), (2, "yes", [1, 0, 1, -.5]))
            for bad in ({"sheet": 1, "read": [[1, 0], [1, 0]]}, {"sheet": 2, "read": [[1, 0]]}, {"sheet": 2, "read": [[9, 0], [0, 0]]}, {"sheet": 2, "read": [[5, 5], [-5, -5]]}):  # read twice, or wrong
                self.assertRaises(store.Problem, prints.line_up, "trade", {**send, **bad})
            self.assertEqual(prints.made("trade", "cricut")["got"]["places"][0]["lined"], "yes")
            prints.change("trade", {"lie": "up", "per": 4})
            self.assertEqual(prints.cricut("trade")["places"][0]["lined"], "near")  # the same printer, other places
            prints.change("trade", {"lie": "side", "per": 0})
            at = prints.line_up("trade", {**send, "again": True})
            self.assertEqual((at["sheet"], at["lined"], store.settings()["backs_at"]), (1, "", {}))
            self.assertRaises(store.Problem, prints.line_up, "trade", {**send, "folder": d})
            for bad in ({"count": "0"}, {"rating": "nsfw"}, {"names": ["Nobody"]}):
                self.assertRaises(store.Problem, prints.deal, "trade", {"rating": "sfw", **bad})

    def test_every_page_of_an_export_has_the_same_size(self):
        """Design Space makes a smaller picture larger. And the app knows what was exported already."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            prints.deal("deck", {"rating": "sfw"})
            self.assertEqual(prints.made("deck", "cricut"), {})
            got = prints.cricut("deck")
            self.assertEqual((got["cards"], got["spare"], got["pages"], len(got["backs"]), len(got["places"])), (54, 0, 9, 1, 1))
            sizes, full = set(), set()
            for x in got["files"] + got["backs"]:
                with Image.open(os.path.join(got["folder"], prints.AS_PICTURE if x in got["backs"] else "", x["file"])) as im:
                    sizes.add(im.size)
                    full.add(ndi.label(np.asarray(im.getchannel("A")) > 128)[1])
            self.assertEqual((len(sizes), full), (1, {6}))
            was = prints.made("deck", "cricut")
            self.assertEqual((was["same"], was["changed"], was["got"]["folder"], len(was["got"]["files"])), (True, False, got["folder"], 9))
            self.assertNotIn("made", prints.show(prints.get("deck")))
            prints.change("deck", {"back": "#26315c"})
            self.assertTrue(prints.made("deck", "cricut")["changed"])
            prints.deal("deck", {"rating": "sfw"})  # another deck with the same name
            other = prints.made("deck", "cricut")
            self.assertEqual((other["same"], other["got"], other["folder"]), (False, None, got["folder"]))
            saved = prints.save("deck")
            pages = os.path.join(saved["folder"], "Pages as pictures")
            self.assertEqual(sorted(os.listdir(pages)), ["Backs.png", *(f"Page {n:02}.png" for n in range(1, 7))])
            for n in os.listdir(pages):
                with Image.open(os.path.join(pages, n)) as im:
                    self.assertEqual((im.size, ndi.label(np.asarray(im.getchannel("A")) > 128)[1]), (prints.PAPER["A4"], 9))
            shutil.rmtree(got["folder"])
            self.assertEqual(prints.made("deck", "cricut"), {})
            t = prints.deal("trade", {"rating": "sfw", "count": 9})
            self.assertEqual((prints.cricut("trade")["spare"], len(t["slots"])), (3, 9))

    def test_so_many_cards_on_a_page(self):
        """The person says how many. A card is always 63 x 88 mm at 300 dpi, on every page."""
        cards = lambda im: [tuple(sorted((s[1].stop - s[1].start, s[0].stop - s[0].start))) for s in ndi.find_objects(ndi.label(np.asarray(im.getchannel("A")) > 128)[0])]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            for bad in (10, -1, "x"):
                self.assertRaises(store.Problem, prints.deal, "trade", {"rating": "sfw", "count": 5, "per": bad})
            prints.deal("trade", {"rating": "sfw", "count": 7})
            for per in (1, 2, 3, 5, 6):
                self.assertEqual(prints.show(prints.change("trade", {"per": per}))["per"], per)
                got, sizes = prints.cricut("trade"), set()
                self.assertEqual(got["pages"], -(-7 // per))
                for x in got["files"] + got["backs"]:
                    with Image.open(os.path.join(got["folder"], prints.AS_PICTURE if x in got["backs"] else "", x["file"])) as im:
                        self.assertEqual((cards(im), round(im.info["dpi"][0])), ([(prints.CW, prints.CH)] * per, 300))
                        sizes.add(im.size)
                self.assertEqual(len(sizes), 1)
            prints.change("trade", {"per": 4})
            got = prints.save("trade")
            self.assertEqual(got["pages"], 2)
            for n, many in (("Page 01", 4), ("Page 02", 3), ("Backs", 4)):
                with Image.open(os.path.join(got["folder"], "Pages as pictures", n + ".png")) as im:
                    self.assertEqual((im.size, cards(im)), (prints.PAPER["A4"], [(prints.CW, prints.CH)] * many))
            prints.change("trade", {"per": 8, "paper": "Letter"})
            self.assertRaises(store.Problem, prints.cricut, "trade")  # more than fit
            for per in range(1, 10):
                c, r = prints._grid(per)
                self.assertTrue(per <= c * r <= 9 and c <= 3 and r <= 3)
                self.assertEqual(prints._page([Image.new("RGB", (prints.CW, prints.CH), "red")] * per, "Letter", per).size, prints.PAPER["Letter"])

    def test_cards_for_cricut_fit_inside_the_marks(self):
        blank = [Image.new("RGB", (prints.CW, prints.CH), "red")] * 8
        for paper, most in (("A4", (18.29, 26.97)), ("Letter", (18.90, 25.25))):
            for lie, many in prints.CUT[paper].items():
                im = prints.cut_page(blank[:many], lie)
                self.assertLessEqual(im.width / 300 * 2.54, most[0])
                self.assertLessEqual(im.height / 300 * 2.54, most[1])
                plan = {"paper": paper, "back": "#8c1d2f", "edge": "frame"}
                for n in range(1, many + 1):
                    x, y = prints._corner(lie, n, paper)
                    x, y = x - (prints.PAPER[paper][0] - prints.AREA[paper][0]) // 2, y - (prints.PAPER[paper][1] - prints.AREA[paper][1]) // 2
                    self.assertTrue(prints._inside([(a + x, b + y, up) for a, b, up in prints._spots(lie, n)], paper))  # not in a corner either
                    front = Image.new("L", prints.PAPER[paper])
                    cards = prints.cut_page(blank[:n], lie).getchannel("A")
                    front.paste(cards, (150, 210))
                    self.assertEqual(prints.test_page(n, lie).getchannel("A").tobytes(), cards.tobytes())  # the test page has them in the same places
                    self.assertEqual(prints.cut_page(blank[:n], lie, True).getchannel("A").tobytes(), cards.transpose(Image.FLIP_LEFT_RIGHT).tobytes())
                    there = np.asarray(front.transpose(Image.FLIP_LEFT_RIGHT)) > 128  # the sheet, turned over like a page in a book
                    page = prints.back_page(plan, n, 150, 210, lie)
                    places = ndi.find_objects(ndi.label(there)[0])
                    self.assertEqual(len(places), n)
                    for s in places:
                        w, h = s[1].stop - s[1].start, s[0].stop - s[0].start
                        self.assertEqual({w, h}, {prints.CW, prints.CH})
                        self.assertTrue(np.array_equal(np.asarray(page)[s], np.asarray(prints._turn(prints.back(plan), h > w))))  # a whole back, exactly behind every card

    def test_all_cards_in_one_pdf(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            prints.deal("trade", {"rating": "sfw", "count": 7})
            saved = []
            with mock.patch.object(prints, "_pdf", lambda pages, path: (saved.append((pages, os.path.basename(path))), open(path, "wb").close())):
                got = prints.pdf("trade", {"sheet": "cricut", "backs": "each"})
                self.assertEqual((got["cards"], got["pages"], len(saved), len(saved[0][0])), (7, 2, 1, 4))
                self.assertEqual({p.size for p in saved[0][0]}, {prints.PAPER["A4"]})
                self.assertIs(saved[0][0][1], saved[0][0][3])  # the backs are the same behind every page
                front, other = (np.asarray(p.convert("L"), int) for p in saved[0][0][:2])
                for l, t, r, b in prints._behind("A4", 6, *prints._corner("side", 6, "A4"), "side"):  # every back is where its card is on the other side
                    W = front.shape[1]
                    self.assertGreater(front[t + 60:b - 60, W - r + 60:W - l - 60].std(), 5)
                    self.assertGreater(other[t + 60:b - 60, l + 60:r - 60].std(), 5)
                more = prints.pdf("trade", {"sheet": "one", "backs": "apart"})
                self.assertNotEqual(got["file"], more["file"])  # an earlier one stays
                self.assertEqual([(len(p), p[0].size) for p, _ in saved[1:]], [(7, (prints.CW, prints.CH)), (1, (prints.CW, prints.CH))])
                self.assertEqual(store.settings()["cards_pdf_as"], {"sheet": "one", "backs": "apart"})
                self.assertEqual((prints.pdf("trade", {"sheet": "close", "backs": "none"})["pages"], len(saved[-1][0])), (1, 1))
            self.assertEqual(os.path.normcase(prints.paper(got["file"])), os.path.normcase(os.path.join(os.path.realpath(prints.TO), os.path.basename(got["file"]))))
            for bad in (None, os.path.join(d, "no.pdf"), prints.TO):
                self.assertRaises(store.Problem, prints.paper, bad)
            real = prints.pdf("trade", {"sheet": "cricut", "backs": "each"})["file"]
            data = open(real, "rb").read()
            self.assertTrue(data.startswith(b"%PDF") and data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") + data.count(b"/Type /Page/") in (0, 4))
            prints.deal("year", {"rating": "sfw", "year": "2028"})
            self.assertRaises(store.Problem, prints.pdf, "year", {})

    def test_a_pdf_for_the_jig(self):
        """Every card and every back is exactly where the jig cuts, whatever is chosen for the other pages"""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            plan = prints.deal("trade", {"rating": "sfw", "count": 7, "per": 2, "lie": "up"})
            self.assertEqual(prints._edge(plan), "sheet")
            before = prints._looks(plan, "save")
            prints.change("trade", {"edge": "frame"})
            plan = prints.get("trade")
            self.assertEqual(plan["edge"], "frame")  # it is kept, and an earlier export is not the same any more
            self.assertNotEqual(prints._looks(plan, "save"), before)
            saved = []
            with mock.patch.object(prints, "_pdf", lambda pages, path: saved.append(pages)), mock.patch.object(prints, "draw", lambda p, i: Image.new("RGB", (prints.CW, prints.CH), (200, 0, i * 20))):
                self.assertEqual((prints.pdf("trade", {"backs": "each"})["pages"], len(saved[0])), (2, 4))
                front, other, W = np.asarray(saved[0][0]), np.asarray(saved[0][1]), prints.PAPER["A4"][0]
                one, cm = np.asarray(prints._turn(prints.back(plan), False)), lambda v: v / 300 * 2.54
                for i, (x, y, _) in enumerate(prints.JIG):
                    self.assertTrue((front[y - prints.OVER:y + prints.CW + prints.OVER, x - prints.OVER:x + prints.CH + prints.OVER] == (200, 0, i * 20)).all())  # and 1 mm more
                    left = W - x - prints.CH  # turned over like a page in a book
                    self.assertTrue(np.array_equal(other[y:y + prints.CW, left:left + prints.CH], one))
                for got, want in zip(sorted({cm(x) for x, _, _ in prints.JIG}) + sorted({cm(y) for _, y, _ in prints.JIG}), (1.458, 10.607, 5.095, 11.732, 18.305)):  # as measured
                    self.assertAlmostEqual(got, want, delta=.01)
                self.assertEqual((np.asarray(saved[0][2])[900, 1700] == 255).all(), True)  # the seventh card is alone on the last page
            prints.change("trade", {"paper": "Letter"})
            self.assertRaisesRegex(store.Problem, "A4", prints.pdf, "trade", {"sheet": "jig"})

    def test_the_backs_are_one_pattern(self):
        """It covers the whole area of the cards and 5 mm more, and every card gets the same piece of it, whichever way it is held"""
        plan, size = {"paper": "A4", "back": "#8c1d2f"}, prints.PAPER["A4"]
        self.assertEqual(prints._edge(plan), "sheet")
        boxes = prints._behind("A4", 6, *prints.JIG[0][:2], prints.JIG)
        page = np.asarray(prints.back_page(plan, 6, *prints.JIG[0][:2], prints.JIG), int)
        l, t, r, b = min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)
        red = page[..., 0] - page[..., 1] > 30
        self.assertGreater(red[t - 60:b + 60, l - 60:r + 60].mean(), .8)  # no gaps between the cards
        self.assertEqual((page[:t - 60].min(), page[b + 60:].min(), page[:, :l - 60].min(), page[:, r + 60:].min()), (255,) * 4)
        for a in (0, 1):  # a point of the net is in the middle of every card, within 0.25 mm
            at, step = prints._net([(x[a] + x[a + 2]) / 2 for x in boxes])
            for x in boxes:
                off = ((x[a] + x[a + 2]) / 2 - at) / step
                self.assertLess(abs(off - round(off)) * step, 3)
            self.assertAlmostEqual(step, 62, delta=4)
        for x, y, r, b in boxes:  # and there really is one
            x, y = (x + r) // 2, (y + b) // 2
            self.assertGreater(page[y - 2:y + 3, x - 2:x + 3, 1].mean(), 150)
        for how, per in (("own", 3), ("diamond", 6)):  # places without a rhythm
            where = [[100, 150, 1], [1100, 700, 0], [300, 1900, 0]] if how == "own" else how
            got = np.asarray(prints.back_page(plan, per, 180, 160, where), int)
            for x, y, r, b in prints._behind("A4", per, 180, 160, where):
                self.assertGreater((got[y:b, x:r, 0] - got[y:b, x:r, 1] > 30).mean(), .8)
        self.assertEqual(np.asarray(prints._close_backs(plan, "A4", 9)).shape[:2], size[::-1])

    def test_an_arrangement_of_ones_own_for_cricut(self):
        CW, CH, card_ = prints.CW, prints.CH, lambda im: [(s[1].start, s[0].start, s[1].stop - s[1].start) for s in ndi.find_objects(ndi.label(np.asarray(im.getchannel("A")) > 128)[0])]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            prints.deal("trade", {"rating": "sfw", "count": 7, "per": 2})
            got = prints.cricut("trade")
            with Image.open(os.path.join(got["folder"], got["files"][0]["file"])) as im:
                self.assertEqual(sorted(card_(im)), [(0, 0, CH), (0, 780, CH)])  # two stand above each other
            self.assertEqual(prints.change("trade", {"lie": "own"})["lie"], "side")  # nothing was arranged yet
            for bad in ([], "x", [[0, 0]], [[400, 200, 1], [600, 300, 1]], [[k % 2 * 1080, k // 2 * 780, 0] for k in range(8)]):
                self.assertRaises(store.Problem, prints._own, bad, "A4")
            self.assertEqual(prints._own([[0, 0, 1]], "A4"), [[708, 1073, 1]])  # it is in a corner: in the middle, then
            own = [[900, 1900, 1], [300, 300, 0], [500, 1100, 0]]
            self.assertEqual(prints.show(prints.change("trade", {"lie": "own", "own": own}))["own"], own)
            got = prints.cricut("trade")
            self.assertEqual((got["pages"], got["spare"], len(got["places"])), (3, 2, 1))
            W, H = prints.PAPER["A4"]
            left, top = (W - prints.AREA["A4"][0]) // 2, (H - prints.AREA["A4"][1]) // 2
            for x, turned in ((got["files"][0], False), (got["backs"][0], True)):
                with Image.open(os.path.join(got["folder"], prints.AS_PICTURE if turned else "", x["file"])) as im:
                    page = Image.new("RGBA", (W, H))
                    page.paste(im, (round(x["x"] / 2.54 * 300), round(x["y"] / 2.54 * 300)))
                want = [(W - left - a - (CW if up else CH) if turned else left + a, top + b, CW if up else CH) for a, b, up in own]
                for a, b in zip(sorted(card_(page)), sorted(want)):
                    self.assertLessEqual(max(abs(m - n) for m, n in zip(a, b)), 1)  # and the back is behind the card
            self.assertFalse(prints.made("trade", "cricut")["changed"])
            prints.change("trade", {"own": [[400, 400, 1]], "lie": "own"})
            self.assertTrue(prints.made("trade", "cricut")["changed"])
            self.assertEqual(prints.show(prints.deal("deck", {"rating": "sfw", "lie": "own"}))["own"], [[400, 400, 1]])  # it is there for the next set
            prints.change("trade", {"own": [[560, 50 + k * 780, 0] for k in range(4)], "lie": "own"})
            prints.change("trade", {"paper": "Letter"})
            self.assertRaisesRegex(store.Problem, "Arrange", prints.cricut, "trade")

    def test_the_backs_are_lined_up_with_the_cards(self):
        """A printer that moves, turns and stretches the second side: what is read on the test sheet puts it right"""
        import lineup
        paper = "A4"
        W, H = prints.PAPER[paper]
        for how, n in (("side", 6), ("side", 2), ("up", 4), ("diamond", 6), ("up", 1), ([[100, 420, 1], [900, 1900, 0]], 2)):
            boxes = prints._behind(paper, n, *prints._corner(how, n, paper), how)
            two, z = [boxes[i] for i in lineup.pair(boxes)], lambda x, y: complex(x - W / 2, y - H / 2) / lineup.DOTS
            a, b = (1, complex(1.3, -.9)) if n == 1 else (complex(1.004, .006), complex(1.3, -.9))  # what the printer does with the back
            printed = lambda fix, p: (lambda f, g: a * (f * p + g) + b)(*lineup._numbers(fix))
            fix = None
            for sheet in (1, 2, 3):
                read = []
                for l, t, r, b_ in two:  # the cut is where the card is. What is printed there?
                    f, g = lineup._numbers(fix)
                    there = lambda p: ((p - b) / a - g) / f - p
                    v = [there(z(l, (t + b_) / 2)).real, there(z((l + r) / 2, t)).imag]
                    grid = .5 if sheet == 1 else .2
                    read.append([round(x / grid) * grid for x in v])
                fix = lineup.learn(fix, two, read, (W, H))
            off = [abs(printed(fix, z(x, y)) - z(x, y)) for l, t, r, b_ in boxes for x in (l, r) for y in (t, b_)]
            self.assertLess(max(off), .35 if n > 2 or n == 1 else .6, (how, n))  # mm, in the farthest corner of any card
        # and the page is drawn that way: a dot goes where the numbers say
        im = Image.new("RGB", (W, H), "white")
        im.paste((0, 0, 0), (600, 700, 621, 721))
        fix = [1.004, .006, 1.3, -.9]
        got = np.argwhere(np.asarray(lineup.moved(im, fix).convert("L")) < 128).mean(0) + .5
        f, g = lineup._numbers(fix)
        want = (f * (complex(610.5, 710.5) - complex(W / 2, H / 2)) + g * lineup.DOTS) + complex(W / 2, H / 2)
        self.assertLess(abs(complex(got[1], got[0]) - want), .6)
        self.assertIs(lineup.moved(im, None), im)
        self.assertIsNone(lineup.learn(None, two if n > 1 else [(0, 0, 9, 9), (999, 999, 1500, 1500)], [[5, 5], [-5, -5]], (W, H)))
        self.assertGreater(np.asarray(lineup.sheet_back((W, H), boxes, 1, prints.font)).std(), 5)
        # the back without a frame is the same upside down, and there is some of it around every card
        plan = {"paper": paper, "back": "#8c1d2f", "edge": "full"}
        one = prints.back(plan)
        self.assertLess(np.abs(np.asarray(one, int) - np.asarray(one.rotate(180), int)).mean(), 12)
        self.assertEqual(prints.back(plan, 36).crop((36, 36, 36 + prints.CW, 36 + prints.CH)).tobytes(), one.tobytes())
        page = np.asarray(prints.back_page(plan, 1, 500, 500, "up"))
        self.assertTrue((page[500 - 30, W - 500 - prints.CW + 40:W - 540] != 255).any(1).all())

    def test_a_diamond_for_cricut(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            prints.deal("trade", {"rating": "sfw", "count": 7, "lie": "diamond"})
            got = prints.cricut("trade")
            self.assertEqual((got["pages"], got["spare"], got["places"][0]["lie"]), (2, 5, "diamond"))
            for x in got["files"] + got["backs"]:
                with Image.open(os.path.join(got["folder"], prints.AS_PICTURE if x in got["backs"] else "", x["file"])) as im:
                    rows = [s[0].start for s in ndi.find_objects(ndi.label(np.asarray(im.getchannel("A")) > 128)[0])]
                    self.assertEqual([rows.count(y) for y in sorted(set(rows))], [1, 2, 2, 1])
            at = got["places"][0]
            old = {"name": "Page 1", "cols": 2, "rows": 4, "lie": None, "n": 0, "own": None}
            self.assertRaisesRegex(store.Problem, "older version", prints.line_up, "trade", {"folder": got["folder"], "place": old})
            self.assertEqual(at["lined"], "")
            self.assertEqual(prints._lie({"upright": True}), "up")

    def test_a_theme_need_not_say_who_is_there(self):
        said = lambda *at: mix.people("masterpiece, newest, {prompt}, ballet dancer", *at)
        self.assertEqual(said("sfw"), "masterpiece, newest, 1girl, solo, adult woman, (mature female:1.2), {prompt}, ballet dancer")
        self.assertEqual(said("nsfw", True), "masterpiece, newest, 1boy, solo, adult man, (mature male:1.2), {prompt}, ballet dancer")
        self.assertNotIn("solo", said("my own"))
        for man in (False, True):
            self.assertLessEqual({"1girl", "1boy", "adult woman", "adult man"}, rules.said(said("18++", man)))
        self.assertEqual(mix.people("1girl, {prompt}, ballet", "sfw"), "1girl, {prompt}, ballet")

    def test_where_a_tag_has_its_influence(self):
        import types
        fake = {n: types.ModuleType(n) for n in ("torch", "comfy", "comfy.model_management", "comfy.samplers")}
        with mock.patch.dict(sys.modules, fake):
            fake["comfy"].model_management, fake["comfy"].samplers = fake["comfy.model_management"], fake["comfy.samplers"]
            spec = importlib.util.spec_from_file_location("studio_heat", os.path.join(os.path.dirname(heat.__file__), "nodes", "studio_heat", "__init__.py"))
            node = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(node)
        words = ["", "1", "girl", ",", "long", "hair", ",", "mini", "skirt", ",", "hair", "ribbon", "", ""]
        self.assertEqual(node.places(words, ["1girl", "long hair", "miniskirt", "hair ribbon", "blue sky"]), [[1, 2], [4, 5], [7, 8], [10, 11], []])
        flat, spot = np.ones((8, 6), np.float32), np.full((8, 6), .5, np.float32)
        spot[5:8, 1:4] = 6
        answer = json.dumps({"w": 6, "h": 8, "maps": base64.b64encode(np.stack([flat, spot, flat]).tobytes()).decode(), "found": [True, True, False]})
        got = heat.shown(answer, ["masterpiece", "brown boots", "nothing"])
        self.assertEqual([(x["tag"], x["place"], bool(x["map"])) for x in got["tags"]], [("masterpiece", False, True), ("brown boots", True, True), ("nothing", False, False)])
        seen = np.frombuffer(base64.b64decode(got["tags"][1]["map"]), np.uint8).reshape(8, 6)
        self.assertTrue(seen[6, 2] > 200 and seen[0, 5] == 0)

    def test_upright_cards_for_cricut(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            self._prints(d, [("Ann Reed", "western", False), ("Bea Holt", "beach", False), ("Cy Marsh", "beach", True)])
            prints.deal("trade", {"rating": "sfw", "count": 7})
            keys = [c["key"] for c in prints.show(prints.get("trade"))["cards"]]
            shown = prints.show(prints.change("trade", {"lie": "up", "per": 0, "paper": "Letter"}))
            self.assertEqual((shown["lie"], [c["key"] for c in shown["cards"]]), ("up", keys))  # no card is drawn again for this
            self.assertEqual(prints.cricut("trade")["pages"], 2)  # four on US Letter
            prints.change("trade", {"paper": "A4"})
            got = prints.cricut("trade")
            self.assertEqual((got["pages"], got["spare"], got["places"][0]["cols"], got["places"][0]["rows"], got["places"][0]["lie"]), (2, 1, 2, 2, "up"))
            for x in got["files"] + got["backs"]:
                with Image.open(os.path.join(got["folder"], prints.AS_PICTURE if x in got["backs"] else "", x["file"])) as im:
                    at = ndi.find_objects(ndi.label(np.asarray(im.getchannel("A")) > 128)[0])
                    self.assertEqual([(s[1].stop - s[1].start, s[0].stop - s[0].start) for s in at], [(prints.CW, prints.CH)] * 4)
            prints.change("trade", {"per": 6})
            self.assertRaisesRegex(store.Problem, "on their side", prints.cricut, "trade")

    def test_a_character_card_in_another_rating(self):
        x, p = {"f": "western/a/sfw/a.png", "name": "Ann Reed", "theme": "western", "rating": "sfw"}, {"prompt": "adult woman, red hair, green eyes, brown vest, blue jeans", "style": ""}
        cut = {"look": ["adult woman", "red hair", "green eyes"], "clothes": ["brown vest", "blue jeans"]}
        with mock.patch.object(card, "_of", lambda f: (x, p, cut)), mock.patch.object(card.store, "ratings", lambda: ["sfw", "nsfw"]), mock.patch.object(card.mix, "outfit", lambda *a: ("auto:1", "red dress")), mock.patch.object(card.pick, "cut", lambda t, theme, rating: {"clothes": [t]}):
            pg, pg13 = card.job({"f": x["f"], "name": "Ann"}), card.job({"f": x["f"], "name": "Ann", "rating": "nsfw"})
            self.assertRaises(store.Problem, card.job, {"f": x["f"], "name": "Ann", "rating": "nsfw++"})
        self.assertEqual((pg["rating"], pg["worn"], pg["hero"]), ("sfw", ["brown vest", "blue jeans"], True))
        self.assertEqual((pg13["rating"], pg13["worn"], pg13["hero"]), ("nsfw", ["red dress"], False))
        self.assertIn("cleavage", pg["full_negative"])
        for j in (pg, pg13):
            self.assertIn(store.AGE_NEGATIVE, j["full_negative"])

    def test_card_words(self):
        self.assertEqual(card.words({"name": "Ada", "line": "Engineer", "profile": "Age: 27"})["name"], "Ada")
        with self.assertRaises(store.Problem):
            card.words({"name": "Ada", "line": "", "profile": "Age: 16"})


class Wardrobe(unittest.TestCase):
    def test_words(self):
        self.assertEqual(wardrobe.tags("red_kimono, gold obi, red kimono"), ["red kimono", "gold obi"])
        with self.assertRaises(store.Problem):
            wardrobe.tags("school uniform, little girl")

    def test_invented_clothes_are_only_clothes(self):
        for theme in ("fantasy", "gothic", "western"):
            for man in (False, True):
                words = wardrobe.invent(theme, man, "7").split(", ")
                self.assertGreater(len(words), 1)
                self.assertEqual(wear.parts(", ".join(words))[1], [])

    def test_other_clothes_in_a_prompt(self):
        got = wardrobe.put_on("red hair, blue eyes, black dress, high heels, smile, standing", "green cloak, brown boots")
        self.assertEqual(got, "red hair, blue eyes, smile, standing, green cloak, brown boots")
        self.assertEqual(wardrobe.undressed("1girl, {prompt}, (explorer:1.3), (hat, gloves:1.2), leather boots, earth tones"), "1girl, {prompt}, (explorer:1.3), earth tones")

    def test_switching_outfits(self):
        self.assertEqual(wardrobe.put_on("red hair, smile, blue coat, gold buttons", "red kimono", "blue coat, gold buttons"), "red hair, smile, red kimono")
        self.assertEqual(wardrobe.put_on("red hair, blue coat, gold buttons", "blue coat, gold buttons"), "red hair, blue coat, gold buttons")

    def test_saved_outfits_do_not_guide_automatic_ones(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Image.new("RGB", (9, 9)).save(p)
            j = {"id": "a", "title": "Zed Quill", "theme": "gothic", "rating": "sfw", "status": "review", "made": 1, "prompt": "red hair, blue coat, boots"}
            found = lambda **more: len(wear.guides("Zed Quill", "gothic", [{**j, **more}], lambda _: p))
            self.assertEqual((found(), found(garment="x"), found(ref={"use": "both"}), found(ref={"use": "style"})), (1, 0, 0, 1))

    def test_outfit_counts_for_more(self):
        self.assertEqual(wardrobe.stress("red hair, blue coat, boots, smile", "blue coat, boots"), "red hair, (blue coat, boots:1.15), smile")
        self.assertEqual(wardrobe.stress("red hair, green coat", "blue coat"), "red hair, green coat")

    def test_who_wears_what(self):
        who, a, b = ["Ada", "Bea", "Ada", "Bea", "Cleo"], {"id": "a"}, {"id": "b"}
        self.assertEqual(wardrobe.share(who, [a, b], True), [(0, a), (1, b), (2, a), (3, b), (4, a)])
        self.assertEqual(wardrobe.share(who[:2], [None, b], False), [(0, None), (0, b), (1, None), (1, b)])
        self.assertEqual(wardrobe.share(who[:2], [], False), [(0, None), (1, None)])

    def test_keep_change_remove(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.png")
            Image.new("RGB", (60, 80), "red").save(p)
            a, b = (wardrobe.keep({"title": "Kimono", "prompt": "red kimono"}, p) for _ in range(2))
        self.assertEqual([x["name"] for x in wardrobe.rows()], ["Kimono 2", "Kimono"])
        self.assertEqual(wardrobe.change(a["id"], "Silk", "blue kimono")["words"], "blue kimono")
        for x in (a, b):
            wardrobe.remove(x["id"])
        self.assertEqual(wardrobe.rows(), [])
        with self.assertRaises(store.Problem):
            wardrobe.find(a["id"])

    def test_reference(self):
        out = io.BytesIO()
        Image.new("RGB", (50, 70), "blue").save(out, "PNG")
        i = wardrobe.take({"image": base64.b64encode(out.getvalue()).decode()})["id"]
        self.assertEqual(wardrobe.check({"id": i, "use": "style", "strength": "x", "words": "red hat"}), {"id": i, "use": "style", "strength": "normal", "words": ""})
        self.assertIsNone(wardrobe.check({}))
        for bad in ({"image": "bm90IGEgcGljdHVyZQ=="}, {"image": ""}):
            with self.assertRaises(store.Problem):
                wardrobe.take(bad)
        with self.assertRaises(store.Problem):
            wardrobe.check({"id": "gone"})


class Published(unittest.TestCase):
    """What comes with the app is read-only, a new version overwrites it, and copies stay."""

    def setUp(self):
        self.was, self.at = store.settings()["prompts"], tempfile.mkdtemp(dir=TMP.name)
        shutil.copytree(self.was, os.path.join(self.at, "p"))
        store.save_settings(prompts=os.path.join(self.at, "p"), publisher=False)
        for p in (mock.patch.object(pose, "DIR", os.path.join(self.at, "poses")), mock.patch.object(published, "_record", lambda: os.path.join(self.at, "published.json"))):
            p.start()
            self.addCleanup(p.stop)
        rules._again()

    def tearDown(self):
        store.save_settings(prompts=self.was, publisher=True)
        rules._again()

    def test_read_only_but_a_copy_can_be_changed(self):
        now = copy.deepcopy(rules.groups("beach", "sfw"))
        for do in (lambda: rules.save("beach", "sfw", False, now), lambda: rules.save("beach", "sfw", False, positive="x"), lambda: rules.remove("beach"), lambda: rules.add_rating("beach", "cosy", "beach", "sfw"),
                   lambda: rules.remove_rating("beach", "sfw")):
            self.assertRaises(store.Problem, do)
        new = rules.new("my beach", "beach")
        self.assertEqual((rules.ratings(new), rules.groups(new, "sfw")), (rules.ratings("beach"), now))
        now["outfits"]["terms"]["purple cape"] = rules.HIGH
        rules.save(new, "sfw", False, now)
        self.assertIn("purple cape", rules.groups(new, "sfw")["outfits"]["terms"])
        self.assertNotIn("purple cape", {**rules.groups(new, "nsfw")["outfits"]["terms"], **rules.groups(new, "sfw", True)["outfits"]["terms"]})  # only this one part
        rows = {x["name"]: x for x in rules.listing()["themes"]}
        self.assertTrue(rows["beach"]["fixed"] and not rows[new]["fixed"] and rows[new]["own"])
        got = rules.from_text(rules.as_text(["beach"]).replace("{prompt}", "{prompt}, zz"))
        self.assertEqual((got["rows"], len(got["left"])), ([], 1))  # and a file does not change it either

    def test_older_changes_become_a_copy(self):
        """The text lists of 1.8 become JSON once. What somebody changed in a theme or rating of the app becomes a copy, and the old files are kept."""
        d = os.path.join(self.at, "p", "rules")
        os.makedirs(d, exist_ok=True)
        os.makedirs(os.path.join(self.at, "p", "themes"), exist_ok=True)
        for name, text in {"theme beach.txt": "--- OUTFITS ---\nalways: purple cape\nnormal: sundress\nnever: bikini\n", "theme zz_own.txt": "--- SHOES ---\nnormal: zz clogs\n", "../themes/zz_own.txt": "moon base\n"}.items():
            with open(os.path.join(d, name), "w", encoding="utf8") as f:
                f.write(text)
        self.assertEqual(len(older.waiting()), 3)
        self.assertEqual(older.convert(), ["my_beach"])
        self.assertEqual((older.waiting(), older.convert()), ([], []))
        got = rules.of("my_beach", "sfw")
        self.assertIn("purple cape", got["positive"])
        self.assertNotIn("bikini", {x for g in got["groups"].values() for x in g["terms"]})  # never: it is left out
        self.assertEqual(list(got["groups"]["outfits"]["terms"]), ["sundress"])
        self.assertNotIn("purple cape", rules.of("beach", "sfw")["positive"])
        self.assertIn("moon base", rules.said(rules.of("zz_own", "nsfw")["positive"]))
        self.assertEqual(sorted(f for d_, _, fs in os.walk(os.path.join(store.DATA, "removed")) if "before_json_" in d_ for f in fs if f.startswith("theme ")), ["theme beach.txt", "theme zz_own.txt"])

    def test_themes_are_shared_out(self):
        import engine
        names, themes = [f"N{n}" for n in range(10)], ["beach", "gothic", "ninja"]
        self.assertEqual(engine.deal_themes(["A"], themes, {"A": "gothic"}, False), {"A": ["gothic", "beach", "ninja"]})
        got = engine.deal_themes(names, themes, {}, True)
        self.assertEqual({len(x) for x in got.values()}, {1})
        self.assertEqual(sorted(list(got.values()).count([t]) for t in themes), [3, 3, 4])
        self.assertEqual(engine.deal_themes(["A"], [], {"A": "gothic"}, True), {"A": ["gothic"]})
        self.assertEqual({x[0] for _ in range(60) for x in engine.deal_themes(["A"], ["beach"], {"A": "gothic"}, True).values()}, {"beach", "gothic"})

    def test_default_poses_are_apart(self):
        self.assertEqual(pose.saved(), [])  # nothing to edit or choose
        there = pose.defaults()
        self.assertGreater(len(there), 20)
        name = there[0]["name"]
        for do in (lambda: pose.drop(name), lambda: pose.change(name, there[0]["pose"]), lambda: pose.rename(name, "x")):
            with self.assertRaises(store.Problem):
                do()
        pose.keep("Mine", {**there[0]["pose"], "tags": ["sitting", "straw hat", "beach umbrella"]})  # any tag
        self.assertEqual([(x["name"], x["pose"]["tags"]) for x in pose.saved()], [("Mine", ["sitting", "straw hat", "beach umbrella"])])
        self.assertEqual(len(pose.defaults()), len(there))
        self.assertEqual(pick.sift("figure", "sitting, straw hat, red hair")["home"], {})
        store.save_settings(publisher=True)
        self.assertEqual([x["name"] for x in pose.defaults()], ["Mine"])

    def test_where_they_are_made_all_can_be_changed(self):
        store.save_settings(publisher=True)
        self.assertFalse(published.fixed("beach"))
        rules.save("beach", "sfw", False, positive="{prompt}, zz mine")
        self.assertEqual(rules.of("beach", "sfw")["positive"], "{prompt}, zz mine")
        self.assertEqual(rules.ratings("beach"), ["sfw", "nsfw"])
        store.save_settings(publisher=False)  # on another computer the one of the app counts
        rules._again()
        self.assertNotIn("zz mine", rules.of("beach", "sfw")["positive"])

    def test_names_of_poses_are_plain(self):
        spec = importlib.util.spec_from_file_location("take_prompts", os.path.join(HOME, "tools", "take_prompts.py"))
        take = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(take)
        row = lambda name, *t: {"name": name, "pose": {"tags": list(t)}}
        self.assertEqual(take.plan([row("Standing 1", "standing"), row("IMG 77", "standing", "smile"), row("mine", "from side", "sitting"), row("x")]),
                         {"IMG 77": "Standing 2", "mine": "Sitting 1", "x": "Pose 1"})
        for f in os.listdir(os.path.join(published.DEFAULTS, "poses")):
            self.assertRegex(f, r"^(" + "|".join(x.capitalize() for x in (*take.NAMES, "pose")) + r") \d+\.json$")


class Rules(unittest.TestCase):
    """The themes with their ratings, and how often their words are used."""

    def setUp(self):
        self.was, self.at = store.settings()["prompts"], tempfile.mkdtemp(dir=TMP.name)
        shutil.copytree(self.was, os.path.join(self.at, "p"))
        store.save_settings(prompts=os.path.join(self.at, "p"))
        rules._again()

    def tearDown(self):
        store.save_settings(prompts=self.was)
        rules._again()

    def words(self, n=60, theme="fantasy", rating="sfw", man=False):
        return [[rules.same(x) for x in mix.tags(rules.make(theme, rating, i, man)[1])] for i in range(n)]

    def change(self, theme, rating="sfw", man=False, positive=None, **groups):
        got = copy.deepcopy(rules.groups(theme, rating, man))
        for k, terms in groups.items():
            got[k] = {**got[k], **terms} if "terms" in terms or "on" in terms else {**got[k], "terms": terms, "force": {}}
        rules.save(theme, rating, man, got, positive)

    def test_what_comes_with_the_app(self):
        """The files in app/defaults/themes can be read, are for adults, and have only PG and PG13: the rest is an optional download."""
        here = mock.patch.object(published, "THEMES", SHIPPED)
        here.start()
        self.addCleanup(here.stop)
        self.assertGreater(len(published.shipped()), 20)
        for t, x in published.shipped().items():
            self.assertEqual(list(x), ["sfw", "nsfw"], t)
            for r, both in x.items():
                for man, s in enumerate(rules.SEXES):
                    p = both[s]
                    self.assertEqual(p["positive"].count("{prompt}"), 1)
                    self.assertTrue({"adult man" if man else "adult woman", "solo"} <= rules.said(p["positive"]), (t, r, s))
                    self.assertNotIn("negative", p)  # there is one for all pictures
                    self.assertFalse(store.YOUNG.search(p["positive"]))
                    self.assertTrue(rules.dressed_for(t, r, bool(man)), (t, r, s))
                    self.assertFalse([w for g in p["groups"].values() for w in g["terms"] if store.YOUNG.search(w)])
            with open(os.path.join(published.THEMES, t + ".json"), encoding="utf8") as f:
                self.assertEqual(rules.written(rules.raw(t, x)), f.read(), t)  # written the way the app writes it

    def test_positive_of_every_rating_and_one_negative(self):
        self.change("fantasy", "nsfw", positive="1girl, zz mist")
        self.assertEqual(mix.shared("fantasy", "nsfw")[0], "{prompt}, 1girl, zz mist")
        self.assertNotIn("zz mist", mix.shared("fantasy", "nsfw", True)[0] + mix.shared("fantasy", "sfw")[0])
        name = next(n for n, x in mix.own_outfits("fantasy", "sfw").items() if "boots" in mix.tags(x))
        self.assertIn("boots", mix.mix(name, "fantasy", "sfw", name)["prompt"])
        self.assertTrue([x for x in self.words(60, rating="nsfw") if "boots" in x])
        store.save_negative("(boots, zz a:1.2)")
        try:
            self.assertFalse([x for x in self.words(60, rating="nsfw") if "boots" in x])  # what is in the negative prompt is never picked
            self.assertNotIn("boots", mix.tags(mix.mix(name, "fantasy", "sfw", name)["prompt"]))  # not from an outfit of the lists either
        finally:
            store.save_negative("")
        for bad in (dict(positive="{prompt}, child"), dict(roles={"schoolgirl teen": 2})):
            self.assertRaises(store.Problem, lambda: self.change("fantasy", **bad))

    def test_a_theme_has_its_own_ratings(self):
        self.assertEqual(rules.new("Cherry Blossom", "fantasy"), "cherry_blossom")
        self.assertEqual(rules.add_rating("cherry_blossom", "cosy", "beach", "nsfw"), "cosy")
        self.assertEqual((rules.ratings("cherry_blossom"), rules.ratings("fantasy")), (["sfw", "nsfw", "cosy"], ["sfw", "nsfw"]))
        self.assertEqual(rules.of("cherry_blossom", "cosy"), rules.of("beach", "nsfw"))
        self.assertEqual(rules.add_rating("cherry_blossom", "R", "cherry_blossom", "sfw"), "nsfw+")
        self.assertEqual(store.ratings(), ["sfw", "nsfw", "nsfw+", "cosy"])
        self.assertGreater(len(rules.make("cherry_blossom", "cosy", 1)[1]), 20)
        p = mix.mix("", "cherry_blossom", "cosy", "auto", "red hair, green eyes")
        self.assertTrue(p["prompt"] and p["common"])
        for do in (lambda: rules.add_rating("cherry_blossom", "PG", "beach", "sfw"), lambda: rules.add_rating("cherry_blossom", "teen", "beach", "sfw"), lambda: rules.add_rating("cherry_blossom", "x", "beach", "cosy"),
                   lambda: rules.new("cherry blossom", "beach"), lambda: rules.new("teen", "beach"), lambda: rules.look("fantasy", "cosy", False)):
            self.assertRaises(store.Problem, do)
        for r in ("nsfw", "nsfw+", "sfw"):
            rules.remove_rating("cherry_blossom", r)
        self.assertRaises(store.Problem, rules.remove_rating, "cherry_blossom", "cosy")  # the last one
        self.assertEqual(rules.ratings("cherry_blossom"), ["cosy"])
        rules.remove("cherry_blossom")
        self.assertNotIn("cherry_blossom", store.themes())
        self.assertNotIn("cosy", store.ratings())
        self.assertIn("cosy", store.known())  # its pictures stay in the library

    def test_a_theme_of_the_app_can_go_where_prompts_are_made(self):
        """It stays away, also after a restart, comes back when it is written again, and its characters get another theme."""
        self.assertIn("pirate", rules.themes())
        who = next(n for n, p in mix.data().people.items() if p["theme"] == "pirate")
        try:
            rules.remove("pirate")
            rules._key = None
            rules._again()
            self.assertNotIn("pirate", rules.themes())
            self.assertTrue(mix.mix(who, "beach", "sfw", "auto")["prompt"])
            store.save_settings(publisher=False)  # on every other computer it still belongs to the app
            rules._again()
            self.assertIn("pirate", rules.themes())
            store.save_settings(publisher=True)
            rules._again()
            rules.write("pirate", copy.deepcopy(rules.themes()["beach"]))
            self.assertIn("pirate", rules.themes())
        finally:
            store.save_settings(publisher=True)
            rules._away(rules._path("pirate"))
            rules._out(set())
            rules._again()

    def test_a_theme_that_is_gone(self):
        """An old picture can be drawn again when its theme or rating is not there any more."""
        for man in (False, True):
            c, n = mix.shared("zz_gone", "sfw", man)
            self.assertTrue(c.count("{prompt}") == 1 and "simple background" in c and n)
            self.assertIn("adult man" if man else "adult woman", store.final_prompt("red hair" + (", male focus, adult man" if man else ""), *mix.shared("fantasy", "zz gone", man))[0])

    def test_themes_in_a_file(self):
        """All goes out and comes back the same. A theme in a file takes the place of the one that is here."""
        text = rules.as_text()
        self.assertEqual(rules.from_text("\ufeff" + text.replace("\n", "\r\n")), {"rows": [], "left": [], "names": list(rules.themes()), "others": [], "twice": []})
        one = json.loads(rules.as_text(["fantasy"]))
        self.assertEqual((one["format"], one["theme"], list(one["ratings"]), list(one["ratings"]["PG"])), (1, "fantasy", ["PG", "PG13"], ["women", "men"]))
        self.assertEqual([x["theme"] for x in json.loads(rules.as_text(["fantasy", "beach"]))["themes"]], ["beach", "fantasy"])
        self.assertRaises(store.Problem, rules.as_text, ["zz none"])
        w = one["ratings"]["PG"]["women"]
        w["poses"] = {"rarely_percent": 2, "regularly": ["standing", "(sitting:1.2)"], "rarely": ["zz new pose"]}
        w["positive"] += ", zz fog"
        del one["ratings"]["PG13"]
        was = copy.deepcopy(rules.groups("fantasy", "sfw"))
        a, b, = rules.from_text(json.dumps(one))["rows"]
        self.assertEqual((a["name"], a["rating"], a["part"], a["added"], a["prompts"], a["what"]), ("fantasy", "sfw", "women", ["zz new pose"], ["positive"], ""))
        self.assertEqual((b["rating"], b["what"]), ("nsfw", "removed"))
        self.assertEqual(rules.groups("fantasy", "sfw"), was)  # only looked at
        rules.from_text(json.dumps(one), True)
        got = rules.groups("fantasy", "sfw")
        self.assertEqual((got["poses"]["terms"], got["poses"]["force"]), ({"standing": 3, "sitting": 3, "zz new pose": 1}, {"sitting": 1.2}))
        self.assertEqual((got["faces"], rules.ratings("fantasy")), (was["faces"], ["sfw"]))
        self.assertEqual(rules.from_text(json.dumps(one))["rows"], [])
        # a new one, only for women: men get the same without what is only for women
        new = {"theme": "ZZ Moon base", "ratings": {"Snug": {"women": {"positive": "1girl, adult woman, {prompt}, moon base", "shoes": {"in_use": False, "normal": ["zz moon boots"]}}}}}
        self.assertEqual({(x["name"], x["rating"], x["what"]) for x in rules.from_text("```json\n" + json.dumps(new) + "\n```", True)["rows"]}, {("zz_moon_base", "Snug", "new theme")})
        self.assertEqual((rules.ratings("zz_moon_base"), rules.groups("zz_moon_base", "Snug", True)["shoes"]["on"]), (["Snug"], False))
        self.assertTrue({"1boy", "adult man", "moon base"} <= rules.said(rules.of("zz_moon_base", "Snug", True)["positive"]))

    def test_a_file_overwrites_what_is_here(self):
        """A tag with two frequencies has the higher one. The themes that are not in the file can go, but only when the person says so."""
        part = {"positive": "1girl, {prompt}, x", "tops": {"rarely": ["shirt", "vest"], "regularly": ["shirt"], "normal": ["shirt", "coat"]}}
        text = json.dumps({"theme": "zz_only", "ratings": {"PG": {"women": part}}})
        got = rules.from_text(text, True)
        self.assertEqual((got["names"], got["twice"]), (["zz_only"], ["shirt"]))
        self.assertEqual(rules.groups("zz_only", "sfw")["tops"]["terms"], {"shirt": 3, "vest": 1, "coat": 2})
        all_ = set(rules.themes())
        self.assertTrue({"beach", "fantasy"} <= set(got["others"]) == all_ - {"zz_only"})
        try:
            rules.from_text(text, False, got["others"])
            self.assertEqual(set(rules.themes()), all_)  # only looked at
            rules.from_text(text, True, [*got["others"], "zz_only", "no such theme"])
            self.assertEqual(list(rules.themes()), ["zz_only"])
            store.save_settings(publisher=False)
            rules._again()
            self.assertNotIn("beach", rules.from_text(text)["others"])  # came with the app
        finally:
            store.save_settings(publisher=True)
            for name in sorted(os.listdir(os.path.join(store.DATA, "removed"))):  # back to how it was
                d = os.path.join(store.DATA, "removed", name)
                for x in os.listdir(d) if name.startswith("themes_") else ():
                    if x[:-5] in all_ and not os.path.exists(rules._path(x[:-5])) and x[:-5] not in published.shipped():
                        shutil.copy(os.path.join(d, x), rules._path(x[:-5]))
            rules._out(set())
            rules._away(rules._path("zz_only"))
        self.assertEqual(set(rules.themes()), all_ - {"zz_only"})

    def test_a_file_with_a_negative_prompt(self):
        """Files from before have one for each rating. They can still be read, and it is not used; one without it is the same."""
        with_, without = ({"theme": "zz neg", "ratings": {"PG": {"women": {"positive": "{prompt}, x", **more, "tops": {"normal": ["shirt"]}}}}} for more in ({"negative": "zz fog"}, {}))
        rules.from_text(json.dumps(with_), True)
        self.assertEqual(rules.from_text(json.dumps(without))["rows"], [])
        self.assertNotIn("negative", rules.as_text(["zz_neg"]))
        self.assertNotIn("zz fog", store.avoided(mix.shared("zz_neg", "sfw")[1]))

    def test_a_file_that_is_not_right(self):
        """What can be used comes in, the rest is left out and named. Only a file without any theme is refused."""
        good = {"positive": "{prompt}, x", "tops": {"normal": ["shirt"]}}
        theme = lambda w, name="zz two", **more: json.dumps({"theme": name, "ratings": {"PG": {"women": w}, **more}})
        for bad, said in (("", "can't be read"), ("{\n\"theme\": \"a\"\n\"ratings\": 1}", "Line 3"), ("[]", "no themes"), ("5", "no themes"), ("{\"theme\": \"zz two\"}", "no ratings"), (theme(good, "zz teen"), "adults only"),
                          (theme(good).replace("\"women\"", "\"zz\""), "rating PG")):
            with self.assertRaisesRegex(store.Problem, said, msg=bad):
                rules.from_text(bad, True)
        self.assertNotIn("zz_two", store.themes())
        def got(text):
            left = []
            x = rules._from_text(text, left=left)["zz_two"]
            return x["sfw"]["women"], " ".join(left), list(x)
        tops = lambda w: got(theme({**good, "tops": w}))[0]["groups"]["tops"]["terms"]
        for w, want in (({"always": ["shirt"], "never": ["vest"]}, {"shirt": 3}), ({"normal": "shirt, vest"}, {"shirt": 2, "vest": 2}), (["shirt", 5, None], {"shirt": 2}), ({"Regular": ["shirt"], "rarely_percent": "x"}, {"shirt": 3}), ({"high": ["shirt"], "low": ["vest"]}, {"shirt": 3, "vest": 1})):
            self.assertEqual(tops(w), want)
        self.assertEqual(got(theme({}))[0]["positive"], "{prompt}")
        self.assertIn("hats", got(theme({**good, "hats": {}}))[1])
        self.assertEqual(got(theme(good, teen={"women": good}, sfw={"women": good}))[2], ["sfw"])
        self.assertEqual(got(json.dumps({"theme": "zz two", "ratings": {"PG": good}}))[0], got(theme(good))[0])
        self.assertEqual(got("Here it is:\n" + theme(good).replace("]}", "],}") + "\nThat is all.")[0], got(theme(good))[0])

    def test_a_file_never_brings_words_for_children(self):
        """Adults only: the word goes, the theme comes in without it."""
        left = []
        x = rules._from_text(json.dumps({"theme": "zz two", "ratings": {"PG": {"women": {"positive": "{prompt}, schoolgirl, (teen:1.2), (loli, fog:1.1), x", "outfits": {"normal": ["school uniform", "blue dress", "red_dress, (school_uniform:1.2)"]}, "tops": ["kid"]}}}}), left=left)
        part = x["zz_two"]["sfw"]
        self.assertEqual(part["women"]["groups"]["outfits"]["terms"], {"blue dress": 2, "red dress": 2})
        self.assertIsNone(store.YOUNG.search(store.booru(json.dumps(x))))
        self.assertTrue("fog" in part["women"]["positive"] and part["women"]["positive"].endswith("x"))
        self.assertTrue("school uniform" in left[0] and "adults only" in left[0])

    def test_every_theme_gives_an_outfit(self):
        for t in store.themes():
            for man in (False, True):
                rows = self.words(6, t, man=man)
                self.assertTrue(all(len(x) > 1 for x in rows), (t, man, rows))
                self.assertNotRegex(" ".join(map(", ".join, rows)), store.YOUNG)

    def test_new_character_with_the_name_of_a_ready_made_one(self):
        name = next(n for n, p in mix.data().people.items() if p["man"])
        n = len(mix.data().people)
        mix.drop(name)
        self.assertEqual(len(mix.data().people), n - 1)
        self.assertTrue(mix.learn(name, "gothic", "sfw", "adult woman, silver hair, green eyes, black dress, standing"))
        p = mix.data().people[name]
        self.assertEqual((p["theme"], p["job"], p["man"], "silver hair" in p["look"]), ("gothic", "", False, True))

    def test_same_seed_same_outfit(self):
        self.assertEqual(rules.make("fantasy", "sfw", 5), rules.make("fantasy", "sfw", 5))
        self.assertGreater(len({rules.make("fantasy", "sfw", i)[1] for i in range(30)}), 25)

    def test_frequencies(self):
        """High 75%, normal 50%, low 25%: the chance of the whole list, however many tags it has"""
        for level, want in ((3, 150), (2, 100), (1, 50)):
            for many in (1, 7):
                self.change("fantasy", extras={"terms": {f"zz brooch {i}": level for i in range(many)}})
                n = sum(any("zz brooch" in x for x in r) for r in self.words(200))
                self.assertTrue(abs(n - want) < 32, (level, many, n))
        self.change("fantasy", extras={"terms": {"moon brooch": 3, **{f"zz star brooch {i}": 1 for i in range(9)}}, "force": {"moon brooch": 1.3}})
        self.assertIn("(moon brooch:1.3)", ", ".join(rules.make("fantasy", "sfw", i)[1] for i in range(20)))
        shares = rules.shares("fantasy", "sfw", False, 300)[0]
        low = [v for x, v in shares.items() if "star brooch" in x]
        self.assertTrue(shares["moon brooch"] > 50 and 8 < sum(low) < 35 and max(low) - min(low) <= 1, shares)  # a long list under low does not push the others out
        with open(rules._path("fantasy"), encoding="utf-8-sig") as file:
            kept = json.load(file)["ratings"]["PG"]["women"]["extras"]
        self.assertEqual((list(kept), len(kept["low"])), (["high", "low"], 9))

    def test_a_short_list_does_not_win(self):
        """Two tags under normal beside forty under high: none of the two comes up more often than one of the forty"""
        import pick
        self.change("fantasy", faces={"terms": {**{f"zz mood {i}": 3 for i in range(40)}, "zz calm": 2, "zz gaze": 2}}, poses={"terms": {"zz playful pose": 3, "jumping": 3}}, hair={"terms": {"long hair": 2, "ponytail": 2, "braid": 2}})
        rules.spent().clear()
        seen = []
        for _ in range(160):
            says = pick.stances("fantasy", "sfw", False)[0]
            rules.use(pick.words(says))
            seen += map(pick.bare, pick.words(says))
        self.assertLess(seen.count("zz calm") + seen.count("zz gaze"), 20)
        self.assertGreater(len({x for x in seen if x.startswith("zz mood")}), 38)
        even = rules.Draw.even({3: "a", 2: "b" * 20, 1: ""})
        self.assertEqual(even, {3: .75, 2: .5})  # a long list under normal does not push the high one out
        body = [pick.bare(pick.words(pick.with_body("adult woman, zz playful pose", "fantasy", "sfw"))[-1]) for _ in range(40)]
        self.assertGreater(len(set(body)), 9)  # not only the one the theme has
        long = sum("long hair" in pick.new_look("fantasy", False) for _ in range(90))
        self.assertTrue(30 < long < 85, long)  # one length in the theme is a hint
        words, columns = rules.shares("fantasy", "sfw", False)
        self.assertGreater(columns["faces"][3], 85)
        self.assertLess(words["zz calm"], 12)

    def test_regular_tags_come_up_most(self):
        import pick
        level = {**{f"zz mood {i}": 3 for i in range(3)}, **{f"zz rare mood {i}": 2 for i in range(12)}}
        self.change("fantasy", faces={"terms": dict(level)}, props={"terms": {"moon brooch": 3, "wooden table": 3}}, arms={"terms": {"hand on own hip": 3}}, views={"terms": {}}, details={"terms": {"zz glow": 3}})
        got = []
        rules.spent().clear()
        for _ in range(150):  # as a batch does it
            says = pick.stances("fantasy", "sfw", False)[0]
            rules.use(pick.words(says))
            got += map(pick.bare, pick.words(says))
        moods = [x for x in got if x.startswith("zz")]
        self.assertEqual(len(moods), 150)
        for part, n in (("zz mood", 3), ("zz rare", 12)):  # each list has its own rounds
            mine = [x for x in moods if x.startswith(part)]
            self.assertTrue(all(len(set(mine[i:i + n])) == n for i in range(0, len(mine) - n, n)))
        self.assertGreater(sum(x.startswith("zz mood") for x in moods), 75)
        self.assertGreater(got.count("hand on own hip"), 20)
        shares = rules.shares("fantasy", "sfw", False)[0]
        self.assertEqual(shares["wooden table"], -2)  # characters are drawn on a white page
        self.assertGreater(shares["moon brooch"], 25)
        with mock.patch.object(rules, "never", lambda: {rules.same("moon brooch")}):
            self.assertEqual(rules.shares("fantasy", "sfw", False)[0]["moon brooch"], -1)
        text = "adult woman, red coat, moon brooch, zz glow"
        self.assertEqual(pick.bared(pick.idle(text, "fantasy", False, "sfw"), "fantasy", "sfw", ("actions",)), text)  # what is shown and the other details stay in a picture

    def test_every_tag_has_its_turn(self):
        """A tag that was used does not come back before all the others of its list were used. The same seed still gives the same outfit."""
        import pick
        names_ = lambda k, n: {f"zz {k} {i}": 3 for i in range(n)}
        self.change("fantasy", outfits={"terms": {}}, tops={"terms": names_("shirt", 7)}, bottoms={"terms": names_("skirt", 5)}, shoes={"terms": {f"zz boots {i}": 3 for i in range(4)}}, actions={"terms": names_("waving", 9)}, details={"terms": {}}, colours={"terms": {}})
        rows, seeds = [], []
        rules.spent().clear()
        for _ in range(70):
            seeds.append(rules.varied("fantasy", "sfw", False))
            rows.append(rules.make("fantasy", "sfw", seeds[-1])[1])
        for k, n, many in (("shirt", 7, 70), ("skirt", 5, 70), ("boots", 4, 35)):
            seen = [x for r in rows for x in map(pick.bare, pick.words(r)) if x.startswith(f"zz {k}")]
            self.assertTrue(many <= len(seen) <= 70, (k, len(seen)))
            for i in range(0, len(seen) - n, n):
                self.assertEqual(len(set(seen[i:i + n])), n, (k, i, seen[i:i + n]))
        self.assertEqual([rules.make("fantasy", "sfw", x)[1] for x in seeds], rows)
        acts = []
        for _ in range(18):
            acts += (x := pick.words(pick.doing("adult woman, red coat", "fantasy", "sfw", False)))
            rules.use(x)
        self.assertEqual(len(set(acts[:9])), 9)
        self.change("fantasy", faces={"terms": {**names_("mood", 6), **{f"zz odd {i}": 1 for i in range(4)}}})
        got = []
        rules.spent().clear()
        for _ in range(400):
            got += (x := rules.Draw("fantasy", "sfw", random.random(), False, rules.spent()).face())
            rules.use(x)
        often, odd = [x for x in got if "mood" in x], [x for x in got if "odd" in x]
        self.assertEqual(len(got), 400)
        self.assertTrue(45 < len(odd) < 130, len(odd))
        for rows_, n in ((often, 6), (odd, 4)):  # both have their own turns
            self.assertTrue(all(len(set(rows_[i:i + n])) == n for i in range(0, len(rows_) - n, n)))
        rules._kept = 0
        rules.use(["zz kept"])  # it is still known after a restart
        now, rules._spent = rules._spent, None
        self.assertEqual((rules.spent(), "zz kept" in rules.spent()), (now, True))
        self.assertEqual(len({rules.turn("abcde") for _ in range(5)}), 5)

    def test_a_pose_leaves_room_for_the_theme(self):
        """The tags of the theme stay when they can be done in the pose, and what somebody looks at is no view."""
        import pick
        go = lambda says, act, tags: pick.follow(f"adult woman, red coat{', ' + act if act else ''}", says, act, tags, "fantasy", "sfw")
        self.assertEqual(go("from above, smile", "", ["standing", "looking at viewer"]), ("adult woman, red coat, smile, from above, standing, looking at viewer", ["from above", "standing", "looking at viewer"]))
        self.assertEqual(go("contrapposto, from side", "", ["standing", "arms up"])[1], ["contrapposto", "from side", "arms up"])
        self.assertEqual(go("sitting, from behind, crossed arms", "", ["standing", "hand on own hip"])[1], ["standing", "hand on own hip"])  # not possible in it: the pose counts
        self.assertEqual(go("", "looking at laptop", ["sitting", "looking at viewer"]), ("adult woman, red coat, looking at laptop, sitting", ["sitting"]))
        self.assertEqual(go("", "standing by window", ["standing", "arms up"])[0], "adult woman, red coat, standing by window, arms up")
        self.assertEqual(go("", "standing by window", ["lying"])[0], "adult woman, red coat, lying")
        self.assertTrue(pick.doable("walking", ["standing"]) and not pick.doable("walking", ["sitting"]) and not pick.doable("climbing", ["standing", "crossed arms"]))

    def test_a_pose_among_the_actions_is_used(self):
        import pick
        self.change("fantasy", actions={"terms": {"sitting on barrel": 3}}, poses={"terms": {"standing": 3, "sitting on barrel": 1}})
        self.assertEqual(pick.sort("sitting on barrel", pick._own("fantasy", "sfw")), "pose")
        self.assertEqual(pick.bare(pick.doing("adult woman, red coat", "fantasy", "sfw", False)), "sitting on barrel")
        self.assertEqual(pick.one_way("standing, smile, from side", "sitting on barrel", "fantasy", "sfw"), "smile, from side")
        self.assertEqual(pick.one_way("standing, smile", "waving", "fantasy", "sfw"), "standing, smile")

    def test_group_that_is_never_used(self):
        self.change("fantasy", shoes={"on": False})
        shoes = set(rules.groups("fantasy", "sfw")["shoes"]["terms"])
        self.assertTrue(shoes)
        self.assertFalse([r for r in self.words() if shoes & set(r)])

    def test_a_few_rare_words_are_rare(self):
        self.change("fantasy", outfits={"star gown": 1, "moon gown": 1}, props={"tiny lantern": 2})
        rows = self.words(300)
        self.assertLess(sum(bool({"star gown", "moon gown"} & set(r)) for r in rows), 100)
        self.assertTrue(15 < sum("tiny lantern" in r for r in rows) < 170)

    def test_adults_only(self):
        for man in (False, True):
            self.change("fantasy", man=man, positive="{prompt}")  # whatever a theme says
            full, neg = store.final_prompt(("adult man, male focus, " if man else "") + "red hair", *mix.shared("fantasy", "sfw", man))
            self.assertIn("adult man" if man else "adult woman", full)
            self.assertIn(store.AGE_NEGATIVE, neg)

    def test_differences_in_a_prompt(self):
        import rewrite
        was, now = "(1girl, solo:1.2), adult female, red hair, coat", "(1girl, solo:1.3), (red hair:1.1), hat"
        d = rewrite.difference(was, now)
        self.assertEqual(d, {"1girl, solo": "(1girl, solo:1.3)", "red hair": "(red hair:1.1)", "coat": None, "hat": "hat"})
        self.assertEqual(rewrite.put(was, d), "(1girl, solo:1.3), adult female, (red hair:1.1), hat")
        self.assertEqual(rewrite.put("adult female, boots", {"adult female": None}), "adult female, boots")
        self.assertEqual(rewrite.put(was, {}), was)

    def test_graphics_cards(self):
        import gpu
        two = "GPU-aa, NVIDIA GeForce RTX 3060, 12288, 8.6\nGPU-bb, NVIDIA GeForce RTX 4090, 24564, 8.9\nGPU-cc, NVIDIA GeForce GTX 1080, 8192, 6.1\nno devices"
        rows = gpu.read(two)
        self.assertEqual([(x["id"], x["gb"], x["old"]) for x in rows], [("GPU-aa", 12, False), ("GPU-bb", 24, False), ("GPU-cc", 8, True)])
        self.assertEqual(gpu.read(""), [])
        self.assertFalse(gpu.read("GPU-aa, NVIDIA GeForce RTX 3060, 12288")[0]["old"])  # an older driver
        have = {**store.settings(), "gpu": "GPU-aa"}
        with mock.patch.object(gpu, "cards", lambda again=False: rows), mock.patch.object(store, "settings", lambda: have):
            self.assertEqual((gpu.chosen(), gpu.main()["gb"], gpu.main("GPU-bb")["gb"]), ("GPU-aa", 12, 24))
            have["gpu"] = "GPU-gone"  # taken out of the computer: automatic
            self.assertEqual((gpu.chosen(), gpu.main()["gb"]), ("", 24))
            self.assertEqual((gpu.check("GPU-bb"), gpu.check("")), ("GPU-bb", ""))
            for bad in ("GPU-gone", "GPU-cc"):
                self.assertRaises(store.Problem, gpu.check, bad)
            self.assertEqual(gpu.named("cuda:0 NVIDIA GeForce RTX 4090 : native"), "GPU-bb")

    def test_negative_prompt_word_for_word(self):
        """What is in Advanced, or what was written for one picture, is what the model gets. Only the words that keep everybody an adult follow it."""
        import blend
        import duo
        import style
        import wall
        mine = "1boy, solo, (cropped, multiple girls:1.3), scenery, monochrome, old, full body, sex, 2girls"
        want = f"{store.FIRST}, {mine.replace(' monochrome, old,', '')}, {store.AGE_NEGATIVE}"  # those two are in the first part already
        for text in ("red hair, coat", "adult man, male focus, red hair", "red hair, 1boy, coat"):
            for scene in ("", "beach"):
                full, neg = wall.behind(text, "1girl, solo, adult woman, {prompt}", mine, scene)
                for look in ("", *style.STYLES):
                    self.assertEqual(store.whole(*style.put(look, full, neg))[1], want, (text, scene, look))
        other = {"act": "hug", "man": True, "text": "black hair"}
        self.assertEqual(duo.words("adult woman, red hair", "fantasy", "sfw", other, "beach", "", "full", mine)[2], want)
        self.assertEqual(blend.words({"group": [{"man": False, "text": "red hair"}], "empty": "beach"})[2], store.avoided(store.negative()))
        self.assertEqual(store.avoided("zz fog, childlike"), f"{store.FIRST}, zz fog, childlike")

    def test_the_same_negative_in_front_of_all(self):
        """Whatever is drawn: the words from ai-generated on come first, once. What is there already is not said again; a group with an influence of its own stays."""
        import detail
        import duo
        import edit
        import face
        import wall
        import wardrobe
        first = store.FIRST
        self.assertTrue(first.startswith("ai-generated, (worst quality:1.2)"))
        self.assertEqual(store.led("Blurry, (cropped, zz a:1.2), zz b, (worst quality:1.2)"), f"{first}, (cropped, zz a:1.2), zz b")
        self.assertEqual((store.led(first), store.led(store.led("zz b")), store.led("")), (first, f"{first}, zz b", first))
        got = [wall.words_around("beach")[1], wall.words_around("beach", True)[1], wardrobe.prompt("red dress")[1], face.first("red hair, green eyes", 1)["negative"], detail.negative(),
               duo.words("adult woman, red hair", "fantasy", "sfw", {"act": "hug", "man": True, "text": "black hair"}, "beach", "", "full", "zz")[2], store.avoided(store.negative("replace", "hat"))]
        for t in rules.themes():
            for r in rules.ratings(t):
                got += [store.avoided(mix.shared(t, r, man)[1]) for man in (False, True)]
        for x in got:
            self.assertTrue(x.startswith(first), x[:80])
            self.assertEqual(x.count("ai-generated"), 1)
        g = {"10": {"inputs": {"text": "a"}}, "11": {"inputs": {"text": store.avoided("zz b")}}, "3": {}}
        edit.extended(g, {"id": "a", "seed": 1})
        self.assertTrue(g["11"]["inputs"]["text"].startswith(first + ", (shadow,"))
        self.assertEqual(g["11"]["inputs"]["text"].count("ai-generated"), 1)

    def test_redrawn_with_the_negative_of_today(self):
        import engine
        store.save_negative("zz fog, blurry")
        self.addCleanup(store.save_negative, "")
        E, got = engine.Engine(), []
        E.ready = True

        async def send(j, phase, again=False):
            got.append(j["full_negative"])
        E.send = send
        for how, own, want in (("", "", "zz fog"), ("add", "hat", "zz fog, hat"), ("replace", "hat", "hat")):
            j = {"id": "a", "status": "review", "phase": "draft", "prompt": "red hair", "negative": "old words", "full_negative": "(cropped:1.2), old words", "negative_how": how, "negative_own": own}
            with mock.patch.object(engine.parts, "need", lambda: None):
                j.update(theme="fantasy", rating="sfw")
                asyncio.run(E.again(j))
            self.assertEqual(got.pop(), f"{store.FIRST}, {want}, {store.AGE_NEGATIVE}")

    def test_negative_prompts(self):
        """There is one for every theme and rating: the one in Advanced."""
        self.assertEqual({mix.shared(t, r)[1] for t in rules.themes() for r in rules.ratings(t)}, {store.NEGATIVE})
        self.assertEqual(store.negative("add", "hat, glasses"), store.NEGATIVE + ", hat, glasses")
        with self.assertRaises(store.Problem):
            store.negative("replace", " ")
        store.save_negative(store.NEGATIVE + ", zz rain")
        try:
            self.assertEqual(mix.mix("", "fantasy", "sfw", "auto", "red hair")["negative"], store.NEGATIVE + ", zz rain")
            self.assertIn("childlike", store.final_prompt("red hair", "", store.negative("replace", "hat"))[1])  # adults, whatever was written
        finally:
            store.save_negative("")
        self.assertEqual(store.negative(), store.NEGATIVE)
        sent = store.whole(*store.final_prompt("red hair", "", store.negative()))[1].split(", ")
        self.assertEqual([x for x in store.NEGATIVE.split(", ") if x not in sent], [])  # every word reaches the engine

    def test_the_app_draws_like_the_workflow(self):
        self.assertEqual(rules.LOUD, (1,))  # no tag shouts because of chance
        self.assertEqual({k: store.CFG[k] for k in ("character", "detail")}, {"character": 5.5, "detail": 5.0})
        self.assertIn("(full body, wide shot:1.2)", store.whole("1girl, adult woman, red hair", "")[0])
        import wall
        self.assertEqual(wall.behind("red hair", "1girl, solo, adult woman, {prompt}", "", "")[0].count("thick outlines"), 1)
        self.assertEqual(wall.lined("red hair, thick outlines"), "red hair, thick outlines")

    def test_a_prompt_fits_together(self):
        self.change("fantasy", roles={"terms": {"zz knight": 3}}, tops={"terms": {"linen shirt": 3}}, outfits={"terms": {}})
        fit = lambda text, common="{prompt}", keep=(), rating="sfw", **k: cohere.settle(text, common, "fantasy", rating, keep, need=False, **k)
        one = lambda *a, **k: fit(*a, **k)[0]
        self.assertEqual(one("holding map, red hair, sitting, waving, standing, looking back, looking at viewer, smile, sad"), "holding map, red hair, smile, sitting, looking back")
        self.assertEqual(one("crossed legs, sitting, contrapposto"), "crossed legs, sitting")
        self.assertEqual(one("casual stance, sitting"), "sitting")
        self.assertEqual(one("casual stance, standing"), "casual stance, standing")
        self.assertEqual(one("standing, standing on one leg"), "standing on one leg")  # said once
        self.assertEqual(one("closed eyes, looking at viewer"), "looking at viewer")
        self.assertEqual(one("tongue out, closed mouth, tongue out"), "tongue out")
        self.assertEqual(one("red hair, short hair, long hair, blue hair"), "red hair, short hair")
        self.assertEqual(one("none, smile"), "smile")
        self.assertEqual(one("smile, close-up, standing", "1girl, (full body, wide shot:1.2), {prompt}"), "smile, standing")
        # what the person chose stays, and the rest makes way
        self.assertEqual(one("sitting, smile, sad", keep=["sad"]), "sad, sitting")
        self.assertEqual(one("sitting, standing, waving, hand on hip", keep=["sitting", "standing", "waving", "hand on hip"]), "sitting, standing, waving, hand on hip")
        self.assertEqual([(x, y) for x, _, y in cohere.odd("sitting, red hair, standing, blue boots, waving, hand on hip")], [("standing", "sitting"), ("hand on hip", "waving")])
        # what is left out is known, with the reason
        self.assertEqual(fit("sitting, standing")[2], [("standing", "how they stand", "sitting")])
        # the clothes that the theme always has, and the others around them
        self.assertEqual(one("beige shirt, brown jacket, brown skirt, boots", "{prompt}, trench coat, fedora"), "beige shirt, brown skirt, boots")
        self.assertEqual(one("blue shirt, blue skirt, boots, smile", "{prompt}, (plate armor:1.3)"), "smile, boots")
        self.assertEqual(fit("blue shirt, blue skirt", "a, {prompt}, (plate armor:1.3), sword", ["blue shirt", "blue skirt"])[:2], ("blue shirt, blue skirt", "a, {prompt}, sword"))
        self.assertEqual(one("zz knight, red hair", "{prompt}, zz knight"), "red hair")
        self.assertEqual(one("boots, barefoot, blue dress"), "blue dress, boots")
        self.assertEqual(one("leather boots, brown boots, blue dress"), "blue dress, leather boots, brown boots")  # the same boots
        self.assertEqual(one("standing, boots, blue skirt", "(mermaid tail:1.4), {prompt}"), "")
        # in PG nobody wears only a skirt
        self.assertEqual(one("red hair, blue skirt"), "red hair, linen shirt, blue skirt")
        self.assertEqual(one("red hair, blue dress"), "red hair, blue dress")
        self.assertEqual(one("adult man, blue shorts"), "adult man, blue shorts")
        # the place: none on the white page, and with a background only that
        self.assertEqual(fit("red hair, city night", "1girl, beach, {prompt}, fantasy", scene="")[:2], ("red hair", "1girl, {prompt}, fantasy"))
        self.assertEqual(fit("red hair, sunlight, moonlight, forest", "beach, {prompt}", scene="old barn, night")[:2], ("red hair", "{prompt}"))
        self.assertEqual(fit("red hair, sitting, blue dress", scene="floating islands, running water")[0], "red hair, sitting, blue dress")  # that is not what the person does
        # nothing that the rating can't have, whatever list it comes from
        self.assertEqual(one("smile, topless, blue dress"), "smile, blue dress")
        # a picture of two can have two of everything
        two = "1boy, sitting, standing, waving, hand on hip"
        self.assertEqual(sorted(pick.words(one(two, "{prompt}", rating="nsfw++"))), sorted(pick.words(two)))
        # every picture has a pose and an expression that go with the rest, and a face that can be seen
        for i in range(30):
            got = cohere.settle("red hair, blue dress, sleeping, from behind", "1girl, solo, {prompt}", "fantasy", "sfw", ["sleeping"])[0]
            self.assertFalse(cohere.odd(got), got)
            got = cohere.settle("red hair, blue dress, from behind", "1girl, solo, {prompt}", "fantasy", "sfw")[0]
            self.assertTrue("looking back" in got and any("body" in cohere.says(x) for x in pick.words(got)) and any(cohere.FACE.match(x) or "mouth" in cohere.says(x) for x in pick.words(got)), got)

    def test_no_prompt_contradicts_itself(self):
        """Whatever a theme has in its lists: all of it at once goes in, and what comes out can be drawn"""
        for theme in list(rules.themes())[:12]:
            for rating in rules.ratings(theme):
                rows = [x for g in rules.groups(theme, rating, False).values() for x in g["terms"]]
                for seed in range(8):
                    random.Random(seed).shuffle(rows)
                    text, common, _ = cohere.settle(", ".join(rows[:60]), "1girl, solo, {prompt}, masterpiece", theme, rating, scene="")
                    self.assertFalse(cohere.odd(f"{text}, {common}", common, rating), (theme, rating, text))

    @mock.patch.object(rules, "LOUD", (1, 1.05, 1.1, 1.15, 1.2))
    def test_random_tags_get_a_random_influence(self):
        import wardrobe
        import wear
        force = lambda x: rules._heavy(x)[1]
        got = [x for i in range(40) for x in pick.words(rules.make("fantasy", "sfw", i)[1])]
        self.assertEqual({force(x) for x in got}, set(rules.LOUD))
        self.assertTrue(min(rules.LOUD) == 1 and max(rules.LOUD) == 1.2)
        self.assertEqual(rules.make("fantasy", "sfw", 7), rules.make("fantasy", "sfw", 7))
        for part in ("pose", "actions", "special"):
            self.assertGreater(len({force(x) for i in range(30) for x in pick.draw(part, "fantasy", "sfw", False, seed=i)}), 2)
        for i in range(20):  # a tag is there once, whatever its influence
            text = pick.with_face(pick.with_body(rules.make("fantasy", "sfw", i)[1], "fantasy", "sfw"), "fantasy", "sfw", False)
            names = [rules.same(x) for x in pick.words(text)]
            self.assertEqual(len(set(names)), len(names), text)
        self.change("fantasy", tops={"terms": {"zz shirt": 3}, "force": {"zz shirt": 1.35}}, outfits={"terms": {}}, bottoms={"terms": {"zz skirt": 3}})
        text = ", ".join(rules.make("fantasy", "sfw", i)[1] for i in range(20))
        self.assertIn("zz shirt:1.35)", text)  # the influence that was set in the theme stays
        self.assertNotIn("zz shirt", text.replace("zz shirt:1.35)", ""))
        for i in range(10):  # the look is saved with the character
            self.assertNotIn(":", pick.new_look("beach", False))
        self.assertNotIn(":", wardrobe.invent("beach", False, "3"))
        self.assertRegex(wear.colour(["(boots:1.1)"], "a|b")[0], r"^\([a-z]+ boots:1\.1\)$")
        self.assertEqual(wear.colour(["(boots:1.1)"], "a|b")[0], f"({wear.colour(['boots'], 'a|b')[0]}:1.1)")
        self.assertEqual(mix.join("red hair, smile", "coat, (red hair:1.1), (boots:1.2)"), "coat, red hair, smile, (boots:1.2)")

    def test_every_picture_has_an_expression(self):
        for theme, rating in (("fantasy", "sfw"), ("not there", "sfw")):
            self.assertTrue(pick.has_face(pick.with_face("red hair, standing", theme, rating, False), theme, rating))
        self.change("fantasy", faces={"on": False})
        self.assertTrue(pick.has_face(pick.with_face("red hair, standing", "fantasy", "sfw", False)))
        self.assertEqual(pick.with_face("red hair, (smile:1.1)", "fantasy", "sfw", False), "red hair, (smile:1.1)")  # the one that was chosen stays

    def test_two_tags_for_the_pose_at_most(self):
        for theme, man in (("fantasy", False), ("pirate", True)):
            for rating in store.ratings():
                for i in range(40):
                    got = rules.Draw(theme, rating, i, man).make()
                    self.assertLessEqual(len([x for k in rules.STANCE for x in got[k] if k != "faces"]), 2)
                    self.assertGreaterEqual(len(got["faces"]), 1)  # the expression comes on top, and is always there
                for i in range(15):
                    for many in (None, 1, 2, 6):
                        got = pick.draw("pose", theme, rating, man, seed=i, many=many)
                        self.assertTrue(len(got) <= min(3, max(2, many or 3)) and pick.has_face(", ".join(got), theme, rating))
                        self.assertLessEqual(len([x for x in got if not pick.has_face(x, theme, rating)]), 2)

    def test_hair_styles_of_a_theme(self):
        import pick
        for x, want in (("long hair", "length"), ("very short hair", "length"), ("blunt bangs", "fringe"), ("twin tails", "style"), ("(messy hair:1.2)", "style"), ("bob cut", "style"), ("ponytail", "style"),
                        ("wet hair", None), ("blonde hair", None), ("dark hair", None), ("pubic hair", None), ("hand in own hair", None), ("flower in hair", None), ("fox tail", None), ("low-cut dress", None)):
            self.assertEqual(rules.hair_part(x), want, x)
        raw = lambda hair: json.dumps({"theme": "zz hair", "ratings": {"PG": {"women": {"positive": "1girl, {prompt}", **hair}}}})
        got = rules._from_text(raw({"details": {"regularly": ["midriff", "(ponytail:1.2)"], "rarely": ["twin tails", "wet hair"], "rarely_percent": 2}}))["zz_hair"]["sfw"]["women"]["groups"]
        self.assertEqual((sorted(got["details"]["terms"]), got["hair"]["terms"], got["hair"]["force"]), (["midriff", "wet hair"], {"ponytail": 3, "twin tails": 1}, {"ponytail": 1.2}))  # they were in what is shown
        part = rules._from_text(raw({"hair": {"normal": ["very long hair", "twin tails"]}}))["zz_hair"]["sfw"]
        with mock.patch.object(rules, "of", lambda *a: part["women"]), mock.patch.object(rules, "ratings", lambda *a: ["sfw"]):
            got = {pick.hairdo("zz hair", False, "adult woman, red hair, short hair, bob cut, green eyes") for _ in range(40)}
            self.assertEqual({frozenset(pick.words(x)) for x in got}, {frozenset(("adult woman", "green eyes", "red hair", x, "twintails")) for x in ("short hair", "very long hair")})  # the only length of a theme is a hint
            for _ in range(20):
                look = pick.words(pick.complete("blue eyes", False, "zz hair"))
                self.assertTrue({"twintails", "blue eyes"} <= set(look) and sum(rules.hair_part(x) == "length" for x in look) == 1, look)
                self.assertEqual(len([x for x in look if rules.hair_part(x) == "style"]), 1, look)
                look = pick.words(pick.complete("short hair, hime cut", False, "zz hair"))  # what the person chose stays
                self.assertEqual([x for x in look if rules.hair_part(x)], ["short hair", "hime cut"])
        with mock.patch.object(rules, "of", lambda *a: rules._from_text(raw({}))["zz_hair"]["sfw"]["women"]), mock.patch.object(rules, "ratings", lambda *a: ["sfw"]):
            self.assertEqual(pick.hairdo("zz hair", False, "red hair, short hair"), "red hair, short hair")  # the theme says nothing about it

    def test_what_is_shown_comes_first(self):
        got = rules.look("fantasy", "sfw", False)
        self.assertEqual([g["key"] for g in got["groups"]][:3], ["details", "hair", "roles"])
        self.assertTrue(got["positive"] and "negative" not in got)

    def test_names_of_ratings(self):
        self.assertEqual([store.shown(x) for x in (*store.RATINGS, "cosy")], ["PG", "PG13", "R", "18+", "cosy"])
        self.assertEqual([store.inner(x) for x in ("pg", "PG-13", "R", "18+", "sfw", "cosy")], ["sfw", "nsfw", "nsfw+", "nsfw++", "sfw", "cosy"])


if __name__ == "__main__":
    unittest.main()
