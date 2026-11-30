# qubit-ticket

Cuts a request into vertical, ready tickets that state the problem and the outcome, not the implementation, and creates them after approval.

Skill file: [SKILL.md](../../qubit-ticket/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Request, investigation or found bug"] --> A2["Gather: session, profile,<br/>tracker document"]
  A2 --> A3{"Tracker and project clear?"}
  A3 -->|"no"| A4["Ask the user"]
  A3 -->|"yes"| A5{"Verify quickly:<br/>does the bug reproduce?"}
  A4 --> A5
  A5 -->|"bug does not reproduce"| A6["Stop: report, no ticket"]
  A5 -->|"reproduces, or no bug"| A7["Search the tracker: duplicates,<br/>home, neighbours"]
  A7 --> A8["Cut by the readiness rows"]
  A8 --> A9["Checker subagent<br/>looks for wrong cuts"]
  A9 --> A10{"Several tickets or<br/>open product question?"}
  A10 -->|"yes"| A11["Ask: approve the cut,<br/>answer product questions"]
  A10 -->|"no"| A12["Draft each ticket<br/>run the checklist"]
  A11 --> A12
  A12 --> A13["Ask once: drafts, parent,<br/>story points, assignee"]
  A13 -->|"approved"| A14["Create in the tracker, then links<br/>or Markdown to paste"]
```

Nothing changes in the tracker before the last approval. With five or more tickets, one subagent per ticket drafts in parallel.

## The cut

```mermaid
flowchart TD
  B1{"Level of the request"}
  B1 -->|"initiative"| B2["Epics, one capability each"]
  B1 -->|"epic, feature, findings"| B3["Stories, bugs, chores"]
  B1 -->|"one ticket"| B4["Itself, or more"]
  B3 --> B5{"Vertical, small, estimable,<br/>not a bucket?"}
  B4 --> B5
  B5 -->|"no"| B6["Split by a pattern<br/>such as paths, data, roles"]
  B6 --> B7["First slice: thinnest path<br/>usable end to end"]
  B7 --> B5
  B5 -->|"yes"| B8["Checker looks<br/>for wrong cuts"]
  B2 --> B8
```

Readiness rows: vertical, independent, negotiable, valuable, estimable, small, testable. A split by layer, component or work step is no pattern.

## Revising an existing ticket

```mermaid
flowchart LR
  C1["User asks for a change"] --> C2["Read ticket,<br/>comments, links"]
  C2 --> C3["Verify its claims"]
  C3 --> C4["Check against format<br/>and readiness rows"]
  C4 --> C5["Draft the rewrite"]
  C5 --> C6{"Ask: approve<br/>or give changes"}
  C6 -->|"changes"| C5
  C6 -->|"approved"| C7["Update the description<br/>other fields unchanged"]
```

A new type, parent, story points or a cut into several tickets comes as a finding, never as part of the rewrite.
