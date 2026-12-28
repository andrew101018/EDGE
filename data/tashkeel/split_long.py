#!/usr/bin/env python3
"""Split spoken lines longer than the engine's working max at a clause boundary.

The two parts must join back to the original line exactly, so the gate can still
compare letters and a reader can still follow the same script.
"""
import re, sys
MARKS = re.compile(r'[\u064B-\u0652]')
MAX = 188

def typed(t): return len(MARKS.sub('', t))

def split_one(pid, text):
    if typed(text) <= MAX: return [(pid, text)]
    # candidate boundaries: after . ؟ ! or ،
    cuts = [m.end() for m in re.finditer(r'[.؟!،]\s+', text)]
    best = None
    for c in cuts:
        a, b = text[:c].strip(), text[c:].strip()
        if not a or not b: continue
        if typed(a) <= MAX and typed(b) <= MAX:
            score = abs(typed(a) - typed(b))
            if best is None or score < best[0]: best = (score, a, b)
    if best is None:
        # no boundary works: split at the space nearest the middle
        ws = [m.start() for m in re.finditer(r'\s+', text)]
        mid = typed(text) // 2
        best_space = min(ws, key=lambda i: abs(typed(text[:i]) - mid))
        a, b = text[:best_space].strip(), text[best_space:].strip()
        return [(pid + '_1', a), (pid + '_2', b)]
    return [(pid + '_1', best[1]), (pid + '_2', best[2])]

def run(src, dst):
    out = []
    for l in open(src, encoding='utf-8'):
        if not l.strip(): continue
        pid, text = l.rstrip('\n').split('\t')[:2]
        out += split_one(pid, text)
    open(dst, 'w', encoding='utf-8').write('\n'.join(p + '\t' + t for p, t in out) + '\n')
    long = [(p, typed(t)) for p, t in out if typed(t) > MAX]
    print('rows in %d, out %d, still over %d: %s' % (sum(1 for _ in open(src, encoding='utf-8')), len(out), MAX, long))

if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2])
