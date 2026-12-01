---
name: qubit-merge-request-cleanup
description: "Removes what merged or closed merge requests or pull requests leave behind: worktrees (own work and reviews), local branches whose remote branch is gone, review run folders, and the review reports published from them. Reads each item's merge request state from the host, keeps anything with unpushed work or without a merge request, shows one table and removes only after the user's OK. Use when the user asks to clean up, tidy or prune worktrees, local branches or review reports, or asks which of them are done or can go. Not for work whose merge request is still open (removing it is the user's call), or for remote branches, merge requests, tickets and comments."
---

# Merge request cleanup

## Overview

A merge request leaves things behind: the worktree it was developed in, its local
branch (the host usually deletes the remote one at the merge), review worktrees of it,
their run folders and the review reports published from them. While the merge request
is open they are needed, for fixes and re-reviews. Once it is merged or closed, what
mattered is in the merge request and its threads, and the rest can go.

**An item goes when every merge request it belongs to is merged or closed and nothing in
it is missing from them.** The merge request's state on the host is the only proof that
work is done: never a folder name (naming rules change), never git ancestry (a rebase, a
squash or a branch without own commits fools it). Ancestry may only keep an item, never
remove one. An item without a merge request is reported, never removed.

## Items

| Item | Found by | Its merge requests |
| --- | --- | --- |
| worktree on a branch | `git worktree list --porcelain` | those whose source branch is the branch, plus those of its run folders |
| detached worktree | the same | those of its run folders; without any, it has none |
| local branch without a worktree, whose remote branch is gone | `git for-each-ref --format='%(refname:short)' refs/heads`, minus the branches of the remote listing (step 1) | those whose source branch is the branch |
| run folder outside a worktree | the folders in `~/.claude/review-runs/` whose `mrUrl` names this repository's host and project | the one its `mrUrl` names |

A run folder's merge request: `mrUrl` in its `report/findings.json`; without it, for
`meta.subjectType` `branch`, those of the branch `meta.subjectLine` names before ` → `;
`patch` and `files` runs have none. A run folder's reports are every `"artifactUrl"`
value in the JSON files anywhere below it (`rerun-*` subfolders and earlier
`findings.*.json` included), without duplicates.

A local branch that still exists on the remote is no item: long-lived branches
(environments, releases) live there, and an own branch whose remote one was kept after
the merge shows up through its worktree, or not at all.

Never items: the main checkout and its branch, the worktree the session runs in and its
branch, the branches of the profile keys `mainBranch`, `productionBranches` and
`candidateBranches` (`python3 ~/.claude/skills/_profiles/profile.py get <key>`,
[_profiles/README.md](../_profiles/README.md)).

## Workflow

1. **Set the ground.** The main checkout is the first entry of
   `git worktree list --porcelain`; run every git command with `git -C <main checkout>`
   or `git -C <worktree>`, never `cd` into a worktree. The remote is the one the main
   branch tracks (`git config --get branch.<main branch>.remote`), else `origin`. Run
   `git fetch --prune <remote>`, then list the remote's branches once with
   `git ls-remote --heads <remote>`; when either fails, stop and say so. The host's
   command-line tool: `glab` for GitLab, `gh` for GitHub; when it is missing or not
   logged in, stop and say so. "Own" means authored with the main checkout's
   `git config user.email`.
2. **Read the merge requests.** For each item, by branch or by number:

   | Host | By branch | By number |
   | --- | --- | --- |
   | GitLab | `glab mr list --source-branch <branch> --all --per-page 100 -F json` | `glab mr view <iid> -F json` |
   | GitHub | `gh pr list --head <branch> --state all --json number,state,headRefOid,baseRefName,url` | `gh pr view <n> --json number,state,headRefOid,baseRefName,url` |

   Keep per merge request its number, state, head sha (`sha`, `headRefOid`), target
   branch and URL. Done: GitLab `merged`, `closed`; GitHub `MERGED`, `CLOSED`. Every
   other state (`opened`, `locked`, `OPEN`) is open. A head sha that is not in the
   local repository is fetched without creating a ref:
   `git fetch <remote> refs/merge-requests/<iid>/head` on GitLab,
   `git fetch <remote> refs/pull/<n>/head` on GitHub.
