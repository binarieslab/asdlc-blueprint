#!/usr/bin/env python3
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

DOCUMENT_SUFFIXES = (".md",)
NEEDS_BASE = 1
NEEDS_ROUND = 3


class GitError(Exception):
    pass


def git(repo, *args, ok=(0,)):
    done = subprocess.run(("git", "-C", str(repo)) + args, capture_output=True, text=True)
    if done.returncode not in ok:
        raise GitError("git " + " ".join(args) + ": " + (done.stderr.strip() or done.stdout.strip()))
    return done


def lines(text):
    return [line for line in text.splitlines() if line.strip()]


def merge_base(repo, base, head):
    return git(repo, "merge-base", base, head).stdout.strip()


def changed(repo, older, newer):
    return lines(git(repo, "diff", "--name-only", "--no-renames", older, newer).stdout)


def behind_by(repo, base, head):
    return int(git(repo, "rev-list", "--count", head + ".." + base).stdout.strip())


def is_ancestor(repo, older, newer):
    done = subprocess.run(("git", "-C", str(repo), "merge-base", "--is-ancestor", older, newer), capture_output=True, text=True)
    return done.returncode == 0


def conflicts(repo, base, head):
    done = git(repo, "merge-tree", "--write-tree", "--name-only", "--no-messages", base, head, ok=(0, 1))
    if done.returncode == 0:
        return []
    return lines(done.stdout)[1:]


def under(path, prefixes):
    for prefix in prefixes:
        if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
            return prefix
    return None


def area(path, shared, code):
    prefix = under(path, shared)
    if prefix:
        return prefix
    if code:
        if not path.endswith(tuple(code)):
            return None
    elif path.endswith(DOCUMENT_SUFFIXES):
        return None
    folder = pathlib.PurePosixPath(path).parent.as_posix()
    return "the top folder" if folder == "." else folder + "/"


def areas(paths, shared, code):
    return {found for found in (area(path, shared, code) for path in paths) if found}


def assess(repo, base, head, shared, code=(), rules=(), checked=None):
    found = {"state": "level", "behind": behind_by(repo, base, head), "conflicts": [], "common": [], "rules": [], "checked": None}
    if found["behind"] == 0:
        return found
    found["conflicts"] = conflicts(repo, base, head)
    if found["conflicts"]:
        found["state"] = "needs base"
        return found
    fork = merge_base(repo, base, head)
    since = fork
    if checked and is_ancestor(repo, checked, base) and is_ancestor(repo, fork, checked):
        since = git(repo, "rev-parse", checked).stdout.strip()
        found["checked"] = since
    ours, theirs = changed(repo, fork, head), changed(repo, since, base)
    if theirs:
        found["common"] = sorted(areas(ours, shared, code) & areas(theirs, shared, code))
        found["rules"] = sorted({prefix for prefix in (under(path, rules) for path in ours + theirs) if prefix})
    if found["common"] or found["rules"]:
        found["state"] = "needs round"
    else:
        found["state"] = "checked" if found["checked"] else "fresh"
    return found


def shortened(items, room):
    text = ", ".join(items)
    if len(text) <= room:
        return text
    kept = []
    for item in items:
        if len(", ".join(kept + [item])) > room - 12:
            break
        kept.append(item)
    return ", ".join(kept) + " and %d more" % (len(items) - len(kept))


def describe(found, base_name):
    if found["state"] == "level":
        return "Level with %s" % base_name
    if found["state"] == "fresh":
        return "Behind %s by %d, nothing in common: no update needed" % (base_name, found["behind"])
    if found["state"] == "checked":
        return "Behind %s by %d, checked on its merge with %s at %s, nothing in common since" % (base_name, found["behind"], base_name, found["checked"][:7])
    if found["state"] == "needs base":
        return "Needs %s merged in: conflict in %s" % (base_name, shortened(found["conflicts"], 80))
    if found["rules"]:
        return "Needs a round on its merge with %s: the rules changed (%s)" % (base_name, shortened(found["rules"], 60))
    return "Needs a round on its merge with %s: both changed %s" % (base_name, shortened(found["common"], 70))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Says whether a branch that is behind its base can still be merged as it was checked.")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--base-name", default="main")
    parser.add_argument("--shared", action="append", default=[], help="a file, or a folder ending in /, that counts as one area")
    parser.add_argument("--code", action="append", default=[], help="a suffix such as .go: only these files make their folder an area")
    parser.add_argument("--rules", action="append", default=[], help="a file or folder whose change asks every open branch for a new round")
    parser.add_argument("--checked", help="the commit of the base that the head was last checked on its merge with")
    args = parser.parse_args(argv)
    try:
        found = assess(args.repo, args.base, args.head, args.shared, args.code, args.rules, args.checked)
    except GitError as failure:
        print(str(failure), file=sys.stderr)
        return 2
    for path in found["conflicts"]:
        print("conflict: " + path)
    for common in found["common"]:
        print("changed on both sides: " + common)
    for rule in found["rules"]:
        print("the rules changed: " + rule)
    print(describe(found, args.base_name))
    return {"needs base": NEEDS_BASE, "needs round": NEEDS_ROUND}.get(found["state"], 0)


if __name__ == "__main__":
    sys.exit(main())
