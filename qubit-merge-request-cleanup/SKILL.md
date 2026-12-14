---
name: qubit-merge-request-cleanup
description: "Removes what merged or closed merge requests or pull requests leave behind: worktrees (own work and reviews), local branches whose remote branch is gone, review run folders, the review reports published from them, and review reports whose run folder is gone (found by the merge request number in their title). Reads each item's merge request state from the host, keeps anything with unpushed work or without a merge request, removes clean items at once, asks only about uncertain ones, and ends with one report: what was removed and what could be orphaned. Use when the user asks to clean up, tidy or prune worktrees, local branches or review reports, or asks which of them are done or can go. Not for work whose merge request is still open (removing it is the user's call), or for remote branches, merge requests, tickets and comments."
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

A report's link is stored in its run folder only. When the folder goes some other way (by
hand, by another session, under a key the skill no longer reads), the report stays
online with nothing pointing to it. Its title still names its merge request
(`<name> · MR <n> · <ticket>`), so a sweep of the published pages finds it.

## Items

| Item | Found by | Its merge requests |
| --- | --- | --- |
| worktree on a branch | `git worktree list --porcelain` | those whose source branch is the branch, plus those of its run folders |
| detached worktree | the same | those of its run folders; without any, it has none |
| local branch without a worktree, whose remote branch is gone | `git for-each-ref --format='%(refname:short)' refs/heads`, minus the branches of the remote listing (step 1) | those whose source branch is the branch |
| run folder outside a worktree | the folders in `~/.claude/review-runs/` whose `mrUrl` names this repository's host and project | the one its `mrUrl` names |
| report without run folder | the publish target's `list` (step 1): pages whose title matches `\b(MR\|PR) !?#?(\d+)\b`, minus every report URL of every run folder (all worktrees and `~/.claude/review-runs/`, kept items included) | the one with that number in this repository, when the title's ticket key (`[A-Z][A-Z0-9]+-\d+`), if it has one, is in that merge request's source branch or title |

A run folder's merge request: `mrUrl` in its `report/findings.json`; without it, for
`meta.subjectType` `branch`, those of the branch `meta.subjectLine` names before ` → `;
`patch` and `files` runs have none. A run folder's reports are every `"reportUrl"`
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
   Then list the published pages with the publish target's `list`
   ([_publish/README.md](../_publish/README.md); read its adapter at this step). A
   target without `list`, or a failed one, skips the sweep, and step 7 says so. The list
   holds only the pages of the account the session runs in
   (`${CLAUDE_CONFIG_DIR:-~/.claude}`).
2. **Read the merge requests.** For each item, by branch or by number:

   | Host | By branch | By number |
   | --- | --- | --- |
   | GitLab | `glab mr list --source-branch <branch> --all --per-page 100 -F json` | `glab mr view <iid> -F json` |
   | GitHub | `gh pr list --head <branch> --state all --json number,state,headRefOid,baseRefName,url,mergeCommit` | `gh pr view <n> --json number,state,headRefOid,baseRefName,url,mergeCommit` |

   Keep per merge request its number, state, head sha (`sha`, `headRefOid`), landed
   sha, target branch and URL. The landed sha is the commit the merge put on the target
   branch: GitLab `squash_commit_sha`, else `merge_commit_sha`; GitHub `mergeCommit.oid`;
   empty for an open or closed-unmerged request, and for a fast-forward or rebase merge. Done: GitLab `merged`, `closed`; GitHub `MERGED`, `CLOSED`. Every
   other state (`opened`, `locked`, `OPEN`) is open. A head sha that is not in the
   local repository is fetched without creating a ref:
   `git fetch <remote> refs/merge-requests/<iid>/head` on GitLab,
   `git fetch <remote> refs/pull/<n>/head` on GitHub.
3. **Decide each item.** Check every row; a kept item names every reason that applies,
   so "no merge request" does not hide changes or unpushed commits. `<tip>` is the
   branch, or `HEAD` of a detached worktree. A run folder outside a worktree is decided
   by its merge request's state alone.

   A report without run folder is decided apart from this table: no merge request with
   its number in this repository, or one whose source branch and title lack the title's
   ticket key, means a report of another repository, and it is no item. A merge request
   open: keep, without a line in step 7. Merged or closed: ask, "report without run
   folder"; the title is the only proof, and a page about a merge request may be one the
   user keeps, so it is never removed without the user naming it.

   | Condition | Verdict |
   | --- | --- |
   | no merge request | keep: no merge request |
   | a merge request open | keep: open |
   | changes: `git -C <worktree> status --porcelain` prints anything | keep: changes |
   | own commits on no remote and in no merge request head (below) | keep: unpushed commits, without a merge request; ask, with one: a warning that names each such commit by its subject |
   | a stash made on the branch: `git stash list --format=%gs` has a line `WIP on <branch>:` or `On <branch>:` | keep: stash |
   | a merge request targets a production branch, and its landed sha (its head sha when it has none) is not an ancestor of `<remote>/<main branch>` | keep: not merged back |
   | a worktree's branch is in the remote listing | ask: remote branch still there |
   | none of the above | remove |

   **Own commits missing from the merge requests.** The candidates are
   `git log --author=<email> --format=%H <tip> --not <every head sha> --remotes`. A
   rebase before the merge rewrites commits, so a candidate still counts as contained
   when, for one head sha, its patch is there (`git cherry <head sha> <tip>` does not
   mark it `+`) or its message is: the same subject and body among
   `git log --format=%B <merge base of tip and head sha>..<head sha>`. What is left is
   work that never reached a merge request, usually a fix committed and not pushed before
   the merge. That should not happen, so it is a warning: its ask row names each such
   commit, and the user looks at it before naming the row.

   The landed sha, not the head sha, is what must reach the main branch: a squash merge
   never puts the head sha into history, so the head sha is no ancestor of anything and
   would keep every squash-merged request. Only a merged request has a landed sha; a
   closed one has none and falls back to its head sha.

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

   A worktree to remove with any such file becomes an ask row: unseen files.
