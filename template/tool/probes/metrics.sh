#!/bin/sh
set -eu
mode=${1:-}

directory=$(mktemp -d)
trap 'rm -rf "$directory"' EXIT

case "$mode" in
wired)
	make -n check | grep -q 'tool/asdlc_metrics.py' || { echo "make check does not run the metrics"; exit 1; }
	echo "the metrics are part of make check"
	;;
budget)
	printf '{"metrics": [{"name": "planted by the probe", "kind": "budget", "harm": "none", "measure": "echo 2", "limit": 1}]}\n' > "$directory/metrics.json"
	python3 tool/asdlc_metrics.py --metrics "$directory/metrics.json"
	;;
slower)
	mkdir "$directory/head" "$directory/base"
	echo 100 > "$directory/base/time"
	echo 150 > "$directory/head/time"
	printf '{"metrics": [{"name": "planted by the probe", "kind": "performance", "harm": "none", "measure": "cat time", "unit": "ms", "base": {"percent": 20}}]}\n' > "$directory/metrics.json"
	python3 tool/asdlc_metrics.py --metrics "$directory/metrics.json" --root "$directory/head" --base-dir "$directory/base"
	;;
*)
	echo "usage: metrics.sh budget | slower | wired"
	exit 2
	;;
esac
