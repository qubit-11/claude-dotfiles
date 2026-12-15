---
name: qubit-merge-request-response
description: "Works through a code review that came back on one's own merge request or pull request, the way an author answers reviewers: checks every reviewer claim against the code, reports which points are clear and puts each open one to the user as a decision, fixes what the user decides and commits locally, then lists every push and reply, and after the user's go pushes, posts the replies on GitLab or GitHub as one comment review, resolves the answered threads and, without an approval, hands the ticket and the review back to the reviewer, over as many review rounds as it takes. Use when a review came back or the reviewer answered again, when the user asks to check, evaluate or address review comments, or to answer the reviewer. Not for reviewing someone else's change, or re-reviewing it after its author answered; that is `qubit-code-review` (`re-review`)."
argument-hint: "[merge request or pull request number or URL]"
---

# Merge request response

## Overview

The response to a code review is the author's answer, as the "response to reviewers"
is in peer review: every point is checked, what holds is revised, and every point gets
a decision. A reviewer's comment is a set of claims to check, not an instruction; a
reviewer can be wrong.

A response fix is the smallest change that settles the comment. It refactors nothing
and cleans up nothing outside the comment; whatever else turns up is reported, and a
follow-up change takes it.

The user decides what gets done, and nothing reaches the server without the user's
go. The skill checks and reports, then stops; it fixes only what the user decided and
commits locally. Then it lists every commit it would push, every reply it would
post, word for word, and whether the ticket and the review go back to the reviewer,
and waits for an explicit go on that list; the user decides once. A go on a fix is not a
go to push or to answer. After the go, the replies go to the platform as one review
that only comments: it neither approves nor requests changes. Every round is kept in a run file (see Run file), so a later
round, or the same round after a context compaction, picks up from it.

## Workflow

1. **Find the subject.**
   - Profile: in the repository, run
     `python3 ~/.claude/skills/_profiles/profile.py doc merge-request-response`
     ([_profiles/README.md](../_profiles/README.md)). Read every path it prints, in
     order; a later section replaces an earlier one of the same name. From `repo.md`,
     use the sections `Commits` and `Review threads`. Follow them on top of this
     workflow. When it prints `none`, use the repository's own conventions and its CLI
     (`glab` for GitLab, `gh` for GitHub).
   - Merge request: the number or URL handed over, else the open merge request of the
     current branch. With several open, ask which one.
   - Worktree: the checkout that has the merge request's source branch
     (`git worktree list`). Work there. When no checkout has it, ask before creating one.
   - Sync: fetch, then compare the local branch with the merge request's head. Local
     commits not yet pushed are fine; say so. When the remote has commits the local
     branch lacks (e.g. a suggestion applied in the web interface), stop and report.
   - Round: read the run files of this merge request (see Run file). The newest one
     that is not finished is this round, picked up where it stopped; otherwise this is
     the next round.
2. **Collect the threads.** Every unresolved review thread and every general comment of
   a reviewer; system notes (pushes, "changed this line", approvals) do not count. A
   thread whose last non-system note is the author's is answered and is skipped.
   - **Later rounds**: a thread counts when the reviewer wrote after the last answer
     (a pushback, a question, a new point), resolved or reopened alike, and so does
     every new thread. For such a
     thread, the earlier rounds' entries in the run files (claim verdict, plan, reply)
     are the context; the newest reviewer note is the comment to check.
