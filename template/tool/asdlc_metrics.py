#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT = 600
PLACES = ("gate", "round")
KINDS = ("performance", "budget")
DIRECTIONS = ("lower", "higher")
WITHIN = "within"
OVER_LIMIT = "over its limit"
WORSE_THAN_BASE = "worse than base"
NOT_MEASURED = "couldn't measure"
SIDE_VARIABLE = "ASDLC_METRICS_SIDE"
HEAD_VARIABLE = "ASDLC_METRICS_HEAD"
BASE_VARIABLE = "ASDLC_METRICS_BASE"


@dataclass(frozen=True)
class Metric:
    name: str
    kind: str
    harm: str
    measure: str
    unit: str
    better: str
    limit: float | None
    percent: float | None
    at_least: float
    runs: int
    where: str
    timeout: int


@dataclass(frozen=True)
class Outcome:
    metric: Metric
    head: float | None
    base: float | None
    base_asked: bool
    result: str
    detail: str


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def parse_metric(entry: object) -> tuple[Metric | None, str]:
    if not isinstance(entry, dict):
        return None, "expected an object"
    for key in ("name", "harm", "measure"):
        if not _text(entry.get(key)):
            return None, 'needs a "name", the "harm" it stands for and a "measure" command'
    kind = entry.get("kind")
    if kind not in KINDS:
        return None, '"kind" must be "performance" or "budget"'
    better = entry.get("better", "lower")
    if better not in DIRECTIONS:
        return None, '"better" must be "lower" or "higher"'
    where = entry.get("where", "gate")
    if where not in PLACES:
        return None, '"where" must be "gate" or "round"'
    limit = entry.get("limit")
    if limit is not None and not _number(limit):
        return None, '"limit" must be a number'
    base = entry.get("base")
    percent = None
    at_least = 0.0
    if base is not None:
        if not isinstance(base, dict) or not _number(base.get("percent")) or base["percent"] < 0:
            return None, '"base" needs a "percent" of zero or more'
        percent = float(base["percent"])
        if "at_least" in base:
            if not _number(base["at_least"]) or base["at_least"] < 0:
                return None, '"at_least" must be a number of zero or more'
            at_least = float(base["at_least"])
    if limit is None and percent is None:
        return None, 'needs a "limit", a "base" tolerance, or both'
    unit = entry.get("unit", "")
    if not isinstance(unit, str):
        return None, '"unit" must be text'
    runs = entry.get("runs", 1)
    if not _whole(runs):
        return None, '"runs" must be a whole number above zero'
    timeout = entry.get("timeout", DEFAULT_TIMEOUT)
    if not _whole(timeout):
        return None, '"timeout" must be a number of seconds above zero'
    metric = Metric(
        entry["name"].strip(),
        kind,
        entry["harm"].strip(),
        entry["measure"],
        unit.strip(),
        better,
        None if limit is None else float(limit),
        percent,
        at_least,
        runs,
        where,
        timeout,
    )
    return metric, ""


def read_metrics(path: Path) -> tuple[list[Metric], list[str]]:
    if not path.exists():
        return [], [f"{path}: not found; the metrics are agreed in stage 8 of the adoption"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return [], [f"{path}: not valid JSON ({error})"]
    entries = data.get("metrics") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return [], [f'{path}: expected an object with a "metrics" list']
    if not entries:
        return [], [f"{path}: no metric is listed, so nothing is held"]
    metrics: list[Metric] = []
    problems: list[str] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries, start=1):
        metric, problem = parse_metric(entry)
        if metric is None:
            problems.append(f"{path}: metric {index}: {problem}")
            continue
        if metric.name in seen:
            problems.append(f'{path}: metric "{metric.name}" appears twice')
            continue
        seen.add(metric.name)
        metrics.append(metric)
    return metrics, problems


