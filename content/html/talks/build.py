#!/usr/bin/env python3
"""Inline assets/ into template.html to produce a self-contained index.html."""
import base64
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
# The mockup pairs the Meet-up green with a dark purple for the date and title.
# Each logo's accent is derived from its badge colour by the same OKLCH relation.
REFERENCE_LOGO, REFERENCE_ACCENT = "#73d216", "#5c3566"


def to_oklch(hex_colour):
    r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b_ = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(a, b_), math.degrees(math.atan2(b_, a)) % 360


def from_oklch(L, C, h):
    """OKLCH to hex, reducing chroma until the colour fits in sRGB."""
    while True:
        a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
        l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if all(-1e-6 <= c <= 1 + 1e-6 for c in rgb):
            break
        C -= 0.001
    rgb = (12.92 * c if c <= 0.0031308 else 1.055 * max(c, 0) ** (1 / 2.4) - 0.055 for c in rgb)
    return "#" + "".join(f"{round(min(max(c, 0), 1) * 255):02x}" for c in rgb)


def accent_for(logo_colour):
    (L0, C0, h0), (L1, C1, h1) = to_oklch(REFERENCE_LOGO), to_oklch(REFERENCE_ACCENT)
    L, C, h = to_oklch(logo_colour)
    return from_oklch(L * L1 / L0, C * C1 / C0, (h + h1 - h0) % 360)


LOGOS = ["meet-up", "data-ai", "developers", "humanities", "ops-cloud", "sci-eng", "web"]


def svg_inner(text):
    """Return (viewBox, inner markup) of an SVG file, minus Inkscape metadata and ids."""
    view_box = re.search(r'<svg\b[^>]*\bviewBox="([^"]*)"', text).group(1)
    inner = re.search(r"<svg\b[^>]*>(.*)</svg>", text, re.S).group(1)
    inner = re.sub(r"<sodipodi:namedview\b.*?(/>|</sodipodi:namedview>)", "", inner, flags=re.S)
    inner = re.sub(r"<defs\b[^>]*/>|<defs\b[^>]*>\s*</defs>", "", inner)
    inner = re.sub(r'\s(id|inkscape:[\w-]+|sodipodi:[\w-]+)="[^"]*"', "", inner)
    inner = re.sub(r"\s+", " ", inner).replace("> <", "><").strip()
    assert "url(#" not in inner and "xlink:href" not in inner and "<script" not in inner
    return view_box, inner


def logo(name):
    view_box, inner = svg_inner((ASSETS / "logos" / f"{name}.svg").read_text())
    # The badge (first path) has its label cut out as holes. Put a white copy of
    # its outline (the first subpath) behind it so the label reads white, as in mockup.svg.
    badge = re.search(r'<path\b[^>]*?\sd="([^"]*)"', inner)
    outline = re.match(r"[^zZ]*[zZ]", badge.group(1)).group(0)
    colour = re.search(r"fill:(#[0-9a-fA-F]{6})", badge.group(0)).group(1)
    inner = inner[: badge.start()] + f'<path fill="#ffffff" d="{outline}"/>' + inner[badge.start():]
    return {"viewBox": view_box, "markup": inner, "accent": accent_for(colour)}


def font_face(weight, file):
    data = base64.b64encode((ASSETS / "fonts" / file).read_bytes()).decode()
    return (f"@font-face{{font-family:'Lato';font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');}}")


assets = {
    "LOGOS": {name: logo(name) for name in LOGOS},
    "BACKGROUND": svg_inner((ASSETS / "background.svg").read_text())[1],
    "FONT_CSS": font_face(400, "Lato-Regular.woff2") + font_face(900, "Lato-Heavy.woff2"),
}
js = "\n".join(f"const {k} = {json.dumps(v)};" for k, v in assets.items())

template = (ROOT / "template.html").read_text()
assert template.count("/*ASSETS*/") == 1
(ROOT / "index.html").write_text(template.replace("/*ASSETS*/", js))
print(f"wrote index.html ({(ROOT / 'index.html').stat().st_size // 1024} KB)")
