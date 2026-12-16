#!/usr/bin/env python3
"""Tests for assemble.py. Run: python3 test_assemble.py

Each test builds a small valid report directory, changes one thing and runs assemble.py on it.
"""
import contextlib
import io
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
NODE = shutil.which('node')
sys.path.insert(0, str(HERE))
EXPLAIN = HERE.parent / 'qubit-explanation-page'
sys.path.insert(0, str(EXPLAIN))
import assemble  # noqa: E402
import render_check  # noqa: E402
import save_output  # noqa: E402

CARD_PARTS = assemble.CARD_PARTS


def at_end(page):
    """Where a probe goes: before </body>, or at the very end, since the template has no body tags."""
    i = page.rfind('</body>')
    return i if i >= 0 else len(page)


def twin(en, de, tag='div'):
    return '<%s data-lang="en">%s</%s><%s data-lang="de">%s</%s>' % (tag, en, tag, tag, de, tag)


def para(en='…', de='…'):
    """A visible paragraph without details: an EN/DE pair of <p>."""
    return '<p data-lang="en">%s</p><p data-lang="de">%s</p>\n' % (en, de)


def disclosure(en='…', de='…', more_en='… <code>src/a.ts:11</code>', more_de='… <code>src/a.ts:11</code>'):
    """A paragraph with details: the paragraph is the summary, the details one EN/DE pair in the .more-body."""
    return ('<details class="pt"><summary><span data-lang="en" class="ptxt">%s</span><span data-lang="de" class="ptxt">%s</span>'
            '<span class="chev" aria-hidden="true"></span></summary><div class="more-body">%s</div></details>\n'
            % (en, de, para(more_en, more_de).strip()))


def text_body(en='…', de='…'):
    """A subsection's default text: a paragraph, and one with details that cite src/a.ts:11."""
    return para(en, de) + disclosure(en, de)


def subsec(sid, en='Title', de='Titel', body=None):
    return '<div id="%s" class="subsec">\n<h3>%s</h3>\n%s</div>\n' % (sid, twin(en, de, 'span'), body or text_body())


def topics_sub(ids=('T1',)):
    """2.3: one line per topic, its name a link to its findings group, in both languages, and a citation."""
    lines = ''.join('<li>%s</li>' % para('<a href="#topic-%s"><strong>Part %s</strong></a>: what it does.' % (i, i),
                                         '<a href="#topic-%s"><strong>Teil %s</strong></a>: was er tut.' % (i, i)).strip()
                    for i in ids)
    return subsec('topics', body='<ol class="topics">%s</ol>\n' % lines + disclosure())


def topic(tid='T1', approach=True):
    return {'id': tid, 'name': ['Part %s' % tid, 'Teil %s' % tid], 'approach': approach, 'files': ['src/a.ts']}


def verdict():
    return para('The MR lets customers book again. The booking is lost on iOS.',
                'Der MR lässt Kunden erneut buchen. Die Buchung geht auf iOS verloren.')


def effort():
    return {'review': {'started': '2026-10-19T10:00:00Z', 'ended': '2026-10-19T10:30:00Z',
                       'runs': {'reviewers': {'Claude': 3}}},
            'report': {'started': '2026-10-19T10:31:00Z', 'ended': '2026-10-19T11:00:00Z',
                       'runs': {'writers': {'Claude': 2}}}}


def summary(ids=('F1',)):
    named = ', '.join(ids)
    return para('Text %s.' % named, 'Text %s.' % named)


def finding(fid='F1', severity='blocking', kind='problem', **kw):
    f = {'id': fid, 'severity': severity, 'kind': kind, 'proposed': severity, 'aspect': 'functionality', 'topic': 'T1', 'package': 'server',
         'file': 'src/a.ts:11', 'trigger': 'When it happens.', 'impact': 'Whom it hits.', 'cause': 'What causes it.',
         'fix': 'The fix.', 'evidence': 'Checked.', 'sources': ['core'], 'check': 'investigator',
         'authorDecides': 'YES' if kind == 'question' else 'NO', 'stepElsewhere': 'NONE'}
    f.update(reason='code-health' if kind in ('nit', 'improvement') else 'broken-intent', proof='traced',
             effort={'level': 'none', 'text': 'Nothing to change.'} if kind == 'note' else {'level': 'small', 'text': 'One place.'})
    if kind == 'nit':
        f['aspect'] = 'style'
    f.update(kw)
    if f.get('check') == 'unchecked' and 'proof' not in kw:
        del f['proof']
    return f


def card(f, gitlab=None):
    """The findings writer's card for a finding: every part a visible text; the comment and the evidence with their
    details, as a Blocker needs them, the others without, so both render paths run. The comment's text is null with
    GitLab comments, which are its core, and a pair without them."""
    parts = {k: {'text': ['Card %s.' % k, 'Karte %s.' % k], 'more': None} for k in CARD_PARTS}
    parts['comment'] = {'text': None if gitlab else ['Increment the counter once.', 'Den Zähler einmal erhöhen.'],
                        'more': ['The path runs through `src/a.ts:11`.', 'Der Weg führt durch `src/a.ts:11`.']}
    # the place the details name shows its code, unless a line comment marks it (report-sections.md, Code in the details)
    if not any(isinstance(c, dict) and c.get('anchor') == 'line' and c.get('path') == 'src/a.ts' and c.get('side') != 'old'
               and c.get('startLine') == 11 for c in gitlab or []):
        parts['comment']['more'] = [t + '\n\n`src/a.ts:11`' for t in parts['comment']['more']]
    parts['evidence']['more'] = ['Read `src/a.ts:11` again.', '`src/a.ts:11` erneut gelesen.']
    if isinstance(f.get('principle'), str) and f['principle'].strip():
        parts['reason']['text'] = ['Card reason, against %s.' % f['principle'], 'Karte reason, gegen %s.' % f['principle']]
    c = {'id': f['id'], 'severity': f['severity'], 'kind': f['kind'], 'aspect': f['aspect'], 'package': f['package'],
         'file': f['file'], 't': ['Title', 'Titel'], 'parts': parts}
    if 'tickets' in f:
        c['tickets'] = list(f['tickets'])
    if gitlab is not None:
        c['gitlab'] = gitlab
    return c


def comment_for(f):
    """The default comment of a finding: its core first, then for a problem or an improvement the rest and a
    Suggestion, for a question its basis and its Question, for an unchecked finding its Question, any other kind its
    point alone."""
    kind = f.get('kind', 'problem')
    if f.get('check') == 'unchecked':
        return comment(en='The queue stops after a failed send.\n\nQuestion: why does `x` reset?',
                       de='Die Queue hält nach einem gescheiterten Senden an.\n\nFrage: Warum setzt `x` zurück?')
    if kind == 'problem':
        return comment()
    if kind == 'improvement':
        return comment(en='The counter would read as what it counts.\n\n`x` names no unit.\n\nSuggestion: name `x` after what it '
                          'counts, e.g. `retries`.',
                       de='Der Zähler wäre nach dem lesbar, was er zählt.\n\n`x` nennt keine Einheit.\n\nVorschlag: `x` nach dem '
                          'benennen, was es zählt, z. B. `retries`.')
    if kind == 'question':
        return comment(en='The queue drops a message after a failed send.\n\nThe `catch` resets `x`.\n\nQuestion: may the '
                          'queue drop it?',
                       de='Die Queue verwirft eine Nachricht nach einem gescheiterten Senden.\n\nDer `catch` setzt `x` '
                          'zurück.\n\nFrage: Darf die Queue sie verwerfen?')
    return comment(en='Name `x` after what it counts, e.g. `retries`.', de='`x` nach dem benennen, was es zählt, z. B. `retries`.')


def comment(path='src/a.ts', startLine=11, anchor='line',
            en='The queue stops once a send fails.\n\n`x` resets the counter. The loop never ends.\n\nSuggestion: increment `x`.',
            de='Die Queue hält an, sobald ein Senden scheitert.\n\n`x` setzt den Zähler zurück. Die Schleife endet nie.\n\n'
               'Vorschlag: `x` erhöhen.', **kw):
    c = {'path': path, 'startLine': startLine, 'anchor': anchor, 'text': [en, de]}
    c.update(kw)
    return {k: v for k, v in c.items() if v is not None}


def cold_read(comments, rounds=1, ref=0, core=0, calque=0, mismatch=0, fixed=None, left=(), cards=1, excess=0):
    items = {'ref': ref, 'core': core, 'excess': excess, 'calque': calque, 'mismatch': mismatch}
    return {'comments': comments, 'cards': cards, 'rounds': rounds, 'items': items,
            'fixed': sum(items.values()) - len(left) if fixed is None else fixed, 'left': list(left)}


def cold_read_paragraph(cr, en=True, de=True):
    """The method section's sentence on a cold read: its comments, its cards, its fixed items and the findings left."""
    left = ' '.join(str(w).split(' ', 1)[0] for w in cr.get('left') or [])
    return twin('<p>Cold read: %s comments, %s cards, %s fixed. Left: %s.</p>'
                % (cr.get('comments'), cr.get('cards'), cr.get('fixed'), left) if en else '<p>Cold read.</p>',
                '<p>Kalt-Lesen: %s Kommentare, %s Karten, %s behoben. Offen: %s.</p>'
                % (cr.get('comments'), cr.get('cards'), cr.get('fixed'), left) if de else '<p>Kalt-Lesen.</p>')


def cold_read_after(findings=('F1',), ref=0, core=0, calque=0, mismatch=0, excess=0, fixed=None, left=()):
    """One entry of notes.coldReadAfterPublish: a cold read of the texts changed after the first publish."""
    items = {'ref': ref, 'core': core, 'excess': excess, 'calque': calque, 'mismatch': mismatch}
    return {'findings': list(findings), 'items': items,
            'fixed': sum(items.values()) - len(left) if fixed is None else fixed, 'left': list(left)}


def cold_read_after_paragraph(entry):
    """The method section's sentence on a cold read after the publish: its findings and its fixed items."""
    ids = ', '.join(str(i) for i in entry.get('findings') or [])
    return twin('<p>Cold read after the publish: %s, %s fixed.</p>' % (ids, entry.get('fixed')),
                '<p>Kalt-Lesen nach der Veröffentlichung: %s, %s behoben.</p>' % (ids, entry.get('fixed')))


def manual_step(mid, do='Open the admin login and sign in.', expect='The dashboard opens.'):
    return {'id': mid, 'do': do, 'expect': expect, 'flow': 'login'}


def manual_json(spec_manual):
    """The translator's manual.json for a findings.json manual block."""
    de = lambda en: 'DE ' + en
    return {'setup': [spec_manual['setup'], de(spec_manual['setup'])],
            'steps': [{'id': s['id'], 'do': [s['do'], de(s['do'])], 'expect': [s['expect'], de(s['expect'])]}
                      for s in spec_manual['steps']]}


def pushed_items(pub, tags):
    """The items a run of <script src> tags pushes, in load order (assemble.pushed_files)."""
    items = []
    for name in re.findall(r'<script src="([^"]+)"></script>', tags):
        js = (pub / name).read_text()
        items += json.loads('[' + js[js.index('.push(\n') + len('.push(\n'):js.index('\n);\n')] + ']')
    return items


def restore_split(pub):
    """The single-file report rebuilt from a publish folder: every external file put back where the page loads it."""
    page = (pub / 'index.html').read_text()
    page = page.replace('<link rel="stylesheet" href="report.css">', '<style>' + (pub / 'report.css').read_text() + '</style>')
    m = re.search(r'((?:<script src="findings(?:-\d+)?\.js"></script>)+)\n<script src="manual.js"></script>\n'
                  r'<script src="report.js"></script>', page)
    findings = assemble.script_json_lines(pushed_items(pub, m.group(1)))
    page = page[:m.start()] + '<script>' + (pub / 'report.js').read_text() + '</script>' + page[m.end():]
    page = re.sub(r'(?:<script src="slots/\w+(?:-\d+)?\.js"></script>)+', lambda m: '\n'.join(pushed_items(pub, m.group(0))), page)
    page = page.replace('var findings = window.REPORT_FINDINGS;', 'var findings = %s;' % findings)
    js = (pub / 'manual.js').read_text()
    page = page.replace('var manual = window.REPORT_MANUAL;', 'var manual = %s;' % js[js.index('= ') + 2:js.rstrip().rindex(';')])
    return page


DIFF = """diff --git a/src/a.ts b/src/a.ts
index 1..2 100644
--- a/src/a.ts
+++ b/src/a.ts
@@ -10,3 +10,4 @@
 a
+b
 c
 d
"""


