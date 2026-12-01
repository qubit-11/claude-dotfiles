## Git worktree naming

Name a worktree directory `<TYPE>-<ticket>-<name>`:

| part | meaning | example |
| ---- | ------- | ------- |
| `<TYPE>` | why the worktree exists, UPPERCASE (see below) | `DEV` |
| `<ticket>` | ticket id, lowercase; `noticket` when there is none | `proj-123` |
| `<name>` | short human-readable description | `login-retry` |

Full example: `REVIEW-proj-123-login-retry`

| `<TYPE>` | meaning | lifetime |
| -------- | ------- | -------- |
| `DEV` | own code, based on the main branch (feature or fix alike) | keep until merged |
| `REVIEW` | code under review, no own commits | keep until its merge request is merged or closed |
| `SPIKE` | exploration, not merged as is | remove once findings are recorded |
| `HOTFIX` | own code, based on the release branch | keep until merged and back-merged to the main branch |

A type says what to do with the worktree, not what the ticket is about: the
ticket already says feature or bug. `HOTFIX` means "based on the release
branch", not "fixes a bug"; a bug fix on the main branch is `DEV`.

Always include all three parts. The uppercase type leads, so the purpose of a
worktree jumps out when several exist side by side, and worktrees group by
purpose in a directory listing.

This applies to the worktree directory only. Branch names follow the
repository's own convention.

## Git worktree location

Put a worktree in `.claude/worktrees/` inside the main checkout of its
repository: the folder Claude Code uses for the worktrees it creates. Check
with `git check-ignore` that git ignores the folder. A repository that
documents another folder keeps its own rule. Never create a
`<repository>-worktrees/` folder beside the main checkout.
