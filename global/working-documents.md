## Working documents

Specs, design documents, implementation plans and handover notes are working
documents: never commit them, in any repository, whoever writes them, even
when a skill says to commit its spec or plan. One of them can name a working
environment that must not reach a shared repository.

Put them in `docs/local/` inside the repository:

| folder | holds |
| ------ | ----- |
| `docs/local/specs/` | specs and design documents |
| `docs/local/plans/` | implementation plans and handover notes |

Name a file `YYYY-MM-DD-<name>.md`, unless the skill that writes it gives it a
name of its own. This folder replaces the default folder of any skill, such as
`docs/superpowers/` of `superpowers:brainstorming` and
`superpowers:writing-plans`: the folder names what happens to a document (it
stays local), not the tool that wrote it.

Check with `git check-ignore` that git ignores the folder; when it does not,
propose adding `docs/local/` to the repository's `.gitignore`. A repository
that documents another ignored folder for these documents keeps its own rule.

Work in a worktree keeps its documents in that worktree's `docs/local/`: they
belong to that work and go when the worktree goes.
