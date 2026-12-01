#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Copyright (c) 2026 Aryalleh (https://github.com/Aryalleh)
# Required Notice: keep this header in all copies. Noncommercial use only; see LICENSE and NOTICE. [id: 5b9b284c-3659-4689-9f8c-2cfd5542ca9c]
"""
News Card Maker - Kahroba variable font (minimal changes + full justify with kashida)
- Title: instance "SB"
- Body:  instance "B"
- Manual line spacing (prevents overlap)
- Margin lines removed
- Full justification for body lines (except last) using Tatweel (ـ)

Required:
    pip install arabic-reshaper python-bidi pillow

Usage:
    python3 iran_sans_news.py --image input.jpg --title "عنوان خبر" --body "متن خبر" --out output.jpg
"""

import os, sys, argparse, re
from PIL import Image, ImageDraw, ImageFont

# RTL text support
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    HAS_RTL_LIBS = True
except ImportError:
    HAS_RTL_LIBS = False
    print("⚠ Install RTL support: pip install arabic-reshaper python-bidi")

# --- minimal helper to load variable font instance ---
def load_font_instance(size, font_path, instance_name=None, wght_value=None):
    """Load variable font, prefer named instance; fallback to numeric wght."""
    if not font_path or not os.path.exists(font_path):
        raise FileNotFoundError(f"Font not found: {font_path}")
    f = ImageFont.truetype(font_path, size)
    # try named instance first
    try:
        if instance_name and hasattr(f, "set_variation_by_name"):
            f.set_variation_by_name(instance_name)
            return f
    except Exception:
        pass
    # fallback to numeric axis
    try:
        if wght_value is not None and hasattr(f, "set_variation_by_axes"):
            f.set_variation_by_axes((float(wght_value),))
    except Exception:
        pass
    return f
# -----------------------------------------------------

def shape_persian_text(text):
    if not text or not HAS_RTL_LIBS:
        return text
    try:
        cfg = {'delete_harakat': False, 'support_zwj': True, 'support_zwnj': True}
        reshaped = arabic_reshaper.reshape(text, configuration=cfg)
        return get_display(reshaped)
    except Exception:
        return text

def get_text_size(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]

def find_optimal_title_font_size(draw, text, font_path, max_width, start_size=50, min_size=16):
    """Find largest size that fits in one line (uses Kahroba SB)."""
    for sz in range(start_size, min_size - 1, -1):
        f = load_font_instance(sz, font_path, instance_name="SB", wght_value=600)
        w, _ = get_text_size(draw, text, f)
        if w <= max_width:
            return f, sz
    return load_font_instance(min_size, font_path, instance_name="SB", wght_value=600), min_size

def wrap_text_persian(draw, text, font, max_width):
    if not text:
        return []
    words = text.split(' ')
    lines, cur = [], ""
    for w in words:
        test = w if not cur else cur + " " + w
        tw, _ = get_text_size(draw, test, font)  # دقیق‌تر از textbbox[2]
        if tw <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
                cur = w
            else:
                lines.append(w)
    if cur:
        lines.append(cur)
    return lines

# ---------- NEW: Justify line using Tatweel (ـ) ----------
_TATWEEL = "ـ"

# حروف/موقعیت‌هایی که بهتر است کشیده نخورد (پیش و پس)
# خیلی ساده و محافظه‌کارانه: فقط بین دو حرف الفبایی کشیده بگذاریم.
# حروفی که به «حرف بعد» وصل نمی‌شوند (right-joining only ⇒ NO left-join)
_NO_JOIN_TO_NEXT = set([
    "ا", "آ", "أ", "إ", "ٱ",
    "د", "ذ", "ر", "ز", "ژ",
    "و",
    "ء", "ئ", "ؤ",
])

_ZWNJ = "\u200c"  # Zero-Width Non-Joiner

def _is_letter(ch: str) -> bool:
    # محافظه‌کارانه: فقط حروف الفبا
    return ch.isalpha()

def _kashida_positions_candidates(s: str):
    """
    اندیس‌هایی را برمی‌گرداند که مجاز است «ـ» بعد از آن‌ها درج شود.
    شرط: هر دو سمت حرف باشند، حرفِ قبل در گروه غیرمتصل به بعد نباشد،
    و در مجاورت ZWNJ/فاصله/علامت نباشیم.
    """
    pos = []
    n = len(s)
    for i in range(n - 1):
        a, b = s[i], s[i+1]

        # کنار ZWNJ/فاصله/علائم کشیده نگذار
        if a == _ZWNJ or b == _ZWNJ:
            continue
        if not (_is_letter(a) and _is_letter(b)):
            continue

        # اگر حرفِ قبل به بعد وصل نمی‌شود، کشیده ممنوع
        if a in _NO_JOIN_TO_NEXT:
            continue

        # اگر حرف بعدی اصلاً حرف نباشد یا جداکننده باشد، ممنوع
        # (بالا چک شده؛ اینجا صرفاً یادآوری)
        # if not _is_letter(b): continue

        # همچنین اگر همین‌جا قبلاً کشیده داریم، از تکرار بی‌رویه جلوگیری کن
        if b == "ـ":
            continue

        pos.append(i + 1)  # درج قبل از s[i+1]
    return pos


