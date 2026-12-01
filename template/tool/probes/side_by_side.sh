#!/bin/sh
set -eu
mode=${1:-}
tool=$(pwd)/tool/merge_ready.py
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
g() { git -C "$work" -c user.name=probe -c user.email=probe@example.com -c commit.gpgsign=false "$@"; }
put() { mkdir -p "$work/$(dirname "$1")"; printf '%s\n' "$2" > "$work/$1"; g add -A; g commit -q -m "$1"; }
g init -q -b main
put src/orders/orders.go 'package orders'
put src/mail/mail.go 'package mail'
g branch change
g switch -q change
put src/orders/hide.go 'package orders'
g switch -q main
checked=
case "$mode" in
apart) put src/mail/queue.go 'package mail' ;;
together) put src/orders/owner.go 'package orders' ;;
checked) put src/orders/owner.go 'package orders'; checked=$(g rev-parse main); put src/mail/queue.go 'package mail' ;;
conflict) put src/orders/hide.go 'package orders, on main' ;;
*) echo "usage: side_by_side.sh apart | together | checked | conflict"; exit 2 ;;
esac
python3 "$tool" --repo "$work" --base main --head change --code .go ${checked:+--checked "$checked"}
