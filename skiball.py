#!/usr/bin/env python3
"""A colorful skee-ball game for Linux terminals."""

from __future__ import annotations

import os
import random
import select
import sys
import termios
import time
import tty
from dataclasses import dataclass
from typing import Iterable


LANE_WIDTH = 45
LANE_HEIGHT = 18
MIN_COLUMNS = 50
MIN_ROWS = 26
BALLS_PER_GAME = 9
GUTTER_POINTS = 50
GUTTER_POSITIONS = (1.0, LANE_WIDTH - 2.0)
MISS_POSITION = 18.0
TARGETS = (
    (5, 100),
    (13, 250),
    (22, 500),
    (31, 250),
    (39, 100),
)


@dataclass(frozen=True)
class Shot:
    position: float
    points: int
    result: str


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def target_score(position: float) -> int:
    """Return the score for a ball landing at a horizontal position."""
    for center, points in TARGETS:
        if abs(position - center) <= 2:
            return points
    return 0


def resolve_shot(
    selected_target: int, rng: random.Random | None = None
) -> Shot:
    """Choose a landing result, biased toward the player's selected target."""
    if not 0 <= selected_target < len(TARGETS):
        raise ValueError("selected target is out of range")

    rng = rng or random.Random()
    outcomes: list[Shot] = []
    weights: list[int] = []
    for index, (position, points) in enumerate(TARGETS):
        if index == selected_target:
            result = f"Hit the {points}-point target!"
            weight = 50
        elif abs(index - selected_target) == 1:
            result = f"Drifted into the {points}-point target!"
            weight = 12
        else:
            result = f"Drifted into the {points}-point target!"
            weight = 5
        outcomes.append(Shot(position, points, result))
        weights.append(weight)

    gutter_position = rng.choice(GUTTER_POSITIONS)
    outcomes.append(
        Shot(gutter_position, GUTTER_POINTS, "In the gutter! 50 points!")
    )
    weights.append(10)
    outcomes.append(Shot(MISS_POSITION, 0, "Missed the targets!"))
    weights.append(6)

    return rng.choices(outcomes, weights=weights, k=1)[0]


def shot_path(shot: Shot, steps: int = 16) -> Iterable[tuple[float, int]]:
    """Generate the ball positions for a shot."""
    start_x = LANE_WIDTH / 2
    end_x = shot.position

    for step in range(steps):
        progress = step / max(1, steps - 1)
        x = start_x + (end_x - start_x) * progress
        x = clamp(x, 1, LANE_WIDTH - 2)
        y = round(LANE_HEIGHT - 1 - progress * (LANE_HEIGHT - 2))
        yield x, y


def read_key(timeout: float = 0.05) -> str | None:
    if not select.select([sys.stdin], [], [], timeout)[0]:
        return None
    key = os.read(sys.stdin.fileno(), 1)
    if key == b"\x1b":
        # Consume a simple arrow-key escape sequence when available.
        if select.select([sys.stdin], [], [], 0.01)[0]:
            os.read(sys.stdin.fileno(), 1)
            if select.select([sys.stdin], [], [], 0.01)[0]:
                direction = os.read(sys.stdin.fileno(), 1)
                return {b"A": "UP", b"B": "DOWN", b"C": "RIGHT", b"D": "LEFT"}.get(
                    direction, "ESC"
                )
        return "ESC"
    return key.decode("utf-8", errors="ignore").lower()


class Game:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.score = 0
        self.balls = BALLS_PER_GAME
        self.selected_target = 2
        self.message = "Choose a target with ←/→, then press SPACE to roll!"
        self.tick = 0

    def handle_key(self, key: str | None) -> bool:
        key = key.lower() if key else key
        if key in {"q", "esc"}:
            return False
        if key == "left":
            self.selected_target = (self.selected_target - 1) % len(TARGETS)
            self.message = "Target selected"
        elif key == "right":
            self.selected_target = (self.selected_target + 1) % len(TARGETS)
            self.message = "Target selected"
        elif key == "r":
            self.reset()
        elif key in {" ", "\r", "\n"}:
            self.roll()
        return True

    def roll(self) -> None:
        if self.balls <= 0:
            return

        self.balls -= 1
        shot = resolve_shot(self.selected_target)
        trail: list[tuple[float, int]] = []
        for x, y in shot_path(shot, steps=18):
            trail.append((x, y))
            if not draw_frame(self, x, y, trail[-5:]):
                return
            time.sleep(0.045)

        self.score += shot.points
        self.message = shot.result

        if self.balls == 0:
            self.message += "  Game over!"

    def run(self) -> None:
        while True:
            while self.balls > 0:
                if not draw_frame(self):
                    if not self.wait_for_resize():
                        return
                    continue
                key = read_key()
                if not self.handle_key(key):
                    return

            if not draw_frame(self):
                if not self.wait_for_resize():
                    return
            while True:
                key = read_key(0.1)
                if key == "r":
                    self.reset()
                    break
                if key in {"q", "esc", " ", "\r", "\n"}:
                    return

    def wait_for_resize(self) -> bool:
        while not terminal_fits():
            draw_resize_message()
            key = read_key(0.1)
            if key in {"q", "esc"}:
                return False
        return True


