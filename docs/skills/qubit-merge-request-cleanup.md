# qubit-merge-request-cleanup

Removes what merged or closed merge requests leave behind: worktrees, local branches, review run folders and the review reports published from them.

Skill file: [SKILL.md](../../qubit-merge-request-cleanup/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Cleanup requested"] --> A2["Fetch with prune"]
  A2 --> A3["Collect worktrees, local branches,<br/>run folders"]
  A3 --> A4["Read each item's merge requests<br/>from the host"]
  A4 --> A5{"Every merge request<br/>merged or closed?"}
  A5 -->|"no, or none"| A6["Keep, with the reason"]
  A5 -->|"yes"| A7{"Changes, own unpushed commits,<br/>a stash, not merged back?"}
  A7 -->|"yes"| A6
  A7 -->|"no"| A8["Candidate, or ask row"]
  A8 --> A9["List ignored own files<br/>the removal would drop"]
  A9 --> A10{"Ask: remove which rows?"}
  A10 -->|"none"| A11["Stop"]
  A10 -->|"rows"| A12["Delete reports, then worktree,<br/>then branch, then run folders"]
  A12 --> A13["Report removed and kept items"]
```

The merge request's state on the host decides, never the folder name or git ancestry. Local branches count only when their remote branch is gone, so long-lived branches never show up. Two cases go to a second table and are removed only when the user names them: a worktree whose branch still exists on the remote, and, as a warning, own commits that no merge request head contains by patch or by message: work that never reached a merge request, such as a fix committed and not pushed before the merge. A rebase changes a commit's patch but keeps its message, so rebased commits count as contained.

## Removal order

```mermaid
flowchart LR
  B1["Reports<br/>(links live in the run folder)"] --> B2["Worktree<br/>(with its run folders)"]
  B2 --> B3["Local branch"]
  B3 --> B4["Run folders outside<br/>a worktree"]
  B4 --> B5["Exclude lines"]
```

A report that is not deleted keeps its run folder and worktree, since its link is stored nowhere else. A worktree git refuses to remove keeps its branch.
