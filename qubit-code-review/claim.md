# Claim

A review of someone else's MR is claimed when it starts, so the team sees
who reviews. The claim touches three places: GitLab, the ticket and the
Slack request. Its counterpart at the end is `hand-back`
([hand-back.md](hand-back.md)), which gives the ticket back to the author
after the user submitted the review in GitLab.

## When a review starts from a Slack link or an MR link

Claiming is what the user would do by hand on picking up a review request:
the start reaction on the Slack message, themselves as the MR's reviewer,
the ticket in their name and in review. Part of SKILL.md §1 at the
earliest point it can run, so the team sees who reviews before the long
preparation starts: once the subject sha is settled and the question about
earlier runs is answered ([worktree.md](worktree.md)), before any worktree
is created, reused or entered, and so before the inputs and the sources.
Re-review or Stop chosen in that question claims nothing. It runs only
when the request handed over the review request itself: a Slack link
(SKILL.md §1, Slack request) or the MR (its URL or number), for a new
review or an update. A
review of the current branch or of a branch name, a re-review and
`hand-back` claim nothing, and so does a request that says not to
("without claiming", "don't assign me"). The Slack part runs only with a
Slack link.

The ticket is the first key of the profile's ticket projects that the
MR's source branch, title or description names (`glab mr view -F json`),
in that order: the key the worktree's name takes too. When none of them
names one, the GitLab and Slack parts run at the claim, and the ticket part
waits until the sources name the ticket (a commit message, an ADR); it then
runs before dispatch, with a chat line of its own. When no source names
one, the ticket part is skipped and named. The ticket and the Slack link
go to `$SP/state/claim.json` at once, with the result of each part, so a
compaction keeps them; step 4
copies them into `findings.json` (`meta.ticket`, `slackUrl`).

Only when the MR's author is not the user (the MR's `author.username`
against `glab api user`, `username`). On the user's own MR the chat line
reads "Claim: none (your own MR)".

**Another reviewer.** When the MR already has a reviewer other than the
user, the user is most likely a second reviewer, and the ticket belongs to
the first. Then one AskUserQuestion before any part runs: "<MR> already
has <names> as reviewer. How do you join?" When the question about earlier
runs ([worktree.md](worktree.md)) is due as well, both go into the same
AskUserQuestion call; with Re-review or Stop chosen there, the answer to
this one goes unused.
- "Second reviewer" (first, as the likely case): the reaction and the user
  added as reviewer; the ticket stays as it is.
- "Take over the review": all three parts.
- "Change nothing".

Without another reviewer the claim asks nothing, since the review request
is the user's own. A run that stops after the claim (a stop in
[worktree.md](worktree.md) or a later question answered with stop) leaves
the claim in place: the stop names what stays claimed, and undoing it is the
user's call. Each part that is already true is left alone, and a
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

One chat line at the claim, before the worktree: "Claimed: <reaction> · reviewer of <MR> ·
<KEY> assigned to you, <status>", each part that was skipped or failed
named with its reason ("second reviewer" for a ticket left alone). Without
the profile's Claim and hand-back section the GitLab part runs with `glab`,
and the ticket part is skipped and named.
