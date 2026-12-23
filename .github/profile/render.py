"""Renders every image in assets/ for the profile README, in light and dark.

The header is a calendar of block islands built from the last year of contributions, read
from the GitHub GraphQL API each run (set GH_TOKEN). The project images only change when the code
does. voxel.py draws blocks, scenes.py decides where they go, this file adds the text.

Text is outlined from IBM Plex (fetch it into fonts/ first, see the workflow) so the
SVGs look the same in every browser. Arrow icon: Lucide (ISC).

Full-width images are 1200 units wide and half-width ones 600. Two halves placed side by
side at width="50%" line up under a full one.
"""
import base64
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

import scenes
import voxel

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "assets")
BODY, LEAD, TITLE = 30, 41, 48  # text sizes and line height, in units

FONTS = {k: TTFont(os.path.join(HERE, "fonts", f)) for k, f in {
    "sans": "IBMPlexSans-Regular.ttf", "bold": "IBMPlexSans-SemiBold.ttf"}.items()}

THEMES = {
    "dark": dict(fg="#e6edf3", muted="#9198a1", beam="#7ff5ee", star="#c9d4e3", disc="#e8edf5", crater="#c3ccda"),
    "light": dict(fg="#1f2328", muted="#59636e", beam="#3cc9c2", star=None, disc="#ffd34d", crater="#ffe48a"),
}


# ---------------------------------------------------------------- drawing helpers

def measure(s, font, size):
    f = FONTS[font]
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    return sum(hmtx[cmap.get(ord(c), cmap[ord("?")])][0] for c in s) * size / f["head"].unitsPerEm


def text(s, x, y, font, size, fill, anchor="start"):
    """Outlined text as one <path>; y is the baseline."""
    f = FONTS[font]
    cmap, gs, hmtx = f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    k = size / f["head"].unitsPerEm
    if anchor == "end":
        x -= measure(s, font, size)
    elif anchor == "middle":
        x -= measure(s, font, size) / 2
    pen, cx = SVGPathPen(gs), 0
    for c in s:
        g = cmap.get(ord(c), cmap[ord("?")])
        gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x + cx * k, y)))
        cx += hmtx[g][0]
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def wrap(s, font, size, width):
    lines, cur = [], ""
    for w in s.split():
        t = f"{cur} {w}".strip()
        if cur and measure(t, font, size) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


_ICONS = {}

def icon(name, x, y, size, color=None):
    """Square icon at (x, y). Lucide icons are stroked in `color`, Simple Icons filled
    with it; icons that carry their own colours (color=None) keep them."""
    if name not in _ICONS:
        src = open(os.path.join(HERE, "icons", f"{name}.svg")).read()
        src = re.sub(r"<!--.*?-->|<title>.*?</title>", "", src, flags=re.S)
        box = float(re.search(r'viewBox="0 0 ([\d.]+)', src).group(1))
        inner = re.search(r"<svg[^>]*>(.*)</svg>", src, re.S).group(1).strip()
        _ICONS[name] = (inner, box, "lucide" in src)
    inner, box, stroked = _ICONS[name]
    if color is None:
        paint = ""
    elif stroked:
        paint = f'fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
    else:
        paint = f'fill="{color}"'
    return f'<g transform="translate({x} {y}) scale({size / box})" {paint}>{inner}</g>'


def art(pixels, x, y, scale):
    """Place rendered blocks at (x, y), each art pixel `scale` units wide. Stored doubled
    so the browser scales it down smoothly instead of blurring it up."""
    img = Image.fromarray(pixels)
    img = img.quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    img = img.resize((img.width * 2, img.height * 2), Image.Resampling.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return (f'<image x="{x:.1f}" y="{y:.1f}" width="{pixels.shape[1] * scale:.1f}" height="{pixels.shape[0] * scale:.1f}" '
            f'href="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')


# falling water and firelight loop through voxel.FRAMES; frame 0 is always underneath, so
# with reduced motion the picture just stands still
LOOP = .8  # seconds
STYLE = ("<style>.f{visibility:hidden;animation:f " + f"{LOOP}s" + " step-end infinite}"
         "@keyframes f{0%{visibility:visible}" + f"{100 / voxel.FRAMES:g}%" + "{visibility:hidden}}"
         + "".join(f".f{i}{{animation-delay:{LOOP * (i / voxel.FRAMES - 1):g}s}}" for i in range(1, voxel.FRAMES))
         + ".beam{animation:b 3s ease-in-out infinite alternate}@keyframes b{to{opacity:.55}}"
         "@media(prefers-reduced-motion:reduce){.f,.beam{animation:none}}</style>")


def scene(world, th, scale):
    """Draw a world with its animation; later frames only store the pixels that change.
    Returns (svg, project, width, height)."""
    still, project = voxel.render(world, th)
    p = [art(still, 0, 0, scale)]
    if any(m in ("fall", "torch", "lava") for m in world.values()):
        for i in range(1, voxel.FRAMES):
            moved = voxel.render(world, th, frame=i)[0]
            changed = np.abs(moved.astype(int) - still).max(2) > 5
            if changed.any():
                rows, cols = np.flatnonzero(changed.any(1)), np.flatnonzero(changed.any(0))
                box = slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)
                part = np.where(changed[..., None], moved, 0).astype(np.uint8)[box]
                p.append(f'<g class="f f{i}">{art(part, cols[0] * scale, rows[0] * scale, scale)}</g>')
    return "".join(p), project, still.shape[1] * scale, still.shape[0] * scale


