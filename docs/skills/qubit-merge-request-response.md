# qubit-merge-request-response

Works through a review of one's own merge request or pull request: checks every reviewer claim, puts each open point to the user as a decision, fixes and commits locally, and pushes and answers every thread only after the user's go on the list, round after round.

Skill file: [SKILL.md](../../qubit-merge-request-response/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Review came back<br/>or reviewer answered"] --> A2["Find MR, worktree, round"]
  A2 -.->|"several MRs or no checkout"| A3["Ask the user"]
  A2 --> A4{"Remote has commits<br/>the local branch lacks?"}
  A4 -->|"yes"| A5["Stop and report"]
  A4 -->|"no"| A6["Collect the open threads"]
  A6 --> A7["Check each claim<br/>and design the fix"]
  A7 --> A8["Write run file, report:<br/>Clear, Open, Notes"]
  A8 --> A9["Discuss until every<br/>open item is decided"]
  A9 --> A10["Fix the decided items<br/>test, lint, commit locally"]
  A10 --> A14["List: commits to push,<br/>every reply word for word"]
  A14 --> A15{"User's go?"}
  A15 -->|"changes"| A14
  A15 -->|"go"| A11["Push"]
  A11 --> A12["Post the replies as one<br/>comment review, resolve<br/>the answered threads"]
  A12 --> A13["Status: pipeline, approvals;<br/>without an approval, ticket and<br/>review back to the reviewer"]
  A13 -->|"reviewer answers again"| A1
```

Each round is a JSON run file in the worktree, so a later round or a compacted session picks up from it. Every thread that got a reply is resolved, as in Google's review tool; a reviewer who disagrees reopens it.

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
  B10 -->|"yes"| B11["Clear"]
  B10 -->|"no"| B12["Open: a decision block<br/>problem, reason, question, options"]
  B8 --> B12
```

Stage 2 starts as soon as the design agent is back, without waiting for the claim agent. When the claim agent differs from the skill's own reading, a second claim agent decides by majority, and a run outweighs any reading alone; the item is open only when the readings stay split. The local stack, an e2e suite or anything that writes to a database never runs on its own: an item that needs one and that the reading does not settle is open with a `Deeper check` line, and runs when the user orders it ("6 deep"). A third way is written out as its own option and checked like the others. Steps outside the repository are always open; a question only when its answer needs what only the user knows. Each open item says in a `Why open` line what only the user knows or may decide and why the checks could not settle it; an item with nothing to name there is clear or contested.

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

Every reply, short or long, is on the list the user approves before anything is pushed or posted. Push first, so every hash resolves.

## Commands

| Command | What it does |
| --- | --- |
| `/qubit-merge-request-response [number or URL]` | Works on that merge request or pull request; without it, on the open one of the current branch. |
