"""Share images (Open Graph cards) for the match pages: 1200x630 JPEGs.

When a match page is shared on Viber, Facebook, WhatsApp or X, the preview shows
this card instead of the generic og-card.jpg: both crests, the TipOff prediction
(or the result next to it), the win probability bar and tipoff.gr. Drawn with
Pillow at build time into dashboard/og/..., one per language (team names differ).
Font: Noto Sans (src/web/fonts, SIL Open Font License), so the cards look the same
on the desktop and on the GitHub runner.
"""

from __future__ import annotations

from functools import cache, lru_cache
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from src import config as cfg

W, H = 1200, 630
FONTS = Path(__file__).with_name("fonts")
ICON = Path(__file__).with_name("assets") / "apple-touch-icon.png"
NAVY_TOP, NAVY_BOTTOM = (8, 16, 58), (18, 44, 140)
CYAN, GOLD, WHITE = (62, 190, 223), (244, 196, 64), (255, 255, 255)
SOFT, MUTED, TRACK = (196, 201, 222), (138, 145, 173), (40, 58, 120)
GOOD, BAD = (72, 199, 116), (235, 97, 97)

DAYS = {
    "el": ["Δευ", "Τρι", "Τετ", "Πεμ", "Παρ", "Σαβ", "Κυρ"],
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
}
MONTHS = {
    "el": ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαΐ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


@cache
def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"NotoSans-{'Bold' if bold else 'Regular'}.ttf"), size)


