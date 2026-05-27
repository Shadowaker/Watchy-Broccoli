"""
x11_utils.py — X11 window helpers using ctypes.

Window overlay
--------------
  setup_overlay(wid)
      Make the window always-on-top, sticky, hidden from taskbar.

Per-pixel transparency / click-through  (SHAPE extension)
----------------------------------------------------------
  set_pixel_shape(wid, surf, sx, sy)
      Sets the window's bounding & input shape to the non-transparent pixels
      of `surf` positioned at screen offset (sx, sy).

      Pass the ALREADY-FLIPPED surface so id(surf) is stable across frames
      and the pixmap cache always hits after the first render.

  free_all_pixmaps()
      Release all cached X11 Pixmaps. Call once on exit.

How it works
------------
  XShapeCombineMask(src=None, op=Set)   → shape = empty  (fully transparent)
  XShapeCombineMask(src=pixmap, op=Union, offset=(sx,sy)) → add sprite pixels

  Pixmaps are sprite-sized (~2 KB each), created once per unique Surface,
  stored in the X server.  No full-screen allocation per frame.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import subprocess
import time



class XRectangle(ctypes.Structure):
    _fields_ = [
        ("x",      ctypes.c_short),
        ("y",      ctypes.c_short),
        ("width",  ctypes.c_ushort),
        ("height", ctypes.c_ushort),
    ]


# XShape kind constants
_SK_BOUNDING = 0
_SK_INPUT    = 2

# XShape op constants
_SO_SET   = 0
_SO_UNION = 1


_libX11      : ctypes.CDLL | None = None
_libXext     : ctypes.CDLL | None = None
_display                          = None   # void*  (X11 Display*)
_root_window : int                = 0
_x11_ok      : bool               = False

# id(pygame.Surface) → X11 Pixmap XID (int)
_pixmap_cache: dict[int, int]     = {}


def init() -> bool:
    global _libX11, _libXext, _display, _root_window, _x11_ok

    try:
        x11_name  = ctypes.util.find_library("X11")  or "libX11.so.6"
        xext_name = ctypes.util.find_library("Xext") or "libXext.so.6"

        _libX11  = ctypes.CDLL(x11_name)
        _libXext = ctypes.CDLL(xext_name)

        # libX11
        _libX11.XOpenDisplay.restype    = ctypes.c_void_p
        _libX11.XOpenDisplay.argtypes   = [ctypes.c_char_p]
        _libX11.XFlush.restype          = ctypes.c_int
        _libX11.XFlush.argtypes         = [ctypes.c_void_p]
        _libX11.XDefaultScreen.restype  = ctypes.c_int
        _libX11.XDefaultScreen.argtypes = [ctypes.c_void_p]
        _libX11.XRootWindow.restype     = ctypes.c_ulong
        _libX11.XRootWindow.argtypes    = [ctypes.c_void_p, ctypes.c_int]

        _libX11.XCreatePixmapFromBitmapData.restype  = ctypes.c_ulong
        _libX11.XCreatePixmapFromBitmapData.argtypes = [
            ctypes.c_void_p,   # Display*
            ctypes.c_ulong,    # Drawable  (root window)
            ctypes.c_char_p,   # data      (1-bit packed bitmap)
            ctypes.c_uint,     # width
            ctypes.c_uint,     # height
            ctypes.c_ulong,    # fg  (1 = opaque bit)
            ctypes.c_ulong,    # bg  (0 = transparent bit)
            ctypes.c_uint,     # depth (must be 1)
        ]
        _libX11.XFreePixmap.restype  = ctypes.c_int
        _libX11.XFreePixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]

        # libXext (SHAPE)
        _libXext.XShapeCombineMask.argtypes = [
            ctypes.c_void_p,  # Display*
            ctypes.c_ulong,   # Window dest
            ctypes.c_int,     # dest_kind  (bounding / input)
            ctypes.c_int,     # x_offset
            ctypes.c_int,     # y_offset
            ctypes.c_ulong,   # Pixmap src  (0 = X.None)
            ctypes.c_int,     # op
        ]
        # n_rects=0 + ShapeSet → empty region (used to clear the shape)
        _libXext.XShapeCombineRectangles.argtypes = [
            ctypes.c_void_p,  # Display*
            ctypes.c_ulong,   # Window dest
            ctypes.c_int,     # dest_kind
            ctypes.c_int,     # x_offset
            ctypes.c_int,     # y_offset
            ctypes.c_void_p,  # XRectangle* (NULL when n=0)
            ctypes.c_int,     # n_rects
            ctypes.c_int,     # op
            ctypes.c_int,     # ordering
        ]

        # Open display & cache root window
        _display = _libX11.XOpenDisplay(None)
        if not _display:
            print("  [x11] XOpenDisplay returned NULL")
            return False

        screen       = _libX11.XDefaultScreen(_display)
        _root_window = int(_libX11.XRootWindow(_display, screen))

        _x11_ok = True
        print("✓ X11 initialised (per-pixel SHAPE ready)")
        return True

    except Exception as exc:
        print(f"  [x11] init failed: {exc}")
        return False



def setup_overlay(wid: int):
    """Always-on-top, sticky, skip taskbar/pager, notification window type."""
    if not wid:
        return

    time.sleep(0.12)
    wid_hex = hex(wid)
    wid_str = str(wid)

    _try(["wmctrl", "-i", "-r", wid_hex, "-b", "add,above,sticky"])
    _try([
        "xprop", "-id", wid_str,
        "-f", "_NET_WM_STATE", "32a",
        "-set", "_NET_WM_STATE",
        "_NET_WM_STATE_ABOVE,_NET_WM_STATE_STICKY,"
        "_NET_WM_STATE_SKIP_TASKBAR,_NET_WM_STATE_SKIP_PAGER",
    ])
    _try([
        "xprop", "-id", wid_str,
        "-f", "_NET_WM_WINDOW_TYPE", "32a",
        "-set", "_NET_WM_WINDOW_TYPE",
        "_NET_WM_WINDOW_TYPE_NOTIFICATION",
    ])


def set_pixel_shape(wid: int, surf: "pygame.Surface", sx: int, sy: int):
    """
    Set the window's bounding and input shape to the non-transparent pixels
    of `surf`, positioned at screen offset (sx, sy).

    `surf` must be the already-flipped surface (the exact object that will be
    blitted) so that id(surf) is stable and the pixmap cache always hits.
    Pixmaps are created once per unique Surface object and reused every frame.
    """
    if not _x11_ok:
        return

    pixmap = _get_or_create_pixmap(surf)
    if not pixmap:
        return

    try:
        # 1. Clear both shapes to EMPTY.
        #    XShapeCombineRectangles with n_rects=0 and op=Set
        #    → resulting region = empty set → shape = empty (fully transparent).
        #    NOTE: XShapeCombineMask(src=None, op=Set) is WRONG here —
        #    the spec defines src=None as "infinite region", not empty.
        _libXext.XShapeCombineRectangles(_display, wid, _SK_BOUNDING, 0, 0, None, 0, _SO_SET, 0)
        _libXext.XShapeCombineRectangles(_display, wid, _SK_INPUT,    0, 0, None, 0, _SO_SET, 0)
        # 2. Union the sprite pixmap at its current screen position.
        #    empty ∪ sprite_pixels_at(sx,sy) = sprite_pixels_at(sx,sy) ✓
        _libXext.XShapeCombineMask(_display, wid, _SK_BOUNDING, sx, sy, pixmap, _SO_UNION)
        _libXext.XShapeCombineMask(_display, wid, _SK_INPUT,    sx, sy, pixmap, _SO_UNION)
        _libX11.XFlush(_display)
    except Exception:
        pass


def free_all_pixmaps():
    """Release all cached X11 Pixmaps. Call once on exit."""
    global _pixmap_cache
    if not _x11_ok:
        return
    for pxm in _pixmap_cache.values():
        try:
            _libX11.XFreePixmap(_display, ctypes.c_ulong(pxm))
        except Exception:
            pass
    _pixmap_cache.clear()


def _get_or_create_pixmap(surf: "pygame.Surface") -> int:
    key = id(surf)
    if key not in _pixmap_cache:
        _pixmap_cache[key] = _make_alpha_pixmap(surf)
    return _pixmap_cache[key]


def _make_alpha_pixmap(surf: "pygame.Surface") -> int:
    """
    Build a 1-bit X11 Pixmap from the surface's alpha channel.
    Bit = 1 where alpha > 0  (opaque),  0 where transparent.
    Format: row-major, LSB-first within each byte, rows padded to full bytes.
    """
    try:
        import numpy as np
        import pygame

        # surfarray returns shape (W, H) with [x, y] indexing
        alpha  = pygame.surfarray.array_alpha(surf)
        W, H   = alpha.shape
        stride = (W + 7) // 8          # bytes per row

        bitmap = np.zeros(H * stride, dtype=np.uint8)

        # alpha.T is (H, W) → np.where returns (y_indices, x_indices)
        ys, xs = np.where(alpha.T > 0)
        if xs.size:
            idx  = (ys * stride + xs // 8).astype(np.intp)
            bits = (1 << (xs % 8)).astype(np.uint8)
            np.bitwise_or.at(bitmap, idx, bits)

        return int(_libX11.XCreatePixmapFromBitmapData(
            _display,
            ctypes.c_ulong(_root_window),
            ctypes.c_char_p(bytes(bitmap)),
            ctypes.c_uint(W),
            ctypes.c_uint(H),
            ctypes.c_ulong(1),
            ctypes.c_ulong(0),
            ctypes.c_uint(1),
        ))

    except Exception as exc:
        print(f"  [x11] _make_alpha_pixmap failed: {exc}")
        return 0


def _try(cmd: list[str]):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        pass
