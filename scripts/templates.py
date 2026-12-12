#!/usr/bin/env python3
"""Three branded EDGE card templates: lineup, result, stat.

Same identity as every other generated card (scripts/brand.py): the vertical
gradient, the gold brand row, the amber bottom bar. Each function takes plain
data and returns a rendered image, so a template can be filled from a match
sheet, a final score, or a single stat line.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import brand  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

W, H = 1080, 1350


def _base():
    img = Image.new("RGB", (W, H), brand.BG_TOP)
    brand.gradient(img)
    d = ImageDraw.Draw(img)
    brand.bottom_bar(d, W, H)
    return img, d


def _brand_row(img, d):
    brand.brand_row(img, d)


def _center(d, text, y, size, fill):
    f = brand.font(size)
    tw = d.textlength(text, font=f, **brand.RTL)
    d.text(((W - tw) / 2, y), text, font=f, fill=fill, **brand.RTL)


def _pill(d, cx, y, text, size, fg, bg):
    f = brand.font(size)
    tw = d.textlength(text, font=f, **brand.RTL)
    pad = 26
    d.rounded_rectangle([cx - tw / 2 - pad, y, cx + tw / 2 + pad, y + size + 26], radius=(size + 26) // 2, fill=bg)
    d.text((cx - tw / 2, y + 10), text, font=f, fill=fg, **brand.RTL)


def result_card(comp, home, away, hs, as_, status, out):
    """Final score card. status is the honest label, e.g. 'انتهت' or 'آخر نتيجة معروفة'."""
    img, d = _base()
    _brand_row(img, d)
    _center(d, comp, 190, 40, brand.GOLD)
    f_team = brand.font(58)
    y_names = 380
    d.text((W - 90 - d.textlength(home, font=f_team, **brand.RTL), y_names), home, font=f_team, fill=brand.TEXT, **brand.RTL)
    d.text((90, y_names), away, font=f_team, fill=brand.TEXT, **brand.RTL)
    f_x = brand.font(44)
    d.text(((W - d.textlength("×", font=f_x)) / 2, y_names + 12), "×", font=f_x, fill=brand.SUB)
    f_score = brand.font(210)
    s = f"{as_} - {hs}"          # LTR drawing: the right-hand digit is the home score
    d.text(((W - d.textlength(s, font=f_score)) / 2, 520), s, font=f_score, fill=brand.TEXT)
    _pill(d, W / 2, 850, status, 38, brand.TEXT, (30, 41, 59))
    _center(d, "EDGE FOOTBALL · #EDGE", 1190, 30, brand.GOLD)
    img.save(out)


def stat_card(title, value, sub, context, out):
    """One number, big. value is the stat itself (drawn LTR so digits keep their order)."""
    img, d = _base()
    _brand_row(img, d)
    _center(d, title, 230, 46, brand.GOLD)
    f_val = brand.font(250)
    d.text(((W - d.textlength(value, font=f_val)) / 2, 430), value, font=f_val, fill=brand.TEXT)
    _center(d, sub, 790, 50, brand.TEXT)
    _center(d, context, 880, 34, brand.SUB)
    _center(d, "EDGE FOOTBALL · #EDGE", 1190, 30, brand.GOLD)
    img.save(out)


def lineup_card(comp, home, away, rows_home, rows_away, out):
    """Lineup card: a pitch with both teams, home attacking down from the top half."""
    img, d = _base()
    _brand_row(img, d)
    _center(d, comp, 140, 36, brand.GOLD)
    _center(d, f"{home} × {away}", 194, 46, brand.TEXT)

    px0, px1 = 56, W - 56
    py0, py1 = 280, 1150
    # pitch
    d.rounded_rectangle([px0, py0, px1, py1], radius=18, fill=(20, 83, 45), outline=(229, 231, 235), width=4)
    mid_y = (py0 + py1) / 2
    d.line([px0, mid_y, px1, mid_y], fill=(229, 231, 235), width=3)
    d.ellipse([W / 2 - 90, mid_y - 90, W / 2 + 90, mid_y + 90], outline=(229, 231, 235), width=3)

    f_name = brand.font(26)
    f_team = brand.font(34)

    def half(team, rows, top, y_from, y_to):
        # team label tucked into the corner of its own half, clear of the player rows
        d.text((px0 + 18, top), team, font=f_team, fill=brand.GOLD, **brand.RTL)
        n = len(rows)
        step = (y_to - y_from) / max(n, 1)
        for i, row in enumerate(rows):
            y = y_from + step * i + step * 0.5
            k = len(row)
            for j, name in enumerate(row):
                x = (px1 - px0) * (j + 1) / (k + 1) + px0
                d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(241, 245, 249), outline=(29, 78, 216), width=3)
                tw = d.textlength(name, font=f_name, **brand.RTL)
                d.text((x - tw / 2, y + 16), name, font=f_name, fill=(255, 255, 255), **brand.RTL)

    half(home, rows_home, py0 + 10, py0 + 52, mid_y - 20)
    half(away, list(reversed(rows_away)), mid_y + 20, mid_y + 60, py1 - 30)
    _center(d, "EDGE FOOTBALL · #EDGE", 1190, 30, brand.GOLD)
    img.save(out)


if __name__ == "__main__":
    result_card("الدوري الإنجليزي — الجولة 15", "أرسنال", "بورنموث", 2, 1, "انتهت", "/tmp/cards/out/result.png")
    stat_card("أرقام الجولة", "1222", "هدف في الموسم الأول للبريميرليج", "462 ماتش — 2.65 هدف في الماتش", "/tmp/cards/out/stat.png")
    lineup_card("الدوري الإنجليزي — الجولة 15", "أرسنال", "بورنموث",
                [["رأياً"], ["وايت", "ساليبا", "جبرييل"], ["تيمبر", "رايس", "أوديجارد"], ["ساكا", "هافرتز", "مارتينيلي"]],
                [["كيبا"], ["سميث", "زبارني", "سينسي"], ["كوين", "كريستي", "أدامز"], ["سيمايو", "إيفانيلسون", "كلويفرت"]],
                "/tmp/cards/out/lineup.png")
    print("rendered")
