# -*- coding: utf-8 -*-
"""Film-level rights gate, in front of the build, using the same index the library ships."""
import json, sys
sys.path.insert(0, '/downloads/edge_rules')
import validate

def check(index_path='/downloads/index-fda2bfdd.json', films_path='/downloads/edge_rules/films.json'):
    idx = json.load(open(index_path, encoding='utf-8'))
    films = json.load(open(films_path, encoding='utf-8'))['films']
    errs = list(validate.check(index_path))
    known_pages = {e.get('page') for e in idx.get('images', [])}
    known_files = {e.get('local') for e in idx.get('images', [])}
    gaps = {g.get('subject'): g for g in idx.get('gaps', [])}
    for fid, f in films.items():
        mode = f.get('mode')
        if mode == 'index':
            for p in f.get('photos', []):
                if p.get('page') not in known_pages and p.get('local') not in known_files:
                    errs.append('%s: photo not in the library: %s' % (fid, p.get('file')))
        elif mode == 'harvest-exception':
            ex = f.get('exception') or {}
            for k in ('reason', 'approver', 'date', 'expires'):
                if not ex.get(k): errs.append('%s: exception without %s' % (fid, k))
            if 'only' not in str(ex.get('expires', '')):
                errs.append('%s: exception is not limited to one film: %r' % (fid, ex.get('expires')))
            for p in f.get('photos', []):
                for k in ('licence', 'author', 'page'):
                    if not p.get(k): errs.append('%s: photo without %s: %s' % (fid, k, p.get('file')))
        elif mode == 'illustration-led':
            g = gaps.get(f.get('gap'))
            if not g: errs.append('%s: illustration-led but the gap is not in the library: %s' % (fid, f.get('gap')))
            elif not g.get('decision'): errs.append('%s: gap recorded without a decision' % fid)
        else:
            errs.append('%s: unknown mode %r' % (fid, mode))
    return errs

if __name__ == '__main__':
    e = check(*(sys.argv[1:3] if len(sys.argv) > 2 else ()))
    if e:
        print('FAIL')
        for x in e: print(' -', x)
        sys.exit(1)
    print('OK: library clean, and every film carries its paperwork')
