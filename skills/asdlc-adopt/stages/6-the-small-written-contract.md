# Stage 6: The small written contract

**Purpose.** The weakest layer, kept small. Only what no check can express is written down.

**Look.**
- What an agent still could not know after stages 1 to 5: the purpose of the product, its users, intent behind unusual code, where things are.
- The `AGENTS.md` and `CLAUDE.md` the repository already has, and their length. They are converted, not replaced: for each rule, say whether a check now enforces it, whether it moves to the docs, or whether it stays.

**Ask.**
- 6.1 Here is a draft `AGENTS.md` of at most 120 lines, and the list of what left the old one and where it went. Which rules are missing, and which can go because a check now enforces them?
- 6.2 Here is the proposed structure for the technical docs, the decision log and the feature map. How fine-grained should the feature map be? A record that every change appends to, such as a numbered decision log or a changelog, gets one file per entry, so that two pull requests that are open at once never write the same lines or take the same number.
- 6.3 **The profit rule.** Which line must every feature issue carry before it may be built: the expected effect on revenue or retention, or the cost of the defect? What is its kill criterion?
- 6.4 Which sections does the feature issue template have? The blueprint's template carries the need, the user experience, the technical context, the acceptance criteria and the test scenarios. Say what this repository adds or drops, for example the design link and the feature flag.
- 6.5 **Who decides.** Here is the list of what goes to the owner once agents build the changes. Everything that is not on it an agent decides, records in the pull request with the option it did not take, and carries on. Recommended list: behaviour a user will notice that the issue leaves open; a request, response or stored shape that a shipped version depends on; money and every new dependency; sign-in, permissions, payments and the deletion of a user's data; the protected paths, `AGENTS.md` itself and what an agent may do. Before you propose it, go through the decisions recorded in stages 0 to 5: which kinds of ask would an agent have got right alone? Those kinds are not on the list. Ask in the same line what happens to a step that a verification round cannot do where it runs. Recommended: the verdict names it, an issue is opened to make it checkable, and the pull request waits only when no test covers that step.

**Do.** `AGENTS.md` with "Who decides", the docs skeleton, the feature map for the journeys from stage 3, the issue templates.

**Exit check.** No rule in `AGENTS.md` duplicates a check. `AGENTS.md` says which decisions are the owner's, where a question for the owner is put, and that everything else is decided and recorded in the pull request. Each journey from stage 3 has a feature-map entry. The feature issue template asks for the expected effect, and the first issue written from it fills it in.

**From the template.** `AGENTS.md`, `CLAUDE.md`, `feature-map/`, `docs/`, `.github/ISSUE_TEMPLATE/`, `.github/pull_request_template.md`, `.github/workflows/docs.yml`, each only where the repository has no equivalent. Add the `feature-map` prerequisite to the stage 1 command now. `AGENTS.md`, `docs/README.md` and the feature map carry most of the template's `{{PLACEHOLDERS}}`; search for `{{` before you commit.
