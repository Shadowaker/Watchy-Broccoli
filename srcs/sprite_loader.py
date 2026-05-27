"""
sprite_loader.py — Load custom animation frames from the animations/ folder.

Supported layouts (all auto-detected by filename stem):

  animations/walk.gif          → GIF (frames extracted via Pillow)
  animations/walk.png          → sprite sheet (needs walk.json sidecar)
  animations/walk.json         →   { frame_width, frame_height,
                                      frame_count (opt), fps (opt) }
  animations/walk/             → folder of numbered PNGs
      00.png, 01.png, …

The stem maps to a pet state:  walk · idle · react
Any missing state falls back to the built-in drawn cat.

Catch-all
---------
A single file whose stem does not match a known state (e.g. cat.gif)
is used for ALL states automatically — no renaming needed.

Returns
-------
dict[str, list[pygame.Surface]]
    e.g. {"walk": [surf0, surf1, …], "idle": [surf0, surf1]}
    Returns an empty dict if the animations/ folder does not exist.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pygame

try:
    from PIL import Image, ImageSequence
    _PIL_OK = True
except ImportError:
    _PIL_OK = False

ANIMATIONS_DIR = Path(__file__).parent.parent / "animations"
KNOWN_STATES   = {"walk", "idle", "react"}


def load_animations() -> dict[str, list[pygame.Surface]]:
    """
    Scan animations/ and return a dict of state → frame list.
    Silently skips anything it cannot load.

    Priority:
      1. State-named files  (walk.gif, idle.gif, react.gif …)
      2. A single catch-all GIF/PNG whose stem is not a known state
         (e.g. cat.gif) — used for every state not already covered.
    """
    if not ANIMATIONS_DIR.is_dir():
        return {}

    result: dict[str, list[pygame.Surface]] = {}

    for state in KNOWN_STATES:
        frames = _load_state(state)
        if frames:
            result[state] = frames
            print(f"  ✓ animation '{state}': {len(frames)} frame(s)")

    if len(result) < len(KNOWN_STATES):
        fallback = _find_catchall()
        if fallback:
            print(f"  ✓ catch-all '{fallback.name}' → "
                  f"used for: {KNOWN_STATES - result.keys()}")
            fb_frames = _load_gif(fallback) if fallback.suffix.lower() == ".gif" \
                else _load_folder(fallback) if fallback.is_dir() \
                else []
            for state in KNOWN_STATES - result.keys():
                if fb_frames:
                    result[state] = fb_frames

    return result


def _find_catchall() -> Path | None:
    """Return the first GIF (or PNG) in animations/ whose stem is not a known state."""
    for ext in ("*.gif", "*.png"):
        for p in sorted(ANIMATIONS_DIR.glob(ext)):
            if p.stem.lower() not in KNOWN_STATES:
                return p
    return None


def _load_state(state: str) -> list[pygame.Surface]:
    """Try every supported format for this state name, return first match."""

    # 1. GIF
    gif_path = ANIMATIONS_DIR / f"{state}.gif"
    if gif_path.exists():
        frames = _load_gif(gif_path)
        if frames:
            return frames

    # 2. Sprite sheet (PNG + JSON sidecar)
    png_path  = ANIMATIONS_DIR / f"{state}.png"
    json_path = ANIMATIONS_DIR / f"{state}.json"
    if png_path.exists() and json_path.exists():
        frames = _load_spritesheet(png_path, json_path)
        if frames:
            return frames

    # 3. Folder of numbered PNGs  (00.png, 01.png, …)
    folder = ANIMATIONS_DIR / state
    if folder.is_dir():
        frames = _load_folder(folder)
        if frames:
            return frames

    return []


def _load_gif(path: Path) -> list[pygame.Surface]:
    if not _PIL_OK:
        print(f"  [warn] Pillow not installed — cannot load {path.name}. "
              "Run: uv add pillow")
        return []

    try:
        frames: list[pygame.Surface] = []
        with Image.open(path) as gif:
            for frame in ImageSequence.Iterator(gif):
                rgba = frame.convert("RGBA")
                surf = pygame.image.fromstring(
                    rgba.tobytes(), rgba.size, "RGBA"
                ).convert_alpha()
                frames.append(surf)
        return frames
    except Exception as exc:
        print(f"  [warn] Could not load GIF {path.name}: {exc}")
        return []


def _load_spritesheet(png_path: Path, json_path: Path) -> list[pygame.Surface]:
    try:
        with open(json_path) as f:
            meta = json.load(f)

        fw = int(meta["frame_width"])
        fh = int(meta["frame_height"])

        sheet     = pygame.image.load(str(png_path)).convert_alpha()
        sheet_w   = sheet.get_width()
        cols      = max(1, sheet_w // fw)
        n_frames  = int(meta.get("frame_count", cols))

        frames: list[pygame.Surface] = []
        for i in range(n_frames):
            x = (i % cols) * fw
            y = (i // cols) * fh
            frames.append(sheet.subsurface((x, y, fw, fh)))

        return frames
    except Exception as exc:
        print(f"  [warn] Could not load sprite sheet {png_path.name}: {exc}")
        return []


def _load_folder(folder: Path) -> list[pygame.Surface]:
    try:
        pngs = sorted(
            p for p in folder.iterdir()
            if p.suffix.lower() == ".png"
        )
        if not pngs:
            return []

        frames: list[pygame.Surface] = []
        for p in pngs:
            frames.append(pygame.image.load(str(p)).convert_alpha())

        return frames
    except Exception as exc:
        print(f"  [warn] Could not load folder {folder.name}: {exc}")
        return []