def measure_once(metric: Metric, directory: Path, side: str, trees: dict[str, str]) -> tuple[float | None, str]:
    process = subprocess.Popen(
        metric.measure,
        shell=True,
        cwd=directory,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        errors="replace",
        start_new_session=True,
        env={**os.environ, **trees, SIDE_VARIABLE: side},
    )
    try:
        output, _ = process.communicate(timeout=metric.timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        return None, "the measure did not finish in time"
    if process.returncode != 0:
        return None, f"the measure exited {process.returncode}"
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if not lines:
        return None, "the measure printed nothing"
    try:
        value = float(lines[-1])
    except ValueError:
        return None, f'the measure\'s last line is not a number: "{lines[-1][:60]}"'
    if not math.isfinite(value):
        return None, "the measure's last line is not a finite number"
    return value, ""


def measure(metric: Metric, head: Path, base: Path | None) -> tuple[float | None, float | None, str]:
    head_values: list[float] = []
    base_values: list[float] = []
    base_failed = False
    trees = {HEAD_VARIABLE: str(head.resolve()), BASE_VARIABLE: "" if base is None else str(base.resolve())}
    for _ in range(metric.runs):
        if base is not None and not base_failed:
            value, _problem = measure_once(metric, base, "base", trees)
            if value is None:
                base_failed = True
            else:
                base_values.append(value)
        value, problem = measure_once(metric, head, "head", trees)
        if value is None:
            return None, None, problem
        head_values.append(value)
    base_value = None if base_failed or not base_values else statistics.median(base_values)
    return statistics.median(head_values), base_value, ""


def allowed_from_base(metric: Metric, base: float) -> float:
    return max(abs(base) * (metric.percent or 0.0) / 100, metric.at_least)


def judge(metric: Metric, head: float, base: float | None) -> str:
    lower = metric.better == "lower"
    if metric.limit is not None:
        if (lower and head > metric.limit) or (not lower and head < metric.limit):
            return OVER_LIMIT
    if metric.percent is not None and base is not None:
        worse_by = head - base if lower else base - head
        if worse_by > allowed_from_base(metric, base):
            return WORSE_THAN_BASE
    return WITHIN


def shown(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def with_unit(value: float, unit: str) -> str:
    return f"{shown(value)} {unit}".strip()


def allowed_text(metric: Metric) -> str:
    parts: list[str] = []
    if metric.limit is not None:
        word = "at most" if metric.better == "lower" else "at least"
        parts.append(f"{word} {with_unit(metric.limit, metric.unit)}")
    if metric.percent is not None:
        text = f"within {shown(metric.percent)} %"
        if metric.at_least:
            text += f" or {with_unit(metric.at_least, metric.unit)}"
        parts.append(f"{text} of base")
    return "; ".join(parts)


def base_text(outcome: Outcome) -> str:
    if outcome.base is not None:
        return with_unit(outcome.base, outcome.metric.unit)
    if outcome.base_asked and outcome.head is not None:
        return "no base"
    return "-"


def table(outcomes: list[Outcome]) -> str:
    lines = ["| Metric | Kind | Base | Head | Allowed | Result |", "| --- | --- | --- | --- | --- | --- |"]
    for outcome in outcomes:
        head = "-" if outcome.head is None else with_unit(outcome.head, outcome.metric.unit)
        result = outcome.result if outcome.result == WITHIN else f"**{outcome.result}**"
        if outcome.detail:
            result += f": {outcome.detail}"
        lines.append(
            f"| {outcome.metric.name} | {outcome.metric.kind} | {base_text(outcome)} | {head} | "
            f"{allowed_text(outcome.metric)} | {result} |"
        )
    return "\n".join(lines)


def room(outcomes: list[Outcome]) -> list[str]:
    notes: list[str] = []
    for outcome in outcomes:
        metric = outcome.metric
        if outcome.result != WITHIN or metric.limit is None or outcome.head is None:
            continue
        lower = metric.better == "lower"
        if (lower and outcome.head < metric.limit) or (not lower and outcome.head > metric.limit):
            notes.append(
                f'"{metric.name}" is at {with_unit(outcome.head, metric.unit)} '
                f"with a limit of {with_unit(metric.limit, metric.unit)}"
            )
    return notes


@contextmanager
def base_checkout(root: Path, reference: str):
    holder = Path(tempfile.mkdtemp(prefix="asdlc-metrics-base-"))
    tree = holder / "base"
    added = subprocess.run(
        ["git", "-C", str(root), "worktree", "add", "--detach", str(tree), reference],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    try:
        yield tree if added.returncode == 0 else None
    finally:
        if added.returncode == 0:
            subprocess.run(
                ["git", "-C", str(root), "worktree", "remove", "--force", str(tree)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        shutil.rmtree(holder, ignore_errors=True)


def run(metrics: list[Metric], head: Path, base: Path | None) -> list[Outcome]:
    outcomes: list[Outcome] = []
    for metric in metrics:
        head_value, base_value, problem = measure(metric, head, base)
        if head_value is None:
            outcomes.append(Outcome(metric, None, None, base is not None, NOT_MEASURED, problem))
            continue
        outcomes.append(
            Outcome(metric, head_value, base_value, base is not None, judge(metric, head_value, base_value), "")
        )
    return outcomes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Measures the repository's performance and budgets and fails when a number is outside what is allowed."
    )
    parser.add_argument("--metrics", default="tool/asdlc_metrics.json")
    parser.add_argument("--root", default=".", help="the head's tree, where the measures run")
    parser.add_argument("--round", action="store_true", help="also run the metrics kept for the verification round")
    sides = parser.add_mutually_exclusive_group()
    sides.add_argument("--base", help="a git reference to measure beside the head, in a checkout of its own")
    sides.add_argument("--base-dir", help="a checkout of the base that already exists")
    arguments = parser.parse_args(argv)

    metrics, problems = read_metrics(Path(arguments.metrics))
    for problem in problems:
        print(problem)
    if problems:
        return 1
    chosen = [metric for metric in metrics if arguments.round or metric.where == "gate"]
    root = Path(arguments.root)

    if arguments.base:
        with base_checkout(root, arguments.base) as tree:
            if tree is None:
                print(f"could not check out the base {arguments.base}, so nothing was compared")
                return 1
            outcomes = run(chosen, root, tree)
    else:
        outcomes = run(chosen, root, Path(arguments.base_dir) if arguments.base_dir else None)

    print(table(outcomes))
    broken = [outcome for outcome in outcomes if outcome.result != WITHIN]
    skipped = len(metrics) - len(chosen)
    summary = f"{len(outcomes)} metric(s) measured, {len(broken)} outside what is allowed"
    if skipped:
        summary += f", {skipped} kept for the verification round"
    print(summary, file=sys.stderr)
    for note in room(outcomes):
        print(f"room to tighten: {note}", file=sys.stderr)
    if broken:
        print(
            "A number is outside what is allowed. Build the change another way; never loosen a limit or a tolerance "
            "to make this pass. Only the owner does.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