def lane_lines(
    game: Game,
    ball_x: float | None = None,
    ball_y: int | None = None,
    trail: list[tuple[float, int]] | None = None,
) -> list[str]:
    rows = [[" "] * LANE_WIDTH for _ in range(LANE_HEIGHT)]

    for x in range(1, LANE_WIDTH - 1):
        rows[-1][x] = "═"
        rows[0][x] = "═"
    for y in range(LANE_HEIGHT):
        rows[y][0] = "║"
        rows[y][-1] = "║"
    rows[0][0] = "╔"
    rows[0][-1] = "╗"
    rows[-1][0] = "╚"
    rows[-1][-1] = "╝"

    for center, points in TARGETS:
        label = str(points)
        start = center - len(label) // 2
        for index, character in enumerate(label):
            rows[1][start + index] = character
        for offset in (-2, 2):
            rows[2][center + offset] = "·"
        rows[2][center] = "○"

    for center, _ in TARGETS:
        rows[3][center] = "▼" if center == TARGETS[game.selected_target][0] else " "

    for x, y in trail or []:
        if rows[y][round(x)] == " ":
            rows[y][round(x)] = "•"

    if ball_x is not None and ball_y is not None:
        rows[ball_y][round(ball_x)] = "●"

    return ["".join(row) for row in rows]


def styled_lane(rows: list[str], tick: int) -> list[str]:
    styled = []
    for row in rows:
        output = []
        for character in row:
            if character in "╔╗╚╝║═":
                output.append(f"\x1b[36m{character}\x1b[0m")
            elif character.isdigit():
                color = 93 if tick % 2 else 33
                output.append(f"\x1b[1;{color}m{character}\x1b[0m")
            elif character in "○·▼":
                output.append(f"\x1b[1;33m{character}\x1b[0m")
            elif character == "●":
                output.append(f"\x1b[1;95m{character}\x1b[0m")
            elif character == "•":
                output.append(f"\x1b[35m{character}\x1b[0m")
            else:
                output.append(character)
        styled.append("".join(output))
    return styled


def terminal_size() -> tuple[int, int]:
    size = os.get_terminal_size(sys.stdout.fileno())
    return size.columns, size.lines


def terminal_fits() -> bool:
    columns, rows = terminal_size()
    return columns >= MIN_COLUMNS and rows >= MIN_ROWS


def draw_resize_message() -> None:
    columns, rows = terminal_size()
    lines = [
        "\x1b[H\x1b[2J",
        "\x1b[1;31mSkiterm is hidden until the terminal is large enough.\x1b[0m",
        "",
        f"Current: {columns}x{rows}",
        f"Required: {MIN_COLUMNS}x{MIN_ROWS}",
        "",
        "\x1b[1;33mResize this terminal, or press Q to quit.\x1b[0m",
    ]
    sys.stdout.write("\r\n".join(lines))
    sys.stdout.flush()


def draw_frame(
    game: Game,
    ball_x: float | None = None,
    ball_y: int | None = None,
    trail: list[tuple[float, int]] | None = None,
) -> bool:
    if not terminal_fits():
        draw_resize_message()
        return False

    game.tick += 1
    title_colors = (36, 35, 34)
    title_color = title_colors[game.tick % len(title_colors)]
    lane = styled_lane(lane_lines(game, ball_x, ball_y, trail), game.tick)

    lines = [
        "\x1b[H\x1b[2J",
        f"\x1b[1;{title_color}m           SKITERM - TERMINAL SKEE-BALL\x1b[0m",
        f"Score: \x1b[1;33m{game.score:6d}\x1b[0m   "
        f"Balls: \x1b[1;32m{game.balls}\x1b[0m",
        "",
        *lane,
        "",
        f"\x1b[1;35mTARGET\x1b[0m "
        f"{TARGETS[game.selected_target][1]} points",
        f"\x1b[1;35m{game.message}\x1b[0m",
        "\x1b[36m←/→ select target   SPACE roll   R reset   Q quit\x1b[0m",
    ]
    sys.stdout.write("\r\n".join(lines))
    sys.stdout.flush()
    return True


def main() -> int:
    if not sys.stdin.isatty():
        print("Skiterm needs an interactive Linux terminal.", file=sys.stderr)
        return 1

    original = termios.tcgetattr(sys.stdin.fileno())
    try:
        tty.setraw(sys.stdin.fileno())
        sys.stdout.write("\x1b[?25l")
        sys.stdout.flush()
        Game().run()
    finally:
        termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, original)
        sys.stdout.write("\x1b[?25h\x1b[0m\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
