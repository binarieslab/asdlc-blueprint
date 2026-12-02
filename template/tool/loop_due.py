"""Says what is due on the open pull requests and issues: a verifier round, a fix, a build, and what waits for the owner."""
import argparse
import datetime
import json
import subprocess
import sys

VERDICT = "agent-verdict"
LABEL = "verify"
READY = "ready"
APPROVAL = "owner-approval"
HEADING = "## Agent verdict for "
STALE = 120
ROUNDS = 3
ORDER = ["round", "fix", "build", "wait", "yours"]


def newest(items, key):
    return sorted(items, key=lambda item: item.get(key) or "")


def ci(runs, jobs):
    for job in jobs:
        of_job = newest([run for run in runs if run.get("name") == job], "started_at")
        if not of_job or of_job[-1].get("status") != "completed":
            return "running", job
        if of_job[-1].get("conclusion") != "success":
            return "failed", job
    return "passed", None


def label_needed(runs):
    of_job = newest([run for run in runs if run.get("name") == APPROVAL], "started_at")
    return bool(of_job) and of_job[-1].get("status") == "completed" and of_job[-1].get("conclusion") != "success"


def minutes_since(stamp, now):
    then = datetime.datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    return int((now - then).total_seconds() // 60)


def said(statuses, now):
    mine = newest([status for status in statuses if status.get("context") == VERDICT], "created_at")
    if not mine:
        return {"state": "none", "age": 0, "description": ""}
    last = mine[-1]
    return {"state": last.get("state"), "age": minutes_since(last["created_at"], now), "description": last.get("description") or ""}


def failed_rounds(comments):
    firsts = [(comment.get("body") or "").splitlines()[0] for comment in comments if (comment.get("body") or "").startswith(HEADING)]
    return len([first for first in firsts if ": passed" not in first])


def decide(pull):
    if pull["bot"] or pull["draft"]:
        return None
    state, job = pull["ci"]
    verdict = pull["verdict"]
    labelled = LABEL in pull["labels"]
    if verdict["state"] == "pending" and verdict["age"] < STALE:
        return "wait", "a round is running"
    if state == "failed":
        return "fix", f"CI's {job} job failed"
    if state == "running":
        return "wait", f"labelled {LABEL}: the round starts when CI's {job} job has passed" if labelled else f"CI's {job} job has not passed yet"
    if labelled:
        return "round", f"you labelled it {LABEL}"
    merge, line = pull["merge"]
    if merge == "base":
        return "fix", line
    if merge not in ("fine", "round"):
        return "wait", "make merge-ready could not answer: " + line
    if verdict["state"] == "pending":
        return "yours", f"the last round did not end: label it {LABEL} to run it again"
    if verdict["state"] == "none":
        if pull["failed"] >= ROUNDS:
            return "yours", f"{pull['failed']} rounds did not pass: the findings are yours to decide"
        return "round", "no verdict on this head"
    if verdict["state"] != "success":
        if verdict["description"].startswith("Couldn't"):
            return "yours", "the round " + verdict["description"][0].lower() + verdict["description"][1:]
        return "fix", verdict["description"] or "the round had findings"
    if merge == "round":
        return "round", line
    return "yours", "ready for your review and merge" + (", with your lint-rules-approved label" if pull["label_needed"] else "")


def builds(issues, pulls):
    taken = {closed for pull in pulls for closed in pull.get("closes", [])}
    return [(issue["number"], f"labelled {READY}, and no open pull request closes it") for issue in issues if issue["number"] not in taken]


def listed(pulls, issues):
    found = []
    for pull in pulls:
        decided = decide(pull)
        if decided:
            found.append((decided[0], pull["number"], pull["sha"][:7], decided[1]))
    found += [("build", number, "", why) for number, why in builds(issues, pulls)]
    return sorted(found, key=lambda line: (ORDER.index(line[0]), line[1]))


def shown(found):
    if not found:
        return ["Nothing is due."]
    return [f"{kind:<5} #{number}{' ' + sha if sha else ''}: {why}" for kind, number, sha, why in found]


class Failed(Exception):
    pass


def gh(*args):
    done = subprocess.run(["gh", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise Failed("gh " + " ".join(args) + ": " + done.stderr.strip())
    return json.loads(done.stdout)


def merge_ready(number):
    done = subprocess.run(["make", "-s", "merge-ready", f"PR={number}"], capture_output=True, text=True)
    said_lines = [line for line in done.stdout.splitlines() if line.strip()]
    line = said_lines[-1] if said_lines else "no answer"
    return answered(done.returncode, line), line


def answered(code, line):
    if line.startswith("Needs main merged in"):
        return "base"
    if line.startswith("Needs a round"):
        return "round"
    return "fine" if code == 0 else "unknown"


def gathered(jobs, only, now):
    fields = "number,headRefOid,author,isDraft,labels,closingIssuesReferences"
    pulls = []
    for raw in gh("pr", "list", "--state", "open", "--base", "main", "--limit", "100", "--json", fields):
        if only and raw["number"] != only:
            continue
        sha = raw["headRefOid"]
        pull = {
            "number": raw["number"],
            "sha": sha,
            "bot": bool(raw["author"].get("is_bot")),
            "draft": raw["isDraft"],
            "labels": [label["name"] for label in raw["labels"]],
            "closes": [issue["number"] for issue in raw.get("closingIssuesReferences") or []],
        }
        if not pull["bot"] and not pull["draft"]:
            runs = gh("api", f"repos/{{owner}}/{{repo}}/commits/{sha}/check-runs?per_page=100")["check_runs"]
            pull["ci"] = ci(runs, jobs)
            pull["label_needed"] = label_needed(runs)
            pull["verdict"] = said(gh("api", f"repos/{{owner}}/{{repo}}/commits/{sha}/statuses?per_page=100"), now)
            pull["failed"] = failed_rounds(gh("api", f"repos/{{owner}}/{{repo}}/issues/{raw['number']}/comments?per_page=100"))
            pull["merge"] = merge_ready(raw["number"]) if pull["ci"][0] == "passed" else ("fine", "")
        pulls.append(pull)
    issues = [] if only else gh("issue", "list", "--state", "open", "--label", READY, "--limit", "100", "--json", "number")
    return pulls, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci-job", action="append", default=[], help="a CI job that has to have passed before a round starts")
    parser.add_argument("--pr", type=int, help="look at this pull request only")
    parser.add_argument("--rounds", action="store_true", help="print only the rounds that are due, as: number, head commit")
    args = parser.parse_args(argv)
    try:
        pulls, issues = gathered(args.ci_job, args.pr, datetime.datetime.now(datetime.timezone.utc))
    except Failed as failure:
        print(str(failure), file=sys.stderr)
        return 2
    found = listed(pulls, issues)
    if args.rounds:
        heads = {pull["number"]: pull["sha"] for pull in pulls}
        for kind, number, _, _ in found:
            if kind == "round":
                print(number, heads[number])
        return 0
    print("\n".join(shown(found)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
