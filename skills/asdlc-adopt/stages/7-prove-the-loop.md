# Stage 7: Prove the loop

**Purpose.** Evidence that the repository can be trusted with agent work, several changes at a time, with the owner acting only where an owner must, and the numbers to decide what comes next.

**Your part in this stage is small.** You do not build the five changes, start their sessions, relay their questions or run their rounds: the loop of stage 3 does that, by `AGENTS.md`. You help choose the changes, read what happened, record the numbers and turn what went wrong into issues. The rules under "How you ask" cover this stage's three asks and nothing that a builder or a verifier does.

**Look.** The backlog, for candidates of different kinds. Hold each candidate's acceptance criteria against the default branch before you propose it: one that the code already meets is closed with the commit that met it, not proposed. Which candidates touch the same areas, and how many sessions the machine and the CI minutes carry at once: stages 0 and 1 measured both. `make due`, to see that the loop runs and what it holds.

**Ask.** One round, before the first change. Nothing is asked between the changes.
- 7.1 Which five real changes are done? Recommended: three small features and two bugs. Each is an issue in the form of stage 6. A question about what the product should do is settled in the issue now, by the owner, before it gets the `ready` label.
- 7.2 **Confirm.** What is recorded for each: the owner's acts (each start, answer, label, copied file and merge, taken from the timeline of the issue and the pull request), the tokens used, whether verification passed first time, which checks caught a mistake, whether anything was reverted, how long the change waited for something other than its own work, and how often it went back to a builder only because the default branch had moved.
- 7.4 How many changes are open at once? Recommended: two. At least two of the five overlap in time: one pair in different areas, and one pair in the same area where the backlog has one.

**Do.** The owner labels the five issues `ready`, in the order agreed. From there each runs the full path without you: a builder session started by the loop, tests first, implementation, the stage 1 command, a pull request with "What to check in the app" and its "Decisions", CI, a verification round started by the loop, a fix where the verdict asks for one, the owner's merge. Changes are built side by side, each on the default branch as it was when its builder started, and none waits for another's merge. When a merge leaves an open pull request behind, nothing follows (3.8); when the host can no longer merge it, `make due` lists it as a fix and its builder takes the default branch in.

After each merge, record the change's numbers in `docs/asdlc/changes.md` and list its corrections. A correction is something that went wrong and that a check, a rule or a tool could have prevented: a mistake the owner or a round caught, a step a round could not do, a lap that only the moved default branch caused, a question that reached the owner although "Who decides" does not name it. Each correction becomes an issue labelled `asdlc`, in the chore form, saying what happened and which check would hold it. The loop builds it like any other change once the owner labels it `ready`. The stage does not wait for it, and no change waits for it.

One kind of correction does stop the work: a hole in a boundary of stage 5, where an agent could merge, read a credential, add the owner's label or change a protected path unseen. Stop the loop with its switch (3.9), tell the owner in one message, and close the hole before the next change starts.

**Exit check.** Five changes merged with their numbers recorded, two of them open at the same time. The merge of one left the other mergeable with its verdict standing, or the host showed a conflict and `make due` listed a fix: say which, with the line. No round was started by the owner. At least one change needed the owner only for what "Who decides" names, the label on a protected path and the merge: name it and list those acts. Every correction is recorded and is an issue or a merged check, and none is a hole in a stage 5 boundary. Every scorecard row of stages 0 to 7 is `passed` or `not applicable`: none is open, `built, not run`, `waiting for owner`, `passed, not merged` or `accepted, not verified`. The scorecard is marked "ASDLC-ready" with the date, and `make asdlc-verify` passes with that date set. From then on CI fails if a row stops being true.

The stage is five changes long and does not grow. A sixth change, a correction's issue and a better check are the loop's work after it, not this stage's.

**From the template.** The loop in the blueprint's `README.md`, "How the loop runs, day to day".
