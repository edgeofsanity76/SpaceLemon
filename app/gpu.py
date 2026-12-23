"""The graphics cards of this computer, and which one draws. A card is known by the id its driver gives it: the number of a card
is not the same for every program, and changes when a card is added."""
import os
import re
import subprocess

import store

OLD = 7.5  # the generation of the chip that the engine needs at least: GTX 16, RTX 20
_cards = None


def read(text):
    """[{id, name, gb, old}] from what nvidia-smi says: id, name, memory in MB and, from newer drivers, the generation of the chip"""
    out = []
    for line in (text or "").strip().splitlines():
        x = [y.strip() for y in line.split(",")]
        if len(x) < 3 or not x[0].startswith("GPU-") or not re.fullmatch(r"\d+", x[2]):
            continue
        out.append({"id": x[0], "name": x[1], "gb": round(int(x[2]) / 1024), "old": len(x) > 3 and bool(re.fullmatch(r"\d+(\.\d+)?", x[3])) and float(x[3]) < OLD})
    return out


def _ask(what):
    try:
        got = subprocess.run(["nvidia-smi", "--query-gpu=" + what, "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, ValueError, subprocess.SubprocessError):
        return ""
    return got.stdout if got.returncode == 0 else ""


def cards(again=False):
    """Every NVIDIA card. again: look anew instead of remembering"""
    global _cards
    if _cards is None or again:
        _cards = read(os.environ.get("STUDIO_CARDS") or _ask("uuid,name,memory.total,compute_cap") or _ask("uuid,name,memory.total"))
    return _cards


def chosen():
    """The id of the card that was chosen in Advanced; "" for automatic, and when that card is not in this computer now."""
    want = store.settings().get("gpu") or ""
    return want if any(x["id"] == want for x in cards()) else ""


def check(want):
    """The choice, when it can be used."""
    want = str(want or "")
    row = next((x for x in cards(True) if x["id"] == want), None)
    if want and not row:
        raise store.Problem("This graphics card was not found. Press the refresh button and choose again.")
    if row and row["old"]:
        raise store.Problem(f"The {row['name']} is too old for this app. It needs an NVIDIA GTX 16, RTX 20 or newer.")
    return want


def named(name):
    """The id of the card with this name, as the engine says it: 'cuda:0 NVIDIA GeForce RTX 4090 : native'"""
    name = re.sub(r"^cuda:\d+\s+", "", str(name or "")).split(" : ")[0].strip()
    return next((x["id"] for x in cards() if x["name"] == name), "")


def main(used=""):
    """Name and memory of the card that draws, or of the one with the most memory as long as that is not known."""
    rows = cards()
    row = next((x for x in rows if x["id"] == (used or chosen())), None) or max(rows, key=lambda x: x["gb"], default=None)
    return {"name": row["name"], "gb": row["gb"]} if row else {"name": "", "gb": 0}