class Report:
    """A valid report directory under a temporary scratchpad."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sp = Path(self.tmp.name)
        self.dir = self.sp / 'report'
        self.dir.mkdir()
        (self.sp / 'inputs').mkdir()
        (self.sp / 'inputs' / 'change.diff').write_text(DIFF)
        self.findings = [finding()]
        self.cards = None
        self.spec = {
            'meta': {'title': 'Review MR 1', 'key': 'review-mr-1', 'subject': 'MR 1', 'subjectLine': 'b → master, MR !1',
                     'state': 'abc123', 'author': 'A', 'reference': 'master', 'depth': 'standard', 'date': '2026-10-19',
                     'sources': 3, 'lines': 10, 'worktree': '/w', 'runDir': '/w/review-runs/', 'resume': 'claude --resume x',
                     'ticketBrowseUrl': 'https://example.atlassian.net/browse/', 'effort': effort()},
            'gitlab': True, 'verdict': {'word': 'not approved', 'openBlockers': ['F1']},
            'concepts': [], 'notes': {}, 'topics': [topic()], 'notRun': [],
            'manual': {'setup': 'Start the stack.', 'steps': [manual_step('M1')]}}
        self.manual = None  # manual.json; None builds it from spec['manual'], False leaves the file out
        self.frags = {
            'verdict': None,  # built in run() from the open Blockers
            'summary': None,  # built in run() from the open Blockers
            'background': subsec('today'),
            'subject': subsec('goal') + subsec('approach') + topics_sub() + subsec('flow'),
            'questions': twin('<p>No open questions.</p>', '<p>Keine offenen Fragen.</p>'),
            'good': twin('<ul><li>Good.</li></ul>', '<ul><li>Gut.</li></ul>'),
            'checks': twin('<p>Checks.</p>', '<p>Prüfungen.</p>'),
            'method': twin('<p>Method.</p>', '<p>Methode.</p>'),
            'glossary': twin('<dl><dt>A</dt><dd>B</dd></dl>', '<dl><dt>A</dt><dd>B</dd></dl>'),
        }
        self.data = None  # raw data.json text, to test what the parser does with it
        self.cold_read = True  # True: a clean cold read of every comment unless notes set one; False: none
        self.method_cold_read = True  # True: method.html gets a paragraph naming the run's notes.coldRead
        self.method_withdrawn = True  # True: method.html gets a paragraph naming the ids in notes.withdrawn
        self.method_after_publish = True  # True: method.html names each read of notes.coldReadAfterPublish
        self.files_topics = False  # True: a files subject keeps the default topics, to test that they fail

    def run(self):
        if not NODE:
            raise unittest.SkipTest('node not installed: assemble.py checks the inline scripts with node --check')
        self.spec['findings'] = self.findings
        if self.data is None:
            cards = self.cards if self.cards is not None else [
                card(f, [comment_for(f)] if self.spec.get('gitlab') else None) for f in self.findings]
            raw = json.dumps(cards, ensure_ascii=False)
        else:
            raw = self.data
        spec = self.spec
        if self.cold_read and isinstance(spec.get('notes'), dict) and 'coldRead' not in spec['notes']:
            # a clean cold read of the comments this run writes, kept out of self.spec so a second run counts again
            try:
                parsed = json.loads(raw)
                n = sum(len(c.get('gitlab') or []) for c in parsed if isinstance(c, dict))
                k = len(parsed)
            except (ValueError, TypeError, AttributeError):
                n, k = 0, 0
            spec = dict(spec, notes=dict(spec['notes'], coldRead=cold_read(n, cards=k)))
        frags = dict(self.frags)
        if (spec.get('meta') or {}).get('subjectType') == 'files' and not self.files_topics:
            # code files have no diff and so no topics: the fixture drops its default ones
            spec = dict((k, v) for k, v in spec.items() if k != 'topics')
            spec['findings'] = [dict((k, v) for k, v in f.items() if k != 'topic') for f in spec.get('findings', [])]
            if frags.get('subject') and 'id="topics"' in frags['subject']:
                frags['subject'] = re.sub(r'<div id="topics" class="subsec">.*?</div>\n(?=<div id="flow")', '',
                                          frags['subject'], count=1, flags=re.S)
        (self.dir / 'findings.json').write_text(json.dumps(spec, ensure_ascii=False))
        cr = spec['notes'].get('coldRead') if isinstance(spec.get('notes'), dict) else None
        for k, v in frags.items():
            if v is None and k == 'verdict':
                v = verdict()
            if v is None and k == 'summary':
                v = summary(ids=(self.spec.get('verdict') or {}).get('openBlockers') or ())
            if k == 'method' and self.method_cold_read and isinstance(cr, dict):
                v += cold_read_paragraph(cr)
            withdrawn = (spec.get('notes') or {}).get('withdrawn') if isinstance(spec.get('notes'), dict) else None
            if k == 'method' and self.method_withdrawn and withdrawn:
                ids = ' '.join(str(w).split(':', 1)[0] for w in withdrawn)
                v += twin('<p>Withdrawn: %s.</p>' % ids, '<p>Zurückgezogen: %s.</p>' % ids)
            after = (spec.get('notes') or {}).get('coldReadAfterPublish') if isinstance(spec.get('notes'), dict) else None
            if k == 'method' and self.method_after_publish and isinstance(after, list):
                v += ''.join(cold_read_after_paragraph(e) for e in after if isinstance(e, dict))
            (self.dir / (k + '.html')).write_text(v)
        (self.dir / 'data.json').write_text(raw)
        if self.manual is None and self.spec.get('manual'):
            self.manual = manual_json(self.spec['manual'])
        if self.manual:
            (self.dir / 'manual.json').write_text(json.dumps(self.manual, ensure_ascii=False))
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.dir)], capture_output=True, text=True)
        self.out = out.stdout + out.stderr
        self.page = (self.dir / 'review.html').read_text() if (self.dir / 'review.html').exists() else ''
        return out.returncode


class AssembleTest(unittest.TestCase):
    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def ok(self):
        rc = self.p.run()
        self.assertEqual(rc, 0, self.p.out)

    def fails(self, text):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        self.assertIn(text, self.p.out)

    def test_valid_report_passes(self):
        self.ok()

    # placeholders in writer content stay as written
    def test_quoted_interpolation_is_not_replaced(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['reason']['text'] = ['The template binds `{{title}}` and `{{customerName}}`.',
                                                     'Die Vorlage bindet `{{title}}` und `{{customerName}}`.']
        self.ok()
        self.assertIn('{{title}}', self.p.page)
        self.assertIn('{{customerName}}', self.p.page)

    def test_interpolation_in_fragment_survives(self):
        self.p.frags['questions'] = twin('<p>Binds {{date}}.</p>', '<p>Bindet {{date}}.</p>')
        self.ok()
        self.assertIn('Binds {{date}}.', self.p.page)

    # split publish: the page plus data files; a republish sends only what changed
    PUBLISH_FILES = ['findings.js', 'index.html', 'manual.js', 'report.css', 'report.js'] + sorted(
        'slots/%s.js' % s for s in ['verdict', 'summary', 'background', 'subject', 'questions', 'good', 'checks', 'method', 'glossary'])

    def publish_files(self):
        pub = self.p.dir / 'publish'
        return sorted(str(f.relative_to(pub)) for f in pub.rglob('*') if f.is_file() and f.name != 'manifest.json')

    def test_publish_folder_has_expected_files(self):
        self.ok()
        self.assertEqual(self.publish_files(), sorted(self.PUBLISH_FILES))

    def test_publish_folder_restores_the_single_file(self):
        self.ok()
        self.assertEqual(restore_split(self.p.dir / 'publish'), self.p.page)

    def test_first_publish_lists_every_file(self):
        self.ok()
        line = next(l for l in self.p.out.splitlines() if l.startswith('changed since last publish: '))
        self.assertEqual(line.split(': ', 1)[1].split(', '), sorted(self.PUBLISH_FILES))

    def test_changed_files_after_mark_published(self):
        self.ok()
        mark = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--mark-published', str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(mark.returncode, 0, mark.stdout)
        self.p.frags['good'] = twin('<ul><li>Better.</li></ul>', '<ul><li>Besser.</li></ul>')
        self.ok()
        self.assertIn('changed since last publish: index.html, slots/good.js', self.p.out)

    def test_mark_published_with_files_records_only_those(self):
        self.ok()
        mark = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--mark-published', str(self.p.dir),
                               'index.html', 'report.css'], capture_output=True, text=True)
        self.assertEqual(mark.returncode, 0, mark.stdout)
        self.assertEqual(sorted(json.loads((self.p.dir / 'publish' / 'manifest.json').read_text())), ['index.html', 'report.css'])
        self.ok()
        line = next(l for l in self.p.out.splitlines() if l.startswith('changed since last publish: '))
        self.assertEqual(line.split(': ', 1)[1].split(', '), [f for f in sorted(self.PUBLISH_FILES) if f != 'report.css'])

    def test_mark_published_unknown_file_fails(self):
        self.ok()
        mark = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--mark-published', str(self.p.dir),
                               'findings-9.js'], capture_output=True, text=True)
        self.assertEqual(mark.returncode, 1, mark.stdout)
        self.assertIn('not in the publish folder: findings-9.js', mark.stdout + mark.stderr)

    def test_stale_publish_file_is_removed(self):
        self.ok()
        (self.p.dir / 'publish' / 'findings-9.js').write_text('stale')
        self.ok()
        self.assertEqual(self.publish_files(), sorted(self.PUBLISH_FILES))

    def test_slot_over_a_part_is_cut_and_restores(self):
        big = '<ul>\n%s\n</ul>' % '\n'.join('<li>Item %d %s.</li>' % (i, 'word ' * 40) for i in range(1000))
        self.p.frags['questions'] = twin(big, '<ul><li>Gut.</li></ul>')
        self.ok()
        files = self.publish_files()
        self.assertIn('slots/questions-1.js', files)
        self.assertIn('slots/questions-2.js', files)
        self.assertNotIn('slots/questions.js', files)
        self.assertEqual(restore_split(self.p.dir / 'publish'), self.p.page)
        pub = self.p.dir / 'publish'
        for f in files:
            self.assertLessEqual(len((pub / f).read_bytes()), assemble.CHUNK_BYTES + 1000, f)
        # the parts run in order and insert the whole slot once, at the last part
        probe = ("var inserted = []; global.window = global; global.document = {currentScript: {insertAdjacentHTML: "
                 "function (w, h) { inserted.push(h); }}};\n")
        js = probe + ''.join((pub / f).read_text() for f in ['slots/questions-1.js', 'slots/questions-2.js']) + \
            '\nprocess.stdout.write(JSON.stringify(inserted));'
        run = subprocess.run([NODE, '-e', js], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(json.loads(run.stdout)), 1)
        self.assertIn('Item 999', json.loads(run.stdout)[0])

    # 3.4 and the closing review comment
    def test_good_is_a_short_list(self):
        four = ''.join('<li>Point %d.</li>' % i for i in range(4))
        long = '<li>%s</li>' % ' '.join(['word'] * 21)
        for en, want in [('<ul>%s</ul>' % four, 'good.html: the en list has 4 points, 1 to 3'),
                         ('<ul>%s</ul>' % long, 'good.html: a en point has 21 words, at most 20'),
                         ('<p>Good.</p>', 'good.html: "What works well" is a list only'),
                         ('<ul></ul>', 'good.html: the en list has 0 points')]:
            with self.subTest(want=want):
                self.tearDown()
                self.setUp()
                self.p.frags['good'] = twin(en, '<ul><li>Gut.</li></ul>')
                self.fails(want)

    def test_review_comment_closes_3_5(self):
        self.p.findings = [finding(), finding('F2', severity='non-blocking', kind='nit')]
        self.p.frags['good'] = twin('<ul><li>The retry is <code>bounded</code>.</li><li>Tests cover it.</li></ul>',
                                    '<ul><li>Der Retry ist begrenzt.</li><li>Tests decken es ab.</li></ul>')
        self.ok()
        en = ('**Not approved.**\n\n- Unmarked: blocks the approval.\n'
              '- **Nit:** a detail of naming or wording; does not block the approval.'
              '\n\nWhat works well:\n- The retry is `bounded`.\n- Tests cover it.')
        de = ('**Nicht approved.**\n\n- Ohne Markierung: blockiert das Approval.\n'
              '- **Nit:** ein Detail in Benennung oder Formulierung; blockiert das Approval nicht.'
              '\n\nWas gut funktioniert:\n- Der Retry ist begrenzt.\n- Tests decken es ab.')
        self.assertIn('data-copy="%s"' % html.escape(en), self.p.page)
        self.assertIn('data-copy="%s"' % html.escape(de), self.p.page)
        self.assertLess(self.p.page.index('id="gitlab-empty"'), self.p.page.index('class="glc-review"'))

    def test_review_summary_shows_under_the_verdict_too(self):
        """The same summary stands under the verdict, where it is seen first, and at the end of 3.5."""
        self.p.findings = [finding()]
        self.p.frags['good'] = twin('<ul><li>It works.</li></ul>', '<ul><li>Es geht.</li></ul>')
        self.ok()
        top = self.p.page.index('class="review-top glc-review"')
        self.assertLess(self.p.page.index('class="verdict'), top)
        self.assertLess(top, self.p.page.index('id="gitlab-empty"'))
        en = html.escape('**Not approved.**\n\n- Unmarked: blocks the approval.')
        self.assertEqual(self.p.page.count('data-copy="%s' % en), 2)

    def test_review_comment_follows_the_severities(self):
        """The summary names no count: the status from the Blockers, then each mark the comments use with its
        meaning, blocking first, in the preset's order and each once."""
        nb = lambda fid, kind: finding(fid, severity='non-blocking', kind=kind, aspect='style')
        unmarked = ('- Unmarked: blocks the approval.', '- Ohne Markierung: blockiert das Approval.')
        optional = ('- **Optional:** a problem, question or suggestion; does not block the approval.',
                    '- **Optional:** ein Problem, eine Frage oder ein Vorschlag; blockiert das Approval nicht.')
        nit = ('- **Nit:** a detail of naming or wording; does not block the approval.',
               '- **Nit:** ein Detail in Benennung oder Formulierung; blockiert das Approval nicht.')
        fyi = ('- **FYI:** information; nothing to change.', '- **FYI:** zur Information; nichts zu ändern.')
        cases = [
            ([finding(), finding('F2')], None,
             '**Not approved.**\n\n' + unmarked[0], '**Nicht approved.**\n\n' + unmarked[1]),
            ([finding(), nb('F2', 'problem'), nb('F3', 'improvement'), nb('F4', 'nit'), nb('F5', 'note')], None,
             '**Not approved.**\n\n' + '\n'.join(x[0] for x in (unmarked, optional, nit, fyi)),
             '**Nicht approved.**\n\n' + '\n'.join(x[1] for x in (unmarked, optional, nit, fyi))),
            ([nb('F1', 'nit'), nb('F2', 'note')], 'approved',
             '**Approved with comments.**\n\n' + nit[0] + '\n' + fyi[0],
             '**Approved mit Kommentaren.**\n\n' + nit[1] + '\n' + fyi[1]),
            ([], 'approved', '**Approved.**', '**Approved.**'),
        ]
        for findings, word, en, de in cases:
            with self.subTest(en=en):
                self.tearDown()
                self.setUp()
                self.p.findings = findings
                blockers = [f['id'] for f in findings if f['severity'] == 'blocking']
                self.p.spec['verdict'].update(openBlockers=blockers, **({'word': word} if word else {}))
                self.p.frags['good'] = twin('<ul><li>It works.</li></ul>', '<ul><li>Es geht.</li></ul>')
                self.ok()
                self.assertIn('data-copy="%s' % html.escape(en), self.p.page)
                self.assertIn('data-copy="%s' % html.escape(de), self.p.page)
                self.assertNotIn('finding', re.search(r'class="glc-review".*?</div></div>', self.p.page, re.S).group(0)
                                 .split('What works well')[0].lower().replace('class="glc-', ''))

    def test_review_comment_names_the_conventional_marks(self):
        self.p.spec['meta']['commentConvention'] = 'conventional-comments'
        self.p.findings = [finding(), finding('F2', severity='non-blocking', kind='nit', aspect='style')]
        self.p.frags['good'] = twin('<ul><li>It works.</li></ul>', '<ul><li>Es geht.</li></ul>')
        self.ok()
        self.assertIn(html.escape('- **issue (blocking):** a problem; blocks the approval.\n'
                                  '- **nitpick (non-blocking):** a detail of naming or wording; does not block the '
                                  'approval.'), self.p.page)

    # the Slack message that asked for the review: a header row beside the ticket
    def test_slack_row_links_the_request(self):
        url = 'https://team.slack.com/archives/C0123ABCD/p1733650000123456?thread_ts=1733650000.123456'
        self.p.spec['slackUrl'] = url
        self.ok()
        self.assertIn('<div><dt>Slack</dt><dd><a href="%s" target="_blank" rel="noopener noreferrer">'
                      '<span data-lang="en">Review request</span><span data-lang="de">Review-Anfrage</span></a></dd></div>'
                      % html.escape(url, quote=True), self.p.page)
        self.assertNotIn('slack row', self.p.page)

    def test_no_slack_row_without_slack_url(self):
        self.ok()
        self.assertNotIn('<dt>Slack</dt>', self.p.page)
        self.assertNotIn('slack row', self.p.page)

    def test_slack_url_must_be_a_message_link(self):
        for url in ['http://team.slack.com/archives/C0123ABCD/p1733650000123456', 'https://team.slack.com/',
                    'https://evil.example/archives/C0123ABCD/p1733650000123456',
                    'https://team.slack.com/archives/C0123ABCD/p1733650000123456"x']:
            with self.subTest(url=url):
                self.tearDown()
                self.setUp()
                self.p.spec['slackUrl'] = url
                self.fails('slackUrl must be the link of a Slack message')

    def test_no_review_comment_without_gitlab(self):
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.spec['verdict'] = {'word': 'not yet', 'openBlockers': ['F1']}
        self.p.frags['verdict'] = verdict()
        self.ok()
        self.assertNotIn('class="glc-review"', self.p.page)

    # title: name, subject, ticket
    def test_title_has_name_and_ticket(self):
        self.p.spec['meta'].update(name='Login rework', ticket='PROJ-1')
        self.ok()
        self.assertIn('<title>Login rework · MR 1 · PROJ-1</title>', self.p.page)
        self.assertIn('<div class="brand">Login rework · MR 1 · PROJ-1</div>', self.p.page)
        self.assertIn('<h1><span data-lang="en">Login rework</span><span data-lang="de">Login rework</span></h1>', self.p.page)
        key = '<a href="https://example.atlassian.net/browse/PROJ-1" target="_blank" rel="noopener noreferrer">PROJ-1</a>'
        self.assertIn('<div><dt>Ticket</dt><dd>%s</dd></div>' % key, self.p.page)
        self.assertNotIn('class="subtitle"', self.p.page)

    def test_title_with_ticket_without_name(self):
        self.p.spec['meta']['ticket'] = 'PROJ-1'
        self.ok()
        self.assertIn('<title>Review MR 1 · PROJ-1</title>', self.p.page)
        self.assertIn('<h1><span data-lang="en">Review of MR 1</span><span data-lang="de">Review von MR 1</span></h1>', self.p.page)

    def test_no_ticket_no_ticket_row(self):
        self.ok()
        self.assertNotIn('<dt>Ticket</dt>', self.p.page)

    # header rows: each fact once, labels per subject type
    def test_header_labels_follow_the_subject_type(self):
        for st, eyebrow, label, state in [
                ('mr', 'Merge request review', 'Merge request', 'Reviewed up to'),
                ('branch', 'Branch review', 'Branch', 'Reviewed up to'),
                ('patch', 'Patch review', 'Patch', 'Applied to'),
                ('files', 'Code review', 'Files', 'Version')]:
            with self.subTest(st=st):
                self.p.spec['meta']['subjectType'] = st
                self.p.spec['verdict']['word'] = assemble.SUBJECT_TYPES[st][0] if st != 'mr' else 'not approved'
                if st in ('patch', 'files'):
                    self.p.spec['verdict']['word'] = 'not applicable' if st == 'patch' else 'not yet'
                    self.p.spec.pop('gitlab', None)
                    for f in self.p.findings:
                        f.pop('gitlab', None)
                self.p.run()
                self.assertIn('<p class="eyebrow" id="overview"><span data-lang="en">%s</span>' % eyebrow, self.p.page)
                self.assertIn('<dt><span data-lang="en">%s</span>' % label, self.p.page)
                self.assertIn('<dt><span data-lang="en">%s</span>' % state, self.p.page)
        for old in ['>Author<', '>Autor<', '>State<', '>Subject<', '>Gegenstand<']:
            self.assertNotIn(old, self.p.page)

    def test_reviewed_up_to_shows_short_head_linked_to_its_commit(self):
        sha = 'abc1234def0123456789abc1234def0123456789'
        self.p.spec['meta'].update(subjectType='mr', state=sha)
        self.p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.ok()
        self.assertIn('<dd><a href="https://git.example/g/p/-/commit/%s" target="_blank" rel="noopener noreferrer">abc1234def</a>'
                      ' (<span data-lang="en">branch head</span><span data-lang="de">Branch-Head</span>)' % sha, self.p.page)

    def test_repeated_header_facts_are_notes(self):
        self.p.spec['meta'].update(subjectType='mr', ticket='PROJ-1', state='abc1234def',
                                   subjectLine='ab/PROJ-1-x → master, MR !1, PROJ-1, HEAD abc1234def', reference='MR !1, ADR')
        self.p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.ok()
        for text in ['meta.subjectLine names the ticket', 'meta.subjectLine names the head sha',
                     'meta.reference names the MR or the ticket']:
            self.assertIn(text, self.p.out)

    def test_clean_header_has_no_repeat_notes(self):
        self.p.spec['meta'].update(subjectType='mr', ticket='PROJ-1', state='abc1234def',
                                   subjectLine='!1 · ab/PROJ-1-x → master', reference='ADR, CLAUDE.md')
        self.p.spec['meta']['lines'] = 0
        self.p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.ok()
        self.assertNotIn('names the', self.p.out)
        self.assertIn('<dd><a href="https://git.example/g/p/-/merge_requests/1" target="_blank" rel="noopener noreferrer">!1</a>'
                      ' · ab/PROJ-1-x → master</dd>', self.p.page)

    def test_title_without_ticket_and_name_unchanged(self):
        self.ok()
        self.assertIn('<title>Review MR 1</title>', self.p.page)
        self.assertIn('<span data-lang="en">Review of MR 1</span>', self.p.page)

    def test_name_missing_is_note(self):
        self.ok()
        self.assertIn('note: meta.name missing: the title shows no name', self.p.out)

    def test_ticket_format_checked(self):
        self.p.spec['meta']['ticket'] = 'proj-1'
        self.fails("meta.ticket 'proj-1' is no ticket key")

    def test_name_too_long(self):
        self.p.spec['meta']['name'] = 'x' * 41
        self.fails('meta.name is 41 characters, at most 40')

    def test_no_intro_note_under_heading(self):
        self.ok()
        head = self.p.page[self.p.page.index('<h1>'):self.p.page.index('<dl class="meta">')]
        self.assertNotIn('class="note"', head)

    def test_run_copy_name(self):
        self.p.spec['meta'].update(name='Login-Überarbeitung', ticket='PROJ-1', run='abcd1234', state='abc1234def5678')
        self.ok()
        self.assertIn('run copy name: review-mr-1-proj-1-login-ueberarbeitung-2026-10-19-abc1234def-abcd1234', self.p.out)

    def test_run_name_option_prints_only_the_name(self):
        self.p.spec['meta'].update(name='Login rework', ticket='PROJ-1', run='abcd1234', state='abc1234def5678')
        self.p.spec['findings'] = self.p.findings
        (self.p.dir / 'findings.json').write_text(json.dumps(self.p.spec, ensure_ascii=False))
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--run-name', str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout), (0, 'review-mr-1-proj-1-login-rework-2026-10-19-abc1234def-abcd1234\n'))

    def test_run_name_option_needs_run(self):
        self.p.spec['findings'] = self.p.findings
        (self.p.dir / 'findings.json').write_text(json.dumps(self.p.spec, ensure_ascii=False))
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--run-name', str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertIn('meta.run is not set', out.stdout)

    def test_run_copy_name_for_files(self):
        self.p.spec['meta'].update(run='abcd1234', subjectType='files', worktree='')
        self.p.spec['gitlab'] = False
        del self.p.spec['manual']
        self.p.spec['verdict'] = {'word': 'not yet', 'openBlockers': ['F1']}
        self.p.frags['verdict'] = verdict()
        self.ok()
        self.assertIn('run copy name: review-mr-1-2026-10-19-files-abcd1234', self.p.out)

    # manual tests
    def test_manual_ids_must_match_pattern(self):
        self.p.spec['manual']['steps'] = [manual_step('S1')]
        self.fails("manual test step id 'S1' is not M<n>")

    def test_manual_ids_unique(self):
        self.p.spec['manual']['steps'] = [manual_step('M1'), manual_step('M1')]
        self.fails('manual test step id M1 occurs twice')

    def test_manual_json_ids_match_findings_json(self):
        self.p.spec['manual']['steps'] = [manual_step('M1'), manual_step('M2')]
        self.p.manual = manual_json({'setup': 'Start the stack.', 'steps': [manual_step('M1')]})
        self.fails("manual test ids differ: findings.json ['M1', 'M2'], manual.json ['M1']")

    def test_manual_json_missing(self):
        self.p.manual = False
        self.fails('missing manual.json')

    def test_manual_published_id_dropped_needs_withdrawn(self):
        self.p.spec['meta']['published'] = True
        self.p.spec['notes']['manualPublished'] = ['M1', 'M2']
        self.fails('M2 was published and is missing; list it in manual.withdrawn')

    def test_manual_published_id_withdrawn_passes(self):
        self.p.spec['meta']['published'] = True
        self.p.spec['notes']['manualPublished'] = ['M1', 'M2']
        self.p.spec['manual']['withdrawn'] = ['M2: the flow was removed']
        self.ok()

    def test_manual_withdrawn_id_not_reused(self):
        self.p.spec['manual']['withdrawn'] = ['M1: replaced']
        self.fails('M1 is withdrawn and cannot be reused')

    def test_manual_missing_for_runnable_subject(self):
        del self.p.spec['manual']
        self.p.spec['meta']['subjectType'] = 'mr'
        self.fails('manual missing: every branch, mr, pr or patch review lists its manual test steps')

    def test_manual_absent_for_files_ok(self):
        del self.p.spec['manual']
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'fit for use', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.ok()

    def test_manual_null_allowed_for_runnable_subject(self):
        self.p.spec['manual'] = None
        self.p.spec['meta']['subjectType'] = 'mr'
        self.ok()
        self.assertIn('var manual = null;', self.p.page)
        self.assertIn('No manual tests for this subject.', self.p.page)

    def test_manual_missing_in_report_published_before_manual_tests_is_note(self):
        del self.p.spec['manual']
        self.p.spec['meta']['published'] = True
        self.ok()
        self.assertIn('note: manual missing: published before manual tests existed', self.p.out)

    def test_withdrawn_finding_id_not_reused(self):
        self.p.spec['meta']['published'] = True
        self.p.spec['notes']['withdrawn'] = ['F1: fixed in abc1234']
        self.fails('F1 is withdrawn and cannot be reused')

    def test_run_name_stored_wins(self):
        self.p.spec['meta'].update(run='abcd1234', state='abc1234def5678', runName='review-mr-1-2026-10-01-0000000000-11112222')
        self.p.spec['findings'] = self.p.findings
        (self.p.dir / 'findings.json').write_text(json.dumps(self.p.spec, ensure_ascii=False))
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--run-name', str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.stdout, 'review-mr-1-2026-10-01-0000000000-11112222\n')

    def test_publish_file_line_over_read_part_fails(self):
        self.p.frags['questions'] = twin('<ul><li>%s</li></ul>' % ('<b class="x">"q"</b>' * 2200), '<ul><li>Gut.</li></ul>')
        self.fails('publish/slots/questions.js line')

    def test_manual_twins_required(self):
        self.p.manual = manual_json(self.p.spec['manual'])
        self.p.manual['steps'][0]['do'] = [self.p.manual['steps'][0]['do'][0], '']
        self.fails('manual.json M1: do is no [en, de] pair')

    def test_manual_untranslated(self):
        self.p.manual = manual_json(self.p.spec['manual'])
        self.p.manual['steps'][0]['expect'] = ['The dashboard opens for you.'] * 2
        self.fails('manual.json M1: expect is not translated')

    def test_manual_english_matches_findings_json(self):
        self.p.manual = manual_json(self.p.spec['manual'])
        self.p.manual['steps'][0]['do'][0] = 'Something else.'
        self.fails('manual.json M1: the English do differs from findings.json')

    def test_manual_data_reaches_page(self):
        self.ok()
        self.assertIn('var manual = ', self.p.page)
        self.assertIn('Open the admin login and sign in.', self.p.page)

    def test_manual_is_first_subsection_of_assessment(self):
        self.ok()
        root = assemble.parse_html(self.p.page)
        sec = next(n for n in assemble.walk(root) if n['tag'] == 'section' and n['attrs'].get('id') == 'assessment')
        subs = [n['attrs']['id'] for n in assemble.walk(sec) if assemble.is_listed_subsec(n)]
        self.assertEqual(subs, ['manual', 'findings', 'questions', 'good', 'gitlab'])

    def test_toc_lists_manual_first(self):
        self.ok()
        toc = re.search(r'<a href="#assessment">.*?</ol>', self.p.page, re.S).group(0)
        self.assertEqual(re.findall(r'href="#(\w+)"', toc)[1:3], ['manual', 'findings'])

    def test_manual_empty_line_for_files(self):
        del self.p.spec['manual']
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'fit for use', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.ok()
        self.assertIn('var manual = null;', self.p.page)
        self.assertIn('No manual tests for this subject.', self.p.page)
        self.assertIn('Keine manuellen Tests für diesen Gegenstand.', self.p.page)

    # data.json
    def test_data_json_error_never_echoes_source(self):
        self.p.data = '[{"id": "F1", "note": "Error handling", "pw": "Xk9fakevalue123" oops}]'
        self.fails('data.json is not valid JSON')
        self.assertNotIn('Xk9fakevalue123', self.p.out)
        self.assertNotIn('Error handling', self.p.out)

    def test_data_json_is_never_executed(self):
        self.p.data = 'var findings = [];'
        self.fails('data.json is not valid JSON')

    def test_report_carries_the_checked_array_with_script_tags_escaped(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = ['The text closes </script> early.', 'Der Text schließt </script> zu früh.']
        self.ok()
        self.assertNotIn('closes </script>', self.p.page)
        self.assertIn('closes \\u003c/script>', self.p.page)

    # no single-language mode in the review template
    def test_no_single_language_switch(self):
        self.ok()
        self.assertNotIn('ONLY', self.p.page)
        self.assertIn('data-set-lang="en"', self.p.page)
        self.assertIn('data-set-lang="de"', self.p.page)

    # card parts: context, example, reason, evidence, effort and comment, each a visible core and its details (more)
    # or null; every card holds every part
    def test_part_not_an_object_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example'] = ['Why.', 'Warum.']
        self.fails('F1: parts.example must be {"text": [en, de], "more": [en, de] or null}')

    def test_parts_missing_one_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        del self.p.cards[0]['parts']['evidence']
        self.fails('F1: parts must hold exactly context, example, reason, evidence, effort, comment')

    def test_unknown_part_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['what'] = {'text': ['What.', 'Was.'], 'more': None}
        self.fails('F1: parts must hold exactly context, example, reason, evidence, effort, comment')

    def test_every_kind_holds_every_part(self):
        # a nit and a note hold the same parts as a problem: the parts never change with the kind
        for kind in ['nit', 'note']:
            with self.subTest(kind=kind):
                self.p.findings = [finding(severity='non-blocking', kind=kind)]
                self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
                self.p.frags['verdict'] = verdict()
                self.p.cards = [card(self.p.findings[0], [comment_for(self.p.findings[0])])]
                self.ok()
                del self.p.cards[0]['parts']['context']
                self.fails('F1: parts must hold exactly context, example, reason, evidence, effort, comment')

    def test_comment_text_only_without_gitlab(self):
        # with GitLab comments the comments are the core of the comment part; without them its text is
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['comment']['text'] = ['Increment `x`.', '`x` erhöhen.']
        self.fails('F1: parts.comment.text must be null when the finding has GitLab comments')
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.spec['topics'] = []
        self.p.findings[0]['topic'] = 'cross'
        self.p.cards = [card(self.p.findings[0])]
        self.p.cards[0]['parts']['comment']['text'] = None
        self.fails('F1: parts.comment.text must be an [en, de] pair when the finding has no GitLab comments')

    def test_more_not_a_pair_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['effort']['more'] = ['Only English.']
        self.fails('F1: parts.effort.more is neither a complete [en, de] pair nor null')

    def test_card_without_parts_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        del self.p.cards[0]['parts']
        self.fails('F1: data.json card has no parts')
        self.assertIn('FAILED, 1 problem(s)', self.p.out)

    def test_card_with_the_earlier_fields_fails_once(self):
        # a run started before the parts existed: one clear failure, no second format
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['fields'] = self.p.cards[0].pop('parts')
        self.fails('F1: data.json card has the earlier fields; run the findings writer again')
        self.assertIn('FAILED, 1 problem(s)', self.p.out)

    def test_record_field_in_data_fails(self):
        # the consolidated record stays in findings.json; the card shows the writer's parts
        for k in ['cause', 'reason', 'proof', 'effort']:
            with self.subTest(k=k):
                self.p.cards = [card(self.p.findings[0], [comment()])]
                self.p.cards[0][k] = ['What causes it.', 'Was es verursacht.']
                self.fails('F1: data.json carries the record field %s; it stays in findings.json' % k)

    def test_file_line_in_card_text_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = ['The loop in `src/a.ts:11` never ends.', 'Die Schleife in `src/a.ts:11` endet nie.']
        self.fails('F1: the English parts.example.text names src/a.ts:11; file:line belongs in its more')
        self.p.cards[0]['parts']['example'] = {'text': ['The loop never ends.', 'Die Schleife endet nie.'],
                                               'more': ['It loops at `src/a.ts:11`, `src/a.ts:12`, `src/b.ts:3` and `src/c.ts:4`.',
                                                        'Sie kreist bei `src/a.ts:11`, `src/a.ts:12`, `src/b.ts:3` und `src/c.ts:4`.']}
        self.ok()  # a card's details may cite more than three places: the evidence path needs them

    def test_card_text_starting_with_its_label_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['reason']['text'] = ['Reason: it breaks the intent.', 'Es bricht die Absicht.']
        self.fails("F1: the English parts.reason.text starts with its label 'Reason'")
        self.p.cards[0]['parts']['reason']['text'] = ['It breaks the intent.', '**Grund:** Es bricht die Absicht.']
        self.fails("F1: the German parts.reason.text starts with its label 'Grund'")

    def test_evidence_and_effort_text_never_repeat_their_word(self):
        # the page puts the proof word and the effort level before the text
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['evidence']['text'] = ['Traced in the code: the counter never resets.', 'Der Zähler setzt nie zurück.']
        self.fails("F1: the English parts.evidence.text starts with 'Traced in the code', the word the page puts before it")
        self.p.cards[0]['parts']['evidence']['text'] = ['The counter never resets.', 'Der Zähler setzt nie zurück.']
        self.p.cards[0]['parts']['effort']['text'] = ['One place.', 'Klein: eine Stelle.']
        self.fails("F1: the German parts.effort.text starts with 'Klein', the word the page puts before it")
        # another level's or proof's word is ordinary prose: only the card's own word repeats
        self.p.cards[0]['parts']['effort']['text'] = ['None of the callers changes.', 'Keiner der Aufrufer ändert sich.']
        self.p.cards[0]['parts']['evidence']['text'] = ['Searched nothing: the test reads the counter.', 'Gesucht wurde nichts: der Test liest den Zähler.']
        self.ok()

    def test_card_core_has_no_word_limit(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = [' '.join(['word'] * 150) + '.', ' '.join(['Wort'] * 150) + '.']
        self.p.cards[0]['parts']['effort']['more'] = [' '.join(['word'] * 300) + '.', ' '.join(['Wort'] * 300) + '.']
        self.ok()

    def test_card_core_has_at_most_two_sentences(self):
        # the count caps the core; whether a second sentence adds a point, the cold read judges
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = ['One, e.g. `a. b.` here. Two.', 'Eins, z. B. hier. Zwei.']
        self.ok()
        self.p.cards[0]['parts']['example']['text'] = ['One. Two. Three.', 'Eins. Zwei.']
        self.fails('F1: the English parts.example.text has 3 sentences, at most 2')

    def test_context_core_has_at_most_three_sentences(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['context']['text'] = ['One. Two. Three.', 'Eins. Zwei. Drei.']
        self.ok()
        self.p.cards[0]['parts']['context']['text'] = ['One. Two. Three. Four.', 'Eins. Zwei. Drei.']
        self.fails('F1: the English parts.context.text has 4 sentences, at most 3')

    def test_visible_paragraph_has_at_most_two_sentences(self):
        self.p.frags['subject'] = (subsec('goal', body=para('One. Two. Three.', 'Eins. Zwei. Drei.') + disclosure()) +
                                   subsec('approach') + topics_sub() + subsec('flow'))
        self.fails('subject.html: a visible paragraph in #goal has 3 sentences, at most 2')

    def test_card_core_is_one_paragraph_without_a_list(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = ['One.\n\nTwo.', 'Eins. Zwei.']
        self.fails('F1: the English parts.example.text has more than one paragraph')
        self.p.cards[0]['parts']['example']['text'] = ['Two cases:\n- one\n- two', 'Zwei Fälle.']
        self.fails('F1: the English parts.example.text holds a list')
        self.p.cards[0]['parts']['example'] = {'text': ['Two cases.', 'Zwei Fälle.'],
                                               'more': ['Two cases:\n\n- one\n- two', 'Zwei Fälle:\n\n- eins\n- zwei']}
        self.ok()

    def test_blocker_needs_evidence_and_verify_details(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['comment']['more'] = None
        self.fails('F1: a Blocker needs the evidence path in parts.comment.more, with at least one file:line (English)')
        self.p.cards[0]['parts']['comment']['more'] = ['The path runs through `src/a.ts:11`.', 'Der Weg führt durch den Zähler.']
        self.fails('F1: a Blocker needs the evidence path in parts.comment.more, with at least one file:line (German)')
        self.p.cards[0]['parts']['comment']['more'] = ['The path runs through `src/a.ts:11`.', 'Der Weg führt durch `src/a.ts:11`.']
        self.p.cards[0]['parts']['evidence']['more'] = None
        self.fails('F1: a Blocker needs parts.evidence.more')

    def test_non_blocker_needs_no_details(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [comment_for(self.p.findings[0])])]
        for k in CARD_PARTS:
            self.p.cards[0]['parts'][k]['more'] = None
        self.ok()

    def test_principle_stands_in_the_reason_text(self):
        self.p.spec['meta']['date'] = '2026-11-05'
        self.p.findings = [finding(aspect='complexity', principle='DRY, KISS')]
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.ok()
        self.p.cards[0]['parts']['reason']['text'] = ['The mapping is written twice (DRY).', 'Die Zuordnung steht doppelt (DRY).']
        self.fails('F1: the English parts.reason.text does not name the principle KISS')

    def test_removes_named_on_both_cards(self):
        self.p.findings = [finding('F1', removes=['F2']), finding('F2')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F2']
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(f, [comment()]) for f in self.p.findings]
        self.fails('F1: the English parts.context.text does not name F2, which its fix also removes')
        self.p.cards[0]['parts']['context']['text'] = ['The timer drives the count; its removal also settles F2.',
                                                       'Der Timer treibt den Zähler; ihn zu entfernen erledigt auch F2.']
        self.fails('F2: the English parts.context.text does not name F1, whose fix also removes it')
        self.p.cards[1]['parts']['context']['text'] = ['The offset is computed per event; F1 removes the timer.',
                                                       'Der Versatz wird je Ereignis berechnet; F1 entfernt den Timer.']
        self.ok()
        self.p.findings[0]['removes'] = ['F9']
        self.fails('F1: removes names F9, which is no other finding')

    # reason, proof and effort: facts the checks state, copied into findings.json
    def test_reason_must_be_known(self):
        self.p.findings[0]['reason'] = 'a'
        self.fails("F1: reason is 'a' in findings.json (must be broken-intent, gap, vulnerability, code-health, missing-test)")
        del self.p.findings[0]['reason']
        self.fails('F1: reason is None in findings.json')

    def test_proof_must_be_known_and_absent_when_unchecked(self):
        self.p.findings[0]['proof'] = 'guessed'
        self.fails("F1: proof is 'guessed' in findings.json (must be reproduced, traced, quoted, searched)")
        del self.p.findings[0]['proof']
        self.fails('F1: proof is None in findings.json')
        self.p.findings = [finding(check='unchecked', proof='traced')]
        self.p.cards = [card(self.p.findings[0], [comment_for(self.p.findings[0])])]
        self.fails('F1: an unchecked finding has no proof in findings.json')

    def test_effort_shape_and_level(self):
        self.p.findings[0]['effort'] = 'small'
        self.fails('F1: effort in findings.json must be {"level": ..., "text": ...}')
        self.p.findings[0]['effort'] = {'level': 'tiny', 'text': 'One place.'}
        self.fails("F1: effort.level is 'tiny' in findings.json (must be small, medium, large, unclear, none)")
        self.p.findings[0]['effort'] = {'level': 'none', 'text': 'Nothing.'}
        self.fails('F1: effort.level none is for a note only: every other kind changes something')
        self.p.findings[0]['effort'] = {'level': 'small', 'text': ''}
        self.fails('F1: effort in findings.json must be {"level": ..., "text": ...}')

    def test_note_effort_is_none(self):
        self.p.findings = [finding(severity='non-blocking', kind='note', effort={'level': 'small', 'text': 'One place.'})]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [comment_for(self.p.findings[0])])]
        self.fails('F1: a note has effort.level none: nothing to change')

    def test_page_shows_proof_word_and_effort_level(self):
        self.p.findings[0]['proof'] = 'reproduced'
        self.p.findings[0]['effort'] = {'level': 'medium', 'text': 'Two modules.'}
        self.ok()
        self.assertIn('"proof": "reproduced"', self.p.page)
        self.assertIn('"effortLevel": "medium"', self.p.page)
        self.assertNotIn('"proof"', (self.p.dir / 'data.json').read_text())

    def test_no_trigger_left(self):
        for doc in ['SKILL.md', 'reviewer-prompt.md', 'report-sections.md', 'tooling.md', 'review-report-template.html', 'assemble.py']:
            with self.subTest(doc=doc):
                text = (HERE / doc).read_text()
                self.assertNotIn('Becomes a Blocker', text)
                self.assertNotIn('Wird zum Blocker', text)

    def test_done_box_has_no_visible_text(self):
        self.ok()
        self.assertIn("var DONE_LABEL = ['Done', 'Erledigt'];", self.p.page)
        self.assertNotIn('Done / Erledigt', self.p.page)
        self.assertNotIn("pair(['Done', 'Erledigt'])", self.p.page)

    def test_field_labels_and_expand_all(self):
        self.ok()
        for word in ['Simple', 'Technical', 'Detailed', 'Einfach', 'Technisch', 'Detailliert']:
            self.assertNotIn('>%s</span>' % word, self.p.page)
        self.assertNotIn('data-set-level', self.p.page)
        self.assertNotIn('data-level', self.p.page)
        self.assertIn('id="toggle-all"', self.p.page)
        self.assertIn('<span data-lang="en">Expand all details</span><span data-lang="de">Alle Details aufklappen</span>', self.p.page)
        self.assertIn('["context", ["Context", "Kontext"]]', self.p.page)

    # verdict: the line from verdict.word, one text, every open Blocker named
    def test_verdict_banner_comes_from_the_word(self):
        self.ok()
        self.assertIn('<p class="verdict-label"><span data-lang="en">Verdict</span><span data-lang="de">Urteil</span></p>', self.p.page)
        self.assertIn('<div class="verdict fail">', self.p.page)
        self.assertIn('<p class="verdict-word"><span class="verdict-icon" aria-hidden="true">✕</span><strong>'
                      '<span data-lang="en">Not approved</span><span data-lang="de">Nicht approved</span></strong></p>', self.p.page)

    def test_verdict_banner_texts(self):
        for word, icon, en, de in [('approved', '✓', 'Approved', 'Approved'),
                                   ('not yet', '✕', 'Not yet fit for use', 'Noch nicht einsatzbereit'),
                                   ('fit for use', '✓', 'Fit for use', 'Einsatzbereit')]:
            with self.subTest(word=word):
                self.assertEqual(assemble.verdict_line(word), '<span class="verdict-icon" aria-hidden="true">%s</span><strong>'
                                 '<span data-lang="en">%s</span><span data-lang="de">%s</span></strong>' % (icon, en, de))

    def test_short_verdict_passes(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The MR lets customers book again. It does not work yet: the booking is lost on iOS.',
                                       'Der MR lässt Kunden erneut buchen. Er funktioniert noch nicht: Die Buchung geht auf iOS verloren.')
        self.ok()
        self.assertIn('<p data-lang="en">The MR lets customers book again.', self.p.page)

    def test_positive_verdict_needs_its_abstract_too(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = ''
        self.fails('verdict.html is empty')

    def test_negative_verdict_needs_its_summary(self):
        self.p.frags['verdict'] = ''
        self.fails('verdict.html is empty')

    def test_summary_restating_the_banner_fails(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        for en, de, text in [('No Blocker is open; the cache breaks (F1).', 'Der Cache bricht (F1).', "restates 'No Blocker'"),
                             ('The cache breaks (F1), so not approved.', 'Der Cache bricht (F1).', "restates 'not approved'"),
                             ('The cache breaks (F1).', 'Kein offener Blocker; der Cache bricht (F1).', "restates 'Kein offener Blocker'")]:
            with self.subTest(text=text):
                self.p.frags['verdict'] = para(en, de)
                self.fails(text)

    def test_lines_changed_stand_in_the_subject_row(self):
        self.p.spec['meta']['lines'] = 1428
        self.ok()
        self.assertIn('b → master, MR !1 · <span data-lang="en" title="without lockfiles and generated code">1,428 lines changed</span>'
                      '<span data-lang="de" title="ohne Lockfiles und generierten Code">1.428 geänderte Zeilen</span></dd>', self.p.page)
        self.assertNotIn('<b>1428</b>', self.p.page)

    def test_stats_row_has_no_sources(self):
        self.ok()
        stats = self.p.page[self.p.page.index('<div class="stats">'):]
        stats = stats[:stats.index('</div>\n  </div>') if '</div>\n  </div>' in stats else 600]
        self.assertNotIn('>Sources<', stats)

    def test_abstract_with_an_id_fails(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The booking is lost on iOS (F1).', 'Die Buchung geht auf iOS verloren.')
        self.fails('verdict.html: the en abstract names F1; finding ids belong in the findings summary (3.2)')

    def test_abstract_with_code_fails(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The <code>LANG</code> cookie is lost.', 'Das Cookie geht verloren.')
        self.fails('verdict.html: the abstract names code')

    def test_summary_without_blocker_ids_passes(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The MR does not work yet.', 'Der MR funktioniert noch nicht.')
        self.p.frags['summary'] = twin('<ul><li>Blocker: the booking is lost.</li></ul>', '<ul><li>Blocker: die Buchung geht verloren.</li></ul>')
        self.ok()

    def test_summary_id_range_fails(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The MR does not work yet.', 'Der MR funktioniert noch nicht.')
        self.p.frags['summary'] = para('Blocker: the booking is lost (F1–F1).', 'Blocker: die Buchung geht verloren.')
        self.fails('summary.html: the en text has an id range')

    def test_summary_line_with_many_ids_fails(self):
        self.p.findings = [finding()] + [finding('F%d' % i, severity='non-blocking', kind='nit') for i in range(2, 6)]
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = para('The MR does not work yet.', 'Der MR funktioniert noch nicht.')
        self.p.frags['summary'] = twin('<ul><li>Nit: wording (F2, F3, F4, F5).</li></ul>', '<ul><li>Nit: Wortlaut.</li></ul>')
        self.fails('summary.html: a severity line names 4 ids, at most 3')

    def test_summary_is_required(self):
        del self.p.frags['summary']
        self.fails('missing fragment summary.html')

    def test_long_summary_passes(self):
        # no word limit: what keeps the summary short is what it leaves to the cards
        self.p.frags['summary'] = para(' '.join(['word'] * 200) + ' F1.', 'Blocker: F1.')
        self.ok()

    def test_unchecked_findings_are_named_under_the_summary(self):
        self.p.findings = [finding(check='unchecked')]
        self.ok()
        self.assertIn('<p class="note"><span data-lang="en">Not fully checked: <a href="#F1">F1</a></span>'
                      '<span data-lang="de">Nicht vollständig geprüft: <a href="#F1">F1</a></span></p>', self.p.page)

    def test_checked_findings_add_no_unchecked_line(self):
        self.ok()
        self.assertNotIn('Not fully checked', self.p.page)

    def test_legend_is_a_closed_reference_with_aspects(self):
        self.ok()
        self.assertIn('<details class="legend"><summary><span data-lang="en">What severities, kinds and aspects mean</span>', self.p.page)
        self.assertIn('<dt><span data-lang="en">Architecture</span><span data-lang="de">Architektur</span></dt><dd><span data-lang="en">'
                      'how the parts are cut and depend on each other', self.p.page)
        self.assertNotIn('One consolidated list', self.p.page)

    def test_fragments_link_ids_and_jira_keys_outside_code(self):
        self.p.spec['meta']['ticket'] = 'PROJ-1'
        self.p.frags['summary'] = para('Waits for PROJ-736 (F1); see <code>F1</code> and <code>PROJ-9</code>, branch x/PROJ-2-y.',
                                       'Wartet auf PROJ-736 (F1).')
        self.ok()
        self.assertIn('<p data-lang="en">Waits for <a href="https://example.atlassian.net/browse/PROJ-736" target="_blank" '
                      'rel="noopener noreferrer">PROJ-736</a> (<a href="#F1">F1</a>); see <code>F1</code> and <code>PROJ-9</code>, '
                      'branch x/PROJ-2-y.</p>', self.p.page)

    def test_card_text_links_jira_keys(self):
        self.p.spec['meta']['ticket'] = 'PROJ-1'
        self.ok()
        self.assertIn('var JIRA = {"base": "https://example.atlassian.net/browse/", "project": "PROJ"};', self.p.page)
        self.assertIn("jira(esc(tickets(f).join(', ')))", self.p.page)

    def test_no_ticket_no_jira_config(self):
        self.ok()
        self.assertIn('var JIRA = null;', self.p.page)

    def test_long_verdict_passes(self):
        # no word limit: what keeps the abstract short is what it leaves to the findings
        long_en, long_de = ' '.join(['word'] * 150) + ' end.', ' '.join(['Wort'] * 150) + ' Ende.'
        self.p.frags['verdict'] = para(long_en, long_de)
        self.ok()

    def test_verdict_details_fail_from_its_date(self):
        self.p.spec['meta']['date'] = '2026-11-06'
        self.p.frags['verdict'] = verdict() + disclosure('Fix F1.', 'F1 beheben.', 'More.', 'Mehr.')
        self.fails('verdict.html: the verdict is an abstract without details')

    def test_reviewed_row_and_wide_sources(self):
        self.ok()
        self.assertIn('<div><dt><span data-lang="en">Reviewed</span><span data-lang="de">Geprüft am</span></dt>'
                      '<dd><span data-lang="en">2026-10-19 · depth standard</span><span data-lang="de">2026-10-19 · Tiefe standard</span></dd></div>',
                      self.p.page)
        self.assertNotIn('<div class="wide"><dt><span data-lang="en">Further sources</span>', self.p.page)
        method = self.p.page[self.p.page.index('<div id="method"'):]
        self.assertIn('<p class="further"><span data-lang="en">Further sources</span><span data-lang="de">Weitere Quellen</span>: master</p>', method)
        for old in ['consolidated 2026', 'konsolidiert am', 'Claude (orchestrator)']:
            self.assertNotIn(old, self.p.page)

    def test_empty_reference_drops_the_further_line(self):
        self.p.spec['meta']['reference'] = ''
        self.ok()
        self.assertNotIn('class="further"', self.p.page)

    def test_toc_starts_with_unnumbered_overview(self):
        self.ok()
        toc = self.p.page[self.p.page.index('<nav class="toc"'):self.p.page.index('</nav>')]
        self.assertIn('<li class="toc-top"><a href="#overview"><span data-lang="en">Overview</span><span data-lang="de">Überblick</span></a></li>', toc)
        self.assertIn('<p class="eyebrow" id="overview">', self.p.page)
        self.assertIn('.toc li.toc-top > a::before { content: none; }', self.p.page)

    def test_open_blockers_must_match_ids(self):
        self.p.spec['verdict']['openBlockers'] = ['F99']
        self.fails('openBlockers')

    def test_positive_verdict_with_blocker_fails(self):
        self.p.spec['verdict']['word'] = 'approved'
        self.p.frags['verdict'] = verdict()
        self.fails('verdict')

    def test_positive_verdict_without_blocker_passes(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.ok()

    def test_positive_verdict_with_negative_phrase_elsewhere_passes(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.cards = [card(self.p.findings[0])]
        self.p.spec['verdict'] = {'word': 'fit for use', 'openBlockers': []}
        self.p.frags['verdict'] = para('The cache is not yet warm.', 'Text.')
        self.ok()

    # GitLab anchors and limits
    def test_line_anchor_outside_hunk_fails_without_mr(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=200)])]
        self.fails('outside')

    def test_file_anchor_outside_hunk_passes(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=200, anchor='file')])]
        self.ok()

    # the lines a line comment marks in GitLab, from change.diff, with up to three lines of context in its hunk
    def test_line_comment_carries_its_diff_lines(self):
        self.p.cards = [card(self.p.findings[0], [comment(endLine=12)])]
        self.ok()
        self.assertIn('"lines": [[10, 10, " ", "a", false], [null, 11, "+", "b", true], [11, 12, " ", "c", true], '
                      '[12, 13, " ", "d", false]]', self.p.page)
        self.assertNotIn('"lines"', (self.p.dir / 'data.json').read_text())

    def test_old_side_comment_marks_old_lines(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=10, endLine=12, side='old')])]
        self.ok()
        self.assertIn('"lines": [[10, 10, " ", "a", true], [null, 11, "+", "b", false], [11, 12, " ", "c", true], '
                      '[12, 13, " ", "d", true]]', self.p.page)

    def test_no_lines_without_a_line_anchor_or_a_diff(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=200, anchor='file')])]
        self.ok()
        self.assertNotIn('"lines"', self.p.page)
        (self.p.sp / 'inputs' / 'change.diff').unlink()
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.ok()
        self.assertNotIn('"lines"', self.p.page)

    # a paragraph that is only a code span naming a place in the change shows that place's lines from change.diff
    def more_with(self, part, en, de=None, gitlab=None):
        """The part's details in English; the German twin the same with its words translated, unless given."""
        words = {'The counter starts here': 'Der Zähler beginnt hier', 'The counter starts at': 'Der Zähler beginnt bei',
                 'so it ends at': 'also endet er bei', 'The caller at': 'Der Aufrufer bei', 'Today': 'Heute',
                 'See': 'Siehe', 'Here': 'Hier'}
        if de is None:
            de = en
            for k, v in words.items():
                de = de.replace(k, v)
        c = card(self.p.findings[0], gitlab or [comment()])
        c['parts'][part]['more'] = [en, de]
        self.p.cards = [c]

    def test_code_ref_carries_its_lines(self):
        self.more_with('comment', 'The counter starts here:\n\n`a.ts:12-13`')
        self.ok()
        self.assertIn('"code": {"a.ts:12-13": [[11, 12, " ", "c"], [12, 13, " ", "d"]]}', self.p.page)
        self.assertNotIn('"code"', (self.p.dir / 'data.json').read_text())

    def test_code_ref_in_any_part(self):
        # only the comment may not repeat the lines it marks; the example may show them
        self.more_with('example', 'Today:\n\n`src/a.ts:11`')
        self.ok()
        self.assertIn('"code": {"src/a.ts:11": [[null, 11, "+", "b"]]}', self.p.page)

    def test_code_ref_outside_the_diff_fails(self):
        for ref in ('src/a.ts:40-42', 'src/z.ts:1', 'a.ts:13-14'):
            with self.subTest(ref=ref):
                self.more_with('reason', 'See:\n\n`%s`' % ref)
                self.fails('`%s` is not in change.diff' % ref)

    def test_code_ref_naming_two_files_fails(self):
        (self.p.sp / 'inputs' / 'change.diff').write_text(DIFF + DIFF.replace('src/a.ts', 'lib/a.ts'))
        self.more_with('example', 'Today:\n\n`a.ts:11`')
        self.fails('`a.ts:11` names 2 files of change.diff')

    def test_comment_ref_repeating_its_marked_lines_fails(self):
        self.more_with('comment', 'Here:\n\n`src/a.ts:12-13`', gitlab=[comment(endLine=12)])
        self.fails('`src/a.ts:12-13` repeats the lines the comment marks')

    def test_comment_place_without_its_code_fails(self):
        self.more_with('comment', 'The counter starts at `src/a.ts:13`, so it ends at `src/a.ts:11`.')
        self.fails('the English parts.comment.more names src/a.ts:13 in the diff without its code')
        self.more_with('comment', 'The counter starts at `src/a.ts:13`:\n\n`src/a.ts:12-13`',
                       'Der Zähler beginnt bei `src/a.ts:13`.')
        self.fails('the German parts.comment.more names src/a.ts:13 in the diff without its code')
        self.more_with('comment', 'The counter starts at `src/a.ts:13`:\n\n`src/a.ts:12-13`')
        self.ok()

    def test_comment_place_outside_the_diff_needs_no_ref(self):
        # code the change does not touch is copied as a code block; assemble.py has no lines to check it against
        self.more_with('comment', 'The caller at `src/b.ts:5`:\n\n```\nrun();\n```')
        self.ok()

    def test_code_block_copying_the_change_fails(self):
        # the lines stand in the diff, re-indented or not: a reference shows them; proposed or removed code stays a block
        for part in ('comment', 'example'):
            with self.subTest(part=part):
                self.more_with(part, 'Today:\n\n```\n  c\n  d\n```')
                self.fails('the English parts.%s.more copies a.ts:12-13 of the change as a code block' % part)
        self.more_with('example', 'Proposed:\n\n```\nc\ne\n```')
        self.ok()

    def test_code_block_copying_one_long_line_fails(self):
        # one line counts from 20 characters on; a shorter one ("}", "c") may match by chance
        (self.p.sp / 'inputs' / 'change.diff').write_text(DIFF.replace('+b\n', '+return status === 0 || status >= 500;\n'))
        self.more_with('example', 'Today:\n\n```\nreturn status === 0 || status >= 500;\n```')
        self.fails('the English parts.example.more copies a.ts:11 of the change as a code block')
        self.more_with('example', 'Today:\n\n```\nc\n```')
        self.ok()

    def test_code_refs_without_a_diff_are_not_checked(self):
        (self.p.sp / 'inputs' / 'change.diff').unlink()
        self.more_with('comment', 'See:\n\n`src/a.ts:40`')
        self.ok()
        self.assertNotIn('"code"', self.p.page)

    def test_three_comments_fail(self):
        self.p.cards = [card(self.p.findings[0], [comment(), comment(startLine=12), comment(startLine=13)])]
        self.fails('two at most')

    def test_line_range_inside_the_hunk_passes_and_shows_the_hint(self):
        self.p.cards = [card(self.p.findings[0], [comment(endLine=13)])]
        self.ok()
        self.assertIn("'multi-line comment: select ' + (old ? 'old ' : '') + 'lines ' + lines", self.p.page)
        self.assertIn('"endLine": 13', self.p.page)

    def test_line_range_past_the_hunk_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(endLine=14)])]
        self.fails('line range src/a.ts:11–14 leaves the diff hunk at line 14')

    def test_old_side_range_counts_old_lines(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=10, endLine=12, side='old')])]
        self.ok()
        self.p.cards = [card(self.p.findings[0], [comment(startLine=10, endLine=13, side='old')])]
        self.fails('leaves the diff hunk at line 13')

    def test_end_line_not_after_start_fails(self):
        for end in (11, 10, '13', True):
            with self.subTest(end=end):
                self.p.cards = [card(self.p.findings[0], [comment(endLine=end)])]
                self.fails('is not a line number after startLine')

    def test_end_line_only_on_a_line_comment(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=200, endLine=210, anchor='file')])]
        self.fails('a range only on a line comment')

    def test_place_fields_by_anchor(self):
        self.p.cards = [card(self.p.findings[0], [comment(startLine=None)])]
        self.fails('needs a startLine')
        self.p.cards = [card(self.p.findings[0], [comment(path=None, startLine=None, anchor='file')])]
        self.fails('a file comment needs a path')
        self.p.cards = [card(self.p.findings[0], [comment(path=None, startLine=3, anchor='mr')])]
        self.fails('startLine 3 without a path')
        self.p.cards = [card(self.p.findings[0], [comment(startLine=0)])]
        self.fails('startLine 0 at src/a.ts:0 is not a line number')
        # a general MR comment may name no file at all, or a file outside the diff
        self.p.cards = [card(self.p.findings[0], [comment(path=None, startLine=None, anchor='mr')])]
        self.ok()
        # one on a file outside the diff names the file and line in both texts, since GitLab shows no file for it
        self.p.cards = [card(self.p.findings[0], [comment(path='server/guard.ts', startLine=42, anchor='mr')])]
        self.fails('mr comment on server/guard.ts:42 does not name `guard.ts:42` in its EN text')
        self.p.cards = [card(self.p.findings[0], [comment(
            path='server/guard.ts', startLine=42, anchor='mr',
            en='The queue stops once a send fails.\n\n`guard.ts:42` resets `x`.\n\nSuggestion: increment `x`.',
            de='Die Queue hält an, sobald ein Senden scheitert.\n\n`guard.ts:42` setzt `x` zurück.\n\nVorschlag: `x` erhöhen.')])]
        self.ok()
        self.p.cards = [card(self.p.findings[0], [comment(
            path='server/guard.ts', startLine=42, anchor='mr',
            en='The queue stops once a send fails.\n\n`guard.ts:42` resets `x`.\n\nSuggestion: increment `x`.')])]
        self.fails('does not name `guard.ts:42` in its DE text')

    def test_tool_name_or_id_in_comment_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(en='`x` resets, as codex found in F1. It loops.\n\nSuggestion: fix `x`.')])]
        self.fails('tool name or finding id')

    def test_comment_has_no_word_limit(self):
        # brevity is a content rule the cold read judges (excess); nothing counts words
        full = 'The queue stops.\n\n' + ' '.join(['word'] * 180) + '.\n\nSuggestion: fix `x`.'
        self.p.cards = [card(self.p.findings[0], [comment(en=full)])]
        self.ok()

    # an Architecture or Complexity finding names the principle it breaks (SKILL.md §4, step 9)
    def principle_run(self, aspect='architecture', **kw):
        self.p.findings = [finding(aspect=aspect, **kw)]

    def test_architecture_finding_without_principle_fails(self):
        self.principle_run()
        self.fails('F1: aspect architecture needs principle')

    def test_design_finding_without_principle_fails(self):
        self.principle_run(aspect='complexity')
        self.fails('F1: aspect complexity needs principle')

    def test_architecture_finding_with_principle_passes(self):
        self.principle_run(principle='A stored derived value breaks the single source of truth.')
        self.ok()

    def test_null_principle_passes(self):
        # the check answered NONE: the field is there, the comment has no principle sentence
        self.principle_run(principle=None)
        self.ok()

    def test_empty_principle_fails(self):
        self.principle_run(principle='  ')
        self.fails('F1: principle must name the principles or be null')

    def test_other_aspect_needs_no_principle(self):
        self.principle_run(aspect='functionality')
        self.ok()

    def test_other_aspect_with_principle_fails(self):
        self.principle_run(aspect='tests', principle='Test via public APIs.')
        self.fails('F1: only Architecture and Complexity findings carry a principle')

    def test_other_aspect_with_null_principle_passes(self):
        self.principle_run(aspect='tests', principle=None)
        self.ok()

    def test_severity_and_kind_render_as_labels(self):
        # chips and legend show the label pairs, not the keys; no keyword styling anywhere
        self.ok()
        page = self.p.page
        self.assertIn('data-filter="severity" data-value="blocking" aria-pressed="false">'
                      '<span data-lang="en">Blocking</span><span data-lang="de">Blockierend</span></button>', page)
        self.assertIn('data-filter="severity" data-value="non-blocking" aria-pressed="false">'
                      '<span data-lang="en">Non-blocking</span><span data-lang="de">Nicht blockierend</span></button>', page)
        self.assertIn('data-filter="kind" data-value="problem" aria-pressed="false">'
                      '<span data-lang="en">Problem</span><span data-lang="de">Problem</span></button>', page)
        self.assertIn('<dt><span data-lang="en">Problem</span><span data-lang="de">Problem</span></dt>', page)
        self.assertIn('<dt><span data-lang="en">Improvement</span><span data-lang="de">Verbesserung</span></dt>', page)
        self.assertNotRegex(page, r'class="[^"]*\bkw\b')
        self.assertIn('class="chip" data-filter="aspect"', page)

    def test_comment_on_non_branch_subject_fails(self):
        self.p.spec['meta']['subjectType'] = 'files'
        del self.p.spec['gitlab']
        self.p.spec['verdict']['word'] = 'not yet'
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.fails("F1: GitLab comment on a 'files' subject")

    def test_gitlab_flag_follows_the_subject_type(self):
        self.p.spec['meta']['subjectType'] = 'files'
        del self.p.spec['gitlab']
        self.p.spec['verdict']['word'] = 'not yet'
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0])]
        self.ok()
        self.assertIn('No GitLab comments for this subject type.', self.p.page)
        self.p.spec['gitlab'] = True
        self.fails("gitlab is true, but subjectType 'files' has no GitLab comments")
        self.p.spec['meta']['subjectType'] = 'mr'
        self.p.spec['gitlab'] = False
        self.p.spec['verdict']['word'] = 'not approved'
        self.p.frags['verdict'] = None
        self.fails("gitlab is false, but subjectType 'mr' has GitLab comments")
        # the root error only, no follow-up error per finding
        self.assertNotIn('no GitLab comment', self.p.out)
        self.assertIn('FAILED, 1 problem(s)', self.p.out)

    # language twins and required structure
    def test_unpaired_language_blocks_fail_even_when_counts_match(self):
        self.p.frags['questions'] = '<div data-lang="en"><p>Only English.</p></div>'
        self.p.frags['questions'] = '<div data-lang="de"><p>Nur Deutsch.</p></div>'
        self.fails('twin')

    def test_empty_fragment_fails(self):
        self.p.frags['background'] = '\n'
        self.fails('background')

    def test_missing_today_subsection_fails(self):
        self.p.frags['background'] = subsec('basics-x')
        self.fails('today')

    def test_line_over_one_read_part_fails(self):
        self.p.frags['questions'] = twin('<ul><li>%s</li></ul>' % ('word ' * 10000), '<ul><li>%s</li></ul>' % ('Wort ' * 10000))
        self.fails('over the 45 KB one Read part holds')

    def test_fixed_subsections_come_first(self):
        # 1.1 and 2.1 to 2.3 keep their numbers only when they lead their section
        self.p.frags['background'] = subsec('basics-x') + subsec('today')
        self.fails('the fixed ones (#today) come first')
        self.p.frags['background'] = subsec('today')
        self.p.frags['subject'] = subsec('flow') + subsec('goal') + subsec('approach') + topics_sub()
        self.fails('the fixed ones (#goal, #approach, #topics, #flow) come first')

    def test_approach_is_required(self):
        # 2.2 Approach is a fixed subsection of every report
        self.p.frags['subject'] = subsec('goal') + topics_sub() + subsec('flow')
        self.fails('subsection #approach missing')
        self.p.frags['subject'] = subsec('goal') + subsec('flow') + subsec('approach') + topics_sub()
        self.fails('the fixed ones (#goal, #approach, #topics, #flow) come first')
        self.p.frags['subject'] = subsec('goal') + subsec('approach') + topics_sub() + subsec('flow')
        self.ok()

    # topics: the parts of the subject (report-sections.md, Topics); 2.3 lists them, 3.2 groups the cards by them
    def test_topics_are_required_and_well_formed(self):
        del self.p.spec['topics']
        self.fails('findings.json needs topics')
        self.p.spec['topics'] = []
        self.fails('findings.json needs topics')
        for bad, msg in [({'id': 'X1'}, "id 'X1' is not T<n>"), ({'id': 'cross'}, "id 'cross' is not T<n>"),
                         ({'name': ['Part', '']}, 'topic T1: name is not a complete [en, de] pair'),
                         ({'approach': 'yes'}, 'topic T1: approach is not true or false'),
                         ({'files': []}, 'topic T1: files is not a non-empty list of paths')]:
            with self.subTest(msg=msg):
                th = topic()
                th.update(bad)
                self.p.spec['topics'] = [th]
                self.fails(msg)
        self.p.spec['topics'] = [topic(), topic()]
        self.fails('topic id T1 occurs more than once')

    def test_every_finding_has_a_topic_of_the_list_or_cross(self):
        self.p.findings[0]['topic'] = 'T9'
        self.fails("F1: topic 'T9' is not an id of topics or cross")
        self.p.findings[0]['topic'] = 'cross'
        self.ok()
        self.assertIn('"id": "cross"', self.p.page)

    def test_a_topic_without_findings_stays_listed(self):
        self.p.spec['topics'] = [topic(), topic('T2', approach=False)]
        self.p.frags['subject'] = subsec('goal') + subsec('approach') + topics_sub(('T1', 'T2')) + subsec('flow')
        self.ok()

    def test_files_keep_the_flat_list(self):
        # code files have no diff: no topics, no 2.3, one flat list
        self.p.spec['meta']['subjectType'] = 'files'
        del self.p.spec['gitlab']
        self.p.spec['verdict']['word'] = 'not yet'
        self.p.cards = [card(self.p.findings[0])]
        self.ok()
        self.assertIn('"groups": []', self.p.page)

    def test_files_have_no_topics(self):
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.files_topics = True
        self.fails('a review of code files has no topics')

    def test_goal_holds_no_table_figure_or_callout(self):
        fig = '<figure><svg viewBox="0 0 10 10"><rect x="0" y="0" width="5" height="5"/></svg>%s</figure>' % (
            twin('Figure.', 'Abbildung.', 'figcaption'))
        table = '<div class="tbl"><table><tr data-lang="en"><td>A</td></tr><tr data-lang="de"><td>B</td></tr></table></div>'
        callout = '<div class="callout">%s</div>' % para('Remember.', 'Merken.').strip()
        for extra, what in [(fig, 'a figure'), (table, 'a table'), (callout, 'a callout')]:
            with self.subTest(what=what):
                self.p.frags['subject'] = (subsec('goal', body=para() + extra + disclosure()) + subsec('approach') +
                                           topics_sub() + subsec('flow'))
                self.fails('subject.html: #goal holds %s' % what)

    def test_topics_subsection_links_every_topic_in_order(self):
        self.p.spec['topics'] = [topic(), topic('T2')]
        base = subsec('goal') + subsec('approach') + '%s' + subsec('flow')
        self.p.frags['subject'] = base % topics_sub(('T1',))
        self.fails('the EN links to the topic groups are T1; they need T1, T2')
        self.p.frags['subject'] = base % topics_sub(('T2', 'T1'))
        self.fails('the EN links to the topic groups are T2, T1; they need T1, T2')
        self.p.frags['subject'] = base % topics_sub(('T1', 'T2')) + subsec('concept-x', body=para(
            'See <a href="#topic-T7">it</a>.', 'Siehe <a href="#topic-T7">es</a>.') + disclosure())
        self.fails('subject.html: a EN link to #topic-T7, which is no topic group')

    def test_figure_or_table_inside_details_fails(self):
        # figures and tables stand in the visible text: a reader who never opens anything still sees them
        fig = '<figure><svg viewBox="0 0 10 10"><rect x="0" y="0" width="5" height="5"/></svg>%s</figure>' % (
            twin('Figure.', 'Abbildung.', 'figcaption'))
        self.p.frags['subject'] = subsec('goal') + subsec('approach', body=para() + fig + disclosure()) + topics_sub() + subsec('flow')
        self.ok()
        inside = disclosure().replace('</div></details>', fig + '</div></details>', 1)
        self.p.frags['subject'] = subsec('goal') + subsec('approach', body=para() + inside) + topics_sub() + subsec('flow')
        self.fails('subject.html: a figure or table inside a details.pt in #approach')
        table = '<div class="tbl"><table><tr data-lang="en"><td>A</td></tr><tr data-lang="de"><td>B</td></tr></table></div>'
        self.p.frags['subject'] = subsec('goal') + subsec('approach', body=para() + disclosure().replace('</div></details>', table + '</div></details>', 1)) + topics_sub() + subsec('flow')
        self.fails('subject.html: a figure or table inside a details.pt in #approach')

    def test_level_block_fails(self):
        # the report has no reading levels; a fragment of the old shape names the new one
        body = ''.join('<div data-level="%s">%s</div>\n' % (lv, twin('<p>x <code>src/a.ts:1</code></p>', '<p>x <code>src/a.ts:1</code></p>'))
                       for lv in ['plain', 'mechanics', 'detail'])
        self.p.frags['subject'] = subsec('goal', body=body) + subsec('approach') + topics_sub() + subsec('flow')
        self.fails('subject.html: a data-level block; the report has no reading levels')

    def test_disclosure_shape_is_checked(self):
        # the summary holds the paragraph in both languages; details open one level, never nested
        self.p.frags['subject'] = subsec('goal', body=disclosure().replace('<span data-lang="de" class="ptxt">…</span>', '', 1)) + \
            subsec('approach') + topics_sub() + subsec('flow')
        self.fails('subject.html: a details.pt summary in #goal needs the paragraph as one EN and one DE .ptxt, has en')
        nested = disclosure().replace('</div></details>', disclosure() + '</div></details>', 1)
        self.p.frags['subject'] = subsec('goal', body=nested) + subsec('approach') + topics_sub() + subsec('flow')
        self.fails('subject.html: a details.pt in #goal holds another one')

    def test_file_line_in_visible_fragment_text_fails(self):
        self.p.frags['background'] = subsec('today', body=para('See <code>src/a.ts:11</code>.', 'Siehe <code>src/a.ts:11</code>.') + disclosure())
        self.fails('background.html: the en visible text of #today names src/a.ts:11; file:line belongs in the details')

    def test_details_cite_at_most_three_places(self):
        refs = ' '.join('<code>src/a.ts:%d</code>' % n for n in range(1, 5))
        self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='See %s.' % refs, more_de='Siehe %s.' % refs))
        self.fails('background.html: the en details of a paragraph in #today name 4 source references, at most 3')

    def test_visible_paragraph_has_no_word_count(self):
        # no word count: a long core of two sentences passes, the writer judges it by its content
        self.p.frags['background'] = subsec('today', body=para(' '.join(['word'] * 200) + '. Two.',
                                                               ' '.join(['Wort'] * 200) + '.') + disclosure())
        self.ok()

    # enums and order
    def test_capitalised_severity_fails(self):
        self.p.findings = [finding(severity='Blocker')]
        self.fails('severity')

    def test_unknown_anchor_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(anchor='lines')])]
        self.fails('anchor')

    # a reply in an existing MR thread (SKILL.md §4, step 5, Threads)
    def thread_setup(self, **kw):
        self.p.spec['meta'].update(subjectType='mr')
        self.p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.p.findings[0]['threads'] = [{'note': 1001, 'discussion': 'abc123', 'result': 'leaves'}]
        c = comment(path=None, startLine=None, anchor='thread', note=1001, discussion='abc123')
        c.update(kw)
        self.p.cards = [card(self.p.findings[0], [{k: v for k, v in c.items() if v is not None}])]

    def test_thread_comment_passes_and_links_its_note(self):
        self.thread_setup()
        self.ok()
        self.assertIn('https://git.example/g/p/-/merge_requests/1#note_1001', self.p.page)
        self.assertIn('Antworten in bestehenden Threads', self.p.page)

    def test_thread_comment_needs_note_and_discussion(self):
        self.thread_setup(note='1001')
        self.fails('a thread comment needs a numeric note and a discussion id')
        self.thread_setup(discussion=None)
        self.fails('a thread comment needs a numeric note and a discussion id')

    def test_thread_comment_has_no_place(self):
        self.thread_setup(path='src/a.ts', startLine=11)
        self.fails('a thread comment at src/a.ts:11 has no path, lines or side')

    def test_thread_comment_needs_mr_url(self):
        self.thread_setup()
        del self.p.spec['mrUrl']
        self.fails('a thread comment needs mrUrl')

    def test_thread_comment_needs_a_matched_thread(self):
        self.thread_setup(note=999)
        self.fails('thread comment on note 999, which is not in the finding\'s threads')

    def test_note_on_a_line_comment_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(note=1, discussion='x')])]
        self.fails('only a thread comment has them')

    def test_threads_field_shape(self):
        for bad in ([], [{'note': 1, 'discussion': 'x', 'result': 'fixed'}], [{'note': 'n', 'discussion': 'x', 'result': 'leaves'}],
                    [{'note': 1, 'result': 'leaves'}]):
            with self.subTest(bad=bad):
                self.p.findings[0]['threads'] = bad
                self.fails('threads must list')
        self.p.findings[0]['threads'] = [{'note': 1, 'discussion': 'x', 'result': 'settles'}]
        self.ok()

    def test_id_gap_fails(self):
        self.p.findings = [finding('F1'), finding('F3', severity='non-blocking', kind='nit')]
        self.fails('F1..F')

    def test_withdrawn_gap_after_publish(self):
        self.p.findings = [finding('F1'), finding('F3', severity='non-blocking', kind='nit')]
        self.p.spec['meta']['published'] = True
        self.fails('F2 is missing')
        self.p.spec['notes']['withdrawn'] = ['F2: refuted by the author after publish']
        self.ok()

    def test_severity_order_fails(self):
        self.p.findings = [finding('F1', severity='non-blocking', kind='nit'), finding('F2')]
        self.p.spec['verdict']['openBlockers'] = ['F2']
        self.fails('order')

    def test_regrade_after_publish_keeps_id_and_place(self):
        self.p.findings = [finding('F1'), finding('F2', severity='non-blocking', kind='nit'), finding('F3')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F3']
        self.p.spec['meta']['published'] = True
        self.ok()

    def test_running_check_fails(self):
        self.p.findings = [finding(check='running')]
        self.fails('running')

    # forbidden words
    def test_sentence_initial_german_forbidden_word_fails(self):
        for de in ['Bitte `x` erhöhen.', 'Wir setzen `x` zurück.', 'Du solltest `x` erhöhen.']:
            with self.subTest(de=de):
                self.p.cards = [card(self.p.findings[0], [comment(de=de)])]
                self.fails('addresses a person')

    def test_correct_text_is_not_flagged(self):
        cases = [('The loop over `i` never ends.\n\nIt blocks.\n\nSuggestion: bound `i`.', 'Die Queue hält an.\n\n`x` setzt zurück.\n\nVorschlag: `x` erhöhen.'),
                 ('The value, i.e. `retryCount`, resets.\n\nIt loops.\n\nSuggestion: keep it.', 'Die Queue hält an.\n\n`x` setzt zurück.\n\nVorschlag: `x` erhöhen.'),
                 ('The I/O call blocks the queue.\n\nIt stalls.\n\nSuggestion: make it async.', 'Die Queue hält an.\n\n`x` setzt zurück.\n\nVorschlag: `x` erhöhen.'),
                 ('`f` throws.\n\nIt returns null.\n\nSuggestion: catch it.', 'Die Queue hält an.\n\nDie Funktion `f` wirft. Sie gibt dann `null` zurück.\n\nVorschlag: `x` erhöhen.')]
        for en, de in cases:
            with self.subTest(en=en):
                self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
                self.ok()

    def test_english_I_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(en='I think `x` resets. It loops.\n\nSuggestion: fix.')])]
        self.fails('addresses a person')

    # active content in fragments
    def test_script_in_fragment_fails(self):
        self.p.frags['questions'] = twin('<p>x</p><script src="https://e.example/w.js"></script>', '<p>x</p>')
        self.fails('active content')

    def test_event_handler_in_fragment_fails(self):
        self.p.frags['questions'] = twin('<img src="x" onerror="alert(1)">', '<p>x</p>')
        self.fails('active content')

    def test_javascript_in_prose_passes(self):
        self.p.frags['questions'] = twin('<p><code>javascript:</code> URLs are rejected.</p>', '<p><code>javascript:</code>-URLs werden abgelehnt.</p>')
        self.ok()

    def test_javascript_word_in_plain_attributes_passes(self):
        self.p.frags['glossary'] = twin('<dl><dt><abbr title="JavaScript Object Notation">JSON</abbr></dt><dd>x</dd></dl>',
                                        '<dl><dt><abbr title="JavaScript Object Notation">JSON</abbr></dt><dd>x</dd></dl>')
        self.p.frags['questions'] = twin('<p data-term="javascript-bundle">x</p>', '<p data-term="javascript-bundle">x</p>')
        self.ok()

    def test_encoded_javascript_link_fails(self):
        self.p.frags['questions'] = twin('<a href="java&#115;cript:alert(1)">x</a>', '<p>x</p>')
        self.fails('active content')

    def test_style_import_fails(self):
        self.p.frags['questions'] = twin('<style>@import url(https://e.example/x.css);</style><p>x</p>', '<p>x</p>')
        self.fails('active content')

    def test_escaped_or_other_css_url_functions_fail(self):
        for frag in ['<p style="background:u\\72l(https://e.example/x.png)">x</p>',
                     '<p style="background:\\75rl(//e.example/x.png)">x</p>',
                     '<p style="background:\\000075rl(https://e.example/x.png)">x</p>',
                     '<p style="background-image:image-set(\'x.png\' 1x)">x</p>',
                     '<p style="background-image:-webkit-image-set(\'x.png\' 1x)">x</p>',
                     '<p style="background:cross-fade(url(a.png), url(b.png))">x</p>',
                     '<p style="background:url(x.png)">x</p>',
                     '<style>p { background: u\\72 l(https://e.example/x.png) }</style><p>x</p>',
                     '<style>@\\69mport "x.css";</style><p>x</p>',
                     '<svg><rect fill="url(https://e.example/x.svg#g)"/></svg><p>x</p>',
                     '<svg><style>rect{fill:&#117;rl(https://e.example/x.svg#g)}</style><rect/></svg><p>x</p>',
                     '<svg><style>&#64;import "https://e.example/x.css";</style></svg><p>x</p>']:
            with self.subTest(frag=frag):
                self.p.frags['questions'] = twin(frag, '<p>x</p>')
                self.fails('active content')

    def test_css_fragment_reference_and_plain_style_pass(self):
        self.p.frags['questions'] = twin('<svg><path d="M0 0" style="marker-end:url(#arrow)" fill="url(#g)"/></svg><p style="color:red">x</p>'
                                    '<style>p { fill: url( "#grad" ) }</style>', '<p>x</p>')
        self.ok()

    def test_both_twins_empty_fails(self):
        self.p.frags['questions'] = twin('<p></p>', '<p></p>')
        self.fails('empty')

    def test_list_comment_for_several_places_passes(self):
        en = ('Stale names in three places:\n- `a.md:3` says `foo`.\n- `b.md:9` says `foo`.\n- `c.md:1` says `foo`.'
              '\n\nSuggestion: rename `foo` to `bar` in all three.')
        de = ('Veraltete Namen an drei Stellen:\n- `a.md:3` nennt `foo`.\n- `b.md:9` nennt `foo`.\n- `c.md:1` nennt `foo`.'
              '\n\nVorschlag: `foo` überall in `bar` umbenennen.')
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
        self.ok()

    # every comment opens with its core (gitlab-comments.md, What it says)
    NO_CORE_EN = '`x` resets the counter. The loop never ends.\n\nSuggestion: increment `x`.'
    NO_CORE_DE = '`x` setzt den Zähler zurück. Die Schleife endet nie.\n\nVorschlag: `x` erhöhen.'
    CORE_FAILS = 'does not open with its core'

    def kind_run(self, kind, en, de='Die Queue hält an.', **kw):
        self.p.findings = [finding(severity='non-blocking', kind=kind, **kw)]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]

    def test_problem_without_core_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(en=self.NO_CORE_EN)])]
        self.fails('English GitLab text at src/a.ts:11 ' + self.CORE_FAILS)

    def test_german_problem_without_core_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(de=self.NO_CORE_DE)])]
        self.fails('German GitLab text at src/a.ts:11 ' + self.CORE_FAILS)

    def test_problem_core_and_suggestion_only_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(en='The queue stops.\n\nSuggestion: increment `x`.')])]
        self.fails(self.CORE_FAILS)

    def test_problem_opening_with_a_list_fails(self):
        en = '- Case one goes wrong.\n- Case two goes wrong.\n\n`x` resets.\n\nSuggestion: increment `x`.'
        self.p.cards = [card(self.p.findings[0], [comment(en=en)])]
        self.fails(self.CORE_FAILS)

    def test_core_inside_a_code_block_does_not_count(self):
        en = '```ts\nx = 0\n\ny = 1\n```\n\nSuggestion: increment `x`.'
        self.p.cards = [card(self.p.findings[0], [comment(en=en)])]
        self.fails(self.CORE_FAILS)

    def test_thread_problem_without_core_fails(self):
        self.thread_setup(text=[self.NO_CORE_EN, self.NO_CORE_DE])
        self.fails(self.CORE_FAILS)

    def test_unchecked_problem_with_fact_then_question_passes(self):
        self.p.findings = [finding(check='unchecked')]
        self.p.cards = [card(self.p.findings[0], [comment(en='The queue may stop after a failed send.\n\nQuestion: why does `x` reset?',
                                                          de='Die Queue hält nach einem Fehler womöglich an.\n\nFrage: Warum setzt `x` zurück?')])]
        self.ok()

    def test_unchecked_problem_with_suggestion_fails(self):
        self.p.findings = [finding(check='unchecked')]
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.fails('needs "Question:" as its last paragraph')

    def test_problem_with_question_fails(self):
        en = 'The queue stops once a send fails.\n\n`x` resets the counter.\n\nQuestion: should `x` count up?'
        de = 'Die Queue hält an, sobald ein Senden scheitert.\n\n`x` setzt den Zähler zurück.\n\nFrage: Soll `x` hochzählen?'
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
        self.fails('has "Question:", which only a question or an unchecked finding has')

    def test_problem_without_suggestion_fails(self):
        en = 'The queue stops once a send fails.\n\n`x` resets the counter. The loop never ends.'
        de = 'Die Queue hält an, sobald ein Senden scheitert.\n\n`x` setzt den Zähler zurück. Die Schleife endet nie.'
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
        self.fails('needs "Suggestion:": a problem whose fix is clear proposes it')

    def test_core_with_abbreviation_and_path_is_one_sentence(self):
        en = 'The search misses e.g. admins of `a.b.ts` once one logs in.\n\n`x` resets.\n\nSuggestion: increment `x`.'
        de = 'Die Suche verfehlt z. B. Admins aus `a.b.ts`, sobald einer sich anmeldet.\n\n`x` setzt zurück.\n\nVorschlag: `x` erhöhen.'
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
        self.ok()

    def test_improvement_with_benefit_today_and_suggestion_passes(self):
        self.kind_run('improvement', 'One setting would tune every sender.\n\n`x` holds `3`.\n\nSuggestion: read `config.max`.',
                      'Eine Einstellung würde alle Sender steuern.\n\n`x` enthält `3`.\n\nVorschlag: `config.max` lesen.')
        self.ok()

    def test_improvement_without_suggestion_fails(self):
        self.kind_run('improvement', 'One setting would tune every sender.\n\nRead `config.max` in `x`.',
                      'Eine Einstellung würde alle Sender steuern.\n\n`config.max` in `x` lesen.')
        self.fails('needs "Suggestion:"')

    def test_improvement_change_first_fails(self):
        self.kind_run('improvement', 'Read `config.max` in `x`. One setting then tunes every sender.\n\nSuggestion: read it.',
                      'Eine Einstellung würde alle Sender steuern.\n\n`x` enthält `3`.\n\nVorschlag: `config.max` lesen.')
        self.fails(self.CORE_FAILS)

    def test_question_core_as_a_question_fails(self):
        self.kind_run('question', 'May the queue drop a message?\n\nThe `catch` resets `x`.\n\nQuestion: may it?',
                      'Die Queue verwirft eine Nachricht.\n\nDer `catch` setzt `x` zurück.\n\nFrage: Darf sie das?')
        self.fails(self.CORE_FAILS)

    def test_question_with_core_basis_and_question_passes(self):
        self.kind_run('question', 'The queue drops a message after a failed send.\n\nThe `catch` resets `x`.\n\nQuestion: may it?',
                      'Die Queue verwirft eine Nachricht.\n\nDer `catch` setzt `x` zurück.\n\nFrage: Darf sie das?')
        self.ok()

    def test_question_rests_on_its_facts(self):
        # a question the checks settled (the author does not decide, no undeclared step) is another kind (SKILL.md §4)
        q = ('The queue drops a message after a failed send.\n\nThe `catch` resets `x`.\n\nQuestion: may it?',
             'Die Queue verwirft eine Nachricht.\n\nDer `catch` setzt `x` zurück.\n\nFrage: Darf sie das?')
        self.kind_run('question', *q)
        self.p.findings[0]['authorDecides'] = 'NO'
        self.fails('a question, but its checks say the author does not decide it')
        self.p.findings[0]['stepElsewhere'] = 'UNDECLARED'
        self.ok()
        del self.p.findings[0]['authorDecides']
        self.fails("authorDecides None is not one of YES, NO")
        self.p.findings[0].update(authorDecides='YES', check='unchecked')
        del self.p.findings[0]['stepElsewhere'], self.p.findings[0]['proof']
        self.ok()

    def test_question_without_basis_fails(self):
        self.kind_run('question', 'The queue drops a message after a failed send.\n\nQuestion: may it?',
                      'Die Queue verwirft eine Nachricht.\n\nFrage: Darf sie das?')
        self.fails(self.CORE_FAILS)

    def test_question_without_question_label_fails(self):
        self.kind_run('question', 'The queue drops a message after a failed send.\n\nThe `catch` resets `x`. May it?',
                      'Die Queue verwirft eine Nachricht.\n\nDer `catch` setzt `x` zurück. Darf sie das?')
        self.fails('needs "Question:" as its last paragraph')

    def test_question_label_not_last_fails(self):
        self.kind_run('question', 'The queue drops a message.\n\nThe `catch` resets `x`.\n\nQuestion: may it?\n\nIt loops.',
                      'Die Queue verwirft eine Nachricht.\n\nDer `catch` setzt `x` zurück.\n\nFrage: Darf sie das?')
        self.fails('needs "Question:" as its last paragraph')

    def test_note_of_one_sentence_passes(self):
        self.kind_run('note', 'This release needs Redis 7.2.', 'Dieses Release braucht Redis 7.2.')
        self.ok()

    def test_note_with_context_in_one_paragraph_fails(self):
        self.kind_run('note', 'This release needs Redis 7.2. The description lists it.', 'Dieses Release braucht Redis 7.2.')
        self.fails(self.CORE_FAILS)

    def test_note_with_context_after_a_blank_line_passes(self):
        self.kind_run('note', 'This release needs Redis 7.2.\n\nThe description lists it.',
                      'Dieses Release braucht Redis 7.2.\n\nDie Beschreibung nennt es.')
        self.ok()

    def test_empty_german_twin_fails(self):
        self.p.frags['questions'] = twin('<p>One open question.</p>', '')
        self.fails('empty')

    def test_comment_limit_is_the_total_not_per_sentence(self):
        first = ' '.join(['word'] * 40) + '.'
        self.p.cards = [card(self.p.findings[0], [comment(en='The queue stops.\n\n' + first + ' It loops. It blocks.\n\nSuggestion: fix `x`.')])]
        self.ok()

    def test_long_list_line_passes(self):
        # no count on a list line; the cold read names what the comment loses nothing without (excess)
        en = '`a` is stale in two places:\n- `a.md:1` ' + ' '.join(['word'] * 22) + '\n- `b.md:2` old name\n\nSuggestion: fix them.'
        self.p.cards = [card(self.p.findings[0], [comment(en=en)])]
        self.ok()

    def test_suggestion_block_code_is_exempt(self):
        code = '\n'.join(['    let x = 1;'] * 30)
        en = 'The loop never ends.\n\n`x` resets.\n\n```suggestion\n%s\n```' % code
        de = 'Die Schleife endet nie.\n\n`x` setzt zurück.\n\n```suggestion\n%s\n```' % code
        self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
        self.ok()

    def test_inline_svg_passes(self):
        svg = '<figure><svg viewBox="0 0 10 10"><defs><marker id="ar-a"><path d="M0 0L5 5"/></marker></defs><line x1="0" y1="0" x2="5" y2="5" marker-end="url(#ar-a)"/></svg>%s</figure>' % twin('Cap', 'Bild', 'figcaption')
        self.p.frags['background'] = subsec('today', body=text_body()) + svg
        self.ok()

    # follow-up is copied, key included
    def test_key_must_be_a_slug(self):
        self.p.spec['meta']['key'] = "x';alert(1);//"
        self.fails('key')

    def test_package_opens_location_line_escaped(self):
        self.p.findings[0]['package'] = 'a</SCRIPT><img src=x onerror=alert(1)>'
        self.ok()
        self.assertNotIn('a</SCRIPT>', self.p.page)
        self.assertNotIn('<img src=x', self.p.page)

    def test_unknown_aspect_fails(self):
        self.p.findings[0]['aspect'] = 'bug'
        self.fails("F1: aspect 'bug' is not one of")

    def test_finding_without_aspect_fails_without_traceback(self):
        del self.p.findings[0]['aspect']
        self.p.cards = [card(dict(self.p.findings[0], aspect='functionality'), [comment()])]
        self.fails('every finding needs an id, a severity, a kind, an aspect and a package')
        self.assertNotIn('Traceback', self.p.out)

    def test_aspect_chips_only_used_in_fixed_order(self):
        self.p.findings = [finding('F1', aspect='tests'), finding('F2', 'non-blocking', kind='improvement', aspect='functionality')]
        self.ok()
        chips = re.findall(r'data-filter="aspect" data-value="(\w+)"', self.p.page)
        self.assertEqual(chips, ['all', 'functionality', 'tests'])

    def test_package_pair_passes(self):
        self.p.findings[0]['package'] = ['Docs chapter', 'Doku-Kapitel']
        self.ok()


    # footer without a worktree
    def test_footer_without_worktree(self):
        self.p.spec['meta']['worktree'] = ''
        self.ok()
        self.assertNotIn('Worktree: <code></code>', self.p.page)

    # subsection attributes in any order
    def test_toc_finds_class_before_id(self):
        self.p.frags['background'] = subsec('today') + '<div class="subsec" id="basics-y">\n<h3>%s</h3>\n%s</div>\n' % (twin('Y', 'Y', 'span'), text_body())
        self.ok()
        self.assertIn('href="#basics-y"', self.p.page)


    # one failing case per check of data.json against findings.json
    def test_severity_aspect_package_file_mismatch_fails(self):
        for k, v in [('severity', 'non-blocking'), ('kind', 'question'), ('aspect', 'documentation'), ('package', 'other'),
                     ('file', 'src/b.ts:1')]:
            with self.subTest(k=k):
                self.p.cards = [card(self.p.findings[0], [comment()])]
                self.p.cards[0][k] = v
                self.fails('%s is %r' % (k, v))

    def test_data_json_carries_no_proposed(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['proposed'] = 'blocking'
        self.fails('F1: data.json carries proposed; it stays in findings.json')

    def test_ids_or_order_differ_fails(self):
        self.p.findings = [finding('F1'), finding('F2')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F2']
        self.p.cards = [card(f, [comment()]) for f in reversed(self.p.findings)]
        self.fails('ids or order differ')

    def test_sources_in_data_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['sources'] = ['core']
        self.fails('carries sources or check')

    def test_tickets_are_jira_keys(self):
        for bad in ([], ['proj-1'], 'PROJ-1', ['PROJ-1', 'PROJ-1'], [None]):
            with self.subTest(tickets=bad):
                self.tearDown()
                self.setUp()
                self.p.findings = [finding(tickets=bad)]
                self.fails('F1: tickets must list Jira keys')
        self.tearDown()
        self.setUp()
        self.p.findings = [finding(tickets=['PROJ-1', 'OPS-22'])]
        self.ok()

    def test_tickets_in_data_json_match(self):
        self.p.findings = [finding(tickets=['PROJ-1'])]
        self.p.cards = [card(dict(self.p.findings[0], tickets=['PROJ-2']), [comment()])]
        self.fails("F1: tickets is ['PROJ-2'], findings.json says ['PROJ-1']")

    def test_missing_meta_key_fails(self):
        del self.p.spec['meta']['resume']
        self.fails('meta lacks resume')

    # GitLab comment rules
    def test_nit_without_comment_fails(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [])]
        self.fails('F1: no GitLab comment')

    def test_blocker_without_comment_fails(self):
        self.p.cards = [card(self.p.findings[0], [])]
        self.fails('no GitLab comment')

    def test_invalid_side_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(side='new')])]
        self.fails('side')

    def test_comment_text_not_a_pair_fails(self):
        c = comment()
        c['text'] = ['Only English.']
        self.p.cards = [card(self.p.findings[0], [c])]
        self.fails('is not a complete [en, de] pair')

    # verdict ids
    def test_summary_invented_id_fails(self):
        self.p.frags['summary'] = summary(ids=('F1', 'F99'))
        self.fails('summary.html: the en text names F99, which is no finding')

    def test_section_in_fragment_fails(self):
        self.p.frags['background'] = '<section id="background">%s</section>' % subsec('today')
        self.fails('contains a <section>')

    def test_h2_in_background_fails(self):
        self.p.frags['background'] = '<h2>%s</h2>\n%s' % (twin('Background', 'Hintergrund', 'span'), subsec('today'))
        self.fails('background.html: 1 <h2>, needs 0')

    def test_report_labels_name_what_they_hold(self):
        self.ok()
        for en, de in [('Tests and checks', 'Tests und Prüfungen'),
                       ('Further sources', 'Weitere Quellen')]:
            self.assertIn('<span data-lang="en">%s</span><span data-lang="de">%s</span>' % (en, de), self.p.page)
        doc = ' '.join((HERE / 'report-sections.md').read_text().split())
        self.assertIn('Found by no other source / Von keiner anderen Quelle gefunden', doc)
        template = (HERE / 'review-report-template.html').read_text()
        self.assertIn('<th>Found by no other source</th>', template)
        self.assertIn('<th>Von keiner anderen Quelle gefunden</th>', template)
        for old in ['What was checked', 'Was geprüft wurde', 'inflators', 'Inflatoren', '>Reference<', '>Only here<', '>Nur hier<', 'The flow']:
            self.assertNotIn(old, self.p.page)

    def test_h2_in_subject_fails(self):
        self.p.frags['subject'] = '<h2>%s</h2>\n%s%s%s%s' % (twin('The MR', 'Der MR', 'span'), subsec('goal'), subsec('approach'), topics_sub(), subsec('flow'))
        self.fails('subject.html: 1 <h2>, needs 0')

    def test_subject_heading_follows_the_subject_type(self):
        for st, en, de in [('branch', 'The branch', 'Der Branch'), ('mr', 'The MR', 'Der MR'), ('pr', 'The PR', 'Der PR'),
                           ('patch', 'The patch', 'Der Patch'), ('files', 'The code', 'Der Code')]:
            with self.subTest(st=st):
                self.p.spec['meta']['subjectType'] = st
                self.p.spec['gitlab'] = st in ('branch', 'mr', 'pr')
                word = {'branch': 'not approved', 'mr': 'not approved', 'pr': 'not approved', 'patch': 'not applicable',
                        'files': 'not yet'}[st]
                self.p.spec['verdict'] = dict(self.p.spec['verdict'], word=word)
                self.p.frags['verdict'] = verdict()
                self.ok()
                self.assertIn('<section id="subject">', self.p.page)
                head = self.p.page.split('<section id="subject">', 1)[1].split('</h2>', 1)[0]
                self.assertIn('<span data-lang="en">%s</span><span data-lang="de">%s</span>' % (en, de), head)

    def test_duplicate_id_fails(self):
        self.p.frags['background'] = subsec('today') + subsec('goal')
        self.fails('id "goal" occurs more than once')

    def test_untagged_prose_fails(self):
        self.p.frags['questions'] = '<p>No open questions.</p>'
        self.fails('text outside a language block')

    def test_diagram_and_code_text_need_no_language(self):
        svg = '<figure><svg viewBox="0 0 10 10"><text x="1" y="5">db-sync</text></svg>%s</figure>' % twin('Cap', 'Bild', 'figcaption')
        self.p.frags['background'] = subsec('today') + svg + '<p><code>npm run x</code></p>'
        self.ok()

    def test_detail_without_citation_fails(self):
        self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='From memory.', more_de='Aus dem Gedächtnis.'))
        self.fails('#today cites no source in the en view')

    def test_german_detail_without_citation_fails(self):
        self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='See <code>src/a.ts:11</code>.', more_de='Siehe den Code.'))
        self.fails('#today cites no source in the de view')

    def test_neutral_citation_counts_for_both_languages(self):
        neutral = disclosure(more_en='Steps.', more_de='Schritte.').replace('<div class="more-body">', '<div class="more-body"><p><code>src/a.ts:11</code></p>', 1)
        self.p.frags['background'] = subsec('today', body=para() + neutral)
        self.ok()

    def test_extensionless_file_line_is_a_citation(self):
        self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='<code>Dockerfile:3</code>', more_de='<code>Dockerfile:3</code>'))
        self.ok()

    def test_host_and_port_is_no_citation(self):
        for text in ['<code>redis:6379</code>', 'localhost:8080', '<code>api.example.com:443</code>']:
            with self.subTest(text=text):
                self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='Connects to %s.' % text,
                                                                                         more_de='Verbindet mit %s.' % text))
                self.fails('#today cites no source in the en view')

    def test_repository_paths_are_citations(self):
        for ref in ['docker/server.Dockerfile:4', '.gitlab-ci.yml:2', 'ci/jenkins/src/debounce.groovy:5',
                    'shared/client/generate.mts:3', 'Dockerfile:3', 'SKILL.md:12']:
            with self.subTest(ref=ref):
                self.assertTrue(assemble.FILE_LINE.search('see %s.' % ref))
        for ref in ['redis:6379', 'api.example.com:443', 'https://example.com/a.ts:1']:
            with self.subTest(ref=ref):
                self.assertFalse(assemble.FILE_LINE.search('see %s.' % ref))

    def test_mr_url_only_for_an_mr(self):
        for st in ['branch', 'pr']:
            with self.subTest(st=st):
                self.p.spec['meta']['subjectType'] = st
                self.p.spec['mrUrl'] = 'https://gitlab.example/g/p/-/merge_requests/1'
                self.fails('mrUrl belongs to a GitLab MR')

    def test_checks_follow_severity_and_depth(self):
        # (depth, proposed, final severity, weakest allowed check): the stronger of what the proposal and the final severity need
        cases = [('standard', 'blocking', 'blocking', 'investigator'),
                 ('standard', 'blocking', 'non-blocking', 'investigator'),
                 ('standard', 'possibly-blocking', 'non-blocking', 'investigator'),
                 ('standard', 'possibly-blocking', 'blocking', 'investigator'),
                 ('standard', 'non-blocking', 'non-blocking', 'batch'),
                 ('standard', 'non-blocking', 'blocking', 'investigator'),  # a batch raised it: its own investigator
                 ('deep', 'non-blocking', 'non-blocking', 'investigator')]
        strengths = ['batch', 'investigator', 'investigator2']
        for depth, proposed, severity, need in cases:
            for check in strengths + ['unchecked']:
                with self.subTest(depth=depth, proposed=proposed, severity=severity, check=check):
                    self.tearDown()
                    self.setUp()
                    self.p.spec['meta']['depth'] = depth
                    kind = 'problem' if severity == 'blocking' else 'improvement'
                    self.p.findings = [finding(severity=severity, kind=kind, proposed=proposed, check=check)]
                    if severity != 'blocking':
                        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
                        self.p.frags['verdict'] = verdict()
                    if check == 'unchecked' or strengths.index(check) >= strengths.index(need):
                        self.ok()
                    else:
                        self.fails("F1: a %s finding proposed %s at %s needs check %s or stronger, or unchecked, not '%s'"
                                   % (severity, proposed, depth, need, check))

    def test_inline_check_is_gone(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit', check='inline')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.fails("F1: check is 'inline' in findings.json")

    def test_proposed_is_required(self):
        for bad in (None, 'Blocker', 'unclear'):
            with self.subTest(proposed=bad):
                self.tearDown()
                self.setUp()
                self.p.findings = [finding(proposed=bad)]
                self.fails('F1: proposed %r is not one of blocking, possibly-blocking, non-blocking' % bad)

    def test_kind_must_be_known(self):
        self.p.findings = [finding(kind='issue')]
        self.fails("F1: kind 'issue' is not one of question, problem, improvement, nit, note")

    def test_unknown_severity_fails(self):
        for bad in ('critical', 'Blocking'):
            with self.subTest(severity=bad):
                self.tearDown()
                self.setUp()
                self.p.findings = [finding(severity=bad)]
                self.fails("F1: severity %r is not one of blocking, non-blocking" % bad)

    def test_some_kinds_are_never_blocking(self):
        for kind in ('improvement', 'nit', 'note'):
            with self.subTest(kind=kind):
                self.tearDown()
                self.setUp()
                self.p.findings = [finding(kind=kind)]
                self.fails('F1: a %s is never a Blocker' % kind)
        for kind in ('problem', 'question'):
            with self.subTest(kind=kind):
                self.tearDown()
                self.setUp()
                self.p.findings = [finding(kind=kind)]
                self.ok()

    def test_every_kind_may_be_non_blocking(self):
        self.p.findings = [finding('F%d' % i, severity='non-blocking', kind=k) for i, k in enumerate(assemble.KINDS, 1)]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.ok()

    def test_order_is_severity_then_kind(self):
        self.p.findings = [finding('F1'), finding('F2', severity='non-blocking', kind='note'),
                           finding('F3', severity='non-blocking', kind='problem')]
        self.fails('within a group blocking before non-blocking, then by kind')
        self.tearDown()
        self.setUp()
        self.p.findings = [finding('F1', kind='problem'), finding('F2', kind='question')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F2']
        self.fails('order must follow the page')
        self.tearDown()
        self.setUp()
        # a question comes before a problem of the same severity
        self.p.findings = [finding('F1', kind='question'), finding('F2', kind='problem')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F2']
        self.ok()

    def test_ids_run_down_the_page_topic_by_topic(self):
        self.p.spec['topics'] = [topic(), topic('T2')]
        self.p.frags['subject'] = subsec('goal') + subsec('approach') + topics_sub(('T1', 'T2')) + subsec('flow')
        self.p.findings = [finding('F1', topic='T2'), finding('F2', topic='T1')]
        self.p.spec['verdict']['openBlockers'] = ['F1', 'F2']
        self.fails('topic groups in the order of topics, cross last')
        self.p.findings = [finding('F1', topic='cross'), finding('F2', topic='T2')]
        self.fails('topic groups in the order of topics, cross last')
        # a non-blocking finding of T1 comes before a Blocker of T2 and one of cross
        self.p.findings = [finding('F1', severity='non-blocking', kind='nit'), finding('F2', topic='T2'),
                           finding('F3', topic='cross')]
        self.p.spec['verdict']['openBlockers'] = ['F2', 'F3']
        self.ok()

    def test_suggestion_line_only_in_a_problem_or_an_improvement(self):
        self.p.findings = [finding(severity='non-blocking', kind='note')]
        self.p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.fails('F1: English GitLab text at src/a.ts:11 has "Suggestion:", which only a problem or an improvement has')

    def test_comment_text_carries_no_prefix(self):
        for en in ('**Nit:** Rename `x`.', '**issue (blocking):** `x` resets the counter.'):
            with self.subTest(en=en):
                self.tearDown()
                self.setUp()
                self.p.cards = [card(self.p.findings[0], [comment(en=en, de='`x` setzt den Zähler zurück.')])]
                self.fails('F1: English GitLab text at src/a.ts:11 starts with a prefix')

    def test_comment_text_with_a_plain_preset_prefix_fails(self):
        for en in ('Nit: Rename `x`.', 'Optional: Rename `x`.', 'FYI: `x` is renamed.'):
            with self.subTest(en=en):
                self.tearDown()
                self.setUp()
                self.p.cards = [card(self.p.findings[0], [comment(en=en, de='`x` setzt den Zähler zurück.')])]
                self.fails('F1: English GitLab text at src/a.ts:11 starts with a prefix')

    def test_finding_without_check_key_fails_without_traceback(self):
        self.p.findings = [finding()]
        del self.p.findings[0]['check']
        self.fails("F1: check is None in findings.json")
        self.assertNotIn('Traceback', self.p.out)

    def test_unchecked_is_a_final_check_value(self):
        self.p.findings = [finding(check='unchecked')]
        self.ok()
        self.p.findings = [finding(check='failed')]
        self.fails("check is 'failed' in findings.json (must be batch, investigator, investigator2, unchecked)")

    def test_void_element_twins_need_no_text(self):
        self.p.frags['questions'] = twin('<p>Good.</p>', '<p>Gut.</p>') + '<img data-lang="en" alt="" src="#a"><img data-lang="de" alt="" src="#b">'
        self.ok()

    def test_data_payload_has_one_finding_per_line(self):
        self.p.findings = [finding('F1'), finding('F2')]
        self.p.spec['verdict'] = {'word': 'not approved', 'openBlockers': ['F1', 'F2']}
        self.ok()
        payload = self.p.page.split('var findings = ', 1)[1].split(';\n', 1)[0]
        self.assertEqual(payload.count('\n'), 3)
        self.assertEqual([f['id'] for f in json.loads(payload)], ['F1', 'F2'])

    def test_single_quoted_duplicate_id_fails(self):
        self.p.frags['questions'] = twin("<p id='goal'>x</p>", '<p>x</p>')
        self.fails('id "goal" occurs more than once')

    def test_detail_with_cite_passes(self):
        self.p.frags['background'] = subsec('today', body=para() + disclosure(more_en='See <cite>RFC 3339</cite>.', more_de='Siehe <cite>RFC 3339</cite>.'))
        self.ok()

    def test_fragment_quoting_a_slot_marker_survives(self):
        self.p.frags['questions'] = twin('<p>The marker <code>/* slot:data */</code> and <code>&lt;!-- slot:good --&gt;</code>.</p>',
                                    '<p>Der Marker <code>/* slot:data */</code> und <code>&lt;!-- slot:good --&gt;</code>.</p>')
        self.ok()
        self.assertIn('<code>/* slot:data */</code>', self.p.page)

    def test_quoted_markup_is_no_language_block_or_id(self):
        # quoted in a code sample or an attribute value, markup is text: it counts as no block and no id
        self.p.frags['questions'] = twin('<p>Each block is <code>&lt;div data-lang="en" id="goal"&gt;</code>.</p>',
                                    '<p>Jeder Block ist <code>&lt;div data-lang="en" id="goal"&gt;</code>.</p>')
        self.p.frags['glossary'] = twin('<dl><dt title=\'data-lang="en" id="today"\'>A</dt><dd>B</dd></dl>', '<dl><dt>A</dt><dd>B</dd></dl>')
        self.ok()

    def test_untranslated_twin_fails(self):
        self.p.frags['questions'] = twin('<p>No open questions remain.</p>', '<p>No open questions remain.</p>')
        self.fails('questions.html: the German twin of an English <div> is the English text')

    def test_identical_twin_of_code_and_names_passes(self):
        for en in ['GitLab CI <code>npm run test --watch</code> src/a.ts:12', 'Keycloak Token Exchange', 'Docker Compose Nginx Redis']:
            with self.subTest(en=en):
                self.p.frags['questions'] = twin('<p>%s</p>' % en, '<p>%s</p>' % en)
                self.ok()

    def test_untranslated_card_field_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['parts']['example']['text'] = ['The loop never ends.', 'The loop never ends.']
        self.fails('F1: the German parts.example.text is the English text')
        self.p.cards[0]['parts']['example']['text'] = ['Card example.', 'Karte example.']
        self.p.cards[0]['parts']['effort']['more'] = ['Increment the counter once.', 'Increment the counter once.']
        self.fails('F1: the German parts.effort.more is the English text')
        self.p.cards[0]['parts']['effort']['more'] = None
        self.p.cards[0]['gitlab'] = [comment(de=comment()['text'][0])]
        self.fails('F1: the German GitLab text at src/a.ts:11 is the English text')

    def test_inline_scripts_must_parse(self):
        bad = Path(self.p.sp, 'template.html')
        bad.write_text(assemble.TEMPLATE.read_text().replace('var state = {', 'var state = {{', 1))
        self.p.run()  # writes the report directory
        out = subprocess.run([sys.executable, '-c', 'import sys, assemble; from pathlib import Path; '
                              'assemble.TEMPLATE = Path(sys.argv[1]); sys.argv = ["assemble.py", sys.argv[2]]; sys.exit(assemble.main())',
                              str(bad), str(self.p.dir)], capture_output=True, text=True, cwd=str(HERE))
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('inline scripts do not parse', out.stdout)

    def test_data_json_not_an_array_fails(self):
        self.p.data = '{"id": "F1"}'
        self.fails('data.json must be an array')

    def test_missing_data_json_fails(self):
        self.p.run()
        (self.p.dir / 'data.json').unlink()
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('missing data.json', out.stdout)

    def test_missing_fragment_fails(self):
        self.p.run()
        (self.p.dir / 'good.html').unlink()
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('missing fragment good.html', out.stdout)

    def test_ids_must_increase_after_publish(self):
        self.p.findings = [finding('F2'), finding('F1')]
        self.p.spec['verdict']['openBlockers'] = ['F2', 'F1']
        self.p.spec['meta']['published'] = True
        self.fails('increasing in list order')

    def with_template(self, change):
        bad = Path(self.p.sp, 'template.html')
        bad.write_text(change(assemble.TEMPLATE.read_text()))
        self.p.run()
        out = subprocess.run([sys.executable, '-c', 'import sys, assemble; from pathlib import Path; '
                              'assemble.TEMPLATE = Path(sys.argv[1]); sys.argv = ["assemble.py", sys.argv[2]]; sys.exit(assemble.main())',
                              str(bad), str(self.p.dir)], capture_output=True, text=True, cwd=str(HERE))
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        return out.stdout

    def test_unfilled_placeholder_fails(self):
        self.assertIn('placeholder left unfilled: {{nobody}}', self.with_template(lambda t: t.replace('</footer>', '{{nobody}}</footer>', 1)))

    def test_slot_twice_in_template_fails(self):
        self.assertIn('slot good found 2 times', self.with_template(
            lambda t: t.replace('</footer>', '<!-- slot:good --><!-- /slot:good --></footer>', 1)))

    def test_unknown_modes_print_usage(self):
        # --scan and --mask are gone with the masking: secrets live in the secret files, which never reach a review;
        # --check-page moved to qubit-explanation-page/page_check.py
        for mode in ['--scan', '--mask', '--check-page', '--unknown']:
            out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), mode], capture_output=True, text=True)
            self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
            self.assertIn('Usage', out.stdout)

    # active content: what the browser runs, not what a lenient parse sees
    def test_duplicate_attribute_fails(self):
        for frag in ['<a href="javascript:alert(1)" href="#goal">x</a>', '<p class="a" class="b">x</p>']:
            with self.subTest(frag=frag):
                self.p.frags['questions'] = twin(frag, '<p>x</p>')
                self.fails('duplicate attribute')

    def test_svg_animation_fails(self):
        for tag in ['set', 'animate', 'animateMotion', 'animateTransform']:
            with self.subTest(tag=tag):
                self.p.frags['questions'] = twin('<svg><%s attributeName="href" to="javascript:alert(1)"/></svg><p>x</p>' % tag, '<p>x</p>')
                self.fails('active content')

    def test_external_resource_fails(self):
        for frag in ['<svg><image href="https://e.example/x.png"/></svg>', '<svg><use xlink:href="https://e.example/s.svg#a"/></svg>',
                     '<svg><use href="//e.example/s.svg#a"/></svg>', '<video poster="https://e.example/p.png"></video>',
                     '<table><tr><td background="https://e.example/b.png">x</td></tr></table>',
                     '<img srcset="a.png 1x, https://e.example/b.png 2x">', '<div data="https://e.example/x">x</div>']:
            with self.subTest(frag=frag):
                self.p.frags['questions'] = twin(frag + '<p>x</p>', '<p>x</p>')
                self.fails('active content')

    def test_link_to_an_outside_page_passes(self):
        self.p.frags['questions'] = twin('<p><a href="https://example.org/doc">doc</a></p>', '<p><a href="https://example.org/doc">Doku</a></p>')
        self.ok()

    def test_attribute_without_value_does_not_crash(self):
        self.p.frags['questions'] = twin('<p class>x</p>', '<p class>x</p>')
        self.ok()
        assemble.check_structure('background', assemble.parse_html('<div id="today" class><p>x</p></div>'))

    # the TOC lists exactly the subsections the CSS counter numbers
    def test_subsec_without_id_fails(self):
        self.p.frags['background'] = subsec('today') + '<div class="subsec">\n<h3>%s</h3>\n%s</div>\n' % (twin('Y', 'Y', 'span'), text_body())
        self.fails('a .subsec without an id')

    def test_subsec_not_led_by_h3_fails(self):
        self.p.frags['background'] = subsec('today') + '<div id="basics-y" class="subsec">%s<h3>%s</h3>\n%s</div>\n' % (
            twin('<p>Intro.</p>', '<p>Einleitung.</p>'), twin('Y', 'Y', 'span'), text_body())
        self.fails('#basics-y does not start with its <h3>')

    def test_toc_lists_h3_with_attributes_after_a_comment(self):
        self.p.frags['background'] = subsec('today') + '<div id="basics-y" class="subsec">\n<!-- note -->\n<h3 id="h-y">%s</h3>\n%s</div>\n' % (
            twin('Y', 'Y', 'span'), text_body())
        self.ok()
        self.assertIn('href="#basics-y"', self.p.page)

    def test_file_anchor_outside_the_diff_fails(self):
        self.p.cards = [card(self.p.findings[0], [comment(path='src/other.ts', startLine=None, anchor='file')])]
        self.fails('file anchor src/other.ts is not in the diff')

    def test_file_anchor_on_a_file_without_hunks_passes(self):
        rename = 'diff --git a/old.ts b/new.ts\nsimilarity index 100%\nrename from old.ts\nrename to new.ts\n'
        binary = 'diff --git a/img.png b/img.png\nindex 1..2 100644\nBinary files a/img.png and b/img.png differ\n'
        mode = 'diff --git a/run.sh b/run.sh\nold mode 100644\nnew mode 100755\n'
        quoted = 'diff --git "a/\\303\\244 b.png" "b/\\303\\244 b.png"\nBinary files differ\n'
        copy = 'diff --git a/src.ts b/dst.ts\nsimilarity index 100%\ncopy from src.ts\ncopy to dst.ts\n'
        spaced = ('diff --git a/x b/y.bin b/x b/y.bin\nBinary files a/x b/y.bin and b/x b/y.bin differ\n'
                  'diff --git a/m b/n.sh b/m b/n.sh\nold mode 100644\nnew mode 100755\n')
        for diff, at in [(rename, 'new.ts'), (copy, 'dst.ts'), (binary, 'img.png'), (mode, 'run.sh'),
                         (DIFF + binary + mode, 'run.sh'), (DIFF + quoted, 'ä b.png'), (spaced, 'x b/y.bin'), (spaced, 'm b/n.sh')]:
            with self.subTest(diff=diff[:40], at=at):
                (self.p.sp / 'inputs' / 'change.diff').write_text(diff)
                self.p.cards = [card(self.p.findings[0], [comment(path=at, startLine=None, anchor='file')])]
                self.ok()
        # the old side of a rename and a copy source are no changed files of the subject
        for diff, at in [(rename + binary + mode, 'other.ts'), (DIFF + binary, 'other.ts'), (rename, 'old.ts'), (copy, 'src.ts'),
                         (spaced, 'x'), (spaced, 'm')]:
            with self.subTest(diff=diff[:40], at=at):
                (self.p.sp / 'inputs' / 'change.diff').write_text(diff)
                self.p.cards = [card(self.p.findings[0], [comment(path=at, startLine=None, anchor='file')])]
                self.fails('file anchor %s is not in the diff' % at)
        (self.p.sp / 'inputs' / 'change.diff').write_text(DIFF + binary)
        self.p.cards = [card(self.p.findings[0], [comment(path='img.png', startLine=3)])]
        self.fails('outside the diff hunks')

    def test_missing_node_is_one_failure_line(self):
        self.ok()
        with tempfile.TemporaryDirectory() as empty:
            out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True,
                                 env={'PATH': empty})
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('- node not found: inline scripts not checked', out.stdout)
        self.assertNotIn('Traceback', out.stdout + out.stderr)

    def test_toc_lists_every_subsection_once(self):
        self.p.frags['background'] = (subsec('today') + "<div id='basics.y' class='subsec'>\n<h3>%s</h3>\n%s</div>\n" % (twin('Y', 'Y', 'span'), text_body())
                                      + '<div class = "subsec" id = "basics-w">\n<h3>%s</h3>\n%s</div>\n' % (twin('W', 'W', 'span'), text_body()))
        self.ok()
        toc = self.p.page[self.p.page.index('<nav class="toc"'):self.p.page.index('</nav>')]
        self.assertEqual(re.findall(r'href="#([^"]+)"', toc),
                         ['overview', 'background', 'today', 'basics.y', 'basics-w', 'subject', 'goal', 'approach', 'topics', 'flow', 'assessment', 'manual', 'findings', 'topic-T1',
                          'questions', 'good', 'gitlab', 'evidence', 'checks', 'method', 'glossary'])
        self.assertIn('<a href="#basics.y"><span data-lang="en">Y</span>', toc)

    def test_more_forbidden_words_fail(self):
        for en in ['Your change resets `x`. It loops.\n\nSuggestion: fix `x`.', 'Our check misses `x`. It loops.\n\nSuggestion: fix `x`.',
                   'This breaks `x` for us. It loops.\n\nSuggestion: fix `x`.', "Let's bound `x`. It loops.\n\nSuggestion: fix `x`.",
                   'The fix is yours. It loops.\n\nSuggestion: fix `x`.']:
            with self.subTest(en=en):
                self.p.cards = [card(self.p.findings[0], [comment(en=en)])]
                self.fails('addresses a person')
        for de in ['Der Wert in Ihrem Formular fehlt.', 'Das zeigt Ihnen den Fehler.', 'Ihnen fehlt der Wert.',
                   'Das ändert Ihre Daten.', 'Deine Prüfung fehlt.', 'Das betrifft unsere Daten.',
                   'Dein Code setzt `x` zurück.', 'Das betrifft dich.', 'Das gilt für euch.', 'Eure Prüfung fehlt.',
                   'Unser Test fehlt.', 'Das hilft uns nicht.', 'Das zeigt dir den Fehler.']:
            with self.subTest(de=de):
                self.p.cards = [card(self.p.findings[0], [comment(de=de)])]
                self.fails('addresses a person')

    def test_ordinary_words_near_forbidden_ones_pass(self):
        cases = [('The US region times out.\n\nThe user waits.\n\nSuggestion: retry `x`.', 'Die Queue hält an.\n\nDie Funktion `f` liefert ihr Ergebnis zu spät.\n\nVorschlag: `x` erhöhen.'),
                 ('The status stays open.\n\nIt loops.\n\nSuggestion: close it.', 'Die Queue hält an.\n\nDer Euro-Betrag wird gerundet. Die Summe stimmt nicht.\n\nVorschlag: `x` erhöhen.'),
                 ('`f` throws.\n\nIt returns null.\n\nSuggestion: catch it.', 'Die Queue hält an.\n\nSie gibt `null` zurück. Die Liste bleibt leer.\n\nVorschlag: `x` erhöhen.'),
                 ('Requests to the us-east-1 region time out.\n\nThey fail.\n\nSuggestion: retry `x`.', 'Die Queue hält an.\n\nDie Deinstallation entfernt den Dienst nicht.\n\nVorschlag: `x` erhöhen.'),
                 ('The us2 shard stays stale.\n\nIt drifts.\n\nSuggestion: resync `x`.', 'Die Queue hält an.\n\nDer Dienst wird deinitialisiert. Er bleibt stehen.\n\nVorschlag: `x` erhöhen.'),
                 ('`f` throws.\n\nIt returns null.\n\nSuggestion: catch it.', 'Die Queue hält an.\n\nDas Objekt ist unserialisierbar.\n\nVorschlag: `x` erhöhen.'),
                 ('`f` throws.\n\nIt returns null.\n\nSuggestion: catch it.', 'Die Queue hält an.\n\nDie Funktion endet. Ihr Rückgabewert fehlt.\n\nVorschlag: `x` erhöhen.'),
                 ('`f` throws.\n\nIt returns null.\n\nSuggestion: catch it.', 'Die Queue hält an.\n\nIhre Länge wird nicht geprüft.\n\nVorschlag: `x` erhöhen.')]
        for en, de in cases:
            with self.subTest(en=en):
                self.p.cards = [card(self.p.findings[0], [comment(en=en, de=de)])]
                self.ok()

    def test_reserved_ids_fail(self):
        base = dict(self.p.frags)
        for name, frag in [('background', subsec('today') + subsec('F1')), ('questions', twin('<p id="glc-F1">x</p>', '<p>x</p>'))]:
            with self.subTest(frag=frag[:40]):
                self.p.frags = dict(base, **{name: frag})
                self.fails('reserved for the cards and the GitLab list')

    def test_template_and_skeleton_declare_utf8_first(self):
        for path in [assemble.TEMPLATE, HERE.parent / 'qubit-explanation-page' / 'page-skeleton.html']:
            with self.subTest(path=path.name):
                self.assertTrue(path.read_text().startswith('<meta charset="utf-8">\n<title>'))

    def test_missing_findings_json_fails_without_traceback(self):
        self.p.run()
        (self.p.dir / 'findings.json').unlink()
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('missing findings.json', out.stdout)
        self.assertNotIn('Traceback', out.stdout + out.stderr)

    def test_malformed_findings_json_fails_without_echo(self):
        self.p.run()
        (self.p.dir / 'findings.json').write_text('{"meta": {"pw": "Xk9fakevalue123" oops}')
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('findings.json is not valid JSON at line 1', out.stdout)
        self.assertNotIn('Traceback', out.stdout + out.stderr)
        self.assertNotIn('Xk9fakevalue123', out.stdout + out.stderr)

    def test_finding_without_id_sev_aspect_or_package_fails_without_traceback(self):
        for k in ['id', 'severity', 'aspect', 'package']:
            with self.subTest(k=k):
                self.p.findings = [finding()]
                self.p.cards = [card(self.p.findings[0], [comment()])]
                del self.p.findings[0][k]
                self.fails('finding 1 in findings.json lacks %s' % k)
                self.assertNotIn('Traceback', self.p.out)

    def test_mr_url_must_be_https(self):
        self.p.spec['meta']['subjectType'] = 'mr'
        for url in ['javascript:alert(1)', 'http://gitlab.example/g/p/-/merge_requests/1', 'gitlab.example/mr/1']:
            with self.subTest(url=url):
                self.p.spec['mrUrl'] = url
                self.fails('mrUrl must start with https://')
        self.p.spec['mrUrl'] = 'https://gitlab.example/g/p/-/merge_requests/1'
        self.ok()

    # the MR's head at publish time
    def test_moved_head_shows_both_shas_in_the_state_row(self):
        self.p.spec['meta'].update(state='abc1234def', headAtPublish='0f9e8d7c6b')
        self.ok()
        m = re.search(r'<dd>abc1234def(.*?)</dd>', self.p.page, re.S)
        self.assertIsNotNone(m, 'state row missing')
        self.assertIn('class="moved"', m.group(1))
        self.assertIn('0f9e8d7c6b', m.group(1))
        self.assertIn('data-lang="de"', m.group(1))

    def test_unmoved_or_unknown_head_shows_no_note(self):
        for head in ['abc1234def0123', 'abc1234', None]:
            with self.subTest(head=head):
                self.p.spec['meta']['state'] = 'abc1234def'
                self.p.spec['meta'].pop('headAtPublish', None)
                if head:
                    self.p.spec['meta']['headAtPublish'] = head
                self.ok()
                self.assertNotIn('class="moved"', self.p.page)

    def test_head_at_publish_needs_shas_on_both_sides(self):
        for state, head, text in [('abc1234def', 'main', 'meta.headAtPublish must be a commit sha'),
                                  ('local files', 'abc1234def', 'meta.headAtPublish needs the reviewed sha in meta.state')]:
            with self.subTest(head=head):
                self.p.spec['meta'].update(state=state, headAtPublish=head)
                self.fails(text)

    # the effort line above the sources table in 4.2
    EFFORT = {'review': {'started': '2026-10-21T17:22:11Z', 'ended': '2026-10-21T17:51:46Z',
                         'runs': {'reviewers': {'Claude': 7, 'Codex': 2, 'Gemini': 2}, 'investigators': {'Claude': 15}}},
              'report': {'started': '2026-10-21T17:51:50Z', 'ended': '2026-10-21T19:09:28Z', 'runs': {'writers': {'Claude': 3}}}}

    def effort_text(self):
        m = re.search(r'<p class="effort">(.*?)</p>', self.p.page, re.S)
        self.assertIsNotNone(m, 'effort line missing')
        return m.group(1)

    def test_effort_line_shows_both_phases_in_both_languages(self):
        self.p.spec['meta']['effort'] = json.loads(json.dumps(self.EFFORT))
        self.ok()
        line = self.effort_text()
        self.assertIn('<span data-lang="en">Review, 30 min: 11 reviewers (7 Claude, 2 Codex, 2 Gemini) and 15 investigators '
                      '(Claude).<br>Report, 1 h 18 min: 3 writers (Claude).</span>', line)
        self.assertIn('<span data-lang="de">Review, 30 Min.: 11 Reviewer (7 Claude, 2 Codex, 2 Gemini) und 15 Prüfer '
                      '(Claude).<br>Bericht, 1 Std. 18 Min.: 3 Schreiber (Claude).</span>', line)

    def test_effort_roles_follow_the_fixed_order(self):
        effort = json.loads(json.dumps(self.EFFORT))
        effort['review']['runs'] = {'investigators': {'Claude': 9}, 'raters': {'Codex': 1}, 'reviewers': {'Claude': 8}}
        self.p.spec['meta']['effort'] = effort
        self.ok()
        self.assertIn('Review, 30 min: 8 reviewers (Claude), 1 severity rater (Codex) and 9 investigators (Claude).',
                      self.effort_text())

    def test_run_without_effort_fails(self):
        del self.p.spec['meta']['effort']
        self.fails('meta.effort must be an object with review and report')

    def test_method_names_codex_and_gemini_never_foreign(self):
        for en, de in [('Two foreign runs.', 'Zwei Läufe.'), ('Two runs.', 'Zwei Fremdläufe.')]:
            with self.subTest(en=en):
                self.p.frags['method'] = twin('<p>%s</p>' % en, '<p>%s</p>' % de)
                self.fails('method.html says "foreign"')
        self.p.frags['method'] = twin('<p>Extra runs by Codex and Gemini.</p>', '<p>Zusatzläufe von Codex und Gemini.</p>')
        self.ok()

    def test_broken_effort_fails(self):
        cases = [(lambda e: e.pop('report'), 'meta.effort.report missing'),
                 (lambda e: e['review'].update(started='2026-10-21T17:22:11'), 'ISO 8601 times with a time zone'),
                 (lambda e: e['review'].update(ended='2026-10-21T17:00:00Z'), 'meta.effort.review ends before it starts'),
                 (lambda e: e['report'].update(runs={}), 'meta.effort.report.runs must map'),
                 (lambda e: e['report'].update(runs={'writers': {'Claude': True}}), 'meta.effort.report.runs must map'),
                 (lambda e: e['report'].update(runs={'Claude': 3}), 'meta.effort.report.runs must map'),
                 (lambda e: e['report'].update(runs={'writers': {}}), 'meta.effort.report.runs must map')]
        for change, text in cases:
            with self.subTest(text=text):
                effort = json.loads(json.dumps(self.EFFORT))
                change(effort)
                self.p.spec['meta']['effort'] = effort
                self.fails(text)

    def test_findings_json_without_findings_array_fails(self):
        self.p.run()
        (self.p.dir / 'findings.json').write_text('{"meta": {}}')
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), str(self.p.dir)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('findings.json must be an object with a findings array', out.stdout)

    # subject type: fixed template wording follows it
    def test_default_subject_type_is_branch(self):
        self.ok()
        self.assertIn('what to do in this branch', self.p.page)
        self.assertIn('holds the merge', self.p.page)

    def test_files_subject_wording_and_no_gitlab_line(self):
        self.p.findings = [finding(severity='non-blocking', kind='nit')]
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.spec['verdict'] = {'word': 'fit for use', 'openBlockers': []}
        self.p.frags['verdict'] = verdict()
        self.ok()
        self.assertIn('what to do in these files', self.p.page)
        self.assertNotIn('what to do in this MR', self.p.page)
        self.assertNotIn('holds the merge', self.p.page)
        self.assertIn('No GitLab comments for this subject type.', self.p.page)
        self.assertIn('Keine GitLab-Kommentare für diese Art von Gegenstand.', self.p.page)
        self.assertNotIn('No comment matches this selection.', self.p.page)

    def test_pr_subject_type(self):
        self.p.spec['meta']['subjectType'] = 'pr'
        self.ok()
        self.assertIn('what to do in this PR', self.p.page)
        self.assertIn('was in diesem PR zu tun ist', self.p.page)
        self.assertIn('holds the merge', self.p.page)

    def test_unknown_subject_type_fails(self):
        self.p.spec['meta']['subjectType'] = 'pull request'
        self.fails("meta.subjectType 'pull request' is not one of")

    def test_verdict_word_must_fit_the_subject_type(self):
        self.p.spec['meta']['subjectType'] = 'patch'
        self.fails("verdict 'not approved' does not fit subjectType 'patch'")

    # untested paths
    def test_unknown_or_missing_verdict_word_fails(self):
        self.p.spec['verdict']['word'] = 'maybe'
        self.fails("verdict word 'maybe' is not one of")
        del self.p.spec['verdict']['word']
        self.fails("verdict word '' is not one of")

    def test_card_parts_must_be_pairs(self):
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.p.cards[0]['t'] = ['Only English.']
        self.fails('F1: t is not a complete [en, de] pair')
        for k in [k for k in CARD_PARTS if k != 'comment']:  # the comment's text: test_comment_text_only_without_gitlab
            with self.subTest(k=k):
                self.p.cards = [card(self.p.findings[0], [comment()])]
                self.p.cards[0]['parts'][k]['text'] = ['Only English.']
                self.fails('F1: parts.%s.text is not a complete [en, de] pair' % k)

    def test_data_slot_twice_in_template_fails(self):
        self.assertIn('data slot found 2 times', self.with_template(lambda t: t.replace('/* /slot:data */', '/* /slot:data */\n/* slot:data */ /* /slot:data */', 1)))

    def test_pending_check_fails(self):
        self.p.findings = [finding(check='pending')]
        self.fails("check is 'pending'")


