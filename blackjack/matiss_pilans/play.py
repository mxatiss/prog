"""Local browser practice table for the Felt21 tournament bot."""

import json
import random
import threading
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from bot import BOT_NAME, decide_action, place_bet


STARTING_CHIPS = 1000
MIN_BET = 10
MAX_BET = 200
DECKS = 4
CUT_CARD = DECKS * 52 // 4
WEB = Path(__file__).with_name("web")
STATIC = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


def hand_value(cards):
    total = 0
    aces = 0
    for card in cards:
        rank = card[:-1]
        if rank == "A":
            total += 11
            aces += 1
        else:
            total += 10 if rank in "TJQK" else int(rank)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def shuffled_shoe():
    cards = [rank + suit for rank in "A23456789TJQK" for suit in "HCDS"] * DECKS
    random.shuffle(cards)
    return cards


class Hand:
    def __init__(self, cards, stake, was_split=False):
        self.cards = cards
        self.stake = stake
        self.was_split = was_split
        self.result = None

    @property
    def total(self):
        return hand_value(self.cards)

    @property
    def natural(self):
        return not self.was_split and len(self.cards) == 2 and self.total == 21

    def settle(self, dealer_total, dealer_natural):
        if self.total > 21:
            self.result, multiplier = "bust", 0
        elif self.natural:
            self.result, multiplier = ("push", 1) if dealer_natural else ("blackjack", 2.5)
        elif dealer_natural:
            self.result, multiplier = "loss", 0
        elif dealer_total > 21 or self.total > dealer_total:
            self.result, multiplier = "win", 2
        elif self.total == dealer_total:
            self.result, multiplier = "push", 1
        else:
            self.result, multiplier = "loss", 0
        return self.stake * multiplier


class PracticeTable:
    def __init__(self):
        self.revision = 0
        self.reset()

    def reset(self):
        self.balance = STARTING_CHIPS
        self.opening_balance = STARTING_CHIPS
        self.round = 0
        self.phase = "ready"
        self.dealer = []
        self.hands = []
        self.active = 0
        self.shoe_number = 0
        self.stake = 0
        self._reshuffle()

    def _reshuffle(self):
        self.shoe = shuffled_shoe()
        self.history = []
        self.shoe_number += 1

    def _draw(self, visible=True):
        card = self.shoe.pop()
        if visible:
            self.history.append(card)
        return card

    def deal(self, stake):
        if self.phase == "playing":
            raise ValueError("Vispirms pabeidz kārtējo raundu.")
        if type(stake) is not int or not MIN_BET <= stake <= min(MAX_BET, self.balance):
            raise ValueError("Ievadi veselu likmi no 10 līdz 200 savu žetonu robežās.")
        if len(self.shoe) <= CUT_CARD:
            self._reshuffle()

        self.round += 1
        self.stake = stake
        self.opening_balance = self.balance
        self.balance -= stake
        self.active = 0
        self.phase = "playing"
        player_card = self._draw()
        dealer_card = self._draw()
        self.hands = [Hand([player_card, self._draw()], stake)]
        self.dealer = [dealer_card, self._draw(visible=False)]
        if self.hands[0].natural:
            self._finish()

    def legal_actions(self):
        if self.phase != "playing":
            return []
        hand = self.hands[self.active]
        actions = ["HIT", "STAND"]
        if len(hand.cards) == 2 and self.balance >= hand.stake:
            actions.append("DOUBLE")
            if not hand.was_split and hand_value(hand.cards[:1]) == hand_value(hand.cards[1:]):
                actions.append("SPLIT")
        return actions

    def act(self, action):
        if action not in self.legal_actions():
            raise ValueError("Šis gājiens pašlaik nav pieejams.")
        hand = self.hands[self.active]
        if action == "HIT":
            hand.cards.append(self._draw())
            if hand.total < 21:
                return
        elif action == "DOUBLE":
            self.balance -= hand.stake
            hand.stake *= 2
            hand.cards.append(self._draw())
        elif action == "SPLIT":
            self.balance -= hand.stake
            first, second = hand.cards
            self.hands = [
                Hand([first, self._draw()], hand.stake, was_split=True),
                Hand([second, self._draw()], hand.stake, was_split=True),
            ]
            if first[:-1] == "A":
                self._finish()
            elif self.hands[0].total == 21:
                self._next_hand()
            return
        self._next_hand()

    def _next_hand(self):
        self.active += 1
        if self.active < len(self.hands) and self.hands[self.active].total < 21:
            return
        self._finish()

    def _finish(self):
        self.history.append(self.dealer[1])
        dealer_natural = hand_value(self.dealer) == 21
        while hand_value(self.dealer) < 17:
            self.dealer.append(self._draw())
        dealer_total = hand_value(self.dealer)
        for hand in self.hands:
            self.balance += hand.settle(dealer_total, dealer_natural)
        self.phase = "settled"

    def hint(self):
        actions = self.legal_actions()
        if actions:
            return {"action": decide_action(
                self.hands[self.active].cards, self.dealer[0], self.history,
                "DOUBLE" in actions, "SPLIT" in actions,
            )}
        if self.balance < MIN_BET:
            raise ValueError("Lai turpinātu, sāc jaunu spēli.")
        history = self.history if len(self.shoe) > CUT_CARD else []
        decks_left = len(self.shoe) / 52 if history else DECKS
        return {"bet": place_bet(int(self.balance), history, decks_left)}

    def snapshot(self):
        dealer = [self.dealer[0], None] if self.phase == "playing" else self.dealer[:]
        return {
            "revision": self.revision,
            "phase": self.phase,
            "balance": self.balance,
            "round": self.round,
            "stake": self.stake,
            "shoe": self.shoe_number,
            "cardsRemaining": len(self.shoe),
            "dealer": dealer,
            "dealerTotal": hand_value([card for card in dealer if card]) if dealer else None,
            "active": self.active if self.phase == "playing" else None,
            "hands": [
                {"cards": hand.cards[:], "total": hand.total,
                 "stake": hand.stake, "result": hand.result}
                for hand in self.hands
            ],
            "delta": self.balance - self.opening_balance if self.phase == "settled" else None,
            "legal": self.legal_actions(),
            "bot": BOT_NAME,
        }


