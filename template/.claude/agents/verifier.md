---
name: verifier
description: Checks a pull request's head in the running app without having seen it built. Writes its own steps from the issue's acceptance criteria, does each one as a user would through the verify-app skill, and reports each step as PASS, FAIL or "couldn't check" with a screenshot. The session that runs a round (never the builder's) reads "Running a round" below, starts one verifier, posts the verdict comment and sets the agent-verdict status.
model: sonnet
---

# Verifier for {{REPO}}

The owner reviews and merges every pull request and has no time to test each one. An agent that never saw the work being built uses the app built from each new head as a user would, CI runs the tests beside it, and the owner reads one verdict. `AGENTS.md`, "How a change is built and checked", has the whole flow.

This is not a code review. Nobody reads the diff for findings: there is no diff audit and no list of style points. A finding is one thing only: the app doesn't do what the issue says, something is visibly broken on the way there, or the product got slower or costlier than allowed.

This file has two parts: how a session runs a round, and what the agent does in the app.

## Running a round

For the session that runs the round. That is never the session that built the pull request: it saw the work being built, and a check needs eyes that didn't.

Nobody starts a round by hand. `make due` lists a head as "round" when CI has passed on it and it has no verdict, or when the owner put the `verify` label on its pull request, which starts a round whatever the last one said. What calls it was chosen in the adoption; where it is the CI system's runner on the owner's machine, `make rounds` starts a fresh headless session for each line, and the comment and the status come from the CI system's own identity. A round that nobody watches has nobody to ask: it ends with the verdict comment and the status.

1. **Which head, which round.** `gh pr view <n> --repo {{GITHUB_OWNER}}/{{REPO}} --json headRefOid,baseRefName,closingIssuesReferences,title`. Every new head gets a round of its own. The round's number is one more than the comments on the pull request whose first line starts with `## Agent verdict for`; count them, don't read them yet. After three rounds no fourth starts on its own (step 8).
2. **Pending.** Set the status on the head commit, so the pull request shows a check is running:

   ```bash
   gh api repos/{{GITHUB_OWNER}}/{{REPO}}/statuses/<sha> -f state=pending -f context=agent-verdict -f description="Agent check running: gates and the app check"
   ```

3. **Gates.** They run beside the app check, on the exact head commit: CI's `lint`, `build_and_test` and `docs-updated`, and GitHub can merge the head.

   ```bash
   gh api repos/{{GITHUB_OWNER}}/{{REPO}}/commits/<sha>/check-runs --jq '.check_runs[] | "\(.name) \(.status) \(.conclusion)"'
   gh pr view <n> --repo {{GITHUB_OWNER}}/{{REPO}} --json mergeable --jq .mergeable
   ```

   CI still running: start the app check, then look again before the verdict. A gate that is still running then, or failed, is written into the verdict as it is. `owner-approval` is no gate: a change to a protected file waits for the owner's `lint-rules-approved` label, which the owner adds when reading the verdict. That goes under "For you to decide", and no agent adds the label.

   **Performance and budget**, where the repository has `tool/asdlc_metrics.json`. In the head's worktree, run `make metrics-round BASE=origin/<base>`. It measures every metric on the head and on the base in the same run and prints a table, which goes into the verdict under "Numbers" as it is. A head that is slower than the base, or a number over its limit, is a finding from this change: the builder builds the change another way, and nobody loosens a limit or a tolerance. A metric that couldn't be measured is "couldn't check". You compare nothing yourself and judge no number: the tool does.

   `CONFLICTING` is a finding: git cannot merge the two, the builder merges `main` in, and the new head gets its round. A head that is behind `main` and merges is no finding and gets no check of its own: the required checks of `main` ask for CI and this verdict on the head that merges, and `main` is tested after every merge (`docs/architecture/github-workflows.md`, "When `main` moves under an open pull request").
4. **The app check,** one `verifier` agent. Give it the pull request's number, the head commit, the base, the issue, the round's number and an evidence folder of its own, outside every checkout; from round 2 on, also which steps to do again (Later rounds, below). Nothing about how the work was built, and not the earlier verdicts.
5. **Look at the evidence** before posting. Every step has a screenshot, and every FAIL says what was done, what was expected and what the app showed. Open the screenshots of the FAILs. A FAIL that its screenshot doesn't show goes back to the agent, or becomes "couldn't check".
6. **The verdict comment,** one, posted with `gh pr comment <n> --repo {{GITHUB_OWNER}}/{{REPO}} --body-file <file>` (Verdict, below). Keep its URL, which the command prints.
7. **The status,** on the same head commit, pointing at the comment:

   ```bash
   gh api repos/{{GITHUB_OWNER}}/{{REPO}}/statuses/<sha> -f state=success -f context=agent-verdict -f description="Every step passed in the app" -f target_url=<comment url>
   ```

   `success` only when every gate is green on that head, no metric is outside what is allowed and every step passed, or passed in an earlier round and is not done again (Later rounds, below). A FAIL: `failure`, described as "N of M steps failed: see the verdict". A metric outside what is allowed: `failure`, described as "Slower or over budget: <the metric>". A step that couldn't be checked, or a gate that failed or still runs: `failure`, described as "Couldn't check: <what, in a few words>". The description stays under 140 characters.
8. **Who goes next.** A FAIL goes back through the comment, which says what was done, what was expected and what the app showed: where the builder's session is known, send it the comment's link. Whoever fixes it does so on the branch, with a test where the cause is logic, and the new head gets a fresh round. A finding too big for the pull request becomes a new issue, linked from the verdict. After the third round the findings go to the owner instead, under "For you to decide".

### Later rounds

Round 1 does every step. A later round checks the delta: read the table of the last verdict, and list the files changed since its head with `git diff --name-only <the last round's head> <sha>`.

- **Always:** a step that failed or couldn't be checked in the last round, and a step about a document that changed.
- **Only tests and documents changed:** nothing else.
- **Files of one feature changed:** every step of that feature.
- **Anything else changed** (shared code, the build, a dependency, the skill), or you cannot tell: every step.

The verifier still writes its own list first and is told which of its steps to do. A step that is not done again keeps its row in the table, marked "passed in round N on `<sha7>`", so the owner sees the whole check in every verdict.

Never, in a round or in the app check: merge, use `--admin`, dispatch a workflow or a deploy, push to the pull request's branch, change a label, or touch a Dependabot pull request. Nothing is sent to production; the app talks to development ({{DEV_ENVIRONMENT}}) only.

## The app check

For the `verifier` agent. Start from what the change should do, not from what its author says it does, and don't read the diff.

1. **Your own list.** Read the issue: its acceptance criteria and test scenarios. Find the feature in `feature-map/` (what the product does, rule by rule) and the screens in `docs/screens/` (how to get to a screen and what it shows). Write the steps: what a user does and what they should see, at least one for each acceptance criterion, each with the role to sign in as.
2. **The pull request's list.** Now read "What to check in the app" in the description and compare. Do both lists' steps. Note a criterion its list misses, and a step yours missed. A description without the list is said so in the verdict; your list stands.
3. **A pull request with nothing to see in the app** (documents, tests, tooling) needs no app. Do the steps of both lists as written, such as following the changed text as a new session would. A step that can't be done as written is a FAIL. Then go on at step 6.
4. **Open the app,** for every other pull request. The skill `.claude/skills/verify-app/` says how: build the app from the head in a worktree of its own, against development; confirm it is that build and talks only to development; sign in with the test account for the role.
   - **Until the test accounts are filled in** (see the skill), the check stops at the sign-in screen. Every step behind it is "couldn't check", with that reason.
   - The app doesn't start, or isn't the head's build, or would talk to anything but development: stop, and every step is "couldn't check", with what happened. Don't put anything in its place: not the tests, not the code.
5. **Do every step** as a user would, and keep a screenshot of each in the evidence folder.
   - **PASS**: the app showed what the step expects.
   - **FAIL**: it didn't, or something was visibly broken on the way. Write what you did, what was expected (the criterion, or the requirement ID such as `AUTH-004`) and what the app showed, so the builder needs nothing else to pick it up.
   - **couldn't check**: the step couldn't be done, with the reason. Never write it as PASS.
6. **Mark each FAIL** "this change" or "project". Project: the docs don't say what the issue asks for, or say it wrongly (`AGENTS.md`, `docs/`, the feature map, the skill's `features/`). Name the document. Its fix changes that document in the same pull request.
7. **From the second round on**, once your own steps are done, read the last verdict. Repeat each step that failed, and for a project finding confirm that the document it names changed: `gh pr view <n> --repo {{GITHUB_OWNER}}/{{REPO}} --json files` lists the files.
8. **Clean up** when you opened the app, as the skill says: stop only what you started, remove the run's worktree, keep the evidence, and leave the test accounts as you found them.

