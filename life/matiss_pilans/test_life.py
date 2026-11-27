import random
import unittest

from life_engine import MAX_HISTORY, PATTERNS, Simulation, evolve, scatter, stroke


class LifeTests(unittest.TestCase):
    def test_still_life_and_isolated_cell(self):
        block = {(0, 0), (0, 1), (1, 0), (1, 1)}
        self.assertEqual(evolve(block), block)
        self.assertEqual(evolve({(-3, 7)}), set())
        self.assertEqual(evolve(set()), set())

    def test_blinker_and_population_change(self):
        start = {(20, -5), (21, -5), (22, -5)}
        sim = Simulation(start)
        self.assertFalse(sim.step())
        self.assertEqual(sim.frame.cells, {(21, -6), (21, -5), (21, -4)})
        self.assertEqual((len(sim.frame.born), sim.frame.died), (2, 2))
        sim.step()
        self.assertEqual(sim.frame.cells, start)

    def test_known_pattern_periods(self):
        for name, period, offset in (("Glider", 4, (1, 1)), ("Pulsar", 3, (0, 0)), ("LW spaceship", 4, (-2, 0))):
            sim = Simulation(PATTERNS[name])
            for _ in range(period):
                sim.step()
            dx, dy = offset
            self.assertEqual(sim.frame.cells, {(x + dx, y + dy) for x, y in PATTERNS[name]}, name)

    def test_gosper_emits_a_glider(self):
        sim = Simulation(PATTERNS["Gosper glider gun"])
        for _ in range(30):
            sim.step()
        self.assertEqual(len(sim.frame.cells - PATTERNS["Gosper glider gun"]), 5)
        self.assertTrue(PATTERNS["Gosper glider gun"].issubset(sim.frame.cells))

    def test_sparse_engine_matches_direct_rules(self):
        rng = random.Random(123)
        cells = {(x, y) for x in range(-7, 8) for y in range(-7, 8) if rng.random() < .29}
        for _ in range(8):
            expected = set()
            for y in range(-20, 21):
                for x in range(-20, 21):
                    count = sum((x + dx, y + dy) in cells for dx in (-1, 0, 1)
                                for dy in (-1, 0, 1) if dx or dy)
                    if count == 3 or (count == 2 and (x, y) in cells):
                        expected.add((x, y))
            self.assertEqual(evolve(cells), expected)
            cells = expected

    def test_rewind_limits_and_edit_reset(self):
        sim = Simulation(PATTERNS["Glider"])
        for _ in range(MAX_HISTORY + 4):
            sim.step()
        self.assertEqual(len(sim.history), MAX_HISTORY)
        sim.back()
        previous = sim.frame
        sim.step()
        sim.back()
        self.assertEqual(sim.frame, previous)
        self.assertFalse(sim.edit([(1000, 1000)], erase=True))
        self.assertTrue(sim.edit([(1000, 1000)]))
        self.assertFalse(sim.history)
        self.assertEqual(sim.frame.generation, previous.generation)
        self.assertIn((1000, 1000), sim.frame.cells)

    def test_scatter_and_brush_stroke(self):
        self.assertEqual(len(scatter((0, 0), 6, 9, 1)), 54)
        self.assertEqual(scatter((0, 0), 6, 9, .4, seed=3), scatter((0, 0), 6, 9, .4, seed=3))
        points = tuple(stroke((-8, 3), (30, -4)))
        self.assertEqual((points[0], points[-1], len(points)), ((-8, 3), (30, -4), 39))
        self.assertTrue(all(max(abs(a-c), abs(b-d)) == 1 for (a,b), (c,d) in zip(points, points[1:])))


if __name__ == "__main__":
    unittest.main()
