# Diagnosis format

The diagnosis is read by the user who will build the ticket. They know the ticket
already; its title usually says what it is about. They need two things from the
diagnosis: whether the ticket was understood (its intent), and what only the code can
say: why the bug happens, or what a feature is really missing and where it lands. So
the head states those first, and everything below it is the evidence and what was
decided.

A ticket may be wrong in details. The diagnosis does not grade the ticket: it shows
what changes the build, decides what the intent or the current behaviour settles, and
asks only the rest.

The diagnosis is written in the language of the conversation with the user. It goes
into the chat and, unchanged, into the diagnosis file (SKILL.md, step 5).

## Head

The head is a fenced `text` block. Its shape depends on the ticket kind.

**Bug:**

```text
PROJ-123 · Bug · <the ticket's title, verbatim>

Intent:           <one sentence in your own words: what is different once the ticket is done>
Cause:            <one or two sentences: why the bug happens, with file:line>
Verdict:          <is the fix clear?>
Judgement:        simple | questions needed
Checked against:  <branch> @ <short sha>
```

When the cause is not certain, `Cause candidates:` takes the place of `Cause:`, as a
list. Each candidate names its evidence and the check that would confirm or refute it:

```text
Cause candidates:
  1. <cause>, file:line. Decided by: <a test, a log, a question>
  2. …
```

**Feature:**

```text
PROJ-123 · Feature · <the ticket's title, verbatim>

Intent:           <one sentence in your own words: what is different once the ticket is done>
Gap:              <one sentence: what is really missing compared with the current state>
Touch points:
  - <package>: <file or area>, <what changes there>
  - …
  - Migration needed: yes | no
Verdict:          <is it clear what to build?>
Judgement:        simple | questions needed
Checked against:  <branch> @ <short sha>
```

`Judgement` is `questions needed` as soon as there is a numbered open question, a ❓ row
or a `Cause candidates:` list; otherwise `simple`.

## Findings

Every claim of step 1 of SKILL.md is checked. The findings show them in two parts.

**The table** holds the claims whose finding changes what gets built, or where:

```md
| # | Claim in the ticket | Finding | Evidence |
|---|---|---|---|
| 1 | <the claim, shortened> | ❌ <what is true instead>; changes <the place, size or touch point it moves> | `path/file.ts:88`, commit `abc1234` |
| 2 | <the claim> | ❓ <the decision it needs> | <what would check it>; question 1 |
```

- ❌: the code says otherwise, and that changes the change.
- ❓: the claim needs a decision that neither the ticket's intent nor the current
  behaviour settles; it has its numbered open question.
- For a bug, a step to reproduce, the observed or the expected behaviour that does not
  hold is a ❌ row.
- For a feature, an acceptance criterion that cannot be written as a test is a ❓ row
  when the intent does not say what it means; when the intent does, the reading goes
  under Decisions. A ticket without acceptance criteria gets the criteria the intent
  implies under Decisions.
- Evidence is a `file:line`, a commit, a merge request or a test result that you read
  yourself in this session.
- When no claim changes the build, the table is left out.

**The `Holds:` line** follows the table and names every other claim in a few words:

```md
Holds: <claim>; <claim>; <acceptance criterion, testable at path/file.ts>; …
```

A claim that does not hold but changes nothing appears nowhere: the intent, the gap
and the touch points are written as the code shows them.

## Below the findings

In this order, each under a bold lead-in:

1. **Decisions.** What you settled yourself, one line each with its basis: the current
   behaviour (`file:line`) or the ticket's intent. A question whose answer is "as
   today" or follows from the intent is a decision; so is a question whose
   recommendation would be what today's code does. Leave the part out when there is
   none.
2. **Open questions.** Numbered; only forks that the change itself opens and that
   neither the intent nor the current behaviour settles. When today's code meets the
   same case the same way, the fork exists without the change and is not listed. Each
   one states the case in plain words (which error, which data, passed from where to
   where), who can answer it, your recommendation with its reason, and what changes
   with the answer. A question from the ticket's own open section is listed when its
   answer changes the build. Leave the part out when there is none.
3. **Tests.** The unit specs that cover the code, with the baseline result of the run
   (`green`, `red: <failing test>`); a reproducing test, if one was written; the e2e specs
   that cover the flow, each with its command, marked `not run`.
4. **Approach.** At most three lines: where the change goes and what it does. Not a
   plan; the plan comes after the open questions are settled.

## Checklist

Before the diagnosis is shown, every line is true:

- The head starts with `Intent:`, then the cause (bug) or the gap and touch points
  (feature).
- `Cause:` holds only a cause that the evidence proves; anything less is under
  `Cause candidates:`.
- The table holds only ❌ and ❓ rows; every holding claim is in the `Holds:` line.
- Every ❌ row has evidence you read yourself and names what it changes; every ❓ row
  has its numbered question.
- Every open question is a fork the change opens, that neither the intent nor the
  current behaviour settles, and carries a recommendation that differs from what
  today's code does.
- `Checked against` names a branch and a sha.
- `Judgement` is `questions needed` when there is any open question, ❓ row or cause
  candidate.
