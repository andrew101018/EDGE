# -*- coding: utf-8 -*-
"""Film 29 cards: EDGE navy system, one element per card, nothing scales."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

W, H = 1920, 1080
# EDGE palette read off the site stylesheet at HEAD (main, 24 Dec 19:10)
NAVY=(11,13,16); NAVY2=(17,19,23); ORANGE=(255,138,31); WHITE=(244,241,234); GREY=(168,162,154)
FRAME=(43,47,54); RULE=(43,47,54)
KF='/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf'
KB='/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf'
KM='/usr/share/fonts/truetype/noto/NotoKufiArabic-Medium.ttf'
MARK='/downloads/film1/logo_overlay.png'
IMG='/downloads/harvest/egy_afcon2021/img/'
OUT='/downloads/film29/build/cards/'
RAQM=ImageFont.Layout.RAQM
PX,PY,PW,PH=621,438,677,407
BORDER=10
TRAVEL=8   # px of crop travel across the hold, integer, no scaling

import sys
sys.path.insert(0,'/downloads/film29/build')
from glyph_guard import guard   # shared module: asks the font's own cmap, no hand-list

def f(p,s): return ImageFont.truetype(p,s,layout_engine=RAQM)
def ink(t,font):
    im=Image.new('L',(8,8)); b=ImageDraw.Draw(im).textbbox((0,0),t,font=font); return b[3]-b[1]
def fit(t,path,target,lo=40,hi=260):
    while hi-lo>1:
        m=(lo+hi)//2
        if ink(t,f(path,m))<target: lo=m
        else: hi=m
    return lo

def ground(counter=None):
    im=Image.new('RGBA',(W,H),NAVY+(255,)); d=ImageDraw.Draw(im)
    d.rectangle([38,38,W-39,H-39],outline=FRAME+(255,),width=3)
    if counter:
        d.text((62,44),counter,font=f(KM,40),fill=GREY+(255,),anchor='la')
    m=Image.open(MARK).convert('RGBA'); mh=88; m=m.resize((int(m.width*mh/m.height),mh),Image.LANCZOS)
    im.paste(m,(W-68-m.width,40),m)
    return im

def headline(lines, inkh, ytop, colour=WHITE):
    size=fit(lines[0],KF,inkh); font=f(KF,size)
    lay=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(lay)
    y=ytop
    for ln in lines:
        b=d.textbbox((0,0),ln,font=font,anchor='ma')
        d.text((W//2,y-b[1]),ln,font=font,fill=colour+(255,),anchor='ma')
        y+=int(inkh*1.85)
    return lay

def rule_plate(sub, has_print=False):
    lay=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(lay)
    if has_print:
        x0,y0,x1,y1=PX-BORDER,PY-BORDER,PX+PW+BORDER,PY+PH+BORDER
        for r in ((x0,y0,x1,y0+BORDER),(x0,y1-BORDER,x1,y1),
                  (x0,y0,x0+BORDER,y1),(x1-BORDER,y0,x1,y1)):
            d.rectangle(r,fill=WHITE+(255,))
    d.line([500,951,1420,951],fill=RULE+(255,),width=3)
    if sub:
        bf=f(KB,46); bb=d.textbbox((0,0),sub,font=bf)
        bw=bb[2]-bb[0]+60; bh=103; bx=W//2-bw//2; by=872
        d.rectangle([bx,by,bx+bw,by+bh],fill=NAVY2+(255,),outline=ORANGE+(255,),width=3)
        d.text((bx+bw//2,by+bh//2-(bb[1]+bb[3])//2),sub,font=bf,fill=WHITE+(255,),anchor='ma')
    return lay

def photo_src(name):
    im=Image.open(IMG+name).convert('RGB')
    im=ImageEnhance.Color(im).enhance(0.62); im=ImageEnhance.Contrast(im).enhance(0.94)
    tw,th=PW+TRAVEL,PH
    r=max(tw/im.width, th/im.height)
    im=im.resize((max(tw,int(im.width*r)+1),max(th,int(im.height*r)+1)),Image.LANCZOS)
    l=(im.width-tw)//2; t=(im.height-th)//2
    return im.crop((l,t,l+tw,t+th))

def build(beat, n, total_ch):
    kind=beat['kind']; head=beat['head']; sub=beat.get('sub','')
    # guard what will be DRAWN, never narration: a script is spoken
    head=[]; dropped=[]
    for ln in beat['head']:
        t,d=guard(ln,KF); head.append(t); dropped+=d
    sub2,d=guard(sub,KF); sub=sub2; dropped+=d
    if dropped:
        raise SystemExit('FONT COVERAGE beat %s: dropped %r in font %s' % (n, dropped, font_id(KF)))
    counter='%s من %s'%(beat.get('ch_ar',''), beat.get('chtot_ar','')) if beat.get('ch_ar') else None
    g=ground(counter); g.convert('RGB').save(OUT+'base_%02d.png'%n)
    if kind=='card':
        ih=140; blk=int(ih*1.85)*len(head)
        h=headline(head,ih,max(120,(1080-blk)//2-90))
    elif kind=='open':
        h=headline(head,170,200)
    else:
        h=headline(head,90,137)
    h.save(OUT+'head_%02d.png'%n)
    rp=rule_plate(sub, bool(beat['imgs'])); rp.save(OUT+'plate_%02d.png'%n)
    if beat['imgs']:
        photo_src(beat['imgs'][0]).save(OUT+'print_%02d.png'%n)
    return True

if __name__=='__main__':
    B=json.load(open('/downloads/film29/script_v2.json'))
    chmap={}
    for b in B: build(b,b['n'],5)
    print('rendered', len(B))
