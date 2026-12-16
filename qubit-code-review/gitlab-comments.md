# GitLab comments

For a branch, MR or PR, every finding gets the comment a team member will post
on the MR: the finding's `gitlab` field (format in
[report-sections.md](report-sections.md)). The findings writer writes it in
step 6, from the settled finding in `findings.json`, after its severity is set.
Posting happens only when asked. The renderer puts the prefix of the comment
convention before the text (Prefix, below), so a reader sees at once what
holds the merge and what can be skipped.

## Prefix

The review decides severity and kind (SKILL.md §4); a comment convention
only marks them in the comment. A convention is a preset,
`comment-conventions/<name>.json`: for each allowed pair of severity and
kind, the prefix the renderer puts before the text, or none. Two presets
ship, `google` (the default) and `conventional-comments`. The profile names
one (`profile.py get commentConvention`), the orchestrator records it as
`meta.commentConvention` in `findings.json`, and without it the review uses
`google`. The comment text itself (its parts per kind, `Suggestion:` and
`Question:`, the brevity, the forbidden words) is the kind's, whatever
the convention (What it says, below).

The renderer writes a prefix as `**<prefix>:** ` before the text, and
nothing where the preset has none; Copy copies exactly that. The prefix is
the same in the English and the German comment. `text` never starts with a
prefix; `assemble.py` fails one that does. Every preset meets two rules,
which `assemble.py` checks before it builds the page:

1. It covers every allowed pair of severity and kind
   ([report-sections.md](report-sections.md), Kinds), and no other.
2. Blocking is recognisable: no blocking prefix equals a non-blocking one,
   and no prefix counts as a value of its own. A re-review takes the
   severity from `data.json` and reads the prefix only to see a severity
   changed by hand ([re-review.md](re-review.md)).

