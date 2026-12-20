#!/usr/bin/env python3
# EDGE tactical diagram renderer - vertical 1080x1920
import os, sys, math, subprocess, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
BG=(6,7,9); PITCH=(15,19,23); MARK=(54,64,75); TEXT=(242,243,245); ORANGE=(255,122,26)
AMBER=(245,165,36); GREY=(139,148,158); RED=(232,69,60); WHITE=(233,235,238); DIM=(92,102,111)

F_XB="/usr/share/fonts/truetype/noto/NotoKufiArabic-ExtraBold.ttf"
F_B="/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
F_M="/usr/share/fonts/truetype/noto/NotoKufiArabic-Medium.ttf"
F_L="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ORANGE_RGB=(255,122,26); AMBER_RGB=(245,165,36); RED_RGB=(232,69,60); WHITE_RGB=(233,235,238); PITCH_RGB=(12,15,18)

PX0,PY0,PX1,PY1 = 150,430,930,1570
PW,PH = PX1-PX0, PY1-PY0
def P(fx,fy): return (PX0+fx*PW, PY0+fy*PH)

_fc={}
def font(path,size):
    k=(path,size)
    if k not in _fc: _fc[k]=ImageFont.truetype(path,size)
    return _fc[k]

_tc={}
def timg(text,path,size,color,rtl=True):
    k=(text,path,size,color,rtl)
    im=_tc.get(k)
    if im is None:
        f=font(path,size)
        if rtl:
            bb=f.getbbox(text,direction="rtl",language="ar")
        else:
            bb=f.getbbox(text)
        w=max(bb[2]-bb[0],1)+8; h=max(bb[3]-bb[1],1)+8
        im=Image.new("RGBA",(w,h),(0,0,0,0))
        d=ImageDraw.Draw(im)
        if rtl:
            d.text((4-bb[0],4-bb[1]),text,font=f,fill=color,direction="rtl",language="ar")
        else:
            d.text((4-bb[0],4-bb[1]),text,font=f,fill=color)
        _tc[k]=im
    return im

