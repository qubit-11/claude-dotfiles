# Claim and hand back

A review of someone else's MR is claimed when it starts and handed back
once the user submitted it in GitLab. Both touch the same three places:
GitLab, the ticket and the Slack request. Claiming shows the team who
reviews; handing back shows the author that the next move is theirs. The
review itself is submitted by the user, by hand, in GitLab's Submit review
dialog: the skill publishes, approves and requests changes on no MR
([gitlab-comments.md](gitlab-comments.md), Handing the review to the
user).

## Claim (when a review starts from a Slack link or an MR link)

Claiming is what the user would do by hand on picking up a review request:
the start reaction on the Slack message, themselves as the MR's reviewer,
the ticket in their name and in review. Part of SKILL.md §1, once the
sources named the ticket and before dispatch, and only when the request
handed over the review request itself: a Slack link (SKILL.md §1, Slack
request) or the MR (its URL or number), for a new review or an update. A
review of the current branch or of a branch name, a re-review and
`hand-back` claim nothing, and so does a request that says not to
("without claiming", "don't assign me"). The Slack part runs only with a
Slack link.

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
   profile's Claim and hand-back section).
3. **Ticket**: assigned to the user, and moved to the status the profile's
   Claim and hand-back section names for a review in progress, from
   whatever status it is in. When no transition of the ticket leads there,
   it keeps its status and the chat line names both.

One chat line before dispatch: "Claimed: :<reaction>: · reviewer of <MR> ·
<KEY> assigned to you, <status>", each part that was skipped or failed
named with its reason ("second reviewer" for a ticket left alone). Without
the profile's Claim and hand-back section the GitLab part runs with `glab`,
and the ticket part is skipped and named.

## Hand back

`/qubit-code-review hand-back [<MR number or URL>] [<Slack link>]`. The user
submitted their review of someone else's MR in GitLab (Approve, Request
changes or Comment). `hand-back` reads the outcome from GitLab and records
it where the team looks: the ticket goes back to the author, and the Slack
request gets the reaction of the outcome. It is no review: no reviewers, no
depth, no checks, nothing published on the MR; nothing changes the review
worktree, `findings.json`, `data.json` or the report. Steps 1 to 9 of
[SKILL.md](SKILL.md) do not apply, the worktree question included.

- **GitLab's state decides.** The outcome is the user's reviewer state on
  the MR as GitLab holds it after the click, never the run's verdict or
  the comments: the user may have approved beside an open thread, or
  requested changes for a nit.
- **After the click only.** A review the user has not submitted yet hands
  nothing back (step 2, Outcome).
- **One question, then the calls.** Nothing is assigned or marked before
  the user's answer to the one question (step 3).
- **Fixed order: ticket, Slack.** The Slack reaction tells the team the
  review is done, so it comes last; a failed ticket step stops the Slack
  step.
- **Not on the user's own MR** (the MR's `author.username` is the user's,
  `glab api user`): there is no one to hand back to. `hand-back` stops with
  one line: "<MR> is your own MR: nothing to hand back."
- `hand-back` takes no depth and no `skip-report`. With one, it stops before
  any work with one line: "`hand-back` records a review submitted in GitLab
  and takes no depth or `skip-report`. For a new review:
  `/qubit-code-review [standard|deep]`."

The platform calls come from the profile (`profile.py doc code-review`,
[_profiles/README.md](../_profiles/README.md); every path it prints, in
order): the company's sections Re-review, Drafts and Claim and hand-back.
Without a section, use the platform's CLI (`glab`) and the session's tools,
and say so in the block of step 3. A GitHub PR is out of scope: `hand-back`
stops with one line saying so.

### 1. Find the MR, the ticket and the Slack request

The subject as re-review.md §1.1, its stop lines with `hand-back` in place
of `re-review`. Then the MR's author (`author.username`, `author.name`);
the user's own MR stops here (above). The MR's head, merge state and
pipeline are not checked: the outcome is the reviewer state GitLab holds
now (step 2), also when a push changed it after the click.

The run is optional. The newest run of the MR, found as re-review.md §1.2
but neither published nor with `gitlab` entries required, gives the ticket
(`meta.ticket`) and the Slack request (`slackUrl`). Without a run:

