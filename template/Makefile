help: ## Lists the commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-16s\033[0m %s\n", $$1, $$2}'

feature-map: ## Checks that the feature map is consistent (feature-map/AGENTS.md)
	python3 feature-map/scripts/check.py

lint: feature-map ## Feature map check, then the comment ban, analyzer and format check (docs/architecture/code-style-and-lint.md)
	./tool/lint.sh

test: feature-map ## Feature map check, then the tests and the lint tool's own tests
	python3 -m unittest discover -s tool/tests
	{{TEST_COMMAND}}

check: lint test ## The Gate in one command: lint, then test

merge-ready: ## Says whether pull request PR=<number> can still be merged as it was checked, now that main has moved (docs/architecture/github-workflows.md)
	@test -n "$(PR)" || { echo "usage: make merge-ready PR=<number>"; exit 2; }
	@git fetch -q origin main
	@git fetch -q origin refs/pull/$(PR)/head
	@sha=$$(git rev-parse FETCH_HEAD); \
	checked=$$(gh api "repos/{owner}/{repo}/commits/$$sha/statuses" --jq '[.[] | select(.context == "agent-verdict")][0] | select(.state == "success") | .description' 2>/dev/null | grep -oE 'main at [0-9a-f]{40}' | cut -c9-); \
	python3 tool/merge_ready.py --base origin/main --head $$sha $${checked:+--checked $$checked} {{MERGE_AREAS}}

due: ## Says what is due on the open pull requests and issues: a verification round, a fix, a build, and what waits for the owner (docs/architecture/github-workflows.md)
	@python3 tool/loop_due.py {{CI_JOBS}} $(if $(PR),--pr $(PR))

asdlc-verify: ## Checks the ASDLC scorecard and runs again the checks behind its passed rows (docs/asdlc/scorecard.md)
	python3 tool/asdlc_verify.py

.PHONY: help feature-map lint test check merge-ready due asdlc-verify
