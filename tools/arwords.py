#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Convert Egyptian/Arabic spelled numbers in a text into digits.

Built for بالمصدر: our voice texts spell every number as words, so the
numbers gate (which compares digit runs) passes vacuously. This turns the
words back into digits so the gate has something to compare.

    python3 arwords.py file.txt          # print the text with numbers as digits
    python3 arwords.py file.txt --list   # print only the numbers found

Handles: units, teens, tens, hundreds, ألف/ألفين/تلاف, مليون/ملايين,
مليار/مليارات, «كوما» decimals, «في المية», «و» connectors.
"""
import re, sys

ONES = {'صفر':0,'واحد':1,'واحدة':1,'اتنين':2,'اثنين':2,'تنين':2,'تنينه':2,'اتنتين':2,'تلاتة':3,'ثلاثة':3,'تلات':3,
        'اربعة':4,'أربعة':4,'خمسة':5,'خمس':5,'ستة':6,'ست':6,'سبعة':7,'سبع':7,'تمانية':8,'ثمانية':8,
        'تمن':8,'تسعة':9,'تسع':9,'عشرة':10,'عشر':10}
TEENS = {'حداشر':11,'احداشر':11,'اتناشر':12,'اثناشر':12,'اتنيناشر':12,'اتنعشر':12,'تلتاشر':13,'تلاتاشر':13,'تلطاشر':13,
         'اربعطاشر':14,'اربعتاشر':14,'خمستاشر':15,'ستاشر':16,'سبعتاشر':17,'تمنتاشر':18,'تسعتاشر':19}
TENS = {'عشرين':20,'تلاتين':30,'ثلاثين':30,'اربعين':40,'أربعين':40,'خمسين':50,'ستين':60,
        'سبعين':70,'تمانين':80,'ثمانين':80,'تسعين':90}
HUNDS = {'مية':100,'مائة':100,'ميه':100,'ميتين':200,'مئتين':200,'تلتمية':300,'تلتميه':300,
         'ثلاثمائة':300,'ثلاثمية':300,'ثلاثميه':300,'ربعمية':400,'ربعميه':400,'أربعمائة':400,'خمسمية':500,'خمسميه':500,
         'خمسمائة':500,'ستمية':600,'ستميه':600,'ستمائة':600,'سبعمية':700,'سبعميه':700,
         'سبعمائة':700,'تمنمية':800,'تمنميه':800,'تمانمية':800,'تمانميه':800,'تمنمية':800,'ثمانمائة':800,'تسعمية':900,'تسعميه':900,
         'تسعمائة':900}
SCALES = {'ألف':1000,'الف':1000,'ألفين':2000,'الفين':2000,'تلاف':1000,'آلاف':1000,'الاف':1000,
          'مليون':10**6,'مليونين':2*10**6,'ملايين':10**6,
          'مليار':10**9,'مليارين':2*10**9,'مليارات':10**9,
          'ترليون':10**12}
FRACS = {'نص':0.5,'نصف':0.5,'ربع':0.25,'تلت':1/3,'تلتين':2/3}
PCT = ('في المية','في الميه','بالمية','بالميه','٪','%','في المائة')

WORD_RE = re.compile(r'[\u0621-\u064A]+')

def norm(w):
    w = w.replace('أ','ا').replace('إ','ا').replace('آ','ا').replace('ى','ي').replace('ة','ه')
    return w

def build(tokens):
    """Turn a token list (already normalised words) into a number or None."""
    total = 0.0; cur = 0.0; seen = False
    for w in tokens:
        n = _strip(w)
        if n in ('و',''): continue
        if n in ONES_N: cur += ONES_N[n]; seen = True
        elif n in TEENS_N: cur += TEENS_N[n]; seen = True
        elif n in TENS_N: cur += TENS_N[n]; seen = True
        elif n in HUNDS_N: cur += HUNDS_N[n]; seen = True
        elif n in FRACS_N: cur += FRACS_N[n]; seen = True
        elif n in SCALES_N:
            s = SCALES_N[n]
            if cur == 0: cur = 1
            total += cur * s; cur = 0.0; seen = True
        else:
            return None
    return (total + cur) if seen else None

def fmt(x):
    if x == int(x): return str(int(x))
    return ('%.4f' % x).rstrip('0').rstrip('.')

def _nk(d):
    return {norm(k): v for k, v in d.items()}
ONES_N = _nk(ONES); TEENS_N = _nk(TEENS); TENS_N = _nk(TENS); HUNDS_N = _nk(HUNDS)
SCALES_N = _nk(SCALES); FRACS_N = _nk(FRACS)
NUMWORDS = set(ONES_N) | set(TEENS_N) | set(TENS_N) | set(HUNDS_N) | set(SCALES_N) | set(FRACS_N)

ARABIC = re.compile(r'[\u0621-\u064A]+')

PREFIX = ('ل','ب','ك','ف','ال')

def _strip(tok):
    n = norm(tok)
    if n in NUMWORDS: return n
    for pre in ('وال','بال','كال','ال','ل','ب','ك','ف'):
        if n.startswith(pre) and n[len(pre):] in NUMWORDS:
            return n[len(pre):]
    return n

def _kind(tok):
    n = _strip(tok)
    if n in NUMWORDS:
        return 'numstart' if n != norm(tok) else 'num'
    if n == 'و': return 'conn'
    if n == 'كوما': return 'dec'
    return 'other'

def convert(text):
    """Convert maximal runs of Arabic number words (with و and كوما) to digits."""
    text = re.sub(r'(في|ب)\s*المي(ة|ه)|في\s+المائة', '٪', text)
    raw = re.findall(r'[\u0621-\u064A]+|[^\u0621-\u064A]+', text)
    toks = []
    for t in raw:
        if ARABIC.fullmatch(t or '') and len(t) > 2 and norm(t)[0] == 'و' and norm(t)[1:] in NUMWORDS:
            toks.extend(['و', t[1:]])
        elif ARABIC.fullmatch(t or '') and len(t) > 2 and norm(t)[0] in ('ب', 'ل') and norm(t)[1:] in NUMWORDS:
            toks.append(t[1:])
        else:
            toks.append(t)
    words = [(i, t) for i, t in enumerate(toks) if ARABIC.fullmatch(t or '')]
    kinds = {i: _kind(t) for i, t in words}
    # «واحد منهم» / «واحد منها» is a pronoun ("one of them"), not a figure.
    PRON_AFTER = {'من', 'منهم', 'منه', 'منها', 'فيهم', 'فيه', 'فيها'}
    for wi, (i, t) in enumerate(words):
        if _strip(t) in ('واحد', 'واحدة') and wi + 1 < len(words):
            nxt = norm(words[wi + 1][1])
            if nxt in PRON_AFTER:
                kinds[i] = 'other'
    out, found = [], []
    consumed = set()
    wi = 0
    order = [i for i, _ in words]
    while wi < len(order):
        i = order[wi]
        if kinds[i] not in ('num', 'numstart'):
            wi += 1; continue
        seq = [i]; dec_at = None
        j = wi + 1
        while j < len(order):
            k = order[j]; nk = kinds[k]
            if nk == 'num':
                seq.append(k); j += 1; continue
            if nk == 'conn' and j + 1 < len(order) and kinds[order[j+1]] == 'num':
                nxt = _strip(toks[order[j+1]])
                sofar = build([toks[x] for x in seq])
                # «خمسة وسبعة» is a range, not 12: a unit/teen after a finished
                # number of 10+ starts a new number. Hundreds/tens still combine.
                if sofar is not None and sofar < 10 and (nxt in ONES_N or nxt in TEENS_N):
                    break
                seq.append(order[j+1]); j += 2; continue
            if nk == 'dec' and j + 1 < len(order) and kinds[order[j+1]] == 'num':
                dec_at = len(seq); seq.append(order[j+1]); j += 2; continue
            break
        vals = [toks[x] for x in seq]
        # «نص البيان» is the text of the statement, not half of it. A lone fraction
        # word only counts as a number when a number or a unit follows.
        if len(vals) == 1 and _strip(vals[0]) in FRACS_N:
            nxt_ok = j < len(order) and kinds[order[j]] in ('num', 'numstart')
            if not nxt_ok:
                wi += 1
                continue
        if dec_at is None:
            val = build(vals)
        else:
            a = build(vals[:dec_at]); b = build(vals[dec_at:])
            val = None if (a is None or b is None) else float(fmt(a) + '.' + str(int(b)))
        if val is None:
            wi += 1; continue
        # percent just after the run?
        tail = ''.join(toks[order[j-1]+1: order[j-1]+8]) if j-1 < len(order) else ''
        tail = ''.join(toks[seq[-1]+1: seq[-1]+4])
        pct = '٪' if re.search(r'٪|%', tail) else ''
        token = fmt(val) + pct
        found.append(token)
        # replace the span in toks
        for x in seq: consumed.add(x)
        out.append((seq[0], token))
        wi = j
    res = list(toks)
    for idx, token in out:
        res[idx] = token
        for x in list(consumed):
            if x != idx and x > idx: res[x] = ''
    return ''.join(res), found

if __name__ == '__main__':
    path = sys.argv[1]
    text = open(path, encoding='utf-8').read()
    conv, found = convert(text)
    if '--list' in sys.argv:
        print('\n'.join(found))
    else:
        print(conv)
