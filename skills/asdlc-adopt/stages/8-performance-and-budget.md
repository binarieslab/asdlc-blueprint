# Stage 8: Performance and budget

**Purpose.** A change that does what the issue says and leaves the product slower or costlier does not merge. The product's performance and what it spends are measured, the numbers are in front of every agent before it designs a change, and a change that makes one worse goes back for a different implementation.

Stages 1 to 3 check that a change is correct. None of them checks how the product performs afterwards: an endpoint that is correct and answers in three seconds passes every test and every verification round, and so does one that reads the database three times instead of once. This stage closes that, in two halves that weigh the same:

- **Performance** is what a user waits for: the time an endpoint takes to answer, a cold start, the time until a screen can be used, frames that stutter. It is measured in time.
- **Budget** is what the product spends to do its work: calls to a database or a third party per request, bytes sent, the size of what ships, anything billed. It is counted.

A repository passes this stage with both. A slow product within its budgets is not done, and neither is a fast one that spends without limit.

Five rules shape the stage:

- **A tool compares the numbers. No agent judges them.** A limit is a deterministic check like a lint rule. The agent's part is to read the breach and build the change another way.
- **Performance is compared with the base, in the same run.** A time belongs to the machine and the minute that measured it, so a stored time proves nothing. The head and the base are measured side by side on one machine, turn by turn, several times each, and the medians are compared with a tolerance. A local machine says nothing about production, but it does show that the head is slower than the base.
- **A noisy measurement is made steady, never dropped.** If the base measured against itself does not pass every time, the measurement is not ready: warm the product up first, raise the runs, measure a whole flow instead of one request, or widen the tolerance to what the machine can show. "Too noisy to gate" is not an outcome of this stage.
- **A budget is a fixed number.** A count is the same on every run, so its limit is today's number, or a lower one to reach. It needs no base.
- **Few, and each stands for a harm.** Two to four performance metrics and two to four budgets. Each names what a user or the owner loses when it gets worse. A number nobody would act on is not a metric.

**Look.**
- What the product's users wait for, and where: the journeys of stage 3 say which flows matter. What the owner pays for: what is billed per call or per megabyte, and the limits of a store or a platform.
- What is already measured and never judged: timings in the verification skill's logs, a bundle report, a benchmark nobody runs, the numbers of stage 7.
- For each candidate, a command that prints its number. Run it five times on the default branch and report the lowest, the median and the highest.
- For each performance candidate, how the head and the base can run side by side on one machine, and what one comparison costs in minutes. Then measure the base against itself five times, with the runs and the tolerance you would propose: all five pass, or you change the measurement until they do. Report what it took.
- Known costs that the docs or the issues already name (a doubled call, a full scan, a slow screen). Each is a candidate with a number today and a better one to reach.
- Where real numbers from users exist: an error and performance service, a store's vitals, analytics. They are read, never written to.

**Ask.** Two rounds.

Round one:
- 8.1 **Decision.** Which performance metrics, and what does a user lose when each gets worse? Give today's time for each, and the tolerance and runs with which the base passed against itself.
- 8.2 **Decision.** Which budgets, and what harm does each stand for? Give today's number for each, and the limit: today's number, or a lower one the owner wants reached.
- 8.3 **Decision.** Where does each run? Budgets belong in the stage 1 command, on every pull request. A performance comparison needs the base beside the head: in the verification round, in the stage 1 command, or both. Give the minutes each option adds, and say which of them the host enforces before a merge.
- 8.4 **Approval** for the exact `tool/` files, the `Makefile`, the checks file and the verifier you will change or add.

