# Publish

Skills build a page; where it goes is the publish target's. A skill that publishes
names an operation below and leaves the how to the target's adapter file.

## The target

`python3 ~/.claude/skills/_profiles/profile.py get publishTarget` names it
([_profiles/README.md](../_profiles/README.md)); `null` means `claude-artifact`. Its
adapter is `~/.claude/skills/_publish/<target>.md`. Read the adapter at the publish
step, never earlier: a run that never publishes does not carry it.

| Target | Adapter |
| --- | --- |
| `claude-artifact` | [claude-artifact.md](claude-artifact.md) |

## What a skill hands over

- **A single page:** one HTML file, built and checked.
- **A page folder:** `index.html` and its files (stylesheet, scripts, data), plus the
  list of files to send: every file at the first publish, then those that changed since
  the last one. The skill keeps that record (`manifest.json` in the folder) and marks the
  files the adapter reports as sent.
- An **icon** (one word) and the **title** inside the page.

## Operations

| Operation | Gives | Rule |
| --- | --- | --- |
| `publish` | the page's URL | first publish only; the skill stores the URL at once, so a later step, also after a stop or a compaction, republishes there |
| `republish` | the same URL | to the stored URL, never as a second page |
| `delete` | gone, or a refusal | one URL at a time; a refusal keeps what points to the page |
| `pin` | pinned, or skipped | optional; by the skill's own session, never a worker, right after the first `publish` only, so a republish does not pin again what the user unpinned |
| `unpin` | unpinned, or skipped | optional; after a `delete` that went through |
| `list` | the user's own pages: URL, title, and what `delete` needs | optional; a skill that sweeps for pages left behind; a target without it skips the sweep |

A target without `pin` skips it. A failed `pin`, `unpin` or `list`, a failed lookup it needs included, stops nothing: the run goes on
and its closing line in chat names it.

## Adding a target

A new `<target>.md` beside the others, with a section per operation and what it needs
(tools, permissions, limits), a row in the table above, and the profile key set to its
name. Nothing in the skills changes.
