---
name: qubit-ticket-start
description: "Starts work on a ticket: sets up its worktree and branch, investigates in the code what the ticket's goal needs, and reports an overview in core sentences (the goal, the key points, the plan at a high level) that ends with the open points, then hands over to a detailed plan when one is needed. Use when the user gives a ticket key or link to start work on, or asks what causes the bug a ticket describes or what its feature would take. Not for checking whether a report, a claim or a ticket holds (`qubit-claim-check`), writing or cutting tickets (`qubit-ticket`), or carrying out a plan that already exists."
---

# Ticket start

## Overview

Work on a ticket starts the same way every time: read the ticket, set up a worktree,
build a picture of what has to be done, find what is open. This skill does all of it
from one call, `/qubit-ticket-start <KEY or link>`, and ends with an overview and, when
needed, a detailed plan.

The ticket is the starting point, not something to check. A ticket usually describes a
symptom or a wish; the investigation finds what only the code can say: why the bug
happens, or what a feature really needs and where it lands. The overview states it in
core sentences: the goal, the key points, the plan at a high level, and at the end what
is still open, each with the problem first and then the question. Every fact in it is
one you read yourself; it decides what the intent or the current behaviour settles,
and asks the rest.

The user's session drives the ticket from start to plan. Explore agents may search,
but they only read, and their findings are evidence only after you have read the cited
lines yourself.

## Profile and defaults

In the repository, run `python3 ~/.claude/skills/_profiles/profile.py doc ticket-start`
([_profiles/README.md](../_profiles/README.md)). Read every path it prints, in order; a
later section replaces an earlier one of the same name. From `repo.md`, use the sections
`Worktree`, `Branch name`, `Hotfix`, `Build and tests`, `e2e` and `Ignored folders`. Each
section replaces the default of the same name below. For every section the profile lacks
(all of them when it prints `none`), use the default and tell the user which defaults
you used.

The branches are values, not text: the main branch is `profile.py get mainBranch`, else
`git symbolic-ref refs/remotes/<remote>/HEAD`; the base of a hotfix is one of
`profile.py get productionBranches`: the one entry, or the entry whose name carries the
country or variant the ticket names (its name or its usual code), else ask which. Without that key, ask for the branch; never guess it
from branch names.

| Section | Default |
|---|---|
| `Ticket tracker` | Ask the user how to read the ticket. |
| `Worktree` | Remote: the one the main branch tracks, else `origin`. Folder: `.claude/worktrees/` in the main checkout, ignored by git (check with `git check-ignore`). Install: the package manager whose lockfile is in the root. |
| `Branch name` | `<KEY>-<short-title>` |
| `Hotfix` | Ask when the ticket names production, a release, a released version or a hotfix. |
| `Build and tests` | From the touched package's manifest and README. Merge request CLI: `glab` for a GitLab remote, `gh` for GitHub. |
| `e2e` | The e2e specs and their commands from the touched package's manifest and README. |
| `Ignored folders` | Ask; confirm the folder with `git check-ignore` before writing to it. |

## Workflow

1. **Read the ticket.** Take the key from the argument: a key in any case, or a link
   with the key anywhere in it (path or query). Use the tracker's case for the ticket
   and the branch, lower case for the worktree directory. Read the ticket, its comments,
   its linked tickets and its attachments. Decide bug or feature by the issue type; ask
   when the type does not tell. Write the ticket's goal in one sentence: what is
   different once it is done. Do not split the ticket into claims: it says what is
   wanted, and only the statements the plan would rest on (a named cause, a field or a
   flag said to exist) are checked in step 4. Done when you have the goal and the kind.

2. **Pre-check, before you create anything.** Fetch the remote first. Then look for
   work that exists, matching the key case-insensitively and not followed by a digit
   (`PROJ-12` must not match `PROJ-123`):
   - `git worktree list` and `git branch -a`;
   - `git log --all --oneline -i -E --grep='<KEY>([^0-9]|$)'`;
   - open and merged merge requests that name the key (CLI from `Build and tests`).
   Show the user every match with its path, branch, commit or merge request, and ask:
   - **a worktree or branch exists:** reuse it, create a new one under another name, or
     stop;
   - **the change already landed:** is a worktree still needed, or is the overview
     enough?
   Done when nothing matched or the user has decided.

