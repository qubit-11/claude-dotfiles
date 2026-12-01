# qubit-ticket-start

Starts work on a ticket: sets up its worktree, checks every claim against the code, reports the root cause or the gap, and ends with a plan.

Skill file: [SKILL.md](../../qubit-ticket-start/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Ticket KEY or link given"] --> A2["Read ticket, comments,<br/>links, attachments"]
  A2 --> A3["Split into claims<br/>bug or feature"]
  A3 --> A4["Pre-check: existing work<br/>before creating anything"]
  A4 --> A5["Set up the worktree<br/>install in the background"]
  A5 --> A6["Investigate every claim<br/>unit tests as baseline"]
  A6 --> A7["Diagnosis in chat<br/>and as a file"]
  A7 --> A8["Stop: wait for answers,<br/>or the go on intent and decisions"]
  A8 -.->|"question for the author"| A13["Draft a ticket comment<br/>post only after OK"]
  A8 --> A9{"Few lines in one file?"}
  A9 -->|"yes"| A10{"Ask: skip the plan?"}
  A9 -->|"no"| A11["Write the plan<br/>superpowers:writing-plans if available"]
  A10 -->|"no"| A11
  A10 -->|"skip"| A12["Stop: nothing implemented"]
  A11 --> A12
```

The skill never commits, pushes, opens a merge request or runs e2e suites. The plan is written so a new session in the worktree can carry it out.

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
  B4 -->|"diagnosis only"| B10["No worktree:<br/>stay in the main checkout"]
  B6 -->|"no"| B7["DEV worktree<br/>from the main branch"]
  B6 -->|"yes"| B11{"Ask: hotfix?"}
  B11 -->|"yes"| B8["HOTFIX worktree<br/>from the production branch"]
  B11 -->|"no"| B7
```

A directory or branch in the way: stop and tell the user; never delete, force, rename or retry.

## Diagnosis head

```mermaid
flowchart TD
  C0["Intent: one sentence<br/>in own words"] --> C1{"Ticket kind"}
  C1 -->|"bug"| C2{"Evidence proves<br/>one cause?"}
  C2 -->|"yes"| C3["Cause: with file and line"]
  C2 -->|"no"| C4["Cause candidates:<br/>each with what decides"]
  C1 -->|"feature"| C5["Gap and touch points<br/>migration yes or no"]
  C3 --> C6{"Claim changes<br/>the build?"}
  C4 --> C6
  C5 --> C6
  C6 -->|"yes"| C10["Table row:<br/>does not hold, or needs a decision"]
  C6 -->|"no"| C11["Holds: line,<br/>or left out"]
  C10 --> C7{"Open question, decision row<br/>or cause candidates?"}
  C11 --> C7
  C7 -->|"yes"| C8["Judgement: questions needed"]
  C7 -->|"no"| C9["Judgement: simple"]
```

Below the findings: the decisions settled by the intent or the current behaviour, the open questions that neither settles, the tests with their baseline, and the approach in three lines.

## Commands

| Command | What it does |
| --- | --- |
| `/qubit-ticket-start <KEY or link>` | Starts work on the ticket; the key may stand anywhere in the link. |
