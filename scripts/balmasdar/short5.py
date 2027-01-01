#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Short 5 (film 5's jobs map), vertical 1080x1920, built from the film's own audio lines 14-17.

No re-voicing: the four wavs are the film's narration, concatenated in order.
Card 1 is the approved hook (short5/c1.png); the last card says the full film exists.
"""
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
BG, PAPER, MUTED, COPPER = (11, 10, 13), '#F6F4EE', '#8E9791', '#D4A360'
FONTD = '/downloads/fonts/IBMPlexSansArabic-'
SRC = Path('/tmp/ai05build')
OUT = Path('/downloads/ai-field/short5')
TMP = OUT / 'tmp'
OUT.mkdir(parents=True, exist_ok=True)
TMP.mkdir(exist_ok=True)


def font(size, weight='Bold'):
    return ImageFont.truetype(FONTD + weight + '.ttf', size)


def canvas():
    im = Image.new('RGB', (W, H), BG)
    return im, ImageDraw.Draw(im)


def center(d, y, text, size, color=PAPER, weight='Bold', maxw=W - 140):
    while size > 24:
        f = font(size, weight)
        if d.textlength(text, font=f, direction='rtl', language='ar') <= maxw:
            break
        size -= 2
    d.text((W // 2, y), text, font=font(size, weight), fill=color, anchor='ma',
           direction='rtl', language='ar')
    return size


def footer(d, text):
    d.text((W - 70, 1560), text, font=font(34, 'Regular'), fill=MUTED, anchor='ra',
           direction='rtl', language='ar')


def s14():
    im, d = canvas()
    center(d, 480, 'المنصة الحكومية', 56, MUTED, 'Regular')
    center(d, 640, '٣١٫٦٧ مليون', 150, COPPER, 'Bold')
    center(d, 850, 'قوة العمل', 84, PAPER)
    center(d, 970, 'عام ٢٠٢٤', 64, PAPER, 'Regular')
    footer(d, 'آفاق المهن والتوظيف')
    return im


def s15():
    im, d = canvas()
    center(d, 480, 'وعلى نفس الصفحة', 56, MUTED, 'Regular')
    center(d, 640, '٦٫٦٣٪', 170, COPPER, 'Bold')
    center(d, 860, 'بطالة', 84, PAPER)
    center(d, 980, 'والسنة جنبها: عام ٢٠٢٤', 56, PAPER, 'Regular')
    footer(d, 'آفاق المهن والتوظيف')
    return im


def s16():
    im, d = canvas()
    center(d, 420, 'جهاز الإحصاء، نوفمبر', 56, MUTED, 'Regular')
    center(d, 580, '٣٥٫٧٥٧ مليون', 140, COPPER, 'Bold')
    center(d, 780, 'قوة العمل', 84, PAPER)
    center(d, 900, 'الربع التالت ٢٠٢٦', 60, PAPER, 'Regular')
    center(d, 1010, 'بطالة ٦٪', 62, MUTED, 'Regular')
    footer(d, 'الجهاز المركزي للتعبئة والإحصاء')
    return im


def s17():
    im, d = canvas()
    center(d, 470, 'رقمين مختلفين', 92, PAPER)
    center(d, 590, 'لنفس المتغير', 92, PAPER)
    center(d, 760, 'بفارق سنتين', 96, COPPER)
    center(d, 900, 'والاتنين رسمي', 64, PAPER, 'Regular')
    footer(d, 'الفيلم الكامل على القناة')
    return im


def dur(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                 '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout.strip())


CARDS = {'c1': None, 's14': s14, 's15': s15, 's16': s16, 's17': s17}

# audio: the film's own lines 14-17, in order
parts = []
for n in (14, 15, 16, 17):
    p = TMP / f'l{n}.wav'
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(SRC / f'ai05-{n}.wav'),
                    '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', str(p)], check=True)
    parts.append(p)

alist = TMP / 'a.txt'
alist.write_text('\n'.join(f"file '{p}'" for p in parts) + '\n', encoding='utf-8')
voice = TMP / 'voice.wav'
subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
                '-i', str(alist), '-c:a', 'pcm_s16le', '-ar', '48000', '-ac', '1', str(voice)], check=True)
vt = dur(voice)

d14, d15, d16, d17 = (dur(TMP / f'l{n}.wav') for n in (14, 15, 16, 17))
HOOK = 4.0  # the first second promises a number; the hook holds four
timeline = [
    ('c1', HOOK),
    ('s14', d14 - HOOK),
    ('s15', d15),
    ('s16', d16),
    ('s17', d17),
]

# c1.png is already the approved hook card in place
for k, fn in CARDS.items():
    if fn:
        fn().save(OUT / f'{k}.png')

ilist = TMP / 'i.txt'
with open(ilist, 'w', encoding='utf-8') as fh:
    for card, d_ in timeline:
        fh.write(f"file '{OUT / (card + '.png')}'\n")
        fh.write(f"duration {d_:.3f}\n")
    fh.write(f"file '{OUT / (timeline[-1][0] + '.png')}'\n")

video = TMP / 'video.mp4'
subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
                '-i', str(ilist), '-r', '30', '-vsync', 'cfr', '-c:v', 'libx264', '-preset', 'ultrafast',
                '-tune', 'stillimage', '-crf', '20', '-pix_fmt', 'yuv420p',
                '-vf', 'scale=1080:1920,setsar=1', '-t', f'{vt:.3f}', str(video)], check=True)

final = OUT / 'ai05-short.mp4'
subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(video), '-i', str(voice),
                '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'volume=-1.5dB',
                '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '1', '-t', f'{vt:.3f}', str(final)], check=True)

print('voice', round(vt, 2), 'final', round(dur(final), 2), 'cards', [(c, round(x, 2)) for c, x in timeline])
