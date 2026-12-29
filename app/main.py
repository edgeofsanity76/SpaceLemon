"""SpaceLemon Studio: design stickers, build sheets, fix a character on the sheet, export for Cricut."""
import asyncio
import base64
import ctypes
import io
import os
import socket
import subprocess
import sys
import time
from functools import lru_cache, partial, reduce

APP = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP)

from aiohttp import web  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

import animate  # noqa: E402
import vision  # noqa: E402
import care  # noqa: E402
import clips  # noqa: E402
import detail  # noqa: E402
import edit  # noqa: E402
import engine as eng  # noqa: E402
import example  # noqa: E402
import export as export_  # noqa: E402
import face  # noqa: E402
import find  # noqa: E402
import bio  # noqa: E402
import flags  # noqa: E402
import gaps  # noqa: E402
import prints  # noqa: E402
import published  # noqa: E402
import gpu  # noqa: E402
import heads  # noqa: E402
import loras  # noqa: E402
import mix
import older  # noqa: E402
import packs  # noqa: E402
import parts  # noqa: E402
import pick
import pose  # noqa: E402
import read  # noqa: E402
import rename as rename_  # noqa: E402
import renew  # noqa: E402
import rules  # noqa: E402
import sheets  # noqa: E402
import store  # noqa: E402
import card  # noqa: E402
import duo  # noqa: E402
import style  # noqa: E402
import upgrade  # noqa: E402
import wall  # noqa: E402
import wardrobe  # noqa: E402
import wear  # noqa: E402

PORT = int(os.environ.get("STUDIO_PORT") or 8170)  # another one only for trying things out
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
E = eng.Engine()
routes = web.RouteTableDef()


async def work(fn, *a):
    return await asyncio.get_running_loop().run_in_executor(None, partial(fn, *a))


THERE = lambda: True  # is the window still open?


@web.middleware
async def guard(request, handler):
    """Only this app's own window may use the app, no web page. Problems come back as plain text."""
    if request.host not in HOSTS or "Origin" in request.headers:
        return web.Response(status=403)
    if not THERE():  # the window was closed: a new one must not hold on to a server that is about to stop
        return web.Response(status=503)
    if request.method != "GET" and request.headers.get("X-Studio") != "1":
        return web.Response(status=403)
    try:
        return await handler(request)
    except store.Problem as e:
        return web.json_response({"problem": str(e)}, status=400)
    finally:
        if request.method != "GET":  # it may have changed the library
            store.library_changed()


def job(request):
    j = E.jobs.get(request.match_info["id"])
    if not j:
        raise store.Problem("That character is no longer waiting here.")
    return j


# ---------------------------------------------------------------- pages and pictures
@lru_cache(maxsize=3000)
def _thumb(path, stamp, size):
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((size, size))
        out = io.BytesIO()
        im.save(out, "PNG", compress_level=3)
        return out.getvalue()


def picture(data):
    return web.Response(body=data, content_type="image/png", headers={"Cache-Control": "no-cache"})


@routes.get("/img/thumb")
async def thumb(request):
    p = store.sticker_path(request.query["f"])
    return picture(await work(_thumb, p, os.path.getmtime(p), 240))


@routes.get("/img/head")
async def head(request):
    return web.FileResponse(await work(heads.head, request.query["f"]))


async def make_head(f):
    try:
        await work(heads.head, f)
    except (store.Problem, OSError, ValueError) as e:
        print("headshot", f, e)


async def upgrades():
    """Older libraries get the new way of keeping prompts, in the background."""
    try:
        await work(upgrade.everything, lambda: CLOSING)
    except Exception as e:  # the app works without it, and the next start tries again
        print("upgrade", type(e).__name__, e)


async def all_heads():
    """Makes the headshots that are still missing, quietly, when nothing is being drawn."""
    await asyncio.sleep(4)
    for x in await work(store.library):
        if x.get("head"):
            while E.live():
                await asyncio.sleep(2)
            await make_head(x["f"])
            await asyncio.sleep(.02)


@routes.get("/img/full")
async def full(request):
    return web.FileResponse(store.sticker_path(request.query["f"]))


@routes.get("/img/draft/{id}")
async def draft(request):
    return web.FileResponse(E.draft(job(request)))


@routes.get("/img/live/{id}")
async def live(request):
    n = E.frames.get(request.match_info["id"])
    return web.Response(body=n[2], content_type=n[1], headers={"Cache-Control": "no-store"}) if n else web.Response(status=404)


@routes.get("/img/cell")
async def cell(request):
    q = request.query
    p = sheets.LOGO if q.get("logo") else store.sticker_path(q["f"])
    return picture(await work(sheets.cell, p, min(30.0, max(1.0, float(q.get("h", 5)))), min(8.0, max(0.0, float(q.get("b", 3)))), min(60.0, max(1.0, float(q.get("w", 5.533)))), "#" + q.get("c", "ffffff"),
                              sheets.called({"sticker": q.get("f")}) if q.get("n") else "", bool(q.get("s"))))


# ---------------------------------------------------------------- state, library, prompts
@routes.get("/api/state")
async def state(request):
    show = ("id", "print", "bio", "status", "stage", "part", "old", "theme", "rating", "title", "seed", "mode", "sheet", "made", "error", "warn", "took", "phase", "batch", "kind", "rev", "step", "pose", "stand", "pose_own", "shape", "style", "duo", "group", "scene", "create", "light", "shot", "garment", "clothing", "extras", "intimate", "ref", "look", "prompt", "common", "negative", "negative_how", "negative_own", "model", "face_of", "w", "h", "quality", "seconds", "auto", "four", "chosen")
    s = store.settings()
    now = parts.NOW
    return web.json_response({"fetch": -1 if not now["busy"] else round(100 * now["done"] / max(1, now["total"])), "engine": E.message, "gpu": E.card, "ready": E.ready, "review": s["review"], "preview": s["preview"], "crop": s["crop"], "pose_weight": s["pose_weight"], "auto_pose": s["auto_pose"], "four": s["four"], "play": s["play"], "face": s["face"], "clothes": s["clothes"], "notify": s["notify"], "updates": s["updates"], "tags": s["tags"],
                              "paused": E.paused, "until": E.until or 0, "dressed": E.arrived, "left": sum(E.left(j) for j in E.live()), "saved": SAVED[-20:],
                              "jobs": [{**{k: j.get(k) for k in show}, "whole": bool(j.get("whole")), "held": bool(j.get("after")) and not j.get("prompt_id"), "retry": E.may_restart(j), "left": E.left(j), "place": E.place(j), "redo": E.may_redo(j), "better": E.may_follow(j), "redoing": (j.get("redo") or {}).get("part", 0), "own_face": bool(j.get("face_new")) and os.path.isfile(face.file(j, eng.INPUT)), "frame": E.frames.get(j["id"], (0,))[0]} for j in sorted(E.jobs.values(), key=lambda j: j["made"])]})


@routes.get("/api/models")
async def models(request):
    return web.json_response(await work(store.models))


@routes.post("/api/model")
async def set_model(request):
    """'' goes back to the standard model."""
    m = (await request.json()).get("model") or ""
    if m and m not in await work(store.models):
        raise store.Problem("That model was not found.")
    store.save_settings(own_model="" if m == store.DEFAULT_MODEL else m)
    return web.json_response({})


@routes.get("/api/advanced")
async def advanced(request):
    have = await work(store.models)
    return web.json_response({"cards": await work(gpu.cards, True), "gpu": store.settings()["gpu"], "gpu_used": E.card, "gpu_stopped": E.message == "Stopped", "use": await work(store.model), "standard": store.DEFAULT_MODEL, "own": store.settings()["own_model"], "found": store.model() in have, "models": have, "loras": await work(loras.load), "cfg": await work(store.cfg), "cfg_usual": store.usual_cfg()})


@routes.post("/api/gpu")
async def set_gpu(request):
    await E.use((await request.json()).get("id"))
    return web.json_response({})


# ---------------------------------------------------------------- the model files
@routes.get("/api/parts")
async def get_parts(request):
    return web.json_response(await work(parts.state))


@routes.post("/api/parts/download")
async def get_files(request):
    r = await request.json()
    await work(parts.download, r.get("ids"), r.get("agreed"))
    return web.json_response({})


@routes.post("/api/parts/pause")
async def pause_files(request):
    parts.pause()
    return web.json_response({})


