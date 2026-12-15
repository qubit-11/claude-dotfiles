# Hand back

A review of someone else's MR is handed back once the user submitted it in
GitLab, so the author sees that the next move is theirs. It touches the
places the claim touched ([claim.md](claim.md)): the ticket and the Slack
request. The review itself is submitted by the user, by hand, in GitLab's
Submit review dialog: the skill publishes, approves and requests changes on
no MR ([gitlab-comments.md](gitlab-comments.md), Handing the review to the
user). The one exception is a re-review the user approved through its
question, which runs this hand-back at once ([re-review.md](re-review.md)
§6, Approve).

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
- **No question when it is clear.** The user's click in GitLab already
  decided the hand-back: the ticket goes back to the author and the Slack
  request gets the reaction of the outcome, both without a question
  (step 4). The ticket key comes from the run, the MR or its branch, so it
  is no question either. Only what the run cannot settle asks: the author's
  account in the tracker, when the lookup has not exactly one match
  (step 3).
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

## 1. Find the MR, the ticket and the Slack request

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
  description; none: the Ticket line and the ticket step are left out.
- **Slack**: the Slack link handed over with the command; none: the Slack
  line and the Slack step are left out.

A Slack link handed over with the command wins over the run's `slackUrl`.

## 2. Collect

`SP` is this session's scratchpad. Save every result to `$SP/inputs/`.

- **Outcome.** The user's reviewer state on the MR (the profile's Drafts
  section, Reviewer state: `reviewState` and `approved`), the first rule
  that matches:
  1. `approved` true, or `reviewState` `APPROVED`: **approved**.
  2. `REQUESTED_CHANGES`, `REVIEWED` or `UNAPPROVED`: **not approved**.
     `UNAPPROVED` also follows an approval that a push reset; the block
     shows the state, so the user sees it.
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
  user was the second, is left alone and the ticket step left out. The
  author's account in the tracker, found as the profile's Claim and
  hand-back section says; exactly one match is the account. Without the
  section, or without exactly one match, the account question of step 3
  names the candidates.
- **Already done.** The ticket's assignee and status, the user's reaction on
  the Slack message: a part that is already as step 4 would make it is
  left out.

## 3. The block, and a question only when the account is unclear

In the conversation's language, printed in one response together with the
calls of step 4 (a response with text only ends the turn); a question, when
there is one, is in the same language:

```
Hand back <MR>: your review <approved | not approved> (<reviewState>)
Pending drafts: <n>, not published
Ticket: <KEY> → <author's name in the tracker> · Slack: <reaction> on the review request
```

<reaction> is how the chat names a Slack reaction everywhere: its
character alone, as `✴️`, since the terminal shows a Slack name such as
`:eight_pointed_black_star:` as text. The name follows the character only
where the user has to find the emoji in Slack's picker, in an `In Slack,
set by hand:` line (`✴️ (:eight_pointed_black_star:)`); a workspace's own emoji
has no character and is named by its name alone.

"Pending drafts" is left out when there are none; "Ticket" without a ticket
or when it is not the user's; "Slack" without a Slack request.

The run goes straight on to step 4 and asks nothing, unless the author's
account is unclear (step 2, Ticket and author). Then, before any call, one
AskUserQuestion: "Who is <author's name> in <tracker>?", the candidates as
options (at most three, by display name and email) and "Leave the ticket";
the user gives another account through Other. The Slack step waits for the
answer, since it comes after the ticket.

The Slack reaction gets no question either: it is the profile's
`reviewReactions`, `approved` for an approved review, else `notApproved`
(defaults `white_check_mark` and `speech_balloon`), set in step 4. The
reaction alone tells the outcome: the skill writes nothing in the thread.

## 4. Carry out

In the order ticket, Slack, each when there is one. A failed ticket step
stops the Slack step, and the chat names what was done and what was not.

1. **Ticket**: the assignee set to the author's account. A not approved
   review then moves the ticket to the status the profile's Claim and
   hand-back section names for it, when it names one; an approved review
   keeps the status, since the next one is the author's. "Leave the
   ticket" (step 3) skips this step.
2. **Slack**, without a question: the reaction on the message the Slack link
   names (channel and timestamp as in [claim.md](claim.md)), through the session's Slack
   tools. One review reaction of the user stays on the message, the one
   just set: read the message's reactions, and every other
   `reviewReactions` value (`started`, `approved`, `notApproved`) the user
   set there goes, also one from an earlier round. Another person's
   reaction stays. Remove them when a Slack tool can; otherwise the end
   names them to remove by hand (step 5). Without Slack tools: the end line
   names the link and the reaction to set by hand.

## 5. End

The chat ends with one line per part: the MR link and the outcome, the
ticket and its assignee, the reaction. It asks nothing. What is left to do
by hand comes last, in the block of [SKILL.md](SKILL.md) §5 (The block),
so it cannot be missed: each step from a line of its own, the steps
apart by a line holding only `┃`, a reaction to
remove as `In Slack, remove by hand: <reaction> <reaction>` with the
message's link on the next line, a reaction to set by hand (no Slack tools)
the same way with `In Slack, set by hand:`. Every step names first where it
is done (`In Slack,`, `In Jira,`), since the review itself was done in
GitLab and the user must not look for the step there. Nothing left to do: no
block.

`hand-back` writes no record: a later run reads the same state from GitLab,
the tracker and Slack again.
