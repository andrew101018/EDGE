# -*- coding: utf-8 -*-
"""Geometry gate for film 29's cards: no two boxes may intersect, nothing may leave the safe
area, type may not sit on a print. Runs on all cards, not a sample."""
import json, sys
from PIL import Image, ImageDraw
import cards29 as C

SAFE_CONTENT = 38 + 18
CHROME_MIN = 40
CHROME = {'counter','mark'}
B = json.load(open('/downloads/film29/script_v2.json'))

def tb(t, font, anchor, xy):
    im = Image.new('L', (10, 10)); d = ImageDraw.Draw(im)
    return d.textbbox(xy, t, font=font, anchor=anchor)

def boxes(beat):
    kind = beat['kind']; head = beat['head']; sub = beat.get('sub', '')
    out = []
    if kind == 'card':
        ih = 140; blk = int(ih * 1.85) * len(head); ytop = max(120, (1080 - blk) // 2 - 90)
    elif kind == 'open':
        ih = 170; ytop = 200
    else:
        ih = 90; ytop = 137
    size = C.fit(head[0], C.KF, ih); hf = C.f(C.KF, size)
    y = ytop
    for i, ln in enumerate(head):
        off = tb(ln, hf, 'ma', (0, 0))[1]
        out.append(('head%d' % (i + 1), tb(ln, hf, 'ma', (960, y - off)))); y += int(ih * 1.85)
    if sub:
        bf = C.f(C.KB, 46); bb = tb(sub, bf, 'ma', (0, 0))
        bw = bb[2] - bb[0] + 60; bx = 960 - bw // 2; by = 872
        out.append(('plate', (bx, by, bx + bw, by + 103)))
        out.append(('platetext', tb(sub, bf, 'ma', (960, by + 51 - (bb[1] + bb[3]) // 2))))
    out.append(('counter', (62, 44, 62 + 160, 44 + 54)))
    mi = Image.open(C.MARK); mw = int(88 * mi.width / mi.height)
    out.append(('mark', (1920 - 68 - mw, 40, 1920 - 68, 40 + 88)))
    if beat['imgs']:
        out.append(('print', (C.PX - C.BORDER, C.PY - C.BORDER,
                              C.PX + C.PW + C.BORDER, C.PY + C.PH + C.BORDER)))
    return out

def inter(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])

fails = []
for beat in B:
    bs = boxes(beat)
    for i in range(len(bs)):
        n1, b1 = bs[i]
        for j in range(i + 1, len(bs)):
            n2, b2 = bs[j]
            if n1 == 'plate' and n2 == 'platetext': continue      # the plate contains its text
            if inter(b1, b2): fails.append((beat['n'], '%s x %s' % (n1, n2)))
        lim = CHROME_MIN if n1 in CHROME else SAFE_CONTENT
        if b1[0] < lim or b1[1] < lim or b1[2] > 1920 - lim or b1[3] > 1080 - lim:
            fails.append((beat['n'], '%s leaves safe area %s (limit %d)' % (n1, tuple(round(v) for v in b1), lim)))
def lum(c):
    r,g,b=[v/255 for v in c[:3]]
    f=lambda u: u/12.92 if u<=0.03928 else ((u+0.055)/1.055)**2.4
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b)
def ratio(c1,c2):
    a,b=lum(c1),lum(c2); hi,lo=max(a,b),min(a,b); return (hi+0.05)/(lo+0.05)

mark_ratios=[]
for beat in B:
    base=Image.open(C.OUT+'base_%02d.png'%beat['n']).convert('RGB')
    mi=Image.open(C.MARK).convert('RGBA'); mw=int(88*mi.width/mi.height)
    box=(1920-68-mw,40,1920-68,40+88)
    ground=base.crop(box).convert('RGBA')
    comp=Image.alpha_composite(ground, mi.resize((box[2]-box[0],box[3]-box[1]), Image.LANCZOS)).convert('RGB')
    ls=sorted(lum(p) for p in comp.getdata())
    bright=ls[int(len(ls)*0.90)]
    g=lum(ground.convert('RGB').resize((1,1)).getpixel((0,0)))
    hi,lo=max(bright,g),min(bright,g)
    mark_ratios.append((beat['n'],round((hi+0.05)/(lo+0.05),2)))
low=[m for m in mark_ratios if m[1]<3.0]
print('mark contrast: min %.2f at beat %s; all >= 3.0: %s'%(min(r for _,r in mark_ratios), min(mark_ratios,key=lambda x:x[1])[0], not low))
print('plate vs ground: fill %s on %s, ratio %.2f — visible by design (orange border), not hidden'%(C.NAVY2,C.NAVY,ratio(C.NAVY2,C.NAVY)))
if low: fails.append(('mark','contrast below 3.0 on beats %s'%[m[0] for m in low]))
print('cards checked:', len(B))
if fails:
    for f in fails: print('FAIL', f)
else:
    print('no collisions, nothing outside the safe area')
sys.exit(1 if fails else 0)
