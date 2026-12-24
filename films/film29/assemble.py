# -*- coding: utf-8 -*-
"""Cut film 29's cards into beat clips: pan inside the print, drift on the headline,
grain on everything, a short fade up from navy. Nothing scales."""
import json, os, subprocess, sys
B=json.load(open('/downloads/film29/script_v2.json'))
D=json.load(open('/downloads/film29/build/durations.json')) if os.path.exists('/downloads/film29/build/durations.json') else {}
C='/downloads/film29/build/cards/'; O='/downloads/film29/build/clips/'
os.makedirs(O, exist_ok=True)
PW,PH,TRAVEL,PX,PY=677,407,8,621,438

def dur(b):
    if str(b['n']) in D: return float(D[str(b['n'])])
    est=len(b['vo'].split())*0.42+0.8
    if b['kind']=='open': est=max(30.0, est+2)
    return round(est,2)

def run(b):
    n=b['n']; d=dur(b); has=bool(b['imgs'])
    args=['ffmpeg','-y','-loop','1','-t',str(d),'-i',C+'base_%02d.png'%n,
          '-loop','1','-t',str(d),'-i',C+'head_%02d.png'%n,
          '-loop','1','-t',str(d),'-i',C+'plate_%02d.png'%n]
    if has: args+=['-loop','1','-t',str(d),'-i',C+'print_%02d.png'%n]
    f='[0:v]setsar=1[bg];[1:v]format=rgba[hd];[bg][hd]overlay=0:\'-3+3*t/%s\'[v1];'%d
    if has:
        f+=("[3:v]crop=%d:%d:'4+t*(%d/%s)':0[pr];[v1][pr]overlay=%d:%d[v2];"%(PW,PH,TRAVEL,d,PX,PY))
        f+="[v2][2:v]overlay=0:0[v3];"
    else:
        f+="[v1][2:v]overlay=0:0[v3];"
    f+="[v3]noise=alls=5:allf=t+u,fade=t=in:st=0:d=0.30:color=0x0B1522,format=yuv420p[v]"
    args+=['-filter_complex',f,'-map','[v]','-r','25','-c:v','libx264','-preset','veryfast',
           '-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',O+'beat_%02d.mp4'%n]
    r=subprocess.run(args,capture_output=True,text=True)
    if r.returncode!=0:
        print('FAIL',n,r.stderr[-800:]); sys.exit(1)
    return d

if __name__=='__main__':
    only=[int(x) for x in sys.argv[1:]] or [b['n'] for b in B]
    tot=0
    for b in B:
        if b['n'] not in only: continue
        d=run(b); tot+=d; print('beat',b['n'],b['kind'],round(d,2))
    print('total', round(tot,2))
