#!/usr/bin/env python3
"""A colorful skee-ball game for Linux terminals."""

from __future__ import annotations

import os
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
TARGETS = (
    (5, 100),
    (13, 250),
    (22, 500),
    (31, 250),
    (39, 100),
)


@dataclass(frozen=True)
class Shot:
    aim: float
    power: float


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def target_score(position: float) -> int:
    """Return the score for a ball landing at a horizontal position."""
    for center, points in TARGETS:
        if abs(position - center) <= 2:
            return points
    return 0


def shot_path(shot: Shot, steps: int = 16) -> Iterable[tuple[float, int]]:
    """Generate the ball positions for a shot."""
    start_x = LANE_WIDTH / 2
    end_x = start_x + clamp(shot.aim, -1.0, 1.0) * 16
    curve = (1.0 - shot.power) * 0.35

    for step in range(steps):
        progress = step / max(1, steps - 1)
        x = start_x + (end_x - start_x) * progress
        x += curve * (progress - progress * progress)
        x = clamp(x, 2, LANE_WIDTH - 3)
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
        self.score = 0
        self.balls = BALLS_PER_GAME
        self.aim = 0.0
        self.power = 0.55
        self.message = "Use arrows to aim and set power; press SPACE to roll!"
        self.tick = 0

    def handle_key(self, key: str | None) -> bool:
        key = key.lower() if key else key
        if key in {"q", "esc"}:
            return False
        if key == "left":
            self.aim = clamp(self.aim - 0.25, -1.0, 1.0)
            self.message = "Aim adjusted"
        elif key == "right":
            self.aim = clamp(self.aim + 0.25, -1.0, 1.0)
            self.message = "Aim adjusted"
        elif key == "up":
            self.power = clamp(self.power + 0.08, 0.2, 1.0)
            self.message = "Power increased"
        elif key == "down":
            self.power = clamp(self.power - 0.08, 0.2, 1.0)
            self.message = "Power reduced"
        elif key in {" ", "\r", "\n"}:
            self.roll()
        return True

    def roll(self) -> None:
        if self.balls <= 0:
            return

        self.balls -= 1
        shot = Shot(self.aim, self.power)
        steps = round(8 + 13 * (1 - shot.power))
        final_x = 0.0
        trail: list[tuple[float, int]] = []
        for x, y in shot_path(shot, steps):
            final_x = x
            trail.append((x, y))
            if not draw_frame(self, x, y, trail[-5:]):
                return
            time.sleep(0.045)

        points = target_score(final_x)
        if points:
            self.score += points
            self.message = f"Nice! {points} points!"
        else:
            self.message = "Miss! Try a different aim."

        if self.balls == 0:
            self.message += "  Game over!"

    def run(self) -> None:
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

    if ball_x is None:
        preview = list(shot_path(Shot(game.aim, game.power), steps=14))
        for x, y in preview[2:-1]:
            if rows[y][round(x)] == " ":
                rows[y][round(x)] = "·"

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
            elif character in "○·":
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
    sys.stdout.write("\n".join(lines))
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
    power_blocks = round(game.power * 10)
    power_bar = "█" * power_blocks + "░" * (10 - power_blocks)
    aim_position = round((game.aim + 1) * 10)
    aim_marker = " " * aim_position + "▲"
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
        f"\x1b[1;32mPOWER\x1b[0m [{power_bar}] {round(game.power * 100):3d}%",
        f"\x1b[1;35mAIM\x1b[0m   [{aim_marker:<20}]",
        f"\x1b[1;35m{game.message}\x1b[0m",
        "\x1b[36m←/→ aim   ↑/↓ power   SPACE roll   Q quit\x1b[0m",
    ]
    sys.stdout.write("\n".join(lines))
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
