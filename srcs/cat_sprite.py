"""
cat_sprite.py — Drawn cat sprite + CustomSprite wrapper for external animations.

CustomSprite wraps frames loaded by sprite_loader and exposes the same
interface as CatSprite so Pet can use either one transparently.
"""

import pygame
import math

# Color palette
CAT_BODY   = (195, 175, 150)   # warm grey fur
CAT_STRIPE = (150, 130, 108)   # tabby stripe
INNER_EAR  = (240, 155, 175)   # pink inner ear
EYE_DARK   = ( 40,  35,  30)   # pupil
EYE_SHINE  = (255, 255, 255)   # eye shine
NOSE_PINK  = (255, 155, 155)   # nose
MOUTH_COL  = (110,  85,  60)   # mouth / whiskers

# Sprite dimensions (SCALE=2 → 160 × 144 px)
SCALE = 2
W     = 80 * SCALE   # sprite surface width
H     = 72 * SCALE   # sprite surface height


class CatSprite:
    """Animated cat sprite with walk / idle / react states."""

    WALK_FRAMES  = 4
    IDLE_FRAMES  = 2
    WALK_TICKS   = 7    # game-frames per animation frame (walking)
    IDLE_TICKS   = 35   # game-frames per animation frame (idle)
    REACT_TICKS  = 5    # fast blink animation when reacting

    def __init__(self):
        self.width  = W
        self.height = H

        self._walk_surfs  = [_make_frame(i, 'walk')  for i in range(self.WALK_FRAMES)]
        self._idle_surfs  = [_make_frame(i, 'idle')  for i in range(self.IDLE_FRAMES)]
        self._react_surfs = [_make_frame(i, 'react') for i in range(2)]

        # Pre-flipped versions (facing left) — stable objects → stable id() → cache hits
        self._walk_surfs_L  = [pygame.transform.flip(f, True, False) for f in self._walk_surfs]
        self._idle_surfs_L  = [pygame.transform.flip(f, True, False) for f in self._idle_surfs]
        self._react_surfs_L = [pygame.transform.flip(f, True, False) for f in self._react_surfs]

        self._frame = 0
        self._tick  = 0
        self._mode  = 'idle'

    def update(self, moving: bool, reacting: bool = False):
        new_mode = 'react' if reacting else ('walk' if moving else 'idle')

        if new_mode != self._mode:
            self._mode  = new_mode
            self._frame = 0
            self._tick  = 0
            return

        if   self._mode == 'walk':  speed = self.WALK_TICKS
        elif self._mode == 'react': speed = self.REACT_TICKS
        else:                        speed = self.IDLE_TICKS

        self._tick += 1
        if self._tick >= speed:
            self._tick = 0
            n = len(self._surfs_for_mode())
            self._frame = (self._frame + 1) % n

    def get_current_frame(self, facing_right: bool = True) -> pygame.Surface:
        """Return the pre-rendered Surface for this frame+orientation (stable object)."""
        surfs = self._surfs_for_mode(facing_right)
        return surfs[self._frame % len(surfs)]

    def draw(self, surface: pygame.Surface, x: int, y: int, facing_right: bool):
        surface.blit(self.get_current_frame(facing_right), (x, y))

    def _surfs_for_mode(self, facing_right: bool = True):
        if facing_right:
            if self._mode == 'react': return self._react_surfs
            if self._mode == 'walk':  return self._walk_surfs
            return self._idle_surfs
        else:
            if self._mode == 'react': return self._react_surfs_L
            if self._mode == 'walk':  return self._walk_surfs_L
            return self._idle_surfs_L


def _make_frame(idx: int, mode: str) -> pygame.Surface:
    surf = pygame.Surface((W, H), pygame.SRCALPHA)
    s    = SCALE
    gx   = W // 2          # horizontal center
    gy   = H - 6 * s       # ground line

    _draw_legs(surf, gx, gy, idx, mode, s)

    sway = math.sin(idx * math.pi / 1.8) * 20
    _draw_tail(surf, gx + 20 * s, gy - 22 * s, sway, s)

    body = pygame.Rect(gx - 22 * s, gy - 34 * s, 44 * s, 28 * s)
    pygame.draw.ellipse(surf, CAT_BODY, body)
    # tabby stripes
    for ox in (-8 * s, 0, 8 * s):
        r = pygame.Rect(gx + ox - s, gy - 32 * s, 2 * s, 18 * s)
        pygame.draw.rect(surf, CAT_STRIPE, r)

    hcy = gy - 48 * s
    hcx = gx
    pygame.draw.circle(surf, CAT_BODY, (hcx, hcy), 16 * s)

    for sign in (-1, 1):
        tip   = (hcx + sign * 12 * s, hcy - 20 * s)
        bl    = (hcx + sign *  5 * s, hcy - 10 * s)
        br    = (hcx + sign * 18 * s, hcy - 10 * s)
        pygame.draw.polygon(surf, CAT_BODY, [tip, bl, br])
        # inner ear
        itip  = (hcx + sign * 12 * s, hcy - 17 * s)
        ibl   = (hcx + sign *  7 * s, hcy - 10 * s)
        ibr   = (hcx + sign * 16 * s, hcy - 10 * s)
        pygame.draw.polygon(surf, INNER_EAR, [itip, ibl, ibr])

    eye_y = hcy - 2 * s
    wide  = (mode == 'react')
    for ex in (hcx - 6 * s, hcx + 6 * s):
        r = (4 if not wide else 5) * s
        pygame.draw.circle(surf, EYE_DARK, (ex, eye_y), r)
        pygame.draw.circle(surf, EYE_SHINE, (ex + s, eye_y - s), max(1, s))
    # blink every other idle frame
    if mode == 'idle' and idx % 2 == 1:
        for ex in (hcx - 6 * s, hcx + 6 * s):
            pygame.draw.rect(surf, CAT_BODY,
                             pygame.Rect(ex - 5 * s, eye_y - s, 10 * s, 3 * s))

    nx, ny = hcx, hcy + 5 * s
    pygame.draw.polygon(surf, NOSE_PINK,
                        [(nx, ny), (nx - 2 * s, ny + 3 * s), (nx + 2 * s, ny + 3 * s)])
    for sign in (-1, 1):
        pygame.draw.line(surf, MOUTH_COL,
                         (nx, ny + 3 * s),
                         (nx + sign * 5 * s, ny + 6 * s),
                         max(1, s))

    for dy, ang in ((0, -0.1), (3 * s, 0.0), (6 * s, 0.1)):
        for sign in (-1, 1):
            wx0 = hcx + sign * 5 * s
            wx1 = hcx + sign * 20 * s
            wy0 = ny + dy
            wy1 = wy0 + int(15 * s * math.tan(ang * sign))
            pygame.draw.line(surf, MOUTH_COL, (wx0, wy0), (wx1, wy1), max(1, s))

    return surf


