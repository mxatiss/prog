"""Slate Five, a freestyle Gomoku bot with the tournament's Swap2 opening."""

from math import inf
from time import perf_counter

BOT_NAME = "Slate Five"
SIZE = 15
STRIDE = 16
CENTER = 7 * STRIDE + 7
WIN = 1_000_000
SEARCH_SECONDS = 0.68

PLAYABLE = sum(((1 << SIZE) - 1) << (STRIDE * row) for row in range(SIZE))
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))
WINDOWS = tuple(
    (
        dr * STRIDE + dc,
        sum(
            1 << (r * STRIDE + c)
            for r in range(SIZE)
            for c in range(SIZE)
            if 0 <= r + 4 * dr < SIZE and 0 <= c + 4 * dc < SIZE
        ),
    )
    for dr, dc in DIRECTIONS
)
CENTRALITY = tuple(
    max(0, 14 - abs(r - 7) - abs(c - 7))
    for r in range(SIZE)
    for c in range(STRIDE)
)


def _boards(board):
    black = white = 0
    for r, row in enumerate(board):
        for c, piece in enumerate(row):
            if piece == "X":
                black |= 1 << (r * STRIDE + c)
            elif piece == "O":
                white |= 1 << (r * STRIDE + c)
    return black, white


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _index(bit):
    return bit.bit_length() - 1


def _coordinate(bit):
    return divmod(_index(bit), STRIDE)


def _winning_cells(stones, empty):
    if stones.bit_count() < 4:
        return 0

    wins = 0
    for step, valid in WINDOWS:
        a, b, c, d, e = (stones >> (i * step) for i in range(5))
        left, middle, right = a & b, c & d, d & e
        gaps = (
            b & c & right,
            a & c & right,
            left & right,
            left & c & e,
            left & middle,
        )
        for i, gap in enumerate(gaps):
            wins |= (gap & valid) << (i * step)
    return wins & empty


def _nearby(occupied):
    if not occupied:
        return 1 << CENTER
    near = occupied
    # Mask out the padding at each horizontal expansion to prevent wraparound.
    for _ in range(2):
        near = (near | (near << 1) | (near >> 1)) & PLAYABLE
        near = (near | (near << STRIDE) | (near >> STRIDE)) & PLAYABLE
    return near & ~occupied


def _structure(stones, other):
    value = 0
    for step, valid in WINDOWS:
        remaining = valid & ~(other | (other >> step) | (other >> (2 * step))
                              | (other >> (3 * step)) | (other >> (4 * step)))
        one = two = three = four = 0
        for i in range(5):
            line = stones >> (i * step)
            four |= three & line
            three |= two & line
            two |= one & line
            one |= line
        value += (one & remaining).bit_count()
        value += 11 * (two & remaining).bit_count()
        value += 81 * (three & remaining).bit_count()
        value += 440 * (four & remaining).bit_count()
    return value


def _ordered(own, enemy, candidates, limit, preferred=0):
    def priority(bit):
        attack = _structure(own | bit, enemy)
        defence = _structure(enemy | bit, own)
        return (bit == preferred, 10 * attack + 9 * defence + CENTRALITY[_index(bit)])

    return sorted(_bits(candidates), key=priority, reverse=True)[:limit]


class _Deadline(Exception):
    pass


