# -*- coding: utf-8 -*-
"""Rebuild the description's credit block from the beats file. Derived, never hand-carried.

The editorial head lives in description_head.txt and is kept as written. Everything from the
«الصور» heading down is generated: one line per unique photograph actually used in the beats,
with its author, licence and Commons page taken from the harvest manifest. A photograph that is
in the manifest but no longer on a beat gets no credit line, and one on a beat with no manifest
row fails the build.
"""
import json, os, sys
F='/downloads/film29/'
B=json.load(open(F+'script_v2.json'))
man=json.load(open('/downloads/harvest/egy_afcon2021/manifest.json'))
import glob
files=sorted(glob.glob('/downloads/harvest/egy_afcon2021/img/*'))
M={os.path.basename(p): m for p, m in zip(files, man)}

used=[]
for b in B:
    for i in b['imgs']:
        if i not in used: used.append(i)

missing=[i for i in used if i not in M]
if missing:
    print('FAIL: beats use photographs with no manifest row:', missing); sys.exit(1)

head=open(F+'description_head.txt').read().rstrip()
L=[head, '', 'الصور', 'كل الصور من ويكيميديا كومنز، وكل واحدة ليها سطرها:']
for k, i in enumerate(used, 1):
    m = M[i]
    L.append('%d. %s — %s — %s — %s' % (k, m['title'][5:], m['author'], m['lic'], m['page']))
L += ['', 'المصادر',
      '- FIFA / CAF match centre: نتائج دور المجموعات ونصف النهائي والنهائي.',
      '- BBC Sport، ٣ فبراير ٢٠٢٢: تقرير نصف النهائي.',
      '- BBC Sport، ٦ فبراير ٢٠٢٢: تقرير النهائي.',
      '- CAF: طريق السنغال للنهائي.']
open(F+'description.txt', 'w').write('\n'.join(L) + '\n')
print('credits rebuilt from the beats: %d unique photographs, %d placements' %
      (len(used), sum(len(b['imgs']) for b in B)))
