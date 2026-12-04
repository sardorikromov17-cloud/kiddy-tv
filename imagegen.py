"""Instagram uchun tayyor rasmlar: tug'ilgan kun tabrigi (1080×1080) va haftalik reyting Reels muqovasi (1080×1920)."""
import io
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "Nunito.ttf")
NAVY, RED, ORANGE, GREEN, BLUE = "#1F2A6B", "#E0312B", "#F28C1E", "#3DAA3A", "#2F55B4"
CREAM, MUTED = "#FFF4E6", "#4A5580"


def font(size, weight=800):
    try:
        f = ImageFont.truetype(FONT, size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        return f
    except Exception:
        return ImageFont.load_default(size)


def centered(d, y, text, f, fill, w):
    tw = d.textlength(text, font=f)
    d.text(((w - tw) / 2, y), text, font=f, fill=fill)


def fit(d, text, size, weight, maxw):
    """Matn kengligiga sig'guncha shriftni kichraytiradi."""
    while size > 20:
        f = font(size, weight)
        if d.textlength(text, font=f) <= maxw:
            return f
        size -= 4
    return font(size, weight)


def png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def bday_image(photo: bytes | None, name: str, age: int, handle: str = "") -> bytes:
    W = H = 1080
    img = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(img)
    for c, x, y, r in ((RED, 100, 330, 55), (ORANGE, 985, 300, 40), (GREEN, 105, 730, 45), (BLUE, 975, 760, 62),
                       ("#FFD23F", 965, 545, 24), ("#8B5CF6", 120, 525, 22)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    centered(d, 70, "Tug'ilgan kuning bilan!", fit(d, "Tug'ilgan kuning bilan!", 84, 900, 900), RED, W)
    S, cx, cy = 520, W // 2, 520
    d.ellipse((cx - S // 2 - 22, cy - S // 2 - 22, cx + S // 2 + 22, cy + S // 2 + 22), fill=ORANGE)
    if photo:
        try:
            ph = ImageOps.fit(ImageOps.exif_transpose(Image.open(io.BytesIO(photo))).convert("RGB"), (S, S))
            mask = Image.new("L", (S, S), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, S, S), fill=255)
            img.paste(ph, (cx - S // 2, cy - S // 2), mask)
        except Exception:
            photo = None
    if not photo:
        d.ellipse((cx - S // 2, cy - S // 2, cx + S // 2, cy + S // 2), fill="#FFFFFF")
        centered(d, cy - 30, "Kiddy TV", font(64, 900), NAVY, W)
    line = f"{name}, {age} yosh"
    centered(d, 815, line, fit(d, line, 96, 900, 900), NAVY, W)
    foot = "Kiddy TV · Kiddy Toys" + (f" · @{handle}" if handle else "")
    centered(d, 950, foot, fit(d, foot, 40, 700, 760), MUTED, W)
    return png(img)


def week_image(top: list[tuple[str, int]], period: str, bot_user: str = "kiddytvbot") -> bytes:
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    centered(d, 150, f"KIDDY TV · {period}".upper(), fit(d, f"KIDDY TV · {period}".upper(), 40, 800, 900), ORANGE, W)
    centered(d, 240, "Haftaning eng faol", font(96, 900), "#FFFFFF", W)
    centered(d, 350, "bolalari", font(96, 900), "#FFFFFF", W)
    # shohsupa: 2 — 1 — 3
    slots = [(1, 140, 300, BLUE, "2"), (0, 400, 460, ORANGE, "1"), (2, 680, 220, GREEN, "3")]
    base = 1330
    for idx, x, h, col, num in slots:
        if idx >= len(top):
            continue
        nm, st = top[idx]
        w = 260
        d.rounded_rectangle((x, base - h, x + w, base + 40), radius=40, fill=col)
        fn = fit(d, num, 110, 900, w)
        d.text((x + (w - d.textlength(num, font=fn)) / 2, base - h + 24), num, font=fn, fill="#FFFFFF")
        f1 = fit(d, nm, 58, 900, w + 40)
        d.text((x + (w - d.textlength(nm, font=f1)) / 2, base - h - 150), nm, font=f1, fill="#FFFFFF")
        s = f"{st} yulduz"
        f2 = font(36, 700)
        d.text((x + (w - d.textlength(s, font=f2)) / 2, base - h - 75), s, font=f2, fill="#C9D3F5")
    d.rounded_rectangle((90, 1440, W - 90, 1620), radius=50, fill="#FFFFFF")
    centered(d, 1470, "Sen ham reytingga chiq!", font(52, 900), NAVY, W)
    centered(d, 1545, "Multfilm ko'r, savolga javob ber, rasm chiz", fit(d, "Multfilm ko'r, savolga javob ber, rasm chiz", 36, 700, 820), MUTED, W)
    centered(d, 1700, f"Telegram: @{bot_user}", font(56, 900), "#FFFFFF", W)
    centered(d, 1785, "Yulduzlar Kiddy Toys'da sovg'aga almashadi", fit(d, "Yulduzlar Kiddy Toys'da sovg'aga almashadi", 36, 700, 900), "#C9D3F5", W)
    return png(img)
