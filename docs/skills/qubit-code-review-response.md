# qubit-code-review-response

Works through a review of one's own merge request or pull request: checks every reviewer claim, fixes what the user picks and answers every thread, round after round.

Skill file: [SKILL.md](../../qubit-code-review-response/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Review came back<br/>or reviewer answered"] --> A2["Find MR, worktree, round"]
  A2 -.->|"several MRs or no checkout"| A3["Ask the user"]
  A2 --> A4{"Remote has commits<br/>the local branch lacks?"}
  A4 -->|"yes"| A5["Stop and report"]
  A4 -->|"no"| A6["Collect the open threads"]
  A6 --> A7["Check each claim<br/>and design the fix"]
  A7 --> A8["Write run file, report:<br/>Clean, Needs a look, Notes"]
  A8 --> A9["Ask: which items to do"]
  A9 --> A10["Fix the picked items<br/>test, lint, commit"]
  A10 --> A11["Push"]
  A11 --> A12["Answer each thread"]
  A12 --> A13["Status: pipeline, approvals,<br/>open threads"]
  A13 -->|"reviewer answers again"| A1
```

Each round is a JSON run file in the worktree, so a later round or a compacted session picks up from it. Threads stay open; the reviewer resolves them.

## Checking one thread

```mermaid
flowchart TD
  B1{"Simple thread?<br/>name, wording, formatting"}
  B1 -->|"yes"| B2["Check claim and fix directly"]
  B1 -->|"no"| B3["Problem statement<br/>with every remedy cut out"]
  B3 --> B4["Claim agent:<br/>true at the MR head?"]
  B3 --> B5["Design agent:<br/>smallest fix as a diff"]
  B5 --> B6["Candidates: our diff<br/>and the reviewer diff"]
  B6 --> B7["One fix-check agent<br/>per candidate"]
  B7 --> B9["Pick by rank<br/>solves, breaks nothing, smallest"]
  B4 -->|"holds"| B9
  B4 -->|"does not hold"| B8["Fix checks dropped"]
  B9 --> B10{"Claim holds, no findings,<br/>one candidate?"}
  B2 --> B10
  B10 -->|"yes"| B11["Clean"]
  B10 -->|"no"| B12["Needs a look"]
  B8 --> B12
```

Stage 2 starts as soon as the design agent is back, without waiting for the claim agent. Questions and steps outside the repository always go to Needs a look.

## Reply per thread

```mermaid
flowchart LR
  C1{"Outcome of the thread"}
  C1 -->|"reviewer fix taken"| C2["Addressed in hash."]
  C1 -->|"problem holds, fixed"| C3["Fixed in hash."]
  C1 -->|"approach not clear from the commit"| C4["Addressed or Fixed<br/>plus the approach"]
  C1 -->|"question answered"| C5["Two sentences:<br/>answer, where it stands"]
  C1 -->|"step outside the repo done"| C6["Done: the step."]
  C1 -->|"suggestion not taken as written,<br/>or settled in part"| C7["Two sentences:<br/>what instead, and why"]
  C1 -->|"not done"| C9["Two sentences:<br/>what stays, the reason"]
  C1 -->|"a note"| C8["No reply"]
```

Push first, so every hash resolves. Addressed and Fixed replies go out at once; two-sentence replies only after the user's OK.

## Commands

| Command | What it does |
| --- | --- |
| `/qubit-code-review-response [number or URL]` | Works on that merge request or pull request; without it, on the open one of the current branch. |