3. **Set up the worktree.**
   - **Reuse:** enter the existing worktree; for an existing branch without a worktree,
     `git worktree add <dir> <branch>`, then provision and enter it as below.
   - **New:** type `DEV` based on `<remote>/<main branch>`; when `Hotfix` applies, ask,
     and on a yes use type `HOTFIX` based on `<remote>/<production branch>`. Name the directory by
     the worktree-naming rule in your CLAUDE.md (`<TYPE>-<ticket>-<name>`) and the branch by `Branch name`. Create it by the `Worktree` route.
   - **None** (the user chose the overview only): stay in the main checkout and skip
     the install, the build and the test runs of step 4.
   Then enter the worktree, and only then start the install in the background, from
   inside it. When a directory or a branch is in the way, stop and tell the user; never
   delete, force, rename or retry. Done when the session is in the worktree.

4. **Investigate** what the goal needs, with no depth limit: follow the calls, the data
   and the configuration as far as the plan needs.
   - **Bug:** the ticket describes the symptom; find the root cause. A cause the ticket
     names is checked like any other cause. When two causes remain possible, keep both
     as candidates and name what decides.
   - **Feature:** find what already exists (part of it may, behind a flag or in another
     module), what is really missing, where the change lands (packages, interfaces,
     data model, migrations), and the patterns and decisions it must follow.
   - **Ticket statements:** check one only where the plan rests on it. One that does not
     hold and changes the plan becomes a key point; any other is left alone.
   - **Another repository:** when the calls lead into one, read it as you read this
     one: fetch its remote, take its branches from `profile.py` run inside it, and read
     `<remote>/<ref>` from git; its checkout as it lies is no evidence. When the cause
     lies there, the report says so with that evidence, and this repository gets no fix
     for it (step 7).
   - **Tests:** find the unit and e2e specs that cover the code. Wait for the install to
     finish, then build what the touched packages' tests need, in the background
     (`Build and tests`). Run the relevant unit specs as a baseline. For a bug, write a
     test that reproduces it when that is cheap. List the e2e specs with their commands (`e2e`);
     do not run them.
   - **Decide what is settled:** a question that the ticket's intent or the current
     behaviour answers is a decision and becomes a key point with its basis. A fork
     that neither settles is an open item.
   Done when you can write the goal, the key points and every plan step, or name the
   open item that keeps a step from being complete.

5. **Report.** Write the overview by [FORMAT.md](FORMAT.md) and run its checklist; it
   ends with every open item, each starting with ❓ and its problem (FORMAT.md, Open).
   Show it in the chat and save it as `<ignored folder>/tickets/<KEY>-overview.md` in
   the worktree, or in the main checkout when there is none. Done when both exist and
   match.

6. **Stop** and wait for the user's answers to the open items, or for their go on the
   overview when there are none. When a question is for the ticket
   author, draft it in the chat; post it as a ticket comment only after the user's
   explicit OK. Write every answer into the overview file as FORMAT.md (Answered)
   shows, so the file holds what a new session needs. Done when every open item is
   answered and written, or the user gave the go or moved on.

7. **Detailed plan.** When every step of the overview's plan can be carried out from its
   sentence (a small ticket), propose to skip the detailed plan: the overview is the
   plan. The user decides. Otherwise write the plan as
   `<ignored folder>/plans/<KEY>-plan.md` in the worktree, so a new session there can
   carry it out without this conversation. When the skill `superpowers:writing-plans`
   is available, write it with that skill, the overview file as its spec, and skip its
   execution handoff. Either way the plan holds:
   - a link to the overview file and the answers to its open items;
   - the tasks in order, each with the files it changes, the test that proves it (a
     failing test first for a bug), and the command whose output shows it is done;
   - the e2e specs to run at the end, with their commands.
   A change in another repository is planned in a session there, never here:
   when the cause lies elsewhere, the plan holds only what this repository needs (often
   nothing), and the overview is what goes on. Stop once the plan is saved; do not
   start implementing. End with one line that names the next step: with a detailed
   plan, carry it out in a new session in the worktree, with the plan's path; without
   one, carry out the overview's plan in this session. Done when the plan is saved or
   the user chose to skip it, and the next step is named.

## Never

- Commit, push, or open a merge request.
- Write to the ticket, except the drafted question of step 6 after the user's explicit
  OK. No status, assignee, field or link changes, even when a repository rule asks for
  them.
- Delete, force, rename or retry when a worktree or branch is in the way.
- Run e2e suites during the investigation.
- Hand the ticket to a subagent that implements it.
- State a cause as a key point that the evidence does not prove.
