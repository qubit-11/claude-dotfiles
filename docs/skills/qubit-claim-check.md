# qubit-claim-check

Checks whether a report, a statement or a hypothesis holds, claim by claim and with evidence, without touching the user's checkout.

Skill file: [SKILL.md](../../qubit-claim-check/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Report, statement or hypothesis"] --> A2["Read the source in full"]
  A2 --> A3["Split into numbered claims<br/>name the core, mark its claims"]
  A3 --> A4{"Version clear from the profile?"}
  A4 -->|"no"| A5["Ask: which branch"]
  A4 -->|"yes"| A6["Fetch, read the remote ref from git"]
  A5 --> A6
  A6 --> A7["Check each claim<br/>strongest source first"]
  A7 --> A8["Note findings beyond the claims"]
  A8 --> A9["Report: claim table,<br/>core claim and check,<br/>open points if undecided"]
  A9 --> A10["Remove spike worktree<br/>if it holds no own files"]
  A10 --> A11["Stop: the user says what follows"]
```

The skill takes no next step and asks none. A spike worktree that kept files is named in the report.

## Where a run goes

```mermaid
flowchart TD
  B1["A claim needs a run"] --> B2{"e2e suite, server<br/>or database?"}
  B2 -->|"yes"| B3{"Ask: OK to run?"}
  B3 -->|"not yet"| B4["Claim stays undecided<br/>the run is named"]
  B3 -->|"OK"| B7
  B2 -->|"no"| B5{"What does it need?"}
  B5 -->|"nothing of the repository"| B6["Scratchpad<br/>HOME and caches pointed there"]
  B5 -->|"repository unchanged,<br/>clean checkout"| B8["The session checkout"]
  B5 -->|"another version, changes<br/>or an added file"| B7["Spike worktree, detached<br/>created without asking"]
```

The session checkout keeps its branch, changes and stash in every case.

## Verdict per claim

```mermaid
flowchart TD
  C1["One claim"] --> C2["Next strongest source<br/>a run first, the web last"]
  C2 --> C3{"Verdict stands?"}
  C3 -->|"no, sources left"| C2
  C3 -->|"no source left"| C8["Undecided:<br/>what would check it"]
  C3 -->|"yes"| C4{"Evidence shows"}
  C4 --> C5["Holds"]
  C4 --> C6["Does not hold:<br/>what is true instead"]
  C4 --> C7["Partly: which part holds"]
```

A claim about every case ("always", "never") holds only after every path to it is followed to its end, into related repositories too; one counterexample makes it not hold. The claim table names its verdicts in words; the closing check alone carries a sign (✅ ❌ ⚠️ ⏳) and follows from the claims that carry the core. When it is undecided (⏳), the open points (❓) that block it come last, each with an explanation, a `Why open` line (what only the user has or may decide, and why the check could not settle it without that) and a recommendation; with a verdict there are none.

Evidence is only what was read or run in this session. A probable cause goes under Not verified, and into the check only as probable.
