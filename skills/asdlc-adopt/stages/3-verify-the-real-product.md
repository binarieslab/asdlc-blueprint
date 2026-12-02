# Stage 3: Verify the real product

**Purpose.** An agent can prove that a feature works for a user, and the owner can see the proof without running anything.

Verification has two parts, and this stage sets up both:

- **Journeys.** Scripted tests that drive the real product through the flows that matter most. They run from a command and in CI, the same way every time.
- **The verification round.** An agent that did not build the change opens the product built from the pull request and does each step a user would, keeping the evidence of each. The template's `verify-app` skill says how to build, start and drive the product; the `verifier` agent decides what to check and posts the verdict.

**Look.**
- How the product can be started and driven without a human, and whether that can run where you work.
- Which test accounts and test data exist.
- What the company's values require here: design, accessibility, languages.
- Whether the flow that earns money can run locally at all. If it cannot (billing switched off outside production, a store purchase), say so and name the closest flow that can.
- What happens today to an open pull request when another one is merged, and what the default branch's rules ask of it.
- What starts a verification round today, and who has to be at the keyboard for it.
- Whether the repository already has a verification skill or a verifier. If so it is kept, and this stage fills its gaps.

**Ask.** Two rounds.

Round one:
- 3.1 **Decision.** Which three to five flows get a journey? Start with the one that earns money or the one whose failure would lose a user.
- 3.2 **Decision.** How is the product driven? Propose the stack's own tooling first. A new tool is a dependency and needs its own decision.
- 3.3 **Fact.** Which test accounts and test data are used, and where do they live outside the repository? Production data is never an option.
- 3.7 **Decision.** What evidence is kept, and where: screenshots, a recording, a request and response log?
- 3.8 **Decision.** What happens to an open pull request when another one is merged? Recommended: its builder gets it back only when git cannot merge the two. Otherwise a round checks the head merged with the default branch, on the machine and without a push, and that verdict stands until a later merge touches the same area. Name what counts as an area (a package or module folder, and each set of files computed from many others: a lockfile, a snapshot, a hard-coded count) and which paths are the rules (the gate, the lint configuration, the workflows). Say what this gives up: the whole test suite runs on the exact final combination only after the merge (stage 4, 4.9). The alternative, every pull request level with the default branch before its round, makes all work wait for each merge; offer it only where the gate takes minutes and merges are rare.

Round two:
- 3.4 **Accessibility.** Which automated accessibility check runs in each journey, and what does it have to pass?
- 3.5 **Languages.** Which languages are verified, and does a missing or untranslated string fail the run?
- 3.6 **Design.** Where do designs live, and must a feature's issue link the design it implements?
- 3.9 **Decision.** What starts the loop's steps when the owner is not at the keyboard? Two parts. The first is the same everywhere: `make due` reads the pull requests and the issues and prints what is due. A round, for a head whose CI has passed and that has no verdict, or whose `merge-ready` status asks for one. A fix, for a pull request whose verdict is a FAIL, or that git cannot merge with the default branch. A build, for an issue the owner labelled `ready`. The owner's `verify` label on a pull request asks for a round whatever the last one said, and is taken off when the round starts. And, apart from these, what waits for the owner: a question, a label, a merge. The second part is what calls it, and that is the owner's choice: a session the owner leaves running in the coding tool, the CI system's own runner on the owner's machine, or a schedule there. Give each with what it installs, what it costs while nothing is due, and where the owner sees and stops it. Whichever is chosen starts a fresh session for each due line, up to the number of sessions the machine carries (stage 1), and such a session may do exactly what a session the owner starts may do: the same permission mode, the same deny rules and hooks, not one command more. Agree which of the three kinds start by themselves from the first day; a kind that does not is started by the owner from the same list. "The owner starts every step" is offered only where changes are rare.

For a profile with no screens, 3.4 and 3.6 are Confirm lines that mark the rows `not applicable`, with what stands in their place (see the table).

**Do.** The agreed journeys, behind one command that the stage 1 command or CI runs. Then fill in the verification skill with the build, start, sign-in and evidence commands, each tried once by hand, and one file under its `features/` for every screen or endpoint a journey reaches. Then `tool/merge_ready.py` with the areas and rules agreed in 3.8, the `merge-ready` target, and the workflow that sets the `merge-ready` status on every open pull request after each merge. Then `tool/loop_due.py`, the `due` target, and what calls it as agreed in 3.9, with one command that stops it. Installing anything on the owner's machine is the owner's step: give the one command.

**Exit check.** One journey runs from the command with nobody at the keyboard and produces its evidence. A deliberately broken flow fails it. An accessibility violation and a missing translation each fail it, where those rows apply. One verification round on a trivial pull request posts a verdict with the evidence of each step. For branches made for the purpose, `make merge-ready` answers "nothing in common" when two changed different areas, asks for a round when they changed the same one, and asks for the default branch only when git cannot merge them. For a pull request made for the purpose, a round starts after CI passed with nobody starting it, and posts its verdict; `make due` no longer lists it afterwards. A session the loop started is refused a merge and the owner's label by its permission rules, not by its prompt: show both refusals.

| Profile | Candidate tooling, to be confirmed against current documentation before proposing | Rows that differ |
| --- | --- | --- |
| `api` | HTTP flows against the locally started service | No screens: accessibility and design are `not applicable`. The evidence of a step is the request and the response, not a screenshot. The language row applies only if responses are localised. |
| `web-static`, `web-app` | A browser automation tool against a local build | All rows apply. |
| `apple-app` | XCUITest on a simulator, including its accessibility audit | All rows apply. |
| `android-app` | Instrumented UI tests on an emulator | All rows apply. |
| `flutter-app` | `integration_test` on a simulator and an emulator, with Flutter's accessibility guideline checks | All rows apply. |
| `library` | Contract tests of the public interface; property-based tests for parsing, cryptography and round-trips | No screens, as for `api`. |

**From the template.** `.claude/skills/verify-app/`, `.claude/agents/verifier.md`, `TESTING_STRATEGY.md`, each only where the repository has no equivalent. Replace `{{PROJECT_NAME}}`, `{{GITHUB_OWNER}}`, `{{REPO}}`, `{{TEST_ACCOUNTS_FILE}}` and `{{DEV_ENVIRONMENT}}`. Always: `tool/merge_ready.py` with its tests, `tool/probes/side_by_side.sh`, the `merge-ready` target and `.github/workflows/merge-ready.yml`; replace `{{MERGE_AREAS}}` with the areas and rules from 3.8. Also `tool/loop_due.py` with its tests, `tool/probes/loop_due.sh` and the `due` target; replace `{{CI_JOBS}}` with the CI jobs a round waits for, never the one that waits for the owner's label. A verifier the repository already has gets the template's gate: a head behind its base is checked on its merge, and "behind" alone is no finding.