def triggers(n):
    return [{'trigger': 'Case %d.' % i, 'wrong': 'Wrong result %d.' % i} for i in range(1, n + 1)]


def trigger_more(n, lead='The counter is a difference of events.', item='Case %d goes wrong.'):
    return lead + '\n\n' + '\n'.join('- ' + item % i for i in range(1, n + 1))


def trigger_comment(n_en, n_de=None, item_en='The server is down and the loop never ends.'):
    n_de = n_en if n_de is None else n_de
    en = '`x` resets the counter in several cases:\n\n' + '\n'.join('- ' + item_en for _ in range(n_en)) + '\n\nSuggestion: increment `x`.'
    de = ('`x` setzt den Zähler in mehreren Fällen zurück:\n\n' + '\n'.join('- Der Server ist weg und die Schleife endet nie.' for _ in range(n_de))
          + '\n\nVorschlag: `x` erhöhen.')
    return comment(en=en, de=de)


def without_cc(text):
    """The text without the `### conventional-comments` subsection, the one place the old labels belong."""
    if '### conventional-comments' not in text:
        return text
    head, rest = text.split('### conventional-comments', 1)
    return head + rest[rest.index('\n## '):] if '\n## ' in rest else head


class ConventionTest(unittest.TestCase):
    """The comment convention is a preset in comment-conventions/: the shipped presets are usable, a broken one fails
    naming the problem, and the report check and the page follow meta.commentConvention; the kind table in
    report-sections.md and the legend texts cover the same kinds."""

    PRESET = {'label': 'Test', 'source': 'https://example.com/c',
              'prefix': {'blocking': {'problem': None, 'question': None},
                         'non-blocking': {'problem': 'Optional', 'question': 'Optional', 'improvement': 'Optional',
                                          'nit': 'Nit', 'note': 'FYI'}},
              'legend': {'': ['blocks', 'blockiert'], 'Optional': ['optional', 'optional'], 'Nit': ['nit', 'Nit'],
                         'FYI': ['info', 'Info']}}

    def errors_of(self, mutate=None, raw=None):
        """convention_errors of a preset written to a temporary copy of the folder."""
        preset = json.loads(json.dumps(self.PRESET))
        if mutate:
            mutate(preset)
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'x.json').write_text(raw if raw is not None else json.dumps(preset))
            old, assemble.CONVENTIONS_DIR = assemble.CONVENTIONS_DIR, Path(tmp)
            try:
                return assemble.convention_errors('x')
            finally:
                assemble.CONVENTIONS_DIR = old

    def test_every_shipped_preset_is_usable(self):
        for path in sorted((HERE / 'comment-conventions').glob('*.json')):
            self.assertEqual(assemble.convention_errors(path.stem), [], path.name)

    def test_shipped_presets_match_the_spec_tables(self):
        google = {'blocking': {'problem': None, 'question': None},
                  'non-blocking': {'problem': 'Optional', 'question': 'Optional', 'improvement': 'Optional',
                                   'nit': 'Nit', 'note': 'FYI'}}
        conventional = {'blocking': {'problem': 'issue (blocking)', 'question': 'question (blocking)'},
                        'non-blocking': {'problem': 'issue (non-blocking)', 'question': 'question (non-blocking)',
                                         'improvement': 'suggestion (non-blocking)', 'nit': 'nitpick (non-blocking)',
                                         'note': 'note (non-blocking)'}}
        for name, label, source, table in (
                ('google', 'Google', 'https://google.github.io/eng-practices/review/reviewer/comments.html', google),
                ('conventional-comments', 'Conventional Comments', 'https://conventionalcomments.org', conventional)):
            with self.subTest(name=name):
                preset = assemble.load_convention(name)
                self.assertEqual(preset['prefix'], table)
                self.assertEqual((preset['label'], preset['source']), (label, source))

    def test_null_convention_is_the_default(self):
        self.assertEqual(assemble.convention_name({'meta': {'commentConvention': None}}), 'google')
        self.assertEqual(assemble.convention_name({'meta': {}}), 'google')

    def test_presets_shipped(self):
        names = sorted(p.stem for p in (HERE / 'comment-conventions').glob('*.json'))
        self.assertEqual(names, ['conventional-comments', 'google'])
        self.assertEqual(assemble.DEFAULT_CONVENTION, 'google')

    def test_a_usable_preset_has_no_errors(self):
        self.assertEqual(self.errors_of(), [])

    def test_missing_pair_is_named(self):
        self.assertEqual(self.errors_of(lambda p: p['prefix']['non-blocking'].pop('note')),
                         ['non-blocking note has no prefix entry'])

    def test_extra_pair_is_named(self):
        self.assertEqual(self.errors_of(lambda p: p['prefix']['blocking'].update(nit='Nit!')),
                         ['blocking nit is not an allowed pair'])

    def test_equal_blocking_and_non_blocking_prefix_fails(self):
        def both_none(p):
            p['prefix']['non-blocking']['nit'] = None
        self.assertEqual(self.errors_of(both_none), ['the blocking prefix null is also a non-blocking one'])

    def test_equal_string_prefix_fails(self):
        def same(p):
            p['prefix']['blocking']['problem'] = 'Optional'
        self.assertEqual(self.errors_of(same), ["the blocking prefix 'Optional' is also a non-blocking one"])

    def test_prefix_with_star_or_colon_is_quoted(self):
        for bad in ('Nit*', 'Nit:', '', 5):
            with self.subTest(bad=bad):
                errs = self.errors_of(lambda p: p['prefix']['non-blocking'].update(nit=bad))
                self.assertEqual(len(errs), 1, errs)
                self.assertIn(repr(bad), errs[0])

    def test_every_mark_in_use_has_a_meaning(self):
        """The review summary explains each mark it shows, so a preset names the meaning of every prefix in use,
        the missing one ("" for none) included."""
        self.assertEqual(self.errors_of(lambda p: p['legend'].pop('Nit')), ["legend 'Nit' needs its meaning as [en, de]"])
        self.assertEqual(self.errors_of(lambda p: p['legend'].update({'': ['only en']})),
                         ["legend '' needs its meaning as [en, de]"])
        self.assertEqual(len(self.errors_of(lambda p: p.pop('legend'))), 1)

    def test_unparsable_or_incomplete_file_is_one_error(self):
        self.assertEqual(len(self.errors_of(raw='{nope')), 1)
        for key in ('label', 'source', 'prefix'):
            with self.subTest(key=key):
                self.assertEqual(len(self.errors_of(lambda p: p.pop(key))), 1)
        self.assertEqual(len(self.errors_of(lambda p: p.update(source='http://x'))), 1)

    def test_name_and_missing_file(self):
        self.assertEqual(assemble.convention_errors('../x'), ['not a preset name'])
        self.assertEqual(assemble.convention_errors('nope'), ['no comment-conventions/nope.json'])

    def run_report(self, convention=None, files=False):
        p = Report()
        if convention is not None:
            p.spec['meta']['commentConvention'] = convention
        if files:
            p.spec['meta']['subjectType'] = 'files'
            del p.spec['gitlab']
            p.spec['verdict'] = {'word': 'not yet', 'openBlockers': ['F1']}
        rc = p.run()
        self.addCleanup(p.tmp.cleanup)
        return p, rc

    def test_unknown_or_path_convention_fails_without_traceback(self):
        for name, msg in (('../x', "commentConvention '../x': not a preset name"),
                          ('nope', "commentConvention 'nope': no comment-conventions/nope.json")):
            with self.subTest(name=name):
                p, rc = self.run_report(name)
                self.assertEqual(rc, 1, p.out)
                self.assertIn(msg, p.out)
                self.assertNotIn('Traceback', p.out)

    def test_page_names_the_convention_with_its_source(self):
        p, rc = self.run_report()
        self.assertEqual(rc, 0, p.out)
        self.assertIn('Comment convention</span>', p.page)
        self.assertIn('Kommentarkonvention</span>', p.page)
        self.assertIn('<a href="https://google.github.io/eng-practices/review/reviewer/comments.html" '
                      'target="_blank" rel="noopener noreferrer">Google</a>', p.page)
        p, rc = self.run_report('conventional-comments')
        self.assertEqual(rc, 0, p.out)
        self.assertIn('href="https://conventionalcomments.org"', p.page)
        self.assertIn('>Conventional Comments</a>', p.page)

    def test_code_files_subject_needs_no_convention(self):
        p, rc = self.run_report('nope', files=True)
        self.assertEqual(rc, 0, p.out)
        self.assertNotIn('Comment convention', p.page)
        self.assertNotIn('Kommentarkonvention', p.page)

    def test_kind_table_and_legend_cover_the_kinds(self):
        text = (HERE / 'report-sections.md').read_text()
        rows = re.findall(r'^\| `([\w-]+)` \| .* \| (either|non-blocking) \|$', text, re.M)
        self.assertEqual([k for k, _ in rows], assemble.KINDS)
        self.assertEqual(sorted(k for k, severity in rows if severity == 'non-blocking'), sorted(assemble.NON_BLOCKING_KINDS))
        self.assertEqual(list(assemble.KIND_TEXT), assemble.KINDS)
        # every legend text names the severities its kind allows, as the table's Severity column says
        for k in assemble.KINDS:
            en, de = assemble.KIND_TEXT[k]
            never = k in assemble.NON_BLOCKING_KINDS
            self.assertEqual(['Never a Blocker' in en, 'Nie ein Blocker' in de], [never, never], k)
            self.assertEqual(['Blocker' in en, 'Blocker' in de], [True, True], k)
        self.assertEqual(list(assemble.KIND_LABELS), assemble.KINDS)
        self.assertEqual(list(assemble.SEVERITY_LABELS), assemble.SEVERITIES)
        page = (HERE / 'review-report-template.html').read_text()
        rank = re.search(r'var KIND_RANK = \{([^}]*)\};', page).group(1)
        self.assertEqual(re.findall(r'([\w-]+): \d+', rank), assemble.KINDS)

    def test_gitlab_comments_names_the_presets(self):
        text = (HERE / 'gitlab-comments.md').read_text()
        section = text[text.index('## Prefix'):text.index('## Where it goes')]
        for name in ('google', 'conventional-comments'):
            self.assertIn('`%s`' % name, section)
        self.assertNotIn('**issue (blocking):**', without_cc(section))

    def test_no_old_kind_keys_in_the_instructions(self):
        for name in ('SKILL.md', 'report-sections.md', 'reviewer-prompt.md', 'gitlab-comments.md', 're-review.md', 'tooling.md'):
            text = without_cc((HERE / name).read_text())
            for old in ('`chore`', '`nitpick`', '`issue`', 'kind: issue', "kind: 'issue'", '**issue ('):
                self.assertNotIn(old, text, name)


