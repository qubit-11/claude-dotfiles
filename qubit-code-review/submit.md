# Claim and submit

A review of someone else's MR is claimed when it starts and handed back
when it is submitted. Both touch the same three places: GitLab, the ticket
and the Slack request. Claiming shows the team who reviews; submitting
shows the author that the next move is theirs.

## Claim (when a review starts from a Slack link or an MR link)

Claiming is what the user would do by hand on picking up a review request:
the start reaction on the Slack message, themselves as the MR's reviewer,
the ticket in their name and in review. Part of SKILL.md §1, once the
sources named the ticket and before dispatch, and only when the request
handed over the review request itself: a Slack link (SKILL.md §1, Slack
request) or the MR (its URL or number), for a new review or an update. A
review of the current branch or of a branch name, a re-review and `submit`
claim nothing, and so does a request that says not to ("without claiming",
"don't assign me"). The Slack part runs only with a Slack link.

The ticket is the one the sources named (the first, when they named
several). The ticket and the Slack link go to `$SP/state/claim.json` at
once, with the result of each part, so a compaction keeps them; step 4
copies them into `findings.json` (`meta.ticket`, `slackUrl`).

Only when the MR's author is not the user (the MR's `author.username`
against `glab api user`, `username`). On the user's own MR the chat line
reads "Claim: none (your own MR)".

**Another reviewer.** When the MR already has a reviewer other than the
user, the user is most likely a second reviewer, and the ticket belongs to
the first. Then one AskUserQuestion before any part runs: "<MR> already
has <names> as reviewer. How do you join?"
- "Second reviewer" (first, as the likely case): the reaction and the user
  added as reviewer; the ticket stays as it is.
- "Take over the review": all three parts.
- "Change nothing".

Without another reviewer the claim asks nothing, since the review request
is the user's own. Each part that is already true is left alone, and a
failed part only goes into the chat line, never stops the review.

1. **Slack**: the reaction `reviewReactions.started` (default `eyes`) on the
   message, unless the user already set it there (another person's reaction
   does not count). The message is the link's channel and its timestamp:
   `p<ts>` with a dot before the last six digits.
2. **GitLab**: the user added to the MR's reviewers, the others kept (the
   profile's Submit section).
3. **Ticket**: assigned to the user, and moved to the status the profile's
   Submit section names for a review in progress, from whatever status it is
   in. When no transition of the ticket leads there, it keeps its status and
   the chat line names both.

One chat line before dispatch: "Claimed: :<reaction>: · reviewer of <MR> ·
<KEY> assigned to you, <status>", each part that was skipped or failed
named with its reason ("second reviewer" for a ticket left alone). Without
the profile's Submit section the GitLab part runs with `glab`, and the
ticket part is skipped and named.

## Submit

`/qubit-code-review submit [<MR number or URL>]`. The user has drafted the
review of an MR: the comments of a run, drafted by the skill or by hand, or
the replies of a re-review. `submit` closes the review in two runs: the
first checks the drafts, writes the review summary and hands the review to
the user, who submits it in GitLab (Approve or Request changes); the second,
after that click, gives the ticket back to the author and marks the Slack
request. It is no review:
no reviewers, no depth, no checks; nothing changes the review worktree,
`findings.json`, `data.json` or the report. Steps 1 to 9 of
[SKILL.md](SKILL.md) do not apply, the worktree question included; this
file does, with the parts of [re-review.md](re-review.md) and
[gitlab-comments.md](gitlab-comments.md) it names.

- **What is published decides.** The author reads the comments that reach
  them, never the findings. So the approval and the summary follow the
  drafts and the user's open threads, read through the run's comment
  convention, not the run's verdict: the review approves exactly when no
  comment blocks. A blocking finding the user did not post is named, never
  counted; to hold the merge for it, the user drafts its comment first.
- **One question, then the calls.** Nothing is published, approved, assigned
  or marked before the user's answer to the one question (step 3). Merging
  stays with the user, always.
