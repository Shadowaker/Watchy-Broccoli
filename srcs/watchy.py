#!/usr/bin/env python3
"""
Watchy — a desktop pet companion for Linux / X11.

Controls
--------
  ESC           — quit
  Right-click   — quit
  Left-click on the cat — reaction jump  🐱
"""

import os
import sys
import pygame
from .pet import Pet
from .cat_sprite import CustomSprite
from .sprite_loader import load_animations
from . import x11_utils

FPS = 60

# Background fill — this colour never shows because the X11 shape makes
# everything outside the cat transparent.  Pick anything you like.
BG_COLOUR = (0, 0, 0)


def main():
    pygame.init()

    os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0" # fullscreen and frameless

    info      = pygame.display.Info()
    SW, SH    = info.current_w, info.current_h
    screen    = pygame.display.set_mode((SW, SH), pygame.NOFRAME)
    pygame.display.set_caption("Watchy")

    x11_ok  = x11_utils.init()
    wm_info = pygame.display.get_wm_info()
    wid     = wm_info.get("window", 0)

    if wid:
        x11_utils.setup_overlay(wid)
    else:
        print("  [warn] Could not get X11 window ID — overlay may not work")

    custom_frames = load_animations()
    custom_sprite = CustomSprite(custom_frames) if custom_frames else None

    pet   = Pet((SW, SH), sprite=custom_sprite)
    clock = pygame.time.Clock()

    print()
    print("🐱  Watchy is alive!  ESC / right-click to quit.")
    print()

    running = True
    while running:

        # Events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 3:          # right-click → quit
                    running = False
                elif event.button == 1:        # left-click → react
                    pet.react_to_click(event.pos)

        # Update
        mouse_pos = pygame.mouse.get_pos()
        pet.update(mouse_pos)

        # Draw
        screen.fill(BG_COLOUR)
        pet.draw(screen)

        # Per-pixel shape: only the sprite's opaque pixels are visible/clickable
        if x11_ok and wid:
            frame = pet.sprite.get_current_frame(pet.facing_right)
            x11_utils.set_pixel_shape(wid, frame, int(pet.x), int(pet.y))

        pygame.display.flip()
        clock.tick(FPS)

    x11_utils.free_all_pixmaps()
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