def at(svg, x, y):
    return f'<g transform="translate({x:.1f} {y:.1f})">{svg}</g>'


def paragraph(s, x, y, width, fill):
    lines = wrap(s, "sans", BODY, width)
    return "".join(text(l, x, y + i * LEAD, "sans", BODY, fill) for i, l in enumerate(lines)), y + len(lines) * LEAD


def save(name, w, h, body, label):
    os.makedirs(OUT, exist_ok=True)
    label = label.replace("&", "&amp;").replace('"', "&quot;")
    with open(os.path.join(OUT, name), "w") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
                f'role="img" aria-label="{label}"><title>{label}</title>{STYLE}{body}</svg>')


# ---------------------------------------------------------------- header

def squares(cells, size, x, y, fill, opacity=1):
    d = "".join(f"M{x + cx * size:.1f} {y + cy * size:.1f}h{size:.1f}v{size:.1f}h-{size:.1f}z" for cx, cy in cells)
    return f'<path fill="{fill}" fill-opacity="{opacity}" d="{d}"/>'


def header(cal, th):
    t = THEMES[th]
    days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    best, most = max(days, key=lambda d: d[1])
    months = {}
    for d, n in days:
        months.setdefault((d.year, d.month), []).append((d, n))
    months = list(months.values())[-12:]

    W, top, pitch, cols = 1200, 316, 246, 4
    H = top + 3 * pitch + 6
    k = 1.26
    p = []
    if t["star"]:
        r = np.random.default_rng(3)
        p.append(squares([(x, y) for x, y in zip(r.integers(110, 400, 40), r.integers(0, 90, 40)) if x < 145 or y < 8], 3, 0, 0, t["star"], .55))
    p.append(squares([(x, y) for x in range(8) for y in range(8)], 10, W - 80, 0, t["disc"]))
    p.append(squares([(1, 1), (2, 1), (1, 2), (5, 2), (5, 5), (6, 5), (5, 6), (2, 5)] if th == "dark" else
                     [(x, y) for x in range(1, 7) for y in range(1, 7)], 10, W - 80, 0, t["crater"]))
    name = {}
    scenes.write(name, "Ryn", 0, 0, 0, "lamp" if th == "dark" else "gold_block")
    p.append(scene(name, th, 1)[0])

    x, y = 460, 70
    p.append(text(f"{cal['totalContributions']:,} contributions", x, y, "bold", TITLE, t["fg"]))
    words, y = paragraph(f"Each block represents the contribution amount on the specific day, highest this year is: {most} on {best:%B} {best.day}.",
                         x, y + 52, W - x - 20, t["muted"])
    p.append(words)
    low = 0
    for upto, block, tall in scenes.LEVELS:
        label = "none" if upto == 0 else f"{low}+" if upto > 1000 else f"{low} to {upto}"
        low = upto + 1
        tile, _, aw, _ = scene({(0, 0, 0): f"{block}#+{tall}"}, th, k)
        p += [at(tile, x - 5, y + 6 - tall * k), text(label, x + aw + 2, y + 30, "sans", BODY, t["fg"])]
        x += aw + measure(label, "sans", BODY) + 32

    beam = ""
    for i, days in enumerate(months):
        world, summit = scenes.month(days, best)
        x, y = (W - 4 * 300) / 2 + i % cols * 300, top + i // cols * pitch
        # line islands up by their left corner, wherever their waterfalls reach
        svg, project, _, _ = scene(world, th, k)
        ox, oy = project(0, 0, 1)
        ax, ay = x + 4 - ox * k, y + 82 - oy * k
        p.append(at(svg, ax, ay))
        p.append(text(f"{days[0][0]:%b}", x + 4, y + 26, "sans", BODY, t["fg"]))
        if summit:
            bx, by = project(summit[0], summit[1], summit[2])
            bx, by = ax + (bx + voxel.T) * k, ay + by * k
            for j in range(6):  # fades out upwards, a block at a time
                for w, o in ((20, .34), (8, .7)):
                    beam += (f'<rect x="{bx - w / 2:.1f}" y="{by - (j + 1) * 20:.1f}" width="{w}" height="20" '
                             f'fill="{t["beam"]}" fill-opacity="{o * (1 - j / 6):.2f}"/>')
    p.append(f'<g class="beam">{beam}</g>')
    save(f"header-{th}.svg", W, H, "".join(p),
         f"Ryn, spelled in blocks above a calendar of the last 12 months with a block for every day. "
         f"{cal['totalContributions']:,} contributions; the busiest day was {best:%B} {best.day}, with {most}.")


