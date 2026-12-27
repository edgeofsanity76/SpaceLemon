"""Where on a picture every tag of its prompt has its influence. The model looks at the finished picture with some noise over it, as it does while drawing, and each time it
looks up the prompt, what it looks at is written down for every tag. That takes a few steps instead of a whole drawing, and drawing itself does not get slower."""
import base64
import json
import re

import numpy as np
import torch

import comfy.model_management as mm
import comfy.samplers

AT = (.3, .45, .6, .75)  # how far the drawing is, at each look: first where things come, later what they look like
SIDE = 96  # of a map, on its long edge
_plain = lambda t: re.sub(r"[\W_]+", "", t.lower())


def places(words, tags):
    """words: the pieces the prompt is cut in for the model, in order. Returns the numbers of the pieces of each tag"""
    line, of = "", []  # all letters, and the piece that each one is from
    for i, w in enumerate(words):
        w = _plain(w)
        line += w
        of += [i] * len(w)
    out, at = [], 0
    for t in tags:
        t = _plain(t)
        k = line.find(t, at) if t else -1
        if k < 0 and t:
            k = line.find(t)
        if k < 0:
            out.append([])
            continue
        out.append(sorted(set(of[k:k + len(t)])))
        at = k + len(t)
    return out


class StudioHeat:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",), "clip": ("CLIP",), "vae": ("VAE",), "image": ("IMAGE",), "text": ("STRING", {"multiline": True}), "tags": ("STRING", {"multiline": True})}}

    RETURN_TYPES, FUNCTION, CATEGORY, OUTPUT_NODE = (), "run", "studio", True

    def run(self, model, clip, vae, image, text, tags):
        tags = json.loads(tags)
        tokens = clip.tokenize(text)
        cut = clip.tokenizer.untokenize([x for part in tokens["l"] for x in part])
        where = places(["" if w.startswith("<|") else w.replace("</w>", "") for _, w in cut], tags)
        every = [i for i, (_, w) in enumerate(cut) if not w.startswith("<|") and _plain(w.replace("</w>", ""))]
        latent = vae.encode(image[..., :3])
        H, W = latent.shape[-2:]
        k = SIDE / max(H, W)
        size = max(1, round(H * k)), max(1, round(W * k))
        got, seen = torch.zeros((len(every), *size)), [0]

        def look(q, key, value, extra):
            """What the model does anyway, and what it looked at is added to got."""
            heads = extra["n_heads"]
            b, n, d = q.shape
            split = lambda t: t.view(b, -1, heads, d // heads).transpose(1, 2)
            q, key, value = split(q), split(key), split(value)
            a = (q.float() @ key.float().transpose(-1, -2) * (d // heads) ** -.5).softmax(-1)
            out = (a.to(value.dtype) @ value).transpose(1, 2).reshape(b, n, d)
            h = next((-(-H // s) for s in (1, 2, 4, 8) if -(-H // s) * -(-W // s) == n), 0)
            if h and a.shape[-1] >= len(cut):
                mean = a[-1].mean(0)  # pieces of the picture x pieces of the prompt
                maps = mean[:, every].T.reshape(len(every), 1, h, -1)
                got.add_(torch.nn.functional.interpolate(maps, size=size, mode="bilinear", align_corners=False)[:, 0].cpu())
                seen[0] += 1
            return out

        m = model.clone()
        for name, ids in (("input", (4, 5, 7, 8)), ("middle", (0,)), ("output", range(6))):
            for i in ids:
                m.set_model_attn2_replace(look, name, i)
        noise = torch.randn(latent.shape, generator=torch.Generator().manual_seed(1))
        sampling = m.get_model_object("model_sampling")
        sigmas = torch.tensor([float(sampling.percent_to_sigma(p)) for p in AT])

        def steps(net, x, levels, extra_args=None, callback=None, disable=None):
            n = noise.to(x)
            clean = x - n * levels[0]
            for s in levels:
                mm.throw_exception_if_processing_interrupted()
                net(clean + n * s, s * x.new_ones([x.shape[0]]), **(extra_args or {}))
            return clean

        guide = comfy.samplers.CFGGuider(m)
        cond = clip.encode_from_tokens_scheduled(tokens)
        guide.set_conds(cond, cond)
        guide.set_cfg(1.0)
        guide.sample(noise, latent, comfy.samplers.KSAMPLER(steps), sigmas, seed=1, disable_pbar=True)
        if not seen[0] or not every:
            raise ValueError("This model can't show where its tags go.")
        got = (got / got.mean((1, 2), keepdim=True).clamp_min(1e-12)).numpy()  # the model looks at some words, such as "long", all the time and everywhere. Only where it does so more than usual says something
        row = {i: k for k, i in enumerate(every)}
        got = np.stack([np.mean([got[row[i]] for i in x if i in row] or [np.ones(size)], axis=0) for x in where])
        return {"ui": {"text": [json.dumps({"w": size[1], "h": size[0], "maps": base64.b64encode(got.astype(np.float32).tobytes()).decode(), "found": [bool(x) for x in where]})]}}


NODE_CLASS_MAPPINGS = {"StudioHeat": StudioHeat}