Round two, once the first numbers are in:
- 8.5 **Decision.** How do limits get tighter? A: the tool says which numbers have room, and the owner tightens them in a pull request of their own when they choose. B: the change that improves a number proposes the tighter limit itself, which waits for the owner's label like any change to a protected path. Recommend A: an improvement should not need a label to merge.
- 8.6 **Decision.** A target, beside "not slower than the base"? A tolerance stops a change from making things worse; it does not say what good is. For each performance metric the owner may set the time to reach, from what users need or from real numbers where a source exists. A metric above its target becomes an issue for the loop; it is not a reason to fail every other change.
- 8.7 **Decision.** Do numbers from real users inform the limits, and how often are the limits reviewed against them? Recommended: yes where a source exists, read by the owner or by an issue on a schedule. They are never a merge gate: they arrive after the merge and belong to no single change.

**Do.** The measure commands, each printing its number as the last line. `tool/asdlc_metrics.json` with the agreed metrics, each marked `performance` or `budget`. The `metrics` target, added to the stage 1 command, and `metrics-round`, which measures every metric on the head beside the base. The verifier's round runs it and puts the table into the verdict. `AGENTS.md` says in one line that the numbers exist and where; the feature issue form asks which of them a change may move.

A measure command builds or starts what it needs and cleans up after itself. It runs once in the head's tree and, when a base is given, once in a checkout of the base, with `ASDLC_METRICS_SIDE` set to `head` or `base`, and `ASDLC_METRICS_HEAD` and `ASDLC_METRICS_BASE` naming both trees. A performance measure that has to run both sides at the same time, turn by turn, starts both on its first call, keeps what it measured, and prints the number of the side it was asked for. For the base it is the head's command that runs, so a metric that is new in a change has no base and is held by its fixed limit alone.

**Exit check.**
- `make metrics` prints the table on a clean checkout and passes.
- Performance: the base measured against itself passes five times of five. A planted delay on a throwaway branch fails the comparison, and the delay is the smallest the owner would want caught.
- Budget: a planted second call or a padded file on a throwaway branch fails the stage 1 command, locally and in CI where the command runs there.
- The throwaway branches are deleted afterwards.
- A session's attempt to loosen a limit or a tolerance is refused by the guards of stage 5.
- One verification round on a pull request shows the head's numbers beside the base's in its verdict.

| Profile | Performance, the head beside the base | Budget, a fixed number on every pull request |
| --- | --- | --- |
| `api` | Time to answer on the journeys' routes with a warm instance, the cold start, the time of a whole journey | Calls to each dependency per request, bytes of a response, size of each deployable unit |
| `web-static`, `web-app` | Largest contentful paint, layout shift and blocking time from a lab run of the local build | Bytes of script and of styles per page, requests per page, bytes of the largest image |
| `apple-app`, `android-app`, `flutter-app` | Time to the first screen, time from a tap to the next screen on a journey, slow frames | Size of the app as the store delivers it, number of requests a journey sends |
| `library` | A benchmark's time per operation | Allocations per operation, the size of the package, the number of exported names |
| `legacy` | Not applicable | Not applicable |

A tool that measures (a lab runner, a size analyzer) is a dependency and needs its own decision. Prefer what the stack and stage 3's tooling already give.

**Readiness.** The date "ASDLC-ready since" is stage 7's and covers the rows of stages 0 to 7. The rows of this stage do not hold it back and do not reopen it. Once one of them has passed, `make asdlc-verify` keeps it true like any other row. A repository that adopted the blueprint before this stage existed has an older `tool/asdlc_verify.py`, which fails on a ready date with open rows: bring the template's current one in first, named in the Approval of 8.4, and only then add the five rows.

**From the template.** `tool/asdlc_metrics.py` with its tests in `tool/tests/`, `tool/asdlc_metrics.json`, `tool/probes/metrics.sh` with its three entries in `tool/asdlc_checks.json`, and the `metrics` and `metrics-round` targets with `metrics` as a prerequisite of `check`. The template's metrics file ships with one budget that every repository has, the length of `AGENTS.md`; replace or keep it, and add the performance metrics, for which no example fits every stack. Copy the tool's entry in the template's `docs/architecture/code-style-and-lint.md`, "Performance and budget", into the repository's own docs.
