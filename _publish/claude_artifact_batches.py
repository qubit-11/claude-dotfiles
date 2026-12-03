#!/usr/bin/env python3
"""Plan the publish of a page folder to a claude.ai artifact in batches, one publish worker each.

Usage: python3 claude_artifact_batches.py <publish dir> <file> ...
<file> ... are the files to send, relative to <publish dir>: every file of a first publish, then the ones that
changed since the last publish. index.html is always sent, listed or not. Prints "publish batches: <n>" and one line
"batch <i>: <file> <first>-<last>, …; …" per batch, the line ranges each one Read call; exit code 1 when a file
cannot be read in parts or the page and its largest file do not fit one batch.
The Artifact tool publishes no file the publishing session has not read and takes no update without the page, so a
folder too large for one context goes out in batches that each carry index.html (claude-artifact.md).
"""
import sys
from pathlib import Path

# a publish worker reads its whole batch: about 100k tokens beside its own ~50k, within a 200k context
BATCH_BYTES = 230000
# batch 1 carries these, so the first version of the page already has its style, script and manual tests
FIRST_BATCH = ['report.css', 'report.js', 'manual.js']
# one Read call holds about 25k tokens; HTML with German text runs near 2.3 bytes per token
READ_PART_BYTES = 45000


def read_parts(text, limit=READ_PART_BYTES):
    """1-based (first, last) line ranges of at most `limit` bytes each (a longer single line is its own part)."""
    parts, start, size = [], 1, 0
    lines = text.split('\n')
    for n, line in enumerate(lines, 1):
        b = len(line.encode('utf-8')) + 1
        if size and size + b > limit:
            parts.append((start, n - 1))
            start, size = n, 0
        size += b
    parts.append((start, len(lines)))
    return parts


def publish_batches(files, changed, limit=BATCH_BYTES):
    """The changed files in publish batches of at most `limit` bytes: every batch sends the page, and batch 1 starts
    with FIRST_BATCH. The other files go largest first into the first batch with room, so few workers run."""
    size = lambda n: len(files[n].encode('utf-8'))
    first = ['index.html'] + [n for n in FIRST_BATCH if n in changed]
    batches = [first]
    totals = [sum(size(n) for n in first)]
    for n in sorted((n for n in changed if n not in first), key=lambda n: (-size(n), n)):
        i = next((i for i, t in enumerate(totals) if t + size(n) <= limit), None)
        if i is None:
            batches.append(['index.html'])
            totals.append(size('index.html'))
            i = len(batches) - 1
        batches[i].append(n)
        totals[i] += size(n)
    return batches


def problems(files, limit=BATCH_BYTES, part=READ_PART_BYTES):
    """What keeps the folder from going out in batches: a line one Read part cannot hold, or a page that leaves no
    room in a batch for the largest other file."""
    found = []
    for name in sorted(files):
        for n, line in enumerate(files[name].split('\n'), 1):
            if len(line.encode('utf-8')) > part:
                found.append('%s line %d is %d KB, over the %d KB one Read part holds: break the line' % (
                    name, n, len(line.encode('utf-8')) // 1000, part // 1000))
    page = len(files['index.html'].encode('utf-8'))
    largest = max((len(t.encode('utf-8')) for n, t in files.items() if n != 'index.html'), default=0)
    if page + largest > limit:
        found.append('index.html (%d KB) and the largest other file (%d KB) exceed the %d KB of one batch: move '
                     'content out of the page or cut the file' % (page // 1000, largest // 1000, limit // 1000))
    return found


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[2])
        return 2
    pub = Path(argv[1])
    if not (pub / 'index.html').is_file():
        print('FAILED: no index.html in %s' % pub)
        return 1
    files = {str(f.relative_to(pub)): f.read_text(encoding='utf-8') for f in sorted(pub.rglob('*'))
             if f.is_file() and f.name != 'manifest.json'}
    missing = [n for n in argv[2:] if n not in files]
    if missing:
        print('FAILED: not in the publish folder: ' + ', '.join(missing))
        return 1
    changed = ['index.html'] + [n for n in argv[2:] if n != 'index.html']
    found = problems(files)
    if found:
        print('FAILED, %d problem(s):' % len(found))
        for p in found:
            print('- ' + p)
        return 1
    batches = publish_batches(files, changed)
    print('publish batches: %d' % len(batches))
    for i, batch in enumerate(batches, 1):
        print('batch %d: %s' % (i, '; '.join(
            '%s %s' % (f, ', '.join('%d-%d' % r for r in read_parts(files[f]))) for f in batch)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