3. **Decide each item.** Check every row; a kept item names every reason that applies,
   so "no merge request" does not hide changes or unpushed commits. `<tip>` is the
   branch, or `HEAD` of a detached worktree. A run folder outside a worktree is decided
   by its merge request's state alone.

   | Condition | Verdict |
   | --- | --- |
   | no merge request | keep: no merge request |
   | a merge request open | keep: open |
   | changes: `git -C <worktree> status --porcelain` prints anything | keep: changes |
   | own commits on no remote and in no merge request head (below) | keep: unpushed commits, without a merge request; ask, with one: a warning that names each such commit by its subject |
   | a stash made on the branch: `git stash list --format=%gs` has a line `WIP on <branch>:` or `On <branch>:` | keep: stash |
   | a merge request targets a production branch, and its head sha is not an ancestor of `<remote>/<main branch>` | keep: not merged back |
   | a worktree's branch is in the remote listing | ask: remote branch still there |
   | none of the above | remove |

   **Own commits missing from the merge requests.** The candidates are
   `git log --author=<email> --format=%H <tip> --not <every head sha> --remotes`. A
   rebase before the merge rewrites commits, so a candidate still counts as contained
   when, for one head sha, its patch is there (`git cherry <head sha> <tip>` does not
   mark it `+`) or its message is: the same subject and body among
   `git log --format=%B <merge base of tip and head sha>..<head sha>`. What is left is
   work that never reached a merge request, usually a fix committed and not pushed before
   the merge. That should not happen, so it is a warning: its row names each such
   commit, and the user looks at it before naming the row.

   Keep wins over ask, ask over remove. A worktree's verdict covers its branch and its
   run folders: they go or stay together. Commits of others the merge request lacks (a
   colleague's branch fetched before a rebase) do not keep an item.
4. **List what a removal drops unseen.** `git worktree remove` deletes ignored files
   without asking. For each worktree to remove or ask about, list the user's own:
   - every file below the repository's `Ignored folders` in the worktree (`find`); the
     folders are the profile's section of that name, from
     `profile.py doc merge-request-cleanup`, every path it prints, in order;
   - every ignored path whose rule comes from `info/exclude`, other than `review-runs/`:
     ```bash
     git -C <worktree> status --porcelain --ignored | sed -n 's/^!! //p' \
       | git -C <worktree> check-ignore -v --stdin | grep 'info/exclude'
     ```
5. **Show the tables and ask.** First the items to remove, then the items to ask about,
   each in this shape (the Item cell: the worktree folder, the branch, or the run
   folder's name):

   ```md
   | Item | Merge request | Goes | Unseen files |
   | --- | --- | --- | --- |
   | REVIEW-proj-12-login | !41 merged | worktree, branch `ab/PROJ-12-login`, 1 run folder, 2 reports | — |
   | `cd/PROJ-9-export` | !37 closed | branch | — |
   ```

   The ask table has one more column, Why, with its verdict from step 3. Below them,
   the kept items, one line each with all their reasons; items kept only because a
   merge request is open are counted (worktrees and branches without a worktree), not
   listed. Then one AskUserQuestion: remove all rows of the first table, remove some
   (the user names them, from either table), or nothing. An ask row is only removed
   when the user names it. Nothing is removed before the answer.
6. **Remove,** item by item, in this order:
   1. **Reports:** the Artifact tool, `action: "delete"`, per URL; each delete has its
      own confirmation. A report already gone is noted. A report not deleted keeps its
      run folder, and with it its worktree: the link is stored nowhere else.
   2. **Worktree:** `git -C <main checkout> worktree remove <path>`. When git refuses,
      the item stays with git's message; its branch stays too.
   3. **Branch:** `git -C <main checkout> branch -D <branch>`. `-D`, because step 3
      replaced git's merge check, which compares with the local main branch and refuses
      rebased and squashed branches.
   4. **Run folders outside a worktree:** `rm -r` on the folder, and on its `.html` copy
      beside it when there is one.
   5. **Exclude lines:** the lines of `info/exclude` (below
      `git rev-parse --git-common-dir`) that name a removed run folder.

   Then `git -C <main checkout> worktree prune`.
7. **Report** one line per removed item, then the kept items that need the user: changes,
   unpushed commits, a stash, not merged back, a refusal.

## Never

- Remove an item without its merge request state read in this run, or take git ancestry
  (`git branch --merged`, `merge-base`) as proof of a merge.
- Remove an item without a merge request, with changes, with own unpushed commits or with
  a stash; remove an ask row the user did not name.
- `git worktree remove --force`, or delete anything before the user's answer in step 5.
- Delete a remote branch, a merge request, a ticket, a comment, or a published page that
  no run folder names.
