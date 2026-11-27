from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from xml.etree import ElementTree

from maze_engine import ALGORITHMS, Maze, PRESETS, Replay, bundled_path, distances, export, generate, search


class MazeTests(TestCase):
    def assert_valid_route(self, maze, path):
        self.assertTrue(path)
        self.assertEqual((path[0], path[-1]), (maze.start, maze.goal))
        self.assertEqual(len(path), len(set(path)))
        for first, second in zip(path, path[1:]):
            self.assertIn(second, maze.neighbors(first))

    def test_all_repo_examples(self):
        for name, length in zip(PRESETS, (42, 76, 5848)):
            maze = Maze.read(bundled_path(name))
            self.assertEqual(f"{maze.height} × {maze.width}", name)
            for algorithm in ALGORITHMS:
                with self.subTest(size=name, algorithm=algorithm):
                    route = search(maze, algorithm).path
                    self.assert_valid_route(maze, route)
                    if algorithm in ("BFS", "A*"):
                        self.assertEqual(len(route) - 1, length)
                    else:
                        self.assertGreaterEqual(len(route) - 1, length)

    def test_generated_paths_and_complete_search(self):
        for loops in (False, True):
            for seed in range(6):
                maze = generate(25, 41, loops=loops, seed=seed)
                depth = distances(maze)
                self.assertEqual(len(depth), len(maze.cells) - maze.cells.count("#"))
                for algorithm in ALGORITHMS:
                    result = search(maze, algorithm, explore_all=True)
                    replay = Replay(result)
                    replay.seek(len(result.events))
                    self.assertEqual(replay.frontier, set())
                    self.assertEqual(replay.visited, set(depth))
                    self.assert_valid_route(maze, replay.visible_path)
                    if algorithm != "DFS":
                        self.assertEqual(len(result.path) - 1, depth[maze.goal])

    def test_replay_rewinds_and_restores_frontier_and_parents(self):
        maze = generate(25, 41, loops=True, seed=17)
        for algorithm in ALGORITHMS:
            result = search(maze, algorithm, explore_all=True)
            end = len(result.events)
            replay = Replay(result)
            for stop in (end, 6, 0, end // 2, 94, end, 2):
                replay.seek(stop)
                fresh = Replay(result)
                fresh.seek(stop)
                self.assertEqual(replay.parents, fresh.parents)
                self.assertEqual(replay.visited, fresh.visited)
                self.assertEqual(replay.frontier, fresh.frontier)
                self.assertEqual(replay.visible_path, fresh.visible_path)
                for cell in replay.visited:
                    route = replay.inspect(cell)
                    self.assertEqual((route[0], route[-1]), (maze.start, cell))

    def test_unsolvable_and_adjacent_markers(self):
        for algorithm in ALGORITHMS:
            blocked = Maze(["A#B"])
            result = search(blocked, algorithm)
            self.assertEqual(result.path, ())
            replay = Replay(result)
            replay.seek(1)
            self.assertEqual(replay.frontier, set())
            adjacent = Maze(["AB  "])
            result = search(adjacent, algorithm, explore_all=True)
            self.assertEqual((len(result.path), len(result.events)), (2, 4))

    def test_preserves_spaces_bom_and_roundtrips(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "map.txt"
            path.write_bytes(b"\xef\xbb\xbfA # \r\n  B \r\n")
            maze = Maze.read(path)
            self.assertEqual(maze.rows, ("A # ", "  B "))
            maze.save(path)
            self.assertEqual(Maze.read(path).rows, maze.rows)
        for rows in ([], [""], ["A", " B"], ["AAB"], ["AXB"]):
            with self.assertRaises(ValueError):
                Maze(rows)

    def test_export_keeps_markers_and_emits_valid_svg(self):
        maze = Maze(["A  #", "## B"])
        route = search(maze).path
        txt = export(maze, route, ".txt")
        self.assertEqual(txt, "A..#\n##.B\n")
        svg = ElementTree.fromstring(export(maze, route, ".svg"))
        line = svg.find("{http://www.w3.org/2000/svg}polyline")
        self.assertEqual(len(line.get("points").split()), len(route))
        with self.assertRaises(ValueError):
            export(maze, route, ".png")
