---
name: qubit-ticket-start
description: "Starts work on a ticket: sets up its worktree and branch, investigates in the code what the ticket's goal needs, and reports an overview in core sentences (the goal, the key points, the plan at a high level) that ends with the open points, then hands over to a detailed plan when one is needed. Called again on a ticket it started, it picks up where the work stopped: the open points, the plan, or carrying out the plan; with `implement`, it carries out a saved plan without asking, inside the worktree without the key. Use when the user gives a ticket key or link to start or continue work on, or asks what causes the bug a ticket describes or what its feature would take. Not for checking whether a report, a claim or a ticket holds (`qubit-claim-check`), or writing or cutting tickets (`qubit-ticket`)."
argument-hint: "<KEY or link> | [<KEY or link>] implement"
---

# Ticket start

## Overview

Work on a ticket starts the same way every time: read the ticket, claim it, set up a
worktree, build a picture of what has to be done, find what is open. This
skill does all of it from one call, `/qubit-ticket-start <KEY or link>`, and ends with
an overview and, when needed, a detailed plan. The same call in a later session finds the overview and the
plan in the ticket's worktree and goes on from there (Work already started), up to
carrying out the plan (step 8). `/qubit-ticket-start implement`, called in the
worktree, carries out its saved plan without the key and without a question
(Implement).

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
`Worktree`, `Branch name`, `Hotfix`, `Build and tests`, `e2e`, `Ignored folders`, and
for step 8 `Commits` and `Full stack`. Each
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
| `Claim` | None: the ticket stays as it is. |
| `Worktree` | Remote: the one the main branch tracks, else `origin`. Folder: `.claude/worktrees/` in the main checkout, ignored by git (check with `git check-ignore`). Install: the package manager whose lockfile is in the root. |
| `Branch name` | `<KEY>-<short-title>` |
| `Hotfix` | Ask when the ticket names production, a release, a released version or a hotfix. |
| `Build and tests` | From the touched package's manifest and README. Merge request CLI: `glab` for a GitLab remote, `gh` for GitHub. |
| `e2e` | The e2e specs and their commands from the touched package's manifest and README. |
| `Ignored folders` | Ask; confirm the folder with `git check-ignore` before writing to it. |
| `Commits` | The repository's commit rules from its CLAUDE.md or contributing guide. |
| `Full stack` | The touched package's README; ask when it names no way to start the stack. |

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
   - `git worktree list` and `git branch -a`, each piped through
     `grep -i -E '<KEY>([^0-9]|$)'`;
   - `git log --all --oneline -i -E --grep='<KEY>([^0-9]|$)'`;
   - open and merged merge requests that name the key (CLI from `Build and tests`).
   Show the user every match with its path, branch, commit or merge request, and ask:
   - **a worktree or branch exists:** reuse it, create a new one under another name, or
     stop;
   - **the change already landed:** is a worktree still needed, or is the overview
     enough?
   When a matching worktree, or the main checkout, holds this skill's overview or plan
   for the key, go to Work already started instead: its question lists the matches and
   replaces the reuse question. Done when nothing matched or the
   user has decided.