@lru_cache(maxsize=1)
def _background() -> Image.Image:
    """Navy gradient with faint court lines, like the site's banners and og-card.jpg."""
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        draw.line(
            [(0, y), (W, y)],
            fill=tuple(round(a + (b - a) * t) for a, b in zip(NAVY_TOP, NAVY_BOTTOM, strict=True)),
        )
    lines = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    court = (255, 255, 255, 18)
    ld.ellipse([W // 2 - 130, H // 2 - 130, W // 2 + 130, H // 2 + 130], outline=court, width=3)
    ld.line([(W // 2, 0), (W // 2, H)], fill=court, width=3)
    ld.arc([-420, -60, 420, H + 60], -90, 90, fill=court, width=3)
    ld.arc([W - 420, -60, W + 420, H + 60], 90, 270, fill=court, width=3)
    img.paste(lines, (0, 0), lines)
    return img


@cache
def _crest(team: str, size: int) -> Image.Image:
    """The team's crest on a white disc with a soft shadow (as on the site)."""
    from src.web.data import crest_file

    disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(disc).ellipse([0, 0, size - 1, size - 1], fill=WHITE)
    path = crest_file(team)
    if path.exists():
        crest = Image.open(path).convert("RGBA")
        inner = int(size * 0.74)
        crest.thumbnail((inner, inner), Image.Resampling.LANCZOS)
        disc.alpha_composite(crest, ((size - crest.width) // 2, (size - crest.height) // 2))
    else:  # no crest file: initials
        draw = ImageDraw.Draw(disc)
        draw.text(
            (size / 2, size / 2),
            team[:2].upper(),
            font=_font(size // 3),
            fill=NAVY_TOP,
            anchor="mm",
        )
    pad = 24
    out = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    shadow = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse([pad, pad + 8, pad + size, pad + size + 8], fill=(0, 0, 0, 120))
    out.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
    out.alpha_composite(disc, (pad, pad))
    return out


def _fit(draw: ImageDraw.ImageDraw, text: str, size: int, width: int, bold: bool = True):
    """The largest font (down to 60%) that fits ``text`` in ``width``; else cut with an ellipsis."""
    for s in range(size, int(size * 0.6) - 1, -2):
        font = _font(s, bold)
        if draw.textlength(text, font=font) <= width:
            return text, font
    font = _font(int(size * 0.6), bold)
    while text and draw.textlength(text + "…", font=font) > width:
        text = text[:-1]
    return text + "…", font


def _pill(draw, xy, text, font, fill, color, anchor="la"):
    """Rounded label: ``xy`` is the left (anchor "la") or right ("ra") edge, top."""
    pad_x, pad_y = 18, 10
    width = draw.textlength(text, font=font)
    x, y = xy
    x0 = x if anchor == "la" else x - width - 2 * pad_x
    box = [x0, y, x0 + width + 2 * pad_x, y + font.size + 2 * pad_y]
    draw.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=fill)
    draw.text((x0 + pad_x, y + pad_y + font.size * 0.5), text, font=font, fill=color, anchor="lm")
    return box


def _date(iso: str, time: str, lang: str) -> str:
    d = pd.Timestamp(iso)
    text = f"{DAYS[lang][d.day_of_week]} {d.day} {MONTHS[lang][d.month - 1]} {d.year}"
    return f"{text} · {time}" if time else text


def draw_card(m: dict, lang: str = "el") -> Image.Image:
    """One match card. ``m`` is an item of render.season_matches()."""
    el = lang == "el"
    img = _background().copy().convert("RGBA")
    draw = ImageDraw.Draw(img)
    pick, played = m.get("pick"), m["played"]

    # Header: brand on the left, what this is + when on the right.
    icon = Image.open(ICON).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
    mask = Image.new("L", (64, 64), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 63, 63], radius=16, fill=255)
    img.paste(icon, (56, 44), mask)
    draw.text((136, 76), cfg.SITE_NAME, font=_font(44), fill=WHITE, anchor="lm")
    label = ("ΑΠΟΤΕΛΕΣΜΑ" if el else "RESULT") if played else ("ΠΡΟΒΛΕΨΗ" if el else "PREDICTION")
    box = _pill(draw, (W - 56, 50), label, _font(24), CYAN, NAVY_TOP, anchor="ra")
    draw.text(
        (box[0] - 18, (box[1] + box[3]) / 2),
        _date(m["d"], m.get("t") or "", lang),
        font=_font(26, bold=False),
        fill=SOFT,
        anchor="rm",
    )

    # Crests and names.
    names = [cfg.team_name(m["home"], lang), cfg.team_name(m["away"], lang)]
    for cx, team, name in ((230, m["home"], names[0]), (W - 230, m["away"], names[1])):
        crest = _crest(team, 176)
        img.alpha_composite(crest, (cx - crest.width // 2, 128))
        text, font = _fit(draw, name, 38, 330)
        draw.text((cx, 372), text, font=font, fill=WHITE, anchor="mm")

    # Centre: the score (prediction before the game, result after it).
    hs, as_ = (m["hs"], m["as"]) if played else (pick["phs"], pick["pas"])
    draw.text((W / 2, 238), f"{hs} – {as_}", font=_font(112), fill=WHITE, anchor="mm")
    if played and pick:
        winner = m["home"] if m["hs"] > m["as"] else m["away"]
        right = pick["w"] == winner
        caption = f"{'Πρόβλεψη' if el else 'Prediction'} {pick['phs']}–{pick['pas']}"
        font = _font(30)
        verdict = ("σωστή" if el else "right") if right else ("λάθος" if el else "wrong")
        width = (
            draw.textlength(caption, font=font) + 14 + draw.textlength(verdict, font=_font(24)) + 36
        )
        x = W / 2 - width / 2
        draw.text((x, 330), caption, font=font, fill=CYAN, anchor="lm")
        _pill(
            draw,
            (x + draw.textlength(caption, font=font) + 14, 312),
            verdict,
            _font(24),
            GOOD if right else BAD,
            NAVY_TOP,
        )
    else:
        draw.text(
            (W / 2, 330),
            "Πρόβλεψη TipOff" if el else "TipOff prediction",
            font=_font(30),
            fill=CYAN,
            anchor="mm",
        )

    # Probability bar (the pre-game call), favourite in cyan.
    if pick:
        p = float(pick["p"])
        fav = max(1, min(99, int(max(p, 1 - p) * 100 + 0.5)))
        home_pct = fav if p >= 0.5 else 100 - fav
        x0, x1, y0 = 100, W - 100, 452
        draw.rounded_rectangle([x0, y0, x1, y0 + 22], radius=11, fill=TRACK)
        split = x0 + (x1 - x0) * home_pct / 100
        if p >= 0.5:
            draw.rounded_rectangle([x0, y0, split, y0 + 22], radius=11, fill=CYAN)
        else:
            draw.rounded_rectangle([split, y0, x1, y0 + 22], radius=11, fill=CYAN)
        small = _font(28)
        draw.text((x0, y0 + 52), f"{home_pct}%", font=small, fill=WHITE, anchor="lm")
        draw.text((x1, y0 + 52), f"{100 - home_pct}%", font=small, fill=WHITE, anchor="rm")
        draw.text(
            (W / 2, y0 + 52),
            "πιθανότητα νίκης" if el else "win probability",
            font=_font(24, bold=False),
            fill=MUTED,
            anchor="mm",
        )

    # Footer: league on the left, the address on the right.
    season = m.get("s") or ""
    draw.text(
        (56, H - 46),
        f"Greek Basketball League {season}".strip(),
        font=_font(24, bold=False),
        fill=MUTED,
        anchor="lm",
    )
    _pill(draw, (W - 56, H - 78), "tipoff.gr", _font(30), GOLD, NAVY_TOP, anchor="ra")
    return img.convert("RGB")


def write_match_cards(out_dir: Path, data: dict) -> int:
    """Write every match page's card next to the pages. Returns how many were written."""
    from src.web.render import match_card_file, season_matches

    count = 0
    for m in season_matches(data):
        m = {"s": data.get("season", ""), **m}
        for lang in ("el", "en"):
            path = out_dir / match_card_file(m, lang)
            path.parent.mkdir(parents=True, exist_ok=True)
            draw_card(m, lang).save(path, "JPEG", quality=86, optimize=True, progressive=True)
            count += 1
    return count
