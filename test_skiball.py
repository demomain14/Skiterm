import io
import unittest
from unittest.mock import patch

from skiball import (
    LANE_WIDTH,
    MIN_COLUMNS,
    MIN_ROWS,
    GUTTER_POINTS,
    Game,
    Shot,
    resolve_shot,
    shot_path,
    target_score,
)


class SkiballTests(unittest.TestCase):
    def test_scores_each_target(self):
        self.assertEqual(target_score(5), 100)
        self.assertEqual(target_score(13), 250)
        self.assertEqual(target_score(22), 500)
        self.assertEqual(target_score(31), 250)
        self.assertEqual(target_score(39), 100)
        self.assertEqual(target_score(0), 0)

    def test_shot_stays_inside_lane(self):
        for position in (1.0, LANE_WIDTH / 2, LANE_WIDTH - 2.0):
            for x, _ in shot_path(Shot(position, 50, "test"), steps=20):
                self.assertGreaterEqual(x, 1)
                self.assertLess(x, LANE_WIDTH - 1)

    def test_shot_moves_toward_selected_target(self):
        left_end = list(shot_path(Shot(5.0, 100, "test"), steps=20))[-1][0]
        right_end = list(shot_path(Shot(39.0, 100, "test"), steps=20))[-1][0]
        self.assertLess(left_end, right_end)

    def test_arrow_keys_change_selected_target(self):
        game = Game()
        game.handle_key("LEFT")
        self.assertEqual(game.selected_target, 1)
        game.handle_key("RIGHT")
        self.assertEqual(game.selected_target, 2)

    def test_reset_hotkey_restores_a_new_game(self):
        game = Game()
        game.score = 400
        game.balls = 2
        game.selected_target = 4

        game.handle_key("R")

        self.assertEqual(game.score, 0)
        self.assertEqual(game.balls, 9)
        self.assertEqual(game.selected_target, 2)

    def test_resolver_can_select_the_gutter_outcome(self):
        class StubRandom:
            def choice(self, choices):
                return choices[-1]

            def choices(self, outcomes, weights, k):
                return [outcomes[-2]]

        shot = resolve_shot(2, StubRandom())

        self.assertEqual(shot.points, GUTTER_POINTS)
        self.assertIn("gutter", shot.result.lower())

    def test_resolver_miss_does_not_land_on_a_target(self):
        class StubRandom:
            def choice(self, choices):
                return choices[0]

            def choices(self, outcomes, weights, k):
                return [outcomes[-1]]

        shot = resolve_shot(2, StubRandom())

        self.assertEqual(shot.points, 0)
        self.assertEqual(target_score(shot.position), 0)

    def test_minimum_terminal_size_is_large_enough_for_game(self):
        self.assertGreaterEqual(MIN_COLUMNS, LANE_WIDTH + 2)
        self.assertGreaterEqual(MIN_ROWS, 26)

    def test_frame_rows_return_to_column_zero(self):
        from skiball import draw_frame

        output = io.StringIO()
        with (
            patch("skiball.terminal_fits", return_value=True),
            patch("skiball.sys.stdout", output),
        ):
            draw_frame(Game())

        rendered = output.getvalue()
        self.assertIn("\r\n", rendered)
        self.assertNotIn("\n", rendered.replace("\r\n", ""))


if __name__ == "__main__":
    unittest.main()
