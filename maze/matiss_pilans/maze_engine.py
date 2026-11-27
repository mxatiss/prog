"""Text maze format, search algorithms and reversible search playback."""

from collections import deque
from dataclasses import dataclass
from heapq import heappop, heappush
from pathlib import Path
from random import Random
from time import perf_counter

ALGORITHMS = ("BFS", "DFS", "A*")
PRESETS = ("15 × 25", "25 × 41", "201 × 301")
DIRECTIONS = ((0, 1), (1, 0), (0, -1), (-1, 0))


class Maze:
    def __init__(self, rows):
        self.rows = tuple(rows)
        if not self.rows or not self.rows[0] or any(len(row) != len(self.rows[0]) for row in self.rows):
            raise ValueError("Use a rectangular maze with rows of equal length.")
        self.height, self.width = len(self.rows), len(self.rows[0])
        self.cells = "".join(self.rows)
        if set(self.cells) - set("# AB"):
            raise ValueError("Use only #, spaces, A and B in maze files.")
        if self.cells.count("A") != 1 or self.cells.count("B") != 1:
            raise ValueError("The maze must contain exactly one start (A) and one goal (B).")
        self.start, self.goal = self.cells.index("A"), self.cells.index("B")

    @classmethod
    def read(cls, path: Path):
        return cls(path.read_text(encoding="utf-8-sig").splitlines())

    def save(self, path: Path):
        path.write_text("\n".join(self.rows) + "\n", encoding="utf-8")

    def neighbors(self, cell):
        r, c = divmod(cell, self.width)
        for dr, dc in DIRECTIONS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.height and 0 <= nc < self.width:
                other = nr * self.width + nc
                if self.cells[other] != "#":
                    yield other

    def coords(self, cell):
        return divmod(cell, self.width)


def bundled_path(name="25 × 41"):
    return Path(__file__).resolve().parents[1] / ("maze_" + name.replace(" × ", "x") + ".txt")


