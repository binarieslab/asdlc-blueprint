#!/bin/sh
set -eu
mode=${1:-}

case "$mode" in
green | label | third | running | conflict)
	python3 -B - "$mode" <<'EOF'
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path("tool").resolve()))

import loop_due

pull = {
    "number": 7,
    "sha": "a" * 40,
    "bot": False,
    "draft": False,
    "labels": [],
    "closes": [],
    "ci": ("passed", None),
    "label_needed": False,
    "verdict": {"state": "none", "age": 0, "description": ""},
    "failed": 0,
    "mergeable": "MERGEABLE",
}
pull.update(
    {
        "green": {},
        "label": {"labels": ["verify"], "verdict": {"state": "failure", "age": 300, "description": "2 findings: see the verdict"}},
        "third": {"failed": 3},
        "running": {"ci": ("running", "golang")},
        "conflict": {"mergeable": "CONFLICTING", "verdict": {"state": "success", "age": 300, "description": "Passed"}},
    }[sys.argv[1]]
)
print("\n".join(loop_due.shown(loop_due.listed([pull], []))))
EOF
	;;
*)
	echo "usage: loop_due.sh green | label | third | running | conflict"
	exit 2
	;;
esac
