help: ## Lists the commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-16s\033[0m %s\n", $$1, $$2}'

feature-map: ## Checks that the feature map is consistent (feature-map/AGENTS.md)
	python3 feature-map/scripts/check.py

lint: feature-map ## Feature map check, then the comment ban, analyzer and format check (docs/architecture/code-style-and-lint.md)
	./tool/lint.sh

test: feature-map ## Feature map check, then the tests and the lint tool's own tests
	python3 -m unittest discover -s tool/tests
	{{TEST_COMMAND}}

metrics: ## Measures performance and budgets and fails when a number is outside what is allowed (docs/architecture/code-style-and-lint.md)
	python3 tool/asdlc_metrics.py

metrics-round: ## In a verification round: every metric, the head beside the base, as in make metrics-round BASE=origin/main
	@python3 tool/asdlc_metrics.py --round $(if $(BASE),--base $(BASE))

check: lint test metrics ## The Gate in one command: lint, then test, then performance and budgets

due: ## Says what is due on the open pull requests and issues: a verification round, a fix, a build, and what waits for the owner (docs/architecture/github-workflows.md)
	@python3 tool/loop_due.py {{CI_JOBS}} $(if $(PR),--pr $(PR))

rounds-doctor: ## On the runner: says whether this machine and user can run a verification round
	@missing=0; for program in {{ROUND_PROGRAMS}}; do \
		command -v $$program >/dev/null 2>&1 || { echo "missing: $$program is not on this user's PATH"; missing=1; }; \
	done; \
	[ -n "$$CLAUDE_CODE_OAUTH_TOKEN" ] || claude auth status >/dev/null 2>&1 || { echo "missing: no Claude sign-in: the workflow passes the secret CLAUDE_CODE_OAUTH_TOKEN, made with claude setup-token"; missing=1; }; \
	for place in . "$$HOME"; do \
		free=$$(df -Pk "$$place" | awk 'NR == 2 {print int($$4 / 1048576)}'); \
		[ "$$free" -ge 10 ] || { echo "missing: $$free GB free on the disk of $$place, and a round needs 10"; missing=1; }; \
	done; \
	[ $$missing -eq 0 ] && echo "this user can run a verification round"; exit $$missing

rounds: ## On the runner only: runs a verification round for each pull request that make due lists as "round" (docs/architecture/github-workflows.md)
	@test "$(GITHUB_ACTIONS)" = true || { echo "make rounds runs on the runner only: label the pull request verify, or wait for CI to pass"; exit 2; }
	@git worktree prune
	@python3 tool/loop_due.py {{CI_JOBS}} --rounds > "$(RUNNER_TEMP)/rounds.txt" || exit 1; \
	while read -r number sha; do \
		echo "round on #$$number at $$sha"; \
		gh api -X DELETE "repos/{owner}/{repo}/issues/$$number/labels/verify" >/dev/null 2>&1 || true; \
		claude -p "Run a verification round on pull request #$$number of this repository, head $$sha, as .claude/agents/verifier.md says under \"Running a round\". Nobody is at the keyboard: ask nothing, wait for nobody, and end with the verdict comment and the agent-verdict status. Keep the evidence folder under $(RUNNER_TEMP)/round-$$number." --permission-mode auto < /dev/null || echo "the session for #$$number ended with an error"; \
		state=$$(gh api "repos/{owner}/{repo}/commits/$$sha/statuses?per_page=100" --jq '[.[] | select(.context == "agent-verdict")] | sort_by(.created_at) | last | .state // "none"'); \
		case "$$state" in success|failure|error) ;; *) \
			gh api "repos/{owner}/{repo}/statuses/$$sha" -f state=failure -f context=agent-verdict -f description="Couldn't check: the round ended without a verdict: see the workflow run" -f target_url="$(GITHUB_SERVER_URL)/$(GITHUB_REPOSITORY)/actions/runs/$(GITHUB_RUN_ID)" >/dev/null ;; \
		esac; \
	done < "$(RUNNER_TEMP)/rounds.txt"

asdlc-verify: ## Checks the ASDLC scorecard and runs again the checks behind its passed rows (docs/asdlc/scorecard.md)
	python3 tool/asdlc_verify.py

.PHONY: help feature-map lint test metrics metrics-round check due rounds rounds-doctor asdlc-verify
