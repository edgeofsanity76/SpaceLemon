"""Where on a picture each tag has its influence (nodes/studio_heat): the work for the engine, and what the window shows of it."""
import base64
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import loras
import store

CLEAR = 1.6  # so many times the usual influence, and a tag has a place on the picture
SIZE = 1024 * 1024  # pixels. A finished picture is made smaller: the model draws in this size


def graph(path, name, folder, text, tags, model, rows):
    """name: the file for the picture in the engine's input folder. rows: the LoRAs it was drawn with"""
    with Image.open(path) as im:
        im = im.convert("RGBA")
    page = Image.new("RGBA", im.size, "white")
    page.alpha_composite(im)
    k = min(1.12, (SIZE * 1.25 / (im.width * im.height)) ** .5)
    page.convert("RGB").resize(tuple(max(256, round(v * k / 32) * 32) for v in im.size), Image.LANCZOS).save(os.path.join(folder, name), compress_level=1)
    g = {"3": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": model}}, "4": {"class_type": "CLIPSetLastLayer", "inputs": {"stop_at_clip_layer": -2, "clip": ["3", 1]}},
         "5": {"class_type": "LoadImage", "inputs": {"image": name}},
         "6": {"class_type": "StudioHeat", "inputs": {"model": ["3", 0], "clip": ["4", 0], "vae": ["3", 2], "image": ["5", 0], "text": text, "tags": json.dumps(tags)}}}
    return loras.put(g, {"loras": rows})


def shown(answer, tags):
    """What the engine wrote down -> {w, h, tags: [{tag, map, place}]}. map: 0 to 255 for each place, from the left and from the top. place: does this tag have a place, or does it work everywhere?"""
    got = json.loads(answer)
    w, h = got["w"], got["h"]
    maps = np.frombuffer(base64.b64decode(got["maps"]), np.float32).reshape(-1, h, w)
    out = []
    for tag, m, found in zip(tags, maps, got["found"]):
        m = ndi.gaussian_filter(m, .8)  # 1 is as much as on the whole picture together
        top = float(np.percentile(m, 99.5))
        flat = np.clip((m - 1) / (max(top, CLEAR) - 1), 0, 1)
        out.append({"tag": tag, "map": base64.b64encode((flat * 255).astype(np.uint8).tobytes()).decode() if found else "", "place": bool(found and top >= CLEAR), "top": round(top, 2)})
    return {"w": w, "h": h, "tags": out}