- **Fixed order: GitLab, ticket, Slack.** The Slack reaction tells the team
  the review is done, so it comes last; a failed step stops the steps after
  it.
- **Not on the user's own MR** (the MR's `author.username` is the user's,
  `glab api user`): there `submit` only publishes the drafts, without a
  summary; the approval, ticket and Slack parts, the author lookup and "Not
  posted" are left out.
- **Not on a moved head** (step 2, Head).
- `submit` takes no depth and no `skip-report`. With one, it stops before any
  work with one line: "`submit` closes a drafted review and takes no depth
  or `skip-report`. For a new review: `/qubit-code-review [standard|deep]`."

The platform calls come from the profile (`profile.py doc code-review`,
[_profiles/README.md](../_profiles/README.md); every path it prints, in
order): the company's sections Re-review, Drafts and Submit, and the
repository's section Review threads where it has one. Without a section, use
the platform's CLI (`glab`) and the session's tools, and say so in the
block of step 3. A GitHub PR has no drafts API: `submit` stops with one line
saying so.

### 1. Find the run

The subject as re-review.md §1.1, its stop lines included; a branch without
an MR stops with one line: "No MR for <branch>; name it:
`/qubit-code-review submit <MR>`." The run as re-review.md §1.2, with two
differences: it need not be published, and it need not have `gitlab`
entries. The run gives the comment convention (`meta.commentConvention`,
`google` without it), the ticket (`meta.ticket`), the Slack request
(`slackUrl`), the findings with their severities (`data.json`, when the run
has one) and the reviewed sha: the head of the newest `rereview-<sha>.json`
beside the run (by file time), else the last `meta.runs[].sha`, else
`meta.state`. No run: stop with one line: "No review run of <MR>. `submit`
closes a review the skill ran; submit a review written by hand in GitLab."

A `submit-<sha>.json` at the current head with `"handedToUser": true`
means an earlier submit handed the review to the user: this one is the
second run (step 3, GitLab), and once no draft is left its block reads
"Summary: submitted in GitLab".

### 2. Collect

`SP` is this session's scratchpad, `WT` the run's worktree. Save every
result to `$SP/inputs/`.

- **Head.** The MR's head sha (`sha`) and its author (`author.username`,
  `author.name`). A head other than the reviewed sha publishes nothing: the
  drafts and the summary speak of commits that are no longer the head.
  `submit` stops with one line: "<MR> moved since the review: reviewed
  <short sha>, head <short sha>. Next: `/qubit-code-review re-review`" when
  the run has posted comments, else "Next: `/qubit-code-review`" (a new
  review, which offers the update of this one). No record is written.
- **Drafts.** The user's pending drafts on the MR
  (`GET …/merge_requests/<n>/draft_notes`): note text, position or
  `discussion_id`, `resolve_discussion`.
- **Open threads.** Every discussion of the MR, every page, as re-review.md
  §2 Threads: the user's resolvable threads that are unresolved or were
  resolved by someone else (an author's resolve does not settle a comment of
  the user). A thread whose draft reply resolves it (`resolve_discussion`)
  is not open, nor is one resolved by someone else that the
  `rereview-<sha>.json` at the current head records as `FIXED` or `ANSWER
  HOLDS`: the re-review settled it for the user, so it is no comment of
  the summary. A note that starts with a summary head of
  [gitlab-comments.md](gitlab-comments.md), Review summary, in either
  language ("**Approved", "**Not approved yet.**", "**Noch nicht
  approved.**"), is an earlier summary, never a comment.
- **Comments.** Each new draft (one without `discussion_id`) and each open
  thread is one comment; a draft reply belongs to its thread and adds no
  comment. Its severity and its mark come from its first note's prefix
  through the run's preset ([gitlab-comments.md](gitlab-comments.md),
  Prefix). The prefix is read at the start of the note, bold or not, case
  ignored (`**Nit:**`, `Nit:`); in `google`, a note without a known
  non-blocking prefix (`Optional:`, `Nit:`, `FYI:`) is blocking.
