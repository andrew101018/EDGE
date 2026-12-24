# -*- coding: utf-8 -*-
"""Concat the beat clips, lay the voice on each beat's own start, normalise, mux."""
import json, os, subprocess
B=json.load(open('/downloads/film29/script_v2.json'))
CL='/downloads/film29/build/clips/'; VO='/downloads/film29/vo/'
OUT='/downloads/film29/build/film29_video.mp4'
durs=json.load(open('/downloads/film29/build/durations.json'))
lst='/downloads/film29/build/concat.txt'
with open(lst,'w') as f:
    for b in B: f.write("file '%sbeat_%02d.mp4'\n"%(CL,b['n']))
subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',lst,'-c','copy',OUT],check=True)
t=0.0; inputs=[]; filters=[]; idx=0
for b in B:
    n=b['n']; d=float(durs[str(n)])
    p=VO+'B%02d.mp3'%n
    if os.path.exists(p):
        inputs+=['-i',p]
        ms=int(round(t*1000))+200
        filters.append('[%d:a]adelay=%d|%d[a%d]'%(idx+1,ms,ms,idx))
        idx+=1
    t+=d
if idx:
    fc=';'.join(filters)+';'+''.join('[a%d]'%i for i in range(idx))+'amix=inputs=%d:normalize=0[mix];[mix]loudnorm=I=-16:TP=-1.5:LRA=11[aout]'%idx
    subprocess.run(['ffmpeg','-y','-i',OUT]+inputs+['-filter_complex',fc,'-map','0:v','-map','[aout]',
        '-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-shortest',
        '/downloads/film29/build/film29_master.mp4'],check=True)
    print('master with voice: %.2f s of video, %d voice files'%(t,idx))
else:
    print('no voice files yet; silent video at',OUT)