class TriggersTest(unittest.TestCase):
    """A finding merged from several triggers lists them in the card and in its GitLab comment."""

    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def build(self, n=2, lists=None, gitlab=None, f=None):
        f = f or finding(triggers=triggers(n))
        c = card(f, gitlab or [trigger_comment(min(n, 3))])
        en_n, de_n = lists if lists is not None else (n, n)
        c['parts']['example'] = {'text': ['The counter goes wrong in several cases.', 'Der Zähler geht in mehreren Fällen schief.'],
                                  'more': [trigger_more(en_n), trigger_more(de_n, 'Der Zähler ist eine Differenz von Ereignissen.', 'Fall %d geht schief.')]}
        self.p.findings, self.p.cards = [f], [c]

    def run_ok(self):
        rc = self.p.run()
        self.assertEqual(rc, 0, self.p.out)

    def run_fails(self, text):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        self.assertIn(text, self.p.out)

    def test_listed_triggers_pass(self):
        self.build()
        self.run_ok()

    def test_comment_lists_at_most_three(self):
        self.build(n=4)
        self.run_ok()

    def test_one_trigger_fails(self):
        self.build(f=finding(triggers=triggers(1)))
        self.run_fails('must list at least two {"trigger", "wrong"} objects')

    def test_empty_wrong_fails(self):
        t = triggers(2)
        t[1]['wrong'] = ' '
        self.build(f=finding(triggers=t))
        self.run_fails('must list at least two {"trigger", "wrong"} objects')

    def test_trigger_more_without_list_fails(self):
        self.build(lists=(0, 2))
        self.run_fails('parts.example.more (English) lists 0 of 2 triggers')

    def test_trigger_without_more_fails(self):
        self.build()
        self.p.cards[0]['parts']['example']['more'] = None
        self.run_fails('F1: a finding with 2 triggers lists them in parts.example.more')

    def test_german_short_list_fails(self):
        self.build(lists=(2, 1))
        self.run_fails('parts.example.more (German) lists 1 of 2 triggers')

    def test_list_inside_a_paragraph_is_no_list(self):
        # the renderer makes a list only of a paragraph whose every line starts with "- "
        self.build()
        self.p.cards[0]['parts']['example']['more'][0] = 'The counter is a difference of events:\n- Case 1 goes wrong.\n- Case 2 goes wrong.'
        self.run_fails('parts.example.more (English) lists 0 of 2 triggers')

    def test_comment_with_too_few_lines_fails(self):
        self.build(gitlab=[trigger_comment(1)])
        self.run_fails('English GitLab text at src/a.ts:11 has 1 "- " lines; a finding with 2 triggers lists 2')

    def test_german_comment_with_too_many_lines_fails(self):
        self.build(n=3, gitlab=[trigger_comment(3, 4)])
        self.run_fails('German GitLab text at src/a.ts:11 has 4 "- " lines; a finding with 3 triggers lists 3')

    def test_long_trigger_lines_pass(self):
        self.build(n=3, gitlab=[trigger_comment(3, item_en=' '.join(['word'] * 31) + '.')])
        self.run_ok()

    def test_long_place_list_lines_pass(self):
        # no count on a list of places either
        item = ' '.join(['word'] * 30) + '.'
        en = '`x` is stale in four places:\n\n' + '\n'.join('- `a%d`: %s' % (i, item) for i in range(4)) + '\n\nSuggestion: update them.'
        de = '`x` ist an vier Stellen veraltet:\n\n' + '\n'.join('- `a%d`: %s' % (i, item) for i in range(4)) + '\n\nVorschlag: aktualisieren.'
        f = finding()
        self.p.findings, self.p.cards = [f], [card(f, [comment(en=en, de=de)])]
        self.run_ok()


