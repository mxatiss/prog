import unittest
from unittest.mock import patch

from bot import BOT_NAME, decide_action, place_bet
from play import CUT_CARD, PracticeTable


class BotTests(unittest.TestCase):
    def test_bets_stay_within_tournament_limits(self):
        self.assertTrue(BOT_NAME.isascii())
        history = [rank + suit for rank in "23456" for suit in "HCDS"] * 4
        for bankroll in (10, 19, 35, 1000, 10000):
            for seen in ([], history):
                with self.subTest(bankroll=bankroll, seen=len(seen)):
                    bet = place_bet(bankroll, seen, (208 - len(seen)) / 52)
                    self.assertIs(type(bet), int)
                    self.assertLessEqual(10, bet)
                    self.assertLessEqual(bet, min(200, bankroll))
        self.assertGreater(place_bet(1000, history, (208 - len(history)) / 52), 10)

    def test_common_tournament_actions(self):
        cases = (
            (["8S", "8H"], "6D", "SPLIT"),
            (["5S", "6H"], "5D", "DOUBLE"),
            (["8S", "8H"], "KD", "HIT"),
            (["TS", "8H"], "6D", "STAND"),
            (["AS", "KH"], "AD", "STAND"),
        )
        for hand, upcard, expected in cases:
            with self.subTest(hand=hand, upcard=upcard):
                self.assertEqual(decide_action(hand, upcard, [*hand, upcard], True, True), expected)
                self.assertIn(decide_action(hand, upcard, [*hand, upcard], False, False), {"HIT", "STAND"})

    def test_does_not_modify_caller_data(self):
        hand = ["AS", "6H"]
        history = ["4D", "AS", "6H", "5D"]
        decide_action(hand, "5D", history, True, False)
        place_bet(1000, history, (208 - len(history)) / 52)
        self.assertEqual(hand, ["AS", "6H"])
        self.assertEqual(history, ["4D", "AS", "6H", "5D"])


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.table = PracticeTable()

    def deal(self, *cards, stake=10):
        self.table.shoe = ["2S"] * 60 + list(reversed(cards))
        self.table.deal(stake)

    def test_hole_card_and_soft_17(self):
        self.deal("KH", "AH", "8S", "6D", "4C")
        self.assertEqual(self.table.snapshot()["dealer"], ["AH", None])
        self.assertNotIn("6D", self.table.history)
        self.table.act("STAND")
        self.assertEqual(self.table.dealer, ["AH", "6D"])
        self.assertEqual(self.table.balance, 1010)
        self.assertIn("6D", self.table.history)

    def test_odd_blackjack_bet_preserves_half_chip(self):
        self.deal("AS", "TS", "KH", "7C", stake=11)
        self.assertEqual(self.table.balance, 1016.5)
        self.assertEqual(self.table.snapshot()["delta"], 16.5)

    def test_two_naturals_push(self):
        self.deal("AS", "AH", "KH", "QC")
        self.assertEqual(self.table.snapshot()["hands"][0]["result"], "push")
        self.assertEqual(self.table.balance, 1000)

    def test_split_aces_get_one_card_and_pay_even_money(self):
        self.deal("AS", "TH", "AD", "7C", "KH", "9D")
        self.table.act("SPLIT")
        self.assertEqual(self.table.phase, "settled")
        self.assertEqual([hand.result for hand in self.table.hands], ["win", "win"])
        self.assertEqual([len(hand.cards) for hand in self.table.hands], [2, 2])
        self.assertEqual(self.table.balance, 1020)

    def test_split_then_double(self):
        self.deal("8S", "TH", "8D", "7C", "3H", "9D", "KS")
        self.table.act("SPLIT")
        self.assertEqual(self.table.legal_actions(), ["HIT", "STAND", "DOUBLE"])
        self.table.act("DOUBLE")
        self.assertEqual(self.table.snapshot()["active"], 1)
        self.table.act("STAND")
        self.assertEqual(self.table.balance, 1020)
        self.assertEqual([hand.stake for hand in self.table.hands], [20, 10])

    def test_dealer_natural_takes_doubled_bet(self):
        self.deal("5S", "AH", "6D", "TC", "KH")
        self.table.act("DOUBLE")
        self.assertEqual(self.table.balance, 980)
        self.assertEqual(self.table.hands[0].result, "loss")

    def test_illegal_action_and_unaffordable_bet_preserve_state(self):
        for stake in (True, 10.0, 9, 201):
            before = self.table.snapshot()
            with self.assertRaises(ValueError):
                self.table.deal(stake)
            self.assertEqual(before, self.table.snapshot())
        self.table.balance = 17
        self.deal("8S", "TH", "8D", "7C")
        before = self.table.snapshot()
        with self.assertRaises(ValueError):
            self.table.act("SPLIT")
        self.assertEqual(before, self.table.snapshot())

    def test_cut_card_starts_new_shoe_before_deal(self):
        self.table.shoe = ["4D"] * CUT_CARD
        self.table.history = ["4D"]
        replacement = ["2S"] * 60 + ["7C", "8D", "TH", "8S"]
        with patch("play.shuffled_shoe", return_value=replacement):
            self.table.deal(10)
        self.assertEqual(self.table.shoe_number, 2)
        self.assertEqual(self.table.history, ["8S", "TH", "8D"])


if __name__ == "__main__":
    unittest.main()