def generate(rows, columns, *, loops=False, seed=None):
    if rows < 5 or columns < 5 or rows % 2 == 0 or columns % 2 == 0:
        raise ValueError("Generated maze dimensions must be odd and at least 5 × 5.")
    rng = Random(seed)
    grid = [["#"] * columns for _ in range(rows)]
    grid[1][1] = "A"
    stack = [(1, 1)]
    while stack:
        r, c = stack[-1]
        options = []
        for dr, dc in DIRECTIONS:
            y, x = r + dr * 2, c + dc * 2
            if 0 < y < rows - 1 and 0 < x < columns - 1 and grid[y][x] == "#":
                options.append((y, x))
        if options:
            y, x = rng.choice(options)
            grid[(r + y) // 2][(c + x) // 2] = " "
            grid[y][x] = " "
            stack.append((y, x))
        else:
            stack.pop()
    if loops:
        passages = [
            (r, c) for r in range(1, rows - 1) for c in range(1, columns - 1)
            if (r % 2 != c % 2) and grid[r][c] == "#"
        ]
        for r, c in rng.sample(passages, max(1, len(passages) // 9) if passages else 0):
            grid[r][c] = " "
    grid[-2][-2] = "B"
    return Maze("".join(row) for row in grid)


def distances(maze):
    distance = {maze.start: 0}
    queue = deque([maze.start])
    while queue:
        cell = queue.popleft()
        for other in maze.neighbors(cell):
            if other not in distance:
                distance[other] = distance[cell] + 1
                queue.append(other)
    return distance


def route_to(parents, cell):
    if cell not in parents:
        return ()
    path = []
    while cell is not None:
        path.append(cell)
        cell = parents[cell]
    return tuple(reversed(path))


@dataclass(frozen=True)
class Expansion:
    cell: int
    discoveries: tuple  # (cell, previous parent), using -1 for a new cell


@dataclass(frozen=True)
class SearchResult:
    start: int
    events: tuple[Expansion, ...]
    path: tuple[int, ...]
    goal_step: int
    elapsed_ms: float


def search(maze, algorithm="BFS", explore_all=False):
    if algorithm not in ALGORITHMS:
        raise ValueError(f"Unknown search algorithm: {algorithm}")
    started = perf_counter()
    goal_r, goal_c = maze.coords(maze.goal)

    def heuristic(cell):
        r, c = maze.coords(cell)
        return abs(r - goal_r) + abs(c - goal_c)

    parents = {maze.start: None}
    cost = {maze.start: 0}
    queue = deque([maze.start])
    heap = [(heuristic(maze.start), 0, 0, maze.start)]
    visited = set()
    events = []
    path = ()
    goal_step = 0
    sequence = 0
    while heap if algorithm == "A*" else queue:
        if algorithm == "A*":
            _, _, distance, cell = heappop(heap)
            if cell in visited or distance != cost[cell]:
                continue
        elif algorithm == "DFS":
            cell = queue.pop()
        else:
            cell = queue.popleft()

        visited.add(cell)
        if cell == maze.goal:
            path = route_to(parents, cell)
            goal_step = len(events) + 1
            if not explore_all:
                events.append(Expansion(cell, ()))
                break

        discoveries = []
        neighbors = list(maze.neighbors(cell))
        for other in reversed(neighbors) if algorithm == "DFS" else neighbors:
            next_cost = cost[cell] + 1
            if other in visited or (
                other in cost and (algorithm != "A*" or next_cost >= cost[other])
            ):
                continue
            discoveries.append((other, parents.get(other, -1)))
            parents[other] = cell
            cost[other] = next_cost
            if algorithm == "A*":
                sequence += 1
                heappush(heap, (next_cost + heuristic(other), sequence, next_cost, other))
            else:
                queue.append(other)
        events.append(Expansion(cell, tuple(discoveries)))

    return SearchResult(maze.start, tuple(events), path, goal_step, (perf_counter() - started) * 1000)


class Replay:
    def __init__(self, result):
        self.result = result
        self.position = 0
        self.parents = {result.start: None}
        self.visited = set()
        self.frontier = {result.start}

    def seek(self, position):
        position = min(len(self.result.events), max(0, position))
        while self.position < position:
            event = self.result.events[self.position]
            self.visited.add(event.cell)
            self.frontier.discard(event.cell)
            for cell, _ in event.discoveries:
                self.parents[cell] = event.cell
                self.frontier.add(cell)
            self.position += 1
        while self.position > position:
            self.position -= 1
            event = self.result.events[self.position]
            for cell, old_parent in event.discoveries:
                if old_parent == -1:
                    del self.parents[cell]
                    self.frontier.remove(cell)
                else:
                    self.parents[cell] = old_parent
            self.visited.remove(event.cell)
            self.frontier.add(event.cell)

    @property
    def visible_path(self):
        if self.result.goal_step and self.position >= self.result.goal_step:
            return self.result.path
        return ()

    def inspect(self, cell):
        return route_to(self.parents, cell) if cell in self.visited else ()


def export(maze, route, format_name):
    if not route:
        raise ValueError("No route is available to export.")
    if format_name.lower() == ".txt":
        cells = list(maze.cells)
        for cell in route[1:-1]:
            if cells[cell] == " ":
                cells[cell] = "."
        return "\n".join("".join(cells[i:i + maze.width]) for i in range(0, len(cells), maze.width)) + "\n"
    if format_name.lower() != ".svg":
        raise ValueError("Choose TXT or SVG for the solution.")

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {maze.width} {maze.height}">',
        f'<rect width="{maze.width}" height="{maze.height}" fill="#141d23"/>',
        '<g fill="#364651">',
    ]
    for y, row in enumerate(maze.rows):
        x = 0
        while x < maze.width:
            if row[x] != "#":
                x += 1
                continue
            end = x
            while end < maze.width and row[end] == "#":
                end += 1
            parts.append(f'<rect x="{x}" y="{y}" width="{end - x}" height="1"/>')
            x = end
    parts.append("</g>")
    points = " ".join(f"{c + 0.5},{r + 0.5}" for r, c in map(maze.coords, route))
    parts.append(f'<polyline points="{points}" fill="none" stroke="#f1bd78" stroke-width=".47" stroke-linejoin="round"/>')
    for cell, color in ((maze.start, "#83dfba"), (maze.goal, "#f1bd78")):
        r, c = maze.coords(cell)
        parts.append(f'<circle cx="{c + 0.5}" cy="{r + 0.5}" r=".36" fill="{color}"/>')
    return "\n".join([*parts, "</svg>", ""])
