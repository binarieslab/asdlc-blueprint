Closes #

## Overview

_What changes for the user, in plain words_

## Implementation details

_How it was done_

## What to check in the app

_What a user does and what they should see: at least one step for each acceptance criterion, each with the role to sign in as and where it runs (`AGENTS.md`, "How a change is built and checked")_

1.

## Decisions

| Decision | Why | Rejected alternative |
|---|---|---|
| _A choice a reviewer would ask about_ | _Why this one_ | _What else was considered_ |

## Protected files

_Each file under a protected path that this changes, and why; "None" otherwise. The owner's `lint-rules-approved` label is the yes for them (`AGENTS.md`, "Rules a tool enforces")_

## Checklist

- [ ] `make lint` and `make test` pass
- [ ] `make metrics` passes, and no budget or tolerance is loosened (or it is listed under "Protected files")
- [ ] Tests written from the acceptance criteria before the implementation, citing their requirement IDs
- [ ] Logic changed: the matching file in `docs/` updated (or no logic change; label the PR `docs-not-needed` and say why)
- [ ] Behavior changed: the feature-map spec and its platform status updated (or not a behavior change)
- [ ] New screen or changed layout: snapshots reviewed light and dark, accessibility baseline met
- [ ] Works on every platform, or the gap is listed in the feature map's platform differences
