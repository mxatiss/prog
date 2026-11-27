"""Gomoku match state, independent of the interface and bot selection."""

SIZE = 15
EMPTY = "_"
BLACK = "X"
WHITE = "O"
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def winning_line(board, row, column, symbol):
    for dr, dc in DIRECTIONS:
        line = [(row, column)]
        for direction in (-1, 1):
            r, c = row + direction * dr, column + direction * dc
            while 0 <= r < SIZE and 0 <= c < SIZE and board[r][c] == symbol:
                if direction == -1:
                    line.insert(0, (r, c))
                else:
                    line.append((r, c))
                r += direction * dr
                c += direction * dc
        if len(line) >= 5:
            return tuple(line)
    return ()


class Match:
    def __init__(self, human_first):
        self.board = [[EMPTY] * SIZE for _ in range(SIZE)]
        self.first = "human" if human_first else "bot"
        self.second = "bot" if human_first else "human"
        self.phase = "propose"
        self.turn = None
        self.human_color = None
        self.moves = []
        self.winner = None
        self.line = ()

    @property
    def actor(self):
        if self.phase in {"propose", "choose"}:
            return self.first
        if self.phase in {"respond", "extra"}:
            return self.second
        if self.phase == "play":
            return "human" if self.turn == self.human_color else "bot"
        return None

    @property
    def next_piece(self):
        if self.phase == "propose":
            return (BLACK, WHITE, BLACK)[len(self.moves)]
        if self.phase == "extra":
            return (BLACK, WHITE)[len(self.moves) - 3]
        return self.turn if self.phase == "play" else None

    def vacant(self, row, column):
        return (
            type(row) is int and type(column) is int
            and 0 <= row < SIZE and 0 <= column < SIZE and self.board[row][column] == EMPTY
        )

    def place(self, row, column):
        symbol = self.next_piece
        if symbol is None or not self.vacant(row, column):
            raise ValueError("Izvēlies brīvu krustpunktu atbilstošajā spēles fāzē.")
        self._record(row, column, symbol)
        if self.phase == "propose" and len(self.moves) == 3:
            self.phase = "respond"
        elif self.phase == "extra" and len(self.moves) == 5:
            self.phase = "choose"
        elif self.phase == "play":
            self.line = winning_line(self.board, row, column, symbol)
            if self.line or len(self.moves) == SIZE * SIZE:
                self.winner = symbol if self.line else None
                self.turn = None
                self.phase = "finished"
            else:
                self.turn = WHITE if symbol == BLACK else BLACK

    def opening(self, moves):
        """Validate all three fields and cells before changing the opening board."""
        symbols = {"propose": (BLACK, BLACK, WHITE), "respond": (BLACK, WHITE)}.get(self.phase)
        if symbols is None:
            raise ValueError("Šajā fāzē nevar izvietot atklātnes figūras.")
        if not isinstance(moves, (list, tuple)) or len(moves) != len(symbols):
            raise ValueError("Bots atgrieza nederīgu atklātnes figūru skaitu.")
        seen, pieces = set(), []
        for move in moves:
            if not isinstance(move, (list, tuple)) or len(move) != 3:
                raise ValueError("Bots atgrieza nederīgu atklātnes gājienu.")
            row, column, piece = move
            if piece not in (BLACK, WHITE) or not self.vacant(row, column) or (row, column) in seen:
                raise ValueError("Bots atgrieza nederīgu atklātnes gājienu.")
            seen.add((row, column))
            pieces.append(piece)
        if sorted(pieces) != sorted(symbols):
            raise ValueError("Bots atgrieza nepareizas figūru krāsas.")
        for row, column, piece in moves:
            self._record(row, column, piece)
        self.phase = "respond" if self.phase == "propose" else "choose"

    def choose(self, symbol):
        if self.phase not in {"respond", "choose"} or symbol not in (BLACK, WHITE):
            raise ValueError("Krāsu pašlaik nevar izvēlēties.")
        other = WHITE if symbol == BLACK else BLACK
        self.human_color = symbol if self.actor == "human" else other
        self.turn = WHITE
        self.phase = "play"

    def extra(self):
        if self.phase != "respond":
            raise ValueError("Papildu figūras pašlaik nevar izvietot.")
        self.phase = "extra"

    def _record(self, row, column, symbol):
        self.board[row][column] = symbol
        self.moves.append((row, column, symbol))