- **Ticket**: the first `<KEY>-<number>` of a project in the company's
  `ticketProjects` in the MR's title, then its source branch, then its
  description; none: the Ticket line and question are left out.
- **Slack**: the Slack link handed over with the command; none: the Slack
  line and question are left out.

A Slack link handed over with the command wins over the run's `slackUrl`.

### 2. Collect

`SP` is this session's scratchpad. Save every result to `$SP/inputs/`.

- **Outcome.** The user's reviewer state on the MR (the profile's Drafts
  section, Reviewer state: `reviewState` and `approved`), the first rule
  that matches:
  1. `approved` true, or `reviewState` `APPROVED`: **approved**.
  2. `REQUESTED_CHANGES`, `REVIEWED` or `UNAPPROVED`: **not approved**.
     `UNAPPROVED` also follows an approval that a push reset; the block
     shows the state, so the user sees it before answering.
  3. `UNREVIEWED`, `REVIEW_STARTED`, or the user not among the reviewers:
     no submitted review, either not yet or reset by a re-requested review.
     `hand-back` stops with one line: "Your review of <MR> is not
     submitted (<state>). Submit it in GitLab, then
     `/qubit-code-review hand-back <MR>`." Nothing changes.
- **Pending drafts.** The user's drafts on the MR still pending
  (`GET …/merge_requests/<n>/draft_notes`): GitLab publishes them only with
  Submit review, so a count above zero after an approval is named in the
  block. It changes nothing else.
- **Ticket and author.** The ticket only when it is assigned to the user: a
  ticket in someone else's name, such as the first reviewer's when the
  user was the second, is left alone and the ticket question left out. The
  author's account in the tracker, found as the profile's Claim and
  hand-back section says. Without the section, or without exactly one
  match, the ticket question names the candidates and the user gives the
  account through Other.
- **Already done.** The ticket's assignee and status, the user's reaction on
  the Slack message: a part that is already as the answer would make it is
  left out of the question.

### 3. The block and the one question

In the conversation's language, printed in one response; the question is in
the same language:

```
Hand back <MR>: your review <approved | not approved> (<reviewState>)
Pending drafts: <n>, not published
Ticket: <KEY> → <author's name in the tracker> · Slack: :<reaction>: on the review request
```

"Pending drafts" is left out when there are none; "Ticket" without a ticket
or when it is not the user's; "Slack" without a Slack request.

Then one AskUserQuestion with at most two questions, each left out when it
has nothing to act on; with neither, the run ends with the end lines of
step 5:

1. **Ticket.** "Give <KEY> back to <name>?" Not approved, when the
   profile's Claim and hand-back section names a status to hand back to:
   "Assign and move to <status>", "Assign only", "Leave it". Otherwise, and
   when approved: "Assign", "Leave it"; the status stays, since the next
   one is the author's.
2. **Slack.** "Mark the review request with :<reaction>:?" "Yes", "No". The
   reaction is the profile's `reviewReactions`: `approved` for an approved
   review, else `notApproved` (defaults `white_check_mark` and
   `speech_balloon`). The reaction alone tells the outcome: the skill
   writes nothing in the thread.

### 4. Carry out

In the order ticket, Slack, each as answered. A failed ticket step stops the
Slack step, and the chat names what was done and what was not.

1. **Ticket**, when answered: the assignee set to the author's account,
   then the transition the answer named (the profile's Claim and hand-back
   section).
2. **Slack**, when answered: the reaction on the message the Slack link
   names (channel and timestamp as in Claim), through the session's Slack
   tools. One review reaction of the user stays on the message, the one
   just set: read the message's reactions, and every other
   `reviewReactions` value (`started`, `approved`, `notApproved`) the user
   set there goes, also one from an earlier round. Another person's
   reaction stays. Remove them when a Slack tool can; otherwise the end
   names them to remove by hand (step 5). Without Slack tools: the end line
   names the link and the reaction to set by hand.

### 5. End

The chat ends with one line per part: the MR link and the outcome, the
ticket and its assignee, the reaction, and what is left to do by hand. It
asks nothing. Reactions left to remove by hand get a line of their own with
the message's link: `Remove by hand: :<reaction>: :<reaction>: <slackUrl>`.
`hand-back` writes no record: a later run reads the same state from GitLab,
the tracker and Slack again.
