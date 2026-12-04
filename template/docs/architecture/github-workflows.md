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
| `agent-round.yml` | CI ended green on a head, or a pull request got the `verify` label (`workflow_run` and `pull_request_target`, so from `main`'s copy); on the owner's own runner | `rounds` | 240 |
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

The verification round sets a commit status named `agent-verdict` on the pull request's head (see `.claude/agents/verifier.md`): `pending` while it runs, `success` only when every step passed in the app and every gate is green, `failure` otherwise. It points at the verdict comment.

Required status checks are set by the owner in the repository settings (a ruleset or branch protection on `main` and `release/*`): `lint`, `build_and_test`, `asdlc-verify`, `docs-updated`, `owner-approval` and, once the loop has posted its first verdict, `agent-verdict` with GitHub Actions as its expected source. A merge then needs CI and the verdict on the same head by GitHub's own rule, and a status of that name from any other source does not count: a builder cannot give its own work a verdict. Until then the checks run but block nothing.

## What is due

`make due` (`tool/loop_due.py`) reads every open pull request, and every open issue labelled `ready`, and prints one line each. Nobody starts a verification round by hand: what calls `make due` was chosen in the adoption, and it starts a fresh session for each line it may start.

| Line | When | Who acts |
|---|---|---|
| `round` | CI has passed on the head and it has no verdict; or the owner labelled it `verify` | the loop |
| `fix` | a CI job failed, the last round had findings, or GitHub shows a conflict with `main` | a builder |
| `build` | an issue is labelled `ready` and no open pull request closes it | a builder |
| `wait` | CI still runs, or a round runs: its `pending` status is younger than two hours | nobody |
| `yours` | the verdict is green and stands, so the pull request is ready for review and merge, with the `lint-rules-approved` label where the line says so; a round couldn't check a step; three rounds did not pass; a round never ended | the owner |

The CI jobs a round waits for are `{{CI_JOBS}}` in the `Makefile`. `owner-approval` is never one of them: a verdict that waits for the owner's label makes the owner come twice, once to label and once to merge. Pull requests of bots and drafts are left out. A head whose last round had findings gets no second round by itself: the fix makes a new head, and that one gets it.

### Rounds on the owner's runner

Where the adoption chose the CI system's runner on the owner's machine, the workflow `agent-round` runs `make rounds-doctor` and then `make rounds` there. The doctor says what the machine and the runner's user lack: a program, a sign-in, free disk. `make rounds` works off every `round` line of `make due`: it takes the `verify` label off, starts a fresh headless session in a checkout of `main`, and sets "Couldn't check: the round ended without a verdict" when the session left none.

- **The sign-in is a token,** made once by the owner with `claude setup-token` and kept as the secret `CLAUDE_CODE_OAUTH_TOKEN`, visible only to the repositories that run rounds. No login lives on the runner's machine.
- **The round works with the workflow's own token:** it can comment and set a status, and it cannot merge or push. For a product with screens it may also write to the branch `evidence`, and a ruleset keeps it from every other branch.
- **The secrets of the session never reach a pull request's code.** The verify skill starts the head's build and the app with an environment of its own.
- **A later round checks the delta** (`.claude/agents/verifier.md`, "Later rounds").

## When `main` moves under an open pull request

Several pull requests are open at once, each built on `main` as it was when its builder started, and the owner merges them in any order. Every merge leaves the others behind `main`. Being behind is no finding and starts nothing.

- **A conflict is shown by GitHub,** as the pull request's `mergeable` flag. `make due` reads it and lists the pull request as `fix`: its builder merges `main` in and pushes, and the new head gets a round.
- **A merge that is clean and breaks `main`** is caught by the run after the merge: `main` is tested after every merge, before anything is released from it, and a failure reaches the owner.
- **CI and the verdict on the same head** is GitHub's rule: the required checks above.

Nothing compares what two open pull requests changed. Where two of them keep meeting in one file, the fix is in the code: a count that is derived instead of written by hand, a package that is split.

## Deploying

{{How a merge becomes a release: which workflow deploys what, to which environment, triggered by what (a push to `main`, a version tag, a manual dispatch), where its secrets live, and how to roll back.}}