class _Search:
    def __init__(self, seconds):
        self.deadline = perf_counter() + seconds
        self.moves = {}
        self.leaves = {}

    def position(self, own, enemy, depth, alpha, beta, ply):
        if perf_counter() >= self.deadline:
            raise _Deadline
        empty = PLAYABLE & ~(own | enemy)
        if not empty:
            return 0, 0

        wins = _winning_cells(own, empty)
        if wins:
            return WIN - ply, wins & -wins
        threats = _winning_cells(enemy, empty)
        if threats & (threats - 1):
            return -WIN + ply + 1, threats & -threats

        key = (own, enemy)
        if not threats and depth <= 0:
            if key not in self.leaves:
                self.leaves[key] = _structure(own, enemy) - _structure(enemy, own)
            return self.leaves[key], 0

        if threats:
            moves = [threats]
        else:
            occupied = own | enemy
            moves = _ordered(own, enemy, _nearby(occupied) or empty,
                             13 if ply == 0 else 7 if ply == 1 else 4,
                             self.moves.get(key, 0))

        best = -inf
        selected = moves[0]
        for bit in moves:
            if not (empty ^ bit):
                score = 0
            else:
                reply, _ = self.position(enemy, own | bit, depth - 1, -beta, -alpha, ply + 1)
                score = -reply
            if score > best:
                best, selected = score, bit
            alpha = max(alpha, score)
            if alpha >= beta:
                break
        self.moves[key] = selected
        return best, selected


def get_move(board: list[list[str]], player: str) -> tuple[int, int]:
    """Return an empty (row, column) without modifying the supplied board."""
    search = _Search(SEARCH_SECONDS)
    black, white = _boards(board)
    own, enemy = (black, white) if player == "X" else (white, black)
    occupied = own | enemy
    empty = PLAYABLE & ~occupied
    if not empty:
        raise ValueError("The board is full.")
    wins = _winning_cells(own, empty)
    if wins:
        return _coordinate(wins & -wins)

    threats = _winning_cells(enemy, empty)
    if threats and not (threats & (threats - 1)):
        return _coordinate(threats)

    candidates = _nearby(occupied) or empty
    fallback = _ordered(own, enemy, threats or candidates, 1)[0]
    # An unblockable two-ended win overrides positional preferences.
    if not threats and own.bit_count() >= 3:
        for bit in _bits(candidates):
            next_wins = _winning_cells(own | bit, empty ^ bit)
            if next_wins & (next_wins - 1):
                return _coordinate(bit)

    best = fallback
    try:
        for depth in range(1, 11):
            score, choice = search.position(own, enemy, depth, -inf, inf, 0)
            if score < -WIN // 2:
                break
            best = choice or best
            if score > WIN // 2:
                break
    except _Deadline:
        pass
    return _coordinate(best)


def swap2_propose(board: list[list[str]]) -> list[tuple[int, int, str]]:
    """Offer a compact centre position with options for both colours."""
    return [(7, 7, "X"), (8, 7, "O"), (8, 8, "X")]


def _opening_value(black, white):
    """Score White on move, allowing Black a reply to each likely continuation."""
    choices = _ordered(white, black, _nearby(black | white), 7)
    best = -inf
    for bit in choices:
        extended = white | bit
        if _winning_cells(extended, PLAYABLE & ~(black | extended)).bit_count() >= 2:
            return WIN
        replies = _ordered(black, extended, _nearby(black | extended), 4)
        outcome = min(
            _structure(extended, black | reply) - _structure(black | reply, extended)
            for reply in replies
        )
        best = max(best, outcome)
    return best


def swap2_respond(board: list[list[str]]) -> dict:
    black, white = _boards(board)
    value = _opening_value(black, white)
    if abs(value) > 110:
        return {"action": "TAKE_O" if value > 0 else "TAKE_X"}

    balance = inf
    pair = None
    for x in _ordered(black, white, _nearby(black | white), 4):
        for o in _ordered(white, black | x, _nearby(black | white | x), 4):
            gap = abs(_opening_value(black | x, white | o))
            if gap < balance:
                pair = (x, o)
                balance = gap

    if pair is not None and balance + 2 < max(8, abs(value) * 0.6):
        x, o = pair
        return {"action": "PLACE_TWO", "moves": [(*_coordinate(x), "X"), (*_coordinate(o), "O")]}
    return {"action": "TAKE_O" if value >= 0 else "TAKE_X"}


def swap2_final_choice(board: list[list[str]]) -> str:
    black, white = _boards(board)
    return "O" if _opening_value(black, white) >= 0 else "X"
