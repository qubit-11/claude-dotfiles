#!/usr/bin/env python3
"""Assemble the review report from the writers' fragments and check it against findings.json.

Usage: python3 assemble.py <report dir>
       python3 assemble.py --run-name <report dir>
       python3 assemble.py --mark-published <report dir> [<file> ...]
The first form reads <report dir>/findings.json, the fragments <slot>.html and data.json, writes <report dir>/review.html
and <report dir>/inline.js (the report's scripts, for the parse check). It prints a short check result; exit code 1 when any
check fails. The orchestrator reads only the check result.
The second form prints the run-folder name of the review from findings.json (key, ticket, name, date, short sha, run).
The first form also writes <report dir>/publish/ (the page and its files) and names the files that changed since the
last publish; how they go out is the publish target's (_publish/README.md). The third form, run after a publish with
the files it sent (or with none: the whole folder), records them as published (publish/manifest.json), and, once
every findings file is recorded as sent, the visible texts of the comments and cards in them
(<report dir>/../state/published-labels.json, for cold_read_input.py --since published and the check that a text
changed after the publish got a cold read of its own).
The page checks (parser, language twins, paragraph disclosures, citations, table of contents, active content) come from
qubit-explanation-page/page_check.py, which also checks a standalone explanation page.
"""
import hashlib
import html
import json
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

# the page checks belong to the explanation skill, whose page this report extends
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'qubit-explanation-page'))
from page_check import (  # noqa: E402
    REQUIRED_IDS,
    CHANGE_SUBJECT_IDS,
    FIXED_SECTIONS,
    FILE_EXTS,
    FILE_LINE,
    NEUTRAL_TAGS,
    LETTER,
    VOID,
    ACTIVE_TAGS,
    BAD_URL,
    URL_ATTRS,
    LOAD_ATTRS,
    EXTERNAL,
    BAD_CSS,
    CSS_ESCAPE,
    CSS_ATTRS,
    errors,
    fail,
    result,
    Tree,
    parse_html,
    walk,
    text_of,
    strip_code,
    untranslated,
    prose_of,
    check_twins,
    check_fixed,
    check_goal,
    check_paragraphs,
    sentence_count,
    PARAGRAPH_SENTENCES_MAX,
    check_subsections,
    check_citations,
    cites,
    view,
    subsec_of,
    check_language_owner,
    css_decode,
    active_content,
    duplicate_ids,
    lang_counts,
    is_listed_subsec,
    check_toc,
)

TEMPLATE = Path(__file__).with_name('review-report-template.html')
SLOTS = ['verdict', 'summary', 'background', 'subject', 'questions', 'good', 'checks', 'method', 'glossary']
# a card's parts, in render order, with the labels the renderer shows; every card holds every part, whatever its
# kind (report-sections.md, Findings 3.2), and no part's text starts with its label
CARD_PARTS = ['context', 'example', 'reason', 'evidence', 'effort', 'comment']
PART_LABELS = {'context': ['Context', 'Kontext'], 'example': ['Example', 'Beispiel'], 'reason': ['Reason', 'Grund'],
               'evidence': ['Evidence', 'Beleg'], 'effort': ['Effort', 'Aufwand'], 'comment': ['Comment', 'Kommentar']}
# the most sentences a part's core holds: the context explains a mechanism, every other core is one point
PART_SENTENCES_MAX = {'context': 3}
# the record of a finding in findings.json: data.json carries none of these keys, the card shows them as parts
RECORD_KEYS = ['trigger', 'impact', 'cause', 'fix', 'evidence', 'reason', 'proof', 'effort']
# why a finding is one: the Blocker reason its checks confirmed, for a non-blocking finding the closest (SKILL.md §4)
REASONS = ['broken-intent', 'gap', 'vulnerability', 'code-health', 'missing-test']
# how the checks proved a finding, and the word the evidence part opens with; an unchecked finding has no proof
PROOFS = ['reproduced', 'traced', 'quoted', 'searched']
PROOF_LABELS = {'reproduced': ['Reproduced', 'Reproduziert'], 'traced': ['Traced in the code', 'Im Code nachvollzogen'],
                'quoted': ['Quoted', 'Zitiert'], 'searched': ['Searched', 'Gesucht'], 'unchecked': ['Unchecked', 'Ungeprüft']}
# what the fix costs, and the word the effort part opens with; none for a note, which changes nothing
EFFORT_LEVELS = ['small', 'medium', 'large', 'unclear', 'none']
EFFORT_LABELS = {'small': ['Small', 'Klein'], 'medium': ['Medium', 'Mittel'], 'large': ['Large', 'Groß'],
                 'unclear': ['Unclear', 'Unklar'], 'none': ['None', 'Keiner']}
META = ['title', 'key', 'subject', 'subjectLine', 'state', 'author', 'reference', 'depth', 'date',
        'sources', 'lines', 'worktree', 'runDir', 'resume']
# the severity, the only thing the verdict depends on (SKILL.md, Severity)
SEVERITIES = ['blocking', 'non-blocking']
# what a source may propose; possibly-blocking is a proposal only, an investigator decides blocking or non-blocking
PROPOSALS = ['blocking', 'possibly-blocking', 'non-blocking']
# the kind of a finding, in report order (report-sections.md, Kinds); the GitLab prefix is the one the comment
# convention gives it (gitlab-comments.md, Prefix)
# a question first: its answer can still change the report around it
KINDS = ['question', 'problem', 'improvement', 'nit', 'note']
# the kinds a blocking finding may not have
NON_BLOCKING_KINDS = ('improvement', 'nit', 'note')
# what the page calls a kind and a severity: [en, de], in the order of KINDS and SEVERITIES
KIND_LABELS = {'question': ['Question', 'Frage'], 'problem': ['Problem', 'Problem'],
               'improvement': ['Improvement', 'Verbesserung'], 'nit': ['Nit', 'Nit'], 'note': ['Note', 'Hinweis']}
SEVERITY_LABELS = {'blocking': ['Blocking', 'Blockierend'], 'non-blocking': ['Non-blocking', 'Nicht blockierend']}
# the comment convention presets: the prefix of each (severity, kind) pair; meta.commentConvention names one
CONVENTIONS_DIR = Path(__file__).with_name('comment-conventions')
DEFAULT_CONVENTION = 'google'
# a ticket a finding refers to: a Jira key
TICKET_KEY = re.compile(r'[A-Z][A-Z0-9]+-\d+')
# the aspect filter: key and [en, de] label, in chip order
ASPECTS = [('architecture', ['Architecture', 'Architektur']), ('functionality', ['Functionality', 'Funktionalität']),
           ('complexity', ['Complexity', 'Komplexität']),
           ('security', ['Security', 'Sicherheit']), ('operations', ['Operations', 'Betrieb']),
           ('performance', ['Performance', 'Performance']), ('usability', ['Usability', 'Usability']),
           ('tests', ['Tests', 'Tests']), ('documentation', ['Documentation', 'Dokumentation']),
           ('style', ['Style', 'Stil'])]
# weakest first: batch, investigator (own), investigator2 (own plus a second);
# unchecked: an investigator failed three times (tooling.md, "Failed subagents"); 4.2 names the claim
STRENGTHS = ['batch', 'investigator', 'investigator2']
CHECKS = STRENGTHS + ['unchecked']
# two of the checks' # Facts, kept on every checked finding because a question rests on them (SKILL.md §4, step 5)
AUTHOR_DECIDES = ['YES', 'NO']
STEP_ELSEWHERE = ['NONE', 'DECLARED', 'UNDECLARED']


def required_check(proposed, severity, depth):
    """The weakest check SKILL.md §4 allows for a finding: the stronger of what its strongest proposal needs and what
    its final severity needs, so a finding a batch raised to blocking still needs its own investigator."""
    if depth == 'deep' or severity == 'blocking' or proposed in ('blocking', 'possibly-blocking'):
        return 'investigator'
    return 'batch'


# a finding in these aspects names the principle it breaks, or null when its check named none
PRINCIPLE_ASPECTS = ('architecture', 'complexity')
# a severity line names a finding only when it singles one out: no id ranges, never more ids than this in one line
SUMMARY_LINE_IDS_MAX = 3


ANCHORS = ['line', 'file', 'mr', 'thread']
# a finding's matched MR threads: the result its investigator's # Thread gave (SKILL.md §4, step 5, Threads)
THREAD_RESULTS = {'settles', 'leaves', 'decision'}
# verdict word -> its negative; the negative is required exactly when a Blocker is open
VERDICTS = {'approved': 'not approved', 'applicable': 'not applicable', 'fit for use': 'not yet'}
# the German verdict words the translator uses
VERDICTS_DE = {'approved': 'approved', 'not approved': 'nicht approved', 'applicable': 'anwendbar',
               'not applicable': 'nicht anwendbar', 'fit for use': 'einsatzbereit', 'not yet': 'noch nicht'}
# the explanation fragments: every subsection cites its source (a file:line in its details, a link or a <cite>)
CITED = {'background', 'subject'}
# a finding no part of the diff triggers (report-sections.md, Topics); its group comes after the topics
CROSS_TOPIC = 'cross'
CROSS_LABEL = ['Cross-cutting', 'Übergreifend']
NOT_APPROACH_LABEL = ['not part of the approach', 'nicht Teil des Ansatzes']
NONE_LABEL = ['none', 'keine']
TOPIC_ID = re.compile(r'T[1-9][0-9]*')
# the fixed subsections of section 2 for this run, set by check_topics: a change 2.1 to 2.4, code files 2.1 to 2.3
SUBJECT_IDS = [REQUIRED_IDS['subject']]
FINDING_ID = re.compile(r'\bF(\d+)\b')
RESERVED_ID = re.compile(r'^(glc-)?F\d+$')
# per subject type: the positive verdict word, the section 2 heading, what a Blocker holds, where a change goes; [en, de]
SUBJECT_TYPES = {
    'branch': ('approved', ['The branch', 'Der Branch'], ['holds the merge', 'hält den Merge auf'], ['in this branch', 'in diesem Branch']),
    'mr': ('approved', ['The MR', 'Der MR'], ['holds the merge', 'hält den Merge auf'], ['in this MR', 'in diesem MR']),
    'pr': ('approved', ['The PR', 'Der PR'], ['holds the merge', 'hält den Merge auf'], ['in this PR', 'in diesem PR']),
    'patch': ('applicable', ['The patch', 'Der Patch'], ['holds applying the patch', 'hält das Anwenden des Patches auf'],
              ['in this patch', 'in diesem Patch']),
    'files': ('fit for use', ['The code', 'Der Code'], ['holds their use', 'hält den Einsatz auf'],
              ['in these files', 'in diesen Dateien']),
}
# per subject type: the label above the heading, the first header row's label, the reviewed-up-to row's label and the
# word after its sha (None: meta.state shown as it is); [en, de]
HEADER_LABELS = {
    'branch': (['Branch review', 'Branch-Review'], ['Branch', 'Branch'], ['Reviewed up to', 'Geprüft bis'],
               ['branch head', 'Branch-Head']),
    'mr': (['Merge request review', 'Merge-Request-Review'], ['Merge request', 'Merge-Request'],
           ['Reviewed up to', 'Geprüft bis'], ['branch head', 'Branch-Head']),
    'pr': (['Pull request review', 'Pull-Request-Review'], ['Pull request', 'Pull-Request'],
           ['Reviewed up to', 'Geprüft bis'], ['branch head', 'Branch-Head']),
    'patch': (['Patch review', 'Patch-Review'], ['Patch', 'Patch'], ['Applied to', 'Angewendet auf'], None),
    'files': (['Code review', 'Code-Review'], ['Files', 'Dateien'], ['Version', 'Fassung'], None),
}
GITLAB_TYPES = {'branch', 'mr', 'pr'}
MANUAL_ID = re.compile(r'^M[1-9]\d*$')
# a subject with nothing to run has no manual tests
NO_MANUAL_TYPES = {'files'}
MANUAL_TEXT = ['do', 'expect']
# what the cold reader names in a GitLab comment (gitlab-comments.md, Cold read)
COLD_READ_TYPES = ('ref', 'core', 'excess', 'calque', 'mismatch')
# what a writer puts in the German side of a text it changed after the translator ran (tooling.md, Translators)
PLACEHOLDER = 'TODO-DE'
# the word "reproduce" in every form, English and German: it names only a run that showed the wrong result, the proof
# reproduced (report-sections.md, Findings 3.2, Evidence)
REPRODUCE = re.compile(r'reprodu(?:c|z|kt)\w*', re.I)
# where a clause ends: a sentence or clause mark, or a word that joins two clauses
CLAUSE_END = re.compile(r'[.;:!?,()\n]|\s(?:and|but|while|whereas|und|aber|sondern|doch|während)\s', re.I)
# a negation that takes the word back in its clause, per language [en, de]: English puts it before the word ("not
# reproduced", "could not reproduce"), German also after it ("reproduzierte den Fehler nicht"). "without" and "ohne"
# count only when they govern the word itself ("without reproducing it", "ohne ihn zu reproduzieren"), never when they
# govern a noun ("without a cache")
NEGATION_BEFORE = [re.compile(r"\b(?:not|never|no|cannot|unable)\b|n't\b|\bwithout\s+$", re.I),
                   re.compile(r'\b(?:nicht|nichts|nie|niemals|kein\w*|weder)\b|\bohne\b.*\bzu\s+$', re.I)]
NEGATION_AFTER = [None, re.compile(r'\b(?:nicht|nichts|nie|niemals|kein\w*|weder)\b', re.I)]
# an instruction, which claims no run
INSTRUCTION = [re.compile(r'\bhow to reproduce\b', re.I), re.compile(r'\bzum reproduzieren\b', re.I)]
# findings.json notRun: what could run on this machine but did not (SKILL.md §5, Not run); the box under the verdict
# banner and the mark beside the proof word of each finding an entry names
NOT_RUN_KEYS = ['what', 'why', 'how', 'findings']
NOT_RUN_MARK = '\x00notRun\x00'
NOT_RUN_LABEL = ['Not run', 'Nicht gelaufen']
NOT_RUN_CARD = ['not run', 'nicht gelaufen']
NOT_RUN_LINE = {'run': ['Run', 'Ausführen'], 'findings': ['Findings', 'Findings']}
TICKET = re.compile(r'^[A-Z][A-Z0-9]*-\d+$')
# the name leads the browser tab, which cuts the end off
NAME_MAX = 40
TRANSLIT = {'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss', 'Ä': 'ae', 'Ö': 'oe', 'Ü': 'ue'}
TOOL_OR_ID = re.compile(r'(?i)\b(codex|gemini|claude|agy)\b|\bF\d+\b')


def is_pair(v):
    return isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x.strip() for x in v)


def lang_pair(v):
    if isinstance(v, list):
        return '<span data-lang="en">' + html.escape(v[0]) + '</span><span data-lang="de">' + html.escape(v[1]) + '</span>'
    return html.escape(v)


EFFORT_PHASES = [('review', ['Review', 'Review']), ('report', ['Report', 'Bericht'])]
# meta.effort roles, in line order: key -> [en singular, en plural, de]; under each role a run count per model
EFFORT_ROLES = {'reviewers': ['reviewer', 'reviewers', 'Reviewer'],
                'raters': ['severity rater', 'severity raters', 'Schweregrad-Bewerter'],
                'investigators': ['investigator', 'investigators', 'Prüfer'],
                'writers': ['writer', 'writers', 'Schreiber']}


def effort_phase(phase, label, v):
    """[en, de] for one phase of meta.effort ("Review, 30 min: 11 reviewers (7 Claude, 2 Codex, 2 Gemini)"); None after a fail."""
    if not isinstance(v, dict):
        return fail('meta.effort.%s missing: it needs started, ended and runs' % phase)
    try:
        start, end = (datetime.fromisoformat(str(v.get(k, ''))) for k in ('started', 'ended'))
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError('no time zone')
        minutes = round((end - start).total_seconds() / 60)
    except ValueError:
        return fail('meta.effort.%s.started and .ended must be ISO 8601 times with a time zone' % phase)
    if minutes < 0:
        return fail('meta.effort.%s ends before it starts' % phase)
    runs = v.get('runs')
    if not isinstance(runs, dict) or not runs or any(r not in EFFORT_ROLES for r in runs) or not all(
            isinstance(m, dict) and m and all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in m.values())
            for m in runs.values()):
        return fail('meta.effort.%s.runs must map a role (%s) to a run count per model, e.g. '
                    '{"reviewers": {"Claude": 7, "Codex": 2}}' % (phase, ', '.join(EFFORT_ROLES)))
    en, de = [], []
    for role in (r for r in EFFORT_ROLES if r in runs):
        models = runs[role]
        total = sum(models.values())
        # one model: "15 investigators (Claude)"; several: "11 reviewers (7 Claude, 2 Codex, 2 Gemini)"
        which = ', '.join(models) if len(models) == 1 else ', '.join('%d %s' % (n, m) for m, n in models.items())
        words = EFFORT_ROLES[role]
        en.append('%d %s (%s)' % (total, words[0 if total == 1 else 1], which))
        de.append('%d %s (%s)' % (total, words[2], which))
    h, m = divmod(max(minutes, 1), 60)
    return ['%s, %s: %s.' % (label[0], '%d h %d min' % (h, m) if h else '%d min' % m, ', '.join(en[:-1]) + ' and ' + en[-1] if len(en) > 1 else en[0]),
            '%s, %s: %s.' % (label[1], '%d Std. %d Min.' % (h, m) if h else '%d Min.' % m, ', '.join(de[:-1]) + ' und ' + de[-1] if len(de) > 1 else de[0])]


def effort_line(meta):
    """4.2's first two lines, the runs and time of the review and of the report."""
    effort = meta.get('effort')
    if not isinstance(effort, dict):
        fail('meta.effort must be an object with review and report (report-sections.md)')
        return ''
    parts = [effort_phase(phase, label, effort.get(phase)) for phase, label in EFFORT_PHASES]
    if any(p is None for p in parts):
        return ''
    # one line per phase, so the report never continues the review's line
    return ''.join('<span data-lang="%s">%s</span>' % (lang, '<br>'.join(html.escape(p[i]) for p in parts))
                   for i, lang in enumerate(['en', 'de']))


