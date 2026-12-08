# Overview format

The overview is read by the user who will build the ticket. The ticket is the starting
point, not something to check: the overview gives the picture of what has to be done,
in core sentences. It states the goal, the key points of how the ticket is understood,
and the plan at a high level, and it ends with what is still open. For a small ticket
it says everything, and no detailed plan follows (SKILL.md, step 7).

The overview is written in the language of the conversation with the user, labels
included. German: `Checked against` → `Stand`, `Goal` → `Ziel`, `Key points` →
`Kernpunkte`, `Secure` → `Absichern`, `Open` → `Offen`, `Why` → `Warum`, `Question
for <who>` → `Frage an <wer>` (`Frage an dich` when the user can answer),
`Recommendation` → `Empfehlung`, `Answer` → `Antwort`, `depends on` → `hängt an`, `Unlike the ticket` →
`Anders als im Ticket`, `green` → `grün`, `not run` → `nicht ausgeführt`. It goes into
the chat and, unchanged, into the overview file (SKILL.md, step 5); only the file
starts with the marker line `<!-- qubit-ticket-start <KEY> -->`, and only the file
records the answers later (Answered).

## Shape

```md
**<KEY> · <Bug | Feature> · <the ticket's title, verbatim>** · Checked against: `<branch> @ <short sha>`

**Goal:** <what is different once the ticket is done>

**Key points**
- <how the ticket is understood, what is clear>
- …

**Plan**
1. <a step, naming the package or area it touches>
2. …
3. Secure: <the unit specs with their baseline result, the e2e specs marked not run>

**Open**

❓ **1. <core sentence: the problem>**
- **Why:** <the background: the case in plain words and what it changes in the plan>
- **Question for <who can answer>:** <the explicit question>
- **Recommendation:** <your answer and its reason>
```

## Sentences

- The goal, every key point, every plan step and every core sentence is one sentence. A
  second only when one cannot carry it.
- **Why** is one or two sentences. The question is one sentence that ends with `?`. The
  recommendation is one sentence.
- One thought per sentence: a semicolon, a dash, an "and" or a comma never joins two
  thoughts into one sentence. A reason ("because …") belongs to its thought, and so
  does naming the candidates of an unproven cause.
- Abstract: what and where, not how. File lists, line numbers, field lists and
  commands belong in the detailed plan.

## Key points

What the plan rests on, typically three to seven:

- how the ticket is read, when its wording leaves room;
- what already exists and what is really missing;
- for a bug, its cause with `file:line`; a cause that is not proven is not a key point
  but an item under Open;
- a decision that the ticket's intent or the current behaviour settles, with that
  basis in a few words. A question whose answer is "as today", or whose recommendation
  would be what today's code does, is such a decision;
- what the ticket takes for granted but today's code does not do, or a statement about
  today's state or a cause that does not hold, when it changes the plan: it starts with
  "Unlike the ticket" and carries `file:line`. These are often the most important
  findings, so they stay key points even when they shape one step only;
- a risk the plan accepts, saying what is not verified about it.

When more than seven qualify, keep those that shape the most plan steps and merge or
leave out the rest. A ticket statement that holds, or that does not hold but changes
nothing, appears nowhere; so does a decision that changes nothing in the plan. A
decision that shapes one step only goes into that step. Evidence (`file:line`) appears
only for a bug's cause, a key point that starts with "Unlike the ticket", and the cause
candidates under Open.

## Plan

The steps in build order, each one sentence that names the package or area it touches.
Changes in the same package that belong together share a step, which names what they
achieve, not each change: "api-server stores the second message and keeps the order
stable", not the list of routes, fields and services. The full list belongs in the
detailed plan. A plan of more than seven steps, `Secure:` included, is too detailed;
merge steps. A migration is a step of its own. A step that depends on an open fork
builds the recommended answer, a step that applies to one cause candidate only names it
("If A: …"), and either ends with `(depends on ❓ <n>)`. The last step is `Secure:`, the
one sentence that may hold two parts joined by a semicolon: the unit specs by package
with their baseline (`green`, `red: <failing test>`), a reproducing test if one was
written, and the e2e specs by short name, marked `not run`. Unit spec files and commands
belong in the detailed plan.

## Open

The overview ends with everything the user must settle before the plan is complete, so
the user finds all of it in one place. An item is:

- a fork that the change itself opens and that neither the intent nor the current
  behaviour settles. When today's code meets the same case the same way, the fork
  exists without the change and is not listed. A question from the ticket's own open
  section is listed when its answer changes the plan;
- a cause that is not proven: the candidates go into one item. The core sentence names
  the candidates in words, Why gives their evidence (`file:line`), and the question
  names the check or the answer that decides.

Each item follows the shape above:

- It starts with ❓ and its number. Nothing else in the overview starts with ❓.
- The core sentence states the problem: what collides, what is missing or what is
  unclear. It is never phrased as a question, carries no `file:line`, and is
  understandable without the lines below it.
- The question names who can answer it: the user, the ticket author or another role,
  never a guessed person.
- For a fork, the recommendation differs from what today's code does; otherwise the
  item is a key point. For an unproven cause, it names the check to run first and why.

When nothing is open, the part is left out and the overview ends with the plan. Nothing
follows Open.

## Answered

Once the user answers an item (SKILL.md, step 6), the overview file records it: the
item's ❓ becomes ✅, and one line follows its recommendation:

```md
- **Answer:** <the decision, in one sentence>
```

A key point or plan step the answer settles changes to match, and its
`(depends on ❓ <n>)` goes.

## Checklist

Before the overview is shown, every line is true:

- It has the title line with branch and sha, the goal, the key points and the plan, in
  this order, and Open last when anything is open.
- The goal, every key point, every plan step and every core sentence is one sentence,
  two only where one cannot carry it; no sentence joins two thoughts.
- No key point repeats a ticket statement that holds; `file:line` appears only for a
  bug's cause, an "Unlike the ticket" key point and the cause candidates under Open.
- A bug's cause is a key point only when the evidence proves it; otherwise it is an
  item under Open.
- The plan has at most seven steps, each naming what it achieves; the last is
  `Secure:`, with the baseline of the unit specs by package and no unit spec file or
  command.
- Every item under Open starts with ❓, its core sentence states the problem, carries
  no `file:line` and does not end with `?`, and it has a Why of at most two sentences,
  one question ending with `?` that names who can answer it, and a recommendation of
  one sentence.
