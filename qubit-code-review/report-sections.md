# Review sections of the report

The report is built from [review-report-template.html](review-report-template.html)
in this folder. It embeds the `qubit-explanation-page` skeleton (tokens, both themes, the
top bar with the expand-all button and the language switch, the paragraph
disclosures, root-attribute visibility, print rules) and adds the review
components. The embedded parts are a copy: a change to the skeleton's top
bar, scripts, disclosure or visibility CSS is made in the template too.
`SkeletonSyncTest` holds the two in step: the top bar's buttons and their
labels, the language visibility, the `details.pt` and button CSS, the
counter, table-of-contents, reduced-motion and print CSS,
`overflow-anchor`, the scroll spy, the expand-all script and the switch
script; the template's tokens hold every skeleton token with the same value
and add the review's own colours. Allowed
to differ: `keyOf`, `notePlace` and `restorePlace`, and the template's own
`LABELS` selector, with which the template also keeps the reader's place on
finding cards and their parts. The cards render after the expand-all
script binds its disclosures, so the template calls `syncToggle()` itself
when a card disclosure opens or closes and after every render, and a filter
that renders the cards again while every disclosure is open opens theirs
too.
`assemble.py` fills it: `{{name}}` placeholders and the stats from
`findings.json`, each `<!-- slot:name -->` block from `$SP/report/name.html`,
the data slot from `data.json` (parsed, checked, and written into the report as
that checked array), the aspect chips and the table of contents from the
content. The placeholder content inside a slot shows the writer the expected
shape; where it and this file differ, this file wins.

## Explanation fragments

The explanation writer returns three fragments; the template owns every
`<section>` and every `<h2>` (section 2's heading per `meta.subjectType`
included), and `assemble.py` fails on any other shape:

| Fragment | Holds | Never |
| --- | --- | --- |
| `background.html` | `.subsec` blocks only: `#today` (1.1) first, then one per general concept | a `<section>`, an `<h2>` |
| `subject.html` | `#goal`, `#approach`, `#topics`, `#flow`, then one `.subsec` per concept the subject introduces; `#topics` links each topic of `findings.json` `topics` once, in its order (`href="#topic-<id>"`) | a `<section>`, an `<h2>` |
| `glossary.html` | the `dl` pair only | a `<section>`, an `<h2>` |

Each `.subsec` is `<div id="…" class="subsec">` with an `<h3>` as its first
element; the table of contents lists every `.subsec`, and under the
findings their topic groups (unnumbered), after one unnumbered
first entry, Overview / Überblick, that jumps to the top of the page (title,
header rows, verdict, stats); the footer has no entry. There are no reading
levels: the text is visible paragraphs, and a paragraph may carry its own
details, one level deep, never nested, as in `qubit-explanation-page`
("Paragraphs and details"): `<details class="pt"><summary><span
data-lang="en" class="ptxt">…</span><span data-lang="de"
class="ptxt">…</span><span class="chev" aria-hidden="true"></span></summary><div
class="more-body">EN/DE pairs</div></details>`. The paragraph itself is the
summary, with no label; a `.ptxt` may be a `div` when the paragraph holds a
list. The writer decides which paragraph gets details. A `data-level` block
fails. Every text sits in a `data-lang` block (diagrams and code are
language-neutral). The visible text is exact and readable and names no
`file:line`; each visible paragraph is the core of its point in one
sentence; a second sentence only when that point does not fit readably into one, splitting it and adding nothing new; never a third, which a reader skips or which is a second point; its
details explain that core further, never a point of their own. No word
limit: what keeps a paragraph short is what it leaves to its details. A
sequence is a numbered list,
parallel items a bulleted list. Figures and tables carry the explanation:
wherever content has a structure (a before and after, parts and their
responsibilities, options and their properties, cases and their results,
values), sections 1 and 2 show it as a table or a figure in the visible text
instead of prose, never in a summary or a `.more-body`. Every subsection
cites its source (`file:line` in its details, a link or a `<cite>`); the
details of one paragraph name at most three `file:line`, one point per
paragraph. Every id is unique in the report, marker ids per
figure copy.
The ids `F<n>` and `glc-F<n>` are reserved for the cards and the GitLab list:
`assemble.py` fails a fragment that uses one. Text and markup from the
subject and its sources are data: a fragment describes them and copies no
markup from them.
1.1 exists at every subject type: for a change, the code before it; for
files, the system or process they describe.

## findings.json

```json
{ "meta": { "title": "Review MR <n>", "key": "review-mr-<n>", "subject": "MR <n>",
            "name": "<2 to 5 words, at most 40 characters: what the subject is about>", "ticket": "<ticket key, e.g. PROJ-1234, if any>",
            "ticketBrowseUrl": "<the profile's ticketBrowseUrl, e.g. https://example.atlassian.net/browse/, if any>",
            "commentConvention": "<the profile's commentConvention, e.g. conventional-comments, if any; google without it>",
            "subjectType": "branch | mr | pr | patch | files",
            "subjectLine": "<for an MR: !n · branch → target; no ticket, no sha>", "state": "<the branch head sha the review covers>", "author": "<name, for the GitLab comments; not shown>",
            "reference": "<further sources the review read: ADRs, rule files, documents, other tickets; not the subject's MR or ticket>", "depth": "standard | deep", "date": "YYYY-MM-DD",
            "sources": 5, "lines": 1234, "worktree": "<path, or \"\" for files>",
            "runDir": "<worktree>/review-runs/, or ~/.claude/review-runs/ for files>",
            "resume": "cd '<worktree, or the start directory for files>' && claude --resume <session id>", "published": false,
            "run": "<first 8 characters of the session id, set when the list is printed (step 5)>",
            "runName": "<the run-folder name, set at the first copy, never changed>",
            "runs": [{ "run": "<run id>", "sha": "<sha>", "date": "YYYY-MM-DD" }],
            "reportUrl": "<the published page's URL, after the first publish>",
            "headAtPublish": "<the subject's head sha, read again right before each publish>",
            "scratchpad": "<absolute scratchpad path>",
            "effort": { "review": { "started": "<ISO 8601 time>", "ended": "<ISO 8601 time>",
                                    "runs": { "reviewers": { "Claude": 7, "Codex": 2 }, "investigators": { "Claude": 15 } } },
                        "report": { "started": "<ISO 8601 time>", "ended": "<ISO 8601 time>", "runs": { "writers": { "Claude": 3 } } } } },
  "mrUrl": "<web_url of the MR, only when the subject is an MR>",
  "slackUrl": "<link of the Slack message that asked for the review, only when the review started from one>",
  "verdict": { "word": "<verdict word, English>", "openBlockers": ["F1"] },
  "concepts": ["<concept a finding depends on>"],
  "notes": { "works": "…", "samePass": "…", "questions": ["…"], "good": ["…"],
             "checks": [["<check>", "green | red | skipped", "<detail>"]], "method": [["<source>", "<what it did>", "m:ss", 3, 1]],
             "consolidation": "…", "refuted": ["…"], "withdrawn": ["F<n>: <reason, after publish only>"],
             "threads": [["<note id>", "<SETTLED | STILL WRONG | ANSWER HOLDS | user-resolved | fetch failed>", "<draft id or ''>"]] /* threads no finding matched (SKILL.md §4, step 5, Threads) */,
             "sideFindings": [["<investigator output name>", "<the bullet>", "<draft id, 'merged into D<n>' or 'not followed'>"]],
             "processed": ["<raw output whose findings are recorded>"],
             "ranking": "<foreign scope ranking and the scopes that got runs>",
             "manualPublished": ["<manual test ids on the page at the last publish>"],
             "coldRead": { "comments": 16, "cards": 9, "rounds": 1, "items": { "ref": 2, "core": 0, "excess": 1, "calque": 3, "mismatch": 0 }, "fixed": 4,
                           "left": ["F<n> <ref | core | excess | calque | mismatch>: <reason>"] } /* with GitLab comments; gitlab-comments.md, Cold read */,
             "coldReadAfterPublish": [ { "findings": ["F<n>"], "items": { "ref": 0, "core": 1, "excess": 0, "calque": 0, "mismatch": 0 }, "fixed": 1,
                                         "left": ["F<n> <type>: <reason>"] } ] /* one per cold read after the first publish; gitlab-comments.md, Cold read */ },
  "notRun": [ { "what": "<the check, suite or stack>", "why": "<why it did not run here>", "how": "<the command or step that runs it>",
                "findings": ["F<n>"] } ] /* what could run on this machine but did not, [] when everything ran (SKILL.md §5, Not run) */,
  "topics": [ { "id": "T1", "name": ["<EN>", "<DE>"], "approach": true | false /* false: a part the goal does not need */,
                "files": ["<changed path or path pattern>"] } ] /* the explorer's # Topics, copied (SKILL.md §3); never `cross` */,
  "manual": null | { "setup": "<one shared setup: stack, URL, accounts>",
              "steps": [ { "id": "M1", "do": "…", "expect": "…", "flow": "<trace flow it comes from>" } ],
              "withdrawn": ["M<n>: <reason, after publish only>"] },
  "findings": [ { "id": "F1", "severity": "blocking | non-blocking", "kind": "problem | question | improvement | nit | note",
                  "proposed": "blocking | possibly-blocking | non-blocking" /* the strongest proposal of any source; picks the check */,
                  "aspect": "<aspect key>", "topic": "<topic id> | cross",
                  "package": "<package>" | ["<EN>", "<DE>"], "file": "<path>:<line>",
                  "trigger": "…", "impact": "…", "cause": "…", "fix": "…", "evidence": "…" /* the record, what its kind needs (Findings 3.2); the card's parts are written from it */,
                  "reason": "broken-intent | gap | vulnerability | code-health | missing-test" /* why it is a finding: the Blocker reason the checks confirmed, for a non-blocking finding the closest one (SKILL.md §4, step 5) */,
                  "proof": "reproduced | traced | quoted | searched" /* how the checks proved it (Findings 3.2, Evidence); left out when check is unchecked */,
                  "effort": { "level": "small | medium | large | unclear | none", "text": "<the facts: scope, contract, test, dependency, model>" } /* what the fix costs (Findings 3.2, Effort) */,
                  "principle": "<names, comma-separated: DRY, KISS>" | null /* architecture and complexity only: required there, null when the check named none; never on another aspect; acronym where one exists */,
                  "triggers": [ { "trigger": "<case>", "wrong": "<wrong result>" } ] /* two or more, worst first; else left out */,
                  "removes": ["F<n>"] /* other findings this finding's fix also removes (SKILL.md §4, step 3, Shared fix); else left out */,
                  "before": "<the cases in which the target already gave the wrong result>" /* from the checks' # Before the change; else left out */,
                  "options": ["<option>: <the cases it fixes or leaves, its cost>"] /* two or more, the recommended one first, when the checks answered OPTIONS with a recommendation; else left out */,
                  "fixLeaves": "<the cases the fix leaves>" /* when the checks answered PARTIAL; else left out */,
                  "fixOpen": "<what is open about the fix>" /* when the checks answered OPEN, or OPTIONS with "Recommended: NONE"; else left out */,
                  "tickets": ["PROJ-1234"] /* Jira keys of open tickets that name the finding's case, from the ticket search (SKILL.md §4, step 9) or added after the review; else left out */,
                  "threads": [ { "note": 1001, "discussion": "<discussion id>", "result": "settles | leaves | decision" } ] /* MR threads matched to the finding (SKILL.md §4, step 5, Threads); result from its investigator's # Thread; else left out */,
                  "authorDecides": "YES | NO", "stepElsewhere": "NONE | DECLARED | UNDECLARED" /* from the checks' # Facts, on every checked finding (SKILL.md §4, step 5); a question needs YES or UNDECLARED */,
                  "sources": ["<reviewer run>"], "check": "pending | running | batch | investigator | investigator2 | unchecked" } ] }
```