def moved_note(meta):
    """The state row's warning when the subject's head at publish is not the reviewed sha in meta.state; '' otherwise."""
    head = str(meta.get('headAtPublish') or '')
    if not head:
        return ''
    if not re.fullmatch(r'[0-9a-f]{7,40}', head):
        fail('meta.headAtPublish must be a commit sha (7 to 40 hex characters)')
        return ''
    m = re.search(r'\b[0-9a-f]{7,40}\b', str(meta.get('state', '')))
    if not m:
        fail('meta.headAtPublish needs the reviewed sha in meta.state')
        return ''
    sha = m.group(0)
    if sha.startswith(head) or head.startswith(sha):
        return ''
    return '<span class="moved">%s</span>' % lang_pair([
        'New commits since this review: now at %s; the findings refer to %s.' % (head, sha),
        'Neue Commits seit diesem Review: jetzt bei %s; die Findings beziehen sich auf %s.' % (head, sha)])


def script_json(v):
    """JSON for a script element: no `<`, so no string can close the script."""
    return json.dumps(v, ensure_ascii=False).replace('<', '\\u003c')


def script_json_lines(items):
    """A JSON array with one element per line, so no line of the report outgrows what one Read call returns."""
    return '[\n' + ',\n'.join(script_json(x) for x in items) + '\n]' if items else '[]'


def load_data_json(path):
    """Parse data.json, the writers' findings array; it is data, never executed."""
    try:
        data = json.loads(path.read_text())
    except ValueError as e:
        # the position only: the message of a decode error never quotes the source
        fail('data.json is not valid JSON at line %d, column %d' % (getattr(e, 'lineno', 0), getattr(e, 'colno', 0)))
        return []
    if not isinstance(data, list) or not all(isinstance(f, dict) for f in data):
        fail('data.json must be an array of finding objects')
        return []
    return data


# ---------------------------------------------------------------- fragments


def check_structure(name, root):
    if name in REQUIRED_IDS:
        # a change has the topics as 2.3; code files have no diff and keep 2.1 to 2.3
        check_fixed(name + '.html', root, SUBJECT_IDS[0] if name == 'subject' else REQUIRED_IDS[name])
    if name == 'subject':
        check_goal(name + '.html', root)
    # the template owns every <section> and every <h2>, the subject's heading per subject type included, so the CSS
    # counter numbers five sections and the heading always fits meta.subjectType
    tags = [n['tag'] for n in walk(root)]
    if 'section' in tags:
        fail('%s.html: contains a <section>; the template supplies the sections' % name)
    if 'h2' in tags:
        fail('%s.html: %d <h2>, needs 0 (the template supplies every section heading)' % (name, tags.count('h2')))
    for n in walk(root):
        nid = n['attrs'].get('id', '')
        if RESERVED_ID.match(nid):
            fail('%s.html: id "%s" is reserved for the cards and the GitLab list' % (name, nid))
    if any('data-level' in n['attrs'] for n in walk(root)):
        fail('%s.html: a data-level block; the report has no reading levels: visible paragraphs, each with its '
             'details where they pay off (details.pt, qubit-explanation-page "Paragraphs and details")' % name)
    check_subsections(name, root)
    # every disclosure keeps the shape; the subsection rules (no file:line in the visible text, references and
    # paragraph lengths in the details) apply where a .subsec exists
    check_paragraphs(name, root)
    if name in CITED:
        check_citations(name, root)


def check_summary_ids(root, known):
    """The findings summary names no id that is not a finding."""
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        named = ['F' + m for m in FINDING_ID.findall(text)]
        for fid in sorted(set(named) - set(known)):
            fail('summary.html: the %s text names %s, which is no finding' % (lang, fid))


def check_verdict(word, blockers):
    """The verdict word fits the open Blockers; the banner itself comes from `verdict_line`."""
    if word not in VERDICTS and word not in VERDICTS.values():
        fail('verdict word %r is not one of %s' % (word, ', '.join(list(VERDICTS) + list(VERDICTS.values()))))
        return
    positive = word in VERDICTS
    if positive == bool(blockers):
        fail('verdict %r with %d open Blocker(s)' % (word, len(blockers)))


# verdict words whose banner text needs more than the word to stand alone; [en, de]
# the link of the Slack message that asked for the review (SKILL.md §1, Slack request)
SLACK_URL = re.compile(r'https://[a-z0-9-]+\.slack\.com/archives/[A-Z0-9]+/p\d{16}(\?[^\s"\'<>]*)?')
VERDICT_DISPLAY = {'not yet': ['Not yet fit for use', 'Noch nicht einsatzbereit']}


# 3.4 "What works well": a few points, one line each, so they also close the review summary (report-sections.md, 3.4)
GOOD_POINTS_MAX = 3
REVIEW_COMMENT_MARK = '\x00reviewComment\x00'
REVIEW_TOP_MARK = '\x00reviewSummaryTop\x00'
GOOD_POINT_WORDS_MAX = 20


def markdown_text(node):
    """A node's text as GitLab Markdown: code in backticks, the rest as plain text."""
    return ''.join(x if isinstance(x, str) else '`%s`' % text_of(x) if x['tag'] == 'code' else markdown_text(x)
                   for x in node.get('seq', []))


def good_points(root):
    """The 3.4 points per language: {'en': [text, ...], 'de': [...]}, one per list item, code in backticks."""
    out = {'en': [], 'de': []}
    for e in walk(root):
        lang = e['attrs'].get('data-lang')
        if lang in out:
            out[lang] += [' '.join(markdown_text(li).split()) for li in walk(e) if li['tag'] == 'li']
    return out


def check_good(root):
    """3.4 is a short list: one to GOOD_POINTS_MAX list items per language, each one line of at most
    GOOD_POINT_WORDS_MAX words, nothing else."""
    if any(e['tag'] in ('details', 'p', 'table', 'pre') for e in walk(root)):
        fail('good.html: "What works well" is a list only, no paragraphs or details (report-sections.md, 3.4)')
    for lang, points in good_points(root).items():
        if not 1 <= len(points) <= GOOD_POINTS_MAX:
            fail('good.html: the %s list has %d points, 1 to %d (report-sections.md, 3.4)' % (lang, len(points), GOOD_POINTS_MAX))
        for t in points:
            if len(t.split()) > GOOD_POINT_WORDS_MAX:
                fail('good.html: a %s point has %d words, at most %d: one line' % (lang, len(t.split()), GOOD_POINT_WORDS_MAX))


REVIEW_STATUS = {'approved': ['**Approved.**', '**Approved.**'],
                 'comments': ['**Approved with comments.**', '**Approved mit Kommentaren.**'],
                 'not': ['**Not approved.**', '**Nicht approved.**']}
UNMARKED = ['Unmarked', 'Ohne Markierung']


def review_summary(spec):
    """The review summary, [en, de]: the status line from the Blockers, then a legend of the marks the comments
    use, blocking first, each once in the preset's order, with its meaning from the preset; no count
    (gitlab-comments.md, Review summary)."""
    present = {(f.get('severity'), f.get('kind')) for f in spec['findings']}
    blocking = any(s == 'blocking' for s, _ in present)
    status = REVIEW_STATUS['not' if blocking else 'comments' if present else 'approved']
    if not present:
        return list(status)
    preset = load_convention(convention_name(spec))
    marks = []
    for severity in SEVERITIES:
        for kind, prefix in preset['prefix'][severity].items():
            if (severity, kind) in present and (prefix or '') not in marks:
                marks.append(prefix or '')
    out = []
    for i in (0, 1):
        lines = ['- %s: %s.' % (UNMARKED[i], preset['legend'][''][i]) if not m
                 else '- **%s:** %s.' % (m, preset['legend'][m][i]) for m in marks]
        out.append(status[i] + '\n\n' + '\n'.join(lines))
    return out


def review_comment(spec, points, top=False):
    """The closing review comment to copy at the end of 3.5, and once more under the verdict (`top`): the review
    summary and the 3.4 points, [en, de]; '' for a subject without GitLab comments."""
    if not gitlab_on(spec):
        return ''
    heads = review_summary(spec)
    labels = [('What works well:', 'Copy'), ('Was gut funktioniert:', 'Kopieren')]
    boxes = ''
    for i, lang in enumerate(['en', 'de']):
        text = heads[i]
        if points.get(lang):
            text += '\n\n' + labels[i][0] + '\n' + '\n'.join('- ' + t for t in points[lang])
        boxes += ('<div class="glc-box" data-lang="%s"><p class="glc-text">%s</p><button type="button" class="glc-copy" '
                  'data-copy="%s">%s</button></div>' % (lang, html.escape(text), html.escape(text), labels[i][1]))
    return ('<div class="%s"><p class="glc-file">%s</p>%s</div>' % (
        'review-top glc-review' if top else 'glc-review',
        lang_pair(['Review summary, to close the review', 'Review-Zusammenfassung zum Abschluss des Reviews']), boxes))


def check_verdict_short(root):
    """The verdict text is an abstract under the banner, without details to open; the findings summary (3.2) carries
    the findings, what the verdict covers stands in 4.2."""
    if any(e['tag'] == 'details' for e in walk(root)):
        fail('verdict.html: the verdict is an abstract without details; the findings carry them')


def check_summary(root):
    """The findings summary is an overview by severity, shorter than reading the cards, without details."""
    if any(e['tag'] == 'details' for e in walk(root)):
        fail('summary.html: the findings summary has no details; the cards carry them')
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        if re.search(r'\bF\d+\s*[–-]\s*F\d+\b', text):
            fail('summary.html: the %s text has an id range; name a finding only when the line singles it out' % lang)
    for e in walk(root):
        if e['tag'] == 'li':
            n = len(FINDING_ID.findall(text_of(e)))
            if n > SUMMARY_LINE_IDS_MAX:
                fail('summary.html: a severity line names %d ids, at most %d; the cards list them' % (n, SUMMARY_LINE_IDS_MAX))


def unchecked_line(findings):
    """The line under the findings summary naming the findings no investigator could check, from findings.json, so
    the reader knows where the review is unsure; '' when every finding was checked."""
    ids = [f.get('id') for f in findings if f.get('check') == 'unchecked']
    if not ids:
        return ''
    return '\n<p class="note">%s</p>' % lang_pair(['Not fully checked: ' + ', '.join(ids), 'Nicht vollständig geprüft: ' + ', '.join(ids)])


def check_verdict_abstract(root):
    """The abstract reads before the MR and the findings do: what the MR is for and the gist of the verdict, so no
    finding id and no code name."""
    if any(e['tag'] == 'code' for e in walk(root)):
        fail('verdict.html: the abstract names code; say what it means for a user or the system, in words')
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        ids = sorted(set(FINDING_ID.findall(text)), key=int)
        if ids:
            fail('verdict.html: the %s abstract names %s; finding ids belong in the findings summary (3.2)'
                 % (lang, ', '.join('F' + n for n in ids)))


# what the banner and the stats row already say: the verdict and the Blocker count
RESTATE = {'en': re.compile(r'\b(?:no|zero|0)\s+(?:open\s+)?blockers?\b|\b(?:not\s+)?(?:approved|applicable)\b', re.I),
           'de': re.compile(r'\b(?:kein|keine|0)\s+(?:offenen?\s+|offener\s+)?blocker\b|\b(?:nicht\s+)?(?:approved|anwendbar)\b', re.I)}


def check_verdict_no_restate(root):
    """The summary says only what the banner and the stats row cannot: never the verdict word or the Blocker count."""
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        m = RESTATE[lang].search(text)
        if m:
            fail('verdict.html: the %s text restates %r, which the banner or the stats row shows' % (lang, m.group(0)))


def ticket_base(meta):
    """The Jira browse URL of the run (meta.ticketBrowseUrl, from the profile); empty when unset."""
    return str((meta or {}).get('ticketBrowseUrl') or '').strip()


def link_text(frag, known, ticket, base=''):
    """Link the ids of known findings to their cards and the keys of the ticket's Jira project to Jira at `base`, in the
    text of a fragment only: never inside a tag, a link, code or pre. Without a base, keys stay plain."""
    key = re.compile(r'(?<![\w/.-])%s-\d+(?![\w-])' % re.escape(ticket.split('-')[0])) if ticket and base else None
    fid = re.compile(r'\bF\d+\b')
    out, skip = [], 0
    for part in re.split(r'(<[^>]*>)', frag):
        if part.startswith('<'):
            m = re.match(r'<(/?)(a|code|pre)\b', part, re.I)
            if m:
                skip += -1 if m.group(1) else 1
            out.append(part)
            continue
        if skip <= 0:
            if key:
                part = key.sub(lambda m: '<a href="%s%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
                    html.escape(base, quote=True), m.group(0), m.group(0)), part)
            pieces = re.split(r'(<a [^>]*>[^<]*</a>)', part)
            part = ''.join(p if p.startswith('<a ') else fid.sub(
                lambda m: '<a href="#%s">%s</a>' % (m.group(0), m.group(0)) if m.group(0) in known else m.group(0), p)
                for p in pieces)
        out.append(part)
    return ''.join(out)


def lines_changed(n):
    """The size of the change after the subject line, e.g. ` · 1,428 lines changed`; nothing without a count."""
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        return ''
    note = ['without lockfiles and generated code', 'ohne Lockfiles und generierten Code']
    return ' · ' + ''.join('<span data-lang="%s" title="%s">%s</span>' % (lang, note[i], text) for i, (lang, text) in enumerate(
        [('en', '{:,} lines changed'.format(n)), ('de', '{:,} geänderte Zeilen'.format(n).replace(',', '.'))]))


# what each aspect covers, short, from the aspect table in report-sections.md (Findings 3.2); [en, de]
ASPECT_TEXT = {
    'functionality': ['the change does what it intends, completely and without faults',
                      'die Änderung tut, was sie soll, vollständig und fehlerfrei'],
    'architecture': ['how the parts are cut and depend on each other, from server to class: modules, responsibilities, '
                     'dependency direction, boundaries, ADRs, a second mechanism',
                     'wie die Teile geschnitten sind und voneinander abhängen, vom Server bis zur Klasse: Module, '
                     'Verantwortlichkeiten, Abhängigkeitsrichtung, Grenzen, ADRs, ein zweiter Mechanismus'],
    'complexity': ['more or harder code than the job needs: duplication, two sources of one truth, unneeded generality, '
                   'dead code, misleading names',
                   'mehr oder schwerer lesbarer Code als nötig: Duplikate, zwei Quellen für eine Wahrheit, unnötige '
                   'Allgemeinheit, toter Code, irreführende Namen'],
    'security': ['access control, sessions, secrets, personal data, input validation',
                 'Zugriffsschutz, Sessions, Secrets, personenbezogene Daten, Eingabeprüfung'],
    'operations': ['deploy, config, migrations, rollback, dependencies, logging',
                   'Deployment, Konfiguration, Migrationen, Rollback, Abhängigkeiten, Logging'],
    'performance': ['unbounded queries, missing indexes, repeated work', 'unbegrenzte Abfragen, fehlende Indizes, wiederholte Arbeit'],
    'usability': ['visible to the user and not a fault: texts, errors, accessibility',
                  'für den User sichtbar und kein Fehler: Texte, Fehlermeldungen, Barrierefreiheit'],
    'tests': ['presence, meaningfulness and robustness of tests', 'Vorhandensein, Aussagekraft und Robustheit der Tests'],
    'documentation': ['comments, JSDoc, README, ADR text', 'Kommentare, JSDoc, README, ADR-Text'],
    'style': ['the written style rules and naming by convention', 'die schriftlichen Stilregeln und Benennung nach Konvention'],
}


# what each kind means, short, from the kind table in report-sections.md (Kinds); [en, de]
KIND_TEXT = {
    'question': ['only the author can say whether there is a problem: a contradiction, an intent, whether a needed '
                 'step outside the change is planned. A Blocker when a plausible answer would make it one',
                 'nur der Autor kann sagen, ob ein Problem vorliegt: ein Widerspruch, eine Absicht, ob ein nötiger '
                 'Schritt außerhalb der Änderung geplant ist. Ein Blocker, wenn eine plausible Antwort es dazu machen '
                 'würde'],
    'problem': ['something in the change is wrong or missing, a missing test included, or a problem that existed '
                'before the change. Can be a Blocker',
                'etwas in der Änderung ist falsch oder fehlt, auch ein Test, oder ein Problem, das schon vor der '
                'Änderung bestand. Kann ein Blocker sein'],
    'improvement': ['it works and is complete; another way would be better. Never a Blocker',
                    'es funktioniert und ist vollständig; ein anderer Weg wäre besser. Nie ein Blocker'],
    'nit': ['wording only: names by convention, the wording of comments and docs. Never a Blocker',
            'nur Wortlaut: Namen nach Konvention, Formulierung von Kommentaren und Doku. Nie ein Blocker'],
    'note': ['information only, nothing to do in the change: a declared release precondition, a follow-up the '
             'change leaves for later. Never a Blocker',
             'nur Information, an der Änderung ist nichts zu tun: eine deklarierte Release-Vorbedingung, ein '
             'Folgeticket für später. Nie ein Blocker'],
}


def kind_legend():
    """The kinds part of the 3.2 reference: every kind with what it means."""
    return ''.join('<dt>%s</dt><dd>%s</dd>' % (lang_pair(KIND_LABELS[k]), lang_pair(KIND_TEXT[k])) for k in KINDS)


def aspect_legend():
    """The aspects part of the 3.2 reference: every aspect with what it covers."""
    return ''.join('<dt>%s</dt><dd>%s</dd>' % (lang_pair(label), lang_pair(ASPECT_TEXT[k])) for k, label in ASPECTS)


