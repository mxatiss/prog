"""Felt21 bot for the four-deck, stand-on-soft-17 tournament."""

from functools import lru_cache


BOT_NAME = "Felt21"
_DECK = (4, 4, 4, 4, 4, 4, 4, 4, 4, 16)
_NATURAL = 6


def _rank(card: str) -> int:
    face = card[:-1]
    if face == "A":
        return 1
    if face in ("T", "J", "Q", "K"):
        return 10
    return int(face)


def _remaining(history: list[str], decks: int = 4) -> tuple[int, ...]:
    counts = [number * decks for number in _DECK]
    for card in history:
        counts[_rank(card) - 1] -= 1
    return tuple(max(0, count) for count in counts)


def _without(counts: tuple[int, ...], rank: int) -> tuple[int, ...]:
    index = rank - 1
    return counts[:index] + (counts[index] - 1,) + counts[index + 1:]


def _probabilities(counts: tuple[int, ...]) -> tuple[tuple[int, float], ...]:
    size = sum(counts)
    return tuple((rank, count / size) for rank, count in enumerate(counts, 1) if count)


def _add(total: int, soft: bool, rank: int) -> tuple[int, bool]:
    total += rank
    if rank == 1 and not soft and total <= 11:
        return total + 10, True
    if total > 21 and soft:
        return total - 10, False
    return total, soft


def _dealer_distribution(
    upcard: int, counts: tuple[int, ...], *, finite: bool
) -> tuple[float, ...]:
    # Indices represent bust, 17–21, and a two-card blackjack.
    fixed_draws = _probabilities(counts)

    def accumulate(outcomes, total, soft, shoe, weight):
        for index, chance in enumerate(finish(total, soft, shoe)):
            outcomes[index] += weight * chance

    @lru_cache(maxsize=None)
    def finish(total, soft, shoe):
        if total > 21:
            return (1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        if total >= 17:
            return tuple(float(total == score) for score in (0, 17, 18, 19, 20, 21))

        outcomes = [0.0] * 6
        draws = _probabilities(shoe) if finite else fixed_draws
        for rank, weight in draws:
            next_total, next_soft = _add(total, soft, rank)
            next_shoe = _without(shoe, rank) if finite else shoe
            accumulate(outcomes, next_total, next_soft, next_shoe, weight)
        return tuple(outcomes)

    outcomes = [0.0] * 7
    for hole, weight in fixed_draws:
        total, soft = _add(*_add(0, False, upcard), hole)
        if total == 21:
            outcomes[_NATURAL] += weight
        else:
            shoe = _without(counts, hole) if finite else counts
            accumulate(outcomes, total, soft, shoe, weight)
    # The mutually recursive closures can otherwise retain their caches until GC.
    finish.cache_clear()
    return tuple(outcomes)


class _Forecast:
    def __init__(self, draws, dealer):
        self.draws = draws
        self.natural = dealer[_NATURAL]
        self.stands = tuple(
            dealer[0] - self.natural + sum(
                chance * ((total > score) - (total < score))
                for score, chance in enumerate(dealer[1:6], 17)
            )
            for total in range(22)
        )
        self.continuations = {}

    def stand(self, total: int) -> float:
        return self.stands[total] if total <= 21 else -1.0

    def best(self, total: int, soft: bool) -> float:
        if total >= 21:
            return self.stand(total)
        state = (total, soft)
        if state not in self.continuations:
            self.continuations[state] = max(self.stand(total), self.hit(total, soft))
        return self.continuations[state]

    def hit(self, total: int, soft: bool) -> float:
        return sum(weight * self.best(*_add(total, soft, rank)) for rank, weight in self.draws)

    def double(self, total: int, soft: bool) -> float:
        return 2 * sum(
            weight * self.stand(_add(total, soft, rank)[0])
            for rank, weight in self.draws
        )

    def split_hand(self, pair: int, draw: int) -> float:
        total, soft = _add(*_add(0, False, pair), draw)
        if pair == 1 or total == 21:
            return self.stand(total)
        return max(self.best(total, soft), self.double(total, soft))


def decide_action(
    hand: list[str],
    dealer_upcard: str,
    history: list[str],
    can_double: bool,
    can_split: bool,
) -> str:
    """Choose a legal action against the composition of the unseen shoe."""
    total, soft = 0, False
    for card in hand:
        total, soft = _add(total, soft, _rank(card))
    if total >= 21:
        return "STAND"

    counts = _remaining(history)
    if sum(counts) < 22:
        # Keep the forecast well-defined for a shoe beyond the normal cut card.
        counts = tuple(count * 4 for count in _DECK)
    upcard = _rank(dealer_upcard)
    draws = _probabilities(counts)
    dealer = _dealer_distribution(upcard, counts, finite=True)
    stand = _Forecast(draws, dealer).stand(total)

    pair = _rank(hand[0]) if (
        can_split and len(hand) == 2 and _rank(hand[0]) == _rank(hand[1])
    ) else None
    hit = double = split = 0.0
    # The hole card and our next draw are exchangeable. Condition the dealer's
    # finish on that draw; use fixed odds for the deeper player decisions.
    for rank, weight in draws:
        next_total, next_soft = _add(total, soft, rank)
        if next_total > 21 and pair is None:
            hit -= weight
            double -= 2 * weight
            continue
        after_draw = _without(counts, rank)
        forecast = _Forecast(
            _probabilities(after_draw),
            _dealer_distribution(upcard, after_draw, finite=True),
        )
        hit += weight * forecast.best(next_total, next_soft)
        double += 2 * weight * forecast.stand(next_total)
        if pair is not None:
            split += 2 * weight * forecast.split_hand(pair, rank)

    choices = {"STAND": stand, "HIT": hit}
    if can_double and len(hand) == 2:
        choices["DOUBLE"] = double
    if pair is not None:
        choices["SPLIT"] = split
    return max(choices, key=choices.__getitem__)


def _opening_edge(counts: tuple[int, ...]) -> float:
    """Expected result per initial chip over the opening three visible cards."""
    size = sum(counts)
    if size < 22:
        return 0.0

    weighted_return = 0.0
    for upcard, up_count in enumerate(counts, 1):
        if not up_count:
            continue
        after_up = _without(counts, upcard)
        forecast = _Forecast(
            _probabilities(after_up),
            _dealer_distribution(upcard, after_up, finite=False),
        )
        for first, first_count in enumerate(after_up, 1):
            if not first_count:
                continue
            for second in range(first, 11):
                second_count = after_up[second - 1] - (first == second)
                if not second_count:
                    continue
                total, soft = _add(*_add(0, False, first), second)
                if total == 21:
                    value = 1.5 * (1 - forecast.natural)
                else:
                    value = max(forecast.best(total, soft), forecast.double(total, soft))
                    if first == second and first != 10:
                        split = 2 * sum(
                            chance * forecast.split_hand(first, rank)
                            for rank, chance in forecast.draws
                        )
                        value = max(value, split)
                orderings = 1 if first == second else 2
                weighted_return += up_count * first_count * second_count * orderings * value
    return weighted_return / (size * (size - 1) * (size - 2))


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    """Bet the minimum without a measurable advantage and reserve split funds."""
    if bankroll < 10:
        # The tournament excludes these balances before calling the bot.
        return max(0, bankroll)
    ceiling = min(200, max(10, bankroll // 3))
    if ceiling == 10:
        return 10
    deck_count = max(1, round(decks_remaining + len(history) / 52))
    edge = _opening_edge(_remaining(history, deck_count))
    fraction = max(0.0, edge - 0.002) / 1.3
    return min(ceiling, max(10, int(bankroll * fraction)))
