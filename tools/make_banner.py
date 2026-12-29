#!/usr/bin/env python3
"""Build the two profile banners (assets/banner-dark.svg, assets/banner-light.svg).

Text is shaped with HarfBuzz and written as SVG paths in Space Grotesk, so the banner
looks the same everywhere without loading a web font.

Setup (once):  pip install fonttools uharfbuzz
Run:           python tools/make_banner.py
"""
import math
import os
import urllib.request

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")
ASSETS = os.path.join(HERE, "..", "assets")
FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf"

W, H = 1280, 300

# ---- copy --------------------------------------------------------------------------
KICKER = "ANDROID · KOTLIN · JETPACK COMPOSE"
NAME_1, NAME_2 = "The", "HHR"
TAGLINE = "Local-first Android apps — fast, private, and yours to keep."

THEMES = {
    "dark": dict(
        bg="#0d1117", glow="#0a84ff", glow_a1=0.18, glow_a2=0.06,
        pill_bg="#0f2742", pill_border="#1e4d80", pill_text="#b9dcff", pill_dot="#0a84ff",
        t1="#f5f5f2", t2="#79b8ff", sub="#a6a7a0",
        dot="#2f3642", dot_a=0.9,
        ring="#6fb6ff", ring_a=[0.30, 0.16, 0.10, 0.06],
        arc1="#0a84ff", arc2="#79b8ff", core="#0a84ff",
    ),
    "light": dict(
        bg="#ffffff", glow="#0a84ff", glow_a1=0.10, glow_a2=0.03,
        pill_bg="#e9f3ff", pill_border="#c3deff", pill_text="#0a5cc2", pill_dot="#0a84ff",
        t1="#0a0b0d", t2="#0a72e0", sub="#585c66",
        dot="#d8d9d4", dot_a=1.0,
        ring="#0a84ff", ring_a=[0.26, 0.15, 0.10, 0.06],
        arc1="#0a84ff", arc2="#0a84ff", core="#0a84ff",
    ),
}


def font_file():
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "SpaceGrotesk-VF.ttf")
    if not os.path.exists(path):
        print("downloading Space Grotesk ...")
        urllib.request.urlretrieve(FONT_URL, path)
    return path


class Face:
    """One weight of Space Grotesk: shaped text -> SVG path groups."""

    def __init__(self, weight):
        self.ttf_path = os.path.join(CACHE, f"SpaceGrotesk-{weight}.ttf")
        if not os.path.exists(self.ttf_path):
            vf = TTFont(font_file())
            inst = instantiateVariableFont(vf, {"wght": weight}, inplace=False)
            inst.save(self.ttf_path)
        self.tt = TTFont(self.ttf_path)
        self.upem = self.tt["head"].unitsPerEm
        self.glyph_set = self.tt.getGlyphSet()
        self.hb_font = hb.Font(hb.Face(hb.Blob.from_file_path(self.ttf_path)))
        self.hb_font.scale = (self.upem, self.upem)

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, {"kern": True, "liga": True, "calt": False})
        return [
            dict(name=self.tt.getGlyphName(i.codepoint), xa=p.x_advance, ya=p.y_advance,
                 xo=p.x_offset, yo=p.y_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)
        ]

    def advance(self, glyphs, size, tracking, upto=None):
        s = size / self.upem
        cur = 0.0
        last = min(len(glyphs), upto if upto is not None else len(glyphs)) - 1
        for i, g in enumerate(glyphs[: last + 1]):
            cur += g["xa"] + (tracking / s if i < last else 0)
        return cur * s

    def group(self, glyphs, x, y, size, tracking=0.0):
        """SVG group for shaped glyphs with the pen starting at (x, baseline y)."""
        s = size / self.upem
        cur, parts = 0.0, []
        for i, g in enumerate(glyphs):
            pen = SVGPathPen(self.glyph_set, ntos=lambda v: f"{v:.0f}")
            self.glyph_set[g["name"]].draw(pen)
            d = pen.getCommands()
            if d:
                parts.append(f'<path transform="translate({g["xo"] + cur:.0f} {g["yo"]:.0f})" d="{d}"/>')
            cur += g["xa"]
            if i < len(glyphs) - 1:
                cur += tracking / s
        inner = "".join(parts)
        return f'<g transform="translate({x:.2f} {y:.2f}) scale({s:.5f} {-s:.5f})">{inner}</g>'