def verdict_line(word):
    """The verdict banner's content from verdict.word: ✓ or ✕ (colour is never the only signal) and the word in
    sentence case, e.g. `Not approved` / `Nicht approved`; the label "Verdict" stands above it in the template."""
    de = VERDICTS_DE.get(word, word)
    text = VERDICT_DISPLAY.get(word, [word[:1].upper() + word[1:], de[:1].upper() + de[1:]])
    icon = '✓' if word in VERDICTS else '✕'
    return '<span class="verdict-icon" aria-hidden="true">%s</span><strong>%s</strong>' % (icon, lang_pair(text))


# the skill's word for Codex and Gemini runs, which a reader does not know
SKILL_WORD_FOREIGN = re.compile(r'\bforeign\b|\bFremd(lauf|läufe|tool|werkzeug)', re.I)


def check_fragment(name, frag):
    if not frag.strip():
        fail('%s.html is empty' % name)
        return
    root = parse_html(frag)
    if active_content(root):
        fail('%s.html: active content (script, iframe, SVG animation, event handler, external resource, stylesheet '
             'import or a javascript: link)' % name)
    if any(n.get('dup') for n in walk(root)):
        fail('%s.html: a tag carries the same attribute twice (duplicate attribute)' % name)
    check_twins(name, root)
    check_structure(name, root)
    check_language_owner(name, root)
    if name == 'method' and SKILL_WORD_FOREIGN.search(re.sub(r'<[^>]+>', ' ', frag)):
        fail('method.html says "foreign" or "Fremd…" for Codex and Gemini: name the tools (report-sections.md, 4.2)')
    return root


# ---------------------------------------------------------------- findings and comments

def gitlab_on(spec):
    """GitLab comments exist exactly for a branch, an MR or a PR; the subject type decides."""
    return (spec.get('meta') or {}).get('subjectType', 'branch') in GITLAB_TYPES


def convention_name(spec):
    """The preset meta.commentConvention names, the default when it is absent or null."""
    return (spec.get('meta') or {}).get('commentConvention') or DEFAULT_CONVENTION


def load_convention(name):
    """The parsed preset comment-conventions/<name>.json; convention_errors(name) is empty for a usable one."""
    return json.loads((CONVENTIONS_DIR / (name + '.json')).read_text())


def convention_errors(name):
    """What keeps a comment convention preset from being used, as bare messages; [] when it is usable."""
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name):
        return ['not a preset name']
    if not (CONVENTIONS_DIR / (name + '.json')).is_file():
        return ['no comment-conventions/%s.json' % name]
    try:
        preset = load_convention(name)
    except ValueError:
        return ['comment-conventions/%s.json is not valid JSON' % name]
    if not (isinstance(preset, dict) and isinstance(preset.get('label'), str) and preset['label'].strip()
            and re.fullmatch(r'https://[^\s"\'<>]+', str(preset.get('source'))) and isinstance(preset.get('prefix'), dict)):
        return ['comment-conventions/%s.json needs a label, a source (an https URL) and a prefix table' % name]
    table = preset['prefix']
    if sorted(table) != sorted(SEVERITIES) or not all(isinstance(table[s], dict) for s in SEVERITIES):
        return ['prefix must hold exactly %s, each a table of kinds' % ' and '.join(SEVERITIES)]
    errors_here = []
    allowed = {'blocking': [k for k in KINDS if k not in NON_BLOCKING_KINDS], 'non-blocking': KINDS}
    values = {}
    for severity in SEVERITIES:
        for kind in allowed[severity]:
            if kind not in table[severity]:
                errors_here.append('%s %s has no prefix entry' % (severity, kind))
        for kind, p in table[severity].items():
            if kind not in allowed[severity]:
                errors_here.append('%s %s is not an allowed pair' % (severity, kind))
            elif p is not None and not (isinstance(p, str) and p.strip() and '*' not in p and not p.endswith(':')):
                errors_here.append('%s %s prefix %r must be null or text without "*" and not ending in ":"' % (severity, kind, p))
            else:
                values.setdefault(severity, []).append(p)
    for i, p in enumerate(values.get('blocking', [])):
        if p in values.get('non-blocking', []) and p not in values['blocking'][:i]:
            errors_here.append('the blocking prefix %s is also a non-blocking one' % ('null' if p is None else repr(p)))
    # the review summary explains every mark it shows: legend[prefix] (null as "") is its meaning [en, de]
    legend = preset.get('legend')
    if not isinstance(legend, dict):
        errors_here.append('legend must be a table: each prefix (null as "") to its meaning [en, de]')
    else:
        for p in dict.fromkeys(v or '' for vs in values.values() for v in vs):
            m = legend.get(p)
            if not (isinstance(m, list) and len(m) == 2 and all(isinstance(x, str) and x.strip() for x in m)):
                errors_here.append('legend %r needs its meaning as [en, de]' % p)
    return errors_here


def gitlab_mismatch(spec):
    """True when findings.json gives a gitlab value the subject type contradicts; check_spec flags it once."""
    return 'gitlab' in spec and (spec.get('meta') or {}).get('subjectType', 'branch') in SUBJECT_TYPES \
        and bool(spec['gitlab']) != gitlab_on(spec)


def check_topics(spec):
    """`topics` and every finding's `topic` (report-sections.md, Topics); returns the valid topic ids in order, or
    None for a review of code files, which has no diff and so no topics."""
    SUBJECT_IDS[0] = REQUIRED_IDS['subject']
    if (spec.get('meta') or {}).get('subjectType') == 'files':
        if 'topics' in spec:
            fail('findings.json: a review of code files has no topics; they are the parts of a diff')
        return None
    SUBJECT_IDS[0] = CHANGE_SUBJECT_IDS
    topics = spec.get('topics')
    if not isinstance(topics, list) or not topics:
        fail('findings.json needs topics: the parts of the subject, from the explorer\'s # Topics '
             '(report-sections.md, Topics)')
        topics = []
    ids = []
    for i, th in enumerate(topics, 1):
        if not isinstance(th, dict):
            fail('topic %d in findings.json is not an object' % i)
            continue
        tid = th.get('id')
        if not isinstance(tid, str) or not TOPIC_ID.fullmatch(tid):
            fail('topic %d: id %r is not T<n> (cross is no entry of topics)' % (i, tid))
        elif tid in ids:
            fail('topic id %s occurs more than once' % tid)
        else:
            ids.append(tid)
        if not is_pair(th.get('name')):
            fail('topic %s: name is not a complete [en, de] pair' % (tid or i))
        if not isinstance(th.get('approach'), bool):
            fail('topic %s: approach is not true or false' % (tid or i))
        files = th.get('files')
        if not isinstance(files, list) or not files or not all(isinstance(x, str) and x.strip() for x in files):
            fail('topic %s: files is not a non-empty list of paths' % (tid or i))
    for f in spec.get('findings', []):
        th = f.get('topic')
        if th != CROSS_TOPIC and th not in ids:
            fail('%s: topic %r is not an id of topics or %s (SKILL.md §4, step 9)' % (f.get('id'), th, CROSS_TOPIC))
    return ids


def lang_links(node, prefix, lang=None, out=None):
    """The targets of the links whose href starts with prefix, per language block they stand in."""
    out = {'en': [], 'de': []} if out is None else out
    lang = node['attrs'].get('data-lang', lang)
    href = node['attrs'].get('href', '')
    if node['tag'] == 'a' and href.startswith(prefix) and lang in out:
        out[lang].append(href[len(prefix):])
    for c in node['children']:
        lang_links(c, prefix, lang, out)
    return out


def check_topic_links(root, ids, cross_used=False):
    """2.3 links every topic once per language, in the order of topics, and no other topic target."""
    sub = next((n for n in walk(root) if n['attrs'].get('id') == 'topics'), None)
    if sub is None:
        return  # the missing subsection is check_fixed's failure
    for lang, got in lang_links(sub, '#topic-').items():
        if got != ids:
            fail('subject.html #topics: the %s links to the topic groups are %s; they need %s, each once, in the '
                 'order of findings.json topics' % (lang.upper(), ', '.join(got) or 'none', ', '.join(ids)))
    used = set(ids) | ({CROSS_TOPIC} if cross_used else set())
    for lang, got in lang_links(root, '#topic-').items():
        for x in got:
            if x not in used:
                fail('subject.html: a %s link to #topic-%s, which is no topic group' % (lang.upper(), x))


def complete_findings(spec):
    """Every finding has an id, a severity, a kind, an aspect and a package; the later checks index them."""
    ok = True
    for i, f in enumerate(spec['findings'], 1):
        for k in ['id', 'severity', 'kind', 'aspect']:
            if not isinstance(f.get(k), str) or not f[k]:
                fail('finding %d in findings.json lacks %s' % (i, k))
                ok = False
        if not (isinstance(f.get('package'), str) and f['package']) and not is_pair(f.get('package')):
            fail('finding %d in findings.json lacks package' % i)
            ok = False
    return ok


def check_spec(spec):
    meta = spec.get('meta', {})
    for k in META:
        if k not in meta:
            fail('findings.json meta lacks ' + k)
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', str(meta.get('key', ''))):
        fail('meta.key must be a slug (a-z, 0-9, -)')
    st = meta.get('subjectType', 'branch')
    if gitlab_mismatch(spec):
        fail('gitlab is %s, but subjectType %r %s GitLab comments (leave gitlab out: the subject type decides)' % (
            'true' if spec['gitlab'] else 'false', st, 'has' if gitlab_on(spec) else 'has no'))
    if gitlab_on(spec):
        name = convention_name(spec)
        for e in convention_errors(name):
            fail('commentConvention %r: %s' % (name, e))
    if spec.get('mrUrl') and not re.fullmatch(r'https://[^\s"\'<>]+', str(spec['mrUrl'])):
        fail('mrUrl must start with https:// and hold no space or quote')
    if spec.get('slackUrl') and not SLACK_URL.fullmatch(str(spec['slackUrl'])):
        fail('slackUrl must be the link of a Slack message (https://<workspace>.slack.com/archives/<channel>/p<ts>)')
    if spec.get('mrUrl') and st != 'mr':
        # the links are GitLab line codes; a branch has no MR page and a GitHub PR another anchor scheme
        fail('mrUrl is set, but meta.subjectType is %r: mrUrl belongs to a GitLab MR (subjectType "mr") only' % st)
    if 'subjectType' in meta:
        st, word = meta['subjectType'], (spec.get('verdict') or {}).get('word', '')
        if st not in SUBJECT_TYPES:
            fail('meta.subjectType %r is not one of %s' % (st, ', '.join(SUBJECT_TYPES)))
        elif word in VERDICTS or word in VERDICTS.values():
            positive = SUBJECT_TYPES[st][0]
            if word not in (positive, VERDICTS[positive]):
                fail('verdict %r does not fit subjectType %r (%s / %s)' % (word, st, positive, VERDICTS[positive]))
    fs = spec['findings']
    ids = [f.get('id') for f in fs]
    if not meta.get('published'):
        if ids != ['F%d' % i for i in range(1, len(fs) + 1)]:
            fail('ids must run F1..F%d in list order' % len(fs))
    else:
        # once published, a withdrawn finding leaves its id unused; every gap is named in notes.withdrawn
        nums = [int(i[1:]) if re.fullmatch(r'F\d+', str(i)) else 0 for i in ids]
        if 0 in nums or nums != sorted(set(nums)):
            fail('ids must be F<n>, increasing in list order')
        withdrawn = {m.group(0) for w in (spec.get('notes') or {}).get('withdrawn', []) for m in [FINDING_ID.match(str(w))] if m}
        for n in range(1, max(nums or [0]) + 1):
            if n not in nums and 'F%d' % n not in withdrawn:
                fail('F%d is missing; a finding withdrawn after publish is named in notes.withdrawn ("F%d: reason")' % (n, n))
        for i in ids:
            if i in withdrawn:
                fail('%s is withdrawn and cannot be reused' % i)
    # the page order: topic groups in the order of topics, cross last; within a group severity, then kind
    group = dict((th.get('id'), i) for i, th in enumerate(spec.get('topics') or []) if isinstance(th, dict))
    group[CROSS_TOPIC] = len(group)
    ranks = [(group.get(f.get('topic'), 0), SEVERITIES.index(f['severity']), KINDS.index(f['kind'])) for f in fs
             if f.get('severity') in SEVERITIES and f.get('kind') in KINDS]
    if ranks != sorted(ranks) and not meta.get('published'):  # once published, a re-graded finding keeps id and place
        fail('order must follow the page: topic groups in the order of topics, cross last; within a group blocking '
             'before non-blocking, then by kind (%s)' % ', '.join(KINDS))
    for f in fs:
        if f.get('severity') not in SEVERITIES:
            fail('%s: severity %r is not one of %s' % (f.get('id'), f.get('severity'), ', '.join(SEVERITIES)))
        if f.get('kind') not in KINDS:
            fail('%s: kind %r is not one of %s' % (f.get('id'), f.get('kind'), ', '.join(KINDS)))
        elif f.get('severity') == 'blocking' and f['kind'] in NON_BLOCKING_KINDS:
            fail('%s: a %s is never a Blocker; take the kind again: a problem when it needs a fix, a question when only the '
                 'author decides; the severity stands (SKILL.md §4, step 9)'
                 % (f.get('id'), f['kind']))
        if f.get('proposed') not in PROPOSALS:
            fail('%s: proposed %r is not one of %s: the strongest severity any source proposed' % (
                f.get('id'), f.get('proposed'), ', '.join(PROPOSALS)))
        if f.get('check') not in CHECKS:
            fail('%s: check is %r in findings.json (must be %s)' % (f.get('id'), f.get('check'), ', '.join(CHECKS)))
        elif f['check'] != 'unchecked':
            # the two facts a question rests on, copied from the checks' # Facts (SKILL.md §4, step 5)
            author, step = f.get('authorDecides'), f.get('stepElsewhere')
            if author not in AUTHOR_DECIDES:
                fail('%s: authorDecides %r is not one of %s: copy it from the checks\' # Facts (SKILL.md §4, step 5)'
                     % (f.get('id'), author, ', '.join(AUTHOR_DECIDES)))
            if step not in STEP_ELSEWHERE:
                fail('%s: stepElsewhere %r is not one of %s: copy it from the checks\' # Facts (SKILL.md §4, step 5)'
                     % (f.get('id'), step, ', '.join(STEP_ELSEWHERE)))
            if f.get('kind') == 'question' and author == 'NO' and step in ('NONE', 'DECLARED'):
                fail('%s: a question, but its checks say the author does not decide it and no step outside the change is '
                     'undeclared: take the kind again from the facts (SKILL.md §4, step 9)' % f.get('id'))
        severity, proposed, check, depth = f.get('severity'), f.get('proposed'), f.get('check'), meta.get('depth')
        if severity in SEVERITIES and proposed in PROPOSALS and check in STRENGTHS:
            need = required_check(proposed, severity, depth)
            if STRENGTHS.index(check) < STRENGTHS.index(need):
                fail('%s: a %s finding proposed %s at %s needs check %s or stronger, or unchecked, not %r (dispatch the '
                     'check; unchecked only after it failed for good)' % (f.get('id'), severity, proposed, depth, need, check))
        if 'tickets' in f and not tickets_of(f):
            fail('%s: tickets must list Jira keys (["PROJ-123"]); a finding without a ticket has no tickets field'
                 % f.get('id'))
        if 'threads' in f:
            th = f.get('threads')
            if not (isinstance(th, list) and th and all(
                    isinstance(x, dict) and is_note_id(x.get('note')) and isinstance(x.get('discussion'), str)
                    and x.get('discussion') and x.get('result') in THREAD_RESULTS for x in th)):
                fail('%s: threads must list {note: <number>, discussion: "<id>", result: settles | leaves | decision}; '
                     'a finding without a matched thread has no threads field' % f.get('id'))
        check_facts(f)
        p = f.get('principle')
        if 'principle' in f and p is not None and not (isinstance(p, str) and p.strip()):
            fail('%s: principle must name the principles or be null (SKILL.md §4, step 9)' % f.get('id'))
        if f.get('aspect') in PRINCIPLE_ASPECTS and 'principle' not in f:
            fail('%s: aspect %s needs principle, the one its check named, or null when it named none '
                 '(SKILL.md §4, step 9)' % (f.get('id'), f.get('aspect')))
        if f.get('aspect') not in PRINCIPLE_ASPECTS and p is not None:
            fail('%s: only Architecture and Complexity findings carry a principle, not aspect %s '
                 '(SKILL.md §4, step 9)' % (f.get('id'), f.get('aspect')))
        if 'triggers' in f and triggers_of(f) is None:
            fail('%s: triggers in findings.json must list at least two {"trigger", "wrong"} objects with text in both; '
                 'a finding with one trigger has no triggers field (SKILL.md §4, Merge)' % f.get('id'))
        if 'options' in f and options_of(f) is None:
            fail('%s: options in findings.json must list at least two options with text; a finding with one fix has '
                 'no options field (report-sections.md, Mapping)' % f.get('id'))
        for key in ('fixLeaves', 'fixOpen'):
            if key in f and not (isinstance(f[key], str) and f[key].strip()):
                fail('%s: %s in findings.json must say what is left or open; else the field is left out '
                     '(report-sections.md, Mapping)' % (f.get('id'), key))
        if 'fixOpen' in f and ('options' in f or 'fixLeaves' in f):
            fail('%s: fixOpen excludes options and fixLeaves: an open fix has neither (report-sections.md, Mapping)'
                 % f.get('id'))
        if 'before' in f and not (isinstance(f['before'], str) and f['before'].strip()):
            fail('%s: before in findings.json must name the cases on the target; a finding without any has no '
                 'before field (report-sections.md, Mapping)' % f.get('id'))
    blockers = [f['id'] for f in fs if f.get('severity') == 'blocking']
    if sorted((spec.get('verdict') or {}).get('openBlockers') or []) != sorted(blockers):
        fail('verdict openBlockers %s differ from the Blocker findings %s' % (
            (spec.get('verdict') or {}).get('openBlockers'), blockers))
    return blockers