def options_comment(en_q='Suggestion: give `x` a new name, which fixes both cases.',
                    de_q='Vorschlag: `x` umbenennen, was beide Fälle behebt.'):
    en = 'A session that spans the deploy shows the old value.\n\n`x` reads every stored value as a pick. A session that spans the deploy shows the old value.\n\n' + en_q
    de = 'Eine Sitzung über das Deployment zeigt den alten Wert.\n\n`x` liest jeden gespeicherten Wert als Auswahl. Eine Sitzung über das Deployment zeigt den alten Wert.\n\n' + de_q
    return comment(en=en, de=de)


class OptionsTest(unittest.TestCase):
    """A finding whose checks answered OPTIONS suggests the recommended one; one whose fix is open (OPEN, or OPTIONS
    without a recommendation) proposes none and asks nothing; before names the cases the target already had
    (gitlab-comments.md, What it says)."""

    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def build(self, f=None, gitlab=None):
        f = f or finding(options=['A new cookie name: fixes both cases.', 'Reset it on logout: fixes one.'])
        self.p.findings, self.p.cards = [f], [card(f, gitlab or [options_comment()])]

    def run_ok(self):
        rc = self.p.run()
        self.assertEqual(rc, 0, self.p.out)

    def run_fails(self, text):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        self.assertIn(text, self.p.out)

    def test_options_suggest_the_recommended_one(self):
        self.build()
        self.run_ok()

    def test_one_option_fails(self):
        self.build(f=finding(options=['Only one.']))
        self.run_fails('options in findings.json must list at least two options')

    def test_options_with_question_fail(self):
        self.build(gitlab=[options_comment(de_q='Frage: Soll `x` umbenannt werden?')])
        self.run_fails('German GitLab text at src/a.ts:11 has "Frage:", which only a question or an unchecked finding has')

    def test_triggers_and_options(self):
        f = finding(triggers=triggers(2), options=['A: fixes both.', 'B: fixes none.'])
        en = '`x` resets the counter:\n\n- Case one goes wrong.\n- Case two goes wrong.\n\nSuggestion: A, which fixes both.'
        de = '`x` setzt den Zähler zurück:\n\n- Fall eins geht schief.\n- Fall zwei geht schief.\n\nVorschlag: A, was beide behebt.'
        c = card(f, [comment(en=en, de=de)])
        c['parts']['example']['more'] = [trigger_more(2), trigger_more(2, 'Der Zähler ist eine Differenz von Ereignissen.', 'Fall %d geht schief.')]
        self.p.findings, self.p.cards = [f], [c]
        self.run_ok()

    def test_open_fix_ends_with_its_finding(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        en = 'The page keeps the old language.\n\n`x` keeps the old language on the page.'
        de = 'Die Seite behält die alte Sprache.\n\n`x` behält die alte Sprache auf der Seite.'
        self.p.findings, self.p.cards = [f], [card(f, [comment(en=en, de=de)])]
        self.run_ok()

    def test_open_fix_with_suggestion_fails(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        self.p.findings, self.p.cards = [f], [card(f, [comment()])]
        self.run_fails('has "Suggestion:", but the fix is open (fixOpen)')

    def test_open_fix_with_question_fails(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        en = 'The page keeps the old language.\n\n`x` keeps the old language on the page.\n\nQuestion: where should `x` apply it?'
        de = 'Die Seite behält die alte Sprache.\n\n`x` behält die alte Sprache auf der Seite.\n\nFrage: Wo soll `x` sie anwenden?'
        self.p.findings, self.p.cards = [f], [card(f, [comment(en=en, de=de)])]
        self.run_fails('has "Question:", which only a question or an unchecked finding has')

    def test_open_fix_with_options_fails(self):
        f = finding(fixOpen='Open.', options=['A: a.', 'B: b.'])
        self.p.findings, self.p.cards = [f], [card(f, [options_comment()])]
        self.run_fails('fixOpen excludes options and fixLeaves')

    def test_partial_fix_passes(self):
        f = finding(fixLeaves='The login page keeps the browser language.')
        self.p.findings, self.p.cards = [f], [card(f, [comment()])]
        self.run_ok()

    def test_before_passes(self):
        self.build(f=finding(before='With `LANG=en` on a German-default practice.'))
        self.p.cards = [card(self.p.findings[0], [comment()])]
        self.run_ok()

    def test_open_fix_ends_with_its_finding(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        en = 'The page keeps the old language.\n\n`x` keeps the old language on the page.'
        de = 'Die Seite behält die alte Sprache.\n\n`x` behält die alte Sprache auf der Seite.'
        self.p.findings, self.p.cards = [f], [card(f, [comment(en=en, de=de)])]
        self.run_ok()

    def test_open_fix_with_suggestion_fails(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        self.p.findings, self.p.cards = [f], [card(f, [comment()])]
        self.run_fails('has "Suggestion:", but the fix is open (fixOpen)')

    def test_open_fix_with_question_fails(self):
        f = finding(fixOpen='Where the language is applied again is open.')
        en = 'The page keeps the old language.\n\n`x` keeps the old language on the page.\n\nQuestion: where should `x` apply it?'
        de = 'Die Seite behält die alte Sprache.\n\n`x` behält die alte Sprache auf der Seite.\n\nFrage: Wo soll `x` sie anwenden?'
        self.p.findings, self.p.cards = [f], [card(f, [comment(en=en, de=de)])]
        self.run_fails('has "Question:", which only a question or an unchecked finding has')

    def test_open_fix_with_options_fails(self):
        f = finding(fixOpen='Open.', options=['A: a.', 'B: b.'])
        self.p.findings, self.p.cards = [f], [card(f, [options_comment()])]
        self.run_fails('fixOpen excludes options and fixLeaves')

    def test_partial_fix_passes(self):
        f = finding(fixLeaves='The login page keeps the browser language.')
        self.p.findings, self.p.cards = [f], [card(f, [comment()])]
        self.run_ok()

    def test_empty_before_fails(self):
        f = finding(before=' ')
        self.p.findings, self.p.cards = [f], [card(f, [comment()])]
        self.run_fails('before in findings.json must name the cases on the target')


class SkeletonSyncTest(unittest.TestCase):
    """The review template carries a copy of the skeleton's shared parts: the top bar with the expand-all button and the
    language switch, the language visibility, the paragraph disclosures, the expand-all and switch scripts, the table of
    contents with its scroll spy, and the print rules; the copies stay the same."""

    @staticmethod
    def blocks(text):
        scripts = re.findall(r'<script>(.*?)</script>', text, re.S)
        pats = {
            'language visibility rules': r':root\[data-lang="de"\] \[data-lang\].*?\{ display: none; \}',
            'topbar buttons': r'<div class="switches">\s*<button type="button" class="btn" id="toggle-all".*?</button>\s*'
                              r'<div class="seg" role="group" aria-label="Language / Sprache" id="lang-group">.*?</div>\s*</div>',
            'disclosure css': r'details\.pt \{ margin.*?\.steps li > details\.pt, \.steps li > p \{[^}]*\}',
            'button css': r'\.btn \{[^}]*\}\s*\.btn:focus-visible \{[^}]*\}',
            'reduced motion': r'@media \(prefers-reduced-motion: reduce\) \{.*?\} \}',
            'table of contents label': r'<nav class="toc" aria-label="Contents / Inhalt">',
            'toc css': r'\.toc \{ position: sticky;.*?\.toc a\.active \{[^}]*\}',
            'overflow-anchor': r'html, body \{ overflow-anchor: none; \}',
            'topbar width': r'\.topbar-inner \{[^}]*\}',
            'layout width': r'\.wrap \{[^}]*\}',
            'print css': r'@media print \{(?:[^{}]*\{[^}]*\})*\s*\}',
            'language switch': r'<div class="seg" role="group" aria-label="Language / Sprache" id="lang-group">.*?</div>',
            'padForBar': r'function padForBar\(\).*?\n',
            'expand-all script': r"var toggleAll = document\.getElementById\('toggle-all'\);.*?\n  syncToggle\(\);",
            'scroll spy and expand-all': r"if \(toggleAll\) \{ toggleAll\.addEventListener\('click', function \(\) \{ pinned = null; spy\(\); \}\); \}",
            'setLang': r'function setLang\(lang\) \{.*?\n  \}',
            'visibleAll': r'function visibleAll\(sel\) \{.*?\n  \}',
            'heads and blocks': r"var HEADS = .*?\n  var BLOCKS = .*?\n",
            'readingLine': r'function readingLine\(\).*?\n',
            'keepingPlace and the switch handlers': r"function keepingPlace\(fn\).*?setLang\(root\.dataset\.lang \|\| 'en'\);",
            'scroll spy': r"var links = .*?\n  spy\(\);",
        }
        out = {'restore script': scripts[0]}
        style = re.search(r'<style>(.*?)</style>', text, re.S).group(1)
        # the section and subsection numbering, rule by rule; the order of the rules does not matter. The third level of
        # the table of contents (the topic groups of 3.2, which it keeps out of the count) is the report's own
        own = ('.toc-sub3',)
        out['counter rules'] = '\n'.join(sorted(r.strip() for r in re.findall(r'[^{}]*\{[^{}]*counter[^{}]*\}', re.sub(r'/\*.*?\*/', '', style, flags=re.S))
                                                if not any(o in r for o in own)))
        for name, pat in pats.items():
            m = re.search(pat, text, re.S)
            out[name] = m.group(0) if m else None
        for k, v in out.items():
            if v is not None:
                v = re.sub(r"var KEY = '[^']*';", "var KEY = '';", re.sub(r'/\*.*?\*/', '', v, flags=re.S))
                out[k] = ' '.join(v.split())
        return out

    @staticmethod
    def tokens(text):
        """The custom properties of each theme block: light, dark by preference, dark by choice."""
        blocks = [re.search(p, text, re.S).group(1) for p in (r'\n:root \{(.*?)\}', r':root:not\(\[data-theme="light"\]\) \{(.*?)\}',
                                                             r'\n:root\[data-theme="dark"\] \{(.*?)\}')]
        return [dict(re.findall(r'(--[\w-]+):\s*([^;]+);', b)) for b in blocks]

    def test_template_tokens_hold_the_skeletons(self):
        skel = self.tokens((HERE.parent / 'qubit-explanation-page' / 'page-skeleton.html').read_text())
        tmpl = self.tokens(assemble.TEMPLATE.read_text())
        for theme, s, t in zip(['light', 'dark by preference', 'dark by choice'], skel, tmpl):
            with self.subTest(theme=theme):
                self.assertTrue(s)
                self.assertEqual({k: t.get(k) for k in s}, s)

    def test_shared_blocks_match(self):
        skel = self.blocks((HERE.parent / 'qubit-explanation-page' / 'page-skeleton.html').read_text())
        tmpl = self.blocks(assemble.TEMPLATE.read_text())
        for name in skel:
            with self.subTest(block=name):
                self.assertIsNotNone(skel[name], 'not found in the skeleton')
                self.assertEqual(tmpl[name], skel[name])


@unittest.skipUnless(shutil.which('node'), 'node not installed')
class CommentPlaceTest(unittest.TestCase):
    """The report's JS names a comment's place and link key like assemble.comment_place and assemble.link_key."""

    def test_js_matches_python(self):
        tmpl = assemble.TEMPLATE.read_text()
        js = ''.join(re.search(r'  function %s\(c\).*?\n' % name, tmpl).group(0) for name in ('place', 'linkKey'))
        cases = [{'path': 'src/a.ts', 'startLine': 12}, {'path': 'src/a.ts', 'startLine': 12, 'endLine': 14},
                 {'path': 'src/a.ts', 'startLine': 12, 'side': 'old'}, {'path': 'img.png'}, {}]
        js += 'console.log(JSON.stringify(%s.map(function (c) { return [place(c), linkKey(c)]; })));' % json.dumps(cases)
        out = subprocess.run(['node', '-e', js], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), [[assemble.comment_place(c), assemble.link_key(c)] for c in cases])


class GitlabLinksTest(unittest.TestCase):
    def test_line_codes_and_mr_link(self):
        diff = assemble.parse_diff('diff --git a/src/a.ts b/src/a.ts\n--- a/src/a.ts\n+++ b/src/a.ts\n@@ -10,3 +10,3 @@\n a\n-b\n+B\n c\n')
        spec = {'mrUrl': 'https://git.example/g/p/-/merge_requests/7/'}
        data = [{'gitlab': [{'path': 'src/a.ts', 'startLine': 11, 'anchor': 'line'},
                            {'path': 'src/a.ts', 'startLine': 11, 'anchor': 'line', 'side': 'old'},
                            {'path': 'src/a.ts', 'startLine': 10, 'endLine': 12, 'anchor': 'line'},
                            {'path': 'src/a.ts', 'startLine': 99, 'anchor': 'file'}, {'anchor': 'mr'},
                            {'path': 'server/guard.ts', 'startLine': 42, 'anchor': 'mr'},
                            {'anchor': 'thread', 'note': 1001, 'discussion': 'abc'}]}]
        links = assemble.gitlab_links(spec, data, diff)
        self.assertEqual(links['note:1001'], 'https://git.example/g/p/-/merge_requests/7#note_1001')
        sha = __import__('hashlib').sha1(b'src/a.ts').hexdigest()
        base = 'https://git.example/g/p/-/merge_requests/7'
        self.assertEqual(links['src/a.ts:11'], '%s/diffs#%s_12_11' % (base, sha))   # added line: next old number
        self.assertEqual(links['src/a.ts:11|old'], '%s/diffs#%s_11_11' % (base, sha))  # removed line: next new number
        self.assertEqual(links['src/a.ts:10'], '%s/diffs#%s_10_10' % (base, sha))   # a range opens its first line
        self.assertEqual(links['src/a.ts:99'], '%s/diffs#%s' % (base, sha))
        self.assertEqual(links[':'], base)
        self.assertEqual(links['server/guard.ts:42'], base)   # a file outside the diff: the MR

    def test_no_mr_no_links(self):
        self.assertEqual(assemble.gitlab_links({}, [{'gitlab': [{'path': 'a', 'startLine': 1, 'anchor': 'line'}]}], {}), {})

    def test_header_links_the_mr(self):
        p = Report()
        p.spec['meta']['subjectType'] = 'mr'
        p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.assertEqual(p.run(), 0, p.out)
        self.assertIn('<a href="https://git.example/g/p/-/merge_requests/1" target="_blank" rel="noopener noreferrer">MR !1</a>', p.page)
        p.tmp.cleanup()

    def test_header_links_the_ticket(self):
        p = Report()
        p.spec['meta'].update(name='Login rework', ticket='PROJ-1', subjectLine='ab/PROJ-1-login → master',
                              reference='PROJ-22, docs/PROJ-3.md, UTF-8')
        p.spec['meta']['lines'] = 0
        self.assertEqual(p.run(), 0, p.out)
        link = '<a href="https://example.atlassian.net/browse/%s" target="_blank" rel="noopener noreferrer">%s</a>'
        self.assertIn('<dd>ab/PROJ-1-login → master</dd>', p.page)
        self.assertIn('<div><dt>Ticket</dt><dd>%s</dd></div>' % (link % ('PROJ-1', 'PROJ-1')), p.page)
        self.assertIn('<span data-lang="de">Weitere Quellen</span>: %s, docs/PROJ-3.md, UTF-8</p>' % (link % ('PROJ-22', 'PROJ-22')), p.page)
        self.assertIn('<title>Login rework · MR 1 · PROJ-1</title>', p.page)
        p.tmp.cleanup()

    def test_without_a_ticket_url_ticket_keys_stay_plain(self):
        # a repository without a profile has no ticketBrowseUrl: no link, no failure
        p = Report()
        del p.spec['meta']['ticketBrowseUrl']
        p.spec['meta'].update(ticket='PROJ-1', reference='PROJ-22')
        p.spec['meta']['lines'] = 0
        p.frags['summary'] = para('Waits for PROJ-736 (F1).', 'Wartet auf PROJ-736 (F1).')
        self.assertEqual(p.run(), 0, p.out)
        self.assertIn('<div><dt>Ticket</dt><dd>PROJ-1</dd></div>', p.page)
        self.assertNotIn('atlassian.net', p.page)
        self.assertIn('var JIRA = null;', p.page)
        p.tmp.cleanup()

    def test_only_the_own_mr_is_linked(self):
        p = Report()
        p.spec['meta'].update(subjectType='mr', subjectLine='!12 · b → master, MR !1')
        p.spec['meta']['lines'] = 0
        p.spec['mrUrl'] = 'https://git.example/g/p/-/merge_requests/1'
        self.assertEqual(p.run(), 0, p.out)
        self.assertIn('<dd>!12 · b → master, <a href="https://git.example/g/p/-/merge_requests/1" target="_blank" '
                      'rel="noopener noreferrer">MR !1</a></dd>', p.page)
        p.tmp.cleanup()

    def test_no_ticket_no_ticket_links(self):
        p = Report()
        p.spec['meta']['reference'] = 'PROJ-1'
        self.assertEqual(p.run(), 0, p.out)
        self.assertNotIn('atlassian.net', p.page)
        p.tmp.cleanup()


class TextOrderTest(unittest.TestCase):
    def test_mixed_content_reads_in_document_order(self):
        root = assemble.parse_html('<p>A<span>B</span>C</p>')
        self.assertEqual(assemble.text_of(root), 'ABC')


class RenderReportTest(unittest.TestCase):
    """render_check.py (in qubit-explanation-page) on an assembled review report."""

    @unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
    def test_card_that_overflows_only_on_a_phone_is_flagged(self):
        p = Report()
        self.assertEqual(p.run(), 0, p.out)
        # an open card body wider than a phone and narrower than a desktop; a folded card hides it
        page = p.dir / 'review.html'
        page.write_text(page.read_text().replace('</style>', '.card dd{min-width:600px}</style>', 1))
        out = subprocess.run([sys.executable, str(EXPLAIN / 'render_check.py'), str(p.dir / 'review.html')],
                             capture_output=True, text=True, timeout=300)
        p.tmp.cleanup()
        lines = dict(l.split(': ', 1) for l in out.stdout.splitlines() if ': ' in l)
        self.assertNotIn('OVERFLOW', lines.get('1280 px', ''), out.stdout)
        self.assertIn('OVERFLOW', lines.get('390 px', ''), out.stdout)
        self.assertEqual(out.returncode, 1, out.stdout)

@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class ManualTestsTest(unittest.TestCase):
    """The manual test cards in headless Chrome: two exclusive result boxes, a note on a failure, the copy line,
    ticks kept per browser, and a page that works without storage."""

    HELP = ("var r={},q=function(s){return document.querySelector(s)};"
            "var box=function(id,s){return q('#mt-'+id+' input[data-mt-state=\"'+s+'\"]')};"
            "var fail=function(id){return q('#mt-'+id+' .mt-fail')};"
            "var cnt=function(){var c=q('.mt-count');return c?[c.dataset.pass,c.dataset.fail,c.dataset.total]:null};")
    PROBE = ("<script>(function(){" + HELP +
             "r.start=[box('M1','pass').checked,box('M1','fail').checked,fail('M1').hidden,cnt()];"
             "box('M1','fail').click();r.failed=[box('M1','pass').checked,box('M1','fail').checked,fail('M1').hidden,cnt()];"
             "var ta=q('#mt-M1 textarea');ta.value='stays on the error page';ta.dispatchEvent(new Event('input',{bubbles:true}));"
             "r.line=q('#mt-M1 .glc-copy').dataset.copy;"
             "box('M1','pass').click();r.passed=[box('M1','pass').checked,box('M1','fail').checked,fail('M1').hidden,cnt()];"
             "r.stored=localStorage.getItem('review-mr-1-manual');"
             "box('M1','pass').click();r.none=[box('M1','pass').checked,box('M1','fail').checked,cnt()];"
             "r.setup=q('#manual .mt-setup').textContent;r.code=!!q('#mt-M1 code');"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
    READ = ("<script>(function(){" + HELP +
            "document.documentElement.setAttribute('data-probe',JSON.stringify([box('M1','fail').checked,"
            "fail('M1').hidden,q('#mt-M1 textarea').value,cnt()]))})()</script>")
    NO_STORAGE_CLICK = ("<script>(function(){" + HELP +
                        "box('M1','fail').click();"
                        "document.documentElement.setAttribute('data-probe',JSON.stringify([document.querySelectorAll('#manual .mt').length,"
                        "box('M1','fail').checked,fail('M1').hidden]))})()</script>")
    EMPTY = ("<script>(function(){" + HELP +
             "document.documentElement.setAttribute('data-probe',JSON.stringify([!q('#manual-empty').hidden,"
             "document.querySelectorAll('#manual .mt').length,q('#manual > .note').hidden]))})()</script>")
    SEED = "<script>try{localStorage.setItem('review-mr-1-manual','{\"M1\":{\"state\":\"fail\",\"note\":\"x\"}}')}catch(e){}</script>"

    def build(self, files=False):
        p = Report()
        p.spec['manual']['steps'] = [manual_step('M1', do='Open `/admin/auth/login` and sign in.')]
        if files:
            del p.spec['manual']
            p.spec['meta']['subjectType'] = 'files'
            p.spec['gitlab'] = False
            p.findings = [finding(severity='non-blocking', kind='nit')]
            p.spec['verdict'] = {'word': 'fit for use', 'openBlockers': []}
            p.frags['verdict'] = verdict()
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        return p.page

    def run_page(self, html, height=900):
        return DoneMarkTest.run_page(self, html, height)

    def probe(self, page, after, before=''):
        return DoneMarkTest.probe(self, page, after, before)

    def test_result_boxes_note_and_copy_line(self):
        r = self.probe(self.build(), self.PROBE)
        self.assertEqual(r['start'], [False, False, True, ['0', '0', '1']])
        self.assertEqual(r['failed'], [False, True, False, ['0', '1', '1']])
        self.assertEqual(r['line'], 'MR 1 · M1 ✗ · Expected: The dashboard opens. · Observed: stays on the error page')
        self.assertEqual(r['passed'], [True, False, True, ['1', '0', '1']])
        self.assertEqual(json.loads(r['stored']), {'M1': {'state': 'pass', 'note': 'stays on the error page'}})
        self.assertEqual(r['none'], [False, False, ['0', '0', '1']])
        self.assertIn('Start the stack.', r['setup'])
        self.assertTrue(r['code'])

    def test_stored_result_survives_reload(self):
        self.assertEqual(self.probe(self.build(), self.READ, self.SEED), [True, False, 'x', ['0', '1', '1']])

    def test_no_storage_still_works(self):
        self.assertEqual(self.probe(self.build(), self.NO_STORAGE_CLICK, DoneMarkTest.NO_STORAGE), [1, True, False])

    COLOURS = ("<script>(function(){" + HELP +
               "var c=function(s){return getComputedStyle(box('M1',s)).accentColor};"
               "document.documentElement.setAttribute('data-probe',JSON.stringify([c('pass'),c('fail')]))})()</script>")

    def test_fail_box_coloured_unlike_pass_box(self):
        passed, failed = self.probe(self.build(), self.COLOURS)
        self.assertNotEqual(passed, failed)

    def test_files_show_empty_line(self):
        self.assertEqual(self.probe(self.build(files=True), self.EMPTY), [True, 0, True])


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class SplitPublishRenderTest(unittest.TestCase):
    """The publish folder's page, opened from disk with its files, renders what review.html renders."""

    PROBE = ("<script>(function(){var a=function(s){return document.querySelectorAll(s).length};"
             "document.documentElement.setAttribute('data-probe',JSON.stringify([a('#cards .card'),a('#manual .mt'),"
             "a('nav.toc a'),a('#today'),a('#gitlab-list .glc-item'),document.querySelector('.verdict, #verdict, main').textContent.length>0]))})()</script>")

    def probe_file(self, page_path):
        text = page_path.read_text()
        page_path.write_text(text[:at_end(text)] + self.PROBE + text[at_end(text):])
        res = render_check.probe(render_check.chrome(), page_path.as_uri(), 1280, str(page_path.parent / 'profile'), 900)
        self.assertIsNotNone(res, 'probe did not run')
        return json.loads(res.replace('&quot;', '"'))

    def test_split_page_renders_like_the_single_file(self):
        p = Report()
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        self.assertEqual(p.run(), 0, p.out)
        with tempfile.TemporaryDirectory() as tmp:
            single = Path(tmp, 'single.html')
            single.write_text(p.page)
            split = Path(tmp, 'split')
            shutil.copytree(p.dir / 'publish', split)
            want, got = self.probe_file(single), self.probe_file(split / 'index.html')
        p.tmp.cleanup()
        self.assertEqual(want[:2], [2, 1])
        self.assertEqual(got, want)


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class DoneMarkTest(unittest.TestCase):
    """Behaviour of the per-browser "done" mark, the status row and the chip counts, run in headless Chrome."""

    HELP = ("var r={},q=function(s){return document.querySelector(s)};"
            "var chip=function(f,v){return q('.chip[data-filter=\"'+f+'\"][data-value=\"'+v+'\"]')};"
            "var n=function(f,v){var c=chip(f,v);return c&&c.querySelector('.n')?c.querySelector('.n').textContent:null};"
            "var box=function(id){return q('#'+id+' input[data-done]')};"
            "var pressed=function(f){var c=q('.chip[data-filter=\"'+f+'\"][aria-pressed=\"true\"]');return c?c.dataset.value:null};"
            "var listed=function(id){return !!q('#gitlab-list a[href=\"#'+id+'\"]')};")
    PROBE = ("<script>(function(){" + HELP +
             "r.start=[q('#F1').open,q('#F2').open,box('F1').checked,n('status','all'),n('status','open'),n('status','done')];"
             "q('#F1').open=true;box('F1').click();r.ticked=[q('#F1').open,q('#F2').open,box('F1').checked,n('status','all'),n('status','open'),n('status','done')];"
             "q('#F1 summary').click();r.reopened=[q('#F1').open,box('F1').checked];"
             "q('#F1 summary').click();r.reclosed=[q('#F1').open];"
             "r.stored=localStorage.getItem('review-mr-1-done');"
             "chip('status','open').click();r.hidden=[!!q('#F1'),!!q('#F2'),listed('F1'),listed('F2')];"
             "r.storedStatus=localStorage.getItem('review-mr-1-status');"
             "chip('status','all').click();r.shown=[!!q('#F1')];"
             "box('F1').click();r.unticked=[q('#F1').open,box('F1').checked,n('status','done')];"
             "q('#F2 .done-box').click();r.label=[q('#F2').open,box('F2').checked,n('status','done')];"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
    FACETS = ("<script>(function(){" + HELP +
              "chip('aspect','tests').click();"
              "r.severity={all:n('severity','all'),blocking:n('severity','blocking'),nonBlocking:n('severity','non-blocking')};"
              "r.kind={all:n('kind','all'),problem:n('kind','problem'),improvement:n('kind','improvement'),note:n('kind','note')};"
              "r.blockerZero=chip('severity','blocking').classList.contains('zero');"
              "chip('aspect','all').click();chip('severity','blocking').click();"
              "r.aspect={all:n('aspect','all'),functionality:n('aspect','functionality'),tests:n('aspect','tests')};"
              "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
    EMPTY = ("<script>(function(){" + HELP +
             "chip('status','done').click();"
             "var res=[!q('#cards-empty').hidden,document.querySelectorAll('.chip[data-filter=\"status\"]').length,"
             "chip('status','done').classList.contains('zero')];"
             "chip('status','all').click();res.push(document.querySelectorAll('#cards .card').length);"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(res))})()</script>")
    SEED = "<script>try{localStorage.setItem('review-mr-1-done','[\"F2\"]')}catch(e){}</script>"
    NO_STORAGE = ("<script>Storage.prototype.getItem=function(){throw new Error('blocked')};"
                  "Storage.prototype.setItem=function(){throw new Error('blocked')};</script>")
    READ = ("<script>(function(){" + HELP +
            "document.documentElement.setAttribute('data-probe',JSON.stringify([q('#F2').open,"
            "box('F2').checked,n('status','done')]))})()</script>")
    READ_STATUS = ("<script>(function(){" + HELP +
                   "document.documentElement.setAttribute('data-probe',JSON.stringify([pressed('status'),n('status','all')]))})()</script>")

    def run_page(self, html, height=900, width=1280):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp, 'page.html')
            page.write_text(html)
            res = render_check.probe(render_check.chrome(), page.as_uri(), width, str(Path(tmp, 'profile')), height)
        self.assertIsNotNone(res, 'probe did not run')
        return json.loads(res.replace('&quot;', '"'))

    def build(self, f2_aspect='functionality'):
        p = Report()
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement', aspect=f2_aspect)]
        p.spec['verdict']['openBlockers'] = ['F1']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        return p.page

    def probe(self, page, after, before=''):
        i, j = page.find('<script>'), at_end(page)
        return self.run_page(page[:i] + before + page[i:j] + after + page[j:])

    # per filter row: left edge of All, of the first value chip, of the first chip of each wrapped line, the line count
    CHIP_LAYOUT = ("<script>(function(){var r={};['severity','kind','aspect','status'].forEach(function(f){"
                   "var cs=[].slice.call(document.querySelectorAll('.chip[data-filter=\"'+f+'\"]'));"
                   "var all=cs[0].getBoundingClientRect(),vals=cs.slice(1).map(function(c){return c.getBoundingClientRect()});"
                   "var wrapped=vals.filter(function(b,i){return i>0&&b.top>vals[i-1].top+1});"
                   "r[f]={all:Math.round(all.left),allRight:Math.round(all.right),first:Math.round(vals[0].left),"
                   "wrapped:wrapped.map(function(b){return Math.round(b.left)}),"
                   "lines:new Set(vals.map(function(b){return Math.round(b.top)})).size}});"
                   "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def chip_layout(self, width):
        p = Report()
        p.findings = [finding('F1')] + [
            finding('F%d' % (i + 2), 'non-blocking', kind='improvement', aspect=a,
                    **({'principle': None} if a in ('architecture', 'complexity') else {}))
            for i, (a, _) in enumerate(assemble.ASPECTS[1:])]
        p.spec['verdict']['openBlockers'] = ['F1']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        j = at_end(p.page)
        return self.run_page(p.page[:j] + self.CHIP_LAYOUT + p.page[j:], width=width)

    def test_wrapped_chip_line_starts_under_the_first_value(self):
        # All has a column of its own: a wrapped line starts under the first value chip, and the rows' values line up
        for width in (600, 400):
            r = self.chip_layout(width)
            self.assertGreater(r['aspect']['lines'], 1, (width, r))
            firsts = {row['first'] for row in r.values()}
            self.assertEqual(len(firsts), 1, (width, r))
            self.assertEqual(len({row['all'] for row in r.values()}), 1, (width, r))
            for row in r.values():
                self.assertGreater(row['first'], row['allRight'], (width, r))
                self.assertEqual(row['wrapped'], [row['first']] * (row['lines'] - 1), (width, r))

    def test_stat_tiles_filter_and_scroll_to_chips(self):
        # a tile sets Severity to its value (the total: All), every other row to All, and scrolls to the chips
        r = self.probe(self.build(), "<script>(function(){" + self.HELP +
                       "var to=[];Element.prototype.scrollIntoView=function(){to.push(this.id)};"
                       "var tile=function(v){return q('.stat[data-jump='+v+']')};"
                       "var rows=function(){return ['severity','kind','aspect','status'].map(function(k){"
                       "return q('.chip[data-filter='+k+'][aria-pressed=true]').dataset.value})};"
                       "var ids=function(){return [].map.call(document.querySelectorAll('#cards .card'),"
                       "function(c){return c.id})};"
                       "q('.chip[data-filter=status][data-value=done]').click();"
                       "tile('blocking').click();r.b=[rows(),ids(),localStorage.getItem('review-mr-1-status')];"
                       "tile('non-blocking').click();r.n=[rows(),ids()];"
                       "tile('all').click();r.a=[rows(),ids()];"
                       "r.to=to;document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
        self.assertEqual(r['b'][0], ['blocking', 'all', 'all', 'all'])
        self.assertEqual(r['b'][1], ['F1'])
        self.assertEqual(r['n'], [['non-blocking', 'all', 'all', 'all'], ['F2']])
        self.assertEqual(r['a'], [['all', 'all', 'all', 'all'], ['F1', 'F2']])
        self.assertEqual(r['to'], ['filters'] * 3)

    def test_stat_tile_counting_zero_links_nowhere(self):
        p = Report()
        p.findings = [finding('F1', 'non-blocking', kind='improvement')]
        p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page, "<script>(function(){" + self.HELP +
                       "var b=q('.stat[data-jump=blocking]');r.z=[b.hasAttribute('href'),b.getAttribute('aria-disabled'),"
                       "q('.stat[data-jump=non-blocking]').hasAttribute('href')];"
                       "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
        self.assertEqual(r['z'], [False, 'true', True])

    def test_pills_start_on_one_line(self):
        # a longer id (F10) and the wider edge of a done card move no pill
        p = Report()
        p.findings = [finding('F%d' % i, 'non-blocking', kind='improvement') for i in range(1, 11)]
        p.spec['verdict'] = {'word': 'approved', 'openBlockers': []}
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page, "<script>(function(){" + self.HELP + "q('[data-done=F2]').click();"
                       "r.left=['F1','F2','F10'].map(function(i){return Math.round(q('#'+i+' .pill').getBoundingClientRect().left)});"
                       "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")
        self.assertEqual(len(set(r['left'])), 1, r['left'])

    def test_cards_start_folded_tick_marks_and_status_filters(self):
        r = self.probe(self.build(), self.PROBE)
        self.assertEqual(r['start'], [False, False, False, '2', '2', '0'])   # every card starts folded
        self.assertEqual(r['ticked'], [False, False, True, '2', '1', '1'])   # a tick on an open card marks and folds it
        self.assertEqual(r['reopened'], [True, True])
        self.assertEqual(r['reclosed'], [False])
        self.assertEqual(json.loads(r['stored']), ['F1'])
        self.assertEqual(r['hidden'], [False, True, False, True])
        self.assertEqual(r['storedStatus'], 'open')
        self.assertEqual(r['shown'], [True])
        self.assertEqual(r['unticked'], [False, False, '0'])
        self.assertEqual(r['label'], [False, True, '1'])

    LABELS = ("<script>(function(){" + HELP +
              "var copies=function(id){return Array.prototype.map.call(document.querySelectorAll('#'+id+' .glc-copy'),function(b){return b.dataset.copy})};"
              "r.copyF1=copies('F1');r.copyF2=copies('F2');r.copyF3=copies('F3');r.locked=document.querySelectorAll('.glc-copy[disabled]').length;"
              "r.pillDe=[q('#F1 .pill [data-lang=de]').firstChild.textContent,q('#F2 .pill [data-lang=de]').firstChild.textContent];r.kw=document.querySelectorAll('.kw').length;"
              "var tips=function(){return [q('#F1 .pill').dataset.tip,q('#F2 .pill').dataset.tip]};"
              "r.sr=[q('#F1 .pill [data-lang=en] .sr-only').textContent,q('#F2 .pill [data-lang=de] .sr-only').textContent];"
              "r.pill=[q('#F1 .pill [data-lang=en]').firstChild.textContent,q('#F2 .pill [data-lang=en]').firstChild.textContent,q('#F1 .pill').className,q('#F2 .pill').className];"
              "var box=function(){return [q('#F1 .done-box').dataset.tip,q('#F1 .done-box input').getAttribute('aria-label'),q('#F1 .done-box').title]};"
              "r.doneEn=box();r.tipEn=tips();q('[data-set-lang=de]').click();r.doneDe=box();r.tipDe=tips();q('[data-set-lang=en]').click();"
              "chip('kind','improvement').click();r.afterKind=[!!q('#F1'),!!q('#F2')];"
              "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def test_prefix_ticket_line_pill_and_kind_filter(self):
        p = Report()
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement', tickets=['PROJ-7', 'OPS-2']),
                      finding('F3', 'non-blocking', kind='note', tickets=['PROJ-9'])]
        p.spec['verdict']['openBlockers'] = ['F1']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page, self.LABELS)
        # a note names where the work is done; any other kind asks whether this MR closes the ticket
        self.assertTrue(r['copyF3'][0].endswith('\n\nTicket: PROJ-9'), r['copyF3'][0])
        self.assertTrue(r['copyF3'][1].endswith('\n\nTicket: PROJ-9'), r['copyF3'][1])
        self.assertEqual(len(r['copyF1']), 2)
        self.assertTrue(r['copyF1'][0].startswith('The queue stops once a send fails.\n\n`x` resets the counter.'), r['copyF1'][0])
        self.assertTrue(r['copyF1'][1].startswith('Die Queue hält'), r['copyF1'][1])
        self.assertNotIn('Ticket:', r['copyF1'][0])
        self.assertTrue(r['copyF2'][0].startswith('**Optional:** The counter would read'), r['copyF2'][0])
        self.assertTrue(r['copyF2'][1].startswith('**Optional:** '), r['copyF2'][1])
        self.assertTrue(r['copyF2'][0].endswith('\n\nTickets: PROJ-7, OPS-2 also name this: does this MR close them?'),
                        r['copyF2'][0])
        self.assertTrue(r['copyF2'][1].endswith('\n\nTickets: PROJ-7, OPS-2 nennen das ebenfalls: schließt dieser MR sie?'),
                        r['copyF2'][1])
        self.assertEqual(r['locked'], 0)
        self.assertEqual(r['pill'][:2], ['Problem', 'Improvement'])
        self.assertEqual(r['pillDe'], ['Problem', 'Verbesserung'])
        # the pill names its severity on hover, per language; its kind is its own text
        self.assertEqual(r['tipEn'], ['Blocking', 'Non-blocking'])
        self.assertEqual(r['tipDe'], ['Blockierend', 'Nicht blockierend'])
        # screen readers hear the severity the tooltip shows
        self.assertEqual(r['sr'], [' · Blocking', ' · Nicht blockierend'])
        self.assertEqual(r['kw'], 0)
        self.assertIn('pill-blocking', r['pill'][2])
        self.assertIn('pill-non-blocking', r['pill'][3])
        self.assertIn('pill-kind-problem', r['pill'][2])
        self.assertIn('pill-kind-improvement', r['pill'][3])
        self.assertEqual(r['afterKind'], [False, True])
        # the done box's tooltip and accessible name follow the page language
        self.assertEqual(r['doneEn'], ['Done', 'Done', ''])
        self.assertEqual(r['doneDe'], ['Erledigt', 'Erledigt', ''])
        for label in ('>Improvement<', '>Verbesserung<', '>Non-blocking<', '>Nicht blockierend<'):
            self.assertIn(label, p.page)

    def test_conventional_comments_preset_prefixes_the_copies(self):
        p = Report()
        p.spec['meta']['commentConvention'] = 'conventional-comments'
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        p.spec['verdict']['openBlockers'] = ['F1']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page, self.LABELS)
        self.assertTrue(r['copyF1'][0].startswith('**issue (blocking):** The queue stops once a send fails.\n\n`x` resets the counter.'), r['copyF1'][0])
        self.assertTrue(r['copyF1'][1].startswith('**issue (blocking):** Die Queue hält'), r['copyF1'][1])
        self.assertTrue(r['copyF2'][0].startswith('**suggestion (non-blocking):** '), r['copyF2'][0])
        self.assertTrue(r['copyF2'][1].startswith('**suggestion (non-blocking):** '), r['copyF2'][1])

    def test_counts_follow_the_other_rows(self):
        r = self.probe(self.build('tests'), self.FACETS)
        self.assertEqual(r['severity'], {'all': '1', 'blocking': '0', 'nonBlocking': '1'})
        self.assertEqual(r['kind'], {'all': '1', 'problem': '0', 'improvement': '1', 'note': None})  # chips only for used kinds
        self.assertTrue(r['blockerZero'])
        self.assertEqual(r['aspect'], {'all': '1', 'functionality': '1', 'tests': '0'})

    def test_empty_selection_keeps_chips(self):
        self.assertEqual(self.probe(self.build(), self.EMPTY), [True, 3, True, 2])

    def test_no_storage_renders_all(self):
        self.assertEqual(self.probe(self.build(), self.READ_STATUS, self.NO_STORAGE), ['all', '2'])

    def test_chip_labels_sentence_case(self):
        page = self.build()
        for label in ['>All<', '>Alle<', '>Open<', '>Offen<', '>Done<', '>Erledigt<']:
            self.assertIn(label, page)
        for label in ['>all<', '>alle<']:
            self.assertNotIn(label, page)

    def test_filter_handler_only_binds_data_filter_chips(self):
        tmpl = assemble.TEMPLATE.read_text()
        self.assertNotIn("querySelectorAll('.chip'))", tmpl)
        self.assertIn("querySelectorAll('.chip[data-filter]'))", tmpl)

    def test_stored_mark_survives_reload(self):
        self.assertEqual(self.probe(self.build(), self.READ, self.SEED), [False, True, '1'])


SENTENCE = 'The `db-sync` job copies one field after another to the replica.'


def long_text(repeat):
    """A long field text of short paragraphs, for a field's more."""
    return '\n\n'.join([SENTENCE] * repeat)


def long_core(repeat):
    """A long field core: one paragraph, one sentence, as tall as long_text(repeat) on screen."""
    return ', and '.join([SENTENCE.rstrip('.')] * repeat) + '.'


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class TooltipCssTest(unittest.TestCase):
    """A tooltip shows on hover and keyboard focus only: a mouse click focuses the done box, and a tooltip bound to
    :focus-within stayed until the next click elsewhere."""

    def test_tooltips_follow_keyboard_focus_only(self):
        css = (HERE / 'review-report-template.html').read_text()
        self.assertIn('[data-tip]:has(:focus-visible)::after', css)
        self.assertIn('summary:focus-visible > .pill[data-tip]::after', css)
        for sticky in ['[data-tip]:focus-within', '[data-tip]:focus::after', '[data-tip]:has(:focus)']:
            self.assertNotIn(sticky, css)


class CardRenderTest(unittest.TestCase):
    """A card shows its location line, its parts, each a paragraph disclosure where it has details, the follow-up
    before the comment, and last the comment part, whose summary is the GitLab comment and whose details are the cause;
    all visible without a switch; "Expand all details" opens the card disclosures too."""

    PROBE = ("<script>(function(){var q=function(s){return document.querySelector(s)},r={};"
             "var vis=function(e){return !!(e&&e.getClientRects().length)};"
             "Array.prototype.forEach.call(document.querySelectorAll('#cards details.card'),function(c){c.open=true});"
             "var dds=function(id){return Array.prototype.slice.call(document.querySelectorAll('#'+id+' > dl:not(.glc) > dd'))};"
             "var d=dds('F1');r.n=d.length;"
             "r.disclosure=d.map(function(x){return !!x.querySelector(':scope > details.pt')});"
             "r.labels=Array.prototype.map.call(document.querySelectorAll('#F1 > dl > dt'),function(x){return x.dataset.field});"
             "r.contextText=d[0].innerText;"
             "r.whatSummary=d[3].querySelector('summary').innerText;r.whatMore=d[3].querySelector('details.pt').open;"
             "r.chev=!!d[3].querySelector('.ptxt[data-lang=\"en\"] p:last-child .chev');"
             "r.why=d[1].innerText;r.effort=d[4].querySelector('summary').innerText;"
             "r.fixList=d[4].querySelectorAll('.more-body [data-lang=\"en\"] ol li').length;r.fixLead=(d[4].querySelector('.more-body p strong')||{}).textContent||'';"
             "r.commentSummary=!!d[5].querySelector('summary .glc-item');r.pre=(d[5].querySelector('.more-body [data-lang=\"en\"] pre code')||{}).textContent||'';"
             "r.file=vis(q('#F1 > p.file'))?q('#F1 > p.file').innerText:'';"
             "r.aspect=(q('#F1 .head .aspect')||{}).textContent||'';"
             "r.followUp=dds('F2').map(function(x){return x.innerText}).join('|');"
             "var g=q('#F1 .glc-item');r.glc=vis(g);"
             "q('#toggle-all').click();"
             "r.allOpen=Array.prototype.every.call(document.querySelectorAll('#cards details.pt'),function(x){return x.open});"
             "r.whatMoreOpen=d[3].querySelector('.more-body').checkVisibility();r.pressed=q('#toggle-all').getAttribute('aria-pressed');"
             "q('.chip[data-filter=\"severity\"][data-value=\"blocking\"]').click();"
             "r.afterFilter=[q('#F1 details.pt').open,q('#toggle-all').getAttribute('aria-pressed')];"
             "q('#F1 details.pt').open=false;"
             "setTimeout(function(){r.byHand=[q('#toggle-all').getAttribute('aria-pressed'),q('#toggle-all').innerText];"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))},50)})()</script>")

    def test_card_parts_details_and_expand_all(self):
        p = Report()
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement', tickets=['PROJ-7'])]
        p.cards = [card(f, [comment_for(f)]) for f in p.findings]
        p.cards[0]['parts']['effort']['more'] = ['**Two steps.** In this order:\n\n1. Stop the job.\n2. Start it again.',
                                                 '**Zwei Schritte.** In dieser Reihenfolge:\n\n1. Job anhalten.\n2. Neu starten.']
        p.cards[0]['parts']['comment']['more'] = ['The loop at `src/a.ts:11` never ends:\n\n```\nwhile (x < 3) {\n  run();\n}\n```',
                                                  'Die Schleife bei `src/a.ts:11` endet nie:\n\n```\nwhile (x < 3) {\n  run();\n}\n```']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        i = at_end(p.page)
        r = DoneMarkTest.run_page(self, p.page[:i] + self.PROBE + p.page[i:])
        self.assertEqual(r['n'], 6)
        self.assertEqual(r['labels'], ['context', 'example', 'reason', 'evidence', 'effort', 'comment'])
        self.assertEqual(r['disclosure'], [False, False, False, True, True, True])
        self.assertIn('Card context.', r['contextText'])
        self.assertIn('Traced in the code', r['whatSummary'])
        self.assertIn('Card evidence.', r['whatSummary'])
        self.assertFalse(r['whatMore'], 'the details are open before a click')
        self.assertTrue(r['chev'], 'the arrow does not end the last paragraph of the summary')
        self.assertIn('Card example.', r['why'])
        self.assertIn('Small', r['effort'])
        self.assertTrue(r['commentSummary'], 'the GitLab comment is not the summary of the comment part')
        # the probe's attribute serialises < as &lt;; the text itself holds one <, escaped once
        self.assertEqual(r['pre'].replace('&lt;', '<'), 'while (x < 3) {\n  run();\n}')
        self.assertEqual(r['fixList'], 2)
        self.assertEqual(r['fixLead'], 'Two steps.')
        self.assertIn('server', r['file'])
        self.assertIn('src/a.ts:11', r['file'])
        self.assertIn('Functionality', r['aspect'])
        self.assertIn('PROJ-7', r['followUp'])
        self.assertTrue(r['glc'], 'the GitLab comment is not visible inside the card')
        self.assertTrue(r['allOpen'])
        self.assertTrue(r['whatMoreOpen'])
        self.assertEqual(r['pressed'], 'true')
        self.assertEqual(r['afterFilter'], [True, 'true'], 'a filter closed the disclosures "Expand all details" opened')
        self.assertEqual(r['byHand'][0], 'false')
        self.assertIn('Expand all details', r['byHand'][1])


    LINES_PROBE = ("<script>(function(){var q=function(s){return document.querySelector(s)},r={};"
                   "var c=q('#F1');c.open=true;var box=q('#F1 dd[data-part=\"comment\"] > details.pt');"
                   "var l=q('#F1 .glc-lines');r.visible=l.querySelector('pre').checkVisibility();"
                   "r.folded=!!q('#F1 details.glc-lines, #F1 .glc-lines summary');"
                   "r.marked=l.querySelectorAll('.dl-mark').length;r.rows=l.querySelectorAll('.dl').length;"
                   "r.added=l.querySelectorAll('.dl-add').length;r.commentClosed=!box.open;"
                   "r.boxes=l.querySelectorAll('.dl-sel').length;r.inBox=l.querySelectorAll('.dl-sel > .dl-mark').length;"
                   "r.themes=['light','dark'].map(function(th){document.documentElement.setAttribute('data-theme',th);"
                   "var b=getComputedStyle(l.querySelector('.dl-sel')),m=getComputedStyle(l.querySelector('.dl-mark.dl-add'));"
                   "return [b.backgroundColor,b.borderTopColor+' '+b.borderTopWidth+' '+b.borderLeftColor,m.backgroundColor,m.fontWeight,"
                   "getComputedStyle(l.querySelector('pre')).backgroundColor]});"
                   "r.text=l.querySelector('.dl-mark').textContent;"
                   "r.inList=!!q('#gitlab-list .glc-lines');"
                   "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def test_comment_always_shows_its_lines(self):
        p = Report()
        p.cards = [card(p.findings[0], [comment(endLine=12)])]
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        i = at_end(p.page)
        r = DoneMarkTest.run_page(self, p.page[:i] + self.LINES_PROBE + p.page[i:])
        # visible without a click, also while the comment's details stay closed: no disclosure of their own
        self.assertTrue(r['commentClosed'])
        self.assertTrue(r['visible'], 'the lines are not visible on the open card')
        self.assertFalse(r['folded'], 'the lines sit in a disclosure')
        self.assertEqual((r['rows'], r['marked'], r['added']), (4, 2, 1))
        # a selection: one box around the consecutive marked lines in the page's accent blue, over the green of an added
        # line, the text not bold; the code block follows the theme, as GitLab shows code
        self.assertEqual((r['boxes'], r['inBox']), (1, 2))
        expected = {'light': ('rgb(212, 227, 248)', 'rgb(35, 87, 159)', 'rgb(255, 255, 255)'),
                    'dark': ('rgb(36, 64, 106)', 'rgb(133, 173, 240)', 'rgb(24, 32, 41)')}
        for theme, (bg, border, line_bg, weight, pre) in zip(['light', 'dark'], r['themes']):
            with self.subTest(theme=theme):
                mark, mark_line, block = expected[theme]
                self.assertEqual(bg, mark)
                self.assertEqual(border, f'{mark_line} 1px {mark_line}')
                self.assertEqual(line_bg, 'rgba(0, 0, 0, 0)')
                self.assertEqual(weight, '400')
                self.assertEqual(pre, block)
        self.assertEqual(r['text'], '11+b')
        self.assertTrue(r['inList'], 'the GitLab list (3.5) shows no lines')

    REF_PROBE = ("<script>(function(){var q=function(s){return document.querySelector(s)},r={};"
                 "q('#F1').open=true;var box=q('#F1 dd[data-part=\"comment\"] > details.pt');box.open=true;"
                 "var b=box.querySelector('.more-body [data-lang=\"en\"]');var x=b.querySelector('.code-ref');"
                 "r.at=x?x.querySelector('.cr-at').textContent:'';r.rows=x?x.querySelectorAll('pre.glc-diff .dl').length:0;"
                 "r.marked=x?x.querySelectorAll('.dl-sel, .dl-mark').length:-1;"
                 "r.text=x?x.querySelector('.dl').textContent:'';r.visible=!!x&&x.querySelector('pre').checkVisibility();"
                 "r.pre=x?['light','dark'].map(function(th){document.documentElement.setAttribute('data-theme',th);"
                 "return getComputedStyle(x.querySelector('pre')).backgroundColor}):[];"
                 "r.paras=Array.prototype.map.call(b.querySelectorAll('p'),function(p){return p.textContent});"
                 "r.de=!!box.querySelector('.more-body [data-lang=\"de\"] .code-ref');"
                 "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def test_code_ref_shows_its_lines(self):
        p = Report()
        c = card(p.findings[0], [comment()])
        c['parts']['comment']['more'] = ['The counter starts at `src/a.ts:12`:\n\n`a.ts:12-13`\n\nso it never ends.',
                                         'Der Zähler beginnt bei `src/a.ts:12`:\n\n`a.ts:12-13`\n\nalso endet er nie.']
        p.cards = [c]
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        i = at_end(p.page)
        r = DoneMarkTest.run_page(self, p.page[:i] + self.REF_PROBE + p.page[i:])
        # the reference becomes the place's heading over its lines, on the code block of the comment lines, unmarked
        self.assertEqual(r['at'], 'a.ts:12-13')
        self.assertEqual((r['rows'], r['marked']), (2, 0))
        self.assertEqual(r['text'], '12 c')
        self.assertTrue(r['visible'])
        self.assertEqual(r['pre'], ['rgb(255, 255, 255)', 'rgb(24, 32, 41)'], 'the code block does not follow the theme')
        self.assertEqual(r['paras'], ['The counter starts at src/a.ts:12:', 'a.ts:12-13', 'so it never ends.'])
        self.assertTrue(r['de'], 'the German details show no code')


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class LocationLineTest(unittest.TestCase):
    """The location line takes the card's width and as few lines as it can: one when it fits, the path on a line of
    its own when only the path fits one, else the path starts beside the package and breaks after a slash. A hyphen is
    no break: at 400px both longer paths have one that fits the first line."""

    PATHS = {'F1': 'src/a.ts:11',
             'F2': 'src/lib/booking-session/appointment/reserve.ts:9',
             'F3': 'src/lib/services/booking-session/a-slot-picker-component/x.ts:42'}
    PROBE = ("<script>(function(){var r={};"
             "Array.prototype.forEach.call(document.querySelectorAll('#cards details.card'),function(c){c.open=true});"
             "setTimeout(function(){['F1','F2','F3'].forEach(function(id){"
             "var p=document.querySelector('#'+id+' > p.file'),pkg=p.querySelector('.package'),path=p.querySelector('.path');"
             "var tops=new Set();Array.prototype.forEach.call(path.getClientRects(),function(b){tops.add(Math.round(b.top))});"
             "var beside=path.getClientRects()[0].top<pkg.getBoundingClientRect().bottom;"
             "var w=document.createTreeWalker(path,NodeFilter.SHOW_TEXT),n,prev='',first=null,after='';"
             "while(!after&&(n=w.nextNode())){for(var i=0;i<n.length;i++){var g=document.createRange();g.setStart(n,i);"
             "g.setEnd(n,i+1);var t=g.getBoundingClientRect().top;if(first===null){first=t}else if(t>first+2){after=prev;break}"
             "prev=n.data[i]}}"
             "r[id]={lines:tops.size+(beside?0:1),beside:beside,breakAfter:after,text:p.innerText}});"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))},100)})()</script>")

    def layout(self, width):
        p = Report()
        p.findings = [finding('F1', package='otk-booking-dev', file=self.PATHS['F1']),
                      finding('F2', 'non-blocking', kind='improvement', package='otk-booking-dev', file=self.PATHS['F2']),
                      finding('F3', 'non-blocking', kind='improvement', package='otk-booking-dev', file=self.PATHS['F3'])]
        p.spec['verdict']['openBlockers'] = ['F1']
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        i = at_end(p.page)
        return DoneMarkTest.run_page(self, p.page[:i] + self.PROBE + p.page[i:], width=width)

    def test_a_line_that_fits_stays_one_line(self):
        r = self.layout(1280)
        for fid, path in self.PATHS.items():
            self.assertEqual(r[fid]['lines'], 1, (fid, r[fid]))
            self.assertIn(path, r[fid]['text'])

    def test_a_narrow_card_breaks_before_the_path_or_after_a_slash(self):
        r = self.layout(400)
        self.assertEqual((r['F1']['lines'], r['F1']['beside']), (1, True), r['F1'])
        self.assertEqual((r['F2']['lines'], r['F2']['beside'], r['F2']['breakAfter']), (2, False, ''), r['F2'])
        self.assertEqual((r['F3']['lines'], r['F3']['beside'], r['F3']['breakAfter']), (2, True, '/'), r['F3'])


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class TopicGroupTest(unittest.TestCase):
    """3.2 groups the cards by topic: every group always shows, in the order of topics, cross last; the filters decide
    the cards and the heading counts; a group without a shown card stays in place, dimmed, with "none"."""

    PROBE = ("<script>(function(){var q=function(s){return document.querySelector(s)},r={};"
             "var groups=function(){return Array.prototype.map.call(document.querySelectorAll('#cards > .topic-group'),"
             "function(g){return [g.id,g.classList.contains('zero'),g.querySelector('.topic-n [data-lang=\"en\"]').textContent,"
             "Array.prototype.map.call(g.querySelectorAll('details.card'),function(c){return c.id}).join(',')]})};"
             "r.start=groups();r.off=(q('#topic-T2 .topic-off')||{}).textContent||'';r.cross=q('#topic-cross .topic-head').textContent;"
             "q('.chip[data-filter=\"severity\"][data-value=\"blocking\"]').click();r.blocking=groups();"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def test_toc_lists_the_groups_under_the_findings(self):
        p = Report()
        p.spec['topics'] = [topic(), topic('T2', approach=False)]
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement', topic='cross')]
        p.frags['subject'] = subsec('goal') + subsec('approach') + topics_sub(('T1', 'T2')) + subsec('flow')
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        toc = p.page[p.page.index('<nav class="toc"'):p.page.index('</nav>')]
        sub3 = re.search(r'<a href="#findings">.*?<ol class="toc-sub3">(.*?)</ol>', toc, re.S)
        self.assertIsNotNone(sub3, toc)
        self.assertEqual(re.findall(r'href="#([^"]+)"', sub3.group(1)), ['topic-T1', 'topic-T2', 'topic-cross'])
        self.assertIn('<span data-lang="de">Übergreifend</span>', sub3.group(1))

    def test_groups_follow_the_topics_and_the_filters(self):
        p = Report()
        p.spec['topics'] = [topic(), topic('T2', approach=False)]
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement', topic='T2'),
                      finding('F3', 'non-blocking', kind='improvement', topic='cross')]
        p.frags['subject'] = subsec('goal') + subsec('approach') + topics_sub(('T1', 'T2')) + subsec('flow')
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        i = at_end(p.page)
        r = DoneMarkTest.run_page(self, p.page[:i] + self.PROBE + p.page[i:])
        self.assertEqual(r['start'], [['topic-T1', False, '1 blocking', 'F1'], ['topic-T2', False, '1 non-blocking', 'F2'],
                                      ['topic-cross', False, '1 non-blocking', 'F3']])
        self.assertIn('not part of the approach', r['off'])
        self.assertIn('Cross-cutting', r['cross'])
        self.assertEqual(r['blocking'], [['topic-T1', False, '1 blocking', 'F1'], ['topic-T2', True, 'none', ''],
                                         ['topic-cross', True, 'none', '']])


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class SwitchKeepsPlaceTest(unittest.TestCase):
    """The language switch and "Expand all details" keep the element under the reading line where it was."""

    HELPERS = ("Array.prototype.forEach.call(document.querySelectorAll('#cards details.card'),function(c){c.open=true});"
               "var line=function(){return document.querySelector('.topbar').getBoundingClientRect().bottom};"
               "var vis=function(s){return Array.prototype.filter.call(document.querySelectorAll(s),function(e){return e.getClientRects().length})[0]};"
               "var fails=[];var click=function(s){var e=document.querySelector(s),was=e.getAttribute('aria-pressed');e.click();"
               "if(e.id==='toggle-all'?e.getAttribute('aria-pressed')===was:(e.getAttribute('aria-pressed')!=='true'"
               "||(e.dataset.setLang&&document.documentElement.dataset.lang!==e.dataset.setLang))){fails.push(s)}};")

    def probe(self, html, body, height=900):
        i = at_end(html)
        # browser scroll anchoring off, as in Safari: the page itself must keep the place
        html = html[:i] + '<style>*{overflow-anchor:none}</style><div style="height:3000px"></div><script>(function(){' + self.HELPERS + body + \
            "r.switchFailed=fails;document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>" + html[i:]
        r = DoneMarkTest.run_page(self, html, height)
        self.assertEqual(r.pop('switchFailed'), [], 'the language switch or the expand-all button did not take effect')
        return r

    def review_report(self, repeat=40):
        p = Report()
        p.findings = [finding('F%d' % n) for n in range(1, 13)]
        p.spec['verdict']['openBlockers'] = [f['id'] for f in p.findings]
        p.cards = []
        for f in p.findings:
            c = card(f, [comment()])
            c['parts']['example'] = {'text': [long_core(repeat), 'DE ' + long_core(repeat)],
                                     'more': [long_text(repeat), 'DE ' + long_text(repeat)]}
            p.cards.append(c)
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        return p.page

    def test_card_title_stays_at_its_distance(self):
        r = self.probe(self.review_report(),
            "var el=function(){return vis('#F6 > summary')},r={};"
            "scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-40);scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-40);"
            "r.before=Math.round(el().getBoundingClientRect().top-line());"
            "click('#toggle-all');r.expand=Math.round(el().getBoundingClientRect().top-line());"
            "click('[data-set-lang=\"de\"]');r.lang=Math.round(el().getBoundingClientRect().top-line());")
        self.assertEqual(r['before'], 40)
        self.assertLessEqual(abs(r['expand'] - 40), 2, r)
        self.assertLessEqual(abs(r['lang'] - 40), 2, r)

    def test_without_a_title_on_screen_the_card_keeps_the_ratio(self):
        r = self.probe(self.review_report(80),
            "var el=function(){return vis('#F6')},r={};"
            "var ratio=function(){var b=el().getBoundingClientRect();return Math.round(100*(line()-b.top)/b.height)};"
            "var b=el().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);b=el().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);"
            "r.before=ratio();click('#toggle-all');r.after=ratio();")
        self.assertEqual(r['before'], 30)
        self.assertLessEqual(abs(r['after'] - 30), 2, r)

    def test_next_card_stays_when_the_line_is_in_the_tail_of_the_previous(self):
        r = self.probe(self.review_report(),
            "var el=function(){return vis('#F7')},r={};"
            "click('#toggle-all');"
            "scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-140);scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-140);"
            "var leaf=Array.prototype.some.call(document.querySelectorAll('#F6 dt[data-field]'),function(e){var b=e.getBoundingClientRect();return b.height&&b.top<=line()&&b.bottom>line()});"
            "var f6=vis('#F6').getBoundingClientRect();r.inTail=!leaf&&f6.top<=line()&&f6.bottom>line();"
            "r.before=Math.round(el().getBoundingClientRect().top-line());"
            "click('#toggle-all');r.after=Math.round(el().getBoundingClientRect().top-line());", height=400)
        self.assertTrue(r['inTail'], r)
        self.assertEqual(r['before'], 140)
        self.assertLessEqual(abs(r['after'] - 140), 2, r)

    def tall_neighbours(self):
        """Eight Blockers; F2's Evidence and F3's Example long, each with long details."""
        p = Report()
        p.findings = [finding('F%d' % n) for n in range(1, 9)]
        p.spec['verdict']['openBlockers'] = [f['id'] for f in p.findings]
        p.cards = [card(f, [comment()]) for f in p.findings]
        p.cards[1]['parts']['evidence'] = {'text': [long_core(20), 'DE ' + long_core(20)], 'more': [long_text(20), 'DE ' + long_text(20)]}
        p.cards[2]['parts']['example'] = {'text': [long_core(20), 'DE ' + long_core(20)], 'more': [long_text(20), 'DE ' + long_text(20)]}
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        return p.page

    def test_visible_card_title_stays_when_the_line_is_in_the_previous_field(self):
        r = self.probe(self.tall_neighbours(),
            "var el=function(){return vis('#F3 > summary')},f=function(){return vis('#F2 > dl > dd:nth-of-type(4)')},r={};"
            "var b=f().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);b=f().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);"
            "var c=el().getBoundingClientRect();r.fully=vis('#F3').getBoundingClientRect().bottom<=innerHeight;"
            "r.before=Math.round(c.top-line());"
            "click('#toggle-all');r.after=Math.round(el().getBoundingClientRect().top-line());")
        self.assertFalse(r['fully'], r)
        self.assertGreater(r['before'], 225)
        self.assertLessEqual(abs(r['after'] - r['before']), 2, r)

    def test_title_stays_with_the_browsers_own_anchoring_on(self):
        """Chrome and Firefox correct the scroll in the next frame, after the page's own correction."""
        html = self.tall_neighbours()
        i = at_end(html)
        html = html[:i] + '<div style="height:3000px"></div><script>(function(){' + self.HELPERS + \
            "var el=function(){return vis('#F3 > summary')},f=function(){return vis('#F2 > dl > dd:nth-of-type(4)')},r={};" \
            "var b=f().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);b=f().getBoundingClientRect();scrollTo(0,scrollY+b.top-line()+0.3*b.height);" \
            "setTimeout(function(){r.before=Math.round(el().getBoundingClientRect().top-line());click('#toggle-all');r.now=Math.round(el().getBoundingClientRect().top-line());" \
            "setTimeout(function(){r.later=Math.round(el().getBoundingClientRect().top-line());" \
            "r.switchFailed=fails;document.documentElement.setAttribute('data-probe',JSON.stringify(r))},300)},100)})()</script>" + html[i:]
        r = DoneMarkTest.run_page(self, html)
        self.assertEqual(r.pop('switchFailed'), [], 'the expand-all button did not take effect')
        self.assertLessEqual(abs(r['now'] - r['before']), 2, r)
        self.assertLessEqual(abs(r['later'] - r['before']), 2, r)

    def test_title_half_under_the_bar_stays(self):
        p = Report()
        p.findings = [finding('F%d' % n) for n in range(1, 9)]
        p.spec['verdict']['openBlockers'] = [f['id'] for f in p.findings]
        p.cards = [card(f, [comment()]) for f in p.findings]
        p.cards[5]['parts']['example']['more'] = [long_text(6), 'DE ' + long_text(6)]
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page,
            "var el=function(){return vis('#F6 > summary')},r={};"
            "scrollTo(0,scrollY+el().getBoundingClientRect().top-line()+8);scrollTo(0,scrollY+el().getBoundingClientRect().top-line()+8);"
            "var n=vis('#F7 > summary').getBoundingClientRect();r.nextOnScreen=n.top<innerHeight;"
            "r.before=Math.round(el().getBoundingClientRect().top-line());"
            "click('#toggle-all');r.expand=Math.round(el().getBoundingClientRect().top-line());")
        self.assertTrue(r['nextOnScreen'], r)
        self.assertEqual(r['before'], -8)
        self.assertLessEqual(abs(r['expand'] + 8), 2, r)

    def test_without_a_title_on_screen_the_first_field_label_stays(self):
        p = Report()
        p.findings = [finding('F%d' % n) for n in range(1, 9)]
        p.spec['verdict']['openBlockers'] = [f['id'] for f in p.findings]
        p.cards = [card(f, [comment()]) for f in p.findings]
        for c in p.cards:
            for k in ['example', 'reason', 'effort']:
                c['parts'][k] = {'text': [long_core(40), 'DE ' + long_core(40)],
                                  'more': [long_text(40) + ' `src/a.ts:11`', 'DE ' + long_text(40) + ' `src/a.ts:11`']}
        self.assertEqual(p.run(), 0, p.out)
        p.tmp.cleanup()
        r = self.probe(p.page,
            "var el=function(){return vis('#F6 dt[data-field=\"evidence\"]')},r={};"
            "scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-40);scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-40);"
            "r.titles=Array.prototype.filter.call(document.querySelectorAll('.card > summary'),function(s){var b=s.getBoundingClientRect();return b.bottom>line()&&b.top<innerHeight}).length;"
            "r.before=Math.round(el().getBoundingClientRect().top-line());"
            "click('#toggle-all');r.expand=Math.round(el().getBoundingClientRect().top-line());"
            "click('[data-set-lang=\"de\"]');r.lang=Math.round(el().getBoundingClientRect().top-line());")
        self.assertEqual(r['titles'], 0, r)
        self.assertEqual(r['before'], 40)
        self.assertLessEqual(abs(r['expand'] - 40), 2, r)
        self.assertLessEqual(abs(r['lang'] - 40), 2, r)

    def test_skeleton_subsection_stays(self):
        html = (HERE.parent / 'qubit-explanation-page' / 'page-skeleton.html').read_text()
        r = self.probe(html,
            "var el=function(){return vis('#concept-x')},r={};"
            "scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-30);scrollTo(0,scrollY+el().getBoundingClientRect().top-line()-30);"
            "r.before=Math.round(el().getBoundingClientRect().top-line());"
            "click('#toggle-all');r.expand=Math.round(el().getBoundingClientRect().top-line());"
            "click('[data-set-lang=\"de\"]');r.lang=Math.round(el().getBoundingClientRect().top-line());")
        self.assertEqual(r['before'], 30)
        self.assertLessEqual(abs(r['expand'] - 30), 2, r)
        self.assertLessEqual(abs(r['lang'] - 30), 2, r)


