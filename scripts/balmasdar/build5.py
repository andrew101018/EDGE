#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cards for film 5 (the jobs map) for بالمصدر.

Same drawing system as films 3 and 4: PIL with raqm shaping, direction='rtl'.
Every card here is one of the fifteen specified in pm-ai-05-jobs-map.md §6.

Rules enforced rather than remembered:
  * No line mixes scripts. Arabic lines use the Arabic face, Latin lines the
    Latin face, and a line carrying both raises.
  * Numbers on screen are Arabic-Indic, ٫ decimal and ٬ thousands, and a
    number never stands alone: it sits inside a sentence.
  * No chart on this film. The card rules say so, and a three-item list or a
    two-number comparison does not need a shape to say what it says.
  * An analysis card carries the word «تحليل» and no source line.
"""
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
BG = (11, 10, 13)
PAPER, MUTED, COPPER, GREEN, RED = '#F6F4EE', '#8E9791', '#D4A360', '#62C6A0', '#D9695F'
DIM = '#4A4752'

ARABIC = '/downloads/fonts/IBMPlexSansArabic-'
LATIN = '/downloads/fonts/IBMPlexSans-Regular.ttf'

ARABIC_RE = re.compile(r'[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')
LATIN_RE = re.compile(r'[A-Za-z]')

OUT = Path('/downloads/ai-field/build5/cards')
OUT.mkdir(parents=True, exist_ok=True)


def afont(size, weight='Bold'):
    return ImageFont.truetype(ARABIC + weight + '.ttf', size)


def lfont(size):
    return ImageFont.truetype(LATIN, size)


def canvas():
    im = Image.new('RGB', (W, H), BG)
    return im, ImageDraw.Draw(im)


def ar(d, xy, text, size, color=PAPER, weight='Bold', anchor='ra'):
    if LATIN_RE.search(text):
        raise ValueError(f'Arabic line carries Latin letters: {text!r}')
    d.text(xy, text, font=afont(size, weight), fill=color, anchor=anchor,
           direction='rtl', language='ar')


def en(d, xy, text, size, color=MUTED, anchor='ra'):
    if ARABIC_RE.search(text):
        raise ValueError(f'Latin line carries Arabic letters: {text!r}')
    d.text(xy, text, font=lfont(size), fill=color, anchor=anchor)


def center(d, y, text, size, color=PAPER, weight='Bold'):
    ar(d, (W // 2, y), text, size, color, weight, anchor='ma')


def label(d, y, text, color=MUTED, size=40):
    center(d, y, text, size, color, 'Regular')


def source(d, text_ar, text_en=None):
    """Bottom-right source line. Arabic and Latin never share a line."""
    y = H - 62
    if text_en:
        en(d, (W - 110, y - 46), text_en, 30)
    ar(d, (W - 110, y), text_ar, 30, MUTED, 'Regular')


def analysis(d):
    """The mark that says the next beat is ours, not a source's."""
    ar(d, (W - 110, H - 62), 'تحليل', 34, COPPER, 'SemiBold')


def wrap_center(d, y, text, size, color=PAPER, weight='Regular', maxw=1500, lh=1.55):
    words = text.split()
    lines, cur = [], ''
    f = afont(size, weight)
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f, direction='rtl', language='ar') <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    for ln in lines:
        center(d, y, ln, size, color, weight)
        y += int(size * lh)
    return y


# ------------------------------------------------------------------ the cards

def c01():
    """Hook: three numbers, each inside its sentence."""
    im, d = canvas()
    label(d, 92, 'منصة حكومية مصرية', MUTED, 42)
    center(d, 190, 'آفاق المهن والتوظيف', 88, PAPER)
    # Two figures, each with its unit and its subject; the year is written in
    # words, because ٢٠٣٠ at display size reads as a decimal (٢.٣.).
    rows = [
        ('أكتر من ٤٠٠', 'مهنة على المنصة', 72),
        ('٩٨٪', 'من المشتغلين شغالين في المهن دي', 84),
    ]
    y = 400
    for num, phrase, sz in rows:
        ar(d, (W - 330, y), num, sz, COPPER, 'Bold')
        ar(d, (W - 330, y + 96), phrase, 44, PAPER, 'Regular')
        y += 210
    ar(d, (W - 330, y + 20), 'وتوقّع لكل مهنة لحد ألفين وتلاتين', 50, PAPER, 'Regular')
    source(d, 'وزارة التخطيط والعمل')
    return im