def justify_persian_line(draw, line, font, target_width, max_iters=2000, tolerance=1.0):
    """
    Expand `line` by inserting Tatweel so that its width ~ target_width.
    Stops when width reaches target or runs out of candidates/iterations.
    """
    if not line:
        return line

    w, _ = get_text_size(draw, line, font)
    deficit = target_width - w
    if deficit <= tolerance:
        return line  # already fits or wider

    # اندازه تقریبی کشیده؛ ممکنه بسته به همجواری کمی تغییر کند
    k_w, _ = get_text_size(draw, _TATWEEL, font)
    if k_w <= 0:
        return line

    # جایگاه‌های مجاز برای کشیده
    spots = _kashida_positions_candidates(line)
    if not spots:
        return line  # جایی برای کشیده نیست

    # حدود تعداد کشیده‌های لازم (تقریبی)
    approx_needed = int(deficit / max(k_w * 0.9, 1)) + 1

    s_list = list(line)
    i = 0
    inserted = 0

    # توزیع دورگردشی کشیده‌ها بین نقاط مجاز
    while inserted < approx_needed and i < max_iters and spots:
        spot_idx = spots[i % len(spots)]
        s_list.insert(spot_idx, _TATWEEL)
        inserted += 1
        i += 1
        # بعد از درج، همهٔ اندیس‌های >= spot_idx باید +1 شوند
        spots = [p + 1 if p >= spot_idx else p for p in spots]

        # توقف زودهنگام اگر به عرض هدف رسیدیم
        cur = "".join(s_list)
        cur_w, _ = get_text_size(draw, cur, font)
        if target_width - cur_w <= tolerance:
            return cur

    return "".join(s_list)
# -------------------------------------------------------

def draw_margin_lines(draw, width, height, margin_lr):
    """No-op (removed per request)"""
    pass

def create_news_card_iran_layout(
    image_path,
    title,
    body="",
    output_path="output.png",
    title_font_path=None,
    body_font_path=None,
    logo_path=None,
    brand_color="#ff0033"
):
    # Load image
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")
    img = Image.open(image_path).convert('RGBA')
    W, H = img.size
    draw = ImageDraw.Draw(img)

    # Layout constants
    margin_lr = 65
    title_y_position = H - 210
    body_start_y = H - 160
    body_end_y = H - 50
    max_text_width = W - (margin_lr * 2)
    WHITE = (255, 255, 255, 255)

    # Default to Kahroba variable font path
    default_kahroba = "./font/Kahroba-VF-FD-wght.ttf"
    title_font_path = title_font_path or default_kahroba
    body_font_path  = body_font_path  or default_kahroba

    # Shape texts
    shaped_title = shape_persian_text(title)
    shaped_body  = shape_persian_text(body)

    # Title font: Kahroba instance "SB"
    title_font, title_size = find_optimal_title_font_size(
        draw, shaped_title, title_font_path, max_text_width, start_size=30, min_size=16
    )
    print(f"✓ Title font size: {title_size}")

    # Draw title (RTL right-aligned)
    t_w, t_h = get_text_size(draw, shaped_title, title_font)
    t_x = W - margin_lr - t_w
    draw.text((t_x, title_y_position), shaped_title, font=title_font, fill=WHITE)

    # Body font: Kahroba instance "B"
    if shaped_body:
        body_font = load_font_instance(16, body_font_path, instance_name="B", wght_value=700)
        raw_lines = wrap_text_persian(draw, shaped_body, body_font, max_text_width)

        # Manual line spacing to avoid overlap
        _, line_height = get_text_size(draw, "Sample", body_font)
        manual_line_spacing = 5  # tweak if needed
        total_line_height = line_height + manual_line_spacing

        y = body_start_y
        for idx, line in enumerate(raw_lines):
            if y + line_height > body_end_y:
                break

            # Justify all but the last line
            if idx < len(raw_lines) - 1:
                jline = justify_persian_line(draw, line, body_font, target_width=max_text_width, tolerance=1.0)
                # برای تمام‌justify، نقطه شروع را ثابت بگذار تا دو لبه دقیق شوند
                x = W - margin_lr - max_text_width
                draw.text((x, y), jline, font=body_font, fill=WHITE)
            else:
                # آخرین خط: فقط راست‌چین
                lw, _ = get_text_size(draw, line, body_font)
                x = W - margin_lr - lw
                draw.text((x, y), line, font=body_font, fill=WHITE)

            y += total_line_height

    # Optional logo (bottom-center)
    if logo_path and os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert('RGBA')
            size = 60
            logo = logo.resize((size, size), Image.LANCZOS)
            img.alpha_composite(logo, ((W - size) // 2, H - 40 - size))
            print(f"✓ Added logo: {logo_path}")
        except Exception as e:
            print(f"⚠ Logo failed: {e}")

    # Save
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    if output_path.lower().endswith(('.jpg', '.jpeg')):
        img.convert('RGB').save(output_path, quality=95, optimize=True)
    else:
        img.save(output_path)
    print(f"✓ Kahroba news card saved: {output_path}")
    return img

def main():
    parser = argparse.ArgumentParser(description="Create news cards with Kahroba variable font")
    parser.add_argument("--image", required=True, help="Input image path")
    parser.add_argument("--title", required=True, help="News title")
    parser.add_argument("--out", required=True, help="Output path")
    parser.add_argument("--body", default="", help="Body text")
    parser.add_argument("--font-title", help="Custom title font path (default: ./font/Kahroba-VF-FD-wght.ttf)")
    parser.add_argument("--font-body", help="Custom body font path (default: ./font/Kahroba-VF-FD-wght.ttf)")
    parser.add_argument("--logo", help="Logo image path")
    parser.add_argument("--brand-color", default="#ff0033", help="Brand color (hex)")
    args = parser.parse_args()

    try:
        create_news_card_iran_layout(
            image_path=args.image,
            title=args.title,
            body=args.body,
            output_path=args.out,
            title_font_path=args.font_title,
            body_font_path=args.font_body,
            logo_path=args.logo,
            brand_color=args.brand_color
        )
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
