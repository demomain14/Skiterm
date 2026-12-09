import unittest

from skiball import (
    LANE_WIDTH,
    MIN_COLUMNS,
    MIN_ROWS,
    Game,
    Shot,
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
        for aim in (-1.0, 0.0, 1.0):
            for x, _ in shot_path(Shot(aim, 1.0), steps=20):
                self.assertGreaterEqual(x, 2)
                self.assertLess(x, LANE_WIDTH - 2)

    def test_shot_moves_toward_selected_side(self):
        left_end = list(shot_path(Shot(-1.0, 0.8), steps=20))[-1][0]
        right_end = list(shot_path(Shot(1.0, 0.8), steps=20))[-1][0]
        self.assertLess(left_end, right_end)

    def test_aim_reaches_the_expected_target_zone(self):
        left_end = list(shot_path(Shot(-1.0, 0.55), steps=20))[-1][0]
        center_end = list(shot_path(Shot(0.0, 0.55), steps=20))[-1][0]
        right_end = list(shot_path(Shot(1.0, 0.55), steps=20))[-1][0]
        self.assertEqual(target_score(left_end), 100)
        self.assertEqual(target_score(center_end), 500)
        self.assertEqual(target_score(right_end), 100)

    def test_arrow_keys_change_aim(self):
        game = Game()
        game.handle_key("LEFT")
        self.assertEqual(game.aim, -0.25)
        game.handle_key("RIGHT")
        self.assertEqual(game.aim, 0.0)

    def test_minimum_terminal_size_is_large_enough_for_game(self):
        self.assertGreaterEqual(MIN_COLUMNS, LANE_WIDTH + 2)
        self.assertGreaterEqual(MIN_ROWS, 26)


if __name__ == "__main__":
    unittest.main()
