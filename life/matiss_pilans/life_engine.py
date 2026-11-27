"""Conway's Life on an unbounded grid of integer (column, row) coordinates."""

from collections import Counter, deque
from dataclasses import dataclass
from random import Random


NEIGHBORS = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))
MAX_HISTORY = 64
HISTORY_CELLS = 350_000


def from_diagram(*lines):
    return frozenset((x, y) for y, line in enumerate(lines) for x, ch in enumerate(line) if ch == "O")


PULSAR_ARM = {(x, y) for x in (2, 3, 4, 8, 9, 10) for y in (0, 5, 7, 12)}
PATTERNS = {
    "Glider": from_diagram(".O.", "..O", "OOO"),
    "Pulsar": frozenset(PULSAR_ARM | {(y, x) for x, y in PULSAR_ARM}),
    "Gosper glider gun": from_diagram(
        "........................O",
        "......................O.O",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO",
        "OO........O...O.OO....O.O",
        "..........O.....O.......O",
        "...........O...O",
        "............OO",
    ),
    "LW spaceship": from_diagram(".O..O", "O....", "O...O", "OOOO."),
    "Acorn": from_diagram(".O.....", "...O...", "OO..OOO"),
    "R-pentomino": from_diagram(".OO", "OO.", ".O."),
}


def evolve(cells):
    """Return the next simultaneous B3/S23 generation."""
    neighbors = Counter()
    for x, y in cells:
        for dx, dy in NEIGHBORS:
            neighbors[x + dx, y + dy] += 1
    return frozenset(cell for cell, count in neighbors.items() if count == 3 or (count == 2 and cell in cells))


def centered(pattern, center=(0, 0)):
    if not pattern:
        return frozenset()
    right = max(x for x, _ in pattern)
    bottom = max(y for _, y in pattern)
    cx, cy = center
    return frozenset((x - right // 2 + cx, y - bottom // 2 + cy) for x, y in pattern)


def scatter(center, width, height, density, seed=None):
    rng = Random(seed)
    cx, cy = center
    return frozenset(
        (cx + x - width // 2, cy + y - height // 2)
        for y in range(height) for x in range(width) if rng.random() < density
    )


def stroke(start, end):
    """Yield each grid point crossed by a brush, including both endpoints."""
    x, y = start
    end_x, end_y = end
    dx, dy = abs(end_x - x), -abs(end_y - y)
    sx, sy = (1 if x < end_x else -1), (1 if y < end_y else -1)
    error = dx + dy
    while True:
        yield x, y
        if (x, y) == end:
            break
        progress = 2 * error
        if progress >= dy:
            error += dy
            x += sx
        if progress <= dx:
            error += dx
            y += sy


@dataclass(frozen=True)
class Frame:
    generation: int
    cells: frozenset
    born: frozenset = frozenset()
    died: int = 0


class Simulation:
    def __init__(self, cells=()):
        self.reset(cells)

    def reset(self, cells=()):
        self.frame = Frame(0, frozenset(cells))
        self.history = deque()
        self.history_cells = 0

    def edit(self, cells, *, erase=False):
        live = self.frame.cells
        cells = frozenset(cells)
        changed = live - cells if erase else live | cells
        if changed == live:
            return False
        self.history.clear()
        self.history_cells = 0
        self.frame = Frame(self.frame.generation, changed)
        return True

    def step(self):
        previous = self.frame
        cells = evolve(previous.cells)
        self.history.append(previous)
        self.history_cells += len(previous.cells) + len(previous.born)
        while len(self.history) > MAX_HISTORY or self.history_cells > HISTORY_CELLS:
            old = self.history.popleft()
            self.history_cells -= len(old.cells) + len(old.born)
        self.frame = Frame(previous.generation + 1, cells, cells - previous.cells, len(previous.cells - cells))
        return cells == previous.cells

    def back(self):
        if self.history:
            self.frame = self.history.pop()
            self.history_cells -= len(self.frame.cells) + len(self.frame.born)