3. **Check the claim, design the fix, check the fix.** A reviewer's suggested fix is a
   second opinion to compare with, not the fix to take.
   - **Simple threads** (a name, a comment's wording, line length, formatting): the
     claim and the fix are checked directly; none of the agents below. When the
     reviewer offers several fixes, the ranks below pick one.
   - **Every other thread** (behaviour, library semantics, a fix that changes code)
     goes through two stages, all threads at once. No agent gets another agent's
     result or an opinion of the skill.
     - **The problem statement.** Both stage-1 agents get the comment with every
       remedy cut out: the reviewer's observations stay, every sentence or code block
       that says what to do instead goes. When the claim is itself the remedy ("this
       does not need X"), the problem is the observation plus "the reviewer questions
       <the code at file:line>". In a later round, the thread's earlier notes come
       with it, their remedies cut out the same way; the claim agent also gets the
       author's earlier reply whole, since a pushback answers its reasons.
     - **Stage 1, in parallel.** The *claim agent* gets the problem statement and the
       code and decides whether the claim is true at the merge request's head, with the
       evidence either way (never "confirm"): the primary source (code, installed
       library, configuration, tests), every number and line reference recomputed, a
       behaviour claim run, a claimed defect reproduced (when a run is not possible, a
       reading of the source counts only if it leaves no doubt). It starts no e2e
       suite, no server and nothing that writes to a database; when only such a run
       would settle the claim, it names that run. The *design agent*
       gets the same problem statement, the files and lines it names, and the code, and
       returns its fix as a diff: the smallest change that settles the comment, with no
       refactoring and no cleanup outside the comment's scope; what else it notices it
       lists apart. It gets nothing more: no pointer to a solution, an analogous test
       or a library behaviour the remedy relies on.
     - **Candidates.** The design agent's diff, and the reviewer's suggestion turned
       into a diff when there is one. When the two are the same diff, they are one
       candidate.
     - **Stage 2** starts as soon as the design agent is back; it does not wait for
       the claim agent. One *fix-check agent* per candidate gets the problem, that one
       candidate and the code (never the other candidate), takes the claim as true,
       and looks for what the fix breaks or makes worse: the other users of the
       changed code, the affected tests and their strength, the repository's lint
       rules, the edge values (`undefined`, `null`, empty, the largest and smallest
       input). Only what the fix causes counts; a gap in the existing code that stays
       the same with any fix (e.g. no test covers the component) goes under `apart`.
       It answers in this shape:

       ```
       solves the problem: yes / in part / no (why)
       breaks or weakens: <list, or "nothing found">
       apart: <gaps in the existing code, or "none">
       ```

     - **Second claim agent.** When the claim agent's verdict differs from the
       skill's own reading of the code, one more claim agent runs on the same problem
       statement and code, with no earlier verdict. A verdict two of the three readings
       share stands, except over a verdict that rests on a run: a run outweighs any
       reading of the code alone. When all three differ, or a run stands against
       another run, the item is open and its block names them.
     - **A run that needs the user's OK** (an e2e suite, a server, anything that writes
       to a database) runs only after it, on its own ports and data, never against a
       shared system it would write to. Until then the claim stands on the reading,
       when that leaves no doubt; otherwise the item is open, with the run as its
       `Deeper check`.
     - When the claim does not hold, the stage-2 results are dropped.
   - **Pick by rank.** The skill compares the candidates rank by rank; the first rank
     where they differ decides. Ranks 3 to 5 are counted from the diffs.

     | Rank | Criterion | Measure |
     | --- | --- | --- |
     | 1 | settles the comment | "solves" yes over in part over no |
     | 2 | breaks or weakens nothing | fewer findings in "breaks or weakens" |
     | 3 | stays in scope | fewer changed files outside the comment's scope: the file the comment sits on and the files it names, each with its companion files (same base name: template, styles, test) and its mirrors (below) |
     | 4 | small | fewer changed lines (added plus removed) |
     | 5 | smaller still | fewer changed characters |

     When the winner still has findings with a plain fix (a lint rule, a name, the
     same fix as another thread), those fixes are added to it; when its findings have
     no plain fix, the item says so and names a third way if there is one. The skill
     never overrules an agent's finding: when it disagrees with one, the item is open
     and the block says so. A third way is a candidate like the others: it is written
     out as its own option and gets its own fix-check agent before the report.
   - **Mirrors.** A mirror is code the merge request keeps in step with the commented
     code in another place: the same logic in a second service, a typed copy beside a
     plain one. When the pattern the comment is about stands in a mirror too, the
     mirror is in the comment's scope: the same fix is added to the winner for it, and
     the item's `Fix:` line names it. Only code the merge request adds or changes
     counts; the same pattern in code that was there before stays under `Also:`.
   - Every item that is not a note falls in one of three groups, by what the user has
     to do with it. An item that fits open and contested is open.
   - **Clear** means the skill can decide the item and agrees with the reviewer in
     substance: the claim holds (in whole or in the part that matters), and the ranks
     pick a winner that settles the comment and whose findings, if any, have a plain
     fix or cost only the code itself (an extra query, a longer spec, a matter of
     taste). Two candidates, or a winner other than the reviewer's suggestion that is
     only smaller or worded better, do not take an item out of clear; the report says
     so in an `Instead of:` line.
   - **Contested** (❗) means the skill can decide the item but holds the reviewer
     wrong in substance: the claim does not hold, or the reviewer's fix breaks or
     weakens something, so the skill recommends another fix or keeping the code. The
     latter also when no candidate settles the comment without a cost and keeping the
     code leaves nothing wrong (an improvement or a nit). Two opinions stand against
     each other, so the user looks at it; the recommendation stands unless the user
     objects.
   - **Open** (❓) means only the user can decide it, or the checks could not: a
     question whose answer needs what only the user knows; a step outside the repository; a check that could not be finished or
     waits for a run that needs the user's OK; readings of a claim that stay
     split after the second claim agent, or a finding the skill disagrees with; a defect that holds and that no candidate settles; or the choice between
     the candidates, or between a fix and keeping the code, depends on what only the
     user knows or changes something beyond the code: the product, the goal of the
     ticket or the intent of the merge request, behaviour that users, stored data or
     other teams see, the scope or schedule of the change, or an architecture
     direction. The user answers only the open items; every other item costs reading
     time and buries them.
   - Kind per thread, from the check, in the kinds `qubit-code-review` uses: a
     **problem** (something in the change is wrong or missing: wrong behaviour, a
     failing test or build, a missing test or case), a **question** (the reviewer
     asks what only the author can answer), an **improvement** (the code works;
     another way would be better), a **nit** (wording only) or a **note** (asks for
     nothing: a confirmation, information). The kind sets the reply (step 7). A
     prefix or label in a comment (`Nit:`, `Optional:`, `(non-blocking)`) is read as
     written, like any other word of it, never as the result: a claimed problem that
     does not hold is answered as one that does not hold.
   - A **question** is open only when its answer needs what only the user knows or
     may decide (an intent that the ticket, the description and the code do not
     record); when they or the checks answer it, the item is clear and its reply
     gives that answer. An open question names the facts the check found (what the
     code and the description say). A thread that
     asks for a step outside the repository (an infrastructure update, a migration in
     production, a release order) is a **problem** that is never clear either: the
     step is the user's. The item names whether the description already declares it.
4. **Report, then stop.** Write the round's run file first. The report is ordered by
   group, not by the threads' order on the platform, and it ends with what the user
   decides: the terminal shows the end of a reply first, right above the prompt. It is
   a numbered list, never a table: the terminal may be a third of a screen wide. Items
   are numbered straight through all groups (1, 2, 3, …), so the user can answer "do
   1–4 and 6"; within a group, problems come first, then the rest in thread order.
   Each item's title links its thread. In a later round, the report says which round
   it is. The groups, in this order:
   - **Clear** (step 3's definition): three lines per item, no sources and no
     description of the checks; the user asks for them when needed. Optional lines:
     `Instead of:` when the fix is not the reviewer's suggestion (the suggestion and
     the rank that decided, in a few words; also when the claim holds only in part,
     which part does not), and `Also:` when a finding outside the comment's scope
     turned up.

     ```
     1. Test name promises more than it checks
        Fix: rename to the suggested name
        Reply: Addressed in <hash>.
     ```

   - **Notes (no reply)** (kind `note`, nothing asked here): one line per item; a fact
     worth passing to the reviewer is named in the line, for the user to decide.

   - **Contested** (❗, step 3): one block per item in the form of the open block
     below, marked ❗, with a **Reply:** part (the planned reply, word for word) in
     place of the **Question:**, so the user reads what we would answer.

   - **Open** (❓, step 3), last: one block per item, set apart so each reads as one
     decision. The title line is bold. Each part starts with a bold label and stands
     apart by a blank line; each option is a paragraph of its own, its check in
     italics. The core sentence names the problem in one line; the explanation adds
     the reason in one or two sentences; `Why open` names what only the user knows
     or may decide here and why the checks could not settle it; the question says
     what the user decides; every candidate is an option of its own, written out,
     with what its check found; the recommendation is what the skill would pick from
     what it knows. An item whose `Why open` names nothing of the kind is not open:
     it goes to clear or contested.

     ```
     ❓ **6. <core sentence: what the problem is>** ([thread](<url>))

     **Explanation:** <one or two sentences: why, with the file and line>

     **Why open:** <what only the user knows or may decide here, and why the checks could not settle it>

     **Question:** <what the user decides>

     **A (ours): <the fix>.** <what it does>
     *Check:* <what it found>

     **B (reviewer): <the fix>.** <what it does>
     *Check:* <what it found>

     **Recommendation:** <option> (rank <n>: <what differed>)

     **Deeper check:** <optional: the run that would settle it, e.g. the local stack, an e2e suite, a related repository>

     **Also:** <optional: a finding outside the comment's scope>
     ```

     With one candidate, the options are that fix and keeping the code as it is.
     `Deeper check` appears only on an item that is open because a check could not be
     finished or waits for the user's OK; an item open for the user's decision alone has
     none. The user orders it by number ("6 deep"); the skill runs it and reports the
     item again, in its new group.

   End with the recommended set ("recommended: 1–5, 6 with C; 4 kept unless you
   object") and ask the user to answer the open items. Wait for the answer. An open
   item stays open until the user has decided it; discuss it as long as that takes.
   Then record the decisions in the run file.
5. **Fix and commit locally.**
   - Only the decided items, with the option the user chose.
   - Prove a fix where a test can: the test fails without the fix (revert it for one
     run, then restore) and passes with it.
   - Run the affected tests and the repository's lint gate.
   - Read the whole diff of the round's changes once, as a reviewer would, not only
     the lines each fix meant to change: every comment or doc block touched still
     reads and wraps as one paragraph, imports point where the other files of the
     folder point, new names fit the code around them, and every fix covers its
     mirrors. Fix what this reading finds before the list of step 6.
   - Commit by kind (tests, production code, documentation), following the repository's
     commit conventions. Nothing is pushed in this step. Record each item's commit in
     the run file.
6. **List, then wait for the go.** One list of everything that would reach the server,
   then stop:
   - **Push:** every commit to push, with its hash and title, and whether the push
     needs `--force-with-lease`.
   - **Replies:** one entry per thread: the thread's link and the reply's exact text
     (step 7's table), the short `Addressed in <hash>.` replies included. A note gets
     no entry.
   - **Hand-back:** the ticket and the review lie with whoever acts next. With an
     approval of the reviewer that stands now and that the push keeps, the next step
     is the merge, the author's: the entry reads "none: the approval stands". Without
     one, the entry is "<KEY> to <reviewer>, review re-requested"; the ticket keeps
     its status, and only a ticket assigned to the user is touched (without such a
     ticket, the entry names the review request alone). Whether a push keeps
     approvals, the profile says, else the platform's setting (the profile names the
     call); when neither tells, the entry applies "only if the push resets the
     approval", and step 8 checks it.
   - **Not done:** anything decided but not done, with the reason.

   Wait for the user's explicit go on this list. A change to a reply's text, or a new
   commit, makes a new list. The user may answer an entry with no ("go without the
   hand-back").
7. **Push and post the replies, after the go.**
   - Push first; the replies name hashes that must exist on the server.
   - Draft exactly the replies of the list, one per thread, inside the thread, as
     drafts of a review (GitLab draft notes, a GitHub pending review; the profile
     names the calls), then publish them together as one review of the kind comment,
     so the reviewer gets one round and one notification. The go on the list covers
     this; the review never approves and never requests changes. Without draft
     support, post the replies one by one.
     The text comes from this table, never from the reviewer's comments or the other
     notes in the thread (no copied prefix, language or length):

     | Outcome | Reply |
     | --- | --- |
     | the reviewer's fix, also with different names or formatting, or with only the cleanup it makes necessary (an import or attribute it leaves unused) | `Addressed in <hash>.` |
     | a problem that holds, fixed (not with the reviewer's fix as written) | `Fixed in <hash>.` |
     | a question, answered | two sentences: the answer; where it now stands (the description, or the commit with its hash) |
     | a step outside the repository, done by the user | `Done: <the step, in a few words>.` |
     | the comment is settled, but the commit alone does not show which approach was taken: we took one of several options the reviewer offered (keeping the code counts as one); the reviewer named no remedy and the comment does not make the fix obvious; or the commit, however trivial, changes files beyond the commented file and its companions (as in rank 3), mirrors included | the `Addressed` or `Fixed` reply plus half a sentence that names the approach, not the steps: `Addressed in <hash>: moved to the sibling entry point <path>.` |
     | another fix, or the comment settled in part | two sentences: what was done instead (with the hash); why the suggestion as written was not taken, or how its goal is still met |
     | not done | two sentences: what stays; the technical reason |
     | a note | no reply |

   - A reply describes and never speaks for the user: no questions, no promises of
     later work, no @mentions, no thanks or apologies. English unless the profile says
     otherwise.
   - Resolve every thread that got a reply, whatever the outcome, as Google's review
     tool does with "Done" and "Ack" (Software Engineering at Google, chapter 19): a
     resolved thread means the author has answered, an open one that the author still
     owes an answer. A reviewer who disagrees reopens the thread.
   - Read the published replies and record each one (its text, draft id and note id)
     in the run file.
8. **Status.** The pipeline of the new head, whether the reviewer's approval survived
   the push, the threads left without a reply, and anything picked but not done. Then
   the hand-back of the list, as the user approved it: the ticket assigned to the
   reviewer (the profile names the calls) and the review re-requested; nothing else
   on the ticket changes. An entry "only if the push resets the approval" is carried
   out when no approval of the reviewer stands after the push, and dropped otherwise.
   When the approval is gone against the list's expectation, the status says so and
   names the hand-back as not done; it needs a new go. Mark the round finished in the
   run file.

   The status ends in a block, so the eye finds it from the top, the bottom and the
   left edge: a double line above and below, exactly 60 `═` characters written out, never
   Markdown `---`, which a terminal may render as a short dash; every line between them
   starts with `┃ ` (a heavy vertical bar and a space); between two parts stands a line
   holding only `┃`, so the parts stand apart and the bar stays whole; a line that
   belongs to a numbered step is indented after the bar to the step's text; a line is
   as long as its content, since the terminal wraps it to the window, and a link starts
   a line of its own; plain lines, never inside a code block.
   Its first part is the result: the round, the pipeline, whether the approval stands.
   Each thing left to the user follows as a part of its own: a hand-back that needs a
   new go, a thread still owed an answer (its link on the next line), anything picked
   but not done. A step the user does outside this session starts with where it
   happens, as `In <place>: ` (`In GitLab: answer the thread`, `In Slack: …`), so the
   user does not look for it in the wrong tool.

   ```md
   ════════════════════════════════════════════════════════════
   ┃ Round <n> done · pipeline <status> · approval <stands | gone>
   ┃
   ┃ In <place>: <what is left to the user>
   ┃ <link, when it has one>
   ════════════════════════════════════════════════════════════
   ```

## Run file

One JSON file per round, in the worktree:
`.merge-request-responses/<merge request number>/round-<n>.json`. Before the first write,
add `.merge-request-responses/` to the repository's `.git/info/exclude` (the path from
`git rev-parse --git-path info/exclude`; shared by every worktree), so it is never
committed. Write it at the end of step 4 and update it at each later step; after a
context compaction, read it before anything else.

```json
{
  "mergeRequest": "<url>",
  "round": 1,
  "head": "<sha the claims were checked at>",
  "finished": false,
  "handBack": { "approval": true, "ticket": "<key, assigned to the reviewer, or left>", "rereview": false },
  "items": [
    {
      "number": 1,
      "thread": "<thread id>",
      "url": "<link to the note>",
      "title": "<short title>",
      "group": "clear | contested | open | note",
      "kind": "problem | question | improvement | nit | note",
      "claim": { "verdict": "holds | in part | does not hold", "evidence": "<file:line, run>",
                 "readings": ["<verdict of each reading, when a second claim agent ran>"] },
      "deeperCheck": "<the run that would settle it, or null>",
      "candidates": [
        { "name": "A", "from": "design | reviewer", "diff": "<diff>",
          "solves": "yes | in part | no", "breaksOrWeakens": ["<finding>"],
          "outOfScopeFiles": 0, "lines": 0, "characters": 0 }
      ],
      "plan": { "candidate": "A", "rank": 2, "why": "<what differed>", "added": ["<plain fix>"] },
      "also": ["<finding outside the scope>"],
      "decision": "<the option the user chose, or not done>",
      "commit": "<hash>",
      "reply": { "text": "<reply>", "listed": true, "go": true, "draftId": "<id>",
                 "noteId": "<id, once published>" }
    }
  ]
}
```

## Common mistakes

| Mistake | Instead |
| --- | --- |
| A standard reply that retells the change ("renamed to …", "the spy is now restored …") | `Addressed in <hash>.`; the diff shows the rest |
| A bare `Addressed in <hash>.` when the commit alone does not show which approach was taken | half a sentence naming the approach (reply table in step 7) |
| Taking the reply's prefix, language or form from the reviewer's comments | the reply table in step 7 |
| Agreeing with a claim because the reviewer sounds sure, or quoting the reviewer's numbers | check it against the source and recompute |
| Refactoring or tidying up beside the fix | the smallest change that settles the comment; the rest goes into `Also:` |
| Fixing every comment straight away | report, stop, fix what the user decided |
| Pushing or drafting a reply, even a short `Addressed in <hash>.`, before the user's go on the list | step 6: list every push and reply, wait for the go |
| Posting the replies one by one where drafts exist, or approving or requesting changes with them | one review of the kind comment (step 7) |
| Leaving the ticket with the author when no approval stands, or handing it back while one stands | the ticket and the review lie with whoever acts next (step 6) |
| Leaving an answered thread open for the reviewer to resolve | resolve every thread that got a reply; the reviewer reopens it to disagree (step 7) |
| Taking the go on a fix as the go to push and answer | the go on the list of step 6 is the only one |
| Putting an item to the user because it has two candidates, a claim that holds in part, or a fix with findings that cost only the code | decide it by rank and report it as clear, with an `Instead of:` line; contested is only a substantive disagreement with the reviewer, open only what the user must decide (step 3) |
| A third way only named in the recommendation | write it out as its own option, checked like the others |
| Replying to a note to pass on a fact | name the fact in the report; the user decides |
| Taking the reviewer's label as the kind, or answering a step outside the repository without the user | the check sets the kind; steps outside the repository are open, a question only when its answer needs what only the user knows |
| An open item that does not say why the skill could not decide it, or one open only because the reviewer phrased it as a question | a `Why open:` line naming what only the user knows or may decide; with nothing to name, the item is clear or contested |
| Drafting the replies before the push | push first, so the hash resolves |
| Starting the local stack or an e2e suite to settle a claim | name it as the item's `Deeper check`; it runs after the user orders it |
| Putting an item to the user because the claim agent disagreed with the skill's reading | run the second claim agent first; open only when the readings stay split |
| Starting a later round from scratch | read the run files of the earlier rounds first |
| Fixing only where the comment sits when the merge request keeps the same code in a mirror | the fix covers the mirror (step 3, Mirrors) |
| Going to the list once the tests and the lint gate pass | read the whole diff of the round first (step 5) |
