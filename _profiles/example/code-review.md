# Profile <company>: code review

Applies on top of `qubit-code-review` at <company>. The worktree, e2e and full-stack steps
are per repository, in its `repo.md`.

## Re-review

- <Platform host and how the CLI reaches it, e.g. an env variable for every call.>
- Project path for API calls: from the repository's remote (`<group>/<project>`, URL-encoded).
- <Read every thread of an MR, with pagination.>
- <Resolve and reopen a thread. Replies are drafts (Drafts, below).>
- <Pipeline and merge state of an MR.>
- <Approve an MR with the checked head's sha, so the platform refuses it when the head moved (re-review only, on the user's answer).>

## Drafts

- <Add a draft to the user's pending review: a comment at a position, or a reply in a thread.>
- <List the user's drafts on an MR.>
- <Read the user's reviewer state on an MR: approved or not, and the review state.>

## Claim and hand-back

- <Add the user to an MR's reviewers, keeping the others.>
- <The tracker: how to assign a ticket, and how to find the user's and the MR author's
  accounts in it.>
- <The ticket statuses of a review: the one before it, the one while it runs, and the one a
  not approved review hands back to.>
