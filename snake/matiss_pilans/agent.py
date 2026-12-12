"""Tabular Q policy for the common Snake tournament."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import ACTIONS, DIRECTIONS, basic_features, is_deadly, next_cell

AGENT_NAME = "Circuit Q"
TURN = (0, 1, -1)


def features(view, mode):
    if mode == "basic":
        return "".join(map(str, basic_features(view)))
    head = view.snake[0]
    food = view.food or head
    dr, dc = DIRECTIONS[view.direction]
    ahead = (food[0] - head[0]) * dr + (food[1] - head[1]) * dc
    right = (food[0] - head[0]) * dc - (food[1] - head[1]) * dr
    bits = [(ahead > 0) - (ahead < 0) + 1, (right > 0) - (right < 0) + 1]
    cells = [next_cell(view, a) for a in ACTIONS]
    bits.extend(int(is_deadly(view, cell)) for cell in cells)
    if mode == "room":
        for turn, cell in zip(TURN, cells):
            r, c = DIRECTIONS[(view.direction + turn) % 4]
            bits.append(int(is_deadly(view, (cell[0] + r, cell[1] + c))))
    return "".join(map(str, bits))


def greedy(values):
    return max(ACTIONS, key=values.__getitem__)


def act(view):
    mode, values = _table()
    return greedy(values.get(features(view, mode), (0, 0, 0)))


_model = None


def _table():
    global _model
    if _model is None:
        data = json.loads((HERE / "q_table.json").read_text(encoding="utf-8"))
        _model = data["features"], data["q"]
    return _model