@routes.post("/api/parts/adopt")
async def adopt_files(request):
    await work(parts.adopt, (await request.json()).get("path"))
    return web.json_response({})


@routes.post("/api/parts/open")
async def open_part(request):
    f = next((f for p in parts.LIST for f in p["files"] if f["to"] == request.query.get("to")), None)
    if not f:
        raise store.Problem("That file is not on the list.")
    d = os.path.dirname(parts.path(f))
    os.makedirs(d, exist_ok=True)
    os.startfile(d)
    return web.json_response({})


@routes.put("/api/loras")
async def set_loras(request):
    return web.json_response(await work(loras.save, await request.json()))


@routes.get("/api/wallpapers")
async def wallpapers(request):
    return web.json_response({"saved": await work(wall.saved), "scenes": await work(wall.offered), "shapes": [{"name": n, "sizes": [{"w": w, "h": h, "note": t} for w, h, t in s]} for n, s in wall.SIZES]})


@routes.post("/api/wallpapers")
async def make_wallpapers(request):
    r = await request.json()
    if r.get("into") == "scene":
        r["width"], r["height"] = wall.scene_size(r.get("shape"))
    return web.json_response({"jobs": await soon(r, await E.wallpaper(r))})


@routes.post("/api/wallpapers/remove")
async def remove_wallpaper(request):
    await work(wall.remove, (await request.json())["f"])
    return web.json_response({})


@routes.post("/api/wallpapers/show")
async def show_wallpaper(request):
    """Opens the folder, with one wallpaper selected when it is given."""
    f = (await request.json()).get("f")
    os.makedirs(wall.root(), exist_ok=True)
    if f and os.path.isfile(wall.path(f)):
        subprocess.Popen(["explorer", "/select,", wall.path(f)])
    else:
        os.startfile(wall.root())
    return web.json_response({})


@routes.get("/img/wall")
async def wall_picture(request):
    p = wall.path(request.query["f"])
    if not os.path.isfile(p):
        raise web.HTTPNotFound()
    if request.query.get("small"):
        return web.Response(body=await work(wall.thumb, p, os.path.getmtime(p)), content_type="image/jpeg", headers={"Cache-Control": "no-cache"})
    return web.FileResponse(p)


@routes.post("/api/option")
async def option(request):
    r = await request.json()
    if r.get("key") == "face" and (r.get("value") in face.LEVELS or r.get("value") == face.OFF):
        await work(partial(store.save_settings, face=r["value"]))
        return web.json_response({})
    if r.get("key") == "pose_weight":
        await work(partial(store.save_settings, pose_weight=round(min(1.1, max(.2, float(r.get("value") or .5))), 2)))
        return web.json_response({})
    if r.get("key") == "cfg":
        await work(store.save_cfg, r.get("kind"), r.get("value"))
        return web.json_response({})
    if r.get("key") not in ("review", "preview", "crop", "four", "clothes", "play", "notify", "updates", "auto_pose", "turn_detail"):
        raise store.Problem("Unknown setting.")
    store.save_settings(**{r["key"]: bool(r.get("value"))})
    return web.json_response({})


@routes.get("/api/negative")
async def get_negative(request):
    return web.json_response({"text": await work(store.negative), "standard": store.NEGATIVE})


@routes.post("/api/negative")
async def set_negative(request):
    await work(store.save_negative, (await request.json()).get("text"))
    return web.json_response({"text": await work(store.negative), "standard": store.NEGATIVE})


@routes.get("/api/setup")
async def setup(request):
    """What the screens need once at the start."""
    s = await work(store.settings)
    return web.json_response({"develop": published.here(), "ratings": await work(store.ratings), "template": s["template"], "standard": store.TEMPLATE, "template_man": s["template_man"], "standard_man": store.TEMPLATE_MAN, "theme_template": s["theme_template"], "theme_standard": store.THEME_TEMPLATE, "scenes": await work(wall.offered),
                              "sizes": [{"name": k, "w": w, "h": h, "note": sheets.cricut_note({"name": k})} for k, (w, h) in sheets.SIZES.items()]})


@routes.get("/api/ratings")
async def get_ratings(request):
    return web.json_response({"ratings": await work(store.ratings)})


@routes.post("/api/template")
async def template(request):
    r = await request.json()
    t, theme = str(r.get("text") or "").strip()[:4000], bool(r.get("theme"))
    if not t:
        raise store.Problem("The template is empty.")
    if store.YOUNG.search(store.booru(t)):
        raise store.Problem("The template has a word for a child or teenager. These characters are adults only, so take it out.")
    await work(partial(store.save_settings, **{"theme_template" if theme else "template_man" if r.get("man") else "template": t}))
    return web.json_response({"template": t})


@routes.get("/api/name")
async def name(request):
    q, names = request.query, []
    for _ in range(max(1, min(100, int(q.get("n") or 1)))):
        names.append(await work(store.random_name, names, q.get("man") == "1", q.get("theme", ""), q.get("home", "")))
    return web.json_response({"name": names[0], "names": names})


@routes.get("/api/tags")
async def tags(request):
    return web.json_response(await work(store.tags, request.query.get("q", "")))


@routes.get("/api/folders")
async def folders(request):
    count = lambda d: sum(f.lower().endswith((".safetensors", ".ckpt", ".pt", ".pth", ".onnx")) for _, _, fs in os.walk(d) for f in fs)
    return web.json_response([{"name": n, "path": d, "about": a, "files": await work(count, d)} for n, d, a in await work(store.folders)])


@routes.post("/api/folders/{i}/open")
async def open_models(request):
    f = await work(store.folders)
    i = int(request.match_info["i"]) if request.match_info["i"].isdigit() else -1
    if not 0 <= i < len(f):
        raise store.Problem("Folder not found.")
    os.makedirs(f[i][1], exist_ok=True)
    os.startfile(f[i][1])
    return web.json_response({})


@routes.get("/api/libraries")
async def libraries(request):
    return web.json_response(await work(store.library_list))


@routes.post("/api/libraries")
async def add_library(request):
    r = await request.json()
    i = await work(store.add_library, r.get("name"), r.get("path") or "", r.get("people") or "")
    if r.get("path"):  # a folder that was there already may have older pictures
        LATER.append(asyncio.create_task(upgrades()))
    return web.json_response({"id": i})


@routes.post("/api/libraries/open")
async def open_library(request):
    if E.live() or E.preparing:
        raise store.Problem("Pictures are still being made. Open another library when they are ready, or press Stop all.")
    await work(store.open_library, (await request.json()).get("id"))
    return web.json_response({})


@routes.post("/api/libraries/rename")
async def rename_library(request):
    r = await request.json()
    await work(store.rename_library, r.get("id"), r.get("name"))
    return web.json_response({})


@routes.post("/api/libraries/people")
async def library_people(request):
    r = await request.json()
    await work(store.set_people, r.get("id"), r.get("people") or "")
    return web.json_response({})


@routes.post("/api/libraries/delete")
async def delete_library(request):
    """r: id, pictures (true: its pictures go as well)"""
    r = await request.json()
    if E.live() or E.preparing:
        raise store.Problem("Pictures are still being made. Delete a library when they are ready, or press Stop all.")
    return web.json_response({"left": await work(store.delete_library, r.get("id"), r.get("pictures") is True)})


@routes.post("/api/libraries/folder")
async def library_folder(request):
    x = await work(store.library_of, (await request.json()).get("id"))
    if not os.path.isdir(x["path"]):
        raise store.Problem("That folder was not found.")
    os.startfile(x["path"])
    return web.json_response({})


@routes.get("/api/library")
async def library(request):
    return web.json_response(await work(store.library))


@routes.get("/api/library/find")
async def find_pictures(request):
    return web.json_response(await work(find.pictures, request.query.get("tags", "")))


@routes.get("/api/library/tags")
async def library_tags(request):
    return web.json_response(await work(find.tags, request.query.get("q", "")))


@routes.get("/api/prompt")
async def prompt(request):
    return web.json_response(await work(store.prompt_of, request.query["f"]))


def full_of(rel):
    """The full prompt of a picture in the library."""
    if got := store.sent_of(rel):
        return {**{k: str(got.get(k) or "") for k in ("prompt", "negative", "second")}, "exact": True}
    p = store.prompt_of(rel)
    if not p["prompt"] or p.get("source") != "picture":
        raise store.Problem("No prompt was kept with this picture.")
    full, neg = wall.behind(p["prompt"], p["common"], p["negative"], p.get("scene"), p.get("light") or "", p.get("shot") or "full", rel.split("/")[1] if rel.count("/") > 1 else "")
    return {**eng.worked_out(full, neg, p.get("style"), p.get("shot", "full") != "full" or bool(p.get("duo") or p.get("group"))), "exact": False}