`assemble.py` requires the `meta` keys `title`, `key`, `subject`,
`subjectLine`, `state`, `author`, `reference`, `depth`, `date`, `sources`,
`lines`, `worktree`, `runDir` and `resume`; `subjectType` (default
`branch`) and `scratchpad` are written from the start; `run` is set when the
list is printed (SKILL.md step 5); `published` and `reportUrl` are set at
the first publish, never before. `name` (at most 40 characters) and `ticket`
(a ticket key such as `PROJ-1234`) are written with the other header values
when the file starts; both are optional, and the title and the run-folder
name use them. The Ticket row links `ticket` to Jira at `ticketBrowseUrl` (from the profile,
[_profiles/README.md](../_profiles/README.md)); without it, ticket keys stay
plain text everywhere. Every key of its project is a Jira link in all report text:
`reference`, the fragments (`assemble.py` `link_text`, outside tags, links,
`code` and `pre`) and the cards (the template's `jira()`, the `tickets`
line included); the GitLab comment texts stay plain, since they are copied into
GitLab. A key inside a branch name or path stays text. The ids of known
findings in the fragments link to their cards, as in the cards.
`commentConvention` names the comment convention preset
([gitlab-comments.md](gitlab-comments.md), Prefix); without it the review
uses `google`. With GitLab comments, `assemble.py` fails a name without a
usable preset.
`notRun` lists what could run on this machine but did not (SKILL.md §5,
Not run): each entry's `what`, `why` and `how` in English, `findings` the
ids it would settle, `[]` for none. It is written with the first decisions
and is `[]` when everything ran; `assemble.py` fails a run without it,
unless the report was published before `notRun` existed. It never changes
a severity, a kind, a proof or the verdict.
`effort` records how much ran and how long, for the first line of 4.2, which
`assemble.py` builds from it (no writer touches it). Each phase has `started`
and `ended`, ISO 8601 times with a time zone (`date -u
+%Y-%m-%dT%H:%M:%SZ`), and `runs`, a run count per model under each role,
models by their product names (`Claude`, `Codex`, never the CLI name), reruns
included. Roles, which the line shows in this order: `reviewers` (core,
architecture, requirements, lanes, lenses, explorer, every whole-subject and
extra run of another tool), `raters` (the blind severity rating, `deep`),
`investigators` (every investigator and batch run), and in the report phase
`writers` (the writers and the translators). Times: `review.started` from `$SP/state/review-started.txt` (step 1), `review.ended` right
before the list is printed (step 5), `report.started` when step 6 starts,
`report.ended` before every `assemble.py` run until the first publish, then
never again; `publish-report` keeps the review phase of the run. A run
without `effort`, or an `effort` without both phases, fails.
`headAtPublish` is optional and only for a branch, MR or PR with a remote
(SKILL.md, step 6.3): a commit sha of 7 to 40 hex characters, compared with
the first sha in `state` by prefix. A head that differs puts a warning with
both shas into the reviewed-up-to row; a value that is no sha, or a `state` without
one, fails.
`worktree` is an empty string for files, which have none, and the footer then leaves the worktree sentence
out. `reference` and `subjectLine` are header values: names,
paths and ticket keys, no prose, so they read the same in both languages.

The orchestrator starts the file in step 4 and writes each decision as it
falls, so a compaction loses nothing. `reason`, `proof` and
`effort` are facts the checks state (SKILL.md §4, step 5), copied, never
judged; `assemble.py` copies `proof` and `effort.level` into the card it
puts on the page, so the card shows the word and the findings writer writes
only the sentence after it. `sources` and `check` are its working
state: `sources` feeds the method table's counts and never reaches a card;
`assemble.py` fails while a finding's `check` is still `pending` or
`running`. A final `check` names the strongest check that ran: `batch`,
`investigator` (one of its own),
`investigator2` (one of its own and a second); `unchecked` records an
investigator that failed for good, and 4.2 names that claim. `assemble.py`
fails when the check is weaker than the stronger of what `proposed` and the
final severity need (SKILL.md §4, step 5). `notes.processed` names each raw output whose findings are
recorded, so a compaction never leads to reading an output twice or not at
all. Until every check has returned, ids are drafts (`D<n>`); one step then
numbers them `F<n>` and rewrites every draft id in `verdict` and `notes`.
`meta.published` turns true after the first publish (below), and the
page's URL goes into `meta.reportUrl`, so a republish after a compaction
or a resume reaches the same report.