# a comment text that already carries a prefix (**Nit:**)
PREFIX_START = re.compile(r'\s*\*\*[^*\n]{1,40}:\*\*')


def tickets_of(f):
    """A finding's tickets, a non-empty list of distinct Jira keys; None when the field is malformed."""
    t = f.get('tickets')
    if not (isinstance(t, list) and t and all(isinstance(k, str) and TICKET_KEY.fullmatch(k) for k in t)
            and len(set(t)) == len(t)):
        return None
    return t


def check_facts(f):
    """The facts the checks state about a finding, copied into findings.json (SKILL.md §4, step 5): why it is one
    (reason), how it is proven (proof; none on an unchecked finding) and what its fix costs (effort)."""
    fid = f.get('id')
    if f.get('reason') not in REASONS:
        fail('%s: reason is %r in findings.json (must be %s)' % (fid, f.get('reason'), ', '.join(REASONS)))
    if f.get('check') == 'unchecked':
        if 'proof' in f:
            fail('%s: an unchecked finding has no proof in findings.json: no check proved it' % fid)
    elif f.get('proof') not in PROOFS:
        fail('%s: proof is %r in findings.json (must be %s)' % (fid, f.get('proof'), ', '.join(PROOFS)))
    e = f.get('effort')
    if not (isinstance(e, dict) and sorted(e) == ['level', 'text'] and isinstance(e['text'], str) and e['text'].strip()):
        fail('%s: effort in findings.json must be {"level": ..., "text": ...}, the text the facts of the fix '
             '(report-sections.md, Effort)' % fid)
    elif e['level'] not in EFFORT_LEVELS:
        fail('%s: effort.level is %r in findings.json (must be %s)' % (fid, e['level'], ', '.join(EFFORT_LEVELS)))
    elif f.get('kind') == 'note' and e['level'] != 'none':
        fail('%s: a note has effort.level none: nothing to change' % fid)
    elif f.get('kind') != 'note' and e['level'] == 'none':
        fail('%s: effort.level none is for a note only: every other kind changes something' % fid)


def page_cards(spec, data):
    """The cards as the page gets them: each with the proof word and the effort level from findings.json, so the
    card shows the word and data.json holds only the writer's sentence after it."""
    facts = {f.get('id'): f for f in spec['findings']}
    not_run = not_run_ids(spec)
    out = []
    for g in data:
        f = facts.get(g.get('id')) or {}
        c = dict(g)
        c['proof'] = 'unchecked' if f.get('check') == 'unchecked' else f.get('proof')
        c['effortLevel'] = f['effort'].get('level') if isinstance(f.get('effort'), dict) else None
        if g.get('id') in not_run:
            c['notRun'] = True
        out.append(c)
    return out


def not_run_ids(spec):
    """The ids the notRun entries name: their cards carry the Not run mark beside the proof word."""
    nr = spec.get('notRun')
    return {x for e in nr if isinstance(e, dict) and isinstance(e.get('findings'), list) for x in e['findings']
            if isinstance(x, str)} if isinstance(nr, list) else set()


def check_not_run(spec):
    """findings.json notRun: what could run on this machine but did not (SKILL.md §5, Not run), each entry
    {what, why, how, findings}, `findings` the ids it would settle ([] for none). Returns the checked entries; a run
    published before notRun existed has none."""
    if 'notRun' not in spec:
        if not (spec.get('meta') or {}).get('published'):
            fail('notRun missing: findings.json lists what could run here but did not, [] when everything ran '
                 '(report-sections.md, findings.json)')
        return []
    nr = spec['notRun']
    if not isinstance(nr, list):
        fail('notRun must be a list of {"what", "why", "how", "findings"} (report-sections.md, findings.json)')
        return []
    known = {f.get('id') for f in spec['findings']}
    out = []
    for i, e in enumerate(nr):
        if not isinstance(e, dict):
            fail('notRun[%d] must be {"what", "why", "how", "findings"}' % i)
            continue
        ok = True
        for k in NOT_RUN_KEYS[:3]:
            if not (isinstance(e.get(k), str) and e[k].strip()):
                fail('notRun[%d] lacks %s' % (i, k))
                ok = False
        ids = e.get('findings')
        if not (isinstance(ids, list) and all(isinstance(x, str) for x in ids)):
            fail('notRun[%d] lacks findings: the ids it would settle, [] for none' % i)
            ok = False
        else:
            for x in ids:
                if x not in known:
                    fail('notRun[%d] names %s, which is no finding of the report' % (i, x))
                    ok = False
        if ok:
            out.append(e)
    return out


def not_run_box(entries):
    """The box under the verdict banner: a red mark, the heading, one line per notRun entry in each language, the
    English fields as data (a command or step in backticks shown as code) and the ids as links to their cards."""
    if not entries:
        return ''

    def text(t):
        return re.sub(r'`([^`\n]+)`', r'<code>\1</code>', html.escape(t.strip()))
    lines = []
    for e in entries:
        langs = []
        for i, lang in enumerate(['en', 'de']):
            line = '<strong>%s</strong> · %s · %s: %s' % (text(e['what']), text(e['why']), NOT_RUN_LINE['run'][i], text(e['how']))
            if e['findings']:
                line += ' · %s: %s' % (NOT_RUN_LINE['findings'][i], ', '.join('<a href="#%s">%s</a>' % (x, x) for x in e['findings']))
            langs.append('<span data-lang="%s">%s</span>' % (lang, line))
        lines.append('      <li>%s</li>\n' % ''.join(langs))
    return ('    <div class="not-run" id="not-run">\n      <p class="not-run-head"><span class="nr-icon" aria-hidden="true">❗</span> '
            '%s</p>\n      <ul>\n%s      </ul>\n    </div>\n' % (lang_pair(NOT_RUN_LABEL), ''.join('  ' + l for l in lines)))


def reproduce_claims(text, lang):
    """The forms of "reproduce" a text uses in the affirmative, outside code (lang 0 English, 1 German): each without
    a negation in its clause (before the word in English, before or after it in German) and outside an instruction
    ("how to reproduce", "zum Reproduzieren")."""
    text = re.sub(r'`[^`\n]*`', ' ', FENCE.sub(' ', text))
    ends = list(CLAUSE_END.finditer(text))
    out = []
    for m in REPRODUCE.finditer(text):
        start = max([e.end() for e in ends if e.end() <= m.start()], default=0)
        stop = min([e.start() for e in ends if e.start() >= m.end()], default=len(text))
        before, after = text[start:m.start()], text[m.end():stop]
        if INSTRUCTION[lang].search(text[start:stop]) or NEGATION_BEFORE[lang].search(before) or (
                NEGATION_AFTER[lang] and NEGATION_AFTER[lang].search(after)):
            continue
        out.append(m.group(0))
    return out


def check_proof_word(spec, data, notes):
    """The word "reproduce" names only a run that showed the wrong result (report-sections.md, Findings 3.2, Evidence):
    a finding whose proof is not `reproduced` never uses it in the affirmative, in its `evidence` in findings.json, its
    card's evidence (text and details) or its GitLab comments, in either language. A run published before notRun
    existed is exempt."""
    if 'notRun' not in spec and (spec.get('meta') or {}).get('published'):
        notes.append('proof word not checked: published before notRun existed')
        return
    facts = {f.get('id'): f for f in spec['findings']}
    for f in spec['findings']:
        # the record the chat list prints (SKILL.md §5), English only
        proof = 'unchecked' if f.get('check') == 'unchecked' else f.get('proof')
        words = reproduce_claims(f['evidence'], 0) if proof != 'reproduced' and isinstance(f.get('evidence'), str) else []
        if words:
            fail('%s: the findings.json evidence says %r, but its proof is %s: "reproduce" names only a run that showed '
                 'the wrong result; name what the run showed, or say in the same clause that it did not reproduce '
                 '(report-sections.md, Findings 3.2, Evidence)' % (f.get('id'), words[0], proof))
    for g in data:
        f = facts.get(g.get('id')) if isinstance(g, dict) else None
        if not f:
            continue
        proof = 'unchecked' if f.get('check') == 'unchecked' else f.get('proof')
        if proof == 'reproduced':
            continue
        ev = g['parts'].get('evidence') if isinstance(g.get('parts'), dict) else None
        places = [('parts.evidence.text', ev.get('text')), ('parts.evidence.more', ev.get('more'))] if isinstance(ev, dict) else []
        places += [('GitLab comment %d' % n, c.get('text')) for n, c in enumerate(g.get('gitlab') or [], 1) if isinstance(c, dict)]
        for where, pair in places:
            if not is_pair(pair):
                continue
            for i, lang in enumerate(['English', 'German']):
                words = reproduce_claims(pair[i], i)
                if words:
                    fail('%s: the %s %s says %r, but its proof is %s: "reproduce" names only a run that showed the wrong '
                         'result; name what the run showed, or say in the same clause that it did not reproduce '
                         '(report-sections.md, Findings 3.2, Evidence)' % (g['id'], lang, where, words[0], proof))


def check_findings(spec, data):
    want = {f['id']: f for f in spec['findings']}
    got = {f.get('id'): f for f in data}
    if list(want) != [f.get('id') for f in data]:
        fail('ids or order differ: findings.json %s, data.json %s' % (list(want), [f.get('id') for f in data]))
    cards = {}
    for fid, w in want.items():
        g = got.get(fid)
        if not g:
            continue
        if 'fields' in g:
            fail('%s: data.json card has the earlier fields; run the findings writer again: a card now holds the parts '
                 '%s (report-sections.md, Findings 3.2)' % (fid, ', '.join(CARD_PARTS)))
            continue
        if 'parts' not in g:
            fail('%s: data.json card has no parts: a card holds %s, each {"text", "more"} '
                 '(report-sections.md)' % (fid, ', '.join(CARD_PARTS)))
            continue
        if 'sources' in g or 'check' in g:
            fail('%s: data.json carries sources or check; findings name no source' % fid)
        for k in ['severity', 'kind', 'aspect', 'package', 'file', 'tickets']:
            if g.get(k) != w.get(k):
                fail('%s: %s is %r, findings.json says %r' % (fid, k, g.get(k), w.get(k)))
        if not is_pair(g.get('t')):
            fail('%s: t is not a complete [en, de] pair' % fid)
        elif untranslated(*g['t']):
            fail('%s: the German t is the English text' % fid)
        for k in RECORD_KEYS:
            if k in g:
                fail('%s: data.json carries the record field %s; it stays in findings.json, the card shows its '
                     'parts' % (fid, k))
        if check_card_parts(w, g):
            cards[fid] = g['parts']
            check_trigger_lists(w, g)
            check_principle(w, g)
        if 'proposed' in g:
            fail('%s: data.json carries proposed; it stays in findings.json' % fid)
        check_comments(spec, w, g)
    check_removes(spec, cards)


def check_card_parts(w, g):
    """A card's parts, each a visible `text` (the part's core) and its `more` (the details) or null: exactly CARD_PARTS,
    whatever the kind. The core is one paragraph without a list or a file:line, at most PARAGRAPH_SENTENCES_MAX
    sentences (the context more, PART_SENTENCES_MAX); no word count, what keeps it short is what it leaves to its
    details (the cold read judges it). The comment's text is null with GitLab comments, which are its core, and a pair
    without them. Returns False when the shape is broken, so the later checks skip the card."""
    fid, parts = w['id'], g.get('parts')
    if not isinstance(parts, dict) or sorted(parts) != sorted(CARD_PARTS):
        fail('%s: parts must hold exactly %s (report-sections.md, Findings 3.2)' % (fid, ', '.join(CARD_PARTS)))
        return False
    ok = True
    for k in CARD_PARTS:
        v = parts[k]
        if not isinstance(v, dict) or sorted(v) != ['more', 'text']:
            fail('%s: parts.%s must be {"text": [en, de], "more": [en, de] or null}' % (fid, k))
            ok = False
            continue
        text, more = v['text'], v['more']
        if k == 'comment' and g.get('gitlab'):
            if text is not None:
                fail('%s: parts.comment.text must be null when the finding has GitLab comments: they are its core' % fid)
            text = None
        elif k == 'comment' and not is_pair(text):
            fail('%s: parts.comment.text must be an [en, de] pair when the finding has no GitLab comments: what the '
                 'author is told' % fid)
            ok = False
            text = None
        elif not is_pair(text):
            fail('%s: parts.%s.text is not a complete [en, de] pair' % (fid, k))
            ok = False
            text = None
        if text is not None and untranslated(*text):
            fail('%s: the German parts.%s.text is the English text' % (fid, k))
        if more is not None and not is_pair(more):
            fail('%s: parts.%s.more is neither a complete [en, de] pair nor null' % (fid, k))
            ok = False
        elif more is not None and untranslated(*more):
            fail('%s: the German parts.%s.more is the English text' % (fid, k))
        if text is None:
            continue
        # the card's own word only: another level's word ("None of the callers …") is ordinary prose
        effort = w.get('effort') if isinstance(w.get('effort'), dict) else {}
        own = {'evidence': PROOF_LABELS.get('unchecked' if w.get('check') == 'unchecked' else w.get('proof')),
               'effort': EFFORT_LABELS.get(effort.get('level'))}.get(k)
        words = [own] if own else []
        limit = PART_SENTENCES_MAX.get(k, PARAGRAPH_SENTENCES_MAX)
        for i, lang in enumerate(['English', 'German']):
            t = text[i]
            refs = sorted(set(FILE_LINE.findall(t)))
            if refs:
                fail('%s: the %s parts.%s.text names %s; file:line belongs in its more' % (fid, lang, k, ', '.join(refs)))
            for label in PART_LABELS[k]:
                if re.match(r'\s*\**\s*%s\s*\**\s*:' % re.escape(label), t, re.I):
                    fail('%s: the %s parts.%s.text starts with its label %r; the card shows the label' % (fid, lang, k, label))
            for word in sorted({pair[i] for pair in words}, key=len, reverse=True):
                if re.match(r'\s*\**\s*%s\b' % re.escape(word), t, re.I):
                    fail('%s: the %s parts.%s.text starts with %r, the word the page puts before it' % (fid, lang, k, word))
                    break
            if re.search(r'\n\s*\n', t.strip()):
                fail('%s: the %s parts.%s.text has more than one paragraph; the visible text is the core, the '
                     'rest goes into its more' % (fid, lang, k))
            n = sentence_count(t)
            if n > limit:
                fail('%s: the %s parts.%s.text has %d sentences, at most %d: move the rest into its more, never '
                     'merge sentences' % (fid, lang, k, n, limit))
            if any(re.match(r'\s*(- |\d+\. )', l) for l in t.split('\n')):
                fail('%s: the %s parts.%s.text holds a list; the core names the count, the list goes into its '
                     'more' % (fid, lang, k))
    if ok and w.get('severity') == 'blocking':
        comment_more = parts['comment']['more']
        evidence_more = parts['evidence']['more']
        for i, lang in enumerate(['English', 'German']):
            if not (is_pair(comment_more) and FILE_LINE.search(comment_more[i])):
                fail('%s: a Blocker needs the evidence path in parts.comment.more, with at least one file:line (%s)'
                     % (fid, lang))
        if not is_pair(evidence_more):
            fail('%s: a Blocker needs parts.evidence.more: what was read or run, and how to check it again' % fid)
    return ok


def check_principle(w, g):
    """A finding with a principle names it in the English parts.reason.text (report-sections.md, Findings 3.2)."""
    p = w.get('principle')
    if not (isinstance(p, str) and p.strip()):
        return
    text = g['parts']['reason']['text'][0].lower()
    for name in (x.strip() for x in p.split(',')):
        if name and name.lower() not in text:
            fail('%s: the English parts.reason.text does not name the principle %s; it joins the sentence that gives '
                 'the reason (report-sections.md, Findings 3.2)' % (w['id'], name))


def check_removes(spec, cards):
    """A finding whose fix also removes others names each by id in its parts.context.text, and each removed finding
    names it back in its own, so a reader of either card sees the link."""
    ids = [f.get('id') for f in spec['findings']]
    for f in spec['findings']:
        if 'removes' not in f:
            continue
        r = f['removes']
        if not (isinstance(r, list) and r and all(isinstance(x, str) for x in r)):
            fail('%s: removes must list the ids of the findings its fix also removes' % f['id'])
            continue
        for rid in r:
            if rid not in ids or rid == f['id']:
                fail('%s: removes names %s, which is no other finding' % (f['id'], rid))
                continue
            for a, b, why in ((f['id'], rid, 'which its fix also removes'), (rid, f['id'], 'whose fix also removes it')):
                if a not in cards:
                    continue
                for lang, t in zip(['English', 'German'], cards[a]['context']['text']):
                    if b not in ['F' + m for m in FINDING_ID.findall(t)]:
                        fail('%s: the %s parts.context.text does not name %s, %s (report-sections.md, Findings 3.2)'
                             % (a, lang, b, why))