def c02():
    """Who made it, and when."""
    im, d = canvas()
    label(d, 92, 'المنصة', MUTED, 42)
    center(d, 190, 'آفاق المهن والتوظيف', 92, PAPER)
    en(d, (W // 2, 320), 'Egypt Occupational Outlook', 44, MUTED, 'ma')
    center(d, 450, 'أبريل ٢٠٢٥ · مشروع دعم التشغيل', 56, COPPER, 'SemiBold')
    wrap_center(d, 600, 'وزارة التخطيط والتنمية الاقتصادية والتعاون الدولي، مع وزارة العمل.', 48, PAPER, 'Regular', 1300)
    source(d, 'وزارة التخطيط، ١٨ أبريل ٢٠٢٥')
    return im


def c03():
    """What one occupation file holds: five fields."""
    im, d = canvas()
    label(d, 92, 'إيه اللي في كل ملف مهني', MUTED, 42)
    center(d, 180, 'خمسة حقول', 88, PAPER)
    rows = [
        'المهام',
        'متوسط الأجر',
        'متطلبات التعليم',
        'التوزيع الجغرافي',
        'نمو التشغيل لحد ألفين وتلاتين',
    ]
    y = 330
    for r in rows:
        d.rounded_rectangle([W - 205, y + 14, W - 185, y + 34], radius=6, fill=COPPER)
        ar(d, (W - 240, y), r, 52, PAPER, 'Regular')
        y += 88
    center(d, 830, 'وبتتحدث سنويًا على مسح القوى العاملة بتاع جهاز الإحصاء', 44, MUTED, 'Regular')
    source(d, 'المنصة — الأسئلة الشائعة')
    return im


def c04():
    """45 shrinking, 66 growing faster than average. No chart: the card rules."""
    im, d = canvas()
    label(d, 92, 'أرقام التغطية الصحفية، نقلًا عن الوزارة', MUTED, 42)
    center(d, 250, '٤٥ مهنة بتتراجع', 88, PAPER)
    center(d, 360, 'و٦٦ مهنة بتكبر أسرع من المتوسط', 72, PAPER)
    center(d, 560, 'الأرقام من المنصة، والتغطية نقلتها', 52, COPPER, 'Regular')
    center(d, 680, 'من أصل أكتر من ٤٠٠ مهنة', 46, MUTED, 'Regular')
    source(d, 'اليوم السابع، ٢٦ ديسمبر ٢٠٢٦')
    return im


def c05():
    """The biggest increases are not the tech jobs."""
    im, d = canvas()
    label(d, 92, 'أكبر الزيادات المتوقعة', MUTED, 42)
    center(d, 190, 'مش المهن التقنية', 92, COPPER)
    center(d, 380, 'بيّاعين · سواقين · بنّائين', 78, PAPER)
    center(d, 500, 'وبنّائي حجر', 58, MUTED, 'Regular')
    wrap_center(d, 640, 'القائمة اللي المنصة بتتوقعها لحد ٢٠٣٠ مش قائمة مبرمجين.', 52, PAPER, 'Regular', 1400)
    source(d, 'اليوم السابع، ٢٦ ديسمبر ٢٠٢٦')
    return im


def c06():
    """The minister's sentence, quoted exactly."""
    im, d = canvas()
    label(d, 92, 'وزير العمل', MUTED, 42)
    center(d, 250, '«الذكاء الاصطناعي ليس تهديدًا حتميًا', 76, PAPER, 'Bold')
    center(d, 355, 'لفرص العمل»', 76, PAPER, 'Bold')
    ar(d, (W // 2, 620), 'حسن رداد، وزير العمل', 54, COPPER, 'SemiBold', 'ma')
    wrap_center(d, 730, 'وقال إن تحديث التصنيف المهني بيضيف المهن المستحدثة ويشيل اللي اندثرت.', 46, MUTED, 'Regular', 1400)
    source(d, 'اليوم السابع، ٢٦ ديسمبر ٢٠٢٦')
    return im


def c07():
    """The union's ask."""
    im, d = canvas()
    label(d, 92, 'الاتحاد العام لنقابات عمال مصر', MUTED, 42)
    center(d, 230, 'الطلب', 54, MUTED, 'Regular')
    wrap_center(d, 330, 'خريطة وطنية للوظائف المستقبلية', 96, PAPER, 'Bold', 1500, 1.35)
    center(d, 620, 'في نفس الأسبوع اللي نزلت فيه أرقام المنصة', 50, COPPER, 'Regular')
    source(d, 'المصري اليوم، ٢٧ ديسمبر ٢٠٢٦')
    return im


def c08():
    """Quality, not count."""
    im, d = canvas()
    label(d, 92, 'عبد المنعم الجمل، رئيس الاتحاد', MUTED, 42)
    center(d, 240, 'الجودة مش العدد', 116, PAPER)
    wrap_center(d, 430, 'تقييم النجاح مايقتصرش على عدد الوظائف، لكن على جودتها واستقرارها وضمان حقوق العاملين.', 52, PAPER, 'Regular', 1450)
    center(d, 660, 'الخريطة تربط مخرجات التعليم باحتياجات السوق', 50, COPPER, 'Regular')
    source(d, 'المصري اليوم، ٢٧ ديسمبر ٢٠٢٦')
    return im


def c09():
    """The warning, and who it lands on."""
    im, d = canvas()
    label(d, 92, 'التحذير', MUTED, 42)
    center(d, 240, 'اللي شغالين دلوقتي', 104, PAPER)
    wrap_center(d, 430, 'التطور التكنولوجي والذكاء الاصطناعي بيفرضوا تحدي على مستقبل العمالة القائمة.', 54, PAPER, 'Regular', 1450)
    center(d, 640, 'والطلب: برامج إعادة تأهيل', 58, COPPER, 'SemiBold')
    source(d, 'المصري اليوم، ٢٧ ديسمبر ٢٠٢٦')
    return im


def c10():
    """The ask became a conference recommendation."""
    im, d = canvas()
    label(d, 92, 'المؤتمر الدولي التاني لكلية التجارة — عين شمس', MUTED, 40)
    center(d, 240, 'بقى توصية', 116, PAPER)
    wrap_center(d, 430, 'توصية بإعداد خريطة وطنية دورية للوظائف المستقبلية', 56, COPPER, 'Regular', 1400)
    center(d, 620, 'يعني الطلب خرج من المؤتمر كتوصية مكتوبة', 46, MUTED, 'Regular')
    source(d, 'بوابة العمال، ٢٦ ديسمبر ٢٠٢٦')
    return im


def c11():
    """Who was in the room."""
    im, d = canvas()
    label(d, 92, 'المؤتمر: الشراكة مع قطاع الأعمال من أجل التوظيف', MUTED, 40)
    center(d, 210, 'حسين عيسى: البرنامج الوطني', 70, PAPER, 'Bold')
    center(d, 305, 'للتحول الاقتصادي ٢٠٢٧–٢٠٣٠', 70, PAPER, 'Bold')
    center(d, 450, 'نائب رئيس الوزراء للشؤون الاقتصادية', 54, COPPER, 'SemiBold')
    center(d, 550, 'رأس الجلسة الأولى عن البرنامج', 48, MUTED, 'Regular')
    source(d, 'الهيئة الوطنية للإعلام، ٢٦ ديسمبر ٢٠٢٦')
    return im


def c12():
    """Two official labour-force numbers, two years apart, each with its source."""
    im, d = canvas()
    label(d, 80, 'نفس المتغير، سنتين مختلفتين', MUTED, 42)
    center(d, 165, 'قوة العمل في مصر', 76, PAPER)
    # divider
    d.line([(W // 2, 300), (W // 2, 790)], fill=DIM, width=3)
    # right block: the platform (read first in RTL)
    xr = W - 140
    ar(d, (xr, 330), '٣١٫٦٧ مليون', 98, COPPER, 'Bold')
    ar(d, (xr, 440), 'قوة العمل · ٢٠٢٤', 46, PAPER, 'Regular')
    ar(d, (xr, 510), 'بطالة ٦٫٦٣٪', 42, MUTED, 'Regular')
    ar(d, (xr, 600), 'المنصة', 40, MUTED, 'SemiBold')
    # left block: CAPMAS
    xl = W // 2 - 60
    ar(d, (xl, 330), '٣٥٫٧٥٧ مليون', 98, COPPER, 'Bold')
    ar(d, (xl, 440), 'قوة العمل · ر٣ ٢٠٢٦', 46, PAPER, 'Regular')
    ar(d, (xl, 510), 'بطالة ٦٪', 42, MUTED, 'Regular')
    ar(d, (xl, 600), 'جهاز الإحصاء', 40, MUTED, 'SemiBold')
    center(d, 830, 'الاتنين رسمي، والفرق بينهم سنتين', 52, PAPER, 'Regular')
    source(d, 'المنصة (الرئيسية) · الإحصاء، ١٨ نوفمبر ٢٠٢٦')
    return im


def c13():
    """The cut: from here it is ours."""
    im, d = canvas()
    label(d, 150, 'من هنا', MUTED, 44)
    center(d, 280, 'الكلام ده تحليل بتاعنا', 96, PAPER)
    d.line([(W // 2 - 340, 430), (W // 2 + 340, 430)], fill=COPPER, width=6)
    center(d, 500, 'مش رقم من المنصة', 62, PAPER, 'Regular')
    wrap_center(d, 660, 'اللي جاي رأينا في اللي المنصة والتغطية قالوه، مش كلامهم.', 46, MUTED, 'Regular', 1300)
    analysis(d)
    return im


def c14():
    """Forecast is not a plan, and the plan needs three answers."""
    im, d = canvas()
    label(d, 110, 'التحليل', MUTED, 44)
    wrap_center(d, 200, 'توقّع لكل مهنة ≠ خطة للناس', 88, PAPER, 'Bold', 1500, 1.35)
    center(d, 430, 'مين هيتدرّب · على إيه · مين هيدفع', 66, COPPER, 'SemiBold')
    wrap_center(d, 570, 'مفيش رقم منشور للتدريب، ولا جدول زمني، ولا جهة مسؤولة عن إعادة التأهيل.', 50, PAPER, 'Regular', 1450)
    analysis(d)
    return im


def c15():
    """The close, and the question."""
    im, d = canvas()
    label(d, 110, 'الخلاصة', MUTED, 44)
    wrap_center(d, 200, 'الدولة عندها توقّع · النقابات عايزة خطة', 76, PAPER, 'Bold', 1500, 1.35)
    center(d, 420, 'والفرق بينهم مش تفصيلة', 56, MUTED, 'Regular')
    wrap_center(d, 580, 'مين المسؤول لما التوقّع يبقى قرار عن وظيفة حد؟', 66, COPPER, 'SemiBold', 1400)
    analysis(d)
    return im


ALL = {
    'c01': c01, 'c02': c02, 'c03': c03, 'c04': c04, 'c05': c05,
    'c06': c06, 'c07': c07, 'c08': c08, 'c09': c09, 'c10': c10,
    'c11': c11, 'c12': c12, 'c13': c13, 'c14': c14, 'c15': c15,
}


def phone_check(path, width=390):
    im = Image.open(path)
    h = round(im.height * width / im.width)
    return im.resize((width, h), Image.LANCZOS)


if __name__ == '__main__':
    import sys
    only = sys.argv[1:] or list(ALL)
    for key in only:
        p = OUT / f'{key}.png'
        ALL[key]().save(p)
        phone_check(p).save(OUT / f'{key}-390.png')
        print('wrote', p)