3. **Claim the ticket, then set up the worktree.**
   - **Claim** the ticket first, on New and Reuse, never on None: set what the
     profile's `Claim` section names. It comes before the worktree, so the team sees who
     works on the ticket as early as possible. Starting the ticket is starting the work,
     so its status moves whatever it was before; open items of the session are part of
     that work. A field that already holds its value is skipped. When the ticket is
     assigned to someone else, ask before taking it over; when step 2 asks too, both
     questions go into one AskUserQuestion call. Name in one line what changed.
   - **Reuse:** enter the existing worktree; for an existing branch without a worktree,
     `git worktree add <dir> <branch>`, then provision and enter it as below.
   - **New:** type `DEV` based on `<remote>/<main branch>`; when `Hotfix` applies, ask,
     and on a yes use type `HOTFIX` based on `<remote>/<production branch>`. Name the directory by
     the worktree-naming rule in your CLAUDE.md (`<TYPE>-<ticket>-<name>`) and the branch by `Branch name`. Create it by the `Worktree` route.
   - **None** (the user chose the overview only): stay in the main checkout and skip
     the install, the build and the test runs of step 4.
   Then enter the worktree, and only then start the install in the background, from
   inside it. When a directory or a branch is in the way, stop and tell the user; never
   delete, force, rename or retry. A stop after the claim leaves the claim in place:
   the stop names what stays claimed, and undoing it is the user's call.
   Done when the ticket is claimed and the session is in the worktree.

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
   the worktree, or in the main checkout when there is none. The file starts with the
   marker line `<!-- qubit-ticket-start <KEY> -->`, which the chat leaves out. Done when
   both exist and match.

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
   - the marker line `<!-- qubit-ticket-start <KEY> -->` as its first line;
   - a link to the overview file, the answers to its open items, and the overview's
     `Checked against: <branch> @ <short sha>`;
   - the tasks in order, each a heading `### Task <n>: <name>` with its steps as
     `- [ ]` checkboxes, the test that proves it (a failing test first for a bug), and
     the command whose output shows it is done;
   - in each task, the files it creates or changes as a list under `**Files:**`, one
     full path from the repository root per line, never a brace list or a bare name,
     because Work already started compares these paths with the main branch;
   - the e2e specs to run at the end, with their commands.
   A change in another repository is planned in a session there, never here:
   when the cause lies elsewhere, the plan holds only what this repository needs (often
   nothing), and the overview is what goes on. Stop once the plan is saved; do not
   start implementing. End with one line that names the next step: with a detailed
   plan, call `/qubit-ticket-start <KEY>` again in a new session, which finds the plan
   and carries it out (step 8); without one, carry out the overview's plan in this
   session. Done when the plan is saved or the user chose to skip it, and the next step
   is named.

8. **Carry out the plan**, only after the user chose it in the question of Work
   already started, or called `implement` (Implement). Enter the worktree first. Read the overview and the plan in full:
   the plan's tasks are the work, and the overview's answers are its decisions.
   - **How:** with the way the user chose; under `implement`, the way Implement takes
     from the plan. `superpowers:subagent-driven-development`
     or `superpowers:executing-plans` when available; otherwise take the tasks in
     order yourself, and in each step write the test, see it fail, write the code, and
     run the task's command.
   - **After each task:** tick its boxes in the plan file, then commit the task by
     `Commits`. A step that cannot run here (a manual check, a system not reachable)
     is ticked with `(not run: <why>)` after it, and the final report names it. The
     plan file itself stays uncommitted in its ignored folder.
   - **A task that does not go as planned:** a test or command whose output differs
     from the plan, or code that contradicts a decision. Stop and show it. A decision
     the code contradicts goes back to the user as a new ❓ item in the overview; the
     plan's decisions are never changed on your own.
   - **At the end:** run the unit specs of every touched package, and the plan's e2e
     specs by `Full stack`, and report each result as it came out.
   Done when every box is ticked, the specs ran, and the last line names the next step:
   a review (`qubit-code-review`), then the merge request (`qubit-merge-request`).

## Work already started

A ticket this skill started has its stage in two files in its worktree, or in the main
checkout for an overview without one: `<ignored folder>/tickets/<KEY>-overview.md` and
`<ignored folder>/plans/<KEY>-plan.md`. A file is this skill's when its first line is
`<!-- qubit-ticket-start <KEY> -->`. Read the stage from them:

| Files | Stage |
|---|---|
| overview with a line that starts with ❓ | step 6 |
| overview without such a line, no plan | step 7 |
| plan with a box still `- [ ]` | step 8, after the question |
| plan with every box ticked | done: name the next step of step 8 |
| an overview or plan at these paths without the marker | foreign: show it, then the question without a recommendation |

A task is done when every box under its heading is ticked; progress counts tasks.

**Base:** the commit in the overview's `Checked against`. Run
`git diff --name-only <sha> <remote>/<main branch>` after the fetch of step 2. A changed
file is stale when it is one of the plan's `**Files:**` paths or lies in the same folder
as one; without a plan, when it is a `file:line` path of the overview. Files in another
repository are not part of this check.

