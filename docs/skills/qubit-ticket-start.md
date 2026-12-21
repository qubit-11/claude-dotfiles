# qubit-ticket-start

Starts work on a ticket: sets up its worktree, investigates what the ticket's goal needs, reports an overview in core sentences, and ends with a detailed plan when one is needed. Called again on the same ticket, it goes on where the work stopped, up to carrying out the plan. The ticket is the starting point, not something to check.

Skill file: [SKILL.md](../../qubit-ticket-start/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Ticket KEY or link given"] --> A2["Read ticket, comments,<br/>links, attachments"]
  A2 --> A3["Goal in one sentence<br/>bug or feature"]
  A3 --> A4["Pre-check: existing work<br/>before creating anything"]
  A4 --> A16["Claim the ticket<br/>as the profile names it"]
  A16 --> A5["Set up the worktree<br/>install in the background"]
  A5 --> A6["Investigate what the goal needs<br/>unit tests as baseline"]
  A6 --> A7["Overview in chat<br/>and as a file"]
  A7 --> A8["Stop: wait for answers,<br/>or the go on the overview"]
  A8 -.->|"question for the author"| A13["Draft a ticket comment<br/>post only after OK"]
  A8 --> A14["Answers into<br/>the overview file"]
  A14 --> A9{"Overview plan enough<br/>to carry out?"}
  A9 -->|"yes"| A10{"Ask: skip the plan?"}
  A9 -->|"no"| A11["Write the detailed plan<br/>superpowers:writing-plans if available"]
  A10 -->|"no"| A11
  A10 -->|"skip"| A12["Stop, nothing implemented<br/>next: carry out the overview<br/>in this session"]
  A11 --> A15["Stop, nothing implemented<br/>next: call the skill again<br/>in a new session"]
```

Right after the pre-check, before it sets up the worktree, the skill claims the ticket as the profile's `Claim` section names it (for example status, sprint, assignee); without that section the ticket stays as it is, and a ticket assigned to someone else is taken over only after a question. Until the plan is carried out, the skill never commits or runs e2e suites; it never pushes or opens a merge request. The overview file holds the answers to its open items, so the overview or the detailed plan carries the work into a new session without this conversation. A detailed plan is carried out in a new session by calling the skill again; a small ticket's overview is carried out in the same one.

## Work already started

Both files start with the marker line `<!-- qubit-ticket-start <KEY> -->`; the overview's `Checked against` commit is the base.

```mermaid
flowchart TD
  D1["Call again with the KEY"] --> D2["Pre-check finds the worktree<br/>with the overview or plan"]
  D2 --> D3{"Stage from the files"}
  D3 -->|"❓ items open"| D4["Step 6: the open items"]
  D3 -->|"answered, no plan"| D5["Step 7: the plan"]
  D3 -->|"plan, boxes unticked"| Q
  D3 -->|"every box ticked"| D6["Done: next is review,<br/>then merge request"]
  D3 -->|"no marker"| Q
  D4 & D5 -.->|"base stale"| Q
  Q{"One question:<br/>go on · check again · stop"}
  Q -->|"go on"| D7["Step 8: carry out the plan<br/>tick boxes, commit per task,<br/>never push"]
  Q -->|"check again"| D8["Update overview and plan<br/>to the main branch,<br/>keep every answer"]
  D8 --> D3
  Q -->|"stop"| D9["Stop"]
```

A file is stale when the main branch changed it since the base and it is one of the plan's `**Files:**` paths or lies beside one. The question shows what changed in each, and recommends **check again** when a change can alter a task, **go on** otherwise, and nothing for files without the marker. Without a question the skill goes straight on at the stage.

## Implement

`implement` is the go on a saved plan. Called in the worktree, it needs no key: the plan file's marker names the ticket.

```mermaid
flowchart TD
  I1["implement, key optional"] --> I2{"Plan with the marker?"}
  I2 -->|"none"| I3["Stop: start with the key"]
  I2 -->|"several"| I4{"Ask which one"}
  I4 --> I5
  I2 -->|"one"| I5{"Stage"}
  I5 -->|"open points"| I6["Stop: call without implement"]
  I5 -->|"every box ticked"| I7["Done: next is review,<br/>then merge request"]
  I5 -->|"boxes unticked"| I8{"Stale change that<br/>can alter a task?"}
  I8 -->|"yes"| I9["Stop: show it,<br/>check again via the plain call"]
  I8 -->|"no"| I10["Step 8: carry out the plan<br/>without a question"]
```

The ticket is not read and no merge request is searched. A branch that names another ticket than the plan stops the call.

## Pre-check and worktree

```mermaid
flowchart TD
  B1["Fetch, search worktrees, branches,<br/>commits, MRs for KEY"] --> B2{"Match found?"}
  B2 -->|"none"| B6
  B2 -->|"worktree or branch"| B3{"Ask: reuse, new name, or stop"}
  B2 -->|"change already landed"| B4{"Ask: worktree still needed?"}
  B3 -->|"reuse"| B5["Enter the existing worktree"]
  B3 -->|"new name"| B6{"Production, release<br/>or hotfix named?"}
  B3 -->|"stop"| B9["Stop"]
  B4 -->|"yes"| B6
  B4 -->|"overview only"| B10["No worktree:<br/>stay in the main checkout"]
  B6 -->|"no"| B7["DEV worktree<br/>from the main branch"]
  B6 -->|"yes"| B11{"Ask: hotfix?"}
  B11 -->|"yes"| B8["HOTFIX worktree<br/>from the production branch"]
  B11 -->|"no"| B7
```

A directory or branch in the way: stop and tell the user; never delete, force, rename or retry.

## Overview

```mermaid
flowchart TD
  C1["Goal: one sentence"] --> C2["Key points: one sentence each<br/>understanding, settled decisions,<br/>bug cause, ticket contradictions"]
  C2 --> C3["Plan: one sentence per step<br/>last step: Secure"]
  C3 --> C4{"Anything open?"}
  C4 -->|"yes"| C5["Open, last:<br/>❓ problem · Why · Question · Recommendation"]
  C4 -->|"no"| C6["Ends with the plan"]
```

Evidence (`file:line`) only for a bug's cause and for a key point that contradicts the ticket. An open item states the problem first, never as a question; the question follows.

## Commands

| Command | What it does |
| --- | --- |
| `/qubit-ticket-start <KEY or link>` | Starts work on the ticket, or goes on where it stopped; the key may stand anywhere in the link. |
| `/qubit-ticket-start implement` | In the worktree: carries out the saved plan without a question; the plan names the ticket. |
| `/qubit-ticket-start <KEY or link> implement` | The same from anywhere, for that ticket's plan. |