`google` is [Google's code review practice](https://google.github.io/eng-practices/review/reviewer/comments.html)
as it is: a comment without a prefix must be addressed, and only what may
be skipped is marked. The skill only maps its kinds onto Google's words,
since Google has no kinds.

| Severity | Kind | Prefix |
| --- | --- | --- |
| `blocking` | `problem`, `question` | none |
| `non-blocking` | `problem`, `question`, `improvement` | `Optional` |
| `non-blocking` | `nit` | `Nit` |
| `non-blocking` | `note` | `FYI` |

A Blocker carries no prefix: in a team without a convention every comment
is read as a Blocker already (every open thread holds the merge), so an
unmarked comment is read right. What such a team lacks is the signal for
what may be skipped, and that is where the prefix goes. The prefix alone
does not let a team merge with such threads open; that takes a team
agreement (the author may resolve `Optional:`, `Nit:` and `FYI:` threads
without a change, and the reviewer may approve with only those open), which
is the team's, not the skill's.

### conventional-comments

`conventional-comments` is for a team that uses
[Conventional Comments](https://conventionalcomments.org): the prefix is
`<label> (<decoration>)`, the kind maps to the label one to one and the
severity to the decoration.

| Kind | Label |
| --- | --- |
| `problem` | `issue` |
| `question` | `question` |
| `improvement` | `suggestion` |
| `nit` | `nitpick` |
| `note` | `note` |

| Severity | Decoration |
| --- | --- |
| `blocking` | `blocking` |
| `non-blocking` | `non-blocking` |

The decoration always stands, also where the label implies it (`nitpick`):
a bare label would not say whether it blocks, and rule 2 would fail. Labels
the convention offers that no kind maps to: `praise` (3.4 of the report says
what works well), `chore` and `todo` (a small necessary change, outside or
inside the change, is a `problem` or a `question`), `thought` (an
`improvement` or a `note`), and the extended `typo`, `polish` and `quibble`
(a `nit`).

## Where it goes

Read the anchor off the inflator-free diff in the scratchpad. A hunk header
`@@ -a,b +c,d @@` covers new-side lines c to c+d-1.

A comment's place is `path`, `startLine` and `endLine`, named as in SARIF's
`region`. `path` is the file's path from the repository root, as the diff
names it without `a/` or `b/` (the new path of a renamed file, the old path
of a deleted one).

| The line that causes the finding | `anchor` | Place |
| --- | --- | --- |
| an added line, or a context line inside a hunk | `line` | `path`, `startLine`: the new line |
| a removed line | `line`, `side: 'old'` | `path`, `startLine`: the old line |
| in a file of the diff, outside every hunk | `file` | `path`, `startLine`, the line also named in the text; the path must be in the diff (a renamed, binary or mode-only file counts, without `startLine`) |
| in a file outside the diff | `mr` | `path`, `startLine`; both texts name the place as `` `<file name>:<line>` `` in the paragraph after the core, since GitLab shows no file for a general comment |
| in no file (a missing test, a description that does not match the change) | `mr` | none |
| a finding with a matched MR thread (SKILL.md §4, step 5, Threads), whatever the line | `thread` | `note` (the thread's first note id, a number) and `discussion` (the thread's id); no `path`, no lines |

A finding matched to a thread answers in that thread: its first entry is the
`thread` one, never a new thread on the same point. A finding matched to
several threads answers in the one whose first note names its cause, the
others are named in its text. A finding that came from a thread
(`thread:<note id>`) answers in that thread too.

When the cause is a block of adjacent lines (a statement over several lines,
a condition, a function head), a `line` comment gets `endLine`: the last line
of the block, on the same side as `startLine`. The range stays tight around
the cause, and every line of it lies in one hunk, since GitLab selects only
shown lines. A second place in the same file is named in the text, not
covered by a longer range. The link opens `startLine`; the report names the
lines to select in GitLab ("select lines 11–13").

One entry per finding, on the line where the cause sits; two at most. The
second only for a second file of the diff that the author has to edit and
would not reach from the first comment. A finding that lists several small
places (stale docs, wrong names) is one list entry: one line per place, the
place in backticks and what is stale in a few words, no more, then the `Suggestion:`.
The line above the list is the core ("Three docs still name the removed
`foo`:").

When posting through the API (Posting, below): a context line needs both `old_line` and
`new_line` in the position; an added line needs only `new_line`.

## What it says

Every comment exists in English and German. The report shows the one that
matches the language switch, and Copy copies the one on screen: the team
discusses in both languages, the reviewer picks per thread. The findings
writer writes the English; the translator writes the German by the same
rules, brevity included, cutting German filler rather than dropping a
fact. The translator writes the German from the finding, with the English
comment as the template for its facts, not sentence by sentence: German word
order, no English technical idiom carried over word for word (a field that
"carries" a value "enthält" it, a "consumer" of a field is the code that
reads it), and the German gender of a loanword (das Literal, das Array).

The comment is generated, not written by the person who posts it, so it
describes and never speaks for anyone, in either language. Short, precise,
on point and neutral: the code is the subject of every sentence that
describes it ("`x` resets …", "The route responds …"; "`x` setzt … zurück",
"Die Route antwortet …"); the change a `nit` names, and the change after
`Suggestion:`, is an infinitive
("Read the limit from …"; DE "Das Limit aus … lesen"), never an address.
No word addresses the reader or includes the writer (the forbidden words in
"Check before publishing"). The renderer adds the prefix (Prefix, above);
`text` starts directly with the subject.

Every comment, of every kind, opens with its core (DE Kern): one sentence
that tells a reader who stops there what the comment is about and why it
matters, the effect before the mechanism and before the change. When
anything follows the core, a blank line separates it, so the core stands as
a paragraph of its own; a comment that is only its core is one paragraph.

The core answers what happens (what breaks, gets better, or depends on an
open point), to whom where it is not obvious (a feature, a user, stored data),
and when: its trigger, the situation in which it happens ("once a user
without `team` exists"). The trigger is never the cause. Everything else
follows in the next paragraph: why it happens (the cause, the change, the
mechanism), where (files, lines, functions), options, lists, the reference
to a thread reply, context clauses ("With X now …", "Since …") and what to
do. The core has no word limit; what keeps it short is what it leaves out,
so it never drops its trigger to save words.

A finding about a flaw that existed before the change (SKILL.md, Severity,
Belongs to the change) opens the paragraph after the core with one sentence
that says so and what the change does to it, before the cause: "This
existed before this merge request; the change now triggers it for …" (or
"makes it worse: …", "copies it to …", "leaves it in …, which the goal
… may cover"). The author sees at once that the
flaw is not their own, and what part of it is.

The kind decides what the core is and what follows:

| Kind | Core (first paragraph) | Then |
| --- | --- | --- |
| `problem` | what breaks, in the terms of the feature or the data a user sees, with its trigger | the finding, the effect, then `Suggestion:` when the fix is clear (the parts below) |
| `question` | what depends on the open point, as a statement, in the terms of the feature or the data a user sees, with its trigger ("The search skips every user without `team`.") | its basis: what in the code, the description or the ticket leaves the point open; then `Question:` and the question |
| `improvement` | what gets better, for a user, for the maintenance or for the operation ("One setting would tune the retry limit of every queue sender.") | what the code does today, then `Suggestion:` and the change |
| `nit` | the change, without the list of its places ("`cnt` → `count`.") | nothing, the places, or the rule it follows |
| `note` | the information, without an enumeration ("This release needs four settings before the first deploy.") | nothing, the enumeration, or its context ("The description lists it under 'Deploy'.") |

`Suggestion:` (DE `Vorschlag:`) stands in a `problem` and an `improvement`:
it marks the way out after the problem or after what the code does today.
It is a proposal the author may take or leave, and it stands only where the
fix is clear: one fix, or one of several the check recommends. A `problem`
whose fix is open ends with its finding: the review has too little context
to propose a way, and the author knows the code better.

`Question:` (DE `Frage:`) stands in a `question` and in the comment of an
`unchecked` finding, as their last paragraph, and nowhere else: it marks
what the review needs an answer to, because the material it read does not
settle whether there is a problem at all (an intent, a contradiction between
sources, a step outside the repository). A `question` is a possible problem
whose answer settles it or turns it into a problem; a `problem` is one the
code and the sources prove, whose fix the author picks. The core of either
is a statement, never the question: the reply in the thread answers the
last paragraph, so the question stands last.

No word limit, and no part is padded: every part is cut to its own core, as
the core is. It holds only what the author needs to understand the point
and act on it, each fact once. Out go filler words ("basically", "in this
case", "actually"; DE "eigentlich", "grundsätzlich", "in diesem Fall"), a
restatement of the core or of another part, hedges ("might potentially"),
and background that changes nothing for the author. What fits none of the
parts (a second cause, the weighing of options, the evidence path) stays on
the card in the report, whose details hold it.

A `problem` is these parts, in this order:

1. **Core** (DE Kern), a paragraph of its own, one short sentence: what
   breaks, named by the feature, the page or the data it touches (the
   search, a booking, a stored invoice), and the trigger under which it
   breaks ("The search stays incomplete once a user without `team`
   exists."). A reader who stops after it knows why the
   comment matters; the mechanism follows in the finding. The core keeps the
   finding's trigger and reaches no further than the finding (Check
   before publishing). For a non-blocking problem the trigger is when it
   starts to hurt: "Once `X` is enabled, …" (DE "Sobald `X` aktiv ist, …").
   With `triggers`, the core names what goes wrong in all of them and how
   many cases there are ("… in two cases."). An Architecture or Complexity
   finding without a concrete consequence leads with what the change makes
   harder ("Every new write path has to update `openSeats` too.").
   A `thread` comment's core is what still breaks, and the reply it
   answers opens the next paragraph; an `unchecked` one's core is the
   observed fact (both below).
2. **Finding** (DE Befund): what the commented code does and where that
   goes wrong, the identifier in backticks; where the cause lies in another
   file, that one place as `path:line`. When the cause is the shape of a
   key, field name or record, that shape in backticks (`<sessionId>:<itemId>`).
   An Architecture or Complexity finding (one with a `principle`) also says here
   why the code should be different. The reason is the concrete
   consequence: what goes wrong, gets harder or has to be kept in step
   ("…, so a changed `timezone` moves the openings but not the
   announcements"). The principles, by their acronym where one exists (DRY,
   KISS, YAGNI), else by the name a developer can look up, join that
   sentence at most as a short mention ("…, a second source next to
   `User.timezone` (single source of truth)", "… (DRY, KISS)"); they stand
   as the reason only when the finding has no concrete consequence. Never a
   sentence or paragraph of its own, never a label per clause: a principle
   standing apart reads as a slogan, and one that carries the argument
   reads as dogma.
   A finding with `before` ends this part with one sentence on when the
   target branch already gave the wrong result ("On the target branch this
   already happened with `LANG=en`."; DE "Auf dem Zielbranch trat das
   bereits mit `LANG=en` auf."), so the author sees that the fix covers those cases too.
3. **Effect** (DE Folge), one sentence, in the finding's paragraph: the
   concrete case in which it goes wrong and what the code then does (the
   error, the response, the written data). It does not repeat the core:
   the core says what breaks for the feature, the effect how.
   A finding with `triggers` (two or more) has a list here instead: a blank
   line, then one line per trigger, each starting with "- ", the case and
   its wrong result in one or two short sentences, the worst first, three
   at most. Further triggers stay in the report.
4. A blank line, then **`Suggestion:`** (DE **`Vorschlag:`**) and the change as a
   short hint: what to change and where, the code in backticks. A finding
   with `removes` says what its change also removes, in plain words ("this
   also removes both daylight-saving errors of the planned timer"); a
   finding another one removes names that change as the alternative ("the
   error disappears when the planned timer is replaced by the 30 s
   `setInterval`"). Never a finding id, never "see the other comment": the
   author reads each comment alone. The change is a sentence, or a plain
   example code block (```` ```ts ````) the author checks and adapts. A GitLab
   `suggestion` block, which the author can apply with one click, only when
   the change is tiny and certain and only rewords the commented lines (a
   comment, docs, a string, a `nit`) and replaces them exactly; on a
   range it holds every line from `startLine` to `endLine`. A change to code
   logic is never a `suggestion` block.
   A finding with `fixLeaves` adds one sentence after the suggestion: the
   cases the change leaves ("The login page keeps the browser language.").
   A finding with `options` suggests the first of them, the one the check
   recommends, and may give its reason in one sentence ("Suggestion: give
   the pick its own cookie name, which also covers returning visitors.");
   the other options stay on the card. A finding with `fixOpen` has no
   part 4: the comment ends with its finding, and a fact any fix has to
   keep may close the finding as a fact, never as a proposal ("The load
   balancer also calls `/status`, without a token."). A `problem`
   never has `Question:`: the problem is proven, only the way out is open,
   and the author picks it.

The comment uses the author's words, so the author understands it without
the report. Every noun that names a thing of the code or the domain is one
of these:

- an identifier from the code, in backticks;
- a term from the glossary of the package (`CONTEXT.md`, copied to
  `inputs/sources/glossary/`); a German comment uses the German word the
  glossary gives for it, else a plain German word for the same thing;
- a plain word for a general thing (calendar, customer, request, field);
- for the person who uses what the subject changes, "a user" or "the user"
  (DE "ein User", "der User"), never a collective word such as "staff"
  or "Personal"; another role in the same text keeps its own name (a
  customer);
- a value chosen only to illustrate (a date, a name, a number that the code
  does not contain) is marked as an example: "e.g. 01.01.2027" (DE "z. B.
  01.01.2027"); a value the code holds stands without it;
- a key combination names every platform the code binds ("Ctrl+Z / Cmd+Z",
  DE "Strg+Z / Cmd+Z"), or the action itself ("undoes once");
- in the finding part of an Architecture or Complexity comment, the names in the
  finding's `principle`, by acronym where one exists (DRY, KISS, YAGNI),
  else as a developer looks it up (single source of truth, dependency
  inversion, an ADR by its title); a German comment keeps the name German
  developers use, often the English one.

Where the finding's text uses a word that is none of these, such as a word
pair the review formed by putting a flavor, package or module name in front
of a general noun, the comment uses the identifier or the glossary term that
word stands for.

The comment stands without the report. A general word that names one
specific thing (the formula, the page, the group, the row) names that thing
at its first mention: its identifier or its value in backticks, or its UI
label in quotes. The author reads the comment beside the code, not beside
the report, so a thing only the report introduced has no referent there.

```text
Unclear: `Row.type` becomes `string`, so the row can carry its formula.
Clear:   `Row.type` becomes `string`, so the row 'Total' can store its formula `a + b - c` there.
```

Each sentence carries one statement, with no semicolon chains. The comment
names one cause. With one trigger it names that trigger's worst effect.
With two or more `triggers` it lists them, since together they show why the
suggested change is the right one: with one trigger named, the author can
fix that case and close the thread. The trigger lines count towards the 100
words. Further callers, numbers, second effects of one trigger and
alternatives stay in the report. Every identifier and path in
backticks. The comment of a finding no investigator could settle
(`unchecked`) asks instead of stating: its core is the observed fact, in the
terms of the feature where it can be, then after a blank line `Question:`
(DE `Frage:`) and one question, whatever its kind; its kind and severity,
and so its prefix, stay as decided.

A finding with `tickets` gets a ticket line as the comment's last line,
which the renderer appends; the writer never writes it. On a `note` it
reads `Ticket: <keys>`; on any other kind `Ticket: <key> also names this:
does this MR close it?` (DE `Ticket: <key> nennt das ebenfalls: schließt
dieser MR es?`), so the author says whether the ticket can be closed
([report-sections.md](report-sections.md), `tickets`).

A `thread` comment answers a discussion the author already read. It keeps
the parts of its kind. Its core says what still breaks or stays open, like
any core, without the reply ("A refresh from a session before the deploy
still gets 403.", DE "Ein Refresh aus einer Sitzung vor dem Deploy bekommt
weiterhin 403."). The next paragraph opens with the reply it answers, in a
few words and in the author's own terms ("The fix returns 401 now, but …",
DE "Der Fix antwortet jetzt mit 401, aber …"). Then it says only what the reply
leaves: for LEAVES the case that still goes wrong and its effect, for
DECISION why the stated reason does not settle the point (the rule it meets,
the concrete consequence). It never repeats the thread's first note, and
never judges the reply ("wrong", "incomplete"): the code stays the subject.

## Example

The examples show the `google` prefix (Prefix, above). A blocking
`problem`, posted without a prefix, the text alone:

```text
The queue stops sending once a target server stays unreachable.

`retryCount` is reset to `0` in the `catch` instead of incremented. For an unreachable server the loop in `sendWithRetry` never ends and holds every later message.

Suggestion: increment `retryCount` in the `catch` and stop at `MAX_RETRIES`.
```

```text
Die Queue sendet nicht mehr, sobald ein Zielserver dauerhaft nicht erreichbar ist.

`retryCount` wird im `catch` auf `0` gesetzt statt erhöht. Bei einem nicht erreichbaren Server endet die Schleife in `sendWithRetry` nie und hält jede spätere Nachricht auf.

Vorschlag: `retryCount` im `catch` erhöhen und ab `MAX_RETRIES` abbrechen.
```

A blocking Complexity `problem` with two `triggers` and a `principle`; the core
names what goes wrong in both cases, the principle is the reason inside the
finding's first sentence:

```text
The free seats shown for a course drift from its bookings in two cases.

`openSeats` is stored as `capacity - booked`, a derived value kept beside the bookings against the single source of truth, so every write path has to keep it in step.

- A booking cancelled by the payment provider is removed without a write to `openSeats`. The course shows one seat too few.
- Two bookings at the same moment both read the old value. The course is overbooked.

Suggestion: drop `openSeats` and count the bookings of the course when it is read.
```

```text
Die freien Plätze eines Kurses weichen in zwei Fällen von seinen Buchungen ab.

`openSeats` wird als `capacity - booked` gespeichert, ein abgeleiteter Wert neben den Buchungen entgegen der Single Source of Truth, den jeder Schreibpfad nachziehen muss.

- Eine vom Zahlungsanbieter stornierte Buchung wird ohne Schreiben in `openSeats` entfernt. Der Kurs zeigt einen Platz zu wenig.
- Zwei gleichzeitige Buchungen lesen beide den alten Wert. Der Kurs ist überbucht.

Vorschlag: `openSeats` entfernen und die Buchungen des Kurses beim Lesen zählen.
```

A blocking `question`, posted without a prefix; the core says what depends
on the open point, the question stands last:

```text
The search leaves out every user without `team`.

`isValidUser` now requires `team`, while the description names only the new filter.

Question: is the search meant to skip users without `team`?
```

```text
Die Suche lässt jeden User ohne `team` aus.

`isValidUser` verlangt jetzt `team`, die Beschreibung nennt nur den neuen Filter.

Frage: Soll die Suche User ohne `team` auslassen?
```

A non-blocking `improvement`, posted as `**Optional:** ` and the text; the
core is what gets better, then what the code does today, then the change:

```text
One setting would tune the retry limit of every queue sender.

`sendWithRetry` uses the literal `3`, while the queue's other senders read `config.maxRetries`.

Suggestion: read the limit in `sendWithRetry` from `config.maxRetries`.
```

```text
Eine Einstellung würde das Retry-Limit aller Sender der Queue steuern.

`sendWithRetry` nutzt das Literal `3`, die anderen Sender der Queue lesen `config.maxRetries`.

Vorschlag: das Limit in `sendWithRetry` aus `config.maxRetries` lesen.
```

A non-blocking `note` with context, posted as `**FYI:** ` and the text:

```text
This release needs Redis 7.2.

The description lists it under "Deploy".
```

```text
Dieses Release braucht Redis 7.2.

Die Beschreibung nennt es unter "Deploy".
```

A non-blocking `nit` on a comment line, posted as `**Nit:** ` and the text; a
tiny and certain rewording, so a GitLab `suggestion` block:

````text
The comment names the old limit.

```suggestion
// retries up to MAX_RETRIES times, then gives up
```
````

## Check before publishing

`assemble.py` checks the mechanical rules and fails the report: `line` and
`file` anchors inside the diff, a range in one hunk with `endLine` after
`startLine` and on a `line` comment only, the place fields each anchor needs, at most two entries,
forbidden words, finding ids and tool names. For a finding with `triggers`,
each language has one "- " line per trigger, three at most. No text starts with a prefix
(`**…:**`). Every comment opens with its core: the first paragraph (for a
list of places, its first line) is one sentence, and no list. A `problem`,
an `improvement` or a `question` has at least two paragraphs before its
`Suggestion:` or `Question:` paragraph (the core, then the finding, what the
code does today or the basis), a list of places and an `unchecked` finding
excepted. `Suggestion:` (DE `Vorschlag:`) stands only in a `problem` or an
`improvement`, and every `improvement` has it, and every `problem` except
one with `fixOpen`, which has none. `Question:` (DE `Frage:`) stands only in
a `question` and an `unchecked` finding, each of which ends with a paragraph
that starts with it, and their core is no question (it does not end in "?"). The comment of a finding whose
`proof` is not `reproduced` uses "reproduce" in no form, in either language,
unless negated in the same clause or as an instruction ("how to reproduce",
"zum Reproduzieren"): the word names only a run that showed the wrong
result ([report-sections.md](report-sections.md), Findings 3.2, Evidence). With GitLab comments, `notes.coldRead`
records the cold read (below), its counts adding up. The forbidden words, as whole
words:

- English: `you`, `your`, `yours`, `I`, `we`, `our`, `ours`, `us` (not
  followed by a hyphen or a digit, so `us-east-1` passes), `let's` (also with a curly apostrophe), `please`.
- German: `du`, `dich`, `dir`, `ich`, `wir`, `uns`, `euch`, `euer`, `bitte`;
  `dein`, `deine`, `deinem`, `deinen`, `deiner`, `deines`; `unser` with the
  same endings; `eure`, `eurem`, `euren`, `eurer`, `eures`; and the formal `Sie`, `Ihr…`, `Ihnen`, which
  count only capitalised. A sentence-initial `Sie` or `Ihr…` (at the start, or
  after a full stop, an exclamation or question mark, or a colon) passes, since it may mean "it" or "its"; `Ihnen` always fails; a lowercase `ihr` passes.

The writer still checks the facts:

- Every `line` anchor lies inside a hunk of the diff, a range in one hunk.
- Every noun that names a thing of the code or the domain is an identifier,
  a glossary term or a plain word (What it says).
- A general word that names one specific thing names it at its first
  mention (What it says).
- The text reads as the finding's `trigger`, `impact`, `cause`, `principle`
  and `fix` cut to their core, with the same facts and no new ones; no part
  of a trigger is dropped from a case and none is added, and no word such as "every" or
  "all" and no general term ("the browser language") reaches further than
  in the finding ("an English browser"); the core says what happens, to
  whom and when, never why, where, which options or what to do, and keeps
  the finding's trigger; a finding with a
  `principle` names it inside its finding part as the reason, never in a
  sentence of its own; one without names none.
- No value from a secret file, no finding id, no reviewer or tool name.
- Both languages say the same, and neither contains a forbidden word from
  the list above.

## Cold read

The writer and the translator know the report, so neither notices a word
that only the report explains, and a check by its own author never does.
Before `assemble.py`, one reader without the report
reads every comment as the author will: beside the code at its place,
without the finding. It also reads every card as a reader of the report sees
it before opening any details: the title and the core of each part
([report-sections.md](report-sections.md), Findings 3.2); the comment
part's core is the comments it reads anyway, so a card shows its comment
text only when it has no GitLab comments. Brief: [tooling.md](tooling.md), Claude subagents,
Cold reader.

- **Input.** `python3 <skill dir>/cold_read_input.py "$SP/report" <worktree>`
  writes `$SP/state/cold-read-input-en.md`: per comment a neutral label
  (`C1`, `C2`, … in list order, no finding id, no severity), its place, the
  code around it (12 lines before and after, the commented lines marked; a
  removed line from the old side of the diff; an `mr` comment without a path
  gets the MR title and description from `inputs/sources/mr-description.md`
  when it exists) and the English text; then per card a label (`K1`, `K2`,
  …) with its title and each part's label and core. It also writes
  `$SP/state/cold-read-labels.json`, which maps each label to its finding;
  the reader never gets it. The German packet, `cold-read-input-de.md`,
  comes from the same script with `--de`, and only once the reader's English
  notes (`$SP/state/cold-read-en.md`) exist: the reader paraphrases every
  English comment before it sees a German one, so a gap in one language is
  never filled from the other.
- **Timing.** The English part does not wait for the German: the reader
  starts on the English packet when the findings writer is back, in the
  same turn as the findings translator, and stops after its English notes.
  Once that translator is back too, the orchestrator builds the German
  packet and resumes the same reader for the German and the comparison;
  the English items go to the findings writer in that turn. The packets are
  files the script writes once, so a translator or writer editing
  `data.json` afterwards never changes what the reader reads.
- **What the reader names**, per label and language: the claim in its own
  words; `ref`, a word whose referent it finds neither in the comment nor in
  the code shown (the name of a design principle, pattern or ADR is no
  `ref`: a developer looks it up, the code never shows it), or a pronoun or
  demonstrative ("it", "this method") that two things of the comment fit;
  `core`, a first paragraph that is not the comment's point: for a comment
  with a `Suggestion:` paragraph, or one that describes a fault without
  one, it does not say what breaks
  or gets better for a feature, the data a user sees or the maintenance,
  and under which trigger; for a comment with a `Question:` paragraph, it
  does not state what depends on the open point, or it asks the question
  itself instead of stating; for any other comment (a change or a piece of
  information, whose reason may follow in the next paragraph), the point
  comes only later (it explains the mechanism instead, names only an
  identifier, or the point comes later); also a first paragraph that
  carries more than what happens, to whom and when: a cause or mechanism,
  a place, options, a list, the reference to a thread reply, a context
  clause or the fix; for a card, `core` is a part whose core holds what
  belongs to another part or its details (the example in the reason, a
  place, a list, options, the cause in the code), or a title and cores that
  together do not say what the mechanism is, what happens with which
  values, why it counts, how it is proven and what the fix costs (a card
  gets no `ref`: it is read without the code its details cite); `excess`, in a
  comment, a word, clause or sentence the comment loses nothing without: a
  filler word, a restatement of the core or of another part, a hedge,
  background that changes nothing for the author, or a part that carries
  more than its role (a second cause, weighed options, an evidence path);
  `calque`, German only, a sentence that reads as translated
  (an English idiom word for word, a wrong gender, English word order), with
  an idiomatic rewrite. Then, per label, `mismatch`: a difference between the
  English and the German claim. A label without an item is `ok`.
- **Routing.** The orchestrator maps the labels to findings with the labels
  file. A `ref`, a `core` or an `excess` in the English goes to the findings
  writer as soon as the English notes and the findings translator are back;
  one in the German only and every `calque` go to the translator, in one run
  with the `TODO-DE` the writer's fixes left; a `mismatch` goes to
  the writer when the English is wrong, else to the translator. A changed
  English text then goes to the translator with its German set to `TODO-DE`,
  as for any fix ([tooling.md](tooling.md), Translators). The orchestrator
  never fixes a comment in place.
- **Second round, the last before the publish.** The comments these fixes
  changed get one more cold read: `cold_read_input.py "$SP/report"
  <worktree> --name cold-read-2 --since cold-read` takes only the comments
  and cards whose visible text changed since the first round. What that
  round names is fixed or left; there is no third round before the publish.
- **After the publish.** A comment or card whose visible text changes after
  the first publish (a fix, a new proof, a merge) gets one cold read of its
  own before the republish: `cold_read_input.py "$SP/report" <worktree>
  --name cold-read-p<n> --since published` takes only the texts changed
  since the last publish (`assemble.py --mark-published` records them once
  every findings file of the publish folder is recorded as sent), in both
  languages, one run of steps 1 to 3. What it names is fixed or left as in
  the second round. `assemble.py` fails a comment or card whose visible
  text differs from the published one while no entry of
  `notes.coldReadAfterPublish` names its finding. A report published before that record existed
  has none: its first read after the publish takes every text (no
  `--since`), and the republish records them.
- **Record.** `notes.coldRead` in `findings.json`, both rounds together:
  `{"comments": <n>, "cards": <n>, "rounds": 1 | 2, "items": {"ref": <n>, "core": <n>, "excess": <n>,
  "calque": <n>, "mismatch": <n>}, "fixed": <n>, "left": ["F<n> <type>: <reason>"]}`.
  `comments` is the number of comments in `data.json`, `cards` the number of
  cards, all of them read, until the first publish; after it both stay as
  read, and a comment or card withdrawn or added later changes neither;
  `fixed` plus the entries of `left` is the sum of `items`. The method
  section names it ([report-sections.md](report-sections.md), 4.2).
  `assemble.py` fails a report with GitLab comments without it, unless the
  report was published before the cold read existed. Each read after the
  publish adds an entry to `notes.coldReadAfterPublish`: `{"findings":
  ["F<n>"], "items": {…}, "fixed": <n>, "left": ["F<n> <type>: <reason>"]}`,
  `findings` the findings whose texts it read, the same sum, and the method
  section names each; `notes.coldRead` keeps the rounds before the first
  publish.

## Posting (only when asked)

The skill posts nothing on its own; a team member copies the comments from
the report. When the user explicitly asks to post them through the API, each
comment becomes a draft of the user's pending review, never a note:
GitLab shows a draft to its writer only, and the user's Submit review in
GitLab publishes all drafts at once (Handing the review to the user,
below), so the author gets one notification for the review instead of one
per comment. The skill never posts a comment, a reply or a summary as a
note, and never publishes the drafts.

Read the MR's head right before the first draft (`glab mr view <n> -F json`, field
`sha`) and compare it with the reviewed sha (`meta.state`). A different head
adds nothing: tell the user both shas and let them choose between
reviewing the new commits first and drafting anyway, since a comment on a
moved MR can land on the wrong line or on code that is gone. The same head:
add each comment once as a draft (`POST …/merge_requests/<n>/draft_notes`
with `note` and `position`, the profile's Drafts calls), at its anchor, in
the language the user names, with the prefix the run's preset gives (Prefix,
above), so a drafted comment equals what Copy copies. The position takes
`base_sha`, `start_sha` and `head_sha` from the MR's `diff_refs`. A context
line needs `old_line` and `new_line`: GitLab accepts a draft without
`old_line`, but the bulk publish then fails and drops it. A
comment with `endLine` gets a `line_range` with `start` and `end` in its
position, each with its `line_code`, `type` (`new`, or `old` for removed
lines) and line numbers. A `thread` comment is a draft reply to its
discussion (`in_reply_to_discussion_id`); a
resolved discussion is reopened only when the user asks for it. After the
last draft, the run ends with the reminder (Handing the review to the
user, below).

## Review summary

The text that closes a review: in the report under the verdict and again as
the last box of 3.5. The user writes the summary in GitLab's dialog; the
reminder in the chat holds none (Handing the review to the user, below).
A status line, then a legend: one line per mark the comments use, with what
it means. No team needs to know the convention to read the comments, and
nothing else is said: no instruction to the author, no first person, no
count (a count is wrong as soon as the first thread is answered, and GitLab
shows the open threads itself).

| Comments | Status line (EN) | Status line (DE) |
| --- | --- | --- |
| none | **Approved.** | **Approved.** |
| non-blocking only | **Approved with comments.** | **Approved mit Kommentaren.** |
| blocking | **Not approved.** | **Nicht approved.** |

Without comments the status line stands alone. Otherwise a blank line and
the legend follow, in `google` for example:

```text
**Not approved.**

- Unmarked: blocks the approval.
- **Optional:** a problem, question or suggestion; does not block the approval.
- **Nit:** a detail of naming or wording; does not block the approval.
- **FYI:** information; nothing to change.
```

- The legend lists each mark once, blocking ones first, then in the
  preset's order, and only the marks the comments use. A mark's meaning
  comes from the preset's `legend` (EN, DE), the missing prefix as
  "Unmarked" / "Ohne Markierung"; `assemble.py` fails a preset without a
  meaning for a prefix it uses.
- In the report, the comments are the findings.
  The report adds "What works well:" with the 3.4 points.
  `assemble.py` builds the report's boxes (`review_summary`).


## Handing the review to the user

The user submits every review in GitLab, a first review or a re-review,
approving or not, so every review closes the same way and the author gets
one round with GitLab's own "approved" or "changes requested"
notification. The skill publishes, approves and requests changes on no
MR, with one exception: a re-review with a ✅ verdict and nothing left to
publish approves when the user's answer says so ([re-review.md](re-review.md)
§6, Approve). After its last draft, a review (Posting, above) and a re-review
([re-review.md](re-review.md) §6) read the MR again and end with the
reminder; the ticket and the Slack request follow after the user's click,
with `/qubit-code-review hand-back` ([hand-back.md](hand-back.md)).

- **Drafts.** The user's pending drafts on the MR (the profile's Drafts
  calls): note text, position or `discussion_id`, `resolve_discussion`.
  Each draft the run just added is there once with its text; a missing one
  is named in the reminder with its finding.
- **Open threads.** Every discussion of the MR, every page, as re-review.md
  §2 Threads: the user's resolvable threads that are unresolved or were
  resolved by someone else (an author's resolve does not settle a comment of
  the user). A thread whose draft reply resolves it (`resolve_discussion`)
  is not open, nor is one resolved by someone else that the
  `rereview-<sha>.json` at the current head records as `FIXED` or `ANSWER
  HOLDS`: the re-review settled it for the user. A note that starts with a
  summary head (Review summary, above) in either language ("**Approved",
  "**Not approved.**", "**Nicht approved.**") is an earlier summary, never
  a comment.
- **Comments.** Each new draft (one without `discussion_id`) and each open
  thread is one comment; a draft reply belongs to its thread and adds no
  comment. Its severity and its mark come from its first note's prefix
  through the run's preset (Prefix, above). The prefix is read at the start
  of the note, bold or not, case ignored (`**Nit:**`, `Nit:`); in `google`,
  a note without a known non-blocking prefix (`Optional:`, `Nit:`, `FYI:`)
  is blocking.
- **Not posted.** Each blocking finding of the run's `data.json` that no
  draft and no thread of the user matches, resolved threads included,
  matched as re-review.md §3 matches threads (by place, then by text). It
  is named, never counted: to hold the merge for it, the user drafts its
  comment first.
- **Approval.** The review approves when no comment is blocking.

The reminder is the last thing in the chat, after the report link when
both fall in one response, in the block of [SKILL.md](SKILL.md) §5 (The
block), so it cannot be missed. It is a reminder, not a manual: the user
knows GitLab's dialog, so it names the click, nothing
more. It holds no summary: copied from a terminal, it brings the
terminal's leading spaces, so the user writes it in the dialog. "Comment" in the dialog counts as not approved at `hand-back`.

```
════════════════════════════════════════════════════════════
┃ In GitLab: Submit review → Approve | Request changes
┃ <MR link>
┃ <n> drafts · <n> open threads · blocking: <n>
┃ Not posted: F5 (blocking)
┃ Missing drafts: F3
┃
┃ Then `/qubit-code-review hand-back< MR>`
════════════════════════════════════════════════════════════
```

- Every line says what the user does, or what they need to know to do
  it; no heading. The click comes first, naming where it happens, then
  the link it happens at.
- The counts line only when one of the counts is not 0; "Not posted" and
  "Missing drafts" only when not empty.
- The command without the MR when the session runs in the review worktree
  of the MR: `hand-back` finds it from the worktree's runs (re-review.md
  §1), so the user types the short command instead of copying it from the
  terminal. Elsewhere it names the MR's number.

On the user's own MR there is no approval and nothing to hand back: the
reminder holds `In GitLab: Submit review → Submit`, the link and the
counts.
