import datetime
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import loop_due

JOBS = ["lint", "golang"]
NOW = datetime.datetime(2026, 12, 2, 12, 0, tzinfo=datetime.timezone.utc)
LEVEL = ("fine", "Level with main")
ROUND = ("round", "Needs a round on its merge with main: both changed pkg/clubs/")
BASE = ("base", "Needs main merged in: conflict in infrastructure/test/__snapshots__/infrastructure.test.js.snap")


def run(name, conclusion="success", status="completed", started="2026-12-02T11:00:00Z"):
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else None, "started_at": started}


def status(state, at="2026-12-02T11:30:00Z", description="", context="agent-verdict"):
    return {"context": context, "state": state, "created_at": at, "description": description}


def pull(**changed):
    made = {
        "number": 7,
        "sha": "a" * 40,
        "bot": False,
        "draft": False,
        "labels": [],
        "closes": [],
        "ci": ("passed", None),
        "label_needed": False,
        "verdict": {"state": "none", "age": 0, "description": ""},
        "failed": 0,
        "merge": LEVEL,
    }
    made.update(changed)
    return made


def verdict(state, age=5, description=""):
    return {"state": state, "age": age, "description": description}


class WhatCIsays(unittest.TestCase):
    def test_every_job_passed(self):
        self.assertEqual(loop_due.ci([run("lint"), run("golang")], JOBS), ("passed", None))

    def test_a_job_that_has_not_started_is_still_running(self):
        self.assertEqual(loop_due.ci([run("lint")], JOBS), ("running", "golang"))

    def test_a_job_in_progress_is_running(self):
        self.assertEqual(loop_due.ci([run("lint"), run("golang", status="in_progress")], JOBS), ("running", "golang"))

    def test_a_failed_job_is_named(self):
        self.assertEqual(loop_due.ci([run("lint", conclusion="failure"), run("golang")], JOBS), ("failed", "lint"))

    def test_only_the_latest_run_of_a_job_counts(self):
        runs = [run("lint", conclusion="failure", started="2026-12-02T10:00:00Z"), run("lint", started="2026-12-02T11:00:00Z"), run("golang")]
        self.assertEqual(loop_due.ci(runs, JOBS), ("passed", None))

    def test_the_owners_label_is_no_job_a_round_waits_for(self):
        runs = [run("lint"), run("golang"), run("owner-approval", conclusion="failure")]
        self.assertEqual(loop_due.ci(runs, JOBS), ("passed", None))
        self.assertTrue(loop_due.label_needed(runs))
        self.assertFalse(loop_due.label_needed([run("owner-approval")]))
        self.assertFalse(loop_due.label_needed([]))


class WhatTheLastRoundSaid(unittest.TestCase):
    def test_no_status_is_no_verdict(self):
        self.assertEqual(loop_due.said([status("success", context="merge-ready")], NOW)["state"], "none")

    def test_the_newest_status_counts_with_its_age(self):
        statuses = [status("success", at="2026-12-02T11:45:00Z"), status("pending", at="2026-12-02T11:30:00Z")]
        self.assertEqual(loop_due.said(statuses, NOW), {"state": "success", "age": 15, "description": ""})

    def test_rounds_that_did_not_pass_are_counted_from_the_comments(self):
        comments = [
            {"body": "## Agent verdict for 1234567: 2 findings, the limit is not enforced\n\ntext"},
            {"body": "## Agent verdict for 2345678: couldn't check, the repair\n"},
            {"body": "## Agent verdict for 3456789: passed, 17 steps\n"},
            {"body": "A remark that quotes ## Agent verdict for nothing"},
            {"body": None},
        ]
        self.assertEqual(loop_due.failed_rounds(comments), 2)


