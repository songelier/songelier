# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues on [songelier/songelier](https://github.com/songelier/songelier/issues). Use the `gh` CLI for all operations; inside a clone it finds the repo by itself.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body-file <file> --label <role>`, with one of the triage roles in `triage-labels.md`.
- **Read an issue**: `gh issue view <number> --json number,title,body,labels,comments,blockedBy,parent`. The comments are part of the issue: read them too.
- **List issues**: `gh issue list --json number,title,labels`, with `--label` and `--state` filters as needed. Issues ready to start: `gh issue list --label ready-for-agent --search "is:open -is:blocked"`.
- **Comment**: `gh issue comment <number> --body "..."`
- **Change labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Blocking**: GitHub's own issue dependencies, set with `--blocked-by <number>` on `gh issue create`, or `gh issue edit <number> --add-blocked-by <number>`.
- **Specs**: a spec is an issue, and its tickets are its sub-issues: `gh issue create --parent <spec>`, or `gh issue edit <spec> --add-sub-issue <number>`.
- **Close**: `gh issue close <number> --comment "..."`, once the work is merged to main and pushed. Tick the acceptance criteria in the body first.

The repo will be open source later, so issues hold nothing personal: no details of a household's deployment, and no names or paths from a real music library.

Pull requests are not used, neither for our own work nor as a place to look for requests. The one exception is Dependabot's.

## Dependabot's pull requests

Dependabot proposes new versions of packages (`.github/dependabot.yml`): security fixes at once, the rest once a month. See them with `gh pr list --author app/dependabot`, and the known problems with `gh api repos/songelier/songelier/dependabot/alerts`.

- **Only merge when the user says so,** and CI has passed: `gh pr merge <number> --rebase --delete-branch`. Then `git pull` main.
- **Read what changed first.** Major versions come one at a time, as they can need changes of ours. Those are made on a local branch as usual, with the new version in it; Dependabot then closes its own pull request.
- **Not wanted?** Close it. It doesn't come back for that version.
- **A merged security fix reaches nobody until there is a release.** Say so when it concerns something in the image.

## Before GitHub

Work finished before 2026-12-12 was tracked in local markdown files under `.scratch/`, which is git-ignored and exists only on the developer's Mac. "Ticket 17" in code comments and older commits means one of those files, not issue #17. Nothing new goes there.

## When a skill says "publish to the issue tracker"

Create a GitHub issue.

## When a skill says "fetch the relevant ticket"

Read the issue as above. The user will normally pass its number.

## Wayfinding operations

Used by `/wayfinder`. The **map** is an issue with one sub-issue per ticket.

- **Map**: an issue labelled `wayfinder:map`, holding the Notes / Decisions-so-far / Fog body. Create the `wayfinder:` labels the first time they are needed.
- **Child ticket**: a sub-issue of the map, with the question in the body and a `wayfinder:<type>` label (`research`/`prototype`/`grilling`/`task`).
- **Blocking**: issue dependencies, as above. A ticket is unblocked when every issue blocking it is closed.
- **Frontier**: the map's open sub-issues that are unblocked and have no assignee; first in the map's order wins.
- **Claim**: `gh issue edit <number> --add-assignee @me`, before any work.
- **Resolve**: comment with the answer, close the issue, then append a context pointer (gist + link) to the map's Decisions-so-far.
