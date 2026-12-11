#!/bin/sh
set -eu
mode=${1:-}

case "$mode" in
wired)
	make -n check | grep -q 'tool/asdlc_metrics.py' || { echo "make check does not run the budgets"; exit 1; }
	echo "the budgets are part of make check"
	;;
"")
	directory=$(mktemp -d)
	trap 'rm -rf "$directory"' EXIT
	printf '{"metrics": [{"name": "planted by the probe", "harm": "none", "measure": "echo 2", "budget": 1}]}\n' > "$directory/metrics.json"
	python3 tool/asdlc_metrics.py --metrics "$directory/metrics.json"
	;;
*)
	echo "usage: metrics_budget.sh [wired]"
	exit 2
	;;
esac