- **Not posted.** With a `data.json` that has `gitlab` entries: each
  blocking finding that no draft and no thread of the user matches, resolved
  threads included, matched as re-review.md §3 matches threads (by place,
  then by text).
- **Check against the report.** With a `data.json` that has `gitlab`
  entries, each new draft against the finding it matches: its text after
  the prefix equals the comment of either language with its ticket line
  (whitespace aside), its prefix is the one the finding's kind and severity
  give, and its place is the comment's (path, and a line inside the
  comment's lines; a general comment has none). Each draft that matches no
  finding, or differs in text, prefix or place, is named with what differs;
  each finding with neither draft nor thread is named with its severity.
  The user decides on them; nothing is changed.
- **Reviewer state.** The user's review state on the MR (the profile's
  Drafts section), shown in the block once the user submitted in GitLab.
- **Ticket and author.** `meta.ticket`, only when it is assigned to the
  user: a ticket in someone else's name, such as the first reviewer's when
  the user was the second, is left alone and the ticket question left out.
  The author's account in the tracker, found as the profile's Submit
  section says. Without the section,
  or without exactly one match, the ticket question names the candidates
  and the user gives the account through Other.
- **Already done.** The ticket's assignee and status, the user's reaction on
  the Slack message, the user's approval of the MR: a part that is already
  as the answer would make it is left out of the question.

**Approval and summary.** The review approves when no comment is blocking.
The summary is the text of [gitlab-comments.md](gitlab-comments.md), Review
summary, for these comments: the status line from their severities, and
the legend of the marks they carry. Its language is the language of the drafts'
text and the open threads' first notes (the prefixes say nothing about it);
mixed or none: English.

### 3. The block and the one question

In the conversation's language, printed in one response; the question is in
the same language:

```
Submit <MR> at <short sha>: <n> drafts, <n> open threads of yours
Check: <n> of <n> drafts match the report · differ: F3 (line 40, report 42) · not drafted: F17 (nit)
Blocking: <n> · non-blocking: <n> → approve | not approved
Summary: "<summary>"
Not posted: F5 (blocking)
Ticket: <KEY> → <author's name in the tracker> · Slack: :<reaction>: and "<reply>" on the review request
```

- "Not posted" is left out when it is empty; "Ticket" without `meta.ticket`;
  "Slack" without `slackUrl`; "Check" without `gitlab` entries in the run,
  and its "differ" and "not drafted" parts when they are empty.
- The Summary line shows the whole text with its legend, as it will be
  posted.
- On the user's own MR the second line ends "→ your own MR: drafts only",
  and the Summary, Not posted, Ticket and Slack lines are left out.

Then one AskUserQuestion with at most three questions, each left out when it
has nothing to act on. Everything in it follows from the block, so no answer
changes another question:

1. **GitLab.** On someone else's MR the user submits every review in
   GitLab, a first review or a re-review, approving or not, so every review
   closes the same way and the author gets one round with GitLab's own
   "approved" or "changes requested" notification. The skill publishes and
   approves nothing there. "Submit the review on <MR> in GitLab?" with
   "Submit in GitLab" (recommended) and "Keep the drafts"; "Submit in
   GitLab" ends the run with the reminder of step 5. Other: the user's text
   replaces the summary in the reminder. On the user's own MR: "Publish the
   drafts", "Keep the drafts".
   - **The second run**, after the click: no draft is left, so it reads the
     reviewer state (the profile's Drafts section), shows it in the block,
     publishes nothing and asks the ticket and Slack questions, the approval
     taken from the state: `APPROVED` is approved, `REQUESTED_CHANGES` not
     approved. With drafts still pending, or another state, it asks nothing
     and ends with the reminder again.
2. **Ticket.** "Give <KEY> back to <name>?" Not approved, when the
   profile's Submit section names a status to hand back to: "Assign and move
   to <status>", "Assign only", "Leave it". Otherwise, and when approved:
   "Assign", "Leave it"; the status stays, since the next one is the
   author's.
3. **Slack.** "Mark the review request with :<reaction>: and reply in its
   thread?" "Yes", "Reaction only", "No". The reaction is the profile's
   `reviewReactions`: `approved` for an approval, else `notApproved`
   (defaults `white_check_mark` and `speech_balloon`). The reply is one line
   with the summary's status, in the language of the review request (the
   profile names the language for a request without text):

   | Status | Reply (DE) | Reply (EN) |
   | --- | --- | --- |
   | not approved | Review abgeschlossen: noch nicht approved. | Review done: not approved yet. |
   | approved with comments | Review abgeschlossen: approved mit Kommentaren. | Review done: approved with comments. |
   | approved | Review abgeschlossen: approved. | Review done: approved. |

   The MR link follows only when the request does not link exactly this MR
   (it links several MRs, or none).