def build(theme, faces):
    c = THEMES[theme]
    cx, cy = 1128, 150
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="TheHHR — local-first Android apps">',
        "<defs>",
        f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="430">'
        f'<stop offset="0" stop-color="{c["glow"]}" stop-opacity="{c["glow_a1"]}"/>'
        f'<stop offset="0.45" stop-color="{c["glow"]}" stop-opacity="{c["glow_a2"]}"/>'
        f'<stop offset="1" stop-color="{c["glow"]}" stop-opacity="0"/></radialGradient>',
        "</defs>",
        f'<rect width="{W}" height="{H}" fill="{c["bg"]}"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
    ]

    # dot grid fading away from the rings
    dots = []
    step = 26
    for gy in range(14, H + step, step):
        for gx in range(660, W + step, step):
            a = max(0.0, 1.0 - math.hypot(gx - cx, gy - cy) / 330.0)
            if a > 0.02:
                dots.append(f'<circle cx="{gx}" cy="{gy}" r="1.5" fill-opacity="{(a ** 1.7) * c["dot_a"]:.2f}"/>')
    parts.append(f'<g fill="{c["dot"]}">' + "".join(dots) + "</g>")

    # concentric rings + accent arcs
    for r, a in zip((44, 88, 132, 176), c["ring_a"]):
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{c["ring"]}" '
                     f'stroke-opacity="{a}" stroke-width="1.4"/>')

    def arc(r, a0, a1, color, width, opacity):
        p = lambda ang: (cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang)))
        x0, y0 = p(a0)
        x1, y1 = p(a1)
        return (f'<path d="M {x0:.2f} {y0:.2f} A {r} {r} 0 {1 if abs(a1 - a0) > 180 else 0} {1 if a1 > a0 else 0} '
                f'{x1:.2f} {y1:.2f}" fill="none" stroke="{color}" stroke-width="{width}" '
                f'stroke-opacity="{opacity}" stroke-linecap="round"/>')

    parts.append(arc(44, -150, -60, c["arc2"], 2.5, 0.55))
    parts.append(arc(88, 200, 300, c["arc1"], 4, 0.95))
    parts.append(arc(132, -40, 10, c["arc2"], 2.5, 0.45))
    parts.append(arc(176, 110, 150, c["arc1"], 4, 0.55))
    for r, ang, rad in ((44, 35, 3.2), (88, 30, 3.4), (132, 160, 3.0), (176, 215, 3.4)):
        x = cx + r * math.cos(math.radians(ang))
        y = cy + r * math.sin(math.radians(ang))
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{rad}" fill="{c["arc1"]}"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="{c["core"]}" fill-opacity="0.16"/>')
    parts.append(f'<circle cx="{cx}" cy="{cy}" r="6.5" fill="{c["core"]}"/>')

    # kicker pill
    left = 72
    f700, f600, f400 = faces[700], faces[600], faces[400]
    k_size, k_track, pill_h, pill_y = 15.0, 2.4, 38, 52
    k_glyphs = f600.shape(KICKER)
    pad_l, pad_r, gap = 18, 20, 11
    pill_w = pad_l + 9 + gap + f600.advance(k_glyphs, k_size, k_track) + pad_r
    parts.append(f'<rect x="{left}" y="{pill_y}" width="{pill_w:.1f}" height="{pill_h}" rx="{pill_h / 2}" '
                 f'fill="{c["pill_bg"]}" stroke="{c["pill_border"]}" stroke-width="1"/>')
    parts.append(f'<circle cx="{left + pad_l + 4.5}" cy="{pill_y + pill_h / 2}" r="4.5" fill="{c["pill_dot"]}"/>')
    kx = left + pad_l + 9 + gap
    parts.append(f'<g fill="{c["pill_text"]}">{f600.group(k_glyphs, kx, pill_y + pill_h / 2 + 5.1, k_size, k_track)}</g>')

    # name: "The" in ink, "HHR" in accent
    t_size, t_y, t_x, t_track, t_gap = 116, 199, 66, 0.6, 2.0
    g1 = f700.shape(NAME_1)
    w1 = f700.advance(g1, t_size, t_track)
    parts.append(f'<g fill="{c["t1"]}">{f700.group(g1, t_x, t_y, t_size, t_track)}</g>')
    parts.append(f'<g fill="{c["t2"]}">{f700.group(f700.shape(NAME_2), t_x + w1 + t_gap, t_y, t_size, t_track)}</g>')

    # tagline
    parts.append(f'<g fill="{c["sub"]}">{f400.group(f400.shape(TAGLINE), left + 1, 249, 27, 0.1)}</g>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    faces = {w: Face(w) for w in (700, 600, 400)}
    os.makedirs(ASSETS, exist_ok=True)
    for theme in THEMES:
        path = os.path.normpath(os.path.join(ASSETS, f"banner-{theme}.svg"))
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(build(theme, faces))
        print("wrote", path)


if __name__ == "__main__":
    main()
