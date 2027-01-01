#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split c12 (38.56 s) into four cards and c14 (18.84 s) into two.

Main's note, 31 Dec 18:54: 38.5 s of one still frame is a fifth of the film
standing still. Text is redistributed across lines 14-17 (and 19-20), no word
dropped. Same drawing system and same helpers as build5.py.
"""
from build5 import (canvas, label, center, ar, source, analysis, wrap_center,
                    PAPER, MUTED, COPPER, W, H, phone_check, OUT)


def c12a():
    """Line 14: the platform's own headline figure."""
    im, d = canvas()
    label(d, 80, 'على صفحة المنصة الرئيسية', MUTED, 44)
    center(d, 210, '٣١٫٦٧ مليون', 168, COPPER)
    center(d, 400, 'قوة العمل', 84, PAPER)
    center(d, 510, 'عام ٢٠٢٤', 60, MUTED)
    source(d, 'منصة آفاق المهن والتوظيف (الرئيسية)')
    return im


def c12b():
    """Line 15: the second figure on that same page, and the year beside it."""
    im, d = canvas()
    label(d, 80, 'وجنبها على نفس الصفحة', MUTED, 44)
    center(d, 210, '٦٫٦٣٪', 168, COPPER)
    center(d, 400, 'بطالة', 84, PAPER)
    center(d, 510, 'والسنة مكتوبة جنبها: عام ٢٠٢٤', 54, MUTED)
    source(d, 'منصة آفاق المهن والتوظيف (الرئيسية)')
    return im


def c12c():
    """Line 16: CAPMAS, a different quarter, a different number."""
    im, d = canvas()
    label(d, 80, 'الجهاز المركزي للتعبئة والإحصاء', MUTED, 44)
    center(d, 200, '٣٥٫٧٥٧ مليون', 150, COPPER)
    center(d, 370, 'قوة العمل · الربع التالت ٢٠٢٦', 62, PAPER)
    center(d, 480, 'بطالة ٦٪', 56, MUTED)
    source(d, 'الإحصاء، ١٨ نوفمبر ٢٠٢٦')
    return im


def c12d():
    """Line 17: the cut, in one line."""
    im, d = canvas()
    label(d, 120, 'يعني إيه', MUTED, 44)
    wrap_center(d, 240, 'رقمين مختلفين لنفس المتغير', 92, PAPER, 'Bold', 1500, 1.35)
    center(d, 430, 'بفارق سنتين', 84, COPPER)
    center(d, 570, 'والاتنين رسمي', 58, PAPER, 'Regular')
    analysis(d)
    return im


def c14a():
    """Line 19: forecast is not a plan."""
    im, d = canvas()
    label(d, 110, 'التحليل', MUTED, 44)
    wrap_center(d, 210, 'توقّع لكل مهنة ≠ خطة للناس', 90, PAPER, 'Bold', 1500, 1.35)
    center(d, 450, 'مين هيتدرّب · على إيه · مين هيدفع', 70, COPPER, 'SemiBold')
    analysis(d)
    return im


def c14b():
    """Line 20: three things nobody published."""
    im, d = canvas()
    label(d, 110, 'التحليل', MUTED, 44)
    wrap_center(d, 220, 'مفيش رقم منشور للتدريب، ولا جدول زمني، ولا جهة مسؤولة عن إعادة التأهيل.',
                64, PAPER, 'Regular', 1500, 1.45)
    analysis(d)
    return im


NEW = {'c12a': c12a, 'c12b': c12b, 'c12c': c12c, 'c12d': c12d,
       'c14a': c14a, 'c14b': c14b}

if __name__ == '__main__':
    for k, fn in NEW.items():
        p = OUT / f'{k}.png'
        fn().save(p)
        phone_check(p).save(OUT / f'{k}-390.png')
        print('wrote', p)