def check_manual(spec, d, notes):
    """The manual tests: findings.json's `manual` (the orchestrator's, English) against manual.json (the translator's
    [en, de] pairs). Returns the checked object for the page, or None for a subject without manual tests."""
    meta = spec.get('meta') or {}
    if 'manual' not in spec:
        if meta.get('subjectType', 'branch') in NO_MANUAL_TYPES:
            return None
        if meta.get('published') and 'manualPublished' not in (spec.get('notes') or {}):
            notes.append('manual missing: published before manual tests existed')
            return None
        fail('manual missing: every branch, mr, pr or patch review lists its manual test steps (null when the trace said None.)')
        return None
    m = spec['manual']
    # null: the trace found nothing to run (a docs-only or CI-only change)
    if m is None:
        return None
    if not isinstance(m, dict) or not isinstance(m.get('steps'), list) or not all(isinstance(s, dict) for s in m['steps']):
        fail('findings.json manual must be an object with a steps array of objects')
        return None
    ids = [s.get('id') for s in m['steps']]
    for i in ids:
        if not (isinstance(i, str) and MANUAL_ID.match(i)):
            fail('manual test step id %r is not M<n>' % (i,))
    dups = []
    for i in ids:
        if ids.count(i) > 1 and i not in dups:
            dups.append(i)
            fail('manual test step id %s occurs twice' % i)
    # a published id stays its step's for good: a dropped one is named in withdrawn, never reused
    withdrawn = [str(w).split(':', 1)[0].strip() for w in m.get('withdrawn') or []]
    for i in ids:
        if i in withdrawn:
            fail('%s is withdrawn and cannot be reused' % i)
    if meta.get('published'):
        for i in (spec.get('notes') or {}).get('manualPublished') or []:
            if i not in ids and i not in withdrawn:
                fail('%s was published and is missing; list it in manual.withdrawn' % i)
    for s in m['steps']:
        for k in MANUAL_TEXT:
            if not (isinstance(s.get(k), str) and s[k].strip()):
                fail('findings.json manual %s: %s is empty' % (s.get('id'), k))
    f = d / 'manual.json'
    if not f.exists():
        fail('missing manual.json')
        return None
    try:
        data = json.loads(f.read_text())
    except ValueError as e:
        fail('manual.json is not valid JSON at line %d, column %d' % (getattr(e, 'lineno', 0), getattr(e, 'colno', 0)))
        return None
    if not isinstance(data, dict) or not isinstance(data.get('steps'), list) or not all(isinstance(s, dict) for s in data['steps']):
        fail('manual.json must be an object with a steps array of objects')
        return None
    got = [s.get('id') for s in data['steps']]
    if got != ids:
        fail('manual test ids differ: findings.json %s, manual.json %s' % (ids, got))
        return None

    def pair(where, name, v, english):
        if not is_pair(v):
            fail('manual.json %s: %s is no [en, de] pair' % (where, name))
        elif untranslated(*v):
            fail('manual.json %s: %s is not translated' % (where, name))
        elif v[0].strip() != str(english).strip():
            fail('manual.json %s: the English %s differs from findings.json' % (where, name))
    pair('setup', 'setup', data.get('setup'), m.get('setup', ''))
    for s, w in zip(m['steps'], data['steps']):
        for k in MANUAL_TEXT:
            pair(s['id'], k, w.get(k), s.get(k, ''))
    # only the checked keys reach the page
    return {'setup': data.get('setup'), 'steps': [{'id': w['id'], 'do': w.get('do'), 'expect': w.get('expect')} for w in data['steps']]}


def is_count(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def check_cold_read(spec, data, notes):
    """The cold read of the GitLab comments and the cards' visible text (gitlab-comments.md, Cold read): notes.coldRead
    counts what a reader without the report named, and every item is fixed or left with a reason."""
    n = sum(len(f.get('gitlab') or []) for f in data)
    if not gitlab_on(spec) or not n:
        return
    cr = (spec.get('notes') or {}).get('coldRead')
    if cr is None:
        # a run published before the cold read existed; every later run cannot publish without it
        if (spec.get('meta') or {}).get('published'):
            notes.append('cold read missing: published before the cold read existed')
            return
        fail('notes.coldRead missing: the GitLab comments get a cold read before the first publish (gitlab-comments.md, Cold read)')
        return
    items = cr.get('items') if isinstance(cr, dict) else None
    if not (isinstance(cr, dict) and is_count(cr.get('comments')) and is_count(cr.get('cards')) and cr.get('rounds') in (1, 2)
            and isinstance(items, dict) and sorted(items) == sorted(COLD_READ_TYPES) and all(is_count(v) for v in items.values())
            and is_count(cr.get('fixed')) and isinstance(cr.get('left'), list)):
        fail('notes.coldRead must be {"comments": n, "cards": n, "rounds": 1 or 2, "items": {"ref": n, "core": n, '
             '"excess": n, "calque": n, "mismatch": n}, '
             '"fixed": n, "left": ["F<n> <type>: <reason>"]} (gitlab-comments.md, Cold read)')
        return
    # the counts of the rounds before the first publish: checked until it, then kept as read; a comment or card
    # withdrawn or added after it changes data.json, not them (notes.coldReadAfterPublish covers the later reads)
    if cr['comments'] != n and not (spec.get('meta') or {}).get('published'):
        fail('notes.coldRead.comments is %d, but data.json holds %d GitLab comments: every comment gets a cold read, '
             'a changed or added one in the second round' % (cr['comments'], n))
    if cr['cards'] != len(data) and not (spec.get('meta') or {}).get('published'):
        fail('notes.coldRead.cards is %d, but data.json holds %d cards: every card\'s visible text gets a cold read, '
             'a changed one in the second round' % (cr['cards'], len(data)))
    known = {f.get('id') for f in spec['findings']}
    for w in cr['left']:
        m = re.fullmatch(r'(F\d+) (%s): \S.*' % '|'.join(COLD_READ_TYPES), str(w), flags=re.S)
        if not m or m.group(1) not in known:
            fail('notes.coldRead.left %r is not "F<n> <type>: <reason>" for a finding of the report' % (w,))
    if cr['fixed'] + len(cr['left']) != sum(items.values()):
        fail('notes.coldRead: fixed (%d) plus left (%d) is not the %d items the cold read named; each item is fixed or '
             'left with a reason' % (cr['fixed'], len(cr['left']), sum(items.values())))


def check_method_cold_read(root, spec):
    """The method section names the cold read in each language (report-sections.md, 4.2): how many comments and
    cards were read, how many items were fixed (when any), and every finding with an item left. The numbers and ids are what
    the record and the text share, so a method section that never mentions the cold read fails."""
    cr = (spec.get('notes') or {}).get('coldRead')
    if not (isinstance(cr, dict) and is_count(cr.get('comments')) and is_count(cr.get('fixed'))
            and isinstance(cr.get('left'), list)):
        return
    left = sorted({m.group(1) for w in cr['left'] for m in [re.match(r'(F\d+) ', str(w))] if m}, key=lambda i: int(i[1:]))
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        numbers = set(re.findall(r'(?<![\w.])\d+(?![\w.])', text))
        missing = []
        if str(cr['comments']) not in numbers:
            missing.append('the %d comments read' % cr['comments'])
        if is_count(cr.get('cards')) and str(cr['cards']) not in numbers:
            missing.append('the %d cards read' % cr['cards'])
        if cr['fixed'] and str(cr['fixed']) not in numbers:
            missing.append('the %d items fixed' % cr['fixed'])
        named = set('F' + m for m in FINDING_ID.findall(text))
        missing += ['%s, which has an item left' % i for i in left if i not in named]
        if missing:
            fail('method.html: the %s text does not name the cold read (notes.coldRead): %s (report-sections.md, 4.2)'
                 % (lang, '; '.join(missing)))


def check_cold_read_after(spec):
    """notes.coldReadAfterPublish: one cold read per change of GitLab comments or cards after the first publish
    (gitlab-comments.md, Cold read), each naming the findings whose texts it read, with every item fixed or left."""
    after = (spec.get('notes') or {}).get('coldReadAfterPublish')
    if after is None:
        return
    if not isinstance(after, list):
        fail('notes.coldReadAfterPublish must be a list, one entry per cold read after the publish')
        return
    if after and not (spec.get('meta') or {}).get('published'):
        fail('notes.coldReadAfterPublish holds a read, but the report was never published (meta.published): the cold '
             'reads before the first publish go to notes.coldRead')
    known = {f.get('id') for f in spec['findings']}
    for n, e in enumerate(after):
        items = e.get('items') if isinstance(e, dict) else None
        if not (isinstance(e, dict) and isinstance(e.get('findings'), list) and e['findings']
                and all(isinstance(x, str) for x in e['findings'])
                and isinstance(items, dict) and sorted(items) == sorted(COLD_READ_TYPES) and all(is_count(v) for v in items.values())
                and is_count(e.get('fixed')) and isinstance(e.get('left'), list)):
            fail('notes.coldReadAfterPublish[%d] must be {"findings": ["F<n>"], "items": {"ref": n, "core": n, "excess": n, '
                 '"calque": n, "mismatch": n}, "fixed": n, "left": ["F<n> <type>: <reason>"]} (gitlab-comments.md, Cold read)' % n)
            continue
        for x in e['findings']:
            if x not in known:
                fail('notes.coldReadAfterPublish[%d] names %s, which is no finding of the report' % (n, x))
        for w in e['left']:
            m = re.fullmatch(r'(F\d+) (%s): \S.*' % '|'.join(COLD_READ_TYPES), str(w), flags=re.S)
            if not m or m.group(1) not in e['findings']:
                fail('notes.coldReadAfterPublish[%d].left %r is not "F<n> <type>: <reason>" for a finding of the read'
                     % (n, w))
        if e['fixed'] + len(e['left']) != sum(items.values()):
            fail('notes.coldReadAfterPublish[%d]: fixed (%d) plus left (%d) is not the %d items the cold read named; each '
                 'item is fixed or left with a reason' % (n, e['fixed'], len(e['left']), sum(items.values())))


def check_published_texts(d, spec):
    """After a publish (<SP>/state/published-labels.json, written by --mark-published): every GitLab comment or card
    whose visible text differs from the published one belongs to a finding a notes.coldReadAfterPublish entry names
    (gitlab-comments.md, Cold read)."""
    record = d.parent / 'state' / 'published-labels.json'
    if not record.exists():
        return
    import cold_read_input  # it imports this module, so only here
    try:
        published = {v.get('sha256') for v in json.loads(record.read_text()).values() if isinstance(v, dict)}
    except (ValueError, AttributeError):
        fail('%s is not a labels file: run assemble.py --mark-published after the next publish' % record)
        return
    labels = cold_read_input.current_labels(d)
    if labels is None:
        return
    after = (spec.get('notes') or {}).get('coldReadAfterPublish')
    read = {x for e in after if isinstance(e, dict) and isinstance(e.get('findings'), list) for x in e['findings']} \
        if isinstance(after, list) else set()
    order = [f.get('id') for f in spec['findings']]
    changed = {v['finding'] for v in labels.values() if v['sha256'] not in published}
    for fid in sorted(changed - read, key=lambda i: order.index(i) if i in order else len(order)):
        fail('%s: a GitLab comment or card text differs from the published one, but no notes.coldReadAfterPublish entry '
             'names %s: a text changed after the publish gets a cold read of its own before the republish '
             '(gitlab-comments.md, Cold read)' % (fid, fid))


def check_method_cold_read_after(root, spec):
    """The method section names each cold read after the publish in each language (report-sections.md, 4.2): the
    findings whose texts it read and how many items were fixed (when any)."""
    after = (spec.get('notes') or {}).get('coldReadAfterPublish')
    if not isinstance(after, list):
        return
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        numbers = set(re.findall(r'(?<![\w.])\d+(?![\w.])', text))
        named = set('F' + m for m in FINDING_ID.findall(text))
        for n, e in enumerate(after):
            if not (isinstance(e, dict) and isinstance(e.get('findings'), list) and is_count(e.get('fixed'))):
                continue
            missing = [x for x in e['findings'] if x not in named]
            if e['fixed'] and str(e['fixed']) not in numbers:
                missing.append('the %d items fixed' % e['fixed'])
            if missing:
                fail('method.html: the %s text does not name the cold read after the publish (notes.coldReadAfterPublish[%d]): '
                     '%s (report-sections.md, 4.2)' % (lang, n, '; '.join(missing)))


def check_method_withdrawn(root, spec):
    """The method section names every id withdrawn after publish in each language (report-sections.md, 4.2), so a
    reader who misses F<n> in the list finds why it is gone."""
    withdrawn = (spec.get('notes') or {}).get('withdrawn') or []
    ids = sorted({'F' + m.group(1) for w in withdrawn for m in [re.match(r'F(\d+)\b', str(w))] if m},
                 key=lambda i: int(i[1:]))
    if not ids:
        return
    for lang in ['en', 'de']:
        text = ' '.join(text_of(e) for e in walk(root) if e['attrs'].get('data-lang') == lang)
        named = set('F' + m for m in FINDING_ID.findall(text))
        for i in ids:
            if i not in named:
                fail('method.html: the %s text does not name %s, withdrawn after publish (notes.withdrawn; '
                     'report-sections.md, 4.2)' % (lang, i))


def placeholder_paths(v, path=''):
    """The path of every string under v that holds the placeholder; a list item with an id is named by it."""
    if isinstance(v, str):
        if PLACEHOLDER in v:
            yield path
    elif isinstance(v, dict):
        for k, x in v.items():
            yield from placeholder_paths(x, '%s.%s' % (path, k) if path else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            key = x['id'] if isinstance(x, dict) and isinstance(x.get('id'), str) else '%s[%d]' % (path, i)
            yield from placeholder_paths(x, key)


def check_placeholders(d, data):
    """No TODO-DE is left: a writer marks the German side of every text it changed after the translator ran, and the
    translator fills each one before the report is built (tooling.md, Translators)."""
    for f in data:
        if not isinstance(f, dict):
            continue
        fid = f.get('id') if isinstance(f.get('id'), str) else '?'
        for k, v in f.items():
            if k == 'id':
                continue
            for p in placeholder_paths(v, k):
                fail('%s: %s in data.json holds the placeholder %s: the translator fills it (tooling.md, Translators)'
                     % (fid, p, PLACEHOLDER))
    for name in SLOTS:
        f = d / (name + '.html')
        if f.exists():
            for n, line in enumerate(f.read_text().split('\n'), 1):
                if PLACEHOLDER in line:
                    fail('%s.html line %d holds the placeholder %s: the translator fills it (tooling.md, Translators)'
                         % (name, n, PLACEHOLDER))
    f = d / 'manual.json'
    if f.exists():
        try:
            m = json.loads(f.read_text())
        except ValueError:
            return  # check_manual names the parse error
        for p in placeholder_paths(m):
            fail('manual.json %s holds the placeholder %s: the translator fills it (tooling.md, Translators)'
                 % (p, PLACEHOLDER))


def triggers_of(f):
    """The finding's triggers from findings.json, worst first; None when absent or not at least two complete ones."""
    t = f.get('triggers')
    if not isinstance(t, list) or len(t) < 2:
        return None
    for x in t:
        if not (isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k].strip() for k in ('trigger', 'wrong'))):
            return None
    return t


def options_of(f):
    """The finding's fix options from findings.json; None when absent or fewer than two with text."""
    o = f.get('options')
    if not isinstance(o, list) or len(o) < 2 or not all(isinstance(x, str) and x.strip() for x in o):
        return None
    return o


def list_items(text):
    """The list items of a field text as the renderer reads it: a paragraph whose every line starts with "- "."""
    return sum(len(p.split('\n')) for p in re.split(r'\n\s*\n', str(text))
               if all(l.startswith('- ') for l in p.split('\n')))


def comment_items(text):
    """The "- " lines of a GitLab comment, code blocks left out."""
    return [l for l in re.sub(r'```.*?```', ' ', text, flags=re.S).splitlines() if l.lstrip().startswith('- ')]


def core_missing(text, kind, labels, unchecked=False):
    """Every comment opens with its core (gitlab-comments.md, What it says): the first paragraph is one sentence and
    no list; a list of places is one paragraph whose first line is the core. A problem, an improvement or a question
    has at least two paragraphs (the core, then the finding, what the code does today or the basis) before the
    paragraph that starts with a label (Suggestion:, Question:); an unchecked finding's comment is its core and its
    question. The core of a question or an unchecked finding states; it is no question."""
    paras = [p for p in re.split(r'\n\s*\n', re.sub(r'```.*?```', 'code', text, flags=re.S).strip()) if p.strip()]
    if not paras or paras[0].lstrip().startswith('- '):
        return True
    lines = paras[0].split('\n')
    places = len(lines) > 1 and all(l.lstrip().startswith('- ') for l in lines[1:])
    core = lines[0] if places else paras[0]
    if paras[0].lstrip(' *').startswith(labels) or sentence_count(core) > 1:
        return True
    if (kind == 'question' or unchecked) and core.rstrip().endswith('?'):
        return True
    if kind in ('problem', 'improvement', 'question') and not places and not unchecked:
        n = next((i for i, p in enumerate(paras) if p.lstrip(' *').startswith(labels)), len(paras))
        return n < 2
    return False


def check_trigger_lists(w, g):
    """A finding with several triggers lists each in parts.example.more, so no reader misses one; the core names
    how many there are."""
    t = triggers_of(w)
    if not t:
        return
    more = (g['parts']['example']).get('more')
    if not is_pair(more):
        fail('%s: a finding with %d triggers lists them in parts.example.more (report-sections.md, Findings 3.2)'
             % (w['id'], len(t)))
        return
    for lang, text in zip(['English', 'German'], more):
        n = list_items(text)
        if n < len(t):
            fail('%s: parts.example.more (%s) lists %d of %d triggers; each trigger is a "- " line in a paragraph of '
                 'its own (report-sections.md, Findings 3.2)' % (w['id'], lang, n, len(t)))


def addresses_person(en, de):
    en, de = strip_code(en), strip_code(de)
    # "us" before a hyphen or digit is a name (us-east-1, us2)
    if (re.search(r"\b(you|yours?|we|ours?|please|let['’]s)\b", en, re.I) or re.search(r'\b[Uu]s\b(?![-\d])', en)
            or re.search(r'(?<![\w/])I(?![\w/])', en)):
        return True
    # whole words only, so Deinstallation and unserialisierbar pass
    if re.search(r'\b(du|dein(?:e|em|en|er|es)?|dich|dir|euch|euer|eur(?:e|em|en|er|es)|ich|wir|uns|unser(?:e|em|en|er|es)?|bitte)\b',
                 de, re.I):
        return True
    # the formal forms are capitalised; a lower-case "ihr" is mostly "her" or "their", so it is not judged
    if re.search(r'\bIhnen\b', de):
        return True
    for m in re.finditer(r'\b(?:Sie|Ihr(?:e|em|en|er|es)?)\b', de):
        before = de[:m.start()].rstrip()
        # sentence-initial "Sie" may mean "it" and "Ihr…" "its" or "their"; mid-sentence they address the reader
        if before and before[-1] not in '.!?:':
            return True
    return False


