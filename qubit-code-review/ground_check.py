#!/usr/bin/env python3
"""Grounding check: every finding's cited file, line and names exist as cited.

Usage: python3 ground_check.py <findings.json> <repository root>
       python3 ground_check.py --comments <data.json> <repository root>

For each finding in findings.json: the path of `file` ("<path>:<line>") exists under the root,
the line is within the file, and every name in backticks in `cause` occurs in that file (a dotted
name by its last part; paths and text with spaces are no names). It prints one line per finding,
OK or FAIL with the reasons, and exits 1 when any finding fails. It judges no claim: a failure
flags the finding for its check (SKILL.md §4), never drops it.

With --comments, for each GitLab comment in data.json with a path and a startLine: when none of
the code the comment quotes in backticks is on the anchored lines (startLine to endLine), but
some of it is on a line right beside them, the anchor is off by a line or two and the comment
fails. File references, paths and suggestion blocks are no quotes; a comment that quotes no code,
or only code further away, passes. A failure goes back to the findings writer (SKILL.md §6.3).
"""
import json
import re
import sys
from pathlib import Path

NAME = re.compile(r'^[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*(\(\))?$')
FILE_REF = re.compile(r'^[\w./@-]+\.\w+(:\d+(-\d+)?)?$')
LEAD = re.compile(r'^[A-Za-z_$][\w$.]*')
NEAR = 2  # lines beside an anchor where a quote means the anchor is off


def names(text):
    out = []
    for tok in re.findall(r'`([^`\n]+)`', text or ''):
        tok = tok.strip()
        if NAME.match(tok):
            out.append(tok.rstrip('()').split('.')[-1])
    return sorted(set(out))


def check(finding, root):
    loc = finding.get('file') or ''
    m = re.match(r'^(.+?):(\d+)', loc)
    if not m:
        return ['no "<path>:<line>" in file: %r' % loc]
    path, line = root / m.group(1), int(m.group(2))
    if not path.is_file():
        return ['file %s does not exist' % m.group(1)]
    text = path.read_text(errors='replace')
    reasons = []
    count = text.count('\n') + (0 if text.endswith('\n') else 1)
    if line < 1 or line > count:
        reasons.append('line %d is outside %s (%d lines)' % (line, m.group(1), count))
    for n in names(finding.get('cause')):
        if n not in text:
            reasons.append('name %s not in %s' % (n, m.group(1)))
    return reasons


def quotes(text):
    """The code a comment quotes in backticks, outside fenced blocks, without file references and paths."""
    text = re.sub(r'```.*?```', '', text or '', flags=re.S)
    out = []
    for tok in re.findall(r'`([^`\n]+)`', text):
        tok = tok.strip()
        if tok and not FILE_REF.match(tok) and '/' not in tok.split('(')[0]:
            out.append(tok)
    return out


def found(tok, lines):
    """A quote is on the lines when it is there as written, or its leading name with the character after it is
    (`foo(...).bar()` by `foo(`)."""
    if tok in lines:
        return True
    lead = LEAD.match(tok)
    if not lead or len(lead.group(0)) < 3 or len(lead.group(0)) == len(tok):
        return False
    return tok[:len(lead.group(0)) + 1] in lines


def check_comment(c, root):
    path, start = c.get('path'), c.get('startLine')
    if not path or not isinstance(start, int):
        return []
    file = root / path
    if not file.is_file():
        return ['file %s does not exist' % path]
    end = c.get('endLine') if isinstance(c.get('endLine'), int) else start
    all_lines = file.read_text(errors='replace').splitlines()
    lines = '\n'.join(all_lines[start - 1:end])
    text = c.get('text')
    toks = quotes(text[0] if isinstance(text, list) else text)
    if not toks or any(found(t, lines) for t in toks):
        return []
    # none on the anchored lines: a quote right beside them means the anchor is off by a line or two
    for n in list(range(max(1, start - NEAR), start)) + list(range(end + 1, min(len(all_lines), end + NEAR) + 1)):
        hit = next((t for t in toks if found(t, all_lines[n - 1])), None)
        if hit:
            return ['%s:%s%s holds none of the code the comment quotes, but `%s` is on line %d: anchor the line that '
                    'causes the finding' % (path, start, '-%d' % end if end != start else '', hit, n)]
    return []


def main_comments(data_path, root):
    cards = json.loads(Path(data_path).read_text())
    failed = total = 0
    for card in cards:
        for c in card.get('gitlab') or []:
            if not c.get('path') or not isinstance(c.get('startLine'), int):
                continue
            total += 1
            reasons = check_comment(c, root)
            if reasons:
                failed += 1
                print('FAIL %s: %s' % (card.get('id'), '; '.join(reasons)))
            else:
                print('OK   %s %s:%s' % (card.get('id'), c['path'].rsplit('/', 1)[-1], c['startLine']))
    print('%d comment(s) with a place, %d failed' % (total, failed))
    return 1 if failed else 0


def main(argv):
    if len(argv) == 4 and argv[1] == '--comments':
        return main_comments(argv[2], Path(argv[3]))
    if len(argv) != 3:
        print('\n'.join(__doc__.strip().splitlines()[2:4]))
        return 2
    data = json.loads(Path(argv[1]).read_text())
    root = Path(argv[2])
    failed = 0
    for f in data.get('findings', []):
        reasons = check(f, root)
        if reasons:
            failed += 1
            print('FAIL %s: %s' % (f.get('id'), '; '.join(reasons)))
        else:
            print('OK   %s' % f.get('id'))
    print('%d finding(s), %d failed' % (len(data.get('findings', [])), failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
