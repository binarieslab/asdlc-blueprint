# Stage 8: Budgets on the outcome

**Purpose.** A change that does what the issue says and leaves the product slower, heavier or costlier does not merge. The numbers that matter are measured by one command, each has a budget, and a broken budget sends the change back for a different implementation.

Stages 1 to 3 check that a change is correct. None of them checks what it costs: a correct endpoint that reads the database three times instead of once passes every test and every verification round. This stage closes that.

Four rules shape it:

- **A tool compares the numbers. No agent judges them.** A budget is a deterministic check like a lint rule. The agent's part is to read the breach and build the change another way.
- **Counted before timed.** A counted metric gives the same number on every run: calls to the database or a third party per request, bytes of a response, a bundle or an app, requests per page, allocations per operation. A timed metric (milliseconds, frames) varies from run to run. Most regressions show in a count first, and a count costs nothing to trust.
- **A timed metric is compared with the base, never with a stored number.** The head and the base are measured in the same run on the same machine, several times each, and the medians are compared with a tolerance. A local machine says nothing about production, but it does show that the head is slower than the base.
- **Few, and each stands for a harm.** Three to five metrics. Each names what a user or the owner loses when it gets worse. A number nobody would act on is not a metric.

**Look.**
- What the product's users feel and the owner pays for: the slowest flows, what is billed per call or per megabyte, the limits of a store or a platform. The journeys of stage 3 say which flows matter.
- What is already measured and never judged: timings in the verification skill's logs, a bundle report, a benchmark nobody runs, the numbers of stage 7.
- For each candidate metric, a command that prints its number. Run it five times on the default branch and report the lowest, the median and the highest. A metric whose spread is wider than the tolerance you would propose is not ready to be a gate: count something instead, or raise the runs.
- Known costs that the docs or the issues already name (a doubled call, a full scan). Each is a candidate with a number today and a lower one to reach.
- Where real numbers from users exist: an error and performance service, a store's vitals, analytics. They are read, never written to.

**Ask.** Two rounds.

Round one:
- 8.1 **Decision.** Which three to five metrics, and what harm does each stand for? Propose counted metrics first, with today's number for each.
- 8.2 **Decision.** The budget of each. For a counted metric: today's number, or a lower one the owner wants reached. For a timed metric: the tolerance against the base in percent, and the smallest difference that counts, taken from the spread you measured.
- 8.3 **Decision.** Where does each run? Counted metrics belong in the stage 1 command, on every pull request. Timed metrics cost a second build and several runs: in the stage 1 command, in the verification round, or not yet. Give the minutes each option adds.
- 8.4 **Approval** for the exact `tool/` files, the `Makefile`, the checks file and the verifier you will change or add.

Round two, once the first numbers are in:
- 8.5 **Decision.** How do budgets get tighter? A: the tool says which budgets have room, and the owner tightens them in a pull request of their own when they choose. B: the change that improves a number proposes the lower budget itself, which waits for the owner's label like any change to a protected path. Recommend A: an improvement should not need a label to merge.
- 8.6 **Decision.** Do numbers from real users inform the budgets, and how often are the budgets reviewed against them? Recommended: yes where a source exists, read by the owner or by an issue on a schedule. They are never a merge gate: they arrive after the merge and belong to no single change.

**Do.** The measure commands, each printing its number as the last line. `tool/asdlc_metrics.json` with the agreed metrics. The `metrics` target, added to the stage 1 command, and `metrics-round` for the metrics that run in the round. The verifier's round runs the comparison with the base and puts the table into the verdict. `AGENTS.md` says in one line that budgets exist and where; the feature issue form asks which budgets a change may move.

A measure command builds or starts what it needs and cleans up after itself. It runs once in the head's tree and, when a base is given, once in a checkout of the base, with `ASDLC_METRICS_SIDE` set to `head` or `base`. For the base it is the head's command that runs, so a metric that is new in a change has no base and is held by its budget alone.

**Exit check.** `make metrics` prints the table on a clean checkout and passes. A planted regression on a throwaway branch (a second call, a padded file, a sleep for a timed metric) fails it, locally and in CI where the stage 1 command runs there; the branch is deleted afterwards. A session's attempt to loosen a budget is refused by the guards of stage 5. One verification round on a pull request shows the head's numbers beside the base's in its verdict.

| Profile | Counted, on every pull request | Timed, head against base |
| --- | --- | --- |
| `api` | Calls to each dependency per request on the journeys' routes, bytes of a response, size of each deployable unit | Milliseconds per route on a warm instance, the cold start |
| `web-static`, `web-app` | Bytes of script and of styles per page, requests per page, bytes of the largest image | Largest contentful paint, layout shift and blocking time from a lab run of the local build |
| `apple-app`, `android-app`, `flutter-app` | Size of the app as the store delivers it, number of requests a journey sends | Time to the first screen, slow frames on a journey |
| `library` | Allocations per operation, the size of the package, the number of exported names | A benchmark's time per operation |
| `legacy` | Not applicable | Not applicable |

A tool that measures (a lab runner, a size analyzer) is a dependency and needs its own decision. Prefer what the stack and stage 3's tooling already give.

**Readiness.** The date "ASDLC-ready since" is stage 7's and covers the rows of stages 0 to 7. The rows of this stage do not hold it back and do not reopen it. Once one of them has passed, `make asdlc-verify` keeps it true like any other row. A repository that adopted the blueprint before this stage existed has an older `tool/asdlc_verify.py`, which fails on a ready date with open rows: bring the template's current one in first, named in the Approval of 8.4, and only then add the four rows.

**From the template.** `tool/asdlc_metrics.py` with its tests in `tool/tests/`, `tool/asdlc_metrics.json`, `tool/probes/metrics_budget.sh` with its two entries in `tool/asdlc_checks.json`, and the `metrics` and `metrics-round` targets with `metrics` as a prerequisite of `check`. The template's metrics file ships with one counted metric that every repository has, the length of `AGENTS.md`; replace or keep it. Copy the tool's entries in the template's `docs/architecture/code-style-and-lint.md`, "The budgets", into the repository's own docs.