5. **Ask, only about the ask rows.** Without ask rows there is no question: invoking the
   skill is the OK for the remove rows. With ask rows, show only them, in this shape
   (the Item cell: the worktree folder, the branch, the run folder's name, or the page's
   title), and
   nothing else: no remove rows, no kept items.

   ```md
   | Item | Merge request | Goes | Why | Unseen files |
   | --- | --- | --- | --- | --- |
   | REVIEW-proj-12-login | !41 merged | worktree, branch `ab/PROJ-12-login`, 1 run folder | remote branch still there | — |
   | DEV-proj-9-export | !37 closed | worktree, branch `cd/PROJ-9-export` | unseen files | `docs/plans/export.md` |
   | Login rework · MR 12 · PROJ-12 | !12 merged | report https://claude.ai/artifact/… | report without run folder | — |
   ```

   Then one AskUserQuestion: remove all of them, some (the user names them), or none.
   An ask row is only removed when the user names it.
6. **Remove** the remove rows and the named ask rows, item by item, in this order:
   1. **Reports:** `delete` per URL, then `unpin`, by the publish target's adapter
      ([_publish/README.md](../_publish/README.md); read it at this step). A report
      already gone is noted. A report not deleted keeps its run folder, and with it its
      worktree: the link is stored nowhere else.
   2. **Worktree:** `git -C <main checkout> worktree remove <path>`. When git refuses,
      the item stays with git's message; its branch stays too.
   3. **Branch:** `git -C <main checkout> branch -D <branch>`. `-D`, because step 3
      replaced git's merge check, which compares with the local main branch and refuses
      rebased and squashed branches.
   4. **Run folders outside a worktree:** `rm -r` on the folder, and on its `.html` copy
      beside it when there is one.
   5. **Reports without run folder:** `delete`, then `unpin`, as in 1, with the slug
      from the list.
   6. **Exclude lines:** the lines of `info/exclude` (below
      `git -C <main checkout> rev-parse --path-format=absolute --git-common-dir`) that
      name a removed run folder.

   Then `git -C <main checkout> worktree prune`.
7. **Report,** the only text the user reads after step 1, in two parts:
   - **Removed:** one line per removed item with its merge request; a report already
     gone is said in that line.
   - **Swept:** one line: the account whose pages the sweep listed, or that the sweep was
     skipped and why. Pages published from another account are not in the list: run the
     skill there for them.
   - **Could be orphaned:** one line per kept item that nothing anchors, with all its
     reasons: no merge request, own unpushed commits (counted), changes, a stash, not
     merged back, git's refusal. An item with an open merge request appears only for own
     commits missing from that merge request, each named by its subject: its changes and
     stashes are ongoing work.

   Nothing else: no items kept only for an open merge request, not even counted, and no
   ask row the user just kept.

   **Could be orphaned** comes last, in a block, since it is what the user has to look
   at, so the eye finds it from the top, the bottom and the left edge: a double line above and below, exactly 60 `═` characters written out, never
   Markdown `---`, which a terminal may render as a short dash; every line between them
   starts with `┃ ` (a heavy vertical bar and a space); between two parts stands a line
   holding only `┃`, so the parts stand apart and the bar stays whole; a line that
   belongs to a numbered step is indented after the bar to the step's text; a line is
   as long as its content, since the terminal wraps it to the window, and a link starts
   a line of its own; plain lines, never inside a code block.
   Each item is one part. Nothing could be orphaned: no block, and the report ends
   with the swept line.

   ```md
   ════════════════════════════════════════════════════════════
   ┃ **Could be orphaned**
   ┃
   ┃ <worktree or branch> · <reasons>
   ┃
   ┃ <worktree or branch> · <reasons>
   ════════════════════════════════════════════════════════════
   ```

## Never

- Remove an item without its merge request state read in this run, or take git ancestry
  (`git branch --merged`, `merge-base`) as proof of a merge.
- Remove an item without a merge request, with changes, with own unpushed commits or with
  a stash; remove an ask row the user did not name.
- `git worktree remove --force`, or remove an ask row before the user's answer in step 5.
- Delete a remote branch, a merge request, a ticket or a comment; or a published page
  that no run folder names, unless it is a report without run folder the user named in
  step 5.
