# GitHub workflows

The workflows in `.github/workflows/`, the rules every one of them follows, the labels and checks the process relies on, and how a merge turns into a deployment. The workflows belong to the owner: a pull request that changes them waits for the `lint-rules-approved` label ([who may change the lint rules](code-style-and-lint.md#who-may-change-the-lint-rules)).

## The workflows

| File | Starts when | Job | `timeout-minutes` |
|---|---|---|---|
| `ci.yml` | a pull request targets `main` or `release/**` | `lint` | 15 |
| | | `build_and_test`, after `lint` | 25 |
| `asdlc-verify.yml` | a pull request targets `main` or `release/**`, or the owner starts it by hand | `asdlc-verify` | 15 |
| `docs.yml` | a pull request is opened, updated, reopened, labelled or unlabelled | `docs-updated` | 5 |
| `lint-rules.yml` | the same, and when its description is edited (`pull_request_target`) | `owner-approval` | 5 |
| `merge-ready.yml` | a push to `main`, a pull request that targets `main`, or the owner starts it by hand | `evaluate`, which sets the status `merge-ready` | 10 |
| {{deploy.yml}} | {{a push to `main`, or a version tag}} | {{deploy}} | {{...}} |

`lint` runs `tool/lint.sh` and `build_and_test` runs `make test`. `asdlc-verify` runs `make asdlc-verify`, [the scorecard check](code-style-and-lint.md#the-scorecard-check); it sets up no toolchain, so add the step below to it once a check in `tool/asdlc_checks.json` needs the stack's tools. `docs-updated` and `owner-approval` are described in [code style and lint](code-style-and-lint.md).

## Rules every workflow follows

- **Every job has a `timeout-minutes`.** Without one, a hung job runs for GitHub's default of 360 minutes, and six hours of a macOS runner can use up a month of Actions minutes. Set each limit well above the slowest successful run of its job, so only a hung job reaches it, and raise a limit rather than remove it.
- **A new push cancels the run it replaces.** `ci.yml` has a `concurrency` group per workflow and branch with `cancel-in-progress: true`.
- **A deploy that is running is never cancelled.** A deploy workflow uses one group per environment with `cancel-in-progress: false`.
- **Every action is pinned to a commit.** A `uses:` line reads `owner/repo@<40 character commit> # vX.Y.Z`. A tag can be moved, a commit can't. To pin an action, take the commit with `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`.
- **Dependabot proposes the updates.** `.github/dependabot.yml` opens one pull request a month with every action update grouped. It changes `.github/workflows/`, so it waits for the `lint-rules-approved` label like any workflow change.

## Setting up the toolchain

`ci.yml` sets up Flutter as its example. For another stack, replace the "Set up the toolchain" step in both jobs, and use the same step in `asdlc-verify.yml` when its checks need it:

| Stack | Step |
|---|---|
| Flutter | `subosito/flutter-action`, with the Flutter version pinned |
| Node and TypeScript | `actions/setup-node` with `cache: npm`, then `npm ci` |
| Go | `actions/setup-go` with `go-version-file: go.mod` |
| Swift | a `macos-latest` runner and `xcodebuild` or `swift build`; pick the Xcode version with `sudo xcode-select -s` |
| Kotlin and Android | `actions/setup-java` with `distribution: temurin`, then the Gradle wrapper |
| Python | `actions/setup-python` with the version pinned |

Pin each one to a commit like every other action.

## Labels

| Label | Who adds it | Meaning |
|---|---|---|
| `docs-not-needed` | the agent or a person, with the reason in the description | the pull request changes code but nothing that needs documenting |
| `lint-rules-approved` | the owner only, never an agent | the owner approves a change to a protected file |
| `needs:human` | anyone | the issue has a question only the owner can answer; work on it waits |
| `ready` | the owner | the issue can be built: the loop starts a builder for it |
| `verify` | the owner | on a pull request: start a verification round now, whatever the last one said. What starts the round takes the label off, so it can be set again |
| `asdlc` | anyone | a correction to the loop itself: a check, a rule or a tool that would have prevented a mistake |

Create them once:

```bash
gh label create docs-not-needed --description "Code change with nothing to document" --color c5def5
gh label create lint-rules-approved --description "The owner approves a change to the lint rules" --color b60205
gh label create needs:human --description "Waiting for an answer from the owner" --color fbca04
gh label create ready --description "The owner says this issue can be built" --color 0e8a16
gh label create verify --description "Start a verification round on this pull request" --color 1d76db
gh label create asdlc --description "A correction to the loop itself" --color 5319e7
```

## Statuses and required checks

The verification round sets a commit status named `agent-verdict` on the pull request's head (see `.claude/agents/verifier.md`): `pending` while it runs, `success` only when every step passed in the app and every gate is green, `failure` otherwise. It points at the verdict comment, and a `success` names the commit of `main` the round saw. The `merge-ready` workflow sets a status of its own name ([when `main` moves](#when-main-moves-under-an-open-pull-request)).

Required status checks are set by the owner in the repository settings (a ruleset or branch protection on `main` and `release/*`): `lint`, `build_and_test`, `asdlc-verify`, `docs-updated`, `owner-approval` and, once verification rounds run on every pull request, `agent-verdict`. Until then the checks run but block nothing.

## What is due

`make due` (`tool/loop_due.py`) reads every open pull request, and every open issue labelled `ready`, and prints one line each. Nobody starts a verification round by hand: what calls `make due` was chosen in the adoption, and it starts a fresh session for each line it may start.

| Line | When | Who acts |
|---|---|---|
| `round` | CI has passed on the head and it has no verdict; or its verdict is green and `make merge-ready` asks for a round after a merge; or the owner labelled it `verify` | the loop |
| `fix` | a CI job failed, the last round had findings, or git cannot merge `main` in | a builder |
| `build` | an issue is labelled `ready` and no open pull request closes it | a builder |
| `wait` | CI still runs, or a round runs: its `pending` status is younger than two hours | nobody |
| `yours` | the verdict is green and stands, so the pull request is ready for review and merge, with the `lint-rules-approved` label where the line says so; a round couldn't check a step; three rounds did not pass; a round never ended | the owner |

The CI jobs a round waits for are `{{CI_JOBS}}` in the `Makefile`. `owner-approval` is never one of them: a verdict that waits for the owner's label makes the owner come twice, once to label and once to merge. Pull requests of bots and drafts are left out. A head whose last round had findings gets no second round by itself: the fix makes a new head, and that one gets it.

## When `main` moves under an open pull request

Several pull requests are open at once, each built on `main` as it was when its builder started, and the owner merges them in any order. Every merge leaves the others behind `main`. `make merge-ready PR=<number>` (`tool/merge_ready.py`) says in one line what that means for one of them, and the `merge-ready` workflow sets the same line as a commit status on every open pull request after each merge, from `main`'s copy of the script:

| Answer | Status | What follows |
|---|---|---|
| `Level with main` | green | nothing |
| `Behind main by N, nothing in common: no update needed` | green | nothing: a verdict the head has stands |
| `Behind main by N, checked on its merge with main at <commit>, nothing in common since` | green | nothing: a round checked that merge, and `main` has not touched the same area since |
| `Needs a round on its merge with main: …` | red | a verification round on the head as it is, merged with `main` on the machine: no push and no CI run |
| `Needs main merged in: conflict in …` | red | the builder merges `main` in and pushes; the new head gets a round |

What counts is set in the `Makefile`, in the arguments of `tool/merge_ready.py`:

- `--code <suffix>`: a changed file with this suffix makes its folder an **area**, so two changes in one package or module meet. Without it every file that is not Markdown does.
- `--shared <path>`: a file, or a folder ending in `/`, that is one area as a whole because its content is computed from many others: a lockfile, a snapshot, a hard-coded count.
- `--rules <path>`: the gate, the lint configuration, the workflows. Once one of them changed on `main`, no open pull request was checked against it, so each needs a round.

A passed round writes the commit of `main` it saw into the `agent-verdict` status ("…; main at <commit>"). `make merge-ready` reads it and compares the pull request only with what `main` changed after that commit, so a merge elsewhere leaves the verdict standing.

This gives up one thing: a pull request is checked on its merge with `main` as it was at its round, not as it is at the merge. The first run on the exact combination is the one after the merge, so `main` is tested after every merge, before anything is released from it, and a failure reaches the owner. `merge-ready` is a status to read, not a required check, unless the owner makes it one.

## Deploying

{{How a merge becomes a release: which workflow deploys what, to which environment, triggered by what (a push to `main`, a version tag, a manual dispatch), where its secrets live, and how to roll back.}}