class SaveOutputTest(unittest.TestCase):
    def transcript(self, entries):
        f = tempfile.NamedTemporaryFile('w', suffix='.output', delete=False)
        for e in entries:
            f.write(json.dumps(e) + '\n')
        f.close()
        return f.name

    def say(self, text):
        return {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': text}]}}

    def handback(self, text):
        return {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'SubagentHandback', 'input': {'message': text}}]}}

    def test_short_final_text_is_saved(self):
        path = self.transcript([self.say('Plan: ' + 'x' * 900), self.say('# Summary\nClean.')])
        self.assertEqual(save_output.final_output(path), '# Summary\nClean.')

    def test_text_blocks_of_the_last_message_are_joined(self):
        part = lambda text: {'type': 'assistant', 'message': {'id': 'm2', 'content': [{'type': 'text', 'text': text}]}}
        path = self.transcript([self.say('earlier'), part('# Summary\nA.'), part('# Findings\nB.')])
        self.assertEqual(save_output.final_output(path), '# Summary\nA.\n\n# Findings\nB.')

    def test_missing_transcript_is_no_output(self):
        out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), '/nonexistent/x.output', '/tmp/never-written.md'],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 1, out.stdout + out.stderr)
        self.assertIn('no output found', out.stdout)
        self.assertNotIn('Traceback', out.stderr)

    def test_handback_wins_over_later_text(self):
        path = self.transcript([self.handback('# Summary\nHanded back.'), self.say('y' * 900)])
        self.assertEqual(save_output.final_output(path), '# Summary\nHanded back.')

    def test_no_output_exits_1_and_writes_nothing(self):
        path = self.transcript([{'type': 'user', 'message': {'content': 'go'}}])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, 'core.md')
            out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), path, str(target)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn('no output found', out.stdout)
            self.assertFalse(target.exists())

    def api_error(self, text='API Error: Request rejected (429)'):
        return {'type': 'assistant', 'isApiErrorMessage': True, 'message': {'content': [{'type': 'text', 'text': text}]}}

    def test_run_that_ended_on_an_api_error_exits_3(self):
        path = self.transcript([self.say('# Summary\nHalf done.'), self.api_error()])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, 'core.md')
            out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), path, str(target)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 3, out.stdout)
            self.assertIn('ended on an API error', out.stdout)
            self.assertEqual(target.read_text(), '# Summary\nHalf done.')
            self.assertNotIn('Half done', out.stdout)

    def test_api_error_alone_is_no_output(self):
        path = self.transcript([self.api_error()])
        self.assertIsNone(save_output.final_output(path))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, 'core.md')
            out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), path, str(target)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 3, out.stdout)
            self.assertIn('ended on an API error', out.stdout)
            self.assertFalse(target.exists())

    def test_api_error_before_a_later_output_is_no_failure(self):
        path = self.transcript([self.api_error(), self.say('# Summary\nDone.')])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, 'core.md')
            out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), path, str(target)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertEqual(target.read_text(), '# Summary\nDone.')

    def test_output_is_written_and_only_its_size_printed(self):
        output = '# Summary\nClean.\n\n# Findings\nNone.'
        path = self.transcript([self.say(output)])
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp, 'core.md')
            out = subprocess.run([sys.executable, str(HERE / 'save_output.py'), path, str(target)], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertEqual(target.read_text(), output)
            self.assertNotIn('Clean.', out.stdout)
            self.assertIn('saved %d characters' % len(output), out.stdout)


class DocsMatchCodeTest(unittest.TestCase):
    """The word lists the docs give the writers and the translator are the ones assemble.py checks."""

    def test_verdict_words(self):
        table = (HERE / 'SKILL.md').read_text()
        rows = [r.split('|')[4].strip() for r in table.splitlines()
                if r.startswith('| ') and r.count('|') == 6 and ' / ' in r.split('|')[4]]
        self.assertEqual([tuple(r.split(' / ')) for r in rows], list(assemble.VERDICTS.items()))
        tooling = ' '.join((HERE / 'tooling.md').read_text().split())
        m = re.search(r'German verdict words `assemble\.py` checks: (.*?)\. ', tooling)
        self.assertIsNotNone(m, 'tooling.md lists no German verdict words')
        de = [tuple(p.split(' / ')) for p in m.group(1).split(', ')]
        self.assertEqual(de, [(assemble.VERDICTS_DE[w], assemble.VERDICTS_DE[n]) for w, n in assemble.VERDICTS.items()])

    def forbidden(self, lang):
        doc = ' '.join((HERE / 'gitlab-comments.md').read_text().split())
        m = re.search(r'- %s: (.*?)(?= - [A-Z][a-z]+:|\. The writer| The writer)' % lang, doc)
        self.assertIsNotNone(m, 'gitlab-comments.md has no %s list' % lang)
        words = set(re.findall(r'`([^`]+)`', m.group(1))) - {'us-east-1', 'ihr'}  # the two the list names as passing
        if 'Ihr…' in words:
            words = words - {'Ihr…'} | {'Ihr' + e for e in ['', 'e', 'em', 'en', 'er', 'es']}
        if 'unser' in words and 'same endings' in m.group(1):
            words |= {'unser' + e for e in ['e', 'em', 'en', 'er', 'es']}
        return words

    VOCAB = {'English': 'you your yours I we our ours us let\'s please me my mine they them their he she it one',
             'German': 'du dich dir ich wir uns euch euer bitte dein deine deinem deinen deiner deines unser unsere unserem '
                       'unseren unserer unseres eure eurem euren eurer eures Sie Ihr Ihre Ihrem Ihren Ihrer Ihres Ihnen ihr '
                       'ihre mich mir mein meine sein seine man es'}

    def flagged(self, lang, word):
        en, de = ('The check fails for %s now.' % word, 'Der Test.') if lang == 'English' else ('The test.', 'Das betrifft %s heute.' % word)
        return assemble.addresses_person(en, de)

    def test_forbidden_words(self):
        for lang in ['English', 'German']:
            with self.subTest(lang=lang):
                doc = self.forbidden(lang)
                self.assertGreater(len(doc), 8)
                self.assertEqual(sorted(w for w in doc if not self.flagged(lang, w)), [], 'listed, but assemble.py lets them pass')
                code = {w for w in self.VOCAB[lang].split() if self.flagged(lang, w)}
                self.assertEqual(sorted(code - doc), [], 'assemble.py fails them, but the list does not name them')


class PromptSyncTest(unittest.TestCase):
    """SECRET_FILES, the INFL excludes, the patch gate and the reviewer prompt name the same secret files."""

    SECRETS = ['.production.env', '.staging.env', '.envrc']
    PROFILE_PY = HERE.parent / '_profiles' / 'profile.py'

    def setUp(self):
        # a profile folder and a repository of the tests' own, so the user's local profiles never decide the result
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        profiles = Path(self.tmp.name, 'profiles')
        (profiles / 'test' / 'repos' / 'r').mkdir(parents=True)
        (profiles / 'test' / 'config.json').write_text(json.dumps({'remotes': ['git.example.com']}))
        (profiles / 'test' / 'repos' / 'r' / 'config.json').write_text(json.dumps(
            {'remotes': ['git.example.com/g/r'], 'secretFiles': self.SECRETS}))
        (profiles / 'none').mkdir()
        self.repo = Path(self.tmp.name, 'repo')
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        subprocess.run(['git', '-C', str(self.repo), 'remote', 'add', 'origin', 'https://git.example.com/g/r.git'], check=True)
        self.env = dict(os.environ, QUBIT_PROFILES_DIR=str(profiles))
        self.no_profile_env = dict(os.environ, QUBIT_PROFILES_DIR=str(profiles / 'none'))

    def tooling(self):
        return (HERE / 'tooling.md').read_text()

    def sourced(self, name, env=None):
        """The elements of an array that scripts/secrets.sh defines, as bash expands it, with WT at the test repo."""
        run = subprocess.run(['bash', '-c', 'WT="$2"; . "$1"; printf "%%s\\n" "${%s[@]}"' % name, 'bash',
                              str(HERE / 'scripts' / 'secrets.sh'), str(self.repo)],
                             capture_output=True, text=True, check=True, env=env or self.env)
        return run.stdout.splitlines()

    def profile(self, *args, env=None):
        return subprocess.run([sys.executable, str(self.PROFILE_PY), *args], cwd=self.repo, capture_output=True,
                              text=True, check=True, env=env or self.env).stdout.strip()

    def test_without_a_matching_profile_the_secret_files_are_the_broad_fallback(self):
        names = self.sourced('SECRET_FILES', env=self.no_profile_env)
        self.assertEqual(names, self.profile('secret-files', env=self.no_profile_env).splitlines())
        for pattern in ['.env', '*.env', '.envrc', '*.pem']:
            self.assertIn(pattern, names)
        # secrets.sh repeats profile.py's fallback for the case that profile.py itself fails
        sh = (HERE / 'scripts' / 'secrets.sh').read_text()
        fallback = re.search(r"if \[ \$\{#SECRET_FILES\[@\]\} -eq 0 \]; then\n  SECRET_FILES=\((.*?)\)\n", sh, re.S).group(1)
        self.assertEqual(shlex.split(fallback), names)

    def test_infl_prompt_and_gate_name_the_secret_files(self):
        names = self.sourced('SECRET_FILES')
        self.assertEqual(names, self.SECRETS)
        infl = [e for e in self.sourced('INFL') if 'glob' in e]
        self.assertEqual(infl, [':(exclude,glob)**/' + n for n in names])
        # the orchestrator fills the prompt's placeholder from profile.py; it names the same excludes as INFL
        excludes = self.profile('secret-excludes')
        self.assertEqual(shlex.split(excludes), ['--'] + infl)
        prompt = (HERE / 'reviewer-prompt.md').read_text()
        self.assertIn('`<SECRET_EXCLUDES>`', prompt)
        self.assertIn('<SECRET_FILES>', prompt)
        self.assertEqual(re.findall(r"'(:\(exclude,glob\)[^']+)'", prompt), [])
        self.assertNotIn("':(exclude)<pattern", prompt)
        for script in sorted((HERE / 'scripts').glob('*.sh')):
            text = script.read_text()
            if script.name == 'secrets.sh' or not re.search(r'\$\{(SECRET_FILES|INFL)\[@\]\}', text):
                continue
            with self.subTest(script=script.name):
                self.assertIn('. "$(dirname "$0")/secrets.sh"', text)
                self.assertNotRegex(text, r'(?m)^\s*(SECRET_FILES|INFL)=\(')  # one source: secrets.sh
        self.assertIn('"${SECRET_FILES[@]}"', (HERE / 'scripts' / 'patch-inputs.sh').read_text())

    def test_patch_gate_stops_on_secret_files_and_unreadable_patches(self):
        gate = HERE / 'scripts' / 'patch-inputs.sh'
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp, 'r')
            git = lambda *a: subprocess.run(['git', '-C', str(repo)] + list(a), capture_output=True, text=True, check=True).stdout
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            git('remote', 'add', 'origin', 'https://git.example.com/g/r.git')
            (repo / 'x.ts').write_text('a\n')
            (repo / 'ops').mkdir()
            (repo / 'ops' / '.production.env').write_text('K=1\nL=2\nM=3\n')
            (repo / 'dir \u00e4').mkdir()
            (repo / 'dir \u00e4' / '.staging.env').write_text('D=1\n')
            (repo / '.empty.env').write_text('E=1\n')
            git('add', '-A')
            git('-c', 'user.email=t@t', '-c', 'user.name=t', 'commit', '-qm', 'init')
            patches = {}
            def cached(*flags):
                git('add', '-A'); out = git('diff', '--cached', *flags); git('reset', '-q', '--hard'); git('clean', '-qfd'); return out
            (repo / 'x.ts').write_text('b\n'); patches['ok'] = cached()
            (repo / '.empty.env').write_text('E=2\n'); patches['dummy env'] = cached()
            (repo / 'note .staging.env').write_text('n\n'); patches['lookalike'] = cached()
            (repo / 'ops' / '.production.env').write_text('K=2\nL=2\nM=3\n'); patches['secret'] = cached()
            (repo / 'ops' / '.production.env').unlink(); patches['delete'] = cached()
            (repo / 'dir \u00e4' / '.staging.env').write_text('D=2\n'); patches['quoted path'] = cached()
            git('mv', 'x.ts', '.envrc'); patches['rename to'] = cached('-M')
            git('mv', 'ops/.production.env', 'y.ts'); (repo / 'y.ts').write_text('K=2\nL=2\nM=3\n'); patches['rename from'] = cached('-M')
            (repo / 'z.ts').write_text('K=1\nL=2\nM=3\nN=4\n'); patches['copy from'] = cached('-C', '-C')
            patches['bad'] = 'garbage\n'
            self.assertIn('rename from ops/.production.env', patches['rename from'])
            self.assertIn('copy from ops/.production.env', patches['copy from'])
            # the last two run without a matching profile: the broad fallback stops a dummy env file too
            cases = [('ok', 0, self.env), ('dummy env', 0, self.env), ('lookalike', 0, self.env), ('secret', 1, self.env),
                     ('delete', 1, self.env), ('quoted path', 1, self.env), ('rename to', 1, self.env),
                     ('rename from', 1, self.env), ('copy from', 1, self.env), ('bad', 1, self.env),
                     ('ok', 0, self.no_profile_env), ('dummy env', 1, self.no_profile_env)]
            for i, (name, want, env) in enumerate(cases):
                with self.subTest(patch=name, profile=env is self.env):
                    pf = Path(tmp, name.replace(' ', '-') + '.patch'); pf.write_text(patches[name])
                    sp = Path(tmp, 'sp-%d-%s' % (i, name.replace(' ', '-')))
                    for d in ['inputs', 'checks']:
                        (sp / d).mkdir(parents=True)
                    run = subprocess.run(['bash', str(gate), str(sp), str(repo), str(pf), 'p'], capture_output=True, text=True,
                                         env=env)
                    self.assertEqual(run.returncode, want, (run.stdout, run.stderr))
                    self.assertEqual((sp / 'inputs' / 'change.diff').exists(), want == 0)

    def test_repo_rules_collects_the_instruction_files_above_every_changed_path(self):
        block = re.search(r'^### Repo rules.*?```bash\n(.*?)```', self.tooling(), re.S | re.M)
        self.assertIsNotNone(block, 'tooling.md has no Repo rules block')
        shells = [sh for sh in ['bash', 'zsh'] if shutil.which(sh)]
        self.assertTrue(shells)
        for sh in shells:
            with self.subTest(shell=sh), tempfile.TemporaryDirectory() as tmp:
                repo, sp = Path(tmp, 'r'), Path(tmp, 'sp')
                for p in ['CLAUDE.md', 'server/CLAUDE.md', 'server/AGENTS.md', 'server/src/x/a.ts',
                          'other/CLAUDE.md', 'dir ä/CLAUDE.md', 'dir ä/b.ts', 'gone/CLAUDE.md']:
                    (repo / p).parent.mkdir(parents=True, exist_ok=True)
                    (repo / p).write_text(p + '\n')
                (sp / 'inputs').mkdir(parents=True)
                (sp / 'inputs' / 'change.files.txt').write_text(
                    'M\tserver/src/x/a.ts\nR100\told/b.ts\tdir ä/b.ts\nD\tgone/c.ts\n')
                script = block.group(1).replace('SP=<absolute scratchpad path>', 'SP=' + shlex.quote(str(sp)))
                run = subprocess.run([sh, '-c', script], cwd=repo, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                got = sorted(p.name for p in (sp / 'inputs' / 'sources' / 'rules').iterdir())
                self.assertEqual(got, sorted(['CLAUDE.md', 'server__CLAUDE.md', 'server__AGENTS.md',
                                              'dir ä__CLAUDE.md', 'gone__CLAUDE.md']))
                self.assertEqual((sp / 'inputs' / 'sources' / 'rules' / 'server__CLAUDE.md').read_text(), 'server/CLAUDE.md\n')

    def test_state_files_stay_outside_inputs(self):
        for doc in ['SKILL.md', 'tooling.md', 'report-sections.md', 'reviewer-prompt.md']:
            text = (HERE / doc).read_text()
            for f in ['dispatch.txt', 'trace.md', 'ranking.txt']:
                with self.subTest(doc=doc, f=f):
                    self.assertNotIn('inputs/' + f, text)
        prompt = ' '.join((HERE / 'reviewer-prompt.md').read_text().split())
        self.assertIn('read only <scratchpad path>/inputs/', prompt)
        self.assertNotIn('A pre-computed copy is in <scratchpad path>.', prompt)


class SaveRunScriptTest(unittest.TestCase):
    """scripts/save-run.sh: an update of an earlier report keeps the earlier raw outputs and puts the new ones in a
    subfolder of their own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.wt, self.sp = t / 'wt', t / 'sp'
        subprocess.run(['git', 'init', '-q', str(self.wt)], check=True)
        for sub in ['reviews', 'report', 'state']:
            (self.sp / sub).mkdir(parents=True)
        (self.sp / 'report' / 'findings.json').write_text('{}')

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, *args):
        return subprocess.run(['bash', str(HERE / 'scripts' / 'save-run.sh'), str(self.sp), str(self.wt), 'review-runs', 'n'] + list(args),
                              capture_output=True, text=True)

    def test_update_puts_new_raw_outputs_in_a_subfolder(self):
        (self.sp / 'reviews' / 'core.md').write_text('first run')
        self.assertEqual(self.save('no').returncode, 0)
        (self.sp / 'reviews' / 'core.md').write_text('second run')
        out = self.save('yes', 'rerun-abcd1234')
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        run = self.wt / 'review-runs' / 'n'
        self.assertEqual((run / 'core.md').read_text(), 'first run')
        self.assertEqual((run / 'rerun-abcd1234' / 'core.md').read_text(), 'second run')

    def test_update_keeps_the_earlier_state_and_inputs(self):
        (self.sp / 'reviews' / 'core.md').write_text('first run')
        (self.sp / 'state' / 'trace.md').write_text('first trace')
        self.assertEqual(self.save('no').returncode, 0)
        (self.sp / 'state' / 'trace.md').write_text('second trace')
        self.assertEqual(self.save('yes', 'rerun-abcd1234').returncode, 0)
        run = self.wt / 'review-runs' / 'n'
        self.assertEqual((run / 'state' / 'trace.md').read_text(), 'first trace')
        self.assertEqual((run / 'rerun-abcd1234' / 'state' / 'trace.md').read_text(), 'second trace')

    def test_without_subfolder_raw_outputs_go_to_the_run_folder(self):
        (self.sp / 'reviews' / 'core.md').write_text('first run')
        self.assertEqual(self.save('no').returncode, 0)
        self.assertEqual((self.wt / 'review-runs' / 'n' / 'core.md').read_text(), 'first run')


class UpdateInNewWorktreeTest(unittest.TestCase):
    """find_runs.py finds the earlier runs of a subject in every REVIEW- worktree, newest first; scripts/copy-run.sh
    copies one whole into a new worktree for an update there (worktree.md, Update)."""

    URL = 'https://git.example.org/team/app/-/merge_requests/7'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.repo = t / 'repo'
        git = lambda *a: subprocess.run(['git', '-C', str(self.repo), *a], check=True, capture_output=True)
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        git('-c', 'user.email=t@example.org', '-c', 'user.name=t', 'commit', '-q', '--allow-empty', '-m', 'init')
        self.wts = {}
        for name in ['REVIEW-x-branch', 'REVIEW-x-branch-abc1234', 'FEAT-x-own']:
            git('worktree', 'add', '-q', '--detach', str(t / name))
            self.wts[name] = t / name

    def tearDown(self):
        self.tmp.cleanup()

    def run_folder(self, wt, name, url=URL, published=True, runs=None, date='2026-11-01'):
        d = self.wts[wt] / 'review-runs' / name / 'report'
        d.mkdir(parents=True)
        meta = {'state': 'a' * 40, 'published': published, 'date': date, 'reportUrl': 'https://claude.ai/artifact/' + name}
        if runs:
            meta['runs'] = runs
        d.joinpath('findings.json').write_text(json.dumps({'meta': meta, 'mrUrl': url}))
        (self.wts[wt] / 'review-runs' / (name + '.html')).write_text('<p>report</p>')
        return d.parent

    def find(self, key=URL):
        out = subprocess.run([sys.executable, '-I', str(HERE / 'find_runs.py'), str(self.repo), key], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return [l.split('\t') for l in out.stdout.splitlines()]

    def test_finds_runs_in_every_review_worktree_newest_first(self):
        self.run_folder('REVIEW-x-branch', 'old', date='2026-10-20')
        self.run_folder('REVIEW-x-branch-abc1234', 'new', runs=[{'date': '2026-11-30'}, {'date': '2026-12-01'}])
        self.run_folder('REVIEW-x-branch-abc1234', 'other-mr', url=self.URL.replace('/7', '/8'))
        self.run_folder('FEAT-x-own', 'not-a-review')
        rows = self.find()
        self.assertEqual([r[1] for r in rows], ['new', 'old'])
        self.assertEqual(rows[0][3:6], ['yes', '2', '2026-12-01'])
        self.assertTrue(rows[0][0].endswith('REVIEW-x-branch-abc1234'))

    def test_subject_without_url_matches_by_meta_subject(self):
        d = self.wts['REVIEW-x-branch'] / 'review-runs' / 'b' / 'report'
        d.mkdir(parents=True)
        d.joinpath('findings.json').write_text(json.dumps({'meta': {'subject': 'branch feat/x', 'date': '2026-11-01'}}))
        self.assertEqual([r[1] for r in self.find('branch feat/x')], ['b'])
        self.assertEqual(self.find(), [])

    def test_copy_run_copies_the_folder_whole_and_leaves_the_old_one(self):
        old = self.run_folder('REVIEW-x-branch', 'run-a')
        (old / 'core.md').write_text('first run')
        new = self.wts['REVIEW-x-branch-abc1234']
        out = subprocess.run(['bash', str(HERE / 'scripts' / 'copy-run.sh'), str(self.wts['REVIEW-x-branch']), str(new),
                              'review-runs', 'run-a'], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual((new / 'review-runs' / 'run-a' / 'core.md').read_text(), 'first run')
        self.assertTrue((new / 'review-runs' / 'run-a.html').exists())
        self.assertTrue((old / 'core.md').exists())
        again = subprocess.run(['bash', str(HERE / 'scripts' / 'copy-run.sh'), str(self.wts['REVIEW-x-branch']), str(new),
                                'review-runs', 'run-a'], capture_output=True, text=True)
        self.assertEqual(again.returncode, 1)
        self.assertIn('exists', again.stdout)


class SourcesScriptTest(unittest.TestCase):
    """scripts/sources.sh writes the commit messages and the MR description; a failed glab stops the review."""

    def run_script(self, glab_exit):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo, sp, bin_ = Path(tmp.name, 'r'), Path(tmp.name, 'sp'), Path(tmp.name, 'bin')
        git = lambda *a: subprocess.run(['git', '-C', str(repo), '-c', 'user.email=t@t', '-c', 'user.name=t'] + list(a),
                                        capture_output=True, text=True, check=True)
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(repo)], check=True)
        (repo / 'a.ts').write_text('a\n'); git('add', '-A'); git('commit', '-qm', 'base')
        git('checkout', '-qb', 'feature')
        for i, msg in enumerate(['dev: first\n\nWhy it changes.', 'dev: second']):
            (repo / ('b%d.ts' % i)).write_text('b\n'); git('add', '-A'); git('commit', '-qm', msg)
        (sp / 'state').mkdir(parents=True)
        (sp / 'state' / 'target.env').write_text("REMOTE=''\nTGT=main\n")
        bin_.mkdir()
        mr = {'iid': 7, 'title': 'Add it', 'web_url': 'https://git.example/g/p/-/merge_requests/7', 'author': {'username': 'dev'},
              'source_branch': 'feature', 'target_branch': 'main', 'description': "Body with $SP and 'quotes'.", 'sha': 'abc123'}
        (bin_ / 'glab').write_text('#!/bin/sh\n%s\n' % ("cat <<'J'\n%s\nJ" % json.dumps(mr) if glab_exit == 0 else 'exit 1'))
        (bin_ / 'glab').chmod(0o755)
        env = dict(os.environ, PATH=str(bin_) + os.pathsep + os.environ['PATH'])
        run = subprocess.run(['bash', str(HERE / 'scripts' / 'sources.sh'), str(sp), str(repo), '7'], capture_output=True, text=True, env=env)
        return run, sp

    def test_writes_commit_messages_and_mr_description(self):
        run, sp = self.run_script(0)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        commits = (sp / 'inputs' / 'sources' / 'commit-messages.txt').read_text()
        self.assertIn('Why it changes.', commits)
        self.assertIn('dev: second', commits)
        self.assertNotIn('base', commits)
        desc = (sp / 'inputs' / 'sources' / 'mr-description.md').read_text()
        self.assertTrue(desc.startswith('# MR !7: Add it'))
        self.assertIn("Body with $SP and 'quotes'.", desc)
        self.assertIn('mrUrl https://git.example/g/p/-/merge_requests/7', run.stdout)
        self.assertIn('sha abc123', run.stdout)

    def test_failed_glab_stops(self):
        run, sp = self.run_script(1)
        self.assertEqual(run.returncode, 1)
        self.assertIn('stop and ask the user', run.stdout)
        self.assertFalse((sp / 'inputs' / 'sources' / 'mr-description.md').exists())


class NodeErrorTest(unittest.TestCase):
    def test_node_error_gives_location_and_message(self):
        err = '/x/inline.js:57\n  foo(\n     ^\n\nSyntaxError: missing ) after argument list\n    at ...\n'
        self.assertEqual(assemble.node_error(err), '/x/inline.js:57 SyntaxError: missing ) after argument list')
        self.assertIn('without a message', assemble.node_error(''))


class ParseDiffTest(unittest.TestCase):
    # quoted non-ASCII paths
    def test_quoted_path(self):
        diff = ('diff --git a/first.ts b/first.ts\n--- a/first.ts\n+++ b/first.ts\n@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n'
                'diff --git "a/\\303\\244.ts" "b/\\303\\244.ts"\n--- "a/\\303\\244.ts"\n+++ "b/\\303\\244.ts"\n@@ -1,2 +1,3 @@\n x\n+y\n z\n')
        files = assemble.parse_diff(diff)
        self.assertEqual(files['first.ts']['new'][2], (3, 2))
        self.assertEqual(files['first.ts']['new'][3], (3, 3))
        self.assertNotIn(4, files['first.ts']['new'])
        self.assertEqual(files['ä.ts']['new'][2], (2, 2))

    def test_path_with_spaces_from_real_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = lambda *a: subprocess.run(['git', '-C', tmp] + list(a), capture_output=True, text=True, check=True).stdout
            run('init', '-q')
            run('config', 'user.email', 't@t'); run('config', 'user.name', 't')
            Path(tmp, 'x y.md').write_text('a\n')
            Path(tmp, 'ä.md').write_text('a\n')
            run('add', '.'); run('commit', '-qm', 'a')
            Path(tmp, 'x y.md').write_text('a\nb\n')
            Path(tmp, 'ä.md').write_text('a\nb\n')
            files = assemble.parse_diff(run('diff', 'HEAD'))
        self.assertEqual(files['x y.md']['new'][2], (2, 2))
        self.assertEqual(files['ä.md']['new'][2], (2, 2))



class PushedFilesTest(unittest.TestCase):
    def test_pushed_files_cut_at_the_limit(self):
        items = [json.dumps('x' * 10)] * 10
        files = assemble.pushed_files('findings', items, 'V', limit=50)
        self.assertGreater(len(files), 1)
        self.assertEqual(list(files)[0], 'findings-1.js')
        self.assertEqual(sum(f.count('"xxxxxxxxxx"') for f in files.values()), 10)

    def test_pushed_files_one_file_keeps_the_plain_name(self):
        self.assertEqual(list(assemble.pushed_files('findings', ['1', '2'], 'V')), ['findings.js'])


class ColdReadTest(unittest.TestCase):
    """notes.coldRead records the cold read of the GitLab comments (gitlab-comments.md, Cold read)."""

    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def run_ok(self):
        rc = self.p.run()
        self.assertEqual(rc, 0, self.p.out)
        return self.p.out

    def run_fails(self, text):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        self.assertIn(text, self.p.out)

    def test_items_fixed_and_left_pass(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, rounds=2, ref=2, excess=1, calque=1,
                                                     left=['F1 calque: the German term is the glossary word'])
        self.run_ok()

    def test_missing_fails_before_publish(self):
        self.p.cold_read = False
        self.run_fails('notes.coldRead missing')

    def test_missing_passes_with_note_after_publish(self):
        self.p.cold_read = False
        self.p.spec['meta']['published'] = True
        self.assertIn('cold read missing: published before the cold read existed', self.run_ok())

    def test_not_needed_without_comments(self):
        self.p.cold_read = False
        self.p.spec['meta']['subjectType'] = 'files'
        self.p.spec['gitlab'] = False
        self.p.spec['verdict']['word'] = 'not yet'
        self.p.spec.pop('manual')
        self.p.manual = False
        rc = self.p.run()
        self.assertNotIn('coldRead', self.p.out)
        self.assertNotIn('cold read', self.p.out, rc)

    def test_wrong_shape_fails(self):
        self.p.spec['notes']['coldRead'] = dict(cold_read(1), items={'ref': 0, 'calque': 0})
        self.run_fails('notes.coldRead must be')

    def test_third_round_fails(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, rounds=3)
        self.run_fails('notes.coldRead must be')

    def test_comment_count_differs_fails(self):
        self.p.spec['notes']['coldRead'] = cold_read(2)
        self.run_fails('notes.coldRead.comments is 2, but data.json holds 1 GitLab comments')

    def test_card_count_differs_fails(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, cards=2)
        self.run_fails('notes.coldRead.cards is 2, but data.json holds 1 cards')

    def test_counts_stay_as_read_after_the_publish(self):
        """A finding withdrawn after the publish takes its comment and card out of data.json; one added brings more:
        the counts of the rounds before the publish stay as they were."""
        self.p.spec['meta']['published'] = True
        self.p.spec['notes']['withdrawn'] = ['F2: answered by the author after the publish']
        self.p.spec['notes']['coldRead'] = cold_read(2, cards=2)
        self.run_ok()
        self.p.spec['notes']['withdrawn'] = []
        self.p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        self.p.spec['notes']['coldRead'] = cold_read(1, cards=1)
        self.run_ok()

    def test_unaccounted_item_fails(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, ref=2, fixed=1)
        self.run_fails('fixed (1) plus left (0) is not the 2 items')

    def test_left_needs_finding_type_and_reason(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, ref=1, fixed=0, left=['F9 ref: no such finding'])
        self.run_fails("notes.coldRead.left 'F9 ref: no such finding' is not")
        self.p.spec['notes']['coldRead'] = cold_read(1, ref=1, fixed=0, left=['F1 tone: other type'])
        self.run_fails("notes.coldRead.left 'F1 tone: other type' is not")

    def test_excess_item_counts(self):
        self.p.spec['notes']['coldRead'] = cold_read(1, excess=2, fixed=1, left=['F1 excess: the example is the evidence'])
        self.run_ok()


class MethodColdReadTest(unittest.TestCase):
    """The method section names the cold read in each language (report-sections.md, 4.2)."""

    def setUp(self):
        self.p = Report()
        self.cr = cold_read(1, ref=2, calque=1, fixed=2, left=['F1 ref: an identifier the rule allows'])
        self.p.spec['notes']['coldRead'] = self.cr
        self.p.method_cold_read = False

    def tearDown(self):
        self.p.tmp.cleanup()

    def method(self, en, de):
        self.p.frags['method'] = twin('<p>Method.</p>', '<p>Methode.</p>') + twin('<p>%s</p>' % en, '<p>%s</p>' % de)

    def run_fails(self, *texts):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        for t in texts:
            self.assertIn(t, self.p.out)

    def test_named_in_both_languages_passes(self):
        self.method('Cold read: 1 comment read, 2 fixed, F1 left.', 'Kalt-Lesen: 1 Kommentar gelesen, 2 behoben, F1 offen.')
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_missing_counts_fail_in_english(self):
        self.method('Cold read done, F1 left.', 'Kalt-Lesen: 1 Kommentar gelesen, 2 behoben, F1 offen.')
        self.run_fails('method.html: the en text does not name the cold read (notes.coldRead): the 1 comments read; '
                       'the 1 cards read; the 2 items fixed')

    def test_missing_counts_fail_in_german(self):
        self.method('Cold read: 1 comment read, 2 fixed, F1 left.', 'Kalt-Lesen erledigt, F1 offen.')
        self.run_fails('the de text does not name the cold read', 'the 1 comments read; the 1 cards read; the 2 items fixed')

    def test_missing_left_id_fails_in_english(self):
        self.method('Cold read: 1 comment read, 2 fixed, one left.', 'Kalt-Lesen: 1 Kommentar gelesen, 2 behoben, F1 offen.')
        self.run_fails('the en text does not name the cold read (notes.coldRead): F1, which has an item left')

    def test_missing_left_id_fails_in_german(self):
        self.method('Cold read: 1 comment read, 2 fixed, F1 left.', 'Kalt-Lesen: 1 Kommentar gelesen, 2 behoben, eins offen.')
        self.run_fails('the de text does not name the cold read (notes.coldRead): F1, which has an item left')

    def test_count_inside_another_number_does_not_count(self):
        self.method('Cold read of 12 comments, 22 fixed, F1 left.', 'Kalt-Lesen: 1 Kommentar gelesen, 2 behoben, F1 offen.')
        self.run_fails('the en text does not name the cold read (notes.coldRead): the 1 comments read; the 1 cards read; '
                       'the 2 items fixed')

    def test_no_check_without_a_cold_read(self):
        self.p.spec['notes'].pop('coldRead')
        self.p.cold_read = False
        self.p.spec['meta']['published'] = True
        self.assertEqual(self.p.run(), 0, self.p.out)


class MethodWithdrawnTest(unittest.TestCase):
    """The method section names every id withdrawn after publish in each language (report-sections.md, 4.2)."""

    def setUp(self):
        self.p = Report()
        self.p.findings = [finding('F1'), finding('F3', severity='non-blocking', kind='nit')]
        self.p.spec['meta']['published'] = True
        self.p.spec['notes']['withdrawn'] = ['F2: merged into F1 after the first publish']
        self.p.method_withdrawn = False

    def tearDown(self):
        self.p.tmp.cleanup()

    def method(self, en, de):
        self.p.frags['method'] = twin('<p>Method.</p>', '<p>Methode.</p>') + twin('<p>%s</p>' % en, '<p>%s</p>' % de)

    def test_named_in_both_languages_passes(self):
        self.method('F2 was merged into F1.', 'F2 ging in F1 auf.')
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_missing_in_english_fails(self):
        self.method('One finding was merged into F1.', 'F2 ging in F1 auf.')
        self.assertEqual(self.p.run(), 1, self.p.out)
        self.assertIn('method.html: the en text does not name F2, withdrawn after publish (notes.withdrawn; '
                      'report-sections.md, 4.2)', self.p.out)
        self.assertNotIn('the de text does not name F2', self.p.out)

    def test_missing_in_german_fails(self):
        self.method('F2 was merged into F1.', 'Ein Finding ging in F1 auf.')
        self.assertEqual(self.p.run(), 1, self.p.out)
        self.assertIn('method.html: the de text does not name F2, withdrawn after publish', self.p.out)

    def test_no_check_without_withdrawn(self):
        self.p.findings = [finding('F1'), finding('F2', severity='non-blocking', kind='nit')]
        self.p.spec['notes']['withdrawn'] = []
        self.assertEqual(self.p.run(), 0, self.p.out)


class PlaceholderTest(unittest.TestCase):
    """No TODO-DE is left in data.json, a fragment or manual.json (tooling.md, Translators)."""

    def setUp(self):
        self.p = Report()
        self.c = card(self.p.findings[0], [comment()])
        self.p.cards = [self.c]

    def tearDown(self):
        self.p.tmp.cleanup()

    def run_fails(self, text):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        self.assertIn(text, self.p.out)

    def test_filled_report_passes(self):
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_data_field_fails(self):
        self.c['t'][1] = 'TODO-DE'
        self.run_fails('F1: t[1] in data.json holds the placeholder TODO-DE: the translator fills it')

    def test_field_text_fails(self):
        self.c['parts']['reason']['text'][1] = 'TODO-DE'
        self.run_fails('F1: parts.reason.text[1] in data.json holds the placeholder TODO-DE')

    def test_field_more_fails(self):
        self.c['parts']['evidence']['more'][1] = '`src/a.ts:11` gelesen. TODO-DE'
        self.run_fails('F1: parts.evidence.more[1] in data.json holds the placeholder TODO-DE')

    def test_gitlab_text_fails(self):
        self.c['gitlab'][0]['text'][1] = 'TODO-DE'
        self.run_fails('F1: gitlab[0].text[1] in data.json holds the placeholder TODO-DE')

    def test_fragment_fails(self):
        self.p.frags['questions'] = twin('<p>No open questions.</p>', '<p>TODO-DE</p>')
        self.run_fails('questions.html line 1 holds the placeholder TODO-DE: the translator fills it')

    def test_manual_json_fails(self):
        self.p.manual = manual_json(self.p.spec['manual'])
        self.p.manual['steps'][0]['expect'][1] = 'TODO-DE'
        self.run_fails('manual.json M1.expect[1] holds the placeholder TODO-DE')


COLD_DIFF ="""diff --git a/src/a.ts b/src/a.ts
index 1..2 100644
--- a/src/a.ts
+++ b/src/a.ts
@@ -10,4 +10,4 @@
 keep 10
-gone 11
+new 11
 keep 12
 keep 13
"""


class ColdReadInputTest(unittest.TestCase):
    """cold_read_input.py: the comments beside their code and the cards' visible text, labelled without ids, one
    language per packet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sp = Path(self.tmp.name)
        self.wt = self.sp / 'wt'
        (self.wt / 'src').mkdir(parents=True)
        (self.wt / 'src' / 'a.ts').write_text(''.join('line %d\n' % n for n in range(1, 41)))
        (self.sp / 'report').mkdir()
        (self.sp / 'inputs' / 'sources').mkdir(parents=True)
        (self.sp / 'inputs' / 'change.diff').write_text(COLD_DIFF)
        self.cards = [
            card(finding('F1'), [comment(startLine=11, endLine=12, en='EN one `x`.', de='DE eins `x`.')]),
            card(finding('F2', severity='non-blocking', kind='improvement'), [comment(startLine=11, side='old', en='EN old.', de='DE alt.'),
                                                 comment(anchor='file', startLine=30, en='EN file.', de='DE Datei.')]),
            card(finding('F3', severity='non-blocking', kind='nit'), [comment(path=None, startLine=None, anchor='mr', en='EN mr.', de='DE MR.')]),
        ]
        self.write()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self):
        (self.sp / 'report' / 'data.json').write_text(json.dumps(self.cards, ensure_ascii=False))
        findings = [finding(c['id'], severity=c['severity'], kind=c['kind']) for c in self.cards]
        (self.sp / 'report' / 'findings.json').write_text(json.dumps({'findings': findings}, ensure_ascii=False))

    def call(self, *args):
        out = subprocess.run([sys.executable, '-I', str(HERE / 'cold_read_input.py'), *args], capture_output=True, text=True)
        return out.returncode, out.stdout + out.stderr

    def build(self, *extra):
        rc, out = self.call(str(self.sp / 'report'), str(self.wt), *extra)
        self.assertEqual(rc, 0, out)
        return out

    def state(self, name):
        return (self.sp / 'state' / name).read_text()

    def test_labels_carry_no_id_or_severity(self):
        self.build()
        en = self.state('cold-read-input-en.md')
        self.assertEqual(re.findall(r'^## (C\d+)', en, flags=re.M), ['C1', 'C2', 'C3', 'C4'])
        for word in ('F1', 'F2', 'F3', 'blocking', 'non-blocking', 'problem', 'improvement', 'nit'):
            self.assertIsNone(re.search(r'\b%s\b' % re.escape(word), en), word)
        self.assertNotIn('**', en)
        labels = json.loads(self.state('cold-read-labels.json'))
        self.assertEqual([labels[k]['finding'] for k in ('C1', 'C2', 'C3', 'C4')], ['F1', 'F2', 'F2', 'F3'])

    def test_cards_show_title_and_cores_only(self):
        self.build()
        en = self.state('cold-read-input-en.md')
        cards = en.split('# Cards')[1]
        self.assertEqual(re.findall(r'^## (K\d+)', cards, flags=re.M), ['K1', 'K2', 'K3'])
        self.assertIn('Title: Title', cards)
        self.assertIn('Context: Card context.', cards)
        # the words the page puts before the evidence and the effort, from findings.json, as the reader of the page sees them
        self.assertIn('Evidence: Traced in the code · Card evidence.', cards)
        self.assertIn('Effort: Small · Card effort.', cards)
        self.assertNotIn('The path runs through', cards)  # details stay out
        self.assertNotIn('Karte', cards)
        labels = json.loads(self.state('cold-read-labels.json'))
        self.assertEqual([labels[k]['finding'] for k in ('K1', 'K2', 'K3')], ['F1', 'F2', 'F3'])
        (self.sp / 'state' / 'cold-read-en.md').write_text('## C1\nclaim: …\nok\n')
        rc, out = self.call('--de', str(self.sp / 'report'), str(self.wt))
        self.assertEqual(rc, 0, out)
        self.assertIn('Kontext: Karte context.', self.state('cold-read-input-de.md'))
        self.assertIn('Beleg: Im Code nachvollzogen · Karte evidence.', self.state('cold-read-input-de.md'))

    def test_second_round_keeps_changed_cards_only(self):
        self.build()
        self.cards[1]['parts']['example']['text'] = ['A changed core.', 'Ein geänderter Kern.']
        self.cards[2]['parts']['effort']['more'] = ['Changed details only.', 'Nur die Details geändert.']
        self.write()
        out = self.build('--name', 'cold-read-2', '--since', 'cold-read')
        self.assertIn('0 comments, 1 cards', out)
        self.assertIn('A changed core.', self.state('cold-read-2-input-en.md'))

    def test_sections_split_by_language(self):
        self.build()
        en = self.state('cold-read-input-en.md')
        self.assertIn('EN one', en)
        self.assertNotIn('DE eins', en)
        self.assertFalse((self.sp / 'state' / 'cold-read-input-de.md').exists())

    def test_german_only_after_english_notes(self):
        self.build()
        rc, out = self.call('--de', str(self.sp / 'report'), str(self.wt))
        self.assertEqual(rc, 1, out)
        self.assertIn('write the English notes to', out)
        (self.sp / 'state' / 'cold-read-en.md').write_text('## C1\nclaim: …\nok\n')
        rc, out = self.call('--de', str(self.sp / 'report'), str(self.wt))
        self.assertEqual(rc, 0, out)
        de = self.state('cold-read-input-de.md')
        self.assertIn('DE eins', de)
        self.assertNotIn('EN one', de)

    def test_line_range_marked_from_worktree(self):
        self.build()
        c1 = self.state('cold-read-input-en.md').split('## C2')[0]
        self.assertIn('src/a.ts:11–12', c1)
        self.assertIn('>11 | line 11', c1)
        self.assertIn('>12 | line 12', c1)
        self.assertIn(' 13 | line 13', c1)
        self.assertIn('  1 | line 1\n', c1)
        self.assertIn(' 24 | line 24', c1)
        self.assertNotIn('line 25', c1)

    def test_old_side_from_diff(self):
        self.build()
        c2 = self.state('cold-read-input-en.md').split('## C2')[1].split('## C3')[0]
        self.assertIn('old side', c2)
        self.assertIn('>11 | gone 11', c2)
        self.assertIn(' 10 | keep 10', c2)
        self.assertNotIn('line 11', c2)

    def test_file_anchor_shows_its_line(self):
        self.build()
        c3 = self.state('cold-read-input-en.md').split('## C3')[1].split('## C4')[0]
        self.assertIn('src/a.ts:30', c3)
        self.assertIn('>30 | line 30', c3)

    def test_mr_anchor_gets_description_or_says_none(self):
        self.build()
        c4 = self.state('cold-read-input-en.md').split('## C4')[1]
        self.assertIn('no merge request description', c4)
        self.assertNotIn(' | ', c4)
        (self.sp / 'inputs' / 'sources' / 'mr-description.md').write_text('# MR !1: Add counts\n\nCounts things.\n')
        self.build()
        c4 = self.state('cold-read-input-en.md').split('## C4')[1]
        self.assertIn('Counts things.', c4)

    def test_fence_holds_a_suggestion_block(self):
        self.cards[0]['gitlab'][0]['text'][0] = 'Reword.\n\n```suggestion:-0+0\nnew\n```'
        self.write()
        self.build()
        c1 = self.state('cold-read-input-en.md').split('## C2')[0]
        self.assertIn('````text\nReword.', c1)

    def test_second_round_takes_changed_comments_only(self):
        self.build()
        self.cards[1]['gitlab'][1]['text'][0] = 'EN file, reworded.'
        self.write()
        out = self.build('--name', 'cold-read-2', '--since', 'cold-read')
        self.assertIn('1 comments', out)
        en2 = self.state('cold-read-2-input-en.md')
        self.assertEqual(re.findall(r'^## (C\d+)', en2, flags=re.M), ['C3'])

    def test_second_round_after_a_dropped_card_takes_changed_comments_only(self):
        """A finding withdrawn after the first round shifts every later label; texts already read stay out."""
        self.build()
        del self.cards[0]
        self.cards[1]['gitlab'][0]['text'][0] = 'EN mr, reworded.'
        self.write()
        out = self.build('--name', 'cold-read-2', '--since', 'cold-read')
        self.assertIn('1 comments', out)
        en2 = self.state('cold-read-2-input-en.md')
        self.assertIn('EN mr, reworded.', en2)
        self.assertNotIn('EN old.', en2)

    def test_second_round_after_a_split_first_round_skips_unchanged_texts(self):
        """The English packet is built before the German exists; --de stores the texts as read in both languages,
        so a second round without changes reads nothing again."""
        german = [(c['gitlab'], [g['text'][1] for g in c['gitlab']]) for c in self.cards]
        for c in self.cards:
            for g in c['gitlab']:
                g['text'][1] = ''
        self.write()
        self.build()
        for comments, texts in german:
            for g, t in zip(comments, texts):
                g['text'][1] = t
        self.write()
        (self.sp / 'state' / 'cold-read-en.md').write_text('## C1\nclaim: …\nok\n')
        rc, out = self.call('--de', str(self.sp / 'report'), str(self.wt))
        self.assertEqual(rc, 0, out)
        self.assertIn('DE eins', self.state('cold-read-input-de.md'))
        out = self.build('--name', 'cold-read-2', '--since', 'cold-read')
        self.assertIn('0 comments, 0 cards', out)

    def publish(self):
        """The publish step's record: assemble.py --mark-published, which keeps the texts as published."""
        pub = self.sp / 'report' / 'publish'
        pub.mkdir(exist_ok=True)
        (pub / 'index.html').write_text('<!DOCTYPE html>\n')
        spec = json.loads((self.sp / 'report' / 'findings.json').read_text())
        sent = assemble.page_cards(spec, json.loads((self.sp / 'report' / 'data.json').read_text()))
        for name, js in assemble.pushed_files('findings', [assemble.script_json(c) for c in sent], 'REPORT_FINDINGS').items():
            (pub / name).write_text(js)
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--mark-published', str(self.sp / 'report')],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_after_publish_read_takes_only_texts_changed_since_the_publish(self):
        """A text fixed after round 1 (read in round 2) and one fixed after round 2 (published unread) stay out; only
        the text changed after the last publish is read."""
        self.build()
        self.cards[0]['gitlab'][0]['text'][0] = 'EN one, fixed after round 1.'
        self.write()
        self.build('--name', 'cold-read-2', '--since', 'cold-read')
        self.cards[1]['gitlab'][0]['text'][0] = 'EN old, fixed after round 2.'
        self.write()
        self.publish()
        self.cards[2]['gitlab'][0]['text'][0] = 'EN mr, changed after the publish.'
        self.cards[2]['parts']['example']['text'] = ['A card changed after the publish.', 'Eine Karte nach der Veröffentlichung geändert.']
        self.write()
        out = self.build('--name', 'cold-read-p1', '--since', 'published')
        self.assertIn('1 comments, 1 cards', out)
        en = self.state('cold-read-p1-input-en.md')
        self.assertIn('EN mr, changed after the publish.', en)
        self.assertIn('A card changed after the publish.', en)
        self.assertNotIn('fixed after round', en)
        # one round's labels alone take more: the round-2 fix and every text that round did not read
        self.build('--name', 'other', '--since', 'cold-read-2')
        self.assertIn('EN old, fixed after round 2.', self.state('other-input-en.md'))

    def test_since_published_without_a_publish_record_fails(self):
        self.build()
        rc, out = self.call(str(self.sp / 'report'), str(self.wt), '--name', 'cold-read-p1', '--since', 'published')
        self.assertEqual(rc, 1, out)
        self.assertIn('no published texts recorded', out)

    def test_german_packet_refuses_labels_that_moved(self):
        self.build()
        del self.cards[0]
        self.write()
        (self.sp / 'state' / 'cold-read-en.md').write_text('## C1\nclaim: …\nok\n')
        rc, out = self.call('--de', str(self.sp / 'report'), str(self.wt))
        self.assertEqual(rc, 1, out)
        self.assertIn('no longer match', out)
        self.assertFalse((self.sp / 'state' / 'cold-read-input-de.md').exists())


