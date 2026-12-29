"""Generate self-contained GitHub profile SVGs from the text portrait."""

import os
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
INK = "#eef7ff"
MUTED = "#9db4ca"
CYAN = "#61e8fa"
PAPER = "#081321"
EDGE = "#233b50"
MONO = "'SFMono-Regular',Consolas,'Liberation Mono','DejaVu Sans Mono',monospace"
SANS = "Arial,'Liberation Sans',sans-serif"
STATIC = os.environ.get("STATIC") == "1"


def text(x, y, s, size=16, color=INK, weight=400, font=MONO, align="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{align}" font-family="{font}" '
        f'fill="{color}" font-size="{size}" font-weight="{weight}" {extra}>{escape(s)}</text>'
    )


def svg(w, h, title, desc, body, css=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title>
<desc id="desc">{escape(desc)}</desc>
<style>
{"" if STATIC else css}
</style>
<rect x=".6" y=".6" width="{w - 1.2}" height="{h - 1.2}" rx="16" fill="{PAPER}" stroke="{EDGE}" stroke-width="1.2"/>
{body}
</svg>
'''


def bar(w, title, right=True):
    dots = "".join(
        f'<circle cx="{25 + i * 18}" cy="23" r="5" fill="{c}"/>'
        for i, c in enumerate(("#537089", "#329cb7", CYAN))
    )
    branch = f'''<g transform="translate({w - 93} 15)" stroke="{MUTED}" stroke-width="1.5" fill="none">
<circle cx="2" cy="2" r="2"/><circle cx="2" cy="14" r="2"/><circle cx="12" cy="3" r="2"/>
<path d="M2 4v8M12 5q0 5-6 5H2"/></g>''' + text(w - 69, 28, "main", 14, MUTED)
    return (
        f'<path d="M1 46H{w - 1}" stroke="{EDGE}"/>'
        + dots
        + text(86, 28, title, 14, "#b3c9df")
        + (branch if right else "")
    )


def animate(content, delay):
    return f'<g class="row" style="animation-delay:{delay}ms">{content}</g>'


MOTION = """@keyframes rise {from {opacity:0; transform:translateY(5px)} to {opacity:1; transform:translateY(0)}}
@keyframes print {from {transform:scaleX(0)} to {transform:scaleX(1)}}
@keyframes scan {0% {opacity:0; transform:translateX(0)} 5% {opacity:1} 95% {opacity:1} 100% {opacity:0; transform:translateX(320px)}}
@media (prefers-reduced-motion:no-preference) {
.row {animation:rise .37s ease-out both}
.wipe {animation:print .095s linear both}
.cursor {animation:scan .095s linear both}
}"""


def portrait(x, y, scale):
    lines = (ROOT / "data/portrait.txt").read_text(encoding="ascii").splitlines()
    out = [
        f'<g transform="translate({x} {y}) scale({scale})">',
        """<defs>
<radialGradient id="aura"><stop stop-color="#11364b"/><stop offset="1" stop-color="#081321"/></radialGradient>
<pattern id="dots" width="13" height="13" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".74" fill="#32647b"/></pattern>
</defs>
<rect width="320" height="320" fill="url(#aura)"/>
<rect width="320" height="320" fill="url(#dots)" opacity=".55"/>
<path d="M1 19V1H19 M301 1H319V19 M319 301V319H301 M19 319H1V301" fill="none" stroke="#46839b" stroke-width="1.5"/>""",
        f'<g font-family="{MONO}" fill="#c3f8ff" font-size="4.87" font-weight="700" text-rendering="geometricPrecision" xml:space="preserve" style="white-space:pre;font-variant-ligatures:none">',
    ]
    for i, line in enumerate(lines):
        if not line:
            continue
        start = 80 + i * 17
        delay = f'style="animation-delay:{start}ms"'
        # Group equally bright characters per row. Explicit x positions survive
        # whitespace normalization and differences between monospace fonts.
        tones = (
            (".:;", 0.33),
            ("-~=+", 0.39),
            ("*rcxu", 0.50),
            ("vnoAH", 0.68),
            ("KXZO", 0.9),
            ("8#%M@", 1),
        )
        pieces = []
        for chars, intensity in tones:
            indices = [j for j, char in enumerate(line) if char in chars]
            if not indices:
                continue
            positions = " ".join(f"{j * 2.5:g}" for j in indices)
            glyphs = "".join(line[j] for j in indices)
            stroke = 'stroke="#c3f8ff" stroke-width=".22"' if intensity >= 0.9 else ""
            pieces.append(
                f'<text {stroke} x="{positions}" y="3.42" opacity="{intensity}">{glyphs}</text>'
            )
        out.append(
            f'<g transform="translate(0 {i * 4})"><clipPath id="line{i}"><rect class="wipe" {delay} y="-.45" width="320" height="5"/></clipPath>'
            f'<g clip-path="url(#line{i})">{"".join(pieces)}</g>'
            f'<rect class="cursor" {delay} width="3" height="4" fill="#f3fcff" opacity="0"/></g>'
        )
    return "\n".join(out + ["</g></g>"])


def information(x, y, scale):
    rows = [
        ("based in", "Berlin, Germany"),
        ("studying", "M.Sc. Data Science · UE Potsdam"),
        ("building", "Berlin Tech Pulse + DevTeam AI"),
        ("stack", "Python · SQL · AWS · Docker"),
    ]
    items = [
        f'<g transform="translate({x} {y}) scale({scale})">',
        text(0, 16, "$ whoami", 17, CYAN, 600),
        '<rect x="94" y="2" width="9" height="17" rx="1" fill="#61e8fa"/>',
        text(
            -1,
            73,
            "Sai Charith Katamoni",
            44,
            INK,
            700,
            SANS,
            extra='letter-spacing="-1.45"',
        ),
        animate(
            text(0, 107, "Data Engineering  /  Python Backend  /  AI", 18, CYAN, 500),
            120,
        ),
        f'<path d="M0 130H485" stroke="{EDGE}"/>',
    ]
    for i, (label, value) in enumerate(rows):
        base = 162 + 32 * i
        items.append(
            animate(
                text(0, base, label, 16, MUTED) + text(119, base, value, 17, INK),
                220 + i * 100,
            )
        )
    items.append(
        animate(
            '<circle cx="7" cy="298" r="7" fill="#142f33" stroke="#2e6267"/><circle cx="7" cy="298" r="3.4" fill="#73e8b3"/>'
            + text(24, 304, "Open to working student roles", 17, "#88efc3", 500, SANS),
            670,
        )
    )
    swatches = ["#184360", "#236880", "#2798ac", "#37c7d7", "#61e8fa", "#b7f4ff"]
    items.append(
        animate(
            "".join(
                f'<rect x="{365 + 20 * i}" y="290" width="17" height="16" rx="2" fill="{color}"/>'
                for i, color in enumerate(swatches)
            ),
            790,
        )
    )
    return "\n".join(items + ["</g>"])


def build():
    common = "Sai Charith Katamoni"
    desc = (
        "ASCII portrait. Data engineering, Python backend and AI. M.Sc. Data Science at UE Potsdam. "
        "Based in Berlin and open to working student roles."
    )
    desktop = (
        bar(936, "charith@github  ~/profile")
        + portrait(28, 72, 1)
        + information(400, 77, 1)
        + f'<path d="M373 85V381" stroke="{EDGE}"/>'
    )
    phone = (
        bar(528, "charith@github  ~/profile")
        + portrait(112, 67, 0.95)
        + information(28, 400, 0.98)
    )
    OUT.mkdir(exist_ok=True)
    for name, w, h, body in [
        ("profile", 936, 418, desktop),
        ("profile-mobile", 528, 728, phone),
    ]:
        (OUT / f"{name}.svg").write_text(
            svg(w, h, common, desc, body, MOTION), encoding="utf-8"
        )


if __name__ == "__main__":
    build()
