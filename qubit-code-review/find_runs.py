#!/usr/bin/env python3
"""Find the earlier review runs of a subject in every review worktree of a repository.

Usage: python3 find_runs.py <repository dir> <MR or PR web URL | subject>
Looks at every worktree of the repository whose directory starts with REVIEW- and reads each
review-runs/<name>/report/findings.json there. A run belongs to the subject when its top-level `mrUrl` is the
given URL, or, for a subject without one, when its `meta.subject` is the given text. Prints one tab-separated
line per run, newest first (by the last date in `meta.runs`, else `meta.date`, then by the number of runs):
worktree, run folder name, reviewed sha, published (yes/no), runs, last date, artifact URL. The worktree
question (worktree.md) offers an update from the newest published one. Prints nothing when there is none;
exit 2 on a wrong call, 1 when the repository is not a git repository.
"""
import json
import subprocess
import sys
from pathlib import Path


def worktrees(repo):
    """Paths of the repository's worktrees whose directory starts with REVIEW-."""
    out = subprocess.run(['git', '-C', str(repo), 'worktree', 'list', '--porcelain'],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    paths = [Path(l[len('worktree '):]) for l in out.stdout.splitlines() if l.startswith('worktree ')]
    return [p for p in paths if p.name.startswith('REVIEW-')]


def runs_of(wt, key):
    """(sort key, line) for every run folder in the worktree that belongs to the subject."""
    found = []
    for f in sorted((wt / 'review-runs').glob('*/report/findings.json')):
        try:
            spec = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(spec, dict):
            continue
        meta = spec.get('meta') if isinstance(spec.get('meta'), dict) else {}
        if spec.get('mrUrl') != key and not (not spec.get('mrUrl') and meta.get('subject') == key):
            continue
        runs = meta.get('runs') if isinstance(meta.get('runs'), list) else []
        dates = [r.get('date') for r in runs if isinstance(r, dict) and r.get('date')]
        last = max(dates) if dates else meta.get('date') or ''
        line = '\t'.join([str(wt), f.parent.parent.name, str(meta.get('state') or ''),
                          'yes' if meta.get('published') else 'no', str(max(len(runs), 1)), last,
                          str(meta.get('artifactUrl') or '')])
        found.append(((last, max(len(runs), 1)), line))
    return found


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2])
        return 2
    wts = worktrees(Path(argv[0]))
    if wts is None:
        print('not a git repository: %s' % argv[0])
        return 1
    found = [r for wt in wts for r in runs_of(wt, argv[1])]
    for _, line in sorted(found, key=lambda r: r[0], reverse=True):
        print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
