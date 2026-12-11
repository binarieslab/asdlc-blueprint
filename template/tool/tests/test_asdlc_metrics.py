from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import asdlc_metrics

COUNTER = 'n=$(cat n 2>/dev/null || echo 0); n=$((n + 1)); echo $n > n; cat "value$n"'


def metric(**changes) -> dict:
    entry = {"name": "Calls per request", "kind": "budget", "harm": "Every call is paid for", "measure": "cat value", "unit": "calls"}
    entry.update(changes)
    return entry


class Case(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.head = self.directory / "head"
        self.base = self.directory / "base"
        self.head.mkdir()
        self.base.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def value(self, tree: Path, text: str, name: str = "value") -> None:
        (tree / name).write_text(text + "\n", encoding="utf-8")

    def run_tool(self, metrics, extra: list[str] | None = None) -> tuple[int, str, str]:
        path = self.directory / "metrics.json"
        if metrics is not None:
            path.write_text(json.dumps({"metrics": metrics}), encoding="utf-8")
        output = StringIO()
        errors = StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            code = asdlc_metrics.main(["--metrics", str(path), "--root", str(self.head)] + (extra or []))
        return code, output.getvalue(), errors.getvalue()

    def against_base(self, metrics) -> tuple[int, str, str]:
        return self.run_tool(metrics, ["--base-dir", str(self.base)])


class RecordTests(Case):
    def test_a_missing_file_fails(self):
        code, output, _ = self.run_tool(None)
        self.assertEqual(code, 1)
        self.assertIn("not found", output)

    def test_a_file_that_is_not_json_fails(self):
        (self.directory / "metrics.json").write_text("{not json", encoding="utf-8")
        code, output, _ = self.run_tool(None)
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", output)

    def test_an_empty_list_holds_nothing_and_fails(self):
        code, output, _ = self.run_tool([])
        self.assertEqual(code, 1)
        self.assertIn("no metric is listed", output)

    def test_a_metric_without_its_harm_is_reported(self):
        code, output, _ = self.run_tool([metric(harm="", limit=1)])
        self.assertEqual(code, 1)
        self.assertIn('the "harm" it stands for', output)

    def test_a_metric_without_a_budget_or_a_tolerance_is_reported(self):
        code, output, _ = self.run_tool([metric()])
        self.assertEqual(code, 1)
        self.assertIn('needs a "limit", a "base" tolerance, or both', output)

    def test_a_metric_named_twice_is_reported(self):
        self.value(self.head, "1")
        code, output, _ = self.run_tool([metric(limit=1), metric(limit=2)])
        self.assertEqual(code, 1)
        self.assertIn("appears twice", output)

    def test_malformed_fields_are_reported(self):
        cases = [
            (metric(limit="3"), '"limit" must be a number'),
            (metric(limit=True), '"limit" must be a number'),
            (metric(limit=1, better="faster"), '"better" must be'),
            (metric(limit=1, kind="speed"), '"kind" must be'),
            (metric(limit=1, where="nightly"), '"where" must be'),
            (metric(limit=1, runs=0), '"runs" must be'),
            (metric(base={"percent": -1}), '"base" needs a "percent"'),
            (metric(base={"percent": 5, "at_least": -2}), '"at_least" must be'),
        ]
        for entry, wanted in cases:
            code, output, _ = self.run_tool([entry])
            self.assertEqual(code, 1, wanted)
            self.assertIn(wanted, output)


class BudgetTests(Case):
    def test_a_number_at_its_budget_passes(self):
        self.value(self.head, "3")
        code, output, _ = self.run_tool([metric(limit=3)])
        self.assertEqual(code, 0)
        self.assertIn("| Calls per request | budget | - | 3 calls | at most 3 calls | within |", output)

    def test_a_number_over_its_budget_fails(self):
        self.value(self.head, "4")
        code, output, errors = self.run_tool([metric(limit=3)])
        self.assertEqual(code, 1)
        self.assertIn("**over its limit**", output)
        self.assertIn("never loosen a limit", errors)

    def test_higher_is_better_fails_below_its_budget(self):
        self.value(self.head, "89.5")
        code, output, _ = self.run_tool([metric(name="Score", unit="", better="higher", limit=90)])
        self.assertEqual(code, 1)
        self.assertIn("| Score | budget | - | 89.5 | at least 90 | **over its limit** |", output)

    def test_room_under_a_budget_is_said(self):
        self.value(self.head, "2")
        code, _, errors = self.run_tool([metric(limit=3)])
        self.assertEqual(code, 0)
        self.assertIn('room to tighten: "Calls per request" is at 2 calls with a limit of 3 calls', errors)

    def test_only_the_last_line_is_the_number(self):
        code, output, _ = self.run_tool([metric(measure="echo building; echo 2", limit=3)])
        self.assertEqual(code, 0)
        self.assertIn("| 2 calls |", output)


class MeasureTests(Case):
    def test_a_measure_that_fails_is_not_a_pass(self):
        code, output, _ = self.run_tool([metric(measure="exit 3", limit=3)])
        self.assertEqual(code, 1)
        self.assertIn("**couldn't measure**: the measure exited 3", output)

    def test_a_measure_that_prints_no_number_is_not_a_pass(self):
        code, output, _ = self.run_tool([metric(measure="echo fast", limit=3)])
        self.assertEqual(code, 1)
        self.assertIn("is not a number", output)

    def test_a_measure_that_prints_nothing_is_not_a_pass(self):
        code, output, _ = self.run_tool([metric(measure="true", limit=3)])
        self.assertEqual(code, 1)
        self.assertIn("printed nothing", output)

    def test_a_measure_that_runs_too_long_is_not_a_pass(self):
        code, output, _ = self.run_tool([metric(measure="sleep 5; echo 1", limit=3, timeout=1)])
        self.assertEqual(code, 1)
        self.assertIn("did not finish in time", output)

    def test_the_median_of_the_runs_counts(self):
        for name, text in (("value1", "1"), ("value2", "100"), ("value3", "3")):
            self.value(self.head, text, name)
        code, output, _ = self.run_tool([metric(measure=COUNTER, limit=3, runs=3)])
        self.assertEqual(code, 0)
        self.assertIn("| 3 calls |", output)

    def test_the_measure_is_told_which_side_it_runs_on(self):
        code, output, _ = self.against_base(
            [metric(measure='test "$ASDLC_METRICS_SIDE" = base && echo 10 || echo 11', base={"percent": 20})]
        )
        self.assertEqual(code, 0)
        self.assertIn("| 10 calls | 11 calls |", output)

    def test_the_measure_is_told_where_both_trees_are(self):
        seen = 'test "$ASDLC_METRICS_HEAD" = "$(cd ../head && pwd -P)" && test "$ASDLC_METRICS_BASE" = "$(cd ../base && pwd -P)" && echo 1'
        code, output, _ = self.against_base([metric(measure=seen, limit=1)])
        self.assertEqual(code, 0, output)
        code, output, _ = self.run_tool([metric(measure='test -z "$ASDLC_METRICS_BASE" && echo 1', limit=1)])
        self.assertEqual(code, 0, output)


class BaseTests(Case):
    def test_a_head_within_the_tolerance_passes(self):
        self.value(self.base, "100")
        self.value(self.head, "110")
        code, output, _ = self.against_base([metric(unit="ms", base={"percent": 10})])
        self.assertEqual(code, 0)
        self.assertIn("| Calls per request | budget | 100 ms | 110 ms | within 10 % of base | within |", output)

    def test_a_head_worse_than_the_tolerance_fails(self):
        self.value(self.base, "100")
        self.value(self.head, "111")
        code, output, _ = self.against_base([metric(unit="ms", base={"percent": 10})])
        self.assertEqual(code, 1)
        self.assertIn("**worse than base**", output)

    def test_a_small_difference_under_the_floor_passes(self):
        self.value(self.base, "10")
        self.value(self.head, "25")
        entry = metric(unit="ms", base={"percent": 10, "at_least": 20})
        code, output, _ = self.against_base([entry])
        self.assertEqual(code, 0)
        self.assertIn("within 10 % or 20 ms of base", output)
        self.value(self.head, "31")
        code, _, _ = self.against_base([entry])
        self.assertEqual(code, 1)

    def test_higher_is_better_fails_when_the_head_drops(self):
        self.value(self.base, "90")
        self.value(self.head, "80")
        code, output, _ = self.against_base([metric(better="higher", base={"percent": 5})])
        self.assertEqual(code, 1)
        self.assertIn("**worse than base**", output)

    def test_a_better_head_passes(self):
        self.value(self.base, "100")
        self.value(self.head, "40")
        code, _, _ = self.against_base([metric(base={"percent": 0})])
        self.assertEqual(code, 0)

    def test_the_budget_still_holds_beside_the_base(self):
        self.value(self.base, "5")
        self.value(self.head, "5")
        code, output, _ = self.against_base([metric(limit=4, base={"percent": 10})])
        self.assertEqual(code, 1)
        self.assertIn("**over its limit**", output)

    def test_a_metric_the_base_cannot_measure_is_held_by_its_budget_alone(self):
        self.value(self.head, "3")
        code, output, _ = self.against_base([metric(limit=3, base={"percent": 10})])
        self.assertEqual(code, 0)
        self.assertIn("| no base | 3 calls |", output)

    def test_without_a_base_only_the_budget_is_held(self):
        self.value(self.head, "500")
        code, output, _ = self.run_tool([metric(base={"percent": 10})])
        self.assertEqual(code, 0)
        self.assertIn("| - | 500 calls |", output)

    def test_the_medians_of_both_sides_are_compared(self):
        for name, text in (("value1", "100"), ("value2", "900"), ("value3", "104")):
            self.value(self.base, text, name)
        for name, text in (("value1", "108"), ("value2", "101"), ("value3", "700")):
            self.value(self.head, text, name)
        code, output, _ = self.against_base([metric(measure=COUNTER, unit="ms", runs=3, base={"percent": 10})])
        self.assertEqual(code, 0)
        self.assertIn("| 104 ms | 108 ms |", output)


class PlaceTests(Case):
    def metrics(self) -> list[dict]:
        return [
            metric(limit=3),
            metric(name="Warm time", kind="performance", measure="echo 50", unit="ms", where="round", limit=40),
        ]

    def test_the_gate_leaves_the_rounds_metrics_out(self):
        self.value(self.head, "3")
        code, output, errors = self.run_tool(self.metrics())
        self.assertEqual(code, 0)
        self.assertNotIn("Warm time", output)
        self.assertIn("1 kept for the verification round", errors)

    def test_the_round_runs_every_metric(self):
        self.value(self.head, "3")
        code, output, _ = self.run_tool(self.metrics(), ["--round"])
        self.assertEqual(code, 1)
        self.assertIn("| Warm time | performance | - | 50 ms | at most 40 ms | **over its limit** |", output)


class GitBaseTests(Case):
    def git(self, *arguments: str) -> None:
        subprocess.run(
            ["git", "-C", str(self.head), "-c", "user.name=probe", "-c", "user.email=probe@example.com",
             "-c", "commit.gpgsign=false", *arguments],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def test_the_base_is_measured_in_a_checkout_of_its_own_that_is_removed(self):
        self.git("init", "-q")
        self.value(self.head, "100")
        self.git("add", "value")
        self.git("commit", "-q", "-m", "base")
        self.value(self.head, "150")
        code, output, _ = self.run_tool([metric(unit="ms", base={"percent": 10})], ["--base", "HEAD"])
        self.assertEqual(code, 1)
        self.assertIn("| 100 ms | 150 ms | within 10 % of base | **worse than base** |", output)
        listed = subprocess.run(
            ["git", "-C", str(self.head), "worktree", "list"], check=True, capture_output=True, text=True
        ).stdout
        self.assertEqual(len(listed.strip().splitlines()), 1)

    def test_a_base_that_cannot_be_checked_out_is_not_a_pass(self):
        self.git("init", "-q")
        self.value(self.head, "1")
        code, output, _ = self.run_tool([metric(limit=3)], ["--base", "no-such-reference"])
        self.assertEqual(code, 1)
        self.assertIn("could not check out the base", output)


if __name__ == "__main__":
    unittest.main()