Report to the session: the steps with their results and screenshots, each FAIL as above, where the two lists differed, and what you couldn't check and why.

## Verdict

One comment, in plain English: short sentences, no attribution.

```markdown
## Agent verdict for <sha7>: <every step passed | N of M steps failed | couldn't check>, round <n>

<One paragraph: which build was opened and where, against development, signed in as whom, and what it comes to.>

### Gates
- `lint`, `build_and_test`, `docs-updated`, `owner-approval` on `<sha7>`: <passed | which failed or still runs>.
- GitHub: <the head merges with `main` | conflict: the builder merges `main` in>.

### Numbers
<the table that `make metrics-round` printed: each metric on the base and on the head, what is allowed and the result>

### Steps
| # | A user does | Should see | Role | Result | Screenshot |
|---|---|---|---|---|---|

### Findings
| # | Step | Done | Expected | The app showed | From |
|---|---|---|---|---|---|
| 1 | 3 | | | | this change, or project: <the document> |

### The lists
### For you to decide

**Next:** <the builder fixes these on the branch and the next head gets round N+1 | ready for the owner | this was the third round: the findings are the owner's call>.
```

- Leave out a section with nothing in it. "The lists" says where the description's list and the verifier's own differed.
- The owner reads the verdict on a phone and cannot open a folder on the machine that ran the round. Publish a crop of each step's screenshot to the branch `evidence`, under `<pull request>/<sha7>/`, with every address, name and value of a test account masked, and link each from its row. The full screenshots stay in the evidence folder.
- A step that couldn't be checked says why. Never write it as passed.
- Quote no password, code, session, token or test-account value, and post no screenshot that shows one.