class PublishedTextsTest(unittest.TestCase):
    """After a publish, assemble.py --mark-published keeps the comments' and cards' visible texts as sent; a text that
    differs from them needs a notes.coldReadAfterPublish entry naming its finding (gitlab-comments.md, Cold read)."""

    def setUp(self):
        self.p = Report()
        self.p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        self.p.cards = [card(f, [comment_for(f)]) for f in self.p.findings]
        self.p.spec['meta']['published'] = True
        self.assertEqual(self.p.run(), 0, self.p.out)
        self.mark()
        self.record = self.p.sp / 'state' / 'published-labels.json'

    def tearDown(self):
        self.p.tmp.cleanup()

    def mark(self, *names):
        out = subprocess.run([sys.executable, str(HERE / 'assemble.py'), '--mark-published', str(self.p.dir), *names],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def run_fails(self, *texts):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        for t in texts:
            self.assertIn(t, self.p.out)

    def test_unchanged_texts_pass(self):
        self.assertTrue(self.record.exists())
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_changed_comment_needs_a_read_after_the_publish(self):
        self.p.cards[1]['gitlab'][0]['text'][0] = self.p.cards[1]['gitlab'][0]['text'][0].replace('`retries`', '`attempts`')
        self.run_fails('F2: a GitLab comment or card text differs from the published one, but no '
                       'notes.coldReadAfterPublish entry names F2')
        self.assertNotIn('names F1', self.p.out)
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(findings=['F2'])]
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_changed_card_core_needs_a_read_after_the_publish(self):
        self.p.cards[0]['parts']['example']['text'] = ['Two clients read at once.', 'Zwei Clients lesen gleichzeitig.']
        self.run_fails('no notes.coldReadAfterPublish entry names F1')

    def test_new_proof_word_needs_a_read_after_the_publish(self):
        self.p.findings[0]['proof'] = 'quoted'
        self.run_fails('no notes.coldReadAfterPublish entry names F1')

    def test_changed_details_pass(self):
        self.p.cards[0]['parts']['evidence']['more'] = ['Read `src/a.ts:11` once more.', '`src/a.ts:11` noch einmal gelesen.']
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_batch_without_the_findings_file_records_no_texts(self):
        self.p.cards[1]['gitlab'][0]['text'][0] = self.p.cards[1]['gitlab'][0]['text'][0].replace('`retries`', '`attempts`')
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(findings=['F2'])]
        self.assertEqual(self.p.run(), 0, self.p.out)
        before = self.record.read_text()
        self.mark('index.html')
        self.assertEqual(self.record.read_text(), before, 'texts recorded as published that the batch did not send')
        self.mark('findings.js')
        self.assertNotEqual(self.record.read_text(), before)
        # sent now: the changed comment no longer needs a read
        del self.p.spec['notes']['coldReadAfterPublish']
        self.assertEqual(self.p.run(), 0, self.p.out)


