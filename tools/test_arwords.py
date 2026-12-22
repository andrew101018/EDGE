#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for arwords.convert — the numbers gate depends on these.

Run: python3 test_arwords.py
Every case is a phrase from a real بالمصدر script that failed or that must keep working.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arwords

CASES = [
    # (input, expected number or None if the phrase must NOT become a number)
    ('باتنيناشر مليار وخمسمية مليون جنيه', 12500000000),
    ('تلاتاشر مليار وخمسمية مليون جنيه', 13500000000),
    ('ألف وثلاثمية وخمسة وسبعين', 1375),
    ('سبعمية وخمسين علامة', 750),
    ('سبعة تلاف مصنع', 7000),
    ('ألف ميجاوات', 1000),
    ('تلاتة مليون فرصة عمل', 3000000),
    ('ستة كوما تمانية في المية', 6.8),
    ('خمسة كوما خمسة في المية', 5.5),
    ('سبعة وستين في المية', 67),
    ('مية في المية', 100),
    ('خمسة أعوام', 5),
    ('ثلاثمية وخمسة وسبعين علامة', 375),
    ('اتناشر مليار جنيه', 12000000000),
    ('حداشر ديسمبر', 11),
    ('تسعتاشر منطقة', 19),
    ('تمانين في المية', 80),
    ('تسعين', 90),
    ('لحد ما يوصل واحد منهم', None),
    ('واحد منها مش رقم', None),
    ('خانة واحد: ادعاء طرف', 1),
]

# «ب»-attached numbers one to twenty must all parse the same as the bare form.
PREFIX_CASES = []
for bare, val in [('واحد',1),('اتنين',2),('تلاتة',3),('اربعة',4),('خمسة',5),('ستة',6),('سبعة',7),
                  ('تمانية',8),('تسعة',9),('عشرة',10),('حداشر',11),('اتناشر',12),('تلاتاشر',13),
                  ('اربعطاشر',14),('خمستاشر',15),('ستاشر',16),('سبعتاشر',17),('تمنتاشر',18),('تسعتاشر',19),('عشرين',20)]:
    PREFIX_CASES.append(('في ' + bare + ' مليون', val * 10**6))
    PREFIX_CASES.append(('ب' + bare + ' مليون', val * 10**6))

def run():
    bad = 0
    for text, want in CASES + PREFIX_CASES:
        out = arwords.convert(text)[1]
        got = float(out[0].replace('٪','').replace('%','')) if len(out) == 1 else (out if out else None)
        ok = (got == want)
        if not ok:
            bad += 1
            print('FAIL', repr(text), 'want', want, 'got', got)
    print('%d cases, %d failed' % (len(CASES + PREFIX_CASES), bad))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(run())
