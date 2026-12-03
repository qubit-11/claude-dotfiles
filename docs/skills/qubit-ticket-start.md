# qubit-ticket-start

Starts work on a ticket: sets up its worktree, investigates what the ticket's goal needs, reports an overview in core sentences, and ends with a detailed plan when one is needed. The ticket is the starting point, not something to check.

Skill file: [SKILL.md](../../qubit-ticket-start/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Ticket KEY or link given"] --> A2["Read ticket, comments,<br/>links, attachments"]
  A2 --> A3["Goal in one sentence<br/>bug or feature"]
  A3 --> A4["Pre-check: existing work<br/>before creating anything"]
  A4 --> A5["Set up the worktree<br/>install in the background"]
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
  A11 --> A15["Stop, nothing implemented<br/>next: a new session in the<br/>worktree carries out the plan"]
```

The skill never commits, pushes, opens a merge request or runs e2e suites. The overview file holds the answers to its open items, so the overview or the detailed plan carries the work into a new session without this conversation. A detailed plan is carried out in a new session; a small ticket's overview is carried out in the same one.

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
| `/qubit-ticket-start <KEY or link>` | Starts work on the ticket; the key may stand anywhere in the link. |