@routes.get("/api/asked")
async def asked(request):
    """What the model was told, to check it: of a drawing that is waiting (job) or of a picture in the library (f). Only where the app is made."""
    if not published.here():
        raise store.Problem("The prompt of a picture is not shown.")
    if n := request.query.get("job"):
        j = E.jobs.get(n)
        if not j:
            raise store.Problem("This picture is not here any more.")
        got = await work(E.asked, j)
    else:
        got = await work(full_of, request.query["f"])
    return web.json_response({**got, "yours": got["negative"].endswith(store.AGE_NEGATIVE)})  # nothing but those words was added


@routes.post("/api/heat")
async def heat_of(request):
    """Where on a picture each tag of its full prompt has its influence. r: job or f, and tags, the prompt cut up by the window"""
    if not published.here():
        raise store.Problem("The prompt of a picture is not shown.")
    r = await request.json()
    tags = [str(x) for x in r.get("tags") or []][:200]
    if r.get("job"):
        j = E.jobs.get(r["job"])
        if not j or not os.path.isfile(E.draft(j)):
            raise store.Problem("This picture is not here any more.")
        path, text, model, rows = E.draft(j), (await work(E.asked, j))["prompt"], j.get("model"), j.get("loras")
    else:
        p, text = await work(store.prompt_of, r["f"]), (await work(full_of, r["f"]))["prompt"]
        path, model, rows = store.sticker_path(r["f"]), p.get("model"), p.get("loras")
    have = {x["file"] for x in rows or []} <= set(await work(loras.files))  # a LoRA can be gone by now
    return web.json_response(await E.heat(path, text, tags, model if model in await work(store.models) else await work(store.model), rows if have else []))


@routes.get("/api/themes")
async def themes(request):
    """The themes, each with the ratings it can be drawn in."""
    return web.json_response([{"name": t, "ratings": list(x)} for t, x in (await work(rules.themes)).items()])


@routes.get("/api/people")
async def people(request):
    return web.json_response([{k: p[k] for k in ("name", "theme", "job", "man")} for p in (await work(lambda: store.people_of(store.current()))).values()])


@routes.post("/api/people/rename")
async def rename_person(request):
    """Another name for a character, in every library."""
    r = await request.json()
    old = str(r.get("name") or "")
    if E.preparing or any(store._plain(str(j.get("title") or "")) == store._plain(old) or j.get("kind") == "wall" for j in E.live()):
        raise store.Problem(f"Pictures of {old} are being made right now. Change the name when they are ready.")
    name, places, made = await work(rename_.rename, old, r.get("new"))
    for j in E.jobs.values():
        if rename_.draft(j, old, name, places, made):
            E.keep_note(j)
    here = places.get(store.current()["id"], {})
    return web.json_response({"name": name, "moved": [{"f": a, "now": b} for a, b in here.items() if a != b]})


# ---------------------------------------------------------------- the prompt editor: the themes and their ratings
@routes.get("/api/rules")
async def all_rules(request):
    return web.json_response(await work(rules.listing))


@routes.get("/api/rules/one")
async def one_rules(request):
    q = request.query
    return web.json_response(await work(rules.look, q.get("theme", ""), q.get("rating", ""), q.get("man") == "1"))


@routes.get("/api/rules/shares")
async def rule_shares(request):
    """In how many of 100 pictures each word of a theme and rating is."""
    q = request.query
    words, columns = await work(rules.shares, q.get("theme", ""), q.get("rating", ""), q.get("man") == "1")
    return web.json_response({"shares": words, "columns": columns})


@routes.get("/api/rules/file")
async def rules_file(request):
    """Themes as JSON. name, any number of times: only these"""
    return web.json_response({"text": await work(rules.as_text, request.query.getall("name", None))})


@routes.post("/api/rules/file")
async def take_rules_file(request):
    """Themes from a file. go: take them over, not only say what would change. remove: other themes that go away then"""
    r = await request.json()
    return web.json_response(await work(rules.from_text, r.get("text"), bool(r.get("go")), [str(x) for x in r.get("remove") or []]))


@routes.post("/api/rules/{what}")
async def change_rules(request):
    r, what = await request.json(), request.match_info["what"]
    theme, rating, name = (str(r.get(k) or "") for k in ("theme", "rating", "name"))
    if what == "save":
        await work(partial(rules.save, theme, rating, bool(r.get("man")), r.get("groups"), r.get("positive")))
    elif what == "new":
        name = await work(rules.new, name, theme)
    elif what == "remove":
        await work(rules.remove, theme)
    elif what == "rating":
        name = await work(rules.add_rating, theme, name, str(r.get("like_theme") or theme), str(r.get("like") or ""))
    elif what == "unrate":
        await work(rules.remove_rating, theme, rating)
    else:
        raise web.HTTPNotFound()
    return web.json_response({"name": name})


@routes.post("/api/pieces")
async def pieces(request):
    """A whole prompt in pieces: look, clothes, pose, actions and special."""
    r = await request.json()
    worn = (await work(wardrobe.find, r["garment"]))["words"] if r.get("garment") else ""
    return web.json_response(await work(pick.cut, r.get("text"), r.get("theme") or "", r.get("rating") or "", worn, str(r.get("name") or "")))


@routes.post("/api/pieces/worn")
async def worn_together(request):
    """What is worn when the chosen clothes and those of the theme go together."""
    r = await request.json()
    def all_():
        mine = {x.lower() for x in pick.words(r.get("mine"))}
        return [x for x in pick.words(pick.put_on(str(r.get("text") or ""), r.get("mine"), r.get("theme") or "", r.get("rating") or "", bool(r.get("man")))) if x.lower() in mine or pick.sort(x) == "clothes"]
    return web.json_response({"names": await work(all_)})


@routes.post("/api/pieces/fits")
async def fitting(request):
    """Which of these tags belong in this box, and where the others do."""
    r = await request.json()
    return web.json_response(await work(pick.sift, str(r.get("part") or ""), r.get("text"), r.get("theme") or "", r.get("rating") or ""))


@routes.post("/api/pieces/random")
async def random_piece(request):
    """Tags for one piece at random, that fit the theme and rating."""
    r = await request.json()
    return web.json_response({"names": await work(pick.draw, r.get("part"), r.get("theme") or "", r.get("rating") or "", bool(r.get("man")), r.get("now") or "", r.get("others") or "", None, r.get("many"))})


@routes.get("/api/choices")
async def choices(request):
    """The tags to choose from, in groups, for every piece."""
    q = request.query
    return web.json_response(await work(pick.groups, q.get("theme", ""), q.get("rating", ""), q.get("man") == "1"))


@routes.get("/api/choices/find")
async def find_choice(request):
    return web.json_response(await work(pick.find, request.query.get("part", ""), request.query.get("q", "")))


@routes.get("/api/random-look")
async def random_look(request):
    """A random look for a new character: hair, eyes, skin and build. No clothes. share: tags for several characters instead."""
    if share := request.query.get("share"):
        return web.json_response({"names": pick.together(share, request.query.get("man") == "1", request.query.get("now", ""))})
    q = request.query
    look = await work(pick.new_look, q.get("theme", ""), q.get("man") == "1")
    tone = await work(partial(bio.tone, q.get("name", ""), q.get("theme", ""), q.get("home", ""), pick.skin(look)))
    return web.json_response({"look": pick.in_tone(look, tone), "tone": tone})


@routes.get("/api/skin")
async def skin_tone(request):
    """The skin tone that was made up (now), or another one when it is not often seen where the new character lives."""
    q = request.query
    return web.json_response({"tone": await work(partial(bio.tone, q.get("name", ""), q.get("theme", ""), q.get("home", ""), q.get("now", "")))})


@routes.get("/api/flag")
async def flag_of(request):
    """The flag of the country in a home such as "Kyoto, Japan". Nothing when it is not known."""
    im = await work(flags.flag, request.query.get("home", ""), 48)
    if im is None:
        return web.Response(status=204)
    out = io.BytesIO()
    im.save(out, "PNG")
    return web.Response(body=out.getvalue(), content_type="image/png")