class PracticeServer(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), PracticeHandler)
        self.table = PracticeTable()
        self.lock = threading.Lock()
        self.origin = f"http://127.0.0.1:{self.server_port}"


class PracticeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/table":
            with self.server.lock:
                state = self.server.table.snapshot()
            self._json(200, {"state": state})
            return
        if self.path not in STATIC:
            self.send_error(404)
            return
        filename, content_type = STATIC[self.path]
        self._respond(200, content_type, (WEB / filename).read_bytes())

    def do_POST(self):
        if self.path != "/api/table":
            self.send_error(404)
            return
        if self.headers.get("Origin") != self.server.origin:
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError
        except (ValueError, UnicodeError):
            self._json(400, {"error": "Nederīgs pieprasījums."})
            return

        table = self.server.table
        with self.server.lock:
            if request.get("revision") != table.revision:
                self._json(409, {"state": table.snapshot(), "error": "Galds ir atjaunināts."})
                return
            try:
                operation = request.get("operation")
                if operation == "hint":
                    self._json(200, {"hint": table.hint()})
                    return
                if operation == "deal":
                    table.deal(request.get("bet"))
                elif operation == "act":
                    table.act(request.get("action"))
                elif operation == "reset":
                    table.reset()
                else:
                    raise ValueError("Nezināma darbība.")
            except ValueError as exc:
                self._json(400, {"error": str(exc), "state": table.snapshot()})
                return
            table.revision += 1
            self._json(200, {"state": table.snapshot()})

    def _json(self, status, payload):
        self._respond(status, "application/json", json.dumps(payload).encode("utf-8"))

    def _respond(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        pass


def main():
    with PracticeServer() as server:
        print(f"Felt21 treniņgalds → {server.origin}", flush=True)
        print("Lai aizvērtu galdu, spied Ctrl+C.", flush=True)
        webbrowser.open(server.origin)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