def blit(img,txt,x,y,anchor="ra",alpha=1.0):
    im=timg(*txt) if isinstance(txt,tuple) else txt
    if alpha<1.0:
        im=im.copy(); im.putalpha(im.getchannel("A").point(lambda v:int(v*alpha)))
    if anchor=="ra": pos=(x-im.width, y-im.height//2)
    elif anchor=="la": pos=(x, y-im.height//2)
    elif anchor=="mm": pos=(x-im.width//2, y-im.height//2)
    elif anchor=="ma": pos=(x-im.width//2, y-im.height)
    elif anchor=="mt": pos=(x-im.width//2, y)
    elif anchor=="rt": pos=(x-im.width, y)
    else: pos=(x,y)
    pos=(int(pos[0]),int(pos[1]))
    img.alpha_composite(im,pos)

def ease(p):
    p=max(0.0,min(1.0,p)); return p*p*(3-2*p)
def lerp(a,b,p): return a+(b-a)*p
def lerp2(a,b,p): return (lerp(a[0],b[0],p), lerp(a[1],b[1],p))
def clamp01(x): return max(0.0,min(1.0,x))

# ---------------- pitch base ----------------
def build_base():
    S=2
    im=Image.new("RGB",(W*S,H*S),BG)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle([PX0*S,PY0*S,PX1*S,PY1*S],radius=26*S,fill=PITCH)
    lw=max(2,int(2.2*S))
    m=MARK
    d.rounded_rectangle([PX0*S,PY0*S,PX1*S,PY1*S],radius=26*S,outline=m,width=lw)
    # halfway
    d.line([PX0*S,(PY0+PH/2)*S,PX1*S,(PY0+PH/2)*S],fill=m,width=lw)
    # centre circle + spot
    r=0.088*PH
    cx,cy=(PX0+PW/2)*S,(PY0+PH/2)*S
    d.ellipse([cx-r*S,cy-r*S,cx+r*S,cy+r*S],outline=m,width=lw)
    d.ellipse([cx-4*S,cy-4*S,cx+4*S,cy+4*S],fill=m)
    # penalty areas
    pa_w=0.60*PW; pa_d=0.157*PH; ga_w=0.28*PW; ga_d=0.055*PH
    for top in (True,False):
        y0=PY0 if top else PY1
        sign=1 if top else -1
        def rect(x0,yy0,x1,yy1):
            d.rectangle([min(x0,x1),min(yy0,yy1),max(x0,x1),max(yy0,yy1)],outline=m,width=lw)
        rect((PX0+PW/2-pa_w/2)*S,y0*S,(PX0+PW/2+pa_w/2)*S,(y0+sign*pa_d)*S)
        rect((PX0+PW/2-ga_w/2)*S,y0*S,(PX0+PW/2+ga_w/2)*S,(y0+sign*ga_d)*S)
        # spot
        sy=(y0+sign*0.105*PH)*S
        d.ellipse([(PX0+PW/2)*S-3.5*S,sy-3.5*S,(PX0+PW/2)*S+3.5*S,sy+3.5*S],fill=m)
        # arc
        ar=0.088*PH*S
        bbox=[(PX0+PW/2)*S-ar,sy-ar,(PX0+PW/2)*S+ar,sy+ar]
        start,end=(20,160) if top else (200,340)
        d.arc(bbox,start,end,fill=m,width=lw)
        # goal
        gy0=(y0-sign*0.018*PH)*S; gy1=y0*S
        d.rectangle([(PX0+PW/2-0.09*PW)*S,min(gy0,gy1),(PX0+PW/2+0.09*PW)*S,max(gy0,gy1)],outline=m,width=lw)
    im=im.resize((W,H),Image.LANCZOS)
    return im

BASE=build_base()

# ---------------- drawing primitives ----------------
def marker(d,pos,r,kind,alpha=1.0,ring=None):
    x,y=pos
    a=int(255*alpha)
    if kind=="nufc":
        d.ellipse([x-r,y-r,x+r,y+r],fill=ORANGE_RGB+(a,))
        d.ellipse([x-r,y-r,x+r,y+r],outline=(10,10,10,a),width=3)
    else:
        d.ellipse([x-r,y-r,x+r,y+r],fill=(16,19,23,a))
        d.ellipse([x-r,y-r,x+r,y+r],outline=(233,235,238,a),width=4)
    if ring:
        rr=r*ring
        d.ellipse([x-rr,y-rr,x+rr,y+rr],outline=AMBER_RGB+(int(200*alpha),),width=3)

def arrow(d,p0,p1,color,w=6,alpha=255,head=16):
    d.line([p0,p1],fill=color+(alpha,),width=w)
    ang=math.atan2(p1[1]-p0[1],p1[0]-p0[0])
    for s in (-1,1):
        a=ang+s*0.45
        d.line([p1,(p1[0]-head*math.cos(a),p1[1]-head*math.sin(a))],fill=color+(alpha,),width=w)

def dashed(d,p0,p1,color,w=5,dash=18,gap=14,alpha=255,upto=1.0):
    dx=p1[0]-p0[0]; dy=p1[1]-p0[1]
    L=math.hypot(dx,dy)*upto
    if L<=1: return
    ux,uy=dx/math.hypot(dx,dy),dy/math.hypot(dx,dy)
    t=0
    while t<L:
        e=min(t+dash,L)
        d.line([(p0[0]+ux*t,p0[1]+uy*t),(p0[0]+ux*e,p0[1]+uy*e)],fill=color+(alpha,),width=w)
        t=e+gap

def bezier(p0,p1,p2,steps=40,upto=1.0):
    pts=[]
    n=max(2,int(steps*upto))
    for i in range(n+1):
        t=i/steps
        x=(1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0]
        y=(1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]
        pts.append((x,y))
    return pts

def pill(img,text,cx,cy,fs=40,fg="#0B0B0B",bg=ORANGE,alpha=1.0,padx=26,pady=14,border=None):
    t=timg(text,F_B,fs,fg)
    w=t.width+padx*2; h=t.height+pady*2
    layer=Image.new("RGBA",(w,h),(0,0,0,0))
    d=ImageDraw.Draw(layer)
    d.rounded_rectangle([0,0,w-1,h-1],radius=h//2,fill=bg if isinstance(bg,tuple) else bg)
    if border:
        d.rounded_rectangle([0,0,w-1,h-1],radius=h//2,outline=border,width=2)
    layer.alpha_composite(t,(padx,pady))
    if alpha<1.0:
        layer.putalpha(layer.getchannel("A").point(lambda v:int(v*alpha)))
    img.alpha_composite(layer,(int(cx-w/2),int(cy-h/2)))

def leader(d,p0,p1,color=None,alpha=120):
    c=color if isinstance(color,tuple) else ORANGE_RGB
    d.line([p0,p1],fill=c+(alpha,),width=2)


def sub_row(img,x,y,alpha=1.0,big=True):
    t1=timg("برينتفورد ضد نيوكاسل",F_M,32,GREY)
    t2=timg("الدقيقة ٣١",F_M,32,ORANGE)
    w=t1.width+t2.width+46
    x0=x-w
    img.alpha_composite(apply_alpha(t2,alpha),(int(x0),int(y-t2.height/2)))
    d=ImageDraw.Draw(img)
    d.ellipse([x0+t2.width+18,y-4,x0+t2.width+26,y+4],fill=ORANGE+(int(255*alpha),))
    img.alpha_composite(apply_alpha(t1,alpha),(int(x0+t2.width+46),int(y-t1.height/2)))

def apply_alpha(im,a):
    if a>=0.999: return im
    im=im.copy(); im.putalpha(im.getchannel("A").point(lambda v:int(v*a))); return im

def score_chip(img,x,y,s1,s2,alpha=1.0):
    fa=font(F_B,30)
    n1=timg("نيوكاسل",F_B,30,(11,11,11)); n2=timg("برينتفورد",F_B,30,(11,11,11))
    d1=timg(s1,F_B,32,(11,11,11)); d2=timg(s2,F_B,32,(11,11,11))
    gap=12; dash=16
    w=18+n2.width+gap+d1.width+dash+8+d2.width+gap+n1.width+18
    h=n1.height+18
    layer=Image.new("RGBA",(int(w),int(h)),(0,0,0,0))
    dl=ImageDraw.Draw(layer)
    dl.rounded_rectangle([0,0,w-1,h-1],radius=h//2,fill=(245,165,36,240))
    cx=18
    layer.alpha_composite(n2,(int(cx),int((h-n2.height)/2))); cx+=n2.width+gap
    layer.alpha_composite(d1,(int(cx),int((h-d1.height)/2))); cx+=d1.width
    dl.rounded_rectangle([cx+4,h/2-2,cx+4+dash,h/2+2],radius=2,fill=(11,11,11,255)); cx+=dash+8
    layer.alpha_composite(d2,(int(cx),int((h-d2.height)/2))); cx+=d2.width+gap
    layer.alpha_composite(n1,(int(cx),int((h-n1.height)/2)))
    img.alpha_composite(layer,(int(x),int(y)))

# ---------------- timeline ----------------
def probe(path):
    try:
        out=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",path]).decode().strip()
        return float(out)
    except Exception:
        return None

MANIFEST=json.load(open(os.environ.get("EDGE_MANIFEST","/tmp/tactics/manifest-ep1.json"),encoding="utf-8"))

STATES={"pitch_in","line_up","unpressed","space_behind","keeper_card","free_kick","principle"}

def validate(m):
    errs=[]
    if not m.get("facts",{}).get("match"): errs.append("facts.match missing: the piece must name the match it is about")
    if not m.get("facts",{}).get("sources"): errs.append("facts.sources missing: the claims must trace to a report")
    if len(m.get("hook",[]))<2: errs.append("hook needs two lines")
    if not m.get("thesis"): errs.append("thesis missing")
    if len(m.get("beats",[]))<3: errs.append("fewer than three beats")
    for i,b in enumerate(m.get("beats",[])):
        if b.get("state") not in STATES: errs.append("beat %d: unknown state %r"%(i,b.get('state')))
        if not b.get("line"): errs.append("beat %d: no line text"%i)
        if not b.get("audio"): errs.append("beat %d: no audio file"%i)
    if errs:
        raise SystemExit("manifest rejected:\n  - " + "\n  - ".join(errs))

validate(MANIFEST)

def build_timeline():
    beats=MANIFEST["beats"]
    segs=[("intro",MANIFEST.get("intro_seconds",3.2))]
    for b in beats:
        p=b["audio"]
        d=probe(p) if os.path.exists(p) else b.get("seconds")
        segs.append((b["state"],(d or 3.5)+b.get("pad",0.45)))
    segs.append(("outro",MANIFEST.get("outro_seconds",3.6)))
    return segs,[b.get("audio") for b in beats]

SEGS, DURS = build_timeline()
TOTAL=sum(s[1] for s in SEGS)
OFFS=[]
acc=0.0
for name,d in SEGS:
    OFFS.append((name,acc,d)); acc+=d

def seg_at(t):
    for i,(name,st,d) in enumerate(OFFS):
        if t < st+d: return name, st, d, (t-st)/d
    name,st,d=OFFS[-1]
    return name,st,d,1.0

def t_of(name,frac=0.0):
    for n,st,d in OFFS:
        if n==name: return st+frac*d
    return 0.0

# ---------------- state ----------------
LINE_Y0, LINE_Y1 = 0.455, 0.412
MURPHY=(0.24,0.585)
JOEL_START=(0.60,0.30); JOEL_END=(0.695,0.795)
PASS_END=(0.665,0.775)
KEEPER0=(0.50,0.930); KEEPER1=(0.705,0.842)
FOUL=(0.70,0.815)

def state(t):
    s={}
    s["line_step"]=0.0; s["joel"]=0.0; s["pass"]=0.0; s["keeper"]=0.0
    s["zone"]=0.0; s["flash"]=0.0; s["card"]=0.0; s["score"]="1-0"; s["score_pop"]=0.0
    s["fk"]=0.0; s["pitch"]=0.0; s["markers"]=0.0
    name,st,d,p=seg_at(t)
    s["seg"]=name; s["p"]=p
    if name=="intro":
        s["pitch"]=0.45
        s["markers"]=0.0
    elif name=="pitch_in":
        s["pitch"]=lerp(0.45,1.0,ease(clamp01(p*2.2)))
        s["markers"]=ease(clamp01((p-0.15)/0.55))
    elif name=="line_up":
        s["pitch"]=1.0; s["markers"]=1.0
        s["line_step"]=ease(clamp01((p-0.12)/0.55))
    elif name=="unpressed":
        s["pitch"]=1.0; s["markers"]=1.0; s["line_step"]=1.0
    elif name=="space_behind":
        s["pitch"]=1.0; s["markers"]=1.0; s["line_step"]=1.0
        s["zone"]=ease(clamp01(p*3))
        s["pass"]=ease(clamp01((p-0.15)/0.45))
        s["joel"]=ease(clamp01((p-0.22)/0.6))
    elif name=="keeper_card":
        s["pitch"]=1.0; s["markers"]=1.0; s["line_step"]=1.0; s["zone"]=1.0; s["pass"]=1.0; s["joel"]=1.0
        s["keeper"]=ease(clamp01((p-0.05)/0.5))
        s["flash"]=ease(clamp01((p-0.55)/0.2))
        s["card"]=ease(clamp01((p-0.6)/0.3))
    elif name=="free_kick":
        s["pitch"]=1.0; s["markers"]=0.55; s["line_step"]=1.0; s["zone"]=0.35; s["pass"]=1.0; s["joel"]=1.0; s["keeper"]=1.0
        s["fk"]=ease(clamp01((p-0.1)/0.55))
        s["score"]="1-1" if p>0.55 else "1-0"
        s["score_pop"]=1.0-abs(clamp01((p-0.55)/0.25)-0.5)*2
        if p>0.85: s["score"]="1-4"
    elif name=="principle":
        # phase A: the line steps up and holds, sound.  phase B: the space opens, the press is missing.
        s["pitch"]=1.0; s["markers"]=0.75; s["keeper"]=0.0; s["pass"]=0.0; s["joel"]=0.0
        s["line_step"]=1.0
        s["score"]="1-4"
        s["n7b"]=ease(clamp01((p-0.46)/0.26))
        s["zone"]=0.75*s["n7b"]
    else:
        s["pitch"]=0.25; s["markers"]=0.0
    return s

# ---------------- scene ----------------
def draw(t, img):
    s=state(t)
    seg=s["seg"]; p=s["p"]
    glow=Image.new("RGBA",(W,H),(0,0,0,0))
    dg=ImageDraw.Draw(glow)
    crisp=Image.new("RGBA",(W,H),(0,0,0,0))
    dc=ImageDraw.Draw(crisp)

    pitch_alpha=s["pitch"]
    if pitch_alpha<1.0:
        img=Image.blend(img,BASE,pitch_alpha) if False else img
    # base already has pitch; for dim effect overlay black
    if pitch_alpha<1.0:
        ov=Image.new("RGBA",(W,H),(6,7,9,int(255*(1-pitch_alpha))))
        img.alpha_composite(ov)

    ma=s["markers"]
    line_y=lerp(LINE_Y0,LINE_Y1,s["line_step"])
    line_pts=[P(x,line_y) for x in (0.16,0.37,0.63,0.84)]
    keeper=lerp2(KEEPER0,KEEPER1,s["keeper"])
    joel=lerp2(JOEL_START,JOEL_END,s["joel"])
    ball=lerp2(P(*MURPHY),P(*PASS_END),s["pass"])

    # zone band behind the line
    if s["zone"]>0:
        top=P(0.0,line_y+0.02); bot=P(0.0,0.845)
        a=int(26*s["zone"])
        dg.rectangle([PX0,top[1],PX1,bot[1]],fill=ORANGE_RGB+(a,))
        dg.line([PX0,top[1],PX1,top[1]],fill=ORANGE_RGB+(int(200*s["zone"]),),width=4)

    # Brentford back four + keeper
    if ma>0:
        for pt in line_pts:
            marker(dg,pt,20,"bfc",ma)
        marker(dg,P(*keeper),20,"bfc",ma)
        dg.line([line_pts[0],line_pts[-1]],fill=(233,235,238,int(90*ma)),width=3)
        # newcastle attackers
        for pt in [(0.33,0.345),(0.86,0.375)]:
            marker(dg,P(*pt),19,"nufc",ma)
        marker(dg,P(*joel),20,"nufc",ma,ring=1.7 if seg=="t3" else None)
        # murphy with ball
        marker(dg,P(*MURPHY),21,"nufc",ma,ring=1.75 if seg in ("t2","t3") else None)

    # pass + ball
    if s["pass"]>0:
        dashed(dg,P(*MURPHY),P(*PASS_END),AMBER,w=6,upto=s["pass"])
        dg.ellipse([ball[0]-9,ball[1]-9,ball[0]+9,ball[1]+9],fill=(255,255,255,255))
    elif ma>0:
        b=P(*MURPHY)
        dg.ellipse([b[0]-9,b[1]-9,b[0]+9,b[1]+9],fill=(255,255,255,255))

    # foul flash
    if s["flash"]>0:
        r=18+60*s["flash"]
        fx,fy=P(*FOUL)
        dg.ellipse([fx-r,fy-r,fx+r,fy+r],outline=RED_RGB+(int(230*s["flash"]),),width=6)

    # free kick curve
    if s["fk"]>0:
        p0=P(0.62,0.83); p1=P(0.52,0.70); p2=P(0.42,0.985)
        pts=bezier(p0,p1,p2,steps=44,upto=s["fk"])
        if len(pts)>1: dg.line(pts,fill=ORANGE_RGB+(235,),width=7)

    # blur pass: soft glow
    small=glow.resize((W//2,H//2),Image.BILINEAR)
    g2=small.filter(ImageFilter.GaussianBlur(7)).resize((W,H),Image.BILINEAR)
    img.alpha_composite(g2)
    g3=small.filter(ImageFilter.GaussianBlur(1.0)).resize((W,H),Image.BILINEAR)
    img.alpha_composite(g3)

    # ---------- text / labels ----------
    # logo, always
    logo_y=PY1+58
    dc.rounded_rectangle([PX0,logo_y-4,PX0+14,logo_y+38],radius=3,fill=ORANGE)
    blit(crisp,(("EDGE",F_L,34,"#FFFFFF",False)),PX0+26,logo_y+17,"la",0.95)
    blit(crisp,(("خطوط",F_B,30,GREY)),PX1,logo_y+17,"ra",0.9)
    if seg not in ("intro","outro"):
        blit(crisp,(("محاكاة تكتيكية",F_M,23,DIM)),PX1,logo_y-44,"ra",0.85)

    if seg=="intro" or t<t_of("pitch_in",0.2):
        a=1.0
        pill(crisp,"تحليل تكتيكي",PX1-118,104,fs=27,fg="#FFFFFF",bg=(0,0,0,0),alpha=a,border=ORANGE)
        blit(crisp,((MANIFEST["hook"][0],F_XB,70,TEXT)),PX1,146,"rt",a)
        blit(crisp,((MANIFEST["hook"][1],F_XB,70,ORANGE)),PX1,230,"rt",a)
        sub_row(crisp,PX1,356,a,big=True)
    if seg=="pitch_in" and p>0.15:
        a=ease(clamp01((p-0.15)/0.35))
        blit(crisp,((MANIFEST["thesis"],F_XB,44,ORANGE)),PX1,392,"ra",a)
    # score chip
    if ma>0 and seg not in ("intro","outro"):
        a1,a2=s["score"].split("-")
        score_chip(crisp,PX0+18,PY0+18,a1,a2,1.0)

    # legend
    if ma>0.5:
        lx=PX1-16; ly=PY0+86
        t_n=timg("نيوكاسل",F_M,24,GREY); t_b=timg("برينتفورد",F_M,24,GREY)
        crisp.alpha_composite(t_n,(int(lx-t_n.width),int(ly-14)))
        dc.ellipse([lx-t_n.width-30,ly-8,lx-t_n.width-14,ly+8],fill=ORANGE+(255,))
        crisp.alpha_composite(t_b,(int(lx-t_n.width-40-t_b.width),int(ly-14)))
        bx=lx-t_n.width-40-t_b.width-24
        dc.ellipse([bx,ly-9,bx+18,ly+9],fill=(16,19,23,255),outline=(233,235,238,255),width=3)

    # labels
    if seg=="line_up" and p>0.25:
        a=ease(clamp01((p-0.25)/0.35))
        lx,ly=P(0.0,line_y)
        pill(crisp,"خط الدفاع",PX1-6,ly-52,fs=34,fg="#0B0B0B",bg=ORANGE,alpha=a)
        leader(dc,(PX1-70,ly-40),(P(0.84,line_y)[0],ly-6),ORANGE,int(120*a))
        # up arrow
        ax,ay=P(0.955,line_y+0.06)
        arrow(dc,(ax,ay),(ax,ay-70),AMBER,w=5,alpha=int(220*a))
        pill(crisp,"من غير ضغط",P(*MURPHY)[0]+150,P(*MURPHY)[1]+92,fs=32,fg="#FFFFFF",bg=(20,23,27,235),alpha=a,border=AMBER)
    if seg=="unpressed" and p>0.25:
        a=ease(clamp01((p-0.25)/0.3))
        pill(crisp,"من غير ضغط",P(*MURPHY)[0]+150,P(*MURPHY)[1]+92,fs=32,fg="#FFFFFF",bg=(20,23,27,235),alpha=a,border=AMBER)
    if seg=="space_behind" and p>0.3:
        a=ease(clamp01((p-0.3)/0.35))
        pill(crisp,"المساحة ورا الخط",PX0+230,P(0,0.505)[1],fs=34,fg="#0B0B0B",bg=ORANGE,alpha=a)
    if seg=="keeper_card":
        if p>0.5:
            a=ease(clamp01((p-0.5)/0.3))
            pill(crisp,"الحارس برّه",PX0+170,P(*KEEPER1)[1]-80,fs=32,fg="#FFFFFF",bg=(20,23,27,235),alpha=a,border=AMBER)
        if s["card"]>0:
            a=s["card"]
            cw=176; ch=190
            cx=P(*FOUL)[0]-250; cy=P(*FOUL)[1]-215
            dc.rounded_rectangle([cx,cy,cx+cw,cy+ch],radius=14,fill=(232,69,60,int(255*a)))
            blit(crisp,(("طرد",F_XB,50,"#FFFFFF")),cx+cw/2,cy+ch/2-18,"mm",a)
            blit(crisp,(("الدقيقة ٣١",F_B,26,"#FFFFFF")),cx+cw/2,cy+ch-40,"mm",a)
    if seg=="free_kick" and p>0.15:
        a=ease(clamp01((p-0.15)/0.3))
        pill(crisp,"فاول مباشر",P(0.62,0.83)[0]+40,P(0.62,0.83)[1]+70,fs=30,fg="#FFFFFF",bg=(20,23,27,235),alpha=a,border=ORANGE)
        if p>0.62:
            blit(crisp,(("بارنز",F_XB,44,TEXT)),PX1-30,PY0+120,"ra",ease(clamp01((p-0.62)/0.2)))
    if seg=="principle":
        # phase A label: the line is not the mistake
        a1=ease(clamp01(p/0.15))*(1-ease(clamp01((p-0.34)/0.10)))
        if a1>0.02:
            pill(crisp,"الخط العالي مش غلط",PX1-40,P(0,0.50)[1],fs=34,fg="#0B0B0B",bg=ORANGE,alpha=a1)
        if s["n7b"]>0.05:
            a=s["n7b"]
            dc.rectangle([0,PY0+150,W,PY0+470],fill=(6,7,9,int(200*a)))
            dc.line([PX0+40,PY0+180,PX1-40,PY0+180],fill=ORANGE_RGB+(int(160*a),),width=3)
            blit(crisp,(("الغلط إن المساحة",F_XB,62,TEXT)),PX1-30,PY0+250,"ra",a)
            blit(crisp,(("تفضل مفتوحة",F_XB,62,TEXT)),PX1-30,PY0+325,"ra",a)
            blit(crisp,(("من غير ضغط على الكرة",F_XB,50,ORANGE)),PX1-30,PY0+405,"ra",a)
    if seg=="outro":
        a=ease(clamp01(p*3))
        dc.rectangle([0,0,W,H],fill=(6,7,9,255))
        dc.rounded_rectangle([W/2-60,H/2-190,W/2-24,H/2-154],radius=5,fill=ORANGE)
        blit(crisp,(("EDGE",F_L,96,"#FFFFFF",False)),W/2+70,H/2-172,"mm",a)
        blit(crisp,(("خطوط",F_XB,96,ORANGE)),W/2,H/2-20,"mm",a)
        blit(crisp,((MANIFEST.get("tagline",""),F_M,42,GREY)),W/2,H/2+80,"mm",a)
        blit(crisp,((MANIFEST.get("episode",""),F_M,34,DIM)),W/2,H/2+146,"mm",a)
        blit(crisp,((MANIFEST.get("subject",""),F_M,34,DIM)),W/2,H/2+196,"mm",a)

    # progress bar
    prog=clamp01(t/TOTAL)
    dc.rectangle([0,H-6,W,H],fill=(20,23,27,255))
    dc.rectangle([0,H-6,int(W*prog),H],fill=ORANGE_RGB+(255,))
    img.alpha_composite(crisp)
    return img

def main():
    mode=sys.argv[1] if len(sys.argv)>1 else "video"
    if mode=="stills":
        times=[float(x) for x in sys.argv[2].split(",")]
        for tt in times:
            img=Image.new("RGBA",(W,H),BG); img.alpha_composite(BASE.convert("RGBA"))
            img=draw(tt,img)
            out=f"/tmp/tactics/still_{tt:.1f}.png"; img.convert("RGB").save(out); print(out)
        return
    # video: chunked  video <start> <end> <out>
    start=int(sys.argv[2]) if len(sys.argv)>2 else 0
    end=int(sys.argv[3]) if len(sys.argv)>3 else int(TOTAL*FPS)+1
    out=sys.argv[4] if len(sys.argv)>4 else "/tmp/tactics/seg.mp4"
    cmd=["ffmpeg","-y","-v","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-"]
    cmd+=["-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",out]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    n=end
    for i in range(start,end):
        t=i/FPS
        img=Image.new("RGBA",(W,H),BG); img.alpha_composite(BASE.convert("RGBA"))
        img=draw(t,img)
        proc.stdin.write(img.convert("RGB").tobytes())
        if i%100==0: print(i,n,flush=True)
    proc.stdin.close(); proc.wait()
    print("done", start, end, TOTAL)

if __name__=="__main__":
    main()