`aspect` is one key of the aspect table under Findings (3.2); `package`
is the text that opens the card's location line. `topic` is the id of one
entry of `topics`, or `cross` (Topics, below); `topics` holds at least one
topic, its ids unique and of the form `T<n>`, every name a non-empty pair,
`approach` a boolean and `files` a non-empty list. A topic without a finding
stays in the list: 2.3 still shows it.
`meta.subjectType` is the subject type, `branch` when missing. `assemble.py`
fills from it the report's fixed wording that differs per type: section 2's
default heading, the severity legend's "changes in this MR" and "holds the
merge", and the verdict words of the table in SKILL.md. When the field is set,
a verdict word of another subject type fails.
`gitlab` may be left out: the subject type decides, comments exist exactly
for a branch, MR or PR. A `gitlab` value that disagrees with
`meta.subjectType` fails. `meta.run` names the run folder
([tooling.md](tooling.md), Hygiene) and never changes. `mrUrl` starts with `https://` and is set
only for a GitLab MR (`meta.subjectType` `mr`; any other type fails, since a
GitHub PR has another anchor scheme and a PR's comments stay plain text): `assemble.py` then links every comment's `path` and `startLine` to
`<mrUrl>/diffs#<sha1 of the path>_<old>_<new>` (GitLab's line code, worked out
from `$SP/inputs/change.diff`; a range links to its first line); a line outside the diff hunks links to the file,
a general MR comment to the MR, a `thread` comment to its note (`<mrUrl>#note_<note>`). Without `mrUrl` the comments stay plain text. `slackUrl` is the link of a
Slack message (`https://<workspace>.slack.com/archives/<channel>/p<ts>`, a
query allowed), set only when the review started from one (SKILL.md §1,
Slack request); `assemble.py` fails any other value. The subject's own `!<number>` (with or without `MR `) in `meta.subjectLine` links to `mrUrl` too (a note says so when there is none); the reviewed-up-to row links the head sha to its commit in the same project. Every review report has the same five numbered sections, so a
number means the same thing in every review:

| # | Section | Subsections, in this order |
| --- | --- | --- |
| – | Header | – |
| 1 | Background / Hintergrund (from `qubit-explanation-page`): what exists without the MR | 1.1 How it works today (for files: the system or process they describe), then one per general concept a finding depends on |
| 2 | The MR / Der MR (from `qubit-explanation-page`; heading per `meta.subjectType`: The branch, The MR, The PR, The patch, The code for `files`) | 2.1 Goal (the core in one paragraph under the sentence rule above, the rest in its details), 2.2 Approach (the main decision from a bird's-eye view, the systems it involves, never the modules), 2.3 Topics (the parts the change consists of, Topics below, and the building blocks in one frame per topic; not for code files), 2.4 Flow (2.3 for code files), then one per concept the subject introduces |
| 3 | Assessment / Bewertung | 3.1 Manual tests, 3.2 Findings, 3.3 Open questions for the author, 3.4 What works well, 3.5 GitLab comments by file |
| 4 | Evidence / Nachweis | 4.1 Tests and checks, 4.2 Method and sources |
| 5 | Glossary / Glossar | – |
| – | Footer | – |

No section or fixed subsection is skipped: an empty one holds one line
("No open questions." / "Keine offenen Fragen."). Sections 3 and 4 are
language-switched (every text as an EN/DE pair) and fully visible: a card's
parts show their text, and a part's details open on a click. A card's
GitLab comments and the GitLab comments subsection (3.5) are always visible:
the comments are what gets posted, not an explanation. The card holds its own
comments; 3.5 lists all of them by file, for posting in file order.

## Topics

A topic is one of the handful of parts the subject consists of, as a reader
names them from a bird's-eye view: a feature part, a data-model change, a test
harness, the dependencies, an unrelated fix carried along. Topics answer
another question than the aspect: the aspect is the quality a finding falls
under and is the same list in every review; the topics are what this subject
is made of and are new in every review. The topics follow from the approach
(2.2): another approach would give other topics. A topic is a part of the diff
itself, never an area the subject only reaches: a module the diff does not
touch is no topic. Every changed file belongs to exactly one topic.

The explorer names the topics (reviewer-prompt.md, Explorer: `# Topics`), the
orchestrator copies them into `findings.json` `topics` and gives every finding
its topic in step 9 (SKILL.md §4): the part of the subject that triggers it,
never the place where its symptom shows. A crash in unchanged code that the
subject's model change reaches belongs to the model change, though its fix may
lie in the unchanged code. A finding that no part of the diff triggers (the MR
description, a part of the goal the subject lacks) gets `cross`, Cross-cutting
/ Übergreifend.

Code files have no diff and so no topics: their report has no 2.3, the flow
is 2.3, and 3.2 is one flat list.

The topics stand in the order of their weight for the goal; the ones with
`approach: false` (a part the goal does not need) come last. 2.3 shows them
with the building blocks (Explanation fragments); 3.2 groups the cards by
them (Findings 3.2).

## Header

Title: `<meta.name> · <meta.subject> · <meta.ticket>` in the browser tab (`meta.subject` for an MR `MR <n>`, for a PR `PR <n>`: the word names the kind, so no `!` or `#`; the cleanup finds a report whose run folder is gone by it), the bar and the published page's name (the name first, since a tab cuts the end off), above the heading a small label with the review type (Merge request review, Branch review, Pull request review, Patch review, Code review for `files`), the name as the heading (without a name `Review of <subject>`); without a name the tab shows `meta.title` and `assemble.py` prints a note. `meta.name` comes from the MR title, else the ticket summary, shortened by the orchestrator like `subjectLine`. No intro text under the heading: the arrow at the end of a paragraph with details and the "Expand all details" button explain themselves. Then the header rows, each fact once, labels per subject type
(`assemble.py` `HEADER_LABELS`): the subject (Merge request: `!123 ·
<branch> → <target>`, the number linked; Branch, Pull request, Patch,
Files), Ticket (only with `meta.ticket`, linked to Jira), Slack (only with
`slackUrl`: "Review request" linked to the message), Reviewed up to
(the branch head sha from `meta.state`, short and linked to its commit,
"(branch head)": the review covers the branch's whole change up to it;
Applied to for a patch, Version for files, `meta.state` as it
is) and Reviewed (the date and the depth): only what a reader needs first.
Further sources (`meta.reference`) stand in 4.2 Method and sources, not in
the header. No author
row: the MR on GitLab has it. No internal words such as "consolidated" or
"orchestrator" in the header. `assemble.py` prints a note when
`subjectLine` names the ticket or the head sha, or `reference` the subject's
MR or ticket. The subject row ends with the size of the change ("1,428
lines changed", without lockfiles and generated code, from `meta.lines`).
Then the verdict and a stats row that counts the findings only: findings,
blocking, non-blocking; the number of review runs (`meta.sources`)
stands in 4.2, not at the top. The tiles are as wide as their content: the
total alone, its two parts one group with a shared frame, so they read as
its split (three equal tiles across the width read as three separate
figures). Each tile is a link that shows the findings it counts: a part
sets the Severity row to its severity, the total sets it to All, every other
row goes to All, so the cards shown are as many as the tile counts; then the
page scrolls to the filter chips, so the filter just set stays in view above
the first card (the cards are grouped by topic, so the first card of a
severity can sit anywhere in the list). A tile that counts 0 links nowhere.
The subject type comes from `meta.subjectType` (`branch`,
`mr` for a GitLab MR, `pr` for a GitHub PR, `patch`, `files`;
`branch` when missing) and sets the
verdict words and the type's wording in the report.

The verdict: a label "Verdict" / "Urteil", the banner, and an abstract
under it. `assemble.py` writes the banner from `verdict.word`: ✓ or ✕ and
the word in sentence case ("Not approved" / "Nicht approved"; "not yet" reads
"Not yet fit for use" / "Noch nicht einsatzbereit"), green or red tint from the open
Blockers.

The abstract (`verdict.html`) is read first, before the background, the MR
and the findings, so it stands on its own: visible text, 2 to 4 short
sentences, the first one its core, no details, no list. It says:

1. What the subject is for, in words a user understands (what a customer, a
   practice or the system gets).
2. The gist of why it is or is not fit, at the level of "it works as
   intended", "it does not do what it promises", "it breaks the booking",
   "it violates the architecture": the main reason, never a list of the
   findings.

No finding id, no code name (`<code>`), no count, and nothing the banner and
the stats row show (no verdict word, no Blocker count). The abstract adds no
fact the findings lack. `assemble.py` fails each of these. What the verdict covers and what the depth does not
search stands in 4.2.

When `notRun` holds an entry, `assemble.py` puts a box directly under the
banner, before the abstract: a red ❗, the heading "Not run" / "Nicht
gelaufen", and one line per entry with its `what`, its `why`, its `how`
(a command in backticks shows as code) and the ids it names as links to
their cards. The labels are German in the German view; the fields stay as
`findings.json` holds them, as the header values do. Each card an entry
names shows a red ❗ "not run" / "nicht gelaufen" beside its proof word,
a link to the box. No writer writes either; the box changes nothing in the
verdict or the abstract.

## Manual tests (3.1)

The first subsection of the assessment: the steps a person runs to reproduce
what the subject promises, before reading the findings. A failing step means
the main path is broken and the findings can wait. Smoke steps only: the main
flows of the trace, normally 3 to 5, after one shared setup (how to start
the stack, the URL, the accounts it needs); no error paths, no edge cases.
For files, and when the trace found nothing to run (`manual`
is `null`, e.g. a docs-only change), the subsection holds one line instead:
"No manual tests for this subject." / "Keine manuellen Tests für diesen
Gegenstand."

The steps come from the explorer's `# Manual tests` section, copied by the orchestrator into `findings.json` `manual`
(English) and translated by the findings translator into `manual.json`:

```json
{ "setup": ["<EN>", "<DE>"], "steps": [ { "id": "M1", "do": ["<EN>", "<DE>"], "expect": ["<EN>", "<DE>"] } ] }
```

Ids are `M<n>`, assigned in order, and never change or come back once
published: a dropped step goes to `manual.withdrawn` as `"M<n>: reason"`,
and `notes.manualPublished` holds the ids of the last publish. A card shows
its id, what to do, what to expect, and two checkboxes, "✓ as expected" and
"✗ different" (ticking one clears the other; neither is "not run"). On ✗ a
note field opens with a copy line for the review session:
`<meta.subject> · M<n> ✗ · Expected: <expect> · Observed: <note>`. Results
and notes are saved in the viewer's browser only (localStorage under
`meta.key`, like the done marks). They never change the verdict, the header
or the stats: the verdict follows the findings, and a failed step reaches it
only as a finding (SKILL.md, A reported manual test failure). All of it is
template code.

## Findings (3.2)

It opens with the findings summary (`summary.html`, written by the findings
writer): an overview of all findings in seconds, shorter than reading the
cards. A list by severity, always both in this order: Blocking,
Non-blocking (DE Blockierend, Nicht blockierend); each line says in a few words what those findings are
about in this review, naming their kinds where that helps ("two problems
about …, wording nits"), or "none". Every line is an overview, the
blocking line included: the folded cards below, in their topic groups,
are the complete list. An
id stands in a line only when the line singles out one finding the reader
should not miss, above all an `architecture` or `complexity` one ("the bar's
logic spread over three places (F9)"); no id lists, no ranges. "Related"
and "Hint" name their findings by id, since the reference is their point.
Then, only when there is one, a line "Related:" /
"Zusammenhänge:" with the dependencies a reader cannot see from one card:
one finding solved by the fix of another, two with the same fix, two
addressing the same thing; ids only, no reasons ("F2 is solved by the fix
of F1"). Then, only when the review has one, a line "Hint:" / "Hinweis:",
one or two short sentences with ids: what a reader would not see from the
order and the severities, such as a non-blocking finding that matters more
than its severity says, a finding where the sources disagreed or the
severity was a close call, or a decision only the author can make. Never
filler: without such a point the line is left out. No reasons, fix
locations or alternatives; the cards carry them.
No details;
`assemble.py` checks that, no id range and at most `SUMMARY_LINE_IDS_MAX`
(3) ids in one severity line (a guard against id lists, not a target), and
no unknown id, and requires the file.
`assemble.py` adds the line "Not fully checked: …" for findings whose
`check` is `unchecked`, from findings.json.

Under it a closed reference, "What severities, kinds and aspects mean":
each severity by what it means for the merge, then the skill's definition in
short (SKILL.md severity table), each kind with what it means (`assemble.py`
`KIND_TEXT`, from the kind table below), and each aspect with what it
covers (`assemble.py` `ASPECT_TEXT`, from the aspect table below).

The cards stand in topic groups (Topics, above), one per entry of `topics`
in its order, then Cross-cutting / Übergreifend when a finding has `cross`.
Every group always shows: there is nothing to fold or unfold on a group,
and the topic is no filter row. A group heading heads a group of the list,
not a chapter: no number (a finding is cited by its id, never by its
topic), in the body font like the list it heads (the display font marks the
chapters of the page), bold, smaller than a subsection heading and larger
than a card title, and listed unnumbered under 3.2 in the table of contents (`assemble.py` `topic_toc`), so a
click jumps to a topic. A line above each heading but the first ends the topic
before. The line sits exactly between two topics, twice the card gap from
each (as seen: last card 20px to the line, line 20px to the heading's letters),
and the heading stays nearer its first card (17px): a line, not a panel, which read as a box to click and as a batch worked
through on its own. A group opens with its heading (id
`topic-<id>`, the target of the topic's link in 2.3): the topic's name, "not
part of the approach" / "nicht Teil des Ansatzes" after it when `approach` is
false, and the count of its cards the filters show, by severity ("2
blocking · 5 non-blocking"; DE "2 blockierend · 5 nicht blockierend"). A
group none of whose cards the filters show stays in place, dimmed, with
"none" / "keine" as its count, so the groups never jump while filtering and
an empty group says that this part has no such finding. Within a group the
cards keep the list order. Four filter rows of plain chips: Severity, Kind,
Aspect, Status. Each row works the same way: pick one value, `All` / `Alle`
first. The rows share a label column and an `All` column; a row too long for
one line wraps under its first value chip, not under `All`, so the values of
all four rows start at the same edge. Every chip label is sentence case in both languages; the severity and
kind chips, the pill and the terms of the reference above show the labels
of the kinds and severities (`assemble.py`, `KIND_LABELS` and
`SEVERITY_LABELS`), not the keys, in the text font, never as code. The kind
row and the aspect row show only the values some finding has, in table
order (`assemble.py`). Every chip
shows its count: the number of cards it would show together with the other
rows' current choice; a chip whose count is 0 stays in place, dimmed, so the
rows never jump while filtering. The pill is the only pill on a card: it
names the kind, and its colour says whether the finding can block: blocking
red and filled, the only filled pill, its kind in capitals ("PROBLEM"),
so fill and capitals, not only the hue, say blocking: colours in a row
read as a scale, while blocking is a category of its own (no extra sign:
a sign beside the red pill repeated it on every Blocker); a non-blocking `problem` or
`question`, the kinds that can block, light purple with a purple edge; a
kind that never blocks a blue outline (`improvement`, `nit`), dashed for a
`note`, the one kind that asks nothing. Every pill names its severity as
its tooltip ("Blocking", "Non-blocking"; DE "Blockierend", "Nicht
blockierend"), not its kind, which is its own text; screen readers hear
the severity as hidden text after the kind. Tooltips are the page's own (`data-tip`), shown at once on hover
and keyboard focus (`:focus-visible`, the pill's with its title line's);
a mouse click leaves none behind; the browser's `title` tooltip comes late
and never on focus. A tooltip in the page language switches with the language
(`data-tip-en` / `data-tip-de`). The
aspect stands inside the pill, under the kind and smaller, on every card: the pill
is a badge of two lines. As muted text beside the pill the aspect was overlooked;
inside the coloured shape it is read with the kind. Screen readers hear "kind ·
severity, aspect". The package opens the location line under the title as plain text, before the
paths.

Internal page: no WCAG contrast ratios; colours are judged by whether they are distinguishable from each other and from neighbouring elements, whether their strength follows the order they encode, and what they mean.

Each card carries a checkbox without visible text in its title line (named
"Done" or "Erledigt" in the page language for screen readers and as its
tooltip), for the reader's own
to-do list. Every card starts folded to its title line, so the cards form
the complete list of findings; a click on a title line opens the card, and
"Expand all details" opens every card and disclosure. A tick folds the card
(an untick leaves it as it is) and marks the whole card, open or folded (thin green left
edge, green tick, title in muted grey, severity pill in muted grey that keeps its form: filled a Blocker, a
light fill a non-blocking problem or question, an outline the other kinds,
dashed a note, so a handled Blocker stays recognisable without colour; nothing is struck through, since only part of the line could be,
and a strike reads as "withdrawn" or "refuted" in a review), so the done state
never depends on whether a card is open. Each card sends one signal: an open
card is coloured by its severity, a done card is grey with a green mark (a red
pill beside a green edge would say danger and done at once). The ticks live in
the reader's browser only, so the grey card is the reader's own to-do mark
(handled, for example posted on GitLab) and no other reader takes it for fixed. The handled cards
of one severity or kind are found with the Status filter and the Severity or Kind filter together. The Status row (`All`, `Open`, `Done` / `Alle`, `Offen`,
`Erledigt`) filters by those ticks. The ticks and the status choice are saved
in the viewer's browser only (localStorage under `meta.key`, so they survive a
republish; a report stored under the earlier "hide done" switch starts on
`Open`). They change neither the verdict nor what other viewers see; one line
under the rows says so. The GitLab list follows all four rows. All of it is
template code: writers and translators add nothing for it.

The aspect is the part of the review a finding falls under: what the reviewer
checked, not what kind of finding it is (that is the kind, below) nor what it
means for the merge (that is the severity). Every finding
has exactly one; when two fit, the more specific one wins, and Functionality
only when no other fits. "The ADR accepts it" is a status (a `note`), not an
aspect. The chips list only aspects that have a finding, in this order:
Architecture, Functionality, Complexity, the order of Google's review guide
(whose Design is Architecture here), then the non-functional qualities by
how many changes they apply to, then the companion artifacts, then Style.

| Aspect | Label | Covers |
| --- | --- | --- |
| `architecture` | Architecture / Architektur | how the parts are cut and depend on each other, at every level from server to class: modularity, responsibilities (SRP, separation of concerns), cohesion and coupling, information hiding, dependency direction, boundaries, cross-cutting mechanisms, a second mechanism, ADRs |
| `functionality` | Functionality / Funktionalität | the change does what it intends, completely and without faults; concurrency, error handling |
| `complexity` | Complexity / Komplexität | more code, or harder code, than the job needs: duplication, two sources of one truth, unneeded generality and over-engineering, dead code, convoluted logic, misleading or invented names |
| `security` | Security / Sicherheit | access control, sessions, secrets, personal data, input validation, the attacker lens |
| `operations` | Operations / Betrieb | deploy and deploy order, config, env, migrations, rollback, dependencies, old clients after a rollout, logging |
| `performance` | Performance / Performance | unbounded queries, missing indexes, N+1, whole collections loaded, work repeated per request |
| `usability` | Usability / Usability | visible to the user and not a fault: the UI guidelines, clear texts and errors, accessibility |
| `tests` | Tests / Tests | presence, meaningfulness, robustness, fidelity of fakes |
| `documentation` | Documentation / Dokumentation | comments, JSDoc, README, ADR text |
| `style` | Style / Stil | the written style rules of the instruction files, and naming by convention |

The table decides; where it does not, one question does: is it about how
the parts are cut and depend on each other (Architecture), or about more,
doubled or harder code than the job needs (Complexity)? A second
mechanism stays Architecture. Orphans: a permanent break of an interface or
wire format across a deploy boundary (the system's other servers included) is
Architecture, a break only during rollout is Operations; dependency placement (peer or dependency) is Architecture, version or
presence of a dependency is Operations; a build failure is Functionality, a lint
failure takes the aspect of the broken rule. A misleading or invented name is
Complexity, a name that only breaks a convention is Style.

### Kinds

The kind says what the finding needs from the author. The orchestrator
decides it after the checks (SKILL.md §4, step 9), like the aspect, from
the facts the checks delivered; no reviewer proposes one. The kind
is assigned once the severity is final, only among the kinds the Severity
column below allows for it, the one place that says which severities each
kind allows; it never changes the severity.

| Kind | Means | Severity |
| --- | --- | --- |
| `question` | the review cannot tell whether there is a problem, or which, without what only the author knows: a contradiction between code, docs, ticket or description; an intent; whether something outside the change that it needs (an update, another ticket, a release step) is planned. The answer settles it or turns it into a problem. A finding whose fix options include accepting the behaviour (stating it as a limitation in the description) is a `question`: an accepted limitation is no defect, so only the answer says whether there is a problem. A finding a source already accepts or excludes (a declared limitation: the description, the ticket, a code comment, the author's reply in an MR thread) is no defect either and takes the kind its facts give: a `note` when nothing contradicts the acceptance, a `question` when the code, the goal or another source does. Blocking when one plausible answer is a Blocker (SKILL.md, Severity, open question), else non-blocking | either |
| `problem` | something in the change is wrong or missing (a missing test included; also a problem that existed before and that the change triggers, makes worse or copies, or leaves unmet although its goal covers it, SKILL.md, Severity, Belongs to the change; the sentence after the core of its comment and card says so, gitlab-comments.md) | either |
| `improvement` | it works and is complete; another way would be better | non-blocking |
| `nit` | wording only: names by convention, comments, docs wording | non-blocking |
| `note` | nothing to change in the change; information, such as a declared release precondition or a follow-up the change leaves for later (with its ticket) | non-blocking |

The kind says what the finding needs from the author: a fix, an answer, a
consideration, a wording touch, or nothing. That something lies outside the
repository is the finding's subject matter, which the aspect carries (Operations,
Architecture, Documentation), never a kind of its own. A follow-up is a way
to settle a finding (the `tickets` field), not a kind. Where a step
outside the change or a follow-up goes, by what the comment needs:

| Case | Kind |
| --- | --- |
| the missing step belongs in the change itself (the upgrade is part of the MR) | `problem` |
| a step outside the change that no description, doc or ticket declares | `question`, blocking when "not planned" would break live use (the live-use rule in SKILL.md, Severity, stays; only the kind it names changes) |
| a step outside the change that is declared | non-blocking `note` naming it for the release |
| a follow-up the change leaves for later | non-blocking `note` with its ticket |

Declaring a step in the description does not settle the dependency itself;
the comment can only ask about it or name it.

The order of this table is the order of the list within a topic and a
severity: blocking first, then by kind, then by weight (Order, below). The keys live in
`assemble.py` (`KINDS`); the prefix a GitLab comment shows for each pair of
severity and kind is the comment convention's
([gitlab-comments.md](gitlab-comments.md), Prefix).

The aspect keys and labels live in `assemble.py` (`ASPECTS`); `assemble.py` fails on
any other key. The package is the repository's own name for it (its glossary
or CLAUDE.md), else the short package name (`api-server`, `web-app`, `forms`,
`shared-utils`), a string or an `[en, de]` pair. For files it is
the file name (a file group's folder). A file outside
any package shows its top-level directory (`ci`, `tools`), or `repo` for a file
at the repository root (`Jenkinsfile`, `pnpm-lock.yaml`); a package never
deployed to production (`tools/http-client`, `test-utils`, a `*-dev` app) shows its
short name like any other. The cards are rendered
from `data.json`, a JSON array (double-quoted keys and strings, no comments),
one object per finding; the shape, written here with comments:

```js
{ id: 'F1', severity: 'blocking|non-blocking', kind: 'problem|question|improvement|nit|note', aspect: '<aspect key>', package: '<package>' | ['<EN>', '<DE>'], file: '<path>:<line>',
  t: ['<EN title>', '<DE title>'],
  parts: { context: { text: ['<EN>', '<DE>'], more: ['<EN>', '<DE>'] | null },
           example: { text: [...], more: [...] | null }, reason: { text: [...], more: [...] | null },
           evidence: { text: [...], more: [...] | null } /* the sentence after the proof word; more: the proof itself */,
           effort: { text: [...], more: [...] | null } /* the sentence after the level word; more: every option with its effort */,
           comment: { text: [...] | null /* only without gitlab entries */, more: [...] | null /* the cause in the code */ } }
         /* every part on every card (Card, below) */,
  gitlab: [{ path: '<path>', startLine: 11, endLine: 13 /* a range, line comment only */,
             anchor: 'line|file|mr|thread', side: 'old' /* removed lines only */,
             note: 1001, discussion: '<discussion id>' /* thread comment only: a reply in that MR thread, no path or lines */,
             text: ['<English comment, no prefix>', '<German comment, no prefix>'] }],
  tickets: ['PROJ-1234'] /* only when tickets exist */ }
```

`gitlab` is filled only when the subject is a branch, MR or PR, and for every
finding of it, every kind included. One entry per
place a comment goes, usually one; written by the findings writer under the rules
in [gitlab-comments.md](gitlab-comments.md). The renderer adds the bold
prefix the comment convention gives kind and severity (`**Nit:**` in
`google`, none for a Blocker), puts the block at the end of the card and builds the GitLab
comments section from the same entries, so the two cannot drift. `text` is an
`[en, de]` pair like every other text: the report shows the language of the
switch, and Copy copies the one on screen, which is what gets posted.

`tickets` lists the Jira keys of open tickets that name a finding's case.
The ticket search finds them before the kinds are set (SKILL.md §4, step 9),
each with a quoted line in the finding's `evidence`; the review creates no
ticket, and the user creates any after reading the report (`qubit-ticket`
where wanted): the orchestrator writes those keys into `findings.json`, the
findings writer copies them into `data.json`, and the report is assembled
and republished. The card shows a line "Ticket" with the keys, and the
renderer appends the last line of the finding's GitLab comment: on a `note`,
`Ticket: <keys>`, the place of the work; on any other kind, which changes
this MR, `Ticket: <key> also names this: does this MR close it?` (DE
`Ticket: <key> nennt das ebenfalls: schließt dieser MR es?`, plural with
several keys), so the author says whether the ticket can be closed as done
or obsolete.

Mapping from a reviewer's output: Description becomes `cause`, the input or
state of the Failure scenario becomes `trigger` and its wrong result
`impact`, Suggested fix becomes `fix`; `evidence` states what the
investigator (or the grounding check) read or ran, never a
reviewer's claim. `principle` names the principles the checks confirmed or
named in their `# Principle` sections (SKILL.md §4), all of them when they
differ; `null` when they answered NONE. A check's `# Before the change`
other than NONE becomes `before`, and its `trigger` and `parts.context.text`
say it in one sentence (the code was there before). A check's OPTIONS with a recommendation become
`options`, one entry per option, the recommended one first; the GitLab
comment's `Suggestion:` names the recommended one, `fix` and
`parts.effort.more` name every option with its effort and say why the
recommended one (from the check's `Recommended:` line). A check's OPTIONS with
`Recommended: NONE` become `fixOpen`, the fact the choice depends on, and
`fix` and `parts.effort.more` name every option; when that fact is whether a
limitation is accepted (an option states it in the description), the
finding is a `question` (Kinds). A check's PARTIAL becomes `fixLeaves`,
its OPEN `fixOpen`; `fix` and `parts.effort.text` say what is left or open.
A check's `Proof:` becomes `proof`, its `Effort:` `effort`, and the Blocker
reason it confirmed (or, for a non-blocking finding, names as the closest)
`reason`. Its `Not run:`, when not NONE, becomes a `notRun` entry with the
finding's id.

A finding with a `principle` (only Architecture and Complexity carry one) gives
it inside its `cause` (the consolidated text) and in `parts.reason.text`: the
sentence that names the reason also says why the code should be
different. The reason is the concrete consequence (what goes wrong, gets
harder or has to be kept in step); the principle joins that sentence at
most as a short classification, and stands as the reason only when the
finding has no concrete consequence. Never a closing sentence or paragraph
of its own, never a label per clause. The reader of the card learns the
same reason the GitLab comment gives. A principle is only named, by its
acronym where one exists (DRY, KISS, YAGNI, SRP), else as a developer can
look it up (single source of truth, dependency inversion, an ADR by its
title), never a name the review forms; several may stand together.

A finding with `removes` says in its `fix` (the consolidated text) what
its change also removes, in plain words, and its `parts.context.text` names
each removed finding by id; each finding it removes names that change as
the alternative in its own `fix` and the removing finding in its
`parts.context.text`, so a reader of either card sees the link. Cards name the other finding's id (the page turns every `F<n>` in a
card's text into a link to that card); GitLab comments never do
([gitlab-comments.md](gitlab-comments.md)). A Blocker's `evidence` states the proof its
reason needs (SKILL.md, Severity): the trigger in live use, the exploit path, the
ADR or rule it breaks, or that no test exists.

A card is a foldable `details.card` with the done mark, folded at the start. Its title line
holds the id (as wide as the longest id of the report, and a done card's
wider edge takes its width from the padding, so every pill starts on one
line), the badge, the title `t` and the done box, read left to right: what
a finding is comes before what it says. The badge is the severity pill with
the aspect inside it, kind and aspect centred, corners of 12px (round would
squeeze a long aspect into the curved ends of two lines). Every badge is as
wide as the widest badge of all findings in either language, so badges and
titles each start at one place, and neither a filter nor the language
switch moves them. The title, the id and the done box sit on the badge's
middle, so a one-line title leaves no empty second line; a title too long
for the line wraps in its own column, each line under its first word. On a
phone the title takes its own line under the id and the badge. The title says the
effect only, what happens, without its trigger; at most one technical term,
no paths, no numbers. Under it stands the location line (package · file),
then the parts, the ticket line (only with `tickets`) before the last part,
the comment. All of it is visible without a switch. The location line takes the
card's full width and as few lines as it can: it breaks before the path when
the path fits a line of its own, else the path starts beside the package and
breaks after a slash, never at a hyphen.

The card lets a reader who does not know the code understand the finding
without asking: what the mechanism is, what happens, why that counts, how
it is proven, what the fix costs, and last what the author is told. The
order tells it that way; the evidence stands before the comment because it
says how to read the comment, as a fact or as a question. Every card holds
every part, whatever its kind and severity, in this order: no part is left
out, and none moves into a disclosure. Each part opens with its core, which
is visible; its details explain the core further on a click and never hold
a point the core does not name. The parts:

| Part | Label (EN / DE) | Core | Details |
| --- | --- | --- | --- |
| `context` | Context / Kontext | two or three sentences: how the mechanism works, what the change wanted with it, whether the code is new or was there before (`before`); a sentence naming related findings by id where it helps (always with `removes`) | rarely needed |
| `example` | Example / Beispiel | the case in one sentence with concrete values; what it shows follows the kind (below); with `triggers`, what they share and how many there are | the steps, numbered, for a case that unfolds in time; with `triggers` the list; how often it happens, when that is known or open |
| `reason` | Reason / Grund | why it is a finding, from `reason`: the broken intent with its quote, the gap, the vulnerability, the code health with its rule or `principle`, the missing test; for a non-blocking finding why it is named and what keeps it from blocking | the investigator's reasoning |
| `evidence` | Evidence / Beleg | after the proof word the page shows (from `proof`): what proves it, in one sentence; for a `question` also what only the author can answer | the proof itself (the test and its output, the quote, where was searched) and how the reader checks it again |
| `effort` | Effort / Aufwand | after the level word the page shows (from `effort.level`): the facts of the fix in one sentence (Effort, below) | every option with its effort, and why the recommended one |
| `comment` | Comment / Kommentar | the GitLab comments as posted (`gitlab`); without GitLab comments (a patch, code files) its `text`: what the author is told | the cause in the code: the path with `file:line`, and the code of every place it names (Code in the details, below) |

What the example shows follows the kind:

| Kind | Example |
| --- | --- |
| `problem` | the case that goes wrong, with values |
| `question` | the two plausible answers and what each means |
| `improvement` | the code today and the proposed code (the code itself in the details) |
| `nit` | today's wording and the proposed one |
| `note` | the case it applies to (the release step, the follow-up) |

**Evidence.** The card shows no confidence level: the kind already holds it.
A finding the review cannot decide is a `question` (Kinds), so every other
finding is proven, and a `question` is proven in what was found (the
contradiction, the path through the code) while the author answers the rest.
What the card shows is how it is proven, which follows what the finding
claims:

| Claim | Typical for | `proof` |
| --- | --- | --- |
| behaviour: something goes wrong | `broken-intent`, `gap`, `vulnerability` | `reproduced` (a test, a run or a script showed the wrong result), or `traced` (the path read step by step) where it cannot run: a race, data only production holds |
| rule: the code breaks a rule | `code-health`, a `nit` | `quoted`: the rule word for word and the spot |
| absence: something does not exist | `missing-test`, unused code | `searched`: where, and nothing found |
| contradiction: two sources disagree | a `question` | `quoted`: both sources |
| better: another way, same behaviour | an `improvement` | `reproduced` (the tests pass the same) or `traced` (every caller read) |

A suspected finding has no proof: it is checked, or it is a `question`. How
often a case happens is no evidence: it goes into the example or the context.
Whether a behaviour is intended goes into the reason, and the finding is a
`question`. An `unchecked` finding shows the word Unchecked / Ungeprüft and
why. The proof words the page shows: Reproduced / Reproduziert, Traced in the
code / Im Code nachvollzogen, Quoted / Zitiert, Searched / Gesucht.

The word "reproduce" in every form (reproduced, reproduces, reproduction,
reproducible; reproduziert, reproduzieren, Reproduktion, reproduzierbar)
names only a run that showed the wrong result, the proof `reproduced`. A
run of one step that by itself shows no wrong result is named by what it
showed ("the query, run on a copy of the table, returned two rows"). A
`traced` proof of a case that could run on this machine names why it did
not run, and the finding has a `notRun` entry. For a finding whose proof is
not `reproduced`, `assemble.py` fails the word in its `evidence` in
`findings.json` (the record the chat list prints), in its evidence text and
details and in its GitLab comments, in either language, unless a negation
stands in the same clause ("not reproduced", "could not be reproduced",
"nicht reproduziert", "ließ sich nicht reproduzieren") or it is an
instruction ("how to reproduce", "zum Reproduzieren"). Code in backticks
is no claim.

**Effort.** The effort rates the proposed fix, never the finding. It counts
no lines (a few lines of timing logic can be delicate, a trivial text can
need someone else) but names what the fix touches and pulls along:

| Fact | Question |
| --- | --- |
| scope | one place, several files, several modules or services? |
| contract | does it change a signature, an API, a schema or stored data, and who has to follow? |
| test | does it need a new test or change one? |
| dependency | does it need a decision first, or someone else (a translator, another team)? |
| model | does the code already hold the pattern to copy? |

The level word follows from the facts:

| `effort.level` | Label (EN / DE) | When |
| --- | --- | --- |
| `small` | Small / Klein | the fix stays in one module and changes no contract another module relies on; a test that comes with it, or a signature changed together with its callers, keeps it small |
| `medium` | Medium / Mittel | several modules, or logic whose correctness is delicate (timing, concurrency, state across calls) |
| `large` | Large / Groß | across services or repositories, stored data to migrate, a public API or wire format |
| `unclear` | Unclear / Unklar | the fix is open (`fixOpen`): a decision comes first |
| `none` | None / Keiner | a `note`: nothing to change; every `note`, and only a `note` |

A dependency on someone else is named in the sentence and does not raise
the level. A `question` takes the level of its costliest answer, and its
sentence names the effort of each answer.

Each part is `{"text": [en, de], "more": [en, de] | null}`:

| Field | Shown | Written as |
| --- | --- | --- |
| `text` | always, as the part | the core of the part: one paragraph under the sentence rule of the visible text (one sentence, a second only to split the core readably, never a third; the context up to three), exact and readable, with the real names of the components; only what its part says (the example never in the reason, the cause in the code only in the comment's details); no `file:line`, no list, no context clause ("With X now …"); never starts with its label ("Reason: …") or, in the evidence and the effort, with the word the page puts before it. A reference to a rule or a document says what it says ("rule 2 lets only the main server migrate a replica"), never just its number. No word limit, and `assemble.py` fails a sentence over the limit: what keeps it short is what it leaves to its details, and the cold read judges it |
| `more` | on a click on the part (a paragraph disclosure, `details.pt`), or `null` | the body of the part, which explains its core further: each fact with its consequence ("…, so the dialog stays busy"); `file:line` allowed, as many as the evidence path needs; one point per paragraph, a bold lead where it holds several points; a list stands here, never in the core; code as a paragraph that is only a reference to a place in the change, or as a block between two lines of three backticks (Code in the details, below) |

A part whose core says everything has `more: null`. `comment.text` is
`null` when the finding has GitLab comments (the comments are its core) and
a pair when it has none. The comment part opens on a click like every other
part: its summary is the GitLab comments, each with its Copy button, its
details the cause in the code; the disclosure has no label of its own, since
it is no longer version of the comment but its explanation. 3.5 lists the
comments without the details. Under the place line of each `line` comment stand,
always visible, the lines it marks in GitLab,
from `change.diff`, with up to three lines of context inside their hunk,
on a code block that follows the theme, as GitLab shows code, the marked
ones as a selection: one box around the consecutive marked lines, its
border the page's `--accent`, inside a blue a little stronger than
`--accent-soft`, the text not bold, and
the number of the comment's side
(`assemble.py` `comment_lines`; on the card and in 3.5 alike); a `file`,
`mr` or `thread` comment, or a run without `change.diff`, has none. No
writer writes them. A Blocker always has `comment.more` with the
path through the code, at least one `file:line` up to the faulty spot, and
`evidence.more`: what the review read or ran and how the reader can check it
again (a file to read, a test, a request, a command). The GitLab comment
keeps its own `Suggestion:` (DE `Vorschlag:`), since it is posted to the
author as a proposal; a `problem` with `fixOpen` has none, and a `question`
or an `unchecked` finding ends with `Question:` (DE `Frage:`) instead
(gitlab-comments.md, What it says).

**Code in the details.** Code stands in a part's details where it is the
evidence: in the comment, in the example of an `improvement`, in the
evidence when a test or a command gives the output; never in the context,
the reason or the effort. A place in the change is shown by a paragraph
that is only its reference in backticks, `` `path:N` `` or `` `path:N-M` ``
(the path as `change.diff` names it, or its end when only one file of the
diff ends in it), the same in both languages: the page shows that range's
lines from `change.diff` under it, on the code block of the comment
lines, numbered on the new side, nothing marked (`assemble.py`
`with_code_refs`). No writer copies code of the change, so what the page
shows is what the change holds: `assemble.py` fails a code block whose
lines, two or more or one of 20 characters or more, stand one after
another in the diff, and names the reference that shows them. Code the change does not touch, or lines
it removes, is copied as a block between two lines of three backticks, its
`file:line` in the sentence before it. The comment's details show the code
of every place they name, so the reader sees what the comment refers to
without opening the code: each place in the diff outside the lines the
comment marks has its reference paragraph, and none repeats the marked
lines, which stand under the place line. A place the GitLab comment names
("lines 26–35", a method it calls) is named in the details too, and so
gets its code.

A finding with `triggers` (SKILL.md §4, Merge) shows every trigger in
`parts.example.more`, so no reader misses a reason the fix has to cover. Its
title `t` names the effect all triggers share. The core of its example
names what the triggers share and how many there are ("in two cases: …");
its details list them, one line per trigger in `triggers` order, each
starting with "- " and naming the case and its wrong result. The renderer
makes a list only of a paragraph whose every line starts with "- ", so the
list stands alone, with blank lines around it. The example's core names the
worst wrong result. `assemble.py` checks that `parts.example.more` lists at
least as many items as `triggers` holds, per language.

Which record fields a finding needs, and what its title says, follows its
kind; a record field that has nothing to say is left out, never filled:

| Kind | Title | `trigger` | `impact` | `cause` | `fix` | `evidence` |
| --- | --- | --- | --- | --- | --- | --- |
| `problem` | what breaks | when the effect depends on a situation; left out when it always holds (a missing test, a design flaw) | required | required | required | required |
| `question` | the decision | when it matters, if needed | required: what depends on the answer | required: what raises it | required: the options | required |
| `improvement` | what gets better | when it pays off, if needed | required: who gains | required: what the code does today | required | required |
| `nit` | the change | – | – | the rule it follows, if needed | the places, if needed | if needed |
| `note` | the information | – | – | its context, if needed | what to do, if anything | if needed |

The card holds all six parts whatever the record leaves out: a `nit`'s
example is the two wordings, a `note`'s the case it applies to.

`trigger`, `impact`, `cause`, `fix` and `evidence` in `findings.json` stay the consolidated
finding as settled in step 4: the record, which no writer changes and which
`data.json` does not carry. The findings writer writes each card's parts
from it, the explorer's trace (for the context) and the checks' outputs, and
adds no facts. In every text field, identifiers,
paths, routes and keys stand in backticks and render as code; a blank line
starts a paragraph, a block of lines starting with "- " becomes a list, a
block of lines starting with "1. " a numbered list, a block between two
lines of three backticks (in a `more` only) a code block, and a paragraph that
opens with `**…**` gets that as its bold lead. The person who uses what the subject
changes is "a user" or "the user" (DE "ein User", "der User") in every text
of the report, the explanation sections included, never a collective word
such as "staff"; another role keeps its own name (a customer). A value chosen
only to illustrate (a date, a name, a number the code does not contain) is
marked as an example ("e.g. 01.01.2027", DE "z. B. 01.01.2027"); a value from a
reproduction is named as that ("the reproduction's date 2026-01-01"). A key
combination names every platform the code binds ("Ctrl+Z / Cmd+Z").

Order: the order of the page, so a reader finds `F<n>` by scrolling: by
topic in the order of `topics`, `cross` last (one group for code files);
within a topic blocking, then non-blocking; within a severity by kind
(question, problem, improvement, nit, note: a question first, since its
answer can still settle a finding or turn it into a problem, SKILL.md §9);
within a kind by weight. Ids
are `F<n>` in that order, free of severity and kind, and never change on a republish. After the
first publish the orchestrator sets `meta.published: true`; a finding
re-graded after that keeps its id and its place in `findings.json`, and
`assemble.py` then skips the order check; the report still shows the cards
by severity and kind, within a group in list order. No value from a secret file in any field; a closing
`script` tag in a string is safe, since `assemble.py` escapes every `<` in the
data it writes into the report.

## Open questions for the author, what works well (3.3, 3.4)

Bullets, as EN/DE pairs. Praise names the concrete mechanism, not "good tests".
3.4 is one list of 1 to 3 points (`GOOD_POINTS_MAX`), each one line of at most
20 words (`GOOD_POINT_WORDS_MAX`), no paragraphs or details; `assemble.py`
checks it. The points also close the review summary at the end of 3.5, so
each reads on its own. Praise stays here: no finding has a `praise` kind.

## GitLab comments (3.5)

Subsection 3.5, the last of the assessment, always visible. Every
`gitlab` entry of the visible findings, grouped by
file in path order (the MR's file list), by line within a file, general MR
comments last. Each entry links back to its finding and has a copy button that
copies the prefixed text; where the viewer blocks the clipboard, the button
selects the text for Cmd/Ctrl+C. It follows the four filter rows, so
"Blocking" with "Open" shows exactly the comments still to be posted before a merge.
The subsection ends with the review summary, copyable in both languages:
the summary text of [gitlab-comments.md](gitlab-comments.md), Review
summary, for the findings' severities, then "What works well:" with the 3.4
points. The same box stands under the verdict, where a reader sees it
first. The reminder after drafted comments
([gitlab-comments.md](gitlab-comments.md), Handing the review to the user)
uses the summary text alone, computed from the user's drafts and open
threads; the box is for comments posted by hand from the report.
`assemble.py` builds both boxes from `findings.json`, the run's comment
convention and `good.html`; no writer writes them.
For a subject without GitLab comments the subsection holds one line instead: "No GitLab
comments for this subject type." / "Keine GitLab-Kommentare für diese Art von
Gegenstand."

## Tests and checks (4.1)

A table: check, result pill (green, red, skipped), one line of detail. One row
per suite, lint run, build, merge test, promotion checks, and the final
`git status`. Say what was not run and why; what could run here but did
not is also a `notRun` entry, which the box under the banner shows.

## Method and sources (4.2)

First, the two lines `assemble.py` builds from `meta.effort`, one per phase,
for example "Review, 30 min: 9 reviewers (7 Claude, 2 Codex) and
15 investigators (Claude)." and "Report, 18 min: 3 writers (Claude)." Then
the line Further sources / Weitere Quellen from `meta.reference` (ADRs, rule
files, documents, other tickets the review read; left out when empty). Then
the line Comment convention / Kommentarkonvention, which `assemble.py`
writes from `meta.commentConvention`: the preset's label, linked to its
source (left out for a subject without GitLab comments). Then a
table: source with tool version, what it did, run time, how many findings it
raised, how many of those only it raised (`–` for investigators and tests;
the explorer counts the findings its discrepancy list raised). The column headers, exactly: Source / Quelle, What
it did / Was sie tat, Run time / Laufzeit, Findings raised / Findings
gemeldet, Found by no other source / Von keiner anderen Quelle gefunden. The writer's first paragraph, after the effort lines: the depth (`standard`,
`deep`), what its verdict covers and what it does not search (SKILL.md §2, Regions), and the extra runs by Codex: the scopes in their
fixed order and which got a Codex run, and any run skipped at its usage limit. Report text names Codex
by its product name; "foreign" is the skill's own word and never appears in the
report, in German never "Fremdlauf". One row per reviewer run (one per scope
for Codex), explorer, investigators, the orchestrator's
own test and lint run, earlier review. Note
tool failures honestly (a reviewer that ran empty, a rerun, a foreign run
truncated or skipped after its quota or auth failed). One paragraph on
consolidation: same root cause equals one finding, checks by severity as the
check table in SKILL.md §4 sets them for the run's depth (every Blocker
checked by its own investigator, or `unchecked` after it failed for good;
severity from the investigators' final severities, a Blocker standing when two
disagree across the Blocker line; a claim refuted only when every
investigator refuted it),
refuted claims named here, every id withdrawn after publish (`notes.withdrawn`, "fixed in <sha>" after an update at a new sha), for an updated report each run in `meta.runs` with its date and sha and which findings each raised, severity from the investigators' final severities; how many side findings the investigators named and how many became findings (`notes.sideFindings`); for an MR, the threads: how many the run read (after the reviewers, who did not see them), how many findings they matched and with which result (settles, leaves, decision), how many threads no finding matched and what their batch found (`notes.threads`), or that the fetch failed; for GitLab comments, the cold read (`notes.coldRead`): how many comments and cards a reader without the report read, in how many rounds, how many unclear references, comments whose first paragraph is not their core, words or parts a comment loses nothing without, translated German sentences and differences between the languages it named, how many were fixed, and each one left with its reason; and each cold read after the publish (`notes.coldReadAfterPublish`): the findings whose texts it read, how many items it named and fixed, and each one left. This is the only place a
source is named; the findings below carry no attribution.

The consolidation paragraph also names what no run covered: failed runs,
`unchecked` claims, at `deep` the claims only the tests raised (they come
after the blind foreign rating and get none), and foreign runs without
repository access. Section 4 never says that no Blocker is left.

## Footer

Where the worktree is, where the copy of the report and the raw reviewer outputs
lie, the date of consolidation, and the command that resumes the orchestrator's
Claude session, with a copy button: `cd '<worktree>' && claude --resume
<session id>`. The resumed session works in the directory it is started from,
so the command moves into the review worktree, where the branch and the run
folder lie; `claude --resume` finds a session from any worktree of the same
repository, also one started in the main checkout. For files, which have
no worktree, it moves into the start directory.
[tooling.md](tooling.md) shows how to read the values. The command is the same
text in both languages.

## What assemble.py checks

`python3 <skill dir>/assemble.py "$SP/report"` builds `review.html` from the
template, the fragments and `data.json`, and checks it. `data.json` is
parsed, never executed, and the report carries exactly the checked array,
each card with the proof word's key and the effort level added from
`findings.json` (`page_cards`), which the cold read input adds the same way,
each `line` comment with the lines it marks from `change.diff`
(`with_comment_lines`), and each card with the lines of its code
references (`with_code_refs`).
`test_assemble.py` holds a failing case for each check listed here:

- against `findings.json`: same ids F1..Fn (gaps only for ids in
  `notes.withdrawn` after publish, and a withdrawn id never reused), the order by severity and
  kind, severities, kinds (only the combinations the kind table allows), `proposed`,
  aspects, packages, locations, `tickets` (Jira keys, the same in `data.json`);
  `topics` for a change, none for code files (at least one, ids `T<n>` unique, never `cross`, each name a
  non-empty pair, `approach` a boolean, `files` a non-empty list), every
  finding's `topic` an id of `topics` or `cross`, and `subject.html`'s
  `#topics` linking every topic exactly once, in the order of `topics`, and no
  other `#topic-` target;
  on every finding a `reason` of `broken-intent`, `gap`, `vulnerability`,
  `code-health`, `missing-test`; a `proof` of `reproduced`, `traced`,
  `quoted`, `searched` on every checked finding and none on an `unchecked`
  one; an `effort` with a `level` of `small`, `medium`, `large`,
  `unclear`, `none` (`none` on every `note` and only there) and a
  non-empty `text`;
- the card shape: `t` and `parts` with exactly `context`, `example`,
  `reason`, `evidence`, `effort` and `comment`, each
  `{"text": [en, de], "more": [en, de] | null}`, `comment.text` `null` when
  the finding has GitLab comments and a pair when it has none; no record
  key (`trigger`, `impact`, `cause`, `fix`, `evidence`, `reason`, `proof`,
  `effort`) outside `parts` in `data.json`; a card with the earlier `fields`
  fails once, asking for the findings writer to run again;
- the card text: no `file:line` in a `text`; no `text` that starts with its
  label (Context, Example, Reason, Evidence, Effort, Comment; Kontext,
  Beispiel, Grund, Beleg, Aufwand, Kommentar) or, in the evidence and the
  effort, with the word the page puts before it; each `text` one paragraph
  without a list (no word count, at most two sentences, the context three:
  the cold read judges the core); a Blocker with a `file:line` in
  `parts.comment.more` in each language and a `parts.evidence.more`; a
  `principle` named in the English `parts.reason.text`; a finding with
  `removes` names each removed id in its `parts.context.text`, each removed
  finding names it back in its own, in each language, and every id in
  `removes` is another finding;
- the code in the details, with `change.diff`: every code reference
  paragraph names lines of one hunk of a file of the diff (a path end
  naming one file only); in `parts.comment.more` none overlaps the lines a
  `line` comment of the card marks, and every `file:line` it names inside
  the diff and outside those lines lies in the range of one of its
  reference paragraphs, in each language; in every part's details no code
  block copies consecutive lines of the diff, two or more or one of 20
  characters or more (new side, indentation aside);
- the verdict: `verdict.word` fits the open Blockers, a lead `<strong>`
  verdict word agrees with it, each language names every open Blocker in id
  order and no id that is not a finding;
- every finding in `findings.json` with an id, a severity, a kind, an aspect and a package (else
  it stops before the other checks); `check` one of `batch`, `investigator`,
  `investigator2`, `unchecked`; `mrUrl` an `https://` URL, set only for an `mr`; `slackUrl`, when
  given, the link of a Slack message; `gitlab`, when
  given, matching the subject type; `meta.headAtPublish`, when given, a sha
  next to a sha in `meta.state`; `meta.effort`, when given, both phases with
  ISO times (time zone included, `ended` not before `started`) and run counts
  per model under known roles; no "foreign" or "Fremd…" in the method section;
- the check a finding needs by the check table in SKILL.md §4 (the stronger
  of what `proposed`, the final severity and `meta.depth` need), or a
  stronger one, or `unchecked` (`required_check` in `assemble.py`);
- on every checked finding `authorDecides` (`YES`, `NO`) and `stepElsewhere`
  (`NONE`, `DECLARED`, `UNDECLARED`), and no `question` with `authorDecides:
  "NO"` unless `stepElsewhere` is `UNDECLARED`;
- for a branch, MR or PR subject, every finding has 1 or 2 GitLab comments,
  every kind included; no comment text starts with a prefix, every
  comment opens with its core (one sentence as the first paragraph; a
  `problem` or an `improvement` with the finding or what the code does
  today as a paragraph of its own before `Suggestion:`), and
  `Suggestion:` / `Vorschlag:` stands only in a `problem` or an
  `improvement`, always in an `improvement`;
- for a branch, MR or PR subject, `meta.commentConvention` (absent:
  `google`) names a usable preset in `comment-conventions/`: every allowed
  pair of severity and kind and no other, blocking recognisable
  ([gitlab-comments.md](gitlab-comments.md), Prefix);
- 3.4 one list of 1 to 3 points per language, each at most 20 words;
- every text inside a language block, every block a complete EN/DE twin
  whose German text is no copy of the English one (the same text with three
  or more words that are not code, a name or `file:line`, one of them in
  lower case; the same for every pair in
  `data.json`, `text` and `more` included, and every GitLab comment), the
  fixed subsections present and first, in order (`#today` in section 1;
  `#goal`, `#approach`, `#topics`, `#flow` in section 2,
  `#goal`, `#approach`, `#flow` for code files), no table, figure or callout in `#goal`, no `data-level` block in a
  fragment, the paragraph disclosures of every fragment (`check_paragraphs`
  from `page_check.py`: one level, never nested, a summary with an EN and a
  DE `.ptxt` and exactly one `.more-body`, no figure or table in either), in
  every subsection no `file:line` in the visible text, no visible paragraph of more than two sentences, and per disclosure at most three `file:line`, a `file:line` (a path with a file extension or a known
  extensionless name such as `Dockerfile`; a host:port is none), link or
  `<cite>` in every subsection of sections 1 and 2 in each language view; a
  twin of void elements (`<img>`) needs no text;
- the fragment shape: no `<section>`, no `<h2>`, no id twice in the report, no fragment id `F<n>` or
  `glc-F<n>` (reserved for the cards and the GitLab list); every `.subsec`
  has an id and an `<h3>` first and is in the table of contents;
- the GitLab rules: `line` and `file` anchors inside the diff, an `mr`
  comment with a `path` naming `<file name>:<line>` (or the file name
  without `startLine`) in both texts, a range
  (`endLine`) in one hunk and on a `line` comment only, the place fields
  each anchor needs (`path` and `startLine` optional for `mr` only; a
  `thread` comment has a numeric `note` and a `discussion`, no `path` or
  lines, and needs `mrUrl`; `note` and `discussion` on no other anchor), no old
  `at` field, limits,
  wording (a missing or empty `change.diff` is a printed note, and the
  anchors are then not checked); `Sie` or `Ihr…` after `.`, `!`, `?` or `:`
  counts as sentence-initial;
- a finding with `triggers`: at least two, each with a `trigger` and a
  `wrong` text; `parts.example.more` lists at least one item per trigger in
  each language; each GitLab comment has one "- " line per
  trigger, three at most, in each language;
- with GitLab comments, `notes.coldRead` in its shape: `comments` the number
  of comments in `data.json`, `cards` the number of cards (until the first
  publish; after it both stay as read, so a finding withdrawn or added
  later changes neither), `rounds` 1 or 2, `fixed` plus the entries of
  `left` the sum of `items`, each entry of `left` "F<n> <type>: <reason>"
  for a finding of the report; a report published before the cold read
  existed passes without it, with a printed note;
- with `notes.coldRead`, each language of `method.html` names it: the
  `comments` and `cards` numbers, the `fixed` number when it is not 0, and every finding
  id that starts an entry of `left`;
- `notes.coldReadAfterPublish`, when given, a list and only after the first
  publish; each entry with `findings` (ids of the report), the five
  `items`, `fixed` plus the entries of `left` the sum of `items`, each entry
  of `left` "F<n> <type>: <reason>" for one of its findings; each language
  of `method.html` names every id of its `findings` and its `fixed` number
  when it is not 0;
- after a publish (`<SP>/state/published-labels.json`, which
  `--mark-published` writes from the findings files of the publish folder
  once each is recorded as sent): every comment or card whose visible text
  differs from the published one belongs to a finding an entry of
  `notes.coldReadAfterPublish` names;
- `notRun` a list, each entry with a non-empty `what`, `why` and `how` and a
  `findings` list of ids of the report; a run without it fails, unless the
  report was published before `notRun` existed (a printed note then says
  the proof word was not checked);
- for a finding whose `proof` is not `reproduced` (an `unchecked` one
  included), no affirmative "reproduce" in any form in its `evidence` in
  `findings.json`, its `parts.evidence.text`, `parts.evidence.more` or
  GitLab comments, in either language (Findings 3.2, Evidence);
- each language of `method.html` names every finding id that starts an
  entry of `notes.withdrawn`;
- no `TODO-DE` left in `data.json`, a fragment or `manual.json`: the
  placeholder a writer puts in the German side of a text it changed after
  the translator ran ([tooling.md](tooling.md), Translators);
- no active content in a fragment: no script, handler or SMIL animation, no
  attribute given twice on one tag, no outside URL in an attribute that loads
  a resource (`src`, `href` on any tag but `<a>`, and the like), and in CSS
  (a `<style>` or a `style`, `fill`, `stroke`, `filter`, `mask`, `clip-path`,
  `marker-*` or `cursor` attribute, CSS escapes decoded) no `@import`, no
  `expression(` and no `url(`, `image(`, `image-set(`, `-webkit-image-set(`,
  `cross-fade(` or `src(` that points anywhere but into the report (`#id`);
- the manual tests: `manual` present for a branch, MR, PR or patch (`null`
  when nothing runs; left out for files; missing in a report
  published before manual tests existed is a printed note); step ids `M<n>`, unique, never an id from
  `manual.withdrawn`, and after publish every id in `notes.manualPublished`
  still a step or withdrawn; `manual.json` with the same ids in the same
  order, every text a translated `[en, de]` pair whose English is the
  `findings.json` text;
- `meta.ticket` a ticket key and `meta.name` at most 40 characters, when
  given (a missing name is a printed note);
- the inline scripts parse; `findings.json`, `data.json` and `manual.json`
  are readable JSON (a broken one is named with line and column);
- the data payload is written one finding per line; no line of `review.html`
  over about 45 KB, the most one Read part holds;
- the publish folder `publish/`: `index.html` with `report.css`, `report.js`,
  `findings.js`, `manual.js` and `slots/<slot>.js` (a file over about 180 KB
  cut into `<name>-1.js`, `<name>-2.js`, …; files the page no longer loads
  removed), the same document as `review.html` (`test_assemble.py` rebuilds
  one from the other); "changed since last publish" against
  `publish/manifest.json`, which `assemble.py --mark-published` writes after
  each batch for that batch's files; "publish batches" for those files, each
  batch with `index.html`, at most about 230 KB, with line ranges; no line of
  a publish file over about 45 KB, and `index.html` at most about 50 KB.

Language blocks and ids are counted on the parsed report, so markup quoted in
a code sample or an attribute value counts as text.

The page checks that `assemble.py` runs on the fragments and the report (parser, twins, paragraph disclosures,
citations, active content, duplicate ids) come from `page_check.py` in the
`qubit-explanation-page` folder, which also checks a standalone explanation page.
