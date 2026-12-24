"""Lets the engine count the model that follows a face or an outfit, like every other model. As it comes, that model goes to the graphics card once for the face and once for the outfit,
the engine does not know about it, and it stays there: then memory runs out while drawing, and that is slow. It belongs to the app, not to the engine that is downloaded once."""
import copy
import hashlib
import logging
import sys
import weakref
from collections import OrderedDict

import torch

import comfy.model_management as mm
import comfy.model_patcher

KEEP = 64  # pictures of which what the reader saw in them is remembered. Together that is less than 100 MB
_there = weakref.WeakValueDictionary()  # what it was made of -> the model, as long as something uses it
_seen = OrderedDict()


class Whole(comfy.model_patcher.ModelPatcher):
    """It is on the card or it is not. Its parts can't be used from the memory of the computer."""
    def partially_load(self, device_to, extra_memory=0, force_patch_weights=False):
        return super().partially_load(device_to, 1e32, force_patch_weights=force_patch_weights)

    def partially_unload(self, device_to, memory_to_free=0, force_patch_weights=False):
        return 0  # then the engine takes all of it away


def _print(model, more):
    """Two files that are the same give the same text."""
    h = hashlib.sha1(repr(sorted((k, v) for k, v in more.items() if isinstance(v, (int, float, str, bool)))).encode())
    for part in ("image_proj", "ip_adapter"):
        for k, v in sorted(model[part].items()):
            h.update(f"{part}{k}{tuple(v.shape)}".encode())
            h.update(v.flatten()[:16].float().cpu().numpy().tobytes())
    return h.hexdigest()


class _Made:
    """What the step gets in place of a new model: the shared one, as soon as it says where it wants it."""
    def __init__(self, make, model, more):
        self.make, self.model, self.more = make, model, more

    def to(self, device, dtype=None):
        key = _print(self.model, self.more), str(device), str(dtype)
        one = _there.get(key)
        if one is None:
            net = self.make(self.model, **self.more).to("cpu", dtype=dtype).eval().requires_grad_(False)
            one = Whole(net, load_device=torch.device(device), offload_device=torch.device("cpu"))
            _there[key] = one
        mm.load_models_gpu([one], force_full_load=True)
        _last[0] = _hold[0] = one
        return one.model


_last = [None]
_hold = [None]  # the one that was used last. Making it takes longer than drawing three steps, so it waits in the memory of the computer until the app clears everything


def _models(self):
    """The engine asks every change to a model which other models it needs."""
    return [x["studio"] for x in self.kwargs if x.get("studio") is not None]


def _adapter(m):
    make, attention = m.IPAdapter, sys.modules[m.Attn2Replace.__module__]
    place = m.set_model_patch_replace

    def put(model, kwargs, key):
        kwargs.setdefault("studio", _last[0])  # held by what is changed, so it is gone when nothing uses it any more
        has = model.model_options["transformer_options"].get("patches_replace", {}).get("attn2", {})
        if key in has:  # a face and an outfit: the second one is added to a copy, or the model with only the face gets the outfit as well
            was, has[key] = has[key], copy.copy(has[key])
            has[key].callback, has[key].kwargs, has[key].multigpu_kwargs = list(was.callback), list(was.kwargs), {}
        return place(model, kwargs, key)

    execute = m.ipadapter_execute

    def run(*a, **k):
        try:
            return execute(*a, **k)
        finally:
            _last[0] = None

    look = m.encode_image_masked

    def read(clip_vision, image, mask=None, *a, **k):
        if mask is not None or not isinstance(image, torch.Tensor):
            return look(clip_vision, image, mask, *a, **k)
        size = sum(p.numel() for p in clip_vision.model.parameters())
        key = hashlib.sha1(image.contiguous().cpu().numpy().tobytes()).hexdigest(), tuple(image.shape), size, repr(a), repr(sorted(k.items()))
        if key not in _seen:
            _seen[key] = look(clip_vision, image, mask, *a, **k)
            while len(_seen) > KEEP:
                _seen.popitem(last=False)
        _seen.move_to_end(key)
        return _seen[key]

    m.IPAdapter = lambda model, **more: _Made(make, model, more)
    m.set_model_patch_replace, m.ipadapter_execute, m.encode_image_masked = put, run, read
    attention.Attn2Replace.models = _models


def _clear():
    """When the app has nothing to draw for a while, this goes as well."""
    unload = mm.unload_all_models

    def all_():
        _hold[0] = None
        _seen.clear()
        return unload()
    mm.unload_all_models = all_


def _enlarge():
    """Enlarging in half precision: twice as fast, and nobody can see a difference. If a number gets too large for it, that picture is done the old way."""
    import nodes
    step = nodes.NODE_CLASS_MAPPINGS["ImageUpscaleWithModel"]
    was = step.execute.__func__

    def execute(cls, upscale_model, image):
        if mm.is_device_cuda(upscale_model.patcher.load_device):
            with torch.autocast("cuda", dtype=torch.float16):
                out = was(cls, upscale_model, image)
            if torch.isfinite(out[0]).all():
                return out
        return was(cls, upscale_model, image)
    step.execute = classmethod(execute)


LOOK = 3  # the live picture is made at every third step: with one at every step, a tenth of the time went into it


def _preview():
    import latent_preview
    get = latent_preview.get_previewer

    def previewer(*a, **k):
        one = get(*a, **k)
        if one is not None:
            draw, at = one.decode_latent_to_preview_image, [0]

            def now(*b, **c):
                at[0] += 1
                return draw(*b, **c) if at[0] % LOOK == 1 else None  # without one the progress still counts
            one.decode_latent_to_preview_image = now
        return one
    latent_preview.get_previewer = previewer


_clear()
try:
    _preview()
except Exception as e:
    logging.warning(f"Studio: the live picture is made at every step ({type(e).__name__}: {e})")
for _m in list(sys.modules.values()):
    if "ipadapter_execute" in getattr(_m, "__dict__", {}) and "Attn2Replace" in vars(_m):
        try:
            _adapter(_m)
            logging.info("Studio: the model that follows faces and outfits is counted")
        except Exception as e:  # another version of it: then it works as it always did
            logging.warning(f"Studio: the model that follows faces is not counted ({type(e).__name__}: {e})")
        break
try:
    _enlarge()
except Exception as e:
    logging.warning(f"Studio: enlarging is not faster ({type(e).__name__}: {e})")

NODE_CLASS_MAPPINGS = {}