# ---------------------------------------------------------------- projects

PROJECTS = {  # slug: title, description, game version
    "chud": ("CHUD", "Hypixel Skyblock mining QoL mod, with a plethora of features.", "Fabric 26.2"),
    "fungus": ("Fungus", "A scuffed base/blueprint for creating fabric mods.",
               "Fabric 26.1.2"),
    "replenish": ("ReplenishSingle", "Replenish enchant, but for Singleplayer. Made to test farm designs.",
                  "Fabric"),
}


def chud_logo(size=13):
    """CHUD's logo as rows of blocks: '.' empty, 'g' gold, 'b' blue."""
    src = Image.open(os.path.join(HERE, "icons", "chud.png")).convert("RGBA")
    src = src.crop(src.getchannel("A").getbbox())
    a = np.asarray(src.resize((size, round(size * src.height / src.width)), Image.Resampling.BOX)).astype(int)
    return ["".join("." if px[3] < 128 else "g" if px[0] > px[2] else "b" for px in row) for row in a]


def project(slug, th):
    t = THEMES[th]
    title, desc, version = PROJECTS[slug]
    world = scenes.chud(chud_logo()) if slug == "chud" else getattr(scenes, slug)()
    k = 1.128
    svg, _, aw, ah = scene(world, th, k)
    if slug == "chud":
        W, H = 1200, round(ah)
        p, x, y, width = [at(svg, W - aw, 0)], 0, H / 2 - 70, W - aw - 40
    else:
        W, floor = 600, 420
        H = floor + 56 + 52 + 8 + LEAD * max(len(wrap(PROJECTS[s][1], "sans", BODY, 560)) for s in ("fungus", "replenish")) + 12
        p, x, y, width = [at(svg, (W - aw) / 2, floor - ah)], 0, floor + 56, W - 40
    p += [text(title, x, y, "bold", TITLE, t["fg"]),
          icon("arrow-up-right", x + measure(title, "bold", TITLE) + 10, y - 35, 36, t["muted"])]
    body, y = paragraph(desc, x, y + 52, width, t["muted"])
    p += [body, text(version, x, y + 8, "sans", BODY, t["fg"])]
    save(f"{slug}-{th}.svg", W, H, "".join(p), f"{title}: {desc} {version}.")


# ---------------------------------------------------------------- stats

def gql(query, token):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": f"bearer {token}", "User-Agent": "profile-render"})
    with urllib.request.urlopen(req) as r:
        out = json.load(r)
    if "errors" in out:
        sys.exit(f"GraphQL error: {out['errors']}")
    return out["data"]


def fetch():
    token = os.environ.get("GH_TOKEN") or sys.exit("GH_TOKEN is not set")
    return gql("""{ viewer {
      contributionsCollection { contributionCalendar { totalContributions
        weeks { contributionDays { date contributionCount } } } }
    } }""", token)["viewer"]["contributionsCollection"]["contributionCalendar"]


def main():
    cal = None if "--static" in sys.argv else fetch()
    with ProcessPoolExecutor() as pool:
        jobs = [pool.submit(header, cal, th) for th in THEMES] if cal else []
        jobs += [pool.submit(project, slug, th) for slug in PROJECTS for th in THEMES]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