def check_comments(spec, w, g):
    fid, comments = w['id'], g.get('gitlab') or []
    if gitlab_mismatch(spec):
        return
    if not gitlab_on(spec):
        if comments:
            fail('%s: GitLab comment on a %r subject (comments only for a branch, MR or PR)' % (
                fid, spec['meta'].get('subjectType')))
        return
    prefixes = {x for severity in load_convention(convention_name(spec))['prefix'].values() for x in severity.values() if x}
    if not comments:
        fail('%s: no GitLab comment' % fid)
    if len(comments) > 2:
        fail('%s: %d GitLab comments, two at most' % (fid, len(comments)))
    for c in comments:
        at = comment_place(c)
        anchor, path, start, end = c.get('anchor'), c.get('path'), c.get('startLine'), c.get('endLine')
        if anchor not in ANCHORS:
            fail('%s: anchor %r at %s is not one of %s' % (fid, anchor, at, ', '.join(ANCHORS)))
        if c.get('side') not in (None, 'old'):
            fail('%s: side %r at %s (only "old" or absent)' % (fid, c.get('side'), at))
        if anchor == 'thread':
            if not (is_note_id(c.get('note')) and isinstance(c.get('discussion'), str) and c.get('discussion')):
                fail('%s: a thread comment needs a numeric note and a discussion id' % fid)
            if path is not None or start is not None or end is not None or c.get('side') is not None:
                fail('%s: a thread comment at %s has no path, lines or side (it answers in its thread)' % (fid, at))
            if not spec.get('mrUrl'):
                fail('%s: a thread comment needs mrUrl (a reply in a GitLab MR thread)' % fid)
            matched = {x.get('note') for x in (w.get('threads') or []) if isinstance(x, dict)}
            if c.get('note') not in matched:
                fail('%s: thread comment on note %r, which is not in the finding\'s threads' % (fid, c.get('note')))
        elif 'note' in c or 'discussion' in c:
            fail('%s: note or discussion on a %s comment at %s (only a thread comment has them)' % (fid, anchor, at))
        if path is not None and not (isinstance(path, str) and path):
            fail('%s: path %r is not a file path' % (fid, path))
        elif path is None and anchor in ('line', 'file'):
            fail('%s: a %s comment needs a path' % (fid, anchor))
        if start is not None and not is_line(start):
            fail('%s: startLine %r at %s is not a line number' % (fid, start, at))
        elif start is None and anchor == 'line':
            fail('%s: the line comment at %s needs a startLine' % (fid, at))
        elif start is not None and path is None:
            fail('%s: startLine %r without a path' % (fid, start))
        if end is not None:
            if anchor != 'line':
                fail('%s: endLine at %s on a %s comment (a range only on a line comment)' % (fid, at, anchor))
            elif not (is_line(end) and is_line(start) and end > start):
                fail('%s: endLine %r at %s is not a line number after startLine' % (fid, end, at))
        if not is_pair(c.get('text')):
            fail('%s: GitLab text at %s is not a complete [en, de] pair' % (fid, at))
            continue
        en, de = c['text']
        if untranslated(en, de):
            fail('%s: the German GitLab text at %s is the English text' % (fid, at))
        if addresses_person(en, de):
            fail('%s: GitLab text at %s addresses a person (you/your/I/we/our/us/let\'s/please, '
                 'du/dein/dich/dir/euch/euer/ich/wir/uns/unser/bitte/Sie/Ihr/Ihnen)' % (fid, at))
        if TOOL_OR_ID.search(strip_code(en)) or TOOL_OR_ID.search(strip_code(de)):
            fail('%s: GitLab text at %s names a tool name or finding id' % (fid, at))
        triggers = triggers_of(w)
        listed = min(len(triggers), 3) if triggers else 0
        for lang, t, suggestion, question in (('English', en, 'Suggestion', 'Question:'), ('German', de, 'Vorschlag', 'Frage:')):
            if triggers and len(comment_items(t)) != listed:
                fail('%s: %s GitLab text at %s has %d "- " lines; a finding with %d triggers lists %d, one per trigger, '
                     'worst first (gitlab-comments.md)' % (fid, lang, at, len(comment_items(t)), len(triggers), listed))
            plain = strip_code(t)
            if PREFIX_START.match(t) or any(re.match(r'\s*%s:' % re.escape(x), t) for x in prefixes):
                fail('%s: %s GitLab text at %s starts with a prefix; the renderer adds the prefix from kind and severity '
                     '(gitlab-comments.md, Prefix)' % (fid, lang, at))
            unchecked = w.get('check') == 'unchecked'
            if core_missing(t, w.get('kind'), (suggestion + ':', question), unchecked):
                fail('%s: %s GitLab text at %s does not open with its core: one sentence as the first paragraph, a '
                     'statement for a question, and for a problem, an improvement or a question the finding, what the '
                     'code does today or the basis as a paragraph of its own before the label (gitlab-comments.md, '
                     'What it says)' % (fid, lang, at))
            if w.get('kind') == 'improvement' and not unchecked and suggestion + ':' not in plain:
                fail('%s: %s GitLab text at %s needs "%s:": an improvement names what gets better first, then the '
                     'change (gitlab-comments.md)' % (fid, lang, at, suggestion))
            asks = w.get('kind') == 'question' or unchecked
            paras = [x for x in re.split(r'\n\s*\n', plain.strip()) if x.strip()]
            if asks:
                if suggestion + ':' in plain or not paras or not paras[-1].lstrip(' *').startswith(question):
                    fail('%s: %s GitLab text at %s needs "%s" as its last paragraph and no "%s:": a question or an '
                         'unchecked finding asks what the review cannot settle, last (gitlab-comments.md)'
                         % (fid, lang, at, question, suggestion))
            elif question in plain:
                fail('%s: %s GitLab text at %s has "%s", which only a question or an unchecked finding has; a %s '
                     'names what is proven (gitlab-comments.md)' % (fid, lang, at, question, w.get('kind')))
            if w.get('kind') not in ('problem', 'improvement'):
                if suggestion + ':' in plain and not asks:
                    fail('%s: %s GitLab text at %s has "%s:", which only a problem or an improvement has; a %s says its '
                         'point directly (gitlab-comments.md)' % (fid, lang, at, suggestion, w.get('kind')))
            elif w.get('kind') == 'problem' and not unchecked:
                open_fix = isinstance(w.get('fixOpen'), str)
                proposes = suggestion + ':' in plain or '```suggestion' in t
                if open_fix and proposes:
                    fail('%s: %s GitLab text at %s has "%s:", but the fix is open (fixOpen): the comment ends with its '
                         'finding (gitlab-comments.md)' % (fid, lang, at, suggestion))
                elif not open_fix and not proposes:
                    fail('%s: %s GitLab text at %s needs "%s:": a problem whose fix is clear proposes it '
                         '(gitlab-comments.md)' % (fid, lang, at, suggestion))


# ---------------------------------------------------------------- diff and links

def unquote_path(p):
    """Git's C-style quoted path ("a/\\303\\244.ts") to text."""
    if len(p) >= 2 and p[0] == p[-1] == '"':
        p = p[1:-1].encode('latin-1', 'backslashreplace').decode('unicode_escape').encode('latin-1').decode('utf-8')
    return p


# the lines of context the page shows around the lines a comment marks, inside its hunk
COMMENT_CONTEXT_LINES = 3


def diff_rows(text):
    """Every line of a unified diff's hunks, per file and in order: {path: [hunk, …]}, each hunk a list of
    [old line or None, new line or None, ' ' | '+' | '-', text]; the path as parse_diff names it."""
    files, cur, old, new, old_path = {}, None, None, None, None
    for line in text.splitlines():
        if line.startswith('diff --git '):
            cur, old, new, old_path = None, None, None, None
            continue
        if old is None and line.startswith('--- '):
            old_path = unquote_path(line[4:].rstrip('\t'))
            continue
        if old is None and line.startswith('+++ '):
            path = unquote_path(line[4:].rstrip('\t'))
            path = old_path if path == '/dev/null' else path
            cur = files.setdefault(re.sub(r'^[ab]/', '', path or ''), [])
            continue
        m = re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)', line)
        if m and cur is not None:
            old, new = int(m.group(1)), int(m.group(2))
            cur.append([])
            continue
        if old is None or cur is None or not cur or line.startswith('\\'):
            continue
        kind, body = (line[:1] or ' '), line[1:]
        if kind == '+':
            cur[-1].append([None, new, '+', body])
            new += 1
        elif kind == '-':
            cur[-1].append([old, None, '-', body])
            old += 1
        elif kind == ' ':
            cur[-1].append([old, new, ' ', body])
            old, new = old + 1, new + 1
        else:
            old, new = None, None  # the next file's header follows
    return files


def comment_lines(rows, c):
    """The lines a `line` comment marks in GitLab, with COMMENT_CONTEXT_LINES of context inside its hunk: each
    [old, new, kind, text, marked]; None for any other anchor or a place the diff does not hold."""
    if c.get('anchor') != 'line' or not isinstance(c.get('startLine'), int):
        return None
    start = c['startLine']
    end = c['endLine'] if isinstance(c.get('endLine'), int) and not isinstance(c.get('endLine'), bool) else start
    col = 0 if c.get('side') == 'old' else 1
    for hunk in rows.get(c.get('path') or '', []):
        hit = [i for i, r in enumerate(hunk) if r[col] is not None and start <= r[col] <= end]
        if hit:
            lo, hi = max(0, hit[0] - COMMENT_CONTEXT_LINES), min(len(hunk), hit[-1] + 1 + COMMENT_CONTEXT_LINES)
            return [r + [i in hit] for i, r in enumerate(hunk) if lo <= i < hi]
    return None


def with_comment_lines(data, diff_text):
    """The cards as the page gets them, each `line` comment with the lines it marks (comment_lines), so the reader
    sees in the report what to select in GitLab; data.json holds none of them."""
    rows = diff_rows(diff_text) if diff_text else {}
    out = []
    for g in data:
        if not (rows and isinstance(g, dict) and isinstance(g.get('gitlab'), list)):
            out.append(g)
            continue
        g = dict(g)
        comments = []
        for c in g['gitlab']:
            lines = comment_lines(rows, c) if isinstance(c, dict) else None
            comments.append(dict(c, lines=lines) if lines else c)
        g['gitlab'] = comments
        out.append(g)
    return out


# a paragraph of a part's details that is only a code span naming a place in the change, `path:N` or `path:N-M`: the
# page shows that place's lines from change.diff under it (report-sections.md, Findings 3.2, Code in the details)
CODE_REF = re.compile(r'^`([^`\s]+?):(\d+)(?:[-–](\d+))?`$')
FENCE = re.compile(r'^```[^\n]*\n[\s\S]*?\n```[ \t]*$', re.M)


def prose(text):
    """A part's details without its code blocks and without its code reference paragraphs: the text that names places."""
    return '\n\n'.join(p for p in re.split(r'\n\s*\n', FENCE.sub('', text)) if not CODE_REF.match(p.strip()))


def code_refs(text):
    """The code reference paragraphs of a part's details, outside its code blocks: [(ref as written, path, start, end)]."""
    out = []
    for para in re.split(r'\n\s*\n', FENCE.sub('', text)):
        m = CODE_REF.match(para.strip())
        if m:
            start = int(m.group(2))
            out.append((para.strip()[1:-1], m.group(1), start, int(m.group(3)) if m.group(3) else start))
    return out


def diff_path(rows, path):
    """The file of change.diff a written path names: the same path, else the one file whose path ends in it.
    Returns (path, None) or (None, the number of files it names)."""
    if path in rows:
        return path, None
    hits = [p for p in rows if p.endswith('/' + path.lstrip('/'))]
    return (hits[0], None) if len(hits) == 1 else (None, len(hits))


def ref_lines(rows, path, start, end):
    """The lines start..end (new side) of a file of change.diff, each [old, new, kind, text], from the first to the
    last inside one hunk, removed lines between them included; None unless every line of the range is in one hunk."""
    for hunk in rows.get(path, []):
        hit = [i for i, r in enumerate(hunk) if r[1] is not None and start <= r[1] <= end]
        if hit and len(hit) == end - start + 1:
            return [r[:4] for r in hunk[hit[0]:hit[-1] + 1]]
    return None


# a code block of one line counts as copied from the change from this many characters on
COPIED_LINE_MIN = 20


def short_path(rows, path):
    """The shortest end of a path of change.diff that names only that file (diff_path), for a readable reference."""
    parts = path.split('/')
    for n in range(1, len(parts) + 1):
        end = '/'.join(parts[-n:])
        if diff_path(rows, end)[0] == path:
            return end
    return path


def copied_place(rows, block):
    """The place of the change a code block copies: 'path:start-end' when its lines that are not blank, two or more or
    one of COPIED_LINE_MIN characters, stand one after another on the new side of one hunk, indentation aside; else
    None. A shorter single line ("}") may match by chance."""
    want = [l.strip() for l in block.split('\n') if l.strip()]
    if not want or (len(want) == 1 and len(want[0]) < COPIED_LINE_MIN):
        return None
    for path, hunks in rows.items():
        for hunk in hunks:
            have = [(r[1], r[3].strip()) for r in hunk if r[1] is not None and r[3].strip()]
            for i in range(len(have) - len(want) + 1):
                if all(have[i + j][1] == w for j, w in enumerate(want)):
                    start, end = have[i][0], have[i + len(want) - 1][0]
                    return '%s:%d' % (short_path(rows, path), start) + ('-%d' % end if end != start else '')
    return None


def marked_ranges(g):
    """The new-side ranges the card's line comments mark: [(path, start, end)]."""
    out = []
    for c in g.get('gitlab') or []:
        if isinstance(c, dict) and c.get('anchor') == 'line' and c.get('side') != 'old' and isinstance(c.get('startLine'), int):
            end = c['endLine'] if isinstance(c.get('endLine'), int) and not isinstance(c.get('endLine'), bool) else c['startLine']
            out.append((c.get('path'), c['startLine'], end))
    return out


def check_code_refs(data, diff_text):
    """Every code reference in a part's details names lines of change.diff; in the comment's details none repeats the
    lines the comment marks, and every place in the diff the details name, outside the marked lines, has its code: a
    reference paragraph whose range holds it. Without change.diff nothing is checked."""
    rows = diff_rows(diff_text) if diff_text else {}
    if not rows:
        return
    for g in data:
        if not (isinstance(g, dict) and isinstance(g.get('parts'), dict)):
            continue
        fid, marked = g.get('id'), marked_ranges(g)
        for k in CARD_PARTS:
            more = (g['parts'].get(k) or {}).get('more') if isinstance(g['parts'].get(k), dict) else None
            if not is_pair(more):
                continue
            for i, lang in enumerate(['English', 'German']):
                for m in FENCE.finditer(more[i]):
                    place = copied_place(rows, re.sub(r'^```[^\n]*\n|\n```[ \t]*$', '', m.group(0)))
                    if place:
                        fail('%s: the %s parts.%s.more copies %s of the change as a code block: a paragraph that is '
                             'only `%s` shows it (report-sections.md, Findings 3.2, Code in the details)'
                             % (fid, lang, k, place, place))
                shown = []
                for ref, path, start, end in code_refs(more[i]):
                    full, n = diff_path(rows, path)
                    if n:
                        fail('%s: the %s parts.%s.more: `%s` names %d files of change.diff; give more of the path'
                             % (fid, lang, k, ref, n))
                        continue
                    if not full or end < start or ref_lines(rows, full, start, end) is None:
                        fail('%s: the %s parts.%s.more: `%s` is not in change.diff; code the change does not touch '
                             'is copied as a block between three backticks, its file:line before it' % (fid, lang, k, ref))
                        continue
                    if k == 'comment' and any(p == full and s <= end and start <= e for p, s, e in marked):
                        fail('%s: the %s parts.comment.more: `%s` repeats the lines the comment marks, which stand '
                             'under its place line' % (fid, lang, ref))
                    shown.append((full, start, end))
                if k != 'comment':
                    continue
                text = prose(more[i])
                for m in FILE_LINE.finditer(text):
                    rest = re.match(r'[-–](\d+)', text[m.end():])
                    place = m.group(0) + (rest.group(0) if rest else '')
                    path, start = m.group(0).rsplit(':', 1)
                    start = int(start)
                    end = int(rest.group(1)) if rest else start
                    full, _ = diff_path(rows, path)
                    if not full or end < start or ref_lines(rows, full, start, end) is None:
                        continue  # outside the diff: copied as a code block, which nothing here can check
                    if any(p == full and s <= end and start <= e for p, s, e in marked):
                        continue
                    if not any(p == full and s <= start and end <= e for p, s, e in shown):
                        fail('%s: the %s parts.comment.more names %s in the diff without its code: add the paragraph '
                             '`%s` (report-sections.md, Findings 3.2, Code in the details)' % (fid, lang, place, place))


def with_code_refs(data, diff_text):
    """The cards as the page gets them, each with `code`: the lines of every code reference in its parts' details,
    by the reference as written (ref_lines); data.json holds none of them."""
    rows = diff_rows(diff_text) if diff_text else {}
    out = []
    for g in data:
        code = {}
        if rows and isinstance(g, dict) and isinstance(g.get('parts'), dict):
            for v in g['parts'].values():
                for text in (v.get('more') if isinstance(v, dict) and is_pair(v.get('more')) else []):
                    for ref, path, start, end in code_refs(text):
                        full, _ = diff_path(rows, path)
                        lines = ref_lines(rows, full, start, end) if full else None
                        if lines:
                            code[ref] = lines
        out.append(dict(g, code=code) if code else g)
    return out


