import unittest
from unittest import IsolatedAsyncioTestCase

from textual.widgets import DataTable, Input, Static
from main import (
    Algorithm,
    DEFAULT_REFERENCES,
    MemorySimulatorApp,
    parse_references,
    simulate,
)


class ParseReferencesTests(unittest.TestCase):
    def test_accepts_spaces_commas_and_mixed_separators(self):
        self.assertEqual(parse_references("0, 1  4,5"), (0, 1, 4, 5))

    def test_rejects_empty_and_non_integer_references(self):
        for value in ("", "1, x, 2", "-1 2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_references(value)


class SimulationTests(unittest.TestCase):
    def test_default_reference_fault_counts(self):
        expected_faults = {
            Algorithm.FIFO: 11,
            Algorithm.LRU: 11,
            Algorithm.OPTIMAL: 8,
        }
        for algorithm, faults in expected_faults.items():
            with self.subTest(algorithm=algorithm):
                result = simulate(DEFAULT_REFERENCES, 3, algorithm)
                self.assertEqual(result.faults, faults)
                self.assertEqual(result.hits + result.faults, len(DEFAULT_REFERENCES))

    def test_lru_evicts_the_least_recently_used_page(self):
        result = simulate((1, 2, 1, 3), 2, Algorithm.LRU)
        self.assertEqual(result.steps[-1].evicted, 2)

    def test_optimal_evicts_the_page_used_farthest_in_the_future(self):
        result = simulate((1, 2, 1, 3, 2), 2, Algorithm.OPTIMAL)
        self.assertEqual(result.steps[3].evicted, 1)

    def test_rejects_non_positive_frame_count(self):
        with self.assertRaises(ValueError):
            simulate((0, 1), 0, Algorithm.FIFO)

    def test_hit_and_fault_rates_cover_every_access(self):
        result = simulate((1, 2, 1), 2, Algorithm.FIFO)
        self.assertEqual((result.hits, result.faults), (1, 2))
        self.assertAlmostEqual(result.hit_rate + result.fault_rate, 100)


class AppTests(IsolatedAsyncioTestCase):
    async def test_app_mounts_and_controls_advance_the_trace(self):
        app = MemorySimulatorApp()
        async with app.run_test() as pilot:
            self.assertEqual(app.results[Algorithm.OPTIMAL].faults, 8)
            self.assertEqual(app.query_one("#matrix-table", DataTable).row_count, 3)
            await pilot.click("#next-button")
            self.assertEqual(app.current_index, 1)
            await pilot.click("#run-button")
            self.assertEqual(app.current_index, len(DEFAULT_REFERENCES) - 1)
            app.query_one("#references-input", Input).value = "0, 1, 0"
            app.query_one("#frames-input", Input).value = "2"
            app.query_one("#pages-input", Input).value = "2"
            await pilot.click("#start-button")
            self.assertEqual(app.references, (0, 1, 0))
            self.assertEqual(app.frame_count, 2)

            app.query_one("#references-input", Input).value = "0, 2"
            await pilot.click("#start-button")
            self.assertEqual(app.references, (0, 1, 0))
            self.assertIn("fuera de rango", app.query_one("#status", Static).renderable)

    async def test_small_terminal_switches_to_vertical_layout(self):
        app = MemorySimulatorApp()
        async with app.run_test(size=(60, 24)):
            self.assertTrue(app.query_one("#workspace").has_class("narrow"))


if __name__ == "__main__":
    unittest.main()