@routes.get("/api/bio")
async def get_bio(request):
    """Who the character in this picture is."""
    return web.json_response(await work(bio_of, request.query["f"]))


def bio_of(f):
    x = next((x for x in store.library() if x["f"] == f), None)
    if not x:
        raise store.Problem("This picture is not in Characters any more.")
    p = "" if x["name"] in mix.data().people else store.prompt_of(f).get("prompt") or ""
    b = bio.of(x["name"], pick.look(p), x["theme"], store.man(p))
    return {"name": x["name"], "bio": b, "lines": [" ".join((a + ":", v)) for a, v in bio.lines(b)]}


@routes.post("/api/bio")
async def set_bio(request):
    r = await request.json()
    await work(bio.keep, str(r.get("name") or ""), r.get("bio"))
    return web.json_response(await work(bio_of, r["f"]))


@routes.post("/api/bio/random")
async def random_bio(request):
    r = await request.json()
    name = str(r.get("name") or "")
    p = mix.data().people.get(name) or {}  # somebody who is there already
    return web.json_response(await work(partial(bio.invent, str(p.get("look") or r.get("look") or ""), str(p.get("theme") or r.get("theme") or ""), bool(p.get("man", r.get("man"))), name=name)))


@routes.post("/api/look-of")
async def look_of(request):
    return web.json_response({"look": await work(mix.look_of, (await request.json()).get("text"))})


@routes.get("/api/mix")
async def mixed(request):
    """The prompt of a character in a theme and a rating."""
    q = request.query
    out, fresh = await work(E.mixed, q.get("name", ""), q.get("theme", ""), q.get("rating", "sfw"), q.get("outfit", ""), q.get("text", ""), q.get("whole") == "1", q.get("garment", ""), q.get("called", ""))
    if fresh:  # a new outfit, that the person sees now: Another gives other tags
        rules.use(await work(rules.stood, fresh, q.get("theme", ""), q.get("rating", "sfw")))
    out["intimate"] = ", ".join(await work(mix.intimate, q["name"])) if q.get("name") else ""
    out["locked"] = bool(q.get("name")) and await work(pick.locked, q["name"])
    return web.json_response(out)


@routes.post("/api/face")
async def choose_face(request):
    f = (await request.json()).get("f")
    on = await work(face.choose, f)
    return web.json_response({"on": on})


@routes.get("/img/face/{id}")
async def face_first(request):
    f = face.file(job(request), eng.INPUT)
    if not os.path.isfile(f):
        raise web.HTTPNotFound()
    return web.FileResponse(f, headers={"Cache-Control": "no-cache"})


@routes.post("/api/favourite")
async def favourite(request):
    r = await request.json()
    await work(store.set_favourite, r.get("files"), r.get("person"), bool(r.get("on")))
    return web.json_response({})


@routes.post("/api/rating")
async def set_rating(request):
    """Pictures of the library get another rating. A picture on a sheet stays: a sheet has one rating."""
    r = await request.json()
    moved, left = [], []
    for f in list(dict.fromkeys(r.get("files") or [])):
        used = await work(sheets.users_of, f)
        if used:
            left.append(f"{f.split('/')[1].replace('_', ' ') if '/' in f else f} (on {used[0]})")
            continue
        new = await work(store.set_rating, f, r.get("rating"))
        for j in E.jobs.values():
            for k in ("old", "face_of"):
                if j.get(k) == f:
                    j[k] = new
        if new != f:
            moved.append({"f": f, "now": new})
    if left and not moved:
        raise store.Problem("A character sheet has one rating, so pictures on a sheet stay as they are: " + ", ".join(left[:3]) + ". Take them off the sheet first.")
    return web.json_response({"moved": moved, "left": left})


# ---------------------------------------------------------------- clothes by themselves, and reference pictures
@routes.get("/api/wardrobe")
async def clothes_kept(request):
    return web.json_response(await work(wardrobe.rows))


@routes.get("/api/wardrobe/invent")
async def clothes_invent(request):
    q = request.query
    return web.json_response({"words": await work(wardrobe.invent, q.get("theme", ""), q.get("man") == "1", q.get("seed", "1")[:20])})


@routes.post("/api/wardrobe/wear")
async def wear_garment(request):
    """A prompt in a saved outfit. was: the outfit it had."""
    r = await request.json()
    was = next((x["words"] for x in await work(wardrobe.rows) if x["id"] == r.get("was")), "")
    return web.json_response({"words": wardrobe.put_on(str(r.get("text") or ""), (await work(wardrobe.find, r.get("id")))["words"], was)})


@routes.post("/api/wardrobe/{what:make|change|remove}")
async def clothes_do(request):
    r, what = await request.json(), request.match_info["what"]
    if what == "make":
        return web.json_response({"jobs": await soon(r, await E.make_clothes(r))})
    if what == "change":
        return web.json_response(await work(wardrobe.change, r.get("id"), r.get("name"), r.get("words")))
    await work(wardrobe.remove, r.get("id"))
    return web.json_response({})


@routes.post("/api/reference")
async def reference(request):
    return web.json_response(await work(wardrobe.take, await request.json()))


@routes.post("/api/reference/tags")
async def reference_tags(request):
    """What is in a reference picture, as tags for the form. ready false: the model that reads pictures is not there yet."""
    r = await request.json()
    path = wardrobe.seen(r.get("id"))
    if not os.path.isfile(path):
        raise store.Problem("The reference picture is not there any more. Choose it again.")
    got = await work(read.tags, path, str(r.get("f") or ""), str(r.get("rating") or ""))
    return web.json_response({"ready": got is not None, **(got or {})})


@routes.get("/img/{what:wardrobe|reference}/{id}")
async def clothes_picture(request):
    f = (wardrobe.path if request.match_info["what"] == "wardrobe" else wardrobe.seen)(request.match_info["id"])
    if not os.path.isfile(f):
        raise web.HTTPNotFound()
    return web.FileResponse(f, headers={"Cache-Control": "no-cache"})


@routes.post("/api/clothes")
async def choose_clothes(request):
    return web.json_response({"on": await work(wear.choose, (await request.json()).get("f"))})


@routes.post("/api/remove")
async def remove(request):
    f = (await request.json())["f"]
    used = await work(sheets.users_of, f)
    if used:
        raise store.Problem("This character is on a sheet (" + ", ".join(used[:3]) + "). Replace it there first.")
    return web.json_response({"kept": await work(store.remove, f)})


@routes.post("/api/delete")
async def delete_pictures(request):
    """Pictures, or a character with everything they have in the open library"""
    r = await request.json()
    who = str(r.get("person") or "")
    if who and (E.preparing or any(store._plain(str(j.get("title") or "")) == store._plain(who) for j in E.live())):
        raise store.Problem(f"Pictures of {who} are being made right now. Delete the character when they are ready, or stop them first.")
    return web.json_response(await work(care.delete, r.get("files") or [], who, bool(r.get("off_sheets")), bool(r.get("good"))))


@routes.post("/api/delete/undo")
async def undo_delete(request):
    r = await request.json()
    await work(care.undo_delete, r.get("kept") or [], str(r.get("person") or ""))
    return web.json_response({})


# ---------------------------------------------------------------- removed pictures, collections, backup, storage, new versions
@routes.get("/api/removed")
async def removed(request):
    return web.json_response(await work(care.removed))


@routes.get("/img/removed")
async def removed_picture(request):
    p = await work(care.removed_path, request.query["f"])
    if p.lower().endswith(".webp"):
        return picture(await work(_still, p))
    return picture(await work(_thumb, p, os.path.getmtime(p), 240)) if request.query.get("small") else web.FileResponse(p)


