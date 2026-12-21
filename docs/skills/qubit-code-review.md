# qubit-code-review

Reviews a branch, merge request, pull request, patch or set of files with several independent reviewers and publishes a bilingual report.

Skill file: [SKILL.md](../../qubit-code-review/SKILL.md)

## Flow

```mermaid
flowchart TD
    A["Subject: branch, MR, PR, patch, files<br/>or a Slack review request"] --> B["1 Frame: from a Slack or MR link, claim someone else's MR first;<br/>then worktree, target, sources, standards"]
    B --> Q{"Something unclear?"}
    Q -->|"yes"| U["Ask the user"]
    U --> B
    Q -->|"no"| C["2 Pick depth and roster"]
    C --> DK{"deep: a file a container runs<br/>or a full stack, and Docker off?"}
    DK -->|"yes"| DQ["Ask: start Docker now<br/>or go on without it"]
    DQ --> D
    DK -->|"no"| D["3 Dispatch all reviewers in parallel<br/>same prompt, no hints;<br/>tests start in their own worktree"]
    D --> E["4 Consolidate: merge, grounding check,<br/>investigators, severity, kind, aspect"]
    E --> F["5 Findings list in chat"]
    F --> G{"skip-report?"}
    G -->|"yes"| Z["Done"]
    G -->|"no"| H["6 Writers, one translator each,<br/>English cold read beside the translation"]
    H --> I["assemble.py checks"]
    I -->|"fails"| H
    I -->|"passes"| J["Publish and pin the report<br/>(publish target)"]
    J --> NR{"Something could run here<br/>but did not (notRun)?"}
    NR -->|"yes"| NQ["Ask: run the open checks now?<br/>yes: run them, republish"]
    NQ --> K
    NR -->|"no"| K["Comments become GitLab drafts<br/>(by hand or through the API)"]
    K --> G2["The user submits the review in GitLab:<br/>summary pasted, Approve or Request changes"]
    G2 --> S["hand-back: outcome read from GitLab,<br/>ticket back, Slack reaction"]
    S --> L["Author answers or pushes fixes"]
    L --> M["re-review: replies as drafts"]
    M --> G2
```

From dispatch until the report is published the run asks nothing; open points go into the method section. After the publish it asks one question when a check, a suite or the full stack could run on this machine but did not: run the open checks now? The report shows those under the verdict as "Not run", and each finding they would settle carries a red mark beside its proof word.

## Who reviews

```mermaid
flowchart LR
    subgraph S["standard"]
        S1["Core reviewer<br/>whole subject"]
        S2["Architecture reviewer<br/>reads beyond the diff"]
        S3["Lane reviewer per area<br/>up to 4"]
        S4["Requirements reviewer"]
        S5["Explorer: traces only"]
        S6["Codex: whole subject + architecture"]
    end
    subgraph D["deep adds"]
        D1["Attacker lens x2"]
        D2["Consumers lens x2"]
        D3["Production lens x2"]
        D4["Codex: lenses, lanes,<br/>blind severity rating"]
        D5["Own investigator per finding<br/>second one on doubt"]
        D6["Follow-up per Blocker"]
    end
    S --> D
```

`standard` covers the change and what it reaches directly. `deep` adds stored data, attacker paths, partners, rollout and the running system.

## Severity: Blocker or not

```mermaid
flowchart TD
    R["Reviewers propose"] --> P{"Strongest proposal"}
    P -->|"blocking"| I1["Own investigator:<br/>does a Blocker reason hold?"]
    P -->|"possibly-blocking"| I2["Own investigator:<br/>does the change create the trigger?"]
    P -->|"non-blocking"| I3["standard: batch investigator<br/>deep: own investigator"]
    I1 --> V{"Investigator decides"}
    I2 --> V
    I3 --> V
    V -->|"a: broken intent or gap in live use"| B["Blocking"]
    V -->|"b: vulnerability"| B
    V -->|"c: worse code health"| B
    V -->|"d: new feature without a test"| B
    V -->|"open question, one answer is a Blocker"| B
    V -->|"none holds"| N["Non-blocking"]
    B --> M{"Any blocking finding open?"}
    N --> M
    M -->|"yes"| X["not approved"]
    M -->|"no"| Y["approved"]
```

The orchestrator never sets a severity; only an investigator does. Data key: `severity` = `blocking` or `non-blocking`.

## Kind and aspect

```mermaid
flowchart LR
    F["Finding"] --> SEV["Severity<br/>what it means for the merge"]
    F --> KIND["Kind<br/>what it needs from the author"]
    F --> ASP["Aspect<br/>what part of the review it falls under"]
    SEV -->|"Blocking"| K1["problem, question"]
    SEV -->|"Non-blocking"| K2["problem, question,<br/>improvement, nit, note"]
```

Severity is decided first; the kind is picked among those the severity allows. The aspect is independent of both.

| Kind | Needs from the author |
| --- | --- |
| `problem` | a fix: something is wrong or missing |
| `question` | an answer only the author can give |
| `improvement` | a consideration: works, another way is better |
| `nit` | a wording touch |
| `note` | nothing: information only |

| Aspect | | |
| --- | --- | --- |
| Functionality | Architecture | Design |
| Security | Operations | Performance |
| Usability | Tests | Documentation |
| Style | | |

## A second review of the same MR

The skill finds earlier reports of the MR in every review worktree and asks first. The choices come most likely first; none is marked as recommended. In Update and New report the reviewers run blind.

