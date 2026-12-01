# Stage 7: Prove the loop by hand

**Purpose.** Evidence that the repository can be trusted with agent work, several changes at a time, and the numbers to decide what comes next.

**Look.** The backlog, for candidates of different kinds. Which of them touch the same areas, and how many builders the machine and the CI minutes carry at once: stages 0 and 1 measured both.

**Ask.**
- 7.1 Which five real changes are done? Recommended: three small features and two bugs.
- 7.2 What is recorded for each? Recommended: the owner's minutes, the tokens used, whether verification passed first time, which checks caught a mistake, whether anything was reverted, how long the change waited for something other than its own work, and how often it went back to its builder only because the default branch had moved.
- 7.4 How many changes are open at once? Recommended: two. At least two of the five overlap in time: one pair in different areas, and one pair in the same area where the backlog has one.
- 7.3 After the first two: what counts as good enough for this repository?

**Do.** Each change runs the full path with a coding agent started by the owner: issue, tests first, implementation, `make check`, a pull request with "What to check in the app", a verification round by a fresh session, the owner's merge. Changes are built side by side, each on the default branch as it was when its builder started, and none waits for another's merge. When a merge leaves an open pull request behind, `make merge-ready` says what follows (3.8). After each change, every correction the owner had to make is turned into a check (back to stage 2 or 3) and recorded. A lap that only the moved default branch caused is such a correction.

**Exit check.** Five changes merged with their numbers recorded, two of them open at the same time. The merge of one left the other's verdict standing, or asked for a round and not for the builder: say which, with the `merge-ready` line. Every correction ended as a check. Every scorecard row is `passed` or `not applicable`: none is open, `built, not run`, `waiting for owner`, `passed, not merged` or `accepted, not verified`. The scorecard is marked "ASDLC-ready" with the date, and `make asdlc-verify` passes with that date set. From then on CI fails if a row stops being true.

**From the template.** The loop in the blueprint's `README.md`, "How the loop runs, day to day".