def _still(p):
    with Image.open(p) as im:
        im = im.convert("RGBA")
    im.thumbnail((240, 240), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


@routes.post("/api/removed/back")
async def removed_back(request):
    return web.json_response({"files": await work(care.put_back, (await request.json()).get("files") or [])})


@routes.post("/api/removed/wipe")
async def removed_wipe(request):
    return web.json_response({"n": await work(care.wipe, (await request.json()).get("files") or [])})


@routes.get("/api/collections")
async def collections(request):
    return web.json_response([{"name": k, "files": v} for k, v in (await work(care.collections)).items()])


@routes.post("/api/collections")
async def collect(request):
    """r: name, and files to put in or (on = false) take out; or rename; or drop."""
    r = await request.json()
    if r.get("drop"):
        await work(care.drop_collection, r.get("name"))
        return web.json_response({"name": ""})
    if r.get("rename"):
        return web.json_response({"name": await work(care.rename_collection, r.get("name"), r["rename"])})
    return web.json_response({"name": await work(care.collect, r.get("name"), r.get("files") or [], r.get("on") is not False)})


@routes.get("/api/backup")
async def backup_state(request):
    s = await work(store.settings)
    return web.json_response({**care.NOW, "folder": s["backup"], "at": s["backup_at"]})


@routes.post("/api/backup")
async def backup(request):
    """r: folder, what = look, back (what is missing here) or nothing (a backup); small = also prompts, sheets and settings."""
    r = await request.json()
    if r.get("what") == "look":
        return web.json_response(await work(care.look, r.get("folder")))
    await work(care._place, r.get("folder"))  # a wrong folder is said at once
    if care.NOW["busy"]:
        raise store.Problem("A backup is already running.")
    asyncio.create_task(work(care.bring_back, r.get("folder"), bool(r.get("small"))) if r.get("what") == "back" else work(care.backup, r.get("folder")))
    await asyncio.sleep(.2)
    return web.json_response({})


@routes.get("/api/storage")
async def storage(request):
    return web.json_response(await work(care.storage))


@routes.post("/api/storage/clear")
async def storage_clear(request):
    return web.json_response({"freed": await work(care.clear, str((await request.json()).get("id") or ""))})


@routes.get("/api/update")
async def update_look(request):
    return web.json_response(renew.NOW if request.query.get("now") else await work(renew.newest))


@routes.post("/api/update")
async def update(request):
    if E.live() or care.NOW["busy"] or parts.NOW["busy"]:
        raise store.Problem("Wait until everything is finished, then update.")
    return web.json_response({"version": await work(renew.update)})


@routes.post("/api/queue")
async def queue(request):
    """r: next (ids: these go before the rest), order (ids), paused, until (seconds since 1970: goes on by itself then)"""
    r = await request.json()
    if r.get("next"):
        await E.first(r["next"])
    if "order" in r or "paused" in r:
        await E.arrange([str(x) for x in r.get("order") or []], bool(r["paused"]) if "paused" in r else None)
    if E.paused:
        E.until = float(r["until"]) if r.get("until") else None
    return web.json_response({})


@routes.post("/api/restore")
async def restore(request):
    r = await request.json()
    await work(store.restore, r["kept"], r["f"])
    return web.json_response({})


@routes.post("/api/library/undo")
async def undo_overwrite(request):
    """The old picture takes its place again, and the one that took it goes to the removed pictures."""
    r = await request.json()
    await work(store.restore, r["kept"], r["old"])
    await work(sheets.swap_all, r["f"], r["old"])
    await work(store.moved, r["f"], r["old"])
    return web.json_response({"kept": await work(store.remove, r["f"])})


# ---------------------------------------------------------------- making stickers
@routes.get("/api/card")
async def card_words(request):
    """The words a card starts with. For a card that is there already: the words it has."""
    j = E.jobs.get(request.query.get("id") or "")
    return web.json_response(j["said"] if j else await work(card.start, request.query["f"]))


@routes.post("/api/card")
async def make_card(request):
    """A new card, or other words on one that is there."""
    r = await request.json()
    j = E.jobs.get(r.get("id") or "")
    if not r.get("id"):
        return web.json_response({"jobs": await E.make_card(r)})
    if not j or j.get("kind") != "card" or j["status"] != "done":
        raise store.Problem("This card is not here any more.")
    j["said"] = card.words(r)
    await work(card.compose, j, os.path.join(eng.DRAFTS, j["id"]))
    j["rev"] = (j.get("rev") or 0) + 1
    E.keep_note(j)
    return web.json_response({"jobs": [j["id"]]})


@routes.get("/api/prints")
async def get_prints(request):
    return web.json_response(await work(lambda: {k: prints.show(v) for k, v in prints._all().items()}))


@routes.get("/img/print/{kind}/{i}")
async def print_card(request):
    q, m = request.query, request.match_info
    return web.Response(body=await work(prints.image, m["kind"], int(m["i"]), int(q.get("w", 300)), q.get("v", "")), content_type="image/png", headers={"Cache-Control": "no-cache"})


async def undress(kind, cards=None):
    """Stops drawing costumes: for these cards, or for all of them. The cards show what they had."""
    HALTED[kind] = HALTED.get(kind, 0) + (cards is None)
    for j in [j for j in E.jobs.values() if (j.get("print") or {}).get("kind") == kind and (cards is None or j["print"]["i"] in cards)]:
        await E.cancel(j)
        await work(E.forget, j)


HALTED = {}  # kind -> how often its drawing was stopped


@routes.post("/api/prints/{kind}")
async def make_prints(request):
    """Puts a deck, a set or a calendar together from the saved pictures. Nothing is drawn yet: see draw_prints"""
    r, kind = await request.json(), request.match_info["kind"]
    plan = await work(prints.deal, kind, r)
    await undress(kind)
    return web.json_response(await work(prints.show, plan))


@routes.post("/api/prints/{kind}/change")
async def change_prints(request):
    """r: i with f, rare or nothing (somebody else); or name, paper, back, year, wide"""
    r, kind = await request.json(), request.match_info["kind"]
    await work(prints.change, kind, r)
    if r.get("i") is not None and not r.get("rare"):
        await undress(kind, [int(r["i"])])
    return web.json_response(await work(prints.show, await work(prints.get, kind)))


@routes.post("/api/prints/{kind}/draw")
async def draw_prints(request):
    """Draws the costume of one card (i), or all that are not there yet. scene: the background of the costumes"""
    r, kind = await request.json(), request.match_info["kind"]
    E.need_ready()
    if r.get("scene") is not None:
        await work(prints.behind, kind, r["scene"])
    slots = (await work(prints.get, kind))["slots"]
    busy = {j["print"]["i"] for j in E.live() if (j.get("print") or {}).get("kind") == kind}
    todo = [int(r["i"])] if r.get("i") is not None else [i for i, s in enumerate(slots) if s.get("costume") and not s.get("art") and i not in busy]
    if not all(0 <= i < len(slots) and slots[i].get("costume") for i in todo):
        raise store.Problem("This card has no costume to draw.")
    await undress(kind, todo)
    turn, stops, made = HALTED.get(kind, 0), E.stops, []
    for i in todo:
        if (HALTED.get(kind, 0), E.stops) != (turn, stops):  # stopped meanwhile
            break
        made += await E.generate(await work(prints.costume, kind, i))
    if (HALTED.get(kind, 0), E.stops) != (turn, stops):  # also the one that was just being sent
        await undress(kind, todo)
    return web.json_response({"jobs": made})


@routes.post("/api/prints/{kind}/stop")
async def stop_prints(request):
    """r: i, or nothing for every card"""
    r = await request.json()
    await undress(request.match_info["kind"], None if r.get("i") is None else [int(r["i"])])
    return web.json_response({})


@routes.get("/api/prints/{kind}/made/{how}")
async def made_prints(request):
    return web.json_response(await work(prints.made, request.match_info["kind"], request.match_info["how"]))


@routes.post("/api/prints/{kind}/save")
async def save_prints(request):
    return web.json_response(await work(prints.save, request.match_info["kind"]))


@routes.post("/api/prints/{kind}/cricut")
async def cut_prints(request):
    return web.json_response(await work(prints.cricut, request.match_info["kind"]))


@routes.get("/api/prints-pdf")
async def pdf_choice(request):
    return web.json_response(store.settings().get("cards_pdf") or {"sheet": "cricut", "backs": "each"})


@routes.post("/api/prints/{kind}/pdf")
async def pdf_prints(request):
    return web.json_response(await work(prints.pdf, request.match_info["kind"], await request.json()))


@routes.post("/api/prints/{kind}/backs")
async def line_up(request):
    return web.json_response(await work(prints.line_up, request.match_info["kind"], await request.json()))


@routes.post("/api/prints-folder")
async def open_prints(request):
    r = await request.json()
    os.startfile(await work(prints.paper, r["file"]) if r.get("file") else await work(prints.folder, r.get("folder")))
    return web.json_response({})


@routes.post("/api/card/show")
async def show_card(request):
    p = os.path.join(card.TO, os.path.basename(str((await request.json()).get("card") or "")))
    subprocess.Popen(["explorer", "/select,", p] if os.path.isfile(p) else ["explorer", card.TO if os.path.isdir(card.TO) else store.HOME])
    return web.json_response({})


@routes.post("/api/dress")
async def dress_picture(request):
    """The same picture in another outfit."""
    E.preparing += 1
    try:
        return web.json_response({"jobs": await E.dress(await request.json())})
    finally:
        E.preparing -= 1


@routes.get("/api/together")
async def together(request):
    """What two characters can do together."""
    return web.json_response([{"name": a, "prompt": b} for a, b in duo.DO])


@routes.get("/api/styles")
async def styles(request):
    return web.json_response(style.rows())


@routes.get("/img/style/{id}")
async def style_picture(request):
    return web.FileResponse(os.path.join(style.PICTURES, (style.known(request.match_info["id"]) or "none") + ".jpg"), headers={"Cache-Control": "max-age=3600"})


async def soon(r, made):
    """New pictures wait their turn, or go before everything that waits already (next)."""
    if r.get("next"):
        await E.first(made)
    return made


@routes.post("/api/generate")
async def generate(request):
    E.preparing += 1  # no other library is opened meanwhile
    try:
        r = await request.json()
        return web.json_response({"jobs": await soon(r, await E.generate(r))})
    finally:
        E.preparing -= 1


@routes.get("/api/animations")
async def animations(request):
    """What each rating adds, and whether the model that looks at pictures is here."""
    return web.json_response({"items": await work(animate.presets), "adds": {r: await work(animate.adds, r) for r in await work(store.known)}})


@routes.post("/api/animations")
async def save_animation_preset(request):
    r = await request.json()
    return web.json_response({"name": await work(animate.add_preset, r.get("name"), r.get("text"), r.get("ratings"))})


@routes.post("/api/animations/look")
async def look_animation(request):
    """An idea for what happens next, from the picture itself."""
    r = await request.json()
    return web.json_response(await E.look(r["f"], r))


@routes.get("/api/ideas")
async def get_ideas(request):
    return web.json_response(await work(vision.info))


@routes.post("/api/ideas")
async def set_ideas(request):
    """Which model looks at pictures, and what may happen for each rating."""
    return web.json_response(await work(vision.keep, await request.json()))


@routes.post("/api/animate")
async def animate_(request):
    E.preparing += 1
    try:
        r = await request.json()
        for k, v in (r.get("adds") or {}).items():
            await work(animate.set_adds, k, v)
        return web.json_response({"jobs": await E.animate(r)})
    finally:
        E.preparing -= 1


@routes.post("/api/animate/remove")
async def animate_remove(request):
    return web.json_response({"kept": await work(animate.drop, (await request.json()).get("f"))})


@routes.post("/api/jobs/{id}/redo")
async def redo(request):
    """One movement of an animation again."""
    await E.redo(job(request), await request.json())
    return web.json_response({})


@routes.post("/api/jobs/{id}/better")
async def better(request):
    return web.json_response({"jobs": [await E.better(job(request), (await request.json()).get("quality"))]})


@routes.post("/api/clip")
async def clip(request):
    """An animation as MP4 or GIF. r: f (a picture of the library) or job, and what clips.run() needs."""
    r = await request.json()
    if r.get("job"):
        j = E.jobs.get(r["job"])
        if not j or j["status"] != "done":
            raise store.Problem("That animation is no longer waiting here.")
        p, name = E.draft(j), j["title"]
    else:
        p, name = animate.beside(store.sticker_path(r.get("f") or "")), next((x["name"] for x in await work(store.library) if x["f"] == r.get("f")), "animation")
    if not os.path.isfile(p):
        raise store.Problem("This picture has no animation.")
    return web.json_response({"folder": await work(clips.run, p, name, r)})


@routes.get("/api/strip")
async def strip(request):
    """Where the drawings of an animation are: of a picture (f), or one that was just made (job)."""
    q = request.query
    if q.get("job"):
        if q["job"] not in E.jobs:
            raise store.Problem("That animation is no longer waiting here.")
        p = E.draft(E.jobs[q["job"]])
    else:
        p = animate.beside(store.sticker_path(q["f"]))
    if not os.path.isfile(p):
        raise store.Problem("This picture has no animation.")
    return web.json_response(await work(animate.strip, p, "head" if q.get("h") == "head" else min(1600, max(80, int(q.get("h") or 200)))))


@routes.get("/img/strip/{key}")
async def strip_picture(request):
    k = request.match_info["key"]
    p = os.path.join(animate.STRIPS, k + ".png")
    return web.FileResponse(p) if k.isalnum() and os.path.isfile(p) else web.Response(status=404)


@routes.post("/api/stop")
async def stop_all(request):
    return web.json_response({"stopped": await E.stop_all()})


@routes.post("/api/jobs/{id}/finish")
async def finish(request):
    await E.finish(job(request))
    return web.json_response({})


@routes.post("/api/jobs/{id}/again")
async def again(request):
    r = await request.json()
    if job(request)["status"] == "done":  # the finished picture goes, and what was made from it with it
        for x in [x for x in E.jobs.values() if x.get("old") == "job:" + job(request)["id"]]:
            await E.cancel(x)
            await work(E.forget, x)
    await (E.new_face(job(request)) if r.get("face") else E.again(job(request), r.get("prompt"), r.get("full"), True))
    return web.json_response({})


@routes.post("/api/jobs/{id}/choose")
async def choose(request):
    """One of four drafts of a new character is the one."""
    await E.choose(job(request))
    return web.json_response({})


@routes.post("/api/four/{id}/again")
async def four_again(request):
    await E.four_again(request.match_info["id"])
    return web.json_response({})


@routes.post("/api/jobs/{id}/restart")
async def restart(request):
    await E.restart(job(request))
    return web.json_response({})


@routes.post("/api/jobs/{id}/cancel")
async def cancel(request):
    await E.cancel(job(request))
    return web.json_response({})


@routes.get("/api/jobs/{id}/rivals")
async def rivals(request):
    """Other pictures of the same new character with another look: finishing this one throws them away."""
    j = job(request)
    return web.json_response({"ids": await work(pick.rivals, j, list(E.jobs.values()))})


@routes.post("/api/jobs/{id}/discard")
async def discard(request):
    j = E.jobs.get(request.match_info["id"])
    if not j:  # it went together with its picture
        return web.json_response({})
    for x in [x for x in E.jobs.values() if x.get("old") == "job:" + j["id"]]:  # animations of a picture that goes
        await E.cancel(x)
        await work(E.forget, x)
    await E.cancel(j)
    await work(E.forget, j)
    return web.json_response({})


@routes.post("/api/jobs/{id}/keep")
async def keep(request):
    """Moves a finished sticker into the library and, when it was made for a sheet, onto that sheet."""
    return web.json_response(await keep_job(job(request), await request.json()))


def _words_of(f):
    try:
        return store.prompt_of(f)
    except (store.Problem, OSError):  # removed since then
        return {"prompt": "", "common": "", "negative": store.negative("", "")}


async def keep_job(j, r):
    if j.get("kind") == "wear":
        if j["status"] != "review":
            raise store.Problem("This outfit is not finished yet.")
        x = await work(wardrobe.keep, j, E.draft(j))
        await work(E.forget, j)
        return {"f": x["id"], "note": ""}
    if j["status"] != "done":
        raise store.Problem("This character is not finished yet.")
    if (j["old"] or j["sheet"]) and j.get("library", "") != store.current()["id"]:
        raise store.Problem("This is a new version of a picture in another library. Open that library first.")
    if j.get("kind") == "anim":
        if j["old"].startswith("job:"):  # its picture is not in the library yet: that one goes first
            first = E.jobs.get(j["old"][4:])
            if not first:
                raise store.Problem("The picture of this animation was discarded.")
            await keep_job(first, {})
        await work(animate.keep, j, E.draft(j))
        await work(E.forget, j)
        return {"f": j["old"], "note": ""}
    if j.get("kind") == "card":
        p = await work(card.keep, j, E.draft(j))
        await work(E.forget, j)
        return {"f": "", "note": "", "card": os.path.basename(p)}
    if j.get("kind") == "wall":
        f = await work(wall.keep, j, E.draft(j))
        await work(E.forget, j)
        return {"f": f, "note": ""}
    meta = {k: j[k] for k in ("prompt", "common", "negative", "seed", "model", "mode")}
    if j.get("full"):
        meta["sent"] = {k: v for k, v in (await work(E.asked, j)).items() if k != "exact"}
    if j.get("negative_how"):
        meta.update(negative_how=j["negative_how"], negative_own=j["negative_own"])
    if j.get("pose"):
        meta["pose"] = j["pose"]
    if j.get("shape"):
        meta["shape"] = j["shape"]
    if j.get("scene"):
        meta.update(scene=j["scene"], light=j.get("light") or "", shot=j.get("shot") or "full", **({"create": True} if j.get("create") else {}))
    if j.get("style"):
        meta["style"] = j["style"]
    if j.get("extras"):
        meta["extras"] = j["extras"]
    if j.get("duo"):
        meta["duo"] = {k: j["duo"][k] for k in ("f", "name", "act")}
    if j.get("group"):  # it is kept with the first one, and has their prompt
        p = await work(_words_of, j["group"][0]["f"])
        meta.update(prompt=p["prompt"], common=p["common"], negative=p["negative"], group=j["group"], borrowed=True)  # no guide for their outfit
    if wear.borrowed(j):
        meta["borrowed"] = True
    other = not j["old"] and await work(store.stranger, j["title"])
    new = await work(store.add_to_library, E.draft(j), j["stem"], j["theme"], j["rating"], meta)
    await make_head(new)
    if not j["old"] and r.get("replaces"):  # made in Create for a place on a sheet
        out = await settle(new, str(r["replaces"]), str(r.get("sheet") or ""), False)
    else:
        out = await settle(new, j["old"], j["sheet"] if r.get("swap") else "", r.get("remove_old"))
    if not j.get("group"):
        await work(face.remember, j, eng.INPUT)
    if not j["old"] and not j.get("group"):  # a new character can be mixed with other themes and ratings from now on
        job_ = j["stem"].partition(f"_{store.slug(j['rating'])}_{j['theme']}")[2].replace("_", " ").strip()
        if other:
            await work(mix.drop, j["title"])
        out["learned"] = await work(mix.learn, j["title"], j["theme"], j["rating"], await work(lambda: reduce(pick.without, pick.words(j.get("activity") or ""), j["prompt"])), job_, j.get("look") or "", j.get("intimate") or "")
        if j.get("bio"):
            await work(bio.keep, j["title"], j["bio"], True)
        await work(store.add_person, j["title"], out["learned"])
    E.moved(j, new)
    await work(E.forget, j)
    if j.get("four"):  # this one is the character now: the others they were chosen from go
        for x in [x for x in E.jobs.values() if x.get("four") == j["four"]]:
            await E.cancel(x)
            await work(E.forget, x)
    return out


SAVED = []  # what went into the library by itself, for the window


async def auto_keep(j):
    """A picture that was drawn again from the library: saved as a new version, or in the place of the old one. The old one goes to the removed pictures."""
    how, old = j.pop("auto"), j["old"]
    try:
        out = await keep_job(j, {})
        new, kept = out["f"], ""
        if how == "replace":
            await work(sheets.swap_all, old, new)
            await work(store.moved, old, new)
            for x in E.jobs.values():  # others that were made from the old one
                if x.get("old") == old and x.get("kind") != "anim":
                    x["old"] = new
            kept = await work(store.remove, old)
        SAVED.append({"n": (SAVED[-1]["n"] if SAVED else 0) + 1, "f": new, "old": old, "how": how, "title": j["title"], "kept": kept})
    except (store.Problem, OSError) as e:  # it waits in Create
        if j["id"] in E.jobs:
            j["warn"] = str(e)
            j["rev"] = (j.get("rev") or 0) + 1


E.kept = auto_keep


async def settle(new, old, sheet, remove_old):
    """A new version is in the library: put it on the sheet and take the old one away, when asked."""
    out = {"f": new, "note": ""}
    if sheet and old:
        try:
            await work(sheets.swap, sheet, old, new)
        except store.Problem as e:
            out["note"] = f"Saved in Characters, but not put on the sheet: {e}"
    if remove_old and old:
        used = await work(sheets.users_of, old)
        if used:
            out["note"] = "The old one stays in Characters, because it is still on: " + ", ".join(used[:3])
        else:
            await work(store.remove, old)
    return out


@routes.post("/api/edit/redraw")
async def edit_redraw(request):
    return web.json_response({"jobs": await E.redraw_part(await request.json())})


@routes.post("/api/edit/clear")
async def edit_clear(request):
    """Removes the background inside the marked area."""
    r = await request.json()
    if r.get("hair"):  # the whole picture: every closed-in piece of the page
        new = await work(lambda: gaps.clean(edit.picture(r.get("image")), True))
        if not new:
            raise store.Problem("No leftover white was found. Use the magic wand for what you still see.")
        return web.json_response({"image": await work(edit.png, new)})
    im, marked = await work(edit.picture, r.get("image")), await work(edit.picture, r.get("mask"))
    return web.json_response({"image": await work(lambda: edit.png(edit.unback(im, marked, max(5, min(120, float(r.get("amount") or 30))), bool(r.get("solid")))))})


@routes.post("/api/edit/save")
async def edit_save(request):
    """Saves an edited picture: back into its draft, or as a new version in the library. The old file is never changed."""
    r = await request.json()
    im = await work(edit.picture, r.get("image"))
    if r.get("job"):
        j = E.jobs.get(r["job"])
        if not j or j["status"] not in ("review", "done"):
            raise store.Problem("That draft is no longer waiting. Save it as a copy instead.")
        drafted, rev = j["status"] == "review", (j.get("rev") or 0) + 1
        name = f"edited_{rev}.png"
        await work((edit.flat(im) if drafted else edit.trim(im)).save, os.path.join(eng.DRAFTS, j["id"], name))
        j.update({"draft" if drafted else "file": name, "rev": rev, "warn": ""})
        E.keep_note(j)
        return web.json_response({"note": ""})
    old, rating = r.get("old") or "", r.get("rating")
    store.sticker_path(old)
    m = store.FILE.match(os.path.splitext(old.split("/")[-1])[0])
    if not m:
        raise store.Problem("This file name has no rating in it, so it can't be saved as a new version.")
    if rating not in store.known():
        raise store.Problem("Choose a rating, so the character is saved in the right folder.")
    was = await work(store.prompt_of, old)
    meta = {**{k: was[k] for k in ("prompt", "common", "negative", "negative_how", "negative_own", "seed", "model", "pose", "shape", "scene", "light", "shot", "borrowed", "style", "duo", "group", "extras", "create") if k in was}, "mode": "edited"}
    tmp = os.path.join(store.DATA, f"edit_{os.getpid()}_{time.time_ns()}.png")
    try:
        await work(edit.trim(im).save, tmp)
        new = await work(store.add_to_library, tmp, f"{m[1]}_{store.slug(rating)}_{m[3]}", old.split("/")[0], rating, meta)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    await make_head(new)
    return web.json_response(await settle(new, old, r.get("sheet"), r.get("remove_old")))


@routes.post("/api/engine/restart")
async def restart(request):
    if E.proc.poll() is None:
        raise store.Problem("The engine is still running.")
    await work(E.start)
    return web.json_response({})


# ---------------------------------------------------------------- detailers
def detailer_list():
    return {"items": detail.load(eng.GRAPH), "files": detail.files(), "defaults": detail.built_in(eng.GRAPH), "turn": store.settings()["turn_detail"]}


@routes.get("/api/detailers")
async def detailers(request):
    return web.json_response(await work(detailer_list))


@routes.put("/api/detailers")
async def put_detailers(request):
    await work(detail.save, await request.json(), eng.GRAPH)
    return web.json_response(await work(detailer_list))


@routes.post("/api/detectors")
async def add_detector(request):
    """Adds a detection model the person picked. It is only stored here; the engine's safe loader opens it."""
    p = detail.new_file(request.query.get("name", ""))
    tmp, size = p + ".part", 0
    try:
        with open(tmp, "wb") as f:
            async for chunk in request.content.iter_chunked(1 << 20):
                size += len(chunk)
                if size > 1 << 30:
                    raise store.Problem("This file is too big for a detection model.")
                await work(f.write, chunk)
        with open(tmp, "rb") as f:
            if f.read(2) != b"PK":
                raise store.Problem("This is not a YOLO model the app can read.")
        os.rename(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return web.json_response({"model": "bbox/" + os.path.basename(p), "files": await work(detail.files)})


@routes.post("/api/open-prompts")
async def open_prompts(request):
    d = store.settings()["prompts"]
    os.makedirs(d, exist_ok=True)
    os.startfile(d)
    return web.json_response({})


@routes.post("/api/packs/look")
async def look_pack(request):
    return web.json_response(await work(packs.look, (await request.json()).get("paths")))


@routes.get("/api/packs/extra")
async def extra_pack(request):
    return web.json_response(await work(packs.extra))


@routes.post("/api/packs/extra")
async def get_extra_pack(request):
    got = await work(packs.get_extra, (await request.json()).get("agreed"))
    return web.json_response(got)


@routes.post("/api/packs/import")
async def import_pack(request):
    r = await request.json()
    return web.json_response(await work(packs.take, r.get("paths"), r.get("rating") or "", bool(r.get("replace"))))


@routes.post("/api/open-detectors")
async def open_detectors(request):
    os.startfile(detail.FOLDER)
    return web.json_response({})


# ---------------------------------------------------------------- poses
def read_pose(r):
    if r.get("f"):
        with Image.open(store.sticker_path(r["f"])) as im:
            got, words = pose.read(im, True), read.pose_tags(im, store.prompt_of(r["f"]).get("prompt") or "")
        got = pose.whole(got, words)
        got["pose"]["tags"] = words
        return {**got, "tagged": bool(words) or read.here()}
    try:
        with Image.open(io.BytesIO(base64.b64decode(r.get("image") or ""))) as im:
            im = ImageOps.exif_transpose(im).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise store.Problem("This file is not a picture the app can read. Use a PNG, JPG or WebP.") from None
    got = pose.read(im, True)
    words = read.pose_tags(pose.around(im, got["place"])) if read.here() else []
    got = pose.whole(got, words)
    got["pose"]["tags"] = words
    got["tagged"] = read.here()
    if r.get("look"):  # one of many: a small picture to check it by
        page = Image.new("RGB", im.size, "white")
        page.paste(im, mask=im.getchannel("A"))
        page.thumbnail([round(min(2600, 640 * max(1, *got["place"][2:])))] * 2)  # sharp enough when the figure is small in it
        page.save(out := io.BytesIO(), "JPEG", quality=85)
        got = {**got, "look": base64.b64encode(out.getvalue()).decode(), "points": sum(p is not None for p in got["pose"]["points"])}
    return got


@routes.post("/api/pose/read")
async def pose_read(request):
    return web.json_response(await work(read_pose, await request.json()))


@routes.get("/api/poses")
async def poses(request):
    return web.json_response(await work(pose.saved))


@routes.get("/api/poses/defaults")
async def default_poses(request):
    """develop: the person makes them here, so they can be changed and chosen"""
    rows = await work(pose.defaults)
    return web.json_response({"count": len(rows), "develop": published.here()})


@routes.post("/api/poses")
async def keep_pose(request):
    r = await request.json()
    await work(pose.keep, r.get("name"), r.get("pose"))
    return web.json_response({})


@routes.post("/api/poses/many")
async def keep_poses(request):
    r = (await request.json()).get("poses")
    if not isinstance(r, list) or len(r) > 500:
        raise store.Problem("Save at most 500 poses at a time.")
    return web.json_response({"saved": await work(pose.keep_all, r)})


@routes.post("/api/poses/change")
async def change_pose(request):
    """r: name, with pose (the figure and its tags) or new (another name)"""
    r = await request.json()
    if r.get("pose"):
        await work(pose.change, r.get("name"), r["pose"])
    if r.get("new"):
        await work(pose.rename, r.get("name"), r["new"])
    return web.json_response({})


@routes.post("/api/poses/remove")
async def drop_pose(request):
    await work(pose.drop, (await request.json()).get("name"))
    return web.json_response({})


# ---------------------------------------------------------------- sheets
@routes.get("/api/sheets")
async def list_sheets(request):
    return web.json_response(await work(sheets.all_sheets))


@routes.post("/api/sheets")
async def new_sheet(request):
    r = await request.json()
    return web.json_response(await work(sheets.auto, r.get("name"), r.get("theme"), r.get("rating"), set(r.get("characters") or []),
                                        bool(r.get("logos", True)), float(r.get("height", 5)), float(r.get("border", 3)), r.get("page"),
                                        bool(r.get("sticker", True)), r.get("colour"), [str(x) for x in r.get("pictures") or []],
                                        bool(r.get("names")), int(r.get("many") or 1), bool(r.get("chance")), max(0, int(r.get("each") or 0))))


@routes.put("/api/sheets/{id}")
async def put_sheet(request):
    s = await request.json()
    sheets.get(request.match_info["id"])
    s["id"] = request.match_info["id"]
    return web.json_response(await work(sheets.save, s))


@routes.post("/api/show")
async def show_file(request):
    """Opens the folder in Windows with this picture selected."""
    p = await work(store.sticker_path, str((await request.json()).get("f") or ""))
    subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
    return web.json_response({})


@routes.delete("/api/sheets/{id}")
async def del_sheet(request):
    await work(sheets.delete, request.match_info["id"])
    return web.json_response({})


@routes.post("/api/sheets/{id}/export")
async def export(request):
    return web.json_response(await work(sheets.export, request.match_info["id"]))


@routes.post("/api/export-characters")
async def export_characters(request):
    r = await request.json()
    return web.json_response(await work(export_.run, r.get("files") or [], r.get("ratings") or [], bool(r.get("prompts")) and published.here(), bool(r.get("zip"))))


@routes.post("/api/open-export")
async def open_export(request):
    p = os.path.realpath((await request.json()).get("folder") or export_.TO)
    if os.path.normcase(p) != os.path.normcase(export_.TO) and not os.path.normcase(p).startswith(os.path.normcase(export_.TO) + os.sep) or not os.path.exists(p):
        raise store.Problem("That export was not found.")
    await work(subprocess.Popen, ["explorer", "/select,", p] if os.path.isfile(p) else ["explorer", p])
    return web.json_response({})


@routes.post("/api/open-folder")
async def open_folder(request):
    os.makedirs(store.EXPORTS, exist_ok=True)
    os.startfile(store.EXPORTS)
    return web.json_response({})


app = web.Application(middlewares=[guard], client_max_size=96 * 1024 * 1024)
app.add_routes(routes)


# ---------------------------------------------------------------- start and stop
# The window is "SpaceLemon Studio.exe" (source in app/ui). It starts this program out of sight with --for <its process id>.
WINDOW = os.path.join(store.HOME, "SpaceLemon Studio.exe")


def watch(pid):
    """Returns a question: is the window still there?"""
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x100000, False, pid)
    return lambda: bool(h) and k.WaitForSingleObject(ctypes.c_void_p(h), 0) == 258


CLOSING, LATER = False, []


async def main():
    global CLOSING
    try:  # new example characters, before anything reads the libraries
        shown = await work(example.pictures)
    except Exception as e:  # the app works without them, and the next start tries again
        shown = print("examples", type(e).__name__, e)
    store.start_empty()
    global THERE
    if "--for" in sys.argv:
        THERE = watch(int(sys.argv[sys.argv.index("--for") + 1]))
    there = THERE
    for _ in range(40):  # opened again right after closing: the old one needs a moment to stop
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)):
                break
        await asyncio.sleep(.5)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:  # lists of an older version become themes of now
        if made := await work(older.convert):
            print("copies of changed prompts:", ", ".join(made))
    except Exception as e:  # the app works without it, and the next start tries again
        print("older lists", type(e).__name__, e)
    try:
        await work(published.follow)
    except Exception as e:
        print("defaults", type(e).__name__, e)
    try:
        if shown:
            await work(example.people, shown)
    except Exception as e:
        print("examples", type(e).__name__, e)
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
    await work(renew.tidy)
    task = asyncio.create_task(E.run())
    quiet = asyncio.create_task(all_heads())
    LATER.append(asyncio.create_task(upgrades()))
    try:
        while there() and not task.done():
            await asyncio.sleep(1)
        if task.done():
            task.result()
    finally:
        CLOSING = True
        quiet.cancel()
        E.stop()


if __name__ == "__main__":
    if "--for" not in sys.argv and "--no-window" not in sys.argv:
        subprocess.Popen([WINDOW])
        sys.exit()
    os.makedirs(os.path.join(store.DATA, "logs"), exist_ok=True)
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.path.join(store.DATA, "logs", "app.log"), "w", encoding="utf8", buffering=1)
    asyncio.run(main())