def parse_diff(text):
    """Map each file of a unified diff to the GitLab line codes of its lines.

    GitLab's anchor for a line is <sha1 of the file path>_<old>_<new>. Both counters hold the next line
    number: an added line carries the next old number, a removed line the next new number.
    Returns {new_path: {'new': {new line: (old, new)}, 'old': {old line: (old, new)}}}.
    The file path comes from the ---/+++ header lines, so quoted paths and paths with spaces both work.
    """
    files, cur, old, new, old_path = {}, None, None, None, None
    for line in text.splitlines():
        if line.startswith('diff --git '):
            cur, old, new, old_path = None, None, None, None
            # a renamed, binary or mode-only file has no +++ header and no hunk: the header's new side names the changed
            # file; the old side of a rename and a copy source are no changed files of the subject
            files.setdefault(header_path(line[len('diff --git '):]), {'new': {}, 'old': {}})
            continue
        m = re.match(r'(?:rename|copy) to (.*)$', line)
        if m and old is None:
            files.setdefault(unquote_path(m.group(1)), {'new': {}, 'old': {}})
            continue
        if old is None and line.startswith('--- '):
            old_path = unquote_path(line[4:].rstrip('\t'))
            continue
        if old is None and line.startswith('+++ '):
            path = unquote_path(line[4:].rstrip('\t'))
            path = old_path if path == '/dev/null' else path
            path = re.sub(r'^[ab]/', '', path or '')
            cur = files.setdefault(path, {'new': {}, 'old': {}})
            continue
        m = re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)', line)
        if m:
            old, new = int(m.group(1)), int(m.group(2))
            continue
        if cur is None or old is None or line[:1] not in ('+', '-', ' '):
            continue
        if line[0] == '+':
            cur['new'][new] = (old, new)
            new += 1
        elif line[0] == '-':
            cur['old'][old] = (old, new)
            old += 1
        else:
            cur['new'][new] = cur['old'][old] = (old, new)
            old, new = old + 1, new + 1
    return files


def header_path(pair):
    """The b/ side of a `diff --git a/P b/Q` header. When both sides are the same path, the header is split in the
    middle, so a path that holds " b/" stays whole."""
    n = (len(pair) - 5) // 2
    if pair.startswith('a/') and pair[2 + n:5 + n] == ' b/' and pair[2:2 + n] == pair[5 + n:]:
        return pair[5 + n:]
    m = re.match(r'("(?:[^"\\]|\\.)*"|a/.*?) ("(?:[^"\\]|\\.)*"|b/.*)$', pair)
    return re.sub(r'^b/', '', unquote_path(m.group(2))) if m else ''


def is_line(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def is_note_id(v):
    """A GitLab note id: a positive integer, like a line number."""
    return is_line(v)


def comment_place(c):
    """A comment's place as text: path, :startLine, –endLine; '' for a general MR comment without a file."""
    start, end = c.get('startLine'), c.get('endLine')
    return '%s%s%s' % (c.get('path') or '', ':%s' % start if start is not None else '', '–%s' % end if end is not None else '')


def link_key(c):
    """The key of a comment's link, as in the template's linkKey: path:startLine, plus '|old' for a removed line;
    note:<id> for a reply in a thread."""
    if c.get('anchor') == 'thread':
        return 'note:%s' % c.get('note')
    return '%s:%s%s' % (c.get('path') or '', c.get('startLine') or '', '|old' if c.get('side') == 'old' else '')


def check_anchors(spec, data, diff, diff_file):
    """Every `line` anchor lies inside a hunk of the diff, every line of a range in the same hunk, every `file`
    anchor names a file of the diff, with or without an MR, and every `mr` comment with a path names its file and line
    in both texts."""
    if not gitlab_on(spec):
        return []
    for f in data:
        for c in f.get('gitlab') or []:
            if c.get('anchor') != 'mr' or not c.get('path'):
                continue
            # A general MR comment shows no file in GitLab: its text names the place, or the author cannot find it.
            name = c['path'].rsplit('/', 1)[-1]
            place = '%s:%s' % (name, c['startLine']) if is_line(c.get('startLine')) else name
            for lang, text in zip(('EN', 'DE'), c.get('text') or []):
                if place not in (text or ''):
                    fail('%s: mr comment on %s does not name `%s` in its %s text (GitLab shows no file for it)'
                         % (f.get('id'), comment_place(c), place, lang))
    if not diff:
        return ['%s missing or empty: line and file anchors not checked' % diff_file]
    for f in data:
        for c in f.get('gitlab') or []:
            path, start, end = c.get('path') or '', c.get('startLine'), c.get('endLine')
            if c.get('anchor') == 'line' and is_line(start):
                lines = diff.get(path, {}).get('old' if c.get('side') == 'old' else 'new', {})
                last = end if is_line(end) and end > start else start
                gap = next((n for n in range(start, last + 1) if n not in lines), None)
                if gap == start:
                    fail('%s: line anchor %s is outside the diff hunks (use anchor "file")' % (f.get('id'), comment_place(c)))
                elif gap:
                    fail('%s: line range %s leaves the diff hunk at line %d (end the range inside the hunk)'
                         % (f.get('id'), comment_place(c), gap))
            elif c.get('anchor') == 'file' and path not in diff:
                fail('%s: file anchor %s is not in the diff (use anchor "mr")' % (f.get('id'), comment_place(c)))
    return []


def gitlab_links(spec, data, diff):
    """Return {comment key: URL into the MR's diff view}, empty when findings.json has no mrUrl.

    The key is link_key; the template looks it up. A general MR comment links to the MR. A range links to its first
    line: GitLab's line code names one line, and the report's hint names the rest.
    """
    base = (spec.get('mrUrl') or '').rstrip('/')
    if not base:
        return {}  # no MR: the comments stay plain text
    links = {}
    for f in data:
        for c in f.get('gitlab') or []:
            anchor = c.get('anchor')
            if anchor == 'mr':
                links[link_key(c)] = base
                continue
            if anchor == 'thread':
                links[link_key(c)] = '%s#note_%s' % (base, c.get('note'))
                continue
            path, start = c.get('path') or '', c.get('startLine')
            href = '%s/diffs#%s' % (base, hashlib.sha1(path.encode()).hexdigest())
            pos = diff.get(path, {}).get('old' if c.get('side') == 'old' else 'new', {}).get(start) if is_line(start) else None
            if anchor == 'line' and pos:
                href += '_%d_%d' % pos
            links[link_key(c)] = href
    return links


# ---------------------------------------------------------------- report

def topic_toc(groups):
    """The third level of the table of contents: one link per topic group of 3.2, unnumbered like its heading."""
    if not groups:
        return ''
    return '\n          <ol class="toc-sub3">\n' + ''.join(
        '            <li><a href="#topic-%s"><span data-lang="en">%s</span><span data-lang="de">%s</span></a></li>\n'
        % (html.escape(g['id']), html.escape(g['name'][0]), html.escape(g['name'][1])) for g in groups) + '          </ol>\n        '


def build_toc(page, groups=()):
    """The table of contents from the parsed report: every section with an id, and in it every .subsec that
    check_subsections accepts (an id, an <h3> first), the same ones the CSS counter numbers; under the findings
    (3.2) one entry per topic group, in the order of topic_groups, so a click jumps to a topic."""
    def inner(node):
        a, b = node.get('inner', (0, 0))
        return page[a:b].strip()
    items = []
    for sec in walk(parse_html(page)):
        if sec['tag'] != 'section' or not sec['attrs'].get('id'):
            continue
        sid = sec['attrs']['id']
        h2 = next((c for c in sec['children'] if c['tag'] == 'h2'), None)
        subs = []
        for n in walk(sec):
            kids = n['children']
            if 'subsec' in n['attrs'].get('class', '').split() and n['attrs'].get('id') and kids and kids[0]['tag'] == 'h3':
                subs.append((html.escape(n['attrs']['id']), inner(kids[0])))
        li = '    <li><a href="#%s">%s</a>' % (html.escape(sid), inner(h2) if h2 else html.escape(sid))
        if subs:
            li += '\n      <ol class="toc-sub">\n' + ''.join(
                '        <li><a href="#%s">%s</a>%s</li>\n' % (i, h3, topic_toc(groups) if i == 'findings' else '')
                for i, h3 in subs) + '      </ol>\n    '
        items.append(li + '</li>')
    if 'id="overview"' in page:
        items.insert(0, '    <li class="toc-top"><a href="#overview"><span data-lang="en">Overview</span>'
                        '<span data-lang="de">Überblick</span></a></li>')
    return '<ol>\n' + '\n'.join(items) + '\n  </ol>'


def title_parts(meta, notes):
    """The tab and brand line (`<name> · <subject> · <ticket>`, else `<title> · <ticket>`) and the heading per language
    (the name, else `Review of <subject>`); MR and ticket stand once each in their header rows."""
    name, ticket = str(meta.get('name') or '').strip(), str(meta.get('ticket') or '').strip()
    if ticket and not TICKET.match(ticket):
        fail('meta.ticket %r is no ticket key' % ticket)
    if len(name) > NAME_MAX:
        fail('meta.name is %d characters, at most %d' % (len(name), NAME_MAX))
    if not name:
        notes.append('meta.name missing: the title shows no name')
    line = ' · '.join(x for x in ([name, str(meta.get('subject', ''))] if name else [str(meta.get('title', ''))]) + [ticket] if x)
    if name:
        return line, [name, name]
    return line, [word + ' ' + str(meta.get('subject', '')) for word in ('Review of', 'Review von')]


def own_mr(mr_base):
    """The pattern of the MR's own number in header text (`MR !123` or `!123`), None without an MR URL."""
    m = re.search(r'/merge_requests/(\d+)$', mr_base)
    return re.compile(r'(?:MR )?!%s(?!\d)' % m.group(1)) if m else None


def state_value(meta, mr_base, suffix):
    """The reviewed-up-to row: the first sha of meta.state shortened, linked to its commit when the MR's project is
    known, with the suffix (branch head) for a branch, MR or PR; other subject types show meta.state as it is."""
    esc = html.escape(str(meta.get('state', '')))
    m = re.search(r'\b[0-9a-f]{7,40}\b', esc)
    if not m or not suffix:
        return esc
    sha = m.group(0)
    project = re.sub(r'/-/merge_requests/\d+$', '', mr_base)
    short = sha[:10]
    if project != mr_base:
        short = '<a href="%s/-/commit/%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
            html.escape(project, quote=True), sha, short)
    return esc[:m.start()] + short + esc[m.end():] + ' (' + lang_pair(suffix) + ')'


def header_notes(meta, mr_base):
    """Notes for a header value that repeats what another row shows: the ticket or the head sha in the subject line,
    the subject's own MR or the ticket in the further sources."""
    out, ticket = [], str(meta.get('ticket') or '').strip()
    subject_line, reference = str(meta.get('subjectLine', '')), str(meta.get('reference', ''))
    key = re.compile(r'(?<![\w/.-])%s(?![\w-])' % re.escape(ticket)) if ticket else None
    sha = re.search(r'\b[0-9a-f]{7,40}\b', str(meta.get('state', '')))
    mr = own_mr(mr_base)
    if key and key.search(subject_line):
        out.append('meta.subjectLine names the ticket, which the Ticket row shows')
    if sha and sha.group(0)[:7] in subject_line:
        out.append('meta.subjectLine names the head sha, which the reviewed-up-to row shows')
    if mr and mr.search(reference) or key and key.search(reference):
        out.append('meta.reference names the MR or the ticket, which their rows show')
    return out


def link_tickets(text, ticket, base=''):
    """Link every key of the ticket's Jira project in escaped header text to `base`; a key inside a branch name, path or
    word stays plain, so `ab/PROJ-1-x` and `UTF-8` are never links. Without a base, keys stay plain."""
    if not ticket or not base:
        return text
    key = re.compile(r'(?<![\w/.-])%s-\d+(?![\w-])' % re.escape(ticket.split('-')[0]))
    return key.sub(lambda m: '<a href="%s%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
        html.escape(base, quote=True), m.group(0), m.group(0)), text)


def slug(text):
    text = ''.join(TRANSLIT.get(c, c) for c in text)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def run_copy_name(meta):
    """The run-folder name of this review: `<key>[-<ticket>][-<name>]-<date>-<short sha or files>-<run>`; None before
    the run id is set (SKILL.md step 5)."""
    # set once at the first copy, so an update (a new sha, a new name or ticket) keeps the earlier run's folder
    if meta.get('runName'):
        return str(meta['runName'])
    if not meta.get('run'):
        return None
    if meta.get('subjectType', 'branch') in NO_MANUAL_TYPES:
        sha = 'files'
    else:
        m = re.search(r'\b[0-9a-f]{7,40}\b', str(meta.get('state', '')))
        if not m:
            return None
        sha = m.group(0)[:10]
    parts = [meta.get('key', ''), slug(str(meta.get('ticket') or '')), slug(str(meta.get('name') or '')),
             str(meta.get('date', '')), sha, str(meta['run'])]
    return '-'.join(p for p in parts if p)


def topic_groups(spec):
    """The topic groups of 3.2 for the page script: the groups in order (cross last, only when a finding has it),
    each finding's group, and the labels of the group heading."""
    groups = [{'id': th['id'], 'name': th['name'], 'approach': th['approach']}
              for th in spec.get('topics') or [] if isinstance(th, dict) and is_pair(th.get('name'))]
    of = dict((f['id'], f.get('topic')) for f in spec['findings'])
    # code files have no topics: no group exists and the page lists the cards flat
    if groups and CROSS_TOPIC in of.values():
        groups.append({'id': CROSS_TOPIC, 'name': CROSS_LABEL, 'approach': True})
    return {'groups': groups, 'of': of, 'notApproach': NOT_APPROACH_LABEL, 'none': NONE_LABEL}


def fill_template(spec, data, diff, blockers):
    """The template with every {{placeholder}} filled, before any writer content goes in."""
    page = TEMPLATE.read_text()
    meta = spec.get('meta', {})
    if not str(meta.get('worktree', '')).strip():
        page = page.replace('Worktree: <code>{{worktree}}</code>. ', '')
    if not gitlab_on(spec):
        # no comments at all for this subject type: one line instead of the filter note and the filter-empty message
        page = re.sub(r'(<div id="gitlab" class="subsec">\s*<h3>.*?</h3>\s*)<p class="note">.*?</p>', r'\1', page, count=1, flags=re.S)
        page = re.sub(r'(<p class="empty" id="gitlab-empty" hidden>).*?(</p>)',
                      lambda m: m.group(1) + lang_pair(['No GitLab comments for this subject type.',
                                                        'Keine GitLab-Kommentare für diese Art von Gegenstand.']) + m.group(2),
                      page, count=1, flags=re.S)
    _, heading, holds, where = SUBJECT_TYPES.get(meta.get('subjectType', 'branch'), SUBJECT_TYPES['branch'])
    severities = [f['severity'] for f in spec['findings']]
    values = dict((k, str(meta.get(k, ''))) for k in META)
    values.update(subjectHeadingEn=heading[0], subjectHeadingDe=heading[1], blockerHoldsEn=holds[0], blockerHoldsDe=holds[1],
                  changesInEn=where[0], changesInDe=where[1])
    values.update(nFindings=str(len(severities)), nBlocking=str(severities.count('blocking')),
                  nNonBlocking=str(severities.count('non-blocking')), verdictClass='fail' if blockers else 'ok')
    keys = [k for k, _ in ASPECTS]
    for f in spec['findings']:
        if f['aspect'] not in keys:
            fail('%s: aspect %r is not one of %s' % (f['id'], f['aspect'], ', '.join(keys)))
    kinds = [k for k in KINDS if any(f.get('kind') == k for f in spec['findings'])]
    page = page.replace('        <!-- kindchips: generated by assemble.py from the findings\' kinds -->\n', ''.join(
        '        <button type="button" class="chip" data-filter="kind" data-value="%s" aria-pressed="false">%s</button>\n'
        % (k, lang_pair(KIND_LABELS[k])) for k in kinds))
    used = [(k, label) for k, label in ASPECTS if any(f['aspect'] == k for f in spec['findings'])]
    chips = ''.join('        <button type="button" class="chip" data-filter="aspect" data-value="%s" aria-pressed="false">%s</button>\n'
                    % (k, lang_pair(label)) for k, label in used)
    page = page.replace('        <!-- aspectchips: generated by assemble.py from the findings\' aspects -->\n', chips)
    page = page.replace('{{aspects}}', script_json(dict(used)))
    page = page.replace('{{topics}}', script_json(topic_groups(spec)))
    page = page.replace('{{kindLabels}}', script_json(KIND_LABELS)).replace('{{severityLabels}}', script_json(SEVERITY_LABELS))
    page = page.replace('{{partLabels}}', script_json([[k, PART_LABELS[k]] for k in CARD_PARTS]))
    page = page.replace('{{proofLabels}}', script_json(PROOF_LABELS)).replace('{{effortLabels}}', script_json(EFFORT_LABELS))
    page = page.replace('{{notRunCard}}', script_json(NOT_RUN_CARD))
    # filled in main after the placeholder check: a command in an entry may hold braces
    page = page.replace('    <!-- notRun box: assemble.py writes it from findings.json notRun when it holds an entry -->\n',
                        NOT_RUN_MARK, 1)
    links = gitlab_links(spec, data, diff)
    page = page.replace('{{gitlabLinks}}', script_json(links))
    jira_ticket = str(meta.get('ticket') or '').strip()
    base = ticket_base(meta)
    page = page.replace('{{jiraLinks}}', script_json({'base': base, 'project': jira_ticket.split('-')[0]}
                                                     if jira_ticket and base else None))
    notes = []
    values['titleLine'], (values['headingEn'], values['headingDe']) = title_parts(meta, notes)
    page = page.replace('{{movedNote}}', moved_note(meta))
    mr_base = (spec.get('mrUrl') or '').rstrip('/')
    ticket = str(meta.get('ticket') or '').strip()
    eyebrow, subject_label, state_label, suffix = HEADER_LABELS.get(meta.get('subjectType', 'branch'), HEADER_LABELS['branch'])
    page = page.replace('{{eyebrow}}', lang_pair(eyebrow)).replace('{{subjectLabel}}', lang_pair(subject_label))
    page = page.replace('{{stateLabel}}', lang_pair(state_label))
    page = page.replace('{{stateValue}}', state_value(meta, mr_base, suffix))
    page = page.replace('{{linesChanged}}', lines_changed(meta.get('lines')))
    page = page.replace('{{aspectLegend}}', aspect_legend()).replace('{{kindLegend}}', kind_legend())
    page = page.replace('{{verdictLine}}', verdict_line(str((spec.get('verdict') or {}).get('word', ''))))
    ticket_row = '    <div><dt>Ticket</dt><dd>%s</dd></div>\n' % link_tickets(html.escape(ticket), ticket, base) if ticket else ''
    page = page.replace('    <!-- ticket row: assemble.py writes it when meta.ticket is set -->\n', ticket_row, 1)
    slack = str(spec.get('slackUrl') or '')
    slack_row = ('    <div><dt>Slack</dt><dd><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></dd></div>\n' % (
        html.escape(slack, quote=True), lang_pair(['Review request', 'Review-Anfrage']))
        if SLACK_URL.fullmatch(slack) else '')
    page = page.replace('    <!-- slack row: assemble.py writes it when slackUrl is set -->\n', slack_row, 1)
    notes.extend(header_notes(meta, mr_base))
    for k, v in values.items():
        esc = html.escape(v)  # meta.key is a checked slug, so escaping leaves it unchanged
        if k == 'subjectLine' and own_mr(mr_base):
            esc, linked = own_mr(mr_base).subn(lambda m: '<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
                html.escape(mr_base, quote=True), m.group(0)), esc, count=1)
            if not linked:
                notes.append('mrUrl set but meta.subjectLine has no "!<number>" of it: the header does not link the MR')
        if k == 'reference':
            esc = link_tickets(esc, ticket, base)
        page = page.replace('{{%s}}' % k, esc)
    if not values.get('reference', '').strip():
        page = re.sub(r'[ \t]*<p class="further">.*?</p>(<!--.*?-->)?\n', '', page, count=1)
    if gitlab_on(spec):
        preset = load_convention(convention_name(spec))
        page = page.replace('{{convention}}', script_json(preset['prefix']))
        page = page.replace('{{conventionLine}}', '%s: <a href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
            lang_pair(['Comment convention', 'Kommentarkonvention']), html.escape(preset['source'], quote=True),
            html.escape(preset['label'])))
    else:
        page = page.replace('{{convention}}', '{}')
        page = re.sub(r'[ \t]*<p class="convention">.*?</p>(<!--.*?-->)?\n', '', page, count=1)
    effort = effort_line(meta)
    if effort:
        page = page.replace('{{effortLine}}', effort)
    else:
        page = re.sub(r'[ \t]*<p class="effort">\{\{effortLine\}\}</p>\n', '', page, count=1)
    # filled once the 3.4 fragment is read (main)
    page = page.replace('{{reviewComment}}', REVIEW_COMMENT_MARK)
    page = page.replace('{{reviewSummaryTop}}', REVIEW_TOP_MARK)
    for left in re.findall(r'\{\{\w+\}\}', page):
        fail('template placeholder left unfilled: ' + left)
    return page, len(links), notes