class WhatIsDue(unittest.TestCase):
    def test_a_head_with_green_ci_and_no_verdict_gets_a_round(self):
        self.assertEqual(loop_due.decide(pull()), ("round", "no verdict on this head"))

    def test_nothing_starts_while_ci_runs(self):
        self.assertEqual(loop_due.decide(pull(ci=("running", "golang"))), ("wait", "CI's golang job has not passed yet"))

    def test_a_failed_job_goes_back_for_a_fix(self):
        self.assertEqual(loop_due.decide(pull(ci=("failed", "lint"))), ("fix", "CI's lint job failed"))

    def test_a_dependabot_or_draft_pull_request_is_left_alone(self):
        self.assertIsNone(loop_due.decide(pull(bot=True)))
        self.assertIsNone(loop_due.decide(pull(draft=True)))

    def test_a_round_that_is_running_is_not_started_twice(self):
        self.assertEqual(loop_due.decide(pull(verdict=verdict("pending", age=30), labels=["verify"])), ("wait", "a round is running"))

    def test_a_round_that_never_ended_goes_to_the_owner(self):
        self.assertEqual(loop_due.decide(pull(verdict=verdict("pending", age=121))), ("yours", "the last round did not end: label it verify to run it again"))

    def test_the_label_starts_a_round_whatever_the_last_one_said(self):
        for last in (verdict("success"), verdict("failure", description="2 findings: see the verdict"), verdict("pending", age=500), verdict("none")):
            self.assertEqual(loop_due.decide(pull(verdict=last, labels=["verify"], failed=5, merge=BASE)), ("round", "you labelled it verify"))

    def test_the_label_waits_for_ci(self):
        self.assertEqual(loop_due.decide(pull(labels=["verify"], ci=("running", "lint")))[0], "wait")
        self.assertEqual(loop_due.decide(pull(labels=["verify"], ci=("failed", "lint")))[0], "fix")

    def test_a_conflict_with_main_is_a_fix_before_any_round(self):
        self.assertEqual(loop_due.decide(pull(merge=BASE)), ("fix", BASE[1]))

    def test_a_green_verdict_that_main_has_overtaken_gets_a_round(self):
        self.assertEqual(loop_due.decide(pull(verdict=verdict("success"), merge=ROUND)), ("round", ROUND[1]))

    def test_a_green_verdict_that_still_stands_is_the_owners(self):
        self.assertEqual(loop_due.decide(pull(verdict=verdict("success"))), ("yours", "ready for your review and merge"))
        self.assertEqual(loop_due.decide(pull(verdict=verdict("success"), label_needed=True)), ("yours", "ready for your review and merge, with your lint-rules-approved label"))

    def test_findings_go_back_for_a_fix_and_never_start_a_round_on_the_same_head(self):
        self.assertEqual(loop_due.decide(pull(verdict=verdict("failure", description="2 findings: see the verdict"))), ("fix", "2 findings: see the verdict"))

    def test_a_step_that_could_not_be_checked_is_the_owners(self):
        found = loop_due.decide(pull(verdict=verdict("failure", description="Couldn't check: the repair, a saved post")))
        self.assertEqual(found, ("yours", "the round couldn't check: the repair, a saved post"))

    def test_after_three_rounds_that_did_not_pass_no_fourth_starts_by_itself(self):
        self.assertEqual(loop_due.decide(pull(failed=2))[0], "round")
        self.assertEqual(loop_due.decide(pull(failed=3)), ("yours", "3 rounds did not pass: the findings are yours to decide"))

    def test_a_gate_the_round_could_not_pass_is_the_owners_too(self):
        found = loop_due.decide(pull(verdict=verdict("failure", description="Couldn't pass: owner-approval waits for the owner")))
        self.assertEqual(found, ("yours", "the round couldn't pass: owner-approval waits for the owner"))

    def test_the_answer_of_merge_ready_is_read_from_its_line_because_make_hides_the_exit_code(self):
        self.assertEqual(loop_due.answered(2, ROUND[1]), "round")
        self.assertEqual(loop_due.answered(2, BASE[1]), "base")
        self.assertEqual(loop_due.answered(0, "Behind main by 2, nothing in common: no update needed"), "fine")
        self.assertEqual(loop_due.answered(2, "no answer"), "unknown")

    def test_an_answer_merge_ready_could_not_give_starts_nothing(self):
        self.assertEqual(loop_due.decide(pull(merge=("unknown", "no answer")))[0], "wait")


class TheList(unittest.TestCase):
    def test_an_issue_labelled_ready_is_a_build_until_a_pull_request_closes_it(self):
        issues = [{"number": 270}, {"number": 266}]
        self.assertEqual(loop_due.builds(issues, [pull(closes=[266])]), [(270, "labelled ready, and no open pull request closes it")])

    def test_rounds_come_first_and_the_owners_lines_last(self):
        pulls = [pull(number=9, verdict=verdict("success")), pull(number=8, ci=("running", "golang")), pull(number=7), pull(number=6, bot=True)]
        self.assertEqual(
            loop_due.shown(loop_due.listed(pulls, [{"number": 5}])),
            [
                "round #7 aaaaaaa: no verdict on this head",
                "build #5: labelled ready, and no open pull request closes it",
                "wait  #8 aaaaaaa: CI's golang job has not passed yet",
                "yours #9 aaaaaaa: ready for your review and merge",
            ],
        )

    def test_an_empty_list_says_so(self):
        self.assertEqual(loop_due.shown(loop_due.listed([pull(bot=True)], [])), ["Nothing is due."])


if __name__ == "__main__":
    unittest.main()