| Choice | After the review | Report |
| --- | --- | --- |
| Re-review | only without a depth, when comments of a published run were posted: checks those comments ([Re-review](#re-review)) | none |
| Update | earlier findings matched and re-checked at the new commit; none dropped for not being found again | the earlier link |
| New report | no matching | a new link |
| Stop | nothing; the user checks the worktree first | none |

An update runs in the earlier worktree when it is clean and not behind a rebase, else in a new one that takes a copy of the earlier run.

## Finding card

The card lets a reader who does not know the code understand the finding without asking. The title says what happens. Every card holds the same six parts, whatever its kind; each opens with its core, and its details hold the rest.

| Part | Core | Details |
| --- | --- | --- |
| Context / Kontext | how the mechanism works, what the change wanted, whether the code is new | – |
| Example / Beispiel | the case with concrete values (a question: its two answers; an improvement: code before and after) | the steps |
| Reason / Grund | why it is a finding: broken intent, gap, vulnerability, code health, missing test | the investigator's reasoning |
| Evidence / Beleg | how it is proven: reproduced, traced in the code, quoted or searched | the proof and how to check it again |
| Effort / Aufwand | the fix's level (small, medium, large, unclear, none) and its facts | every option with its effort |
| Comment / Kommentar | the GitLab comment as posted | the cause in the code, with the code of every place it names |

There is no confidence level: a finding the review cannot decide is a question, so every other finding is proven, and the evidence says how.

## From finding to GitLab comment

```mermaid
flowchart LR
    F["Finding<br/>severity + kind"] --> C{"Profile key<br/>commentConvention"}
    C -->|"google, the default"| G["google.json"]
    C -->|"conventional-comments"| CC["conventional-comments.json"]
    G --> P["Prefix"]
    CC --> P
    P --> T["Comment: **Prefix:** text"]
```

| Severity | Kind | `google` | `conventional-comments` |
| --- | --- | --- | --- |
| Blocking | problem | no prefix | `issue (blocking)` |
| Blocking | question | no prefix | `question (blocking)` |
| Non-blocking | problem | `Optional` | `issue (non-blocking)` |
| Non-blocking | question | `Optional` | `question (non-blocking)` |
| Non-blocking | improvement | `Optional` | `suggestion (non-blocking)` |
| Non-blocking | nit | `Nit` | `nitpick (non-blocking)` |
| Non-blocking | note | `FYI` | `note (non-blocking)` |

The model stores only the keys; the presets live in [`comment-conventions/`](../../qubit-code-review/comment-conventions/).

## Re-review

```mermaid
flowchart TD
    A["Find the published run"] --> B["Collect threads, replies, new commits"]
    B --> C["Match each thread to its finding"]
    C --> D["One checker per thread, in parallel"]
    D --> E["List: Settled / Open or to clarify,<br/>reply drafts, verdict, CI"]
    E --> Q{"One question:<br/>resolve? draft replies?"}
    Q -->|"approved"| R["Resolve, reopen, add reply drafts"]
    Q -->|"no"| Z["Nothing posted"]
```

The posted comment is the measure, not the finding. The replies are drafts; the user submits them in GitLab, which decides the approval. Merging stays with the user.

## Claim and hand back

A review of someone else's MR started from a Slack link or an MR link is claimed as soon as the MR and its ticket are known, before its worktree is created, and handed back after the user submitted it in GitLab ([claim.md](../../qubit-code-review/claim.md), [hand-back.md](../../qubit-code-review/hand-back.md)). The skill never posts a comment directly: every comment, reply and summary is a GitLab draft, so the author gets one notification per review. The skill publishes, approves and requests changes on no MR: the user submits every review by hand, and a run that drafted comments ends with a reminder that holds the summary to paste and the approval the comments allow.

| | Claim, when the review starts from a Slack or MR link | Hand back, `/qubit-code-review hand-back`, after the user's Submit review |
| --- | --- | --- |
| Asks | only when the MR already has another reviewer: second reviewer (ticket left alone) or take over | only when the author's account in the tracker is unclear |
| GitLab | the user added as reviewer | read only: the user's reviewer state decides approved (Approve) or not approved (Request changes, Comment); not submitted yet stops |
| Ticket | assigned to the user, moved to the review status | assigned back to the author, when it is the user's |
| Slack | `reviewReactions.started` (👀) | `approved` (✅) or `notApproved`, no reply in the thread; the user's other review reactions (👀, an earlier round's) removed, or named with the message's link to remove by hand |

The summary is a status line and a legend of the marks the comments use, never a count; it stands in the report under the verdict and at the end of the GitLab comments:

```text
**Not approved.**

- Unmarked: blocks the approval.
- **Optional:** a problem, question or suggestion; does not block the approval.
- **Nit:** a detail of naming or wording; does not block the approval.
- **FYI:** information; nothing to change.
```

The other status lines are **Approved with comments.** (with the legend of the marked types) and **Approved.** alone.

The legend names the same marks as the comments, with their meaning from the comment convention, so a team that does not know the convention can read them.

## Commands

| Command | Review | Report |
| --- | --- | --- |
| `/qubit-code-review [standard]` | depth `standard` | yes |
| `/qubit-code-review deep` | depth `deep` | yes |
| `/qubit-code-review [standard\|deep] skip-report` | yes | no |
| `/qubit-code-review publish-report` | no | for a finished run |
| `/qubit-code-review re-review [<MR>]` | no, checks posted comments; without an MR, the one the current worktree's run reviewed, else the current branch's | no |
| `/qubit-code-review hand-back [<MR>] [<Slack link>]` | no, after the user submitted the review in GitLab: reads the outcome there, hands the ticket back and marks the Slack request | no |