def _draw_legs(surf, gx, gy, idx, mode, s):
    """Four legs with alternating walk swing."""
    # (x-offset from center, phase offset)
    configs = [
        (-14 * s, 0.00),
        ( -5 * s, math.pi),
        (  5 * s, math.pi),
        ( 14 * s, 0.00),
    ]
    phase = (idx * math.pi / 2) if mode in ('walk', 'react') else 0

    for x_off, ph in configs:
        swing = int(3 * s * math.sin(phase + ph))
        lx    = gx + x_off
        top   = gy - 10 * s + swing
        leg_h = 10 * s - swing
        pygame.draw.rect(surf, CAT_BODY,
                         pygame.Rect(lx - 3 * s, top, 6 * s, leg_h),
                         border_radius=2 * s)
        # paw
        pygame.draw.ellipse(surf, CAT_BODY,
                            pygame.Rect(lx - 4 * s, gy - 4 * s + swing // 2,
                                        8 * s, 4 * s))


def _draw_tail(surf, tx, ty, sway_deg, s):
    """Curved tail drawn as a sequence of shrinking circles."""
    ang = math.radians(sway_deg) + math.pi / 2
    for i in range(10):
        t   = i / 9.0
        cur = ang + t * 0.8
        px  = tx + int(i * 2.8 * s * math.cos(cur))
        py  = ty - int(i * 2.0 * s * math.sin(cur))
        r   = max(1, int((4.5 - i * 0.38) * s))
        pygame.draw.circle(surf, CAT_BODY, (px, py), r)


class CustomSprite:
    """
    Drop-in replacement for CatSprite that uses externally loaded frames.

    Parameters
    ----------
    frames : dict[str, list[pygame.Surface]]
        Must contain at least one of: "walk", "idle", "react".
        Missing states fall back in order: react→walk→idle.
    fps : int
        Animation playback speed (frames per second). Default 10.
    """

    def __init__(self, frames: dict[str, list[pygame.Surface]], fps: int = 10):
        if not frames:
            raise ValueError("frames dict is empty — nothing to display")

        # Resolve each state; fall back gracefully if a state is missing
        _any = next(iter(frames.values()))
        self._surfs: dict[str, list[pygame.Surface]] = {
            "idle":  frames.get("idle",  frames.get("walk",  _any)),
            "walk":  frames.get("walk",  frames.get("idle",  _any)),
            "react": frames.get("react", frames.get("walk",  _any)),
        }

        # Pre-flipped versions (facing left) — stable objects → stable id() → cache hits
        self._surfs_L: dict[str, list[pygame.Surface]] = {
            state: [pygame.transform.flip(f, True, False) for f in surf_list]
            for state, surf_list in self._surfs.items()
        }

        # Derive sprite size from the first frame
        first = self._surfs["idle"][0]
        self.width  = first.get_width()
        self.height = first.get_height()

        self._ticks_per_frame = max(1, 60 // fps)  # assumes 60 FPS game loop
        self._frame = 0
        self._tick  = 0
        self._mode  = "idle"


    def update(self, moving: bool, reacting: bool = False):
        new_mode = "react" if reacting else ("walk" if moving else "idle")
        if new_mode != self._mode:
            self._mode  = new_mode
            self._frame = 0
            self._tick  = 0
            return

        self._tick += 1
        if self._tick >= self._ticks_per_frame:
            self._tick  = 0
            n           = len(self._surfs[self._mode])
            self._frame = (self._frame + 1) % n

    def get_current_frame(self, facing_right: bool = True) -> pygame.Surface:
        """Return the pre-rendered Surface for this frame+orientation (stable object)."""
        surfs = self._surfs if facing_right else self._surfs_L
        return surfs[self._mode][self._frame % len(surfs[self._mode])]

    def draw(self, surface: pygame.Surface, x: int, y: int, facing_right: bool):
        surface.blit(self.get_current_frame(facing_right), (x, y))
