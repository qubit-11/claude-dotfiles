# Description format

The description serves two readers. The reviewer reads it now, to decide whether the
change should exist and where to look. A developer reads it later, through the merge
request link of the merge commit, to learn why the code is the way it is. Each section
below states which of them it serves; text that serves neither stays out.

The ticket holds the requirement: what is wanted and why it matters. The description
holds the change: how this MR meets the ticket and why this way. Link the ticket; never
copy its acceptance criteria or its background.

The description is the state handed over, never the way there: no self-review section,
no review rounds, no work in progress, no author's notes. A review result that describes
the state goes where that state belongs: a decision into Decisions.

The description is written in English. The title follows the repository's commit style.
A profile may add sections, constrain the title or change the form of a slot. The sections
stand in this order, each under its own `##` heading.

## Core first

Every paragraph, bullet and list item opens with its core: one sentence that tells a
reader who stops there what it says and why it matters, the effect before the mechanism.
The mechanism, the reasons, the identifiers and the examples follow it. The core of an
accepted weakness is its consequence for the user ("a link with an invisible character
at its end opens a wrong page on the right domain"), never its cause alone.

## Size

Two shapes, chosen by an observable condition:

- **Large**: the diff touches more than one package or top-level directory, or adds a
  module, service, component, route, schema or other mechanism. All sections apply.
- **Small**: everything else. No Design section.

Word budget: Context with Problem at most 100 words, Design at most 300. Count without
headings, the ticket line, links, diagrams, tables, code blocks, list markers and the bold
lead-ins; inline code counts as words. Change has at most seven bullets; the other
sections have their own limits below. A draft over budget is cut in this order: sentences
that repeat the ticket, option names and values the reviewer need not judge, then Design
items down to their core. The overview and the place of each part stay.

## Title

For the git log reader. One line, in the repository's commit style, that says what the
change does without the description.

## Context

For every reader: where in the system the change lives. Exactly these slots:

```md
**Ticket:** [<KEY>](<url>) "<the ticket's title, verbatim>"

<The module, screen or flow the change sits in, and who uses it.> <How it works there today.>
```

The second paragraph is one or two sentences of technical location, not the ticket's
business background.

## Problem

For the reviewer: whether the change should exist. One or two sentences on what is wrong
or missing in the state that Context describes. How it works today is the Context; the
state after the merge is the Change. No file names.

## Change

For every reader: what behaves differently after the merge, for whom, and what stays the
same, as a user, a caller or an operator sees it. How it is built is the Design. One or
two sentences; when more than two behaviours change, one bullet per behaviour. A behaviour
the ticket does not ask for, such as a defect fixed on the way, says in its bullet why it
is in this MR.

## Design (large only)

For the reviewer: whether the design holds. For the later developer: whether a part may
be changed. An overview first, then three parts as bold lead-ins:

- **Overview**, without a lead-in. One or two sentences: how the parts work together, and
  where they live (the files or modules, each once). With three or more parts, one fenced
  `text` diagram of the whole flow follows, from the input to what the user sees. When an
  ADR describes the design, link it here.
- **Parts.** A numbered list in the order the data or the control flows, at most seven
  items. Each item opens with the part's role in the flow, in words of behaviour; how it
  does it follows, with its identifier once in backticks. Option names and configuration
  values appear only where the reviewer must judge them. A new dependency is named in the
  part that uses it, with why and, for code shipped to a browser, its size. A diagram
  that shows one part only (a routing table, a state change) is indented to its item.
- **Decisions.** One bullet each: the answer to an open question of the ticket ("Offen"),
  an alternative that was rejected and why, or a known weakness the design accepts. It
  opens with what was decided and what that causes; the reason follows. Leave the part
  out when there is none.
- **Out of scope.** What the MR deliberately leaves to other work, each item with its
  ticket. Leave the part out when there is none.

## Screenshots (UI changes only)

For the reviewer: the change at a glance. Present when the diff changes what a user sees
(a template, a style, a UI text). A table with one row per screen or state:

```md
| Screen or state | Before | After |
| --------------- | ------ | ----- |
| <e.g. menu open, desktop> | <image or –> | <image> |
```

A row needs its After image; the Before image is optional (`–` without one). The images
come from screenshots the user took while working (step 6); until then the cells hold
`<image>`. When there is no After image, the section is left out.

## How to set up and validate

For the reviewer who wants to try the change: a recipe. Numbered steps, from the setup
(instance, flag, URL) to what the reviewer should see, at most six.

```md
1. <setup step>
2. <action> → <what you should see>
```

No line after the steps reports tests: neither what the author checked by hand (only
the author knows) nor what nobody checked (the reviewer cannot act on it before the
merge).

Leave the section out when the change has no behaviour to try (documentation, build
configuration, a refactor that changes no behaviour).

## Notes for the reviewer

For the reviewer: where the author needs their opinion. One to three bullets, each
naming a place (a Design part number, or a file when there is no Design) and the
question: a decision to challenge, a trade-off to weigh, a name or a boundary to judge.
Never a fact: what the author verified needs no note, and what the author has not
verified is not ready for review (SKILL.md, step 3). Leave the section out when no
opinion is needed; that is the usual case. It is a common optional section, not part of
GitLab's default template.

## Effects on others

For testers, operations and other teams. Bullets on behaviour that changes outside the
feature's own users: other callers of a changed shared function, other environments,
other teams' workflows. Leave the section out when there is none.

## Checklist (run it on the draft)

- Context with Problem, and Design, are each within budget: write the draft to a file and
  count each part (`wc -w`, after removing headings, the ticket line, links, diagrams,
  tables and code blocks); never estimate.
- Context starts with the ticket line, with the ticket's title copied from the ticket.
- Context says how it works today, Problem only what is wrong with that, Change only the
  behaviour after; no sentence of one restates another.
- Design is present exactly for a large MR. It opens with an overview that says how the
  parts work together and where they live, with a diagram of the whole flow when there
  are three or more parts; its Parts follow the flow and each opens with its role.
- Every paragraph, bullet and item opens with its core; an accepted weakness opens with
  its consequence for the user.
- Option names and configuration values stand only where the reviewer judges them; a
  new dependency is named with why, and its size when it ships to a browser.
- A behaviour the ticket does not ask for says why it is in this MR.
- Screenshots is in the draft exactly when the diff changes what a user sees, and in the
  MR only with an After image in every row.
- How to set up and validate has steps a reviewer can follow, each action with what they
  should see; no line reports what was or was not tested, by hand or by a suite.
- Notes for the reviewer is present only when the author needs the reviewer's opinion;
  every bullet names a place and a question of judgement, and none states or asks about
  a fact.
- No section or sentence tells how the change was reviewed or worked on; only the state.
- Problem and Change are in the MR's own words, about what this diff does: no sentence is
  copied or translated from the ticket, and no acceptance-criteria table is reproduced.
