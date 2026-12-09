# Profile <company>: merge request response

Applies on top of the workflow of `qubit-merge-request-response` at <company>. Commits and
push are per repository, in its `repo.md`.

## Platform and calls

- Host and CLI: <e.g. `GITLAB_HOST=git.example.com glab`, or `gh`>.
- Project path: from the repository's remote (`<group>/<project>`, URL-encoded).
- Read the threads: <the API call, e.g. the merge request's discussions endpoint>.
- Draft a reply inside a thread: <the API call, e.g. a draft note or a pending review>.
- Publish the drafts as one review that only comments: <the API call>.
- Resolve a thread: <the API call>.
- Edit a reply: <the API call>.
- <Any workaround the environment needs, e.g. a script file instead of `$(cat file)`.>

## Replies

<The reply language, when it is not English.>

## Ticket

- <Where the ticket key comes from, e.g. the branch name.>
- <How to find the reviewer's account in the tracker and assign the ticket to it.>
- <Whether a push keeps approvals, or the call that reads the setting.>
