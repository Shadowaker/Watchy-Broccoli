"""
pet.py — Behaviour state machine for the desktop pet.

States
------
IDLE     — standing still, tail wagging
WALKING  — strolling left/right, bounces off screen edges
FOLLOW   — chasing the mouse cursor (horizontally, stays on ground)
REACT    — parabolic jump triggered by left-clicking the cat
"""

import math
import random
import pygame
from enum import Enum, auto
from .cat_sprite import CatSprite


class State(Enum):
    IDLE    = auto()
    WALKING = auto()
    FOLLOW  = auto()
    REACT   = auto()


class Pet:
    WALK_SPEED    = 2.0   # px / frame while wandering
    FOLLOW_SPEED  = 4.5   # px / frame while chasing mouse
    FOLLOW_RADIUS = 250   # px — start following when mouse is within this range
    STOP_RADIUS   = 80    # px — stop chasing when this close (horizontal)
    JUMP_HEIGHT   = 45    # px — peak of jump
    JUMP_FRAMES   = 50    # frames for the full jump arc

    def __init__(self, screen_size: tuple[int, int], sprite=None):
        self.sw, self.sh = screen_size
        self.sprite      = sprite if sprite is not None else CatSprite()

        # Ground level: bottom of screen minus a small margin
        self.ground_y = float(self.sh - self.sprite.height - 10)

        # Start somewhere in the middle third of the screen
        mid_lo = self.sw // 3
        mid_hi = 2 * self.sw // 3
        self.x = float(random.randint(mid_lo, mid_hi))
        self.y = self.ground_y

        self.facing_right = True
        self.state        = State.IDLE

        # Wander timers
        self._ticks = 0
        self._limit = random.randint(80, 160)
        self._walk_dir = random.choice([-1, 1])

        # Jump
        self._jump_tick = 0

    def update(self, mouse_pos: tuple[int, int]):
        mx, _ = mouse_pos
        h_dist = abs(mx - (self.x + self.sprite.width / 2))

        if self.state == State.REACT:
            self._do_react()
        elif h_dist < self.FOLLOW_RADIUS:
            if self.state != State.FOLLOW:
                # Just entered follow range
                self.state  = State.FOLLOW
                self._ticks = 0
            self._do_follow(mx)
        else:
            if self.state == State.FOLLOW:
                # Just left follow range → cool off with idle
                self.state  = State.IDLE
                self._ticks = 0
                self._limit = random.randint(60, 120)
            self._do_wander()

        # Keep on the ground (except during jump)
        if self.state != State.REACT:
            self.y = self.ground_y

        # Clamp horizontally
        self.x = max(0.0, min(float(self.sw - self.sprite.width), self.x))

        # Update sprite animation
        moving   = self.state in (State.WALKING, State.FOLLOW)
        reacting = self.state == State.REACT
        self.sprite.update(moving, reacting)

    def react_to_click(self, pos: tuple[int, int]):
        """Trigger jump if the click hit the cat's bounding box."""
        rx, ry, rw, rh = self.get_rect()
        if rx <= pos[0] <= rx + rw and ry <= pos[1] <= ry + rh:
            self.state      = State.REACT
            self._jump_tick = 0

    def get_rect(self) -> tuple[int, int, int, int]:
        """Return (x, y, width, height) in screen coordinates."""
        return (int(self.x), int(self.y), self.sprite.width, self.sprite.height)

    def draw(self, surface: pygame.Surface):
        self.sprite.draw(surface, int(self.x), int(self.y), self.facing_right)

    def _do_wander(self):
        self._ticks += 1

        if self.state == State.IDLE:
            if self._ticks >= self._limit:
                self.state     = State.WALKING
                self._walk_dir = random.choice([-1, 1])
                self._ticks    = 0
                self._limit    = random.randint(100, 260)

        elif self.state == State.WALKING:
            self.x            += self._walk_dir * self.WALK_SPEED
            self.facing_right  = self._walk_dir > 0

            # Bounce off screen edges
            if self.x <= 0:
                self.x         = 0
                self._walk_dir = 1
            elif self.x >= self.sw - self.sprite.width:
                self.x         = float(self.sw - self.sprite.width)
                self._walk_dir = -1

            if self._ticks >= self._limit:
                self.state  = State.IDLE
                self._ticks = 0
                self._limit = random.randint(80, 200)

    def _do_follow(self, mx: int):
        cat_cx = self.x + self.sprite.width / 2
        dx     = mx - cat_cx

        if abs(dx) <= self.STOP_RADIUS:
            return  # close enough — sit still

        step               = math.copysign(self.FOLLOW_SPEED, dx)
        self.x            += step
        self.facing_right  = dx > 0

    def _do_react(self):
        t      = self._jump_tick / self.JUMP_FRAMES
        # Parabolic arc: y(t) = ground - height * 4t(1-t)
        self.y  = self.ground_y - self.JUMP_HEIGHT * 4 * t * (1 - t)
        self._jump_tick += 1

        if self._jump_tick > self.JUMP_FRAMES:
            self.y          = self.ground_y
            self._jump_tick = 0
            self.state      = State.IDLE
            self._ticks     = 0
            self._limit     = random.randint(60, 120)
