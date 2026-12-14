# qubit-merge-request-cleanup

Removes what merged or closed merge requests leave behind: worktrees, local branches, review run folders, the review reports published from them, and review reports whose run folder is gone.

Skill file: [SKILL.md](../../qubit-merge-request-cleanup/SKILL.md)

## Flow

```mermaid
flowchart TD
  A1["Cleanup requested"] --> A2["Fetch with prune"]
  A2 --> A3["Collect worktrees, local branches,<br/>run folders, published pages"]
  A3 --> A4["Read each item's merge requests<br/>from the host"]
  A4 --> A5{"Every merge request<br/>merged or closed?"}
  A5 -->|"no, or none"| A6["Keep, with the reason"]
  A5 -->|"yes"| A7{"Changes, a stash,<br/>not merged back?"}
  A7 -->|"yes"| A6
  A7 -->|"no"| A8["Candidate"]
  A8 --> A9{"Remote branch still there,<br/>commits missing from the merge request,<br/>or ignored own files the removal drops?"}
  A9 -->|"yes"| A10{"Ask: remove which of these?"}
  A9 -->|"no"| A12["Remove: reports, then worktree,<br/>then branch, then run folders"]
  A10 -->|"named"| A12
  A10 -->|"not named"| A13
  A6 --> A13["One report: removed,<br/>and what could be orphaned"]
  A12 --> A13
```

The merge request's state on the host decides, never the folder name or git ancestry. Local branches count only when their remote branch is gone, so long-lived branches never show up. Clean items go without a question: invoking the skill is the OK. Three cases are asked about, and only those rows are shown: a worktree whose branch still exists on the remote, a worktree whose removal would drop ignored own files (such as a plan), and, as a warning, own commits that no merge request head contains by patch or by message: work that never reached a merge request, such as a fix committed and not pushed before the merge. A rebase changes a commit's patch but keeps its message, so rebased commits count as contained.

A report's link lives only in its run folder. When the folder goes some other way, the report stays online with nothing pointing to it. The sweep finds such a report by the merge request number in its title (`MR <n>`, `PR <n>`): the published pages that no run folder names, whose merge request in this repository is merged or closed and carries the title's ticket key, become ask rows. A title is weaker proof than a stored link, so a swept report goes only when the user names it. The sweep sees the pages of the account the session runs in; reports of another account need a run there.

The run ends with one report: what was removed, and what could be orphaned because nothing anchors it (no merge request, unpushed commits, changes, a stash, not merged back). Items kept only for an open merge request are not mentioned; such an item appears only for own commits missing from its merge request.

## Removal order

```mermaid
flowchart LR
  B1["Reports<br/>(links live in the run folder)"] --> B2["Worktree<br/>(with its run folders)"]
  B2 --> B3["Local branch"]
  B3 --> B4["Run folders outside<br/>a worktree"]
  B4 --> B5["Exclude lines"]
```

A report that is not deleted keeps its run folder and worktree: once the folder is gone, only the sweep can find the report again. A worktree git refuses to remove keeps its branch.
