"""Turn a headshot into a text grid. Only glyphs are stored in the repository."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
# Foreground outline in the coordinate system of my original square headshot.
# Use --full for a cropped, transparent replacement image.
OUTLINE = [
    (90, 996),
    (174, 953),
    (303, 905),
    (436, 810),
    (488, 767),
    (485, 746),
    (461, 702),
    (447, 660),
    (427, 657),
    (410, 633),
    (399, 601),
    (393, 564),
    (382, 534),
    (381, 509),
    (390, 497),
    (370, 476),
    (359, 444),
    (347, 399),
    (326, 374),
    (306, 330),
    (293, 298),
    (293, 266),
    (306, 225),
    (332, 195),
    (358, 176),
    (398, 157),
    (434, 117),
    (476, 93),
    (522, 74),
    (576, 63),
    (611, 58),
    (656, 43),
    (710, 54),
    (756, 56),
    (793, 68),
    (847, 101),
    (873, 136),
    (893, 176),
    (905, 200),
    (910, 244),
    (908, 267),
    (891, 313),
    (885, 354),
    (876, 378),
    (874, 431),
    (861, 463),
    (875, 475),
    (877, 504),
    (866, 536),
    (862, 586),
    (851, 619),
    (836, 628),
    (826, 627),
    (821, 681),
    (810, 737),
    (812, 746),
    (835, 768),
    (848, 786),
    (878, 800),
    (941, 814),
    (1079, 852),
    (1180, 889),
    (1226, 914),
    (1254, 1046),
    (1254, 1254),
    (0, 1254),
]
# Ramp goes from sparse to dense. A bright face stays bright on a dark terminal.
RAMP = " .:;-~=+*rcxuvnoAHKXZO8#%M@"


def make_grid(photo, full=False, cols=128, rows=80):
    with Image.open(photo) as source:
        original = ImageOps.exif_transpose(source).convert("RGBA")
    if full:
        bounds = original.getbbox()
        alpha = original.getchannel("A")
    else:
        if original.size != (1254, 1254):
            raise ValueError(
                "This outline is for my original image. For another photo use --full."
            )
        bounds = (116, 10, 1128, 1022)
        alpha = Image.new("L", original.size)
        ImageDraw.Draw(alpha).polygon(OUTLINE, fill=255)

    def sample(channel, scale=1):
        layer = channel.crop(bounds).resize(
            (cols // scale, rows // scale), Image.Resampling.LANCZOS
        )
        return (
            np.asarray(layer.resize((cols, rows), Image.Resampling.BICUBIC), float)
            / 255
        )

    gray = original.convert("L")
    luma, local, broad = (sample(gray, step) for step in (1, 4, 12))
    mask = sample(alpha)
    # Local contrast preserves eyes and hair when reduced to terminal characters.
    values = np.interp(
        luma,
        [0, 0.055, 0.12, 0.21, 0.36, 0.57, 0.76, 0.95, 1],
        [0.0, 0.055, 0.16, 0.32, 0.40, 0.66, 0.9, 1, 1],
    )
    values += (luma - local) * 0.90 + (luma - broad) * 0.27
    rim = np.maximum(0, mask - sample(alpha, 3))
    values = np.clip(values, 0.04, 1) * mask + rim * 0.65
    grid = np.rint(np.clip(values, 0, 1) * (len(RAMP) - 1)).astype(int)
    return ["".join(RAMP[x] for x in line).rstrip() for line in grid]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photo", type=Path)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Use all of another square image with a transparent background.",
    )
    args = parser.parse_args()
    lines = make_grid(args.photo, args.full)
    (ROOT / "data" / "portrait.txt").write_text(
        "\n".join(lines) + "\n", encoding="ascii"
    )