**The question,** when the stage is step 8, the files are foreign, or a file is stale;
otherwise enter the worktree and go on at the stage without asking. It shows:
- the worktree and branch it found;
- the stage and the progress (`2 of 6 tasks done`);
- the branch's own commits since the base, and uncommitted changes from `git status`;
- each stale file with what changed in it, in a few words from its diff.

Its options:
- **go on** at the stage. For step 8 with `superpowers` available, this splits into
  **subagent-driven** and **in this session**;
- **check again** (Check again);
- **stop**.

Recommend **check again** when a stale change can alter a task: code, a signature, a
schema, a test. Recommend **go on** when no file is stale, or every stale change is in
comments, formatting or a file no task depends on. For step 8, recommend the way of
carrying out that the plan's header names, else **in this session**. Recommend nothing
for foreign files. On any answer but stop, enter the worktree as in step 3 (Reuse)
first.

## Implement

`/qubit-ticket-start implement`, or `/qubit-ticket-start <KEY or link> implement`, is
the user's go on a saved plan: it carries the plan out without the question of Work
already started. Steps 1 to 7 do not run: the ticket is not read, and no merge request
is searched. Profile and defaults apply as always.

1. **Find the plan.** A plan is a file `<ignored folder>/plans/<KEY>-plan.md` whose
   first line is the marker.
   - **Without a key:** the plans in the current checkout; the key is the one the
     marker names. None: stop with one line: "No plan of this skill here; start with
     `/qubit-ticket-start <KEY>`." Several: ask which one.
   - **With a key:** the plan in the worktrees whose path or branch matches the key
     (`git worktree list`, matched as in step 2), else in the main checkout. None: stop
     with the same line.
   - When the current branch names a ticket key (matched as in step 2) other than the
     plan's, stop and show both.
2. **Read the stage** as in Work already started. Only a plan with a box still `- [ ]`
   goes on. Every box ticked: done, name the next step of step 8. A plan with open ❓
   items in its overview: stop with one line: "<KEY> has open points; go on with
   `/qubit-ticket-start <KEY>`."
3. **Check the base:** fetch the remote, then the Base check of Work already started.
   A stale change that can alter a task (code, a signature, a schema, a test): stop,
   show each such file with what changed, and name `/qubit-ticket-start <KEY>`, whose
   question offers Check again. Stale changes only in comments, formatting or a file
   no task depends on: name them in one line and go on.
4. **Carry out** the plan as in step 8, in the worktree that holds it (enter it as in
   step 3, Reuse, when the session is elsewhere), the way the plan's header
   recommends, else the first one it names, else in this session. A header names one
   only when `superpowers:writing-plans` wrote the plan, and the way needs
   `superpowers`; without it, in this session.

## Check again

Brings the overview and the plan up to today's main branch and keeps the user's
decisions.

1. When the branch has no commits of its own and no uncommitted changes, move it with
   `git merge --ff-only <remote>/<main branch>`. Otherwise leave it as it is and read
   the main branch from git (`git show <remote>/<main branch>:<path>`).
2. Check each key point, plan step and task against the main branch as in step 4,
   starting with the stale files.
3. Keep every ✅ answer as it stands. An answer that today's code no longer fits gets a
   new ❓ item that names it and asks again.
4. Update both files in place: the changed key points, steps and tasks, and every
   `Checked against`. A ticked task stays ticked unless the main branch changed its
   code.
5. Show a short list of what changed. Then read the stage again: step 6 or 7 goes on at
   once; step 8 asks the question again, now with **go on** recommended unless the
   check found a new ❓ item.

## Never

- Commit before step 8.
- Push, or open a merge request.
- Write to the ticket, except the claim of step 3 as the profile's `Claim` section
  names it, and the drafted question of step 6 after the user's explicit OK. No other
  status, assignee, field or link changes, even when a repository rule asks for them.
- Delete, force, rename or retry when a worktree or branch is in the way.
- Run e2e suites before step 8.
- Hand the ticket to a subagent that implements it. In step 8, subagents carry out
  single tasks only when the user chose subagent-driven, or `implement` took it from
  the plan's header.
- Delete or rewrite an answer in the overview; Check again asks anew instead.
- State a cause as a key point that the evidence does not prove.