class ProofWordMatcherTest(unittest.TestCase):
    """The word "reproduce" in every form names only a run that showed the wrong result (report-sections.md, Findings
    3.2, Evidence): assemble.reproduce_claims finds the affirmative uses, per language."""

    REFUSED_EN = [
        'The script reproduced the stale read.',
        'A run reproduces the stale read on every start.',
        'The reproduction shows the stale read.',
        'The stale read is reproducible with two clients.',
        '**Reproduced** with a copy of the config tree.',
        'The cache miss was reproduced and the worker did not restart.',
        'Without a cache the script reproduced the stale read.',
        'The stale read was reproduced with no cache.',
        'The test was able to reproduce the stale read.',
    ]
    REFUSED_DE = [
        'Das Skript reproduzierte den veralteten Wert.',
        'Ein Lauf reproduziert den veralteten Wert bei jedem Start.',
        'Die Reproduktion zeigt den veralteten Wert.',
        'Der veraltete Wert ist mit zwei Clients reproduzierbar.',
        '**Reproduziert** mit einer Kopie des Konfigurationsbaums.',
        'Der Cache-Fehler wurde reproduziert und der Worker startete nicht neu.',
        'Der veraltete Wert wurde ohne laufenden Cache reproduziert.',
    ]
    ALLOWED_EN = [
        'The stale read was not reproduced.',
        'It could not be reproduced on this machine.',
        "The script couldn't reproduce it.",
        'No run reproduced it.',
        'The case was never reproduced.',
        'How to reproduce: start two clients, then read the value.',
        'The run of `reproduce.sh` found no stale value.',
        'The query, run on a copy of the table, returned two rows.',
        'The stale read shows in the code, without reproducing it.',
        'The path was read step by step; the server did not run, since its daemon was off.',
    ]
    ALLOWED_DE = [
        'Der veraltete Wert wurde nicht reproduziert.',
        'Der Fehler ließ sich nicht reproduzieren.',
        'Der Lauf reproduzierte den Fehler nicht.',
        'Kein Lauf hat ihn reproduziert.',
        'Zum Reproduzieren zwei Clients starten, dann den Wert lesen.',
        'Der Lauf von `reproduce.sh` fand keinen veralteten Wert.',
        'Der Wert zeigt sich im Code, ohne ihn zu reproduzieren.',
    ]

    def test_affirmative_forms_are_found(self):
        for lang, texts in ((0, self.REFUSED_EN), (1, self.REFUSED_DE)):
            for t in texts:
                with self.subTest(text=t):
                    self.assertTrue(assemble.reproduce_claims(t, lang), 'not refused')

    def test_negated_and_instruction_forms_pass(self):
        for lang, texts in ((0, self.ALLOWED_EN), (1, self.ALLOWED_DE)):
            for t in texts:
                with self.subTest(text=t):
                    self.assertEqual(assemble.reproduce_claims(t, lang), [])

    def test_code_block_is_no_claim(self):
        self.assertEqual(assemble.reproduce_claims('Run it:\n\n```\n./reproduce --all\n```', 0), [])


class ProofWordTest(unittest.TestCase):
    """A finding whose proof is not `reproduced` never says "reproduced" in the affirmative: not in its card's evidence
    text or details, not in its GitLab comments, in neither language."""

    MSG = 'but its proof is traced: "reproduce" names only a run that showed the wrong result'

    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def card(self):
        f = self.p.findings[0]
        self.p.cards = [card(f, [comment_for(f)])]
        return self.p.cards[0]

    def run_fails(self, *texts):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        for t in texts:
            self.assertIn(t, self.p.out)

    def test_evidence_text_in_english_fails(self):
        self.card()['parts']['evidence']['text'] = ['The script reproduced the stale read.', 'Das Skript zeigte den veralteten Wert.']
        self.run_fails("F1: the English parts.evidence.text says 'reproduced'", self.MSG)

    def test_evidence_details_in_german_fail(self):
        self.card()['parts']['evidence']['more'] = ['Read `src/a.ts:11` again.', 'Reproduziert mit einer Kopie von `src/a.ts:11`.']
        self.run_fails("F1: the German parts.evidence.more says 'Reproduziert'", self.MSG)

    def test_gitlab_comment_fails(self):
        c = self.card()
        c['gitlab'][0]['text'][0] = 'The queue stops once a send fails; a test reproduces it.\n\nSuggestion: increment `x`.'
        self.run_fails("F1: the English GitLab comment 1 says 'reproduces'", self.MSG)

    def test_negation_and_instruction_pass(self):
        c = self.card()
        c['parts']['evidence']['text'] = ['The stale read was not reproduced.', 'Der Fehler ließ sich nicht reproduzieren.']
        c['parts']['evidence']['more'] = ['How to reproduce: read `src/a.ts:11` with two clients.',
                                          'Zum Reproduzieren `src/a.ts:11` mit zwei Clients lesen.']
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_reproduced_proof_allows_the_word(self):
        self.p.findings[0]['proof'] = 'reproduced'
        self.card()['parts']['evidence']['more'] = ['The script reproduced it at `src/a.ts:11`.',
                                                    'Das Skript reproduzierte es bei `src/a.ts:11`.']
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_unchecked_finding_fails(self):
        self.p.findings = [finding(check='unchecked')]
        self.card()['parts']['evidence']['text'] = ['A run reproduced it.', 'Ein Lauf zeigte es.']
        self.run_fails("F1: the English parts.evidence.text says 'reproduced', but its proof is unchecked")

    def test_record_evidence_fails(self):
        self.p.findings[0]['evidence'] = 'A script reproduced the stale read at src/a.ts:11.'
        self.run_fails("F1: the findings.json evidence says 'reproduced'", self.MSG)

    def test_record_evidence_negated_or_reproduced_passes(self):
        self.p.findings[0]['evidence'] = 'The stale read was not reproduced; the path was read at src/a.ts:11.'
        self.assertEqual(self.p.run(), 0, self.p.out)
        self.p.findings[0]['evidence'] = 'A script reproduced the stale read at src/a.ts:11.'
        self.p.findings[0]['proof'] = 'reproduced'
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_record_evidence_of_a_run_published_before_the_rule_is_exempt(self):
        self.p.findings[0]['evidence'] = 'A script reproduced the stale read at src/a.ts:11.'
        self.p.spec['meta']['published'] = True
        del self.p.spec['notRun']
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_run_published_before_the_rule_is_exempt(self):
        self.card()['parts']['evidence']['text'] = ['The script reproduced the stale read.', 'Das Skript zeigte den veralteten Wert.']
        self.p.spec['meta']['published'] = True
        del self.p.spec['notRun']
        self.assertEqual(self.p.run(), 0, self.p.out)
        self.assertIn('note: proof word not checked: published before notRun existed', self.p.out)

    def test_published_run_with_not_run_is_checked(self):
        self.card()['parts']['evidence']['text'] = ['The script reproduced the stale read.', 'Das Skript zeigte den veralteten Wert.']
        self.p.spec['meta']['published'] = True
        self.run_fails("F1: the English parts.evidence.text says 'reproduced'")


NOT_RUN = {'what': 'The e2e suite of the server', 'why': 'the Docker daemon was off',
           'how': 'Start Docker, then `pnpm --filter server run e2e`', 'findings': ['F1']}


class NotRunTest(unittest.TestCase):
    """findings.json notRun: what could run on this machine but did not; a box under the verdict banner and a mark on
    each named card (report-sections.md, Header)."""

    def setUp(self):
        self.p = Report()

    def tearDown(self):
        self.p.tmp.cleanup()

    def run_fails(self, *texts):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        for t in texts:
            self.assertIn(t, self.p.out)

    def box(self):
        m = re.search(r'<div class="not-run" id="not-run".*?</div>', self.p.page, re.S)
        self.assertIsNotNone(m, 'no Not run box')
        return m.group(0)

    def test_box_stands_under_the_banner_in_both_languages(self):
        self.p.spec['notRun'] = [dict(NOT_RUN), dict(NOT_RUN, what='The full stack', why='another stack holds its port',
                                                                    how='`docker info`', findings=[])]
        self.assertEqual(self.p.run(), 0, self.p.out)
        box = self.box()
        page = self.p.page
        self.assertLess(page.index('<p class="verdict-word">'), page.index(box))
        self.assertLess(page.index(box), page.index('The MR lets customers book again.'))
        self.assertIn('❗', box)
        self.assertIn('<span data-lang="en">Not run</span><span data-lang="de">Nicht gelaufen</span>', box)
        self.assertEqual(box.count('<li>'), 2)
        self.assertEqual(box.count('<strong>The e2e suite of the server</strong>'), 2)
        self.assertEqual(box.count('the Docker daemon was off'), 2)
        self.assertEqual(box.count('<code>pnpm --filter server run e2e</code>'), 2)
        self.assertEqual(box.count('<a href="#F1">F1</a>'), 2)
        self.assertIn('"notRun": true', page)
        self.assertIn('"notRun": true', (self.p.dir / 'publish' / 'findings.js').read_text())

    def test_fields_are_data(self):
        self.p.spec['notRun'] = [dict(NOT_RUN, how='`docker ps --format {{.Names}}` <b>x</b>')]
        self.assertEqual(self.p.run(), 0, self.p.out)
        box = self.box()
        self.assertIn('<code>docker ps --format {{.Names}}</code> &lt;b&gt;x&lt;/b&gt;', box)

    def test_no_box_when_empty_or_missing(self):
        self.assertEqual(self.p.run(), 0, self.p.out)
        self.assertNotIn('id="not-run"', self.p.page)
        self.assertNotIn('"notRun"', self.p.page)
        self.p.spec['meta']['published'] = True
        del self.p.spec['notRun']
        self.assertEqual(self.p.run(), 0, self.p.out)
        self.assertNotIn('id="not-run"', self.p.page)

    def test_missing_before_publish_fails(self):
        del self.p.spec['notRun']
        self.run_fails('notRun missing')

    def test_entry_without_a_field_fails(self):
        for k in ('what', 'why', 'how', 'findings'):
            with self.subTest(field=k):
                e = dict(NOT_RUN)
                del e[k]
                self.p.spec['notRun'] = [e]
                self.run_fails('notRun[0] lacks %s' % k)
        self.p.spec['notRun'] = [dict(NOT_RUN, why=' ')]
        self.run_fails('notRun[0] lacks why')

    def test_unknown_finding_fails(self):
        self.p.spec['notRun'] = [dict(NOT_RUN, findings=['F1', 'F9'])]
        self.run_fails('notRun[0] names F9, which is no finding of the report')

    def test_not_a_list_fails(self):
        self.p.spec['notRun'] = {'what': 'x'}
        self.run_fails('notRun must be a list')


@unittest.skipUnless(render_check.chrome(), 'Chrome not installed')
class NotRunRenderTest(unittest.TestCase):
    """The Not run mark on a card stands beside the proof word, in each language, and links to the box; the box and
    the mark fit at 1280 and 390 px."""

    PROBE = ("<script>(function(){var q=function(s){return document.querySelector(s)},r={};"
             "q('#F1').open=true;q('#F2').open=true;"
             "var m=q('#F1 dd[data-part=\"evidence\"] [data-lang=\"en\"] a.nr-mark');"
             "var d=q('#F1 dd[data-part=\"evidence\"] [data-lang=\"de\"] a.nr-mark');"
             "r.en=m?[m.getAttribute('href'),m.textContent,m.previousElementSibling.textContent]:null;"
             "r.de=d?[d.getAttribute('href'),d.textContent,d.previousElementSibling.textContent]:null;"
             "r.f2=!!q('#F2 a.nr-mark');r.box=!!q('#not-run');"
             "r.colour=m?getComputedStyle(m).color:'';"
             "document.documentElement.setAttribute('data-probe',JSON.stringify(r))})()</script>")

    def build(self):
        p = Report()
        self.addCleanup(p.tmp.cleanup)
        p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        p.spec['notRun'] = [dict(NOT_RUN, how='Start Docker, then `docker compose -f deploy/compose.e2e.yml run --rm '
                                              'server-e2e-suite-with-a-long-unbroken-name-for-the-check`')]
        self.assertEqual(p.run(), 0, p.out)
        return p

    def test_mark_beside_the_proof_word(self):
        p = self.build()
        i = at_end(p.page)
        r = DoneMarkTest.run_page(self, p.page[:i] + self.PROBE + p.page[i:])
        self.assertTrue(r['box'])
        self.assertEqual(r['en'], ['#not-run', '❗ not run', 'Traced in the code'])
        self.assertEqual(r['de'], ['#not-run', '❗ nicht gelaufen', 'Im Code nachvollzogen'])
        self.assertFalse(r['f2'], 'a card no entry names has the mark')

    def test_box_and_mark_fit_both_widths(self):
        p = self.build()
        out = subprocess.run([sys.executable, str(EXPLAIN / 'render_check.py'), str(p.dir / 'review.html')],
                             capture_output=True, text=True, timeout=300)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)


class ColdReadAfterPublishTest(unittest.TestCase):
    """notes.coldReadAfterPublish: one cold read per change of comments or cards after the first publish, each with
    its items fixed or left (gitlab-comments.md, Cold read)."""

    def setUp(self):
        self.p = Report()
        self.p.spec['meta']['published'] = True

    def tearDown(self):
        self.p.tmp.cleanup()

    def run_fails(self, *texts):
        rc = self.p.run()
        self.assertEqual(rc, 1, self.p.out)
        for t in texts:
            self.assertIn(t, self.p.out)

    def test_entries_pass(self):
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(ref=1),
                                                        cold_read_after(core=2, left=['F1 core: the case needs both values'])]
        self.assertEqual(self.p.run(), 0, self.p.out)

    def test_wrong_shape_fails(self):
        self.p.spec['notes']['coldReadAfterPublish'] = [dict(cold_read_after(), items={'ref': 0})]
        self.run_fails('notes.coldReadAfterPublish[0] must be {"findings": ["F<n>"]')
        self.p.spec['notes']['coldReadAfterPublish'] = cold_read_after()
        self.run_fails('notes.coldReadAfterPublish must be a list')

    def test_unknown_finding_fails(self):
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(findings=['F9'])]
        self.run_fails('notes.coldReadAfterPublish[0] names F9, which is no finding of the report')

    def test_unaccounted_item_fails(self):
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(ref=2, fixed=1)]
        self.run_fails('notes.coldReadAfterPublish[0]: fixed (1) plus left (0) is not the 2 items')

    def test_left_needs_a_finding_of_the_entry(self):
        self.p.findings = [finding('F1'), finding('F2', 'non-blocking', kind='improvement')]
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(ref=1, fixed=0, left=['F2 ref: another card'])]
        self.run_fails("notes.coldReadAfterPublish[0].left 'F2 ref: another card' is not")

    def test_before_the_first_publish_fails(self):
        self.p.spec['meta']['published'] = False
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after()]
        self.run_fails('notes.coldReadAfterPublish holds a read, but the report was never published')

    def test_method_names_each_read(self):
        self.p.method_after_publish = False
        self.p.spec['notes']['coldReadAfterPublish'] = [cold_read_after(ref=2)]
        self.p.frags['method'] = twin('<p>Method.</p>', '<p>Methode.</p>') + twin(
            '<p>After the publish a cold read of F1 fixed 2 items.</p>', '<p>Nach der Veröffentlichung ein Kalt-Lesen.</p>')
        self.run_fails('method.html: the de text does not name the cold read after the publish '
                       '(notes.coldReadAfterPublish[0]): F1; the 2 items fixed')
        self.assertNotIn('the en text does not name the cold read after the publish', self.p.out)


if __name__ == '__main__':
    unittest.main(verbosity=1)