def load_spec(path):
    """Parse findings.json, the orchestrator's record; None when it is missing or malformed."""
    if not path.exists():
        fail('missing findings.json')
        return None
    try:
        spec = json.loads(path.read_text())
    except ValueError as e:
        # the position only, as for data.json
        fail('findings.json is not valid JSON at line %d, column %d' % (getattr(e, 'lineno', 0), getattr(e, 'colno', 0)))
        return None
    if not isinstance(spec, dict) or not isinstance(spec.get('findings'), list) or \
            not all(isinstance(f, dict) for f in spec['findings']):
        fail('findings.json must be an object with a findings array of objects')
        return None
    return spec



def node_error(stderr):
    """node --check prints the file:line first and the SyntaxError a few lines later; give both."""
    lines = [l.strip() for l in stderr.splitlines() if l.strip()]
    if not lines:
        return 'node exited non-zero without a message'
    msg = next((l for l in lines if re.match(r'\w*Error\b', l)), '')
    return lines[0] + (' ' + msg if msg and msg != lines[0] else '')


# every line fits one Read call (about 25k tokens; HTML with German text runs near 2.3 bytes per token), so a
# publish target that reads the files before it sends them can read each in parts
READ_PART_BYTES = 45000


# a larger file is cut into parts, so a publish target that sends files in batches can fit the page and one part
CHUNK_BYTES = 180000
PUBLISH_DATA = [('findings', 'data'), ('manual', 'manual')]


def pushed_files(base, items, var, tail='', limit=CHUNK_BYTES):
    """{file name: script} pushing `items` (JSON texts) onto window.<var>: one file <base>.js, or <base>-1.js,
    <base>-2.js, … of at most about `limit` bytes each when one would be larger; `tail` ends the last file."""
    groups, size = [[]], 0
    for item in items:
        b = len(item.encode('utf-8')) + 2
        if groups[-1] and size + b > limit:
            groups.append([])
            size = 0
        groups[-1].append(item)
        size += b
    names = ['%s.js' % base] if len(groups) == 1 else ['%s-%d.js' % (base, i) for i in range(1, len(groups) + 1)]
    files = {n: '(window.%s = window.%s || []).push(\n%s\n);\n' % (var, var, ',\n'.join(g)) for n, g in zip(names, groups)}
    files[names[-1]] += tail
    return files


def script_tags(files):
    return ''.join('<script src="%s"></script>' % n for n in files)


def split_page(tokenized, tokens, toc, data, manual, limit=CHUNK_BYTES):
    """The report as a page plus files, for the publish: the same document as review.html with the stylesheet, the
    main script, the findings and manual data and each slot moved into a file of its own, so a republish sends and
    reads only what changed. A file over `limit` is cut into parts. Every file keeps one item per line, as
    review.html does."""
    files = {}
    page = tokenized.replace('\x00toc\x00', toc)
    for name in SLOTS:
        var = 'REPORT_SLOT_' + name.upper()
        parts = pushed_files('slots/' + name, [json.dumps(l, ensure_ascii=False) for l in tokens.get(name, '').split('\n')],
                             var, "document.currentScript.insertAdjacentHTML('beforebegin', window.%s.join('\\n'));\n" % var,
                             limit)
        files.update(parts)
        page = page.replace('\x00slot:%s\x00' % name, script_tags(parts))
    findings = pushed_files('findings', [script_json(f) for f in data], 'REPORT_FINDINGS', '', limit)
    files.update(findings)
    files['manual.js'] = 'window.REPORT_MANUAL = %s;\n' % script_json(manual)
    for var, token in PUBLISH_DATA:
        page = page.replace('\x00slot:%s\x00' % token, 'var %s = window.REPORT_%s;\n' % (var, var.upper()))
    a = page.index('<style>')
    b = page.index('</style>', a)
    files['report.css'] = page[a + len('<style>'):b]
    page = page[:a] + '<link rel="stylesheet" href="report.css">' + page[b + len('</style>'):]
    a = page.rindex('<script>')
    b = page.index('</script>', a)
    files['report.js'] = page[a + len('<script>'):b]
    page = (page[:a] + script_tags(findings) + '\n<script src="manual.js"></script>\n<script src="report.js"></script>'
            + page[b + len('</script>'):])
    files['index.html'] = page
    return files


def read_manifest(pub):
    try:
        return json.loads((pub / 'manifest.json').read_text())
    except (OSError, ValueError):
        return {}


def write_publish(pub, files):
    """Write the publish folder and remove the files a previous assemble left that the page no longer loads; returns
    the files that differ from the last publish (manifest.json), index.html always, since every publish sends the
    page."""
    manifest = read_manifest(pub)
    for f in sorted(pub.rglob('*')) if pub.exists() else []:
        if f.is_file() and f.name != 'manifest.json' and str(f.relative_to(pub)) not in files:
            f.unlink()
    changed = []
    for name in sorted(files):
        f = pub / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(files[name])
        if name == 'index.html' or manifest.get(name) != hashlib.sha256(files[name].encode()).hexdigest():
            changed.append(name)
    return changed


def mark_published(d, names=()):
    """Record files as published: their sha256 into publish/manifest.json, for every file of the publish folder, or
    only for `names` (one publish step), keeping the record of the others."""
    pub = d / 'publish'
    if not (pub / 'index.html').exists():
        fail('no publish folder in %s: run assemble.py first' % d)
        return result('assemble.py --mark-published')
    missing = [n for n in names if not (pub / n).is_file()]
    if missing:
        fail('not in the publish folder: ' + ', '.join(missing))
        return result('assemble.py --mark-published')
    paths = [pub / n for n in names] or [f for f in sorted(pub.rglob('*')) if f.is_file() and f.name != 'manifest.json']
    shas = read_manifest(pub) if names else {}
    shas.update({str(f.relative_to(pub)): hashlib.sha256(f.read_bytes()).hexdigest() for f in paths})
    (pub / 'manifest.json').write_text(json.dumps(shas, indent=1, sort_keys=True))
    record_published_texts(d)
    print('marked %d files as published' % len(paths))
    return 0


def record_published_texts(d):
    """The visible texts of the comments and cards as published, in the form of a cold read labels file, in
    <SP>/state/published-labels.json: a cold read after the publish takes only the texts changed since
    (cold_read_input.py --since published; gitlab-comments.md, Cold read). Read from the findings files of the
    publish folder, and only once the manifest records each as sent: a batch without them keeps the earlier record."""
    import cold_read_input  # it imports this module, so only here
    pub = d / 'publish'
    manifest = read_manifest(pub)
    files = sorted(pub.glob('findings*.js'), key=lambda f: int(re.sub(r'\D', '', f.stem) or 0))
    if not files or any(manifest.get(f.name) != hashlib.sha256(f.read_bytes()).hexdigest() for f in files):
        return
    sent = []
    try:
        for f in files:
            js = f.read_text()
            sent += json.loads('[' + js[js.index('.push(\n') + len('.push(\n'):js.rindex('\n);\n')] + ']')
    except ValueError:
        return
    labels = cold_read_input.labels_of(cold_read_input.comments(sent), cold_read_input.cards(sent))
    state = d.parent / 'state'
    state.mkdir(exist_ok=True)
    (state / 'published-labels.json').write_text(json.dumps(labels, ensure_ascii=False, indent=2) + '\n')


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == '--mark-published':
        return mark_published(Path(sys.argv[2]), sys.argv[3:])
    if len(sys.argv) == 3 and sys.argv[1] == '--run-name':
        spec = load_spec(Path(sys.argv[2]) / 'findings.json')
        name = run_copy_name((spec or {}).get('meta') or {}) if spec else None
        if not name:
            fail('no run name: meta.run is not set, or meta.state holds no sha')
            return result('assemble.py --run-name')
        print(name)
        return 0
    if len(sys.argv) != 2 or sys.argv[1].startswith('--'):
        print(__doc__)
        return 2
    d = Path(sys.argv[1])
    spec = load_spec(d / 'findings.json')
    if spec is None:
        return result('assemble.py stopped: findings.json is needed for every check')
    if not complete_findings(spec):
        return result('assemble.py stopped: every finding needs an id, a severity, a kind, an aspect and a package')
    blockers = check_spec(spec)
    topic_ids = check_topics(spec)
    if gitlab_on(spec) and convention_errors(convention_name(spec)):
        return result('assemble.py stopped: the comment convention is needed to build the page')

    data_json = d / 'data.json'
    data = []
    if data_json.exists():
        data = load_data_json(data_json)
        check_findings(spec, data)
    else:
        fail('missing data.json')
    manual_notes = []
    manual = check_manual(spec, d, manual_notes)
    check_cold_read(spec, data, manual_notes)
    check_cold_read_after(spec)
    check_published_texts(d, spec)
    check_proof_word(spec, data, manual_notes)
    not_run = check_not_run(spec)
    check_placeholders(d, data)

    diff_file = d.parent / 'inputs' / 'change.diff'
    diff = parse_diff(diff_file.read_text()) if diff_file.exists() else {}
    notes = check_anchors(spec, data, diff, diff_file)
    check_code_refs(data, diff_file.read_text() if diff_file.exists() else '')
    page, n_links, fill_notes = fill_template(spec, data, diff, blockers)
    notes += fill_notes + manual_notes

    # every slot becomes a token first, so writer text that quotes a slot marker can never match one
    tokens = {}
    for name in SLOTS:
        page, n = re.subn(r'<!-- slot:%s\b.*?<!-- /slot:%s -->' % (name, name), '\x00slot:%s\x00' % name, page, flags=re.S)
        if n != 1:
            fail('slot %s found %d times in the template' % (name, n))
    page, n = re.subn(r'/\* slot:data\b.*?/\* /slot:data \*/', '\x00slot:data\x00', page, flags=re.S)
    if n != 1:
        fail('data slot found %d times in the template' % n)
    page, n = re.subn(r'/\* slot:manual\b.*?/\* /slot:manual \*/', '\x00slot:manual\x00', page, flags=re.S)
    if n != 1:
        fail('manual slot found %d times in the template' % n)
    tokens['manual'] = 'var manual = %s;\n' % script_json(manual)
    toc_mark = '  <!-- toc: generated by assemble.py from the section and subsection headings -->'
    page = page.replace(toc_mark, '\x00toc\x00')
    diff_text = diff_file.read_text() if diff_file.exists() else ''
    data = with_code_refs(with_comment_lines(page_cards(spec, data), diff_text), diff_text)
    tokens['data'] = 'var findings = %s;\n' % script_json_lines(data)

    known = [f.get('id') for f in spec['findings']]
    points = {}
    word = (spec.get('verdict') or {}).get('word', '')
    for name in SLOTS:
        f = d / (name + '.html')
        if not f.exists():
            fail('missing fragment ' + f.name)
            tokens[name] = ''
            continue
        frag = f.read_text().strip('\n').replace('\x00', '')
        root = check_fragment(name, frag)
        if name == 'verdict' and root:
            check_verdict(word, blockers)
            check_verdict_short(root)
            check_verdict_abstract(root)
            check_verdict_no_restate(root)
        if name == 'subject' and root and topic_ids is not None:
            check_topic_links(root, topic_ids, any(f.get('topic') == CROSS_TOPIC for f in spec['findings']))
        if name == 'summary' and root:
            check_summary_ids(root, known)
            check_summary(root)
            frag += unchecked_line(spec['findings'])
        if name == 'good' and root:
            check_good(root)
            points = good_points(root)
        if name == 'method' and root:
            check_method_cold_read(root, spec)
            check_method_cold_read_after(root, spec)
            check_method_withdrawn(root, spec)
        frag = link_text(frag, set(known), str((spec.get('meta') or {}).get('ticket') or '').strip(),
                         ticket_base(spec.get('meta')))
        tokens[name] = frag
    page = page.replace(REVIEW_COMMENT_MARK, review_comment(spec, points))
    page = page.replace(NOT_RUN_MARK, not_run_box(not_run))
    page = page.replace(REVIEW_TOP_MARK, review_comment(spec, points, top=True))
    tokenized = page
    page = re.sub(r'\x00slot:(\w+)\x00', lambda m: tokens.get(m.group(1), ''), page)
    toc = '  ' + build_toc(page, topic_groups(spec)['groups'])
    page = page.replace('\x00toc\x00', toc)
    publish = split_page(tokenized, tokens, toc, data, manual)

    report_root = parse_html(page)
    for i in duplicate_ids(report_root):
        fail('id "%s" occurs more than once in the report (marker ids are unique per figure copy)' % i)

    de, en = lang_counts(report_root)
    if de != en:
        fail('data-lang blocks differ: de %d, en %d' % (de, en))
    scripts = re.findall(r'<script\b[^>]*>(.*?)</script\s*>', page, re.S | re.I)
    js_file = d / 'inline.js'
    js_file.write_text('\n'.join(scripts))
    try:
        chk = subprocess.run(['node', '--check', str(js_file)], capture_output=True, text=True)
        if chk.returncode != 0:
            fail('inline scripts do not parse: ' + node_error(chk.stderr))
    except FileNotFoundError:
        fail('node not found: inline scripts not checked')

    out = d / 'review.html'
    out.write_text(page)
    severities = [f.get('severity') for f in spec['findings']]
    print('wrote %s: %d findings (%s), %d slots, de/en blocks %d/%d, %d GitLab links' % (
        out, len(severities), ', '.join('%s %d' % (s, severities.count(s)) for s in SEVERITIES), len(SLOTS), de, en, n_links))
    for n, line in enumerate(page.split('\n'), 1):
        size = len(line.encode('utf-8'))
        if size > READ_PART_BYTES:
            # a Read part cannot split a line, so a target that reads before it sends could not read the line's file whole
            fail('review.html line %d is %d KB, over the %d KB one Read part holds: break it (a fragment line or one '
                 'finding of data.json)' % (n, size // 1000, READ_PART_BYTES // 1000))
    copy_name = run_copy_name(spec.get('meta') or {})
    if copy_name:
        print('run copy name: ' + copy_name)
    for name in sorted(publish):
        for n, line in enumerate(publish[name].split('\n'), 1):
            if len(line.encode('utf-8')) > READ_PART_BYTES:
                fail('publish/%s line %d is %d KB, over the %d KB one Read part holds: break the fragment line' % (
                    name, n, len(line.encode('utf-8')) // 1000, READ_PART_BYTES // 1000))
    changed = write_publish(d / 'publish', publish)
    print('changed since last publish: ' + ', '.join(changed))
    for n in notes:
        print('note: ' + n)
    if errors:
        print('FAILED, %d problem(s):' % len(errors))
        for e in errors:
            print('- ' + e)
        return 1
    print('OK: report matches findings.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
