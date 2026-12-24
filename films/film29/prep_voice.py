# -*- coding: utf-8 -*-
"""Turn whatever the voice lane returns into one file per beat, measure it, and write the
beat durations the assembly uses. Handles a beat split into parts at a sentence boundary."""
import json, os, subprocess, glob, sys
B=json.load(open('/downloads/film29/script_v2.json'))
VO='/downloads/film29/vo/'; OUT='/downloads/film29/build/durations.json'
OPEN={1,22}
LEAD, TAIL = 0.20, 0.70

def dur(p):
    r=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],
                     capture_output=True,text=True)
    return float(r.stdout.strip())

os.makedirs(VO,exist_ok=True)
durs={}; missing=[]; total=0.0
for b in B:
    n=b['n']; base='B%02d'%n
    parts=sorted(p for p in glob.glob(VO+base+'*.mp3') if os.path.basename(p)!=base+'.mp3')
    final=VO+base+'.mp3'
    if parts:
        if os.path.exists(final): os.remove(final)
        lst='/tmp/%s.txt'%base
        open(lst,'w').write(''.join("file '%s'\n"%p for p in parts))
        subprocess.run(['ffmpeg','-y','-f','concat','-safe','0','-i',lst,'-c','copy',final],check=True)
        print('joined %d parts -> %s'%(len(parts),base+'.mp3'))
        for p in parts: os.remove(p)
    if not os.path.exists(final):
        missing.append(base); continue
    d=dur(final)
    hold=max(30.0,d+2.5) if n in OPEN else d+LEAD+TAIL
    durs[str(n)]=round(hold,2); total+=hold
json.dump(durs,open(OUT,'w'),indent=1)
print('beats measured: %d, missing: %s'%(len(durs), missing or 'none'))
print('film length: %.1f s = %d:%02d'%(total,int(total//60),int(total%60)))
sys.exit(2 if missing else 0)