"Keep the drafts" and "Submit in GitLab" stop the steps after them: a ticket
or a reaction must not say the review is done while it is not.

### 4. Carry out

In the order GitLab, ticket, Slack, each as answered. A failed step stops the
ones after it, and the chat names what was done and what was not.

1. **Head.** Read the MR's head again. A head other than the one in the
   block publishes nothing: name both shas and the next step, as in step 2,
   Head.
2. **Summary.** On someone else's MR the summary goes into the reminder,
   never into a draft: the user pastes it into the Submit review dialog.
3. **Publish**, only on the user's own MR, when a draft is pending:
   `POST …/merge_requests/<n>/draft_notes/bulk_publish`, once. Then read the
   drafts again. None left: published, also when the call returned an
   error. Any left: stop, and never publish again: GitLab can fail the bulk
   publish after it made some of the notes, so a second publish would post
   those twice. List each left draft as posted (a new note of the user with
   the same text exists) or missing, and tell the user to delete the posted
   ones and publish the missing ones in GitLab, then run `submit` again for
   the steps after GitLab. The record says `"published": "partial"`, and
   `"summaryPosted"` is true when the summary is no longer a draft.
4. **Approve**: never by the skill; the user approves in the dialog.
5. **Ticket**, when answered: the assignee set to the author's account,
   then the transition the answer named (the profile's Submit section).
6. **Slack**, when answered: the reaction on the message `slackUrl` links
   (channel and timestamp as in Claim), and on "Yes" the reply in its
   thread, through the session's Slack tools.
   Remove the start reaction (`reviewReactions.started`) when a Slack tool
   can; otherwise the end line names it to remove by hand. Without Slack
   tools: the end line names the link and the reaction to set by hand.

### 5. Record and end

`<WT>/review-runs/<meta.runName>/submit-<short head sha>.json`, written
once step 4 ran, also when it stopped there; a stop before step 4 or "Keep
the drafts" writes none. `{"head": "<sha>", "date": "YYYY-MM-DD",
"summary": "…" | null, "summaryPosted": true | false, "published": <n> |
"partial" | 0, "approved": true | false, "reviewerState": "<state read in
step 2>" | null, "notPosted": ["F<n>"], "ticket": {"key": "…", "assignee":
"…", "status": "…"} | null, "slack": "<reaction>" | null, "slackReply":
"<the reply>" | null, "handedToUser": true | false}`. `published` counts the user's drafts, without the
summary. A later submit at the same head overwrites it, and keeps
`summaryPosted` true once it was. It stays beside `report/`, never inside
it.

The chat ends with one line per step: the MR link, the ticket and its
assignee, the reaction, and what is left to do by hand. It asks nothing.

**The reminder.** A run that hands the review to the user ("Submit in
GitLab", or a second run before the click) ends with this block, the last
thing in the chat, between two lines of 60 `═`, so it cannot be missed:

```
════════════════════════════════════════════════════════════
**Your turn in GitLab:** <MR link>
1. "Submit review" (top right), then paste the summary:
   <summary>
2. Choose "Approve" | "Request changes" (as the block says), then "Submit".
3. Then run `/qubit-code-review submit <MR>` for the ticket and Slack.
════════════════════════════════════════════════════════════
```

The record of such a run says `"handedToUser": true`.
