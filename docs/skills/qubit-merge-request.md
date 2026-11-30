# qubit-merge-request

Writes a layered merge request or pull request description and opens or updates it on GitLab or GitHub, with the branch rebased onto its target.

Skill file: [SKILL.md](../../qubit-merge-request/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Open an MR or rewrite<br/>its description"] --> A2["Read the profile"]
  A2 --> A3{"Target branch certain?"}
  A3 -->|"no"| A4["Ask: which target"]
  A3 -->|"yes"| A5["Rebase onto the target if behind<br/>never a merge"]
  A4 --> A5
  A5 -->|"conflicts"| A6["Ask: OK per conflict<br/>rerun the touched tests"]
  A5 -->|"clean"| A7["Gather commits, diff,<br/>ticket, ADRs"]
  A6 --> A7
  A7 --> A8["Draft title and description<br/>run the checklist"]
  A8 --> A9["Ask: OK or changes,<br/>what was tested, screenshots"]
  A9 --> A10{"Target moved since?"}
  A10 -->|"yes"| A5
  A10 -->|"no, rebased branch on remote"| A11["Ask: push with force-with-lease"]
  A10 -->|"no, otherwise"| A12["Push, upload screenshots"]
  A11 --> A12
  A12 --> A13["Create or update the MR"]
  A13 --> A14["Last steps of the profile<br/>give the MR link"]
```

The description goes to a file and is passed as its text, never retyped into the command.

## Description layers

```mermaid
flowchart TD
  B1["Title: one line, commit style"] --> B2["Context: ticket line,<br/>where it lives today"]
  B2 --> B3["Problem: what is wrong or missing"]
  B3 --> B4["Change: what behaves differently"]
  B4 --> B5["Design, large only:<br/>parts, decisions, out of scope"]
  B5 --> B6["Screenshots, UI only:<br/>before and after"]
  B6 --> B7["How to set up and validate<br/>steps, what was tested"]
  B7 --> B8["Notes for the reviewer, optional"]
  B8 --> B9["Effects on others, optional"]
```

Readers stop early: after Change they know whether it should exist, after Design how it works. Large means more than one package or a new mechanism.
