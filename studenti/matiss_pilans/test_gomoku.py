import random
import unittest

from bot import (
    BOT_NAME, PLAYABLE, _boards, _coordinate, _bits, _winning_cells,
    get_move, swap2_final_choice, swap2_propose, swap2_respond,
)
from game import Match, winning_line


class BotTests(unittest.TestCase):
    def test_real_tactics_and_preserves_board(self):
        cases = (
            ([(7, c, "X") for c in range(4)], "X", (7, 4)),
            ([(r, 14 - r, "O") for r in range(4)], "X", (4, 10)),
            ([(r, 14, "X") for r in range(11, 15)], "X", (10, 14)),
            ([(7, c, "X") for c in (6, 7, 8)], "X", None),
        )
        for moves, player, expected in cases:
            with self.subTest(moves=moves):
                game = Match(True)
                for row, column, piece in moves:
                    game.board[row][column] = piece
                before = [row[:] for row in game.board]
                row, column = get_move(game.board, player)
                self.assertTrue(game.vacant(row, column))
                self.assertEqual(game.board, before)
                if expected:
                    self.assertEqual((row, column), expected)
                else:
                    game.board[row][column] = player
                    own, enemy = _boards(game.board)
                    self.assertGreaterEqual(
                        _winning_cells(own, PLAYABLE & ~(own | enemy)).bit_count(), 2)

    def test_winning_cells_match_board_rules_in_all_directions(self):
        rng = random.Random(31)
        for _ in range(24):
            board = [[rng.choice("___XO") for _ in range(15)] for _ in range(15)]
            black, white = _boards(board)
            empty = PLAYABLE & ~(black | white)
            for symbol, own in (("X", black), ("O", white)):
                expected = set()
                for r, c in map(_coordinate, _bits(empty)):
                    board[r][c] = symbol
                    if winning_line(board, r, c, symbol):
                        expected.add((r, c))
                    board[r][c] = "_"
                self.assertEqual(set(map(_coordinate, _bits(_winning_cells(own, empty)))), expected)

    def test_swap2_api(self):
        self.assertIsInstance(BOT_NAME, str)
        game = Match(True)
        before = [row[:] for row in game.board]
        opening = swap2_propose(game.board)
        self.assertEqual(game.board, before)
        game.opening(opening)
        before = [row[:] for row in game.board]
        response = swap2_respond(game.board)
        self.assertEqual(game.board, before)
        if response["action"] == "PLACE_TWO":
            game.opening(response["moves"])
        else:
            self.assertIn(response["action"], ("TAKE_X", "TAKE_O"))
            game.extra()
            game.place(3, 3)
            game.place(4, 4)
        before = [row[:] for row in game.board]
        self.assertIn(swap2_final_choice(game.board), ("X", "O"))
        self.assertEqual(game.board, before)


class MatchTests(unittest.TestCase):
    @staticmethod
    def opening(human_first):
        match = Match(human_first)
        for location in ((7, 7), (8, 7), (8, 8)):
            match.place(*location)
        return match

    def test_direct_choice_maps_colours_and_white_starts(self):
        for human_first, symbol, expected in (
            (False, "X", "bot"), (False, "O", "human"),
            (True, "X", "human"), (True, "O", "bot"),
        ):
            match = self.opening(human_first)
            match.choose(symbol)
            self.assertEqual((match.phase, match.actor, match.next_piece), ("play", expected, "O"))

    def test_extra_stones_return_choice_to_opener(self):
        for human_first in (True, False):
            match = self.opening(human_first)
            match.extra()
            self.assertEqual(match.next_piece, "X")
            match.place(3, 3)
            self.assertEqual(match.next_piece, "O")
            match.place(4, 4)
            self.assertEqual(match.actor, "human" if human_first else "bot")
            match.choose("O")
            self.assertEqual(match.actor, "human" if human_first else "bot")
            self.assertEqual(match.turn, "O")

    def test_malformed_batch_is_atomic(self):
        match = Match(False)
        with self.assertRaises(ValueError):
            match.opening([(7, 7, "X"), (6, 8, "O"), (7, 7, "X")])
        self.assertEqual(match.moves, [])
        self.assertTrue(match.vacant(7, 7))

    def test_six_in_a_row_wins(self):
        match = self.opening(True)
        match.choose("O")
        match.turn = "X"
        for c in (2, 3, 4, 6, 7):
            match.board[0][c] = "X"
        match.place(0, 5)
        self.assertEqual((match.phase, match.winner, len(match.line)), ("finished", "X", 6))

    def test_full_board_draw(self):
        match = self.opening(False)
        match.choose("X")
        match.board = [["X" if (r + 2 * c) % 4 < 2 else "O" for c in range(15)] for r in range(15)]
        match.moves = [(r, c, match.board[r][c]) for r in range(15) for c in range(15) if (r, c) != (14, 14)]
        match.board[14][14] = "_"
        match.place(14, 14)
        self.assertEqual((match.phase, match.winner, match.line), ("finished", None, ()))


if __name__ == "__main__":
    unittest.main()
