"""A small isometric voxel renderer: blocks in, pixel art out.

x runs up and to the right on screen, y down and to the right, z up. A block is 32 px
wide and 16 px tall, so each 16x16 texture lands one texel per pixel. All textures are
generated here. Every texel is lit on its own: sky light with corner occlusion, a sun or
moon that casts shadows, and warm falloff around anything in GLOW.
"""
import numpy as np

T = 16
rng = np.random.default_rng(7)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def noise(colors, weights=None, blur=0, seed=0):
    """16x16 texture picked from a few shades; blur clumps the shades together."""
    r = np.random.default_rng(seed)
    n = r.random((T, T))
    for _ in range(blur):
        n = (n * 2 + np.roll(n, 1, 0) + np.roll(n, 1, 1) + np.roll(n, -1, 0) + np.roll(n, -1, 1)) / 6
    rank = n.ravel().argsort().argsort().reshape(T, T) / (T * T)
    edges = np.cumsum(weights or [1 / len(colors)] * len(colors))
    return np.array([rgb(c) for c in colors])[np.minimum(np.searchsorted(edges, rank), len(colors) - 1)]


def solid(tex):
    return np.dstack([tex, np.full((T, T), 255.)])


STONE = noise(["#6d7078", "#7b7e87", "#888b94", "#94979f"], blur=1, seed=1)
DEEP = noise(["#33343d", "#3d3e49", "#484955", "#53545f"], blur=1, seed=2)
DIRT = noise(["#5f4130", "#74503a", "#866044", "#997152"], seed=3)
GRASS = noise(["#4a8a34", "#58a03c", "#67b346", "#7ac455"], blur=1, seed=4)
SAND = noise(["#cdb986", "#d9c794", "#e4d4a3", "#ecdfb3"], seed=5)
SNOW = noise(["#dde8f2", "#e9f1f8", "#f4f9fc", "#ffffff"], blur=1, seed=6)
WATER = noise(["#2a62b8", "#3070c8", "#3a7fd6", "#5b9de6"], [.35, .35, .22, .08], blur=2, seed=8)
MYCEL = noise(["#6b5a75", "#7b6885", "#8c7896", "#a08cab"], blur=1, seed=9)
FARM = noise(["#4a2f1f", "#583a27", "#664531", "#714e38"], seed=10)
LEAF = noise(["#2c6128", "#377530", "#448a3a", "#569c47"], seed=11)
CAP = noise(["#a5282b", "#b93033", "#c93a3c", "#d64a48"], blur=1, seed=12)
STEM = noise(["#c9c0ad", "#d6cebc", "#e1dac9", "#eae5d6"], seed=13)
LAVA = noise(["#d4500f", "#ec6f14", "#f79324", "#ffc94a"], blur=2, seed=14)
LAMP = noise(["#f0ac3a", "#f8bd4c", "#fdcd62", "#ffe08a"], [.2, .35, .35, .1], blur=1, seed=15)
LAMP[[0, -1]] *= .84
LAMP[:, [0, -1]] *= .84
_streaks = np.random.default_rng(21).random((T, T))
for _ in range(3):  # smear downwards, wrapping, so the texture scrolls without a seam
    _streaks = (_streaks + np.roll(_streaks, 1, 0) + np.roll(_streaks, 2, 0)) / 3
FALL = np.array([rgb(c) for c in ["#3a7fd6", "#5b9de6", "#8fc0f2", "#d3e8fb"]])[
    np.searchsorted(np.quantile(_streaks, [.35, .7, .9]), _streaks)]
PLANK = noise(["#8d6b3f", "#9c784a", "#a98455", "#b48f5f"], seed=16)
BARK = noise(["#4a3522", "#59412b", "#684e35", "#785b3f"], seed=17)
BEACON = noise(["#57d6d2", "#7fe9e4", "#b5f7f2", "#ffffff"], blur=1, seed=19)

GOLD = noise(["#c08a2c", "#cf9a36", "#dba945", "#e6ba5c"], [.2, .35, .35, .1], blur=1, seed=23)
BLUE = noise(["#1c4488", "#234f9c", "#2b5bb0", "#3a6cc4"], [.2, .35, .35, .1], blur=1, seed=24)
HAY = noise(["#b98d22", "#cda02c", "#dcb23c", "#e8c456"], seed=25)
HAY_END = HAY * .92
for tex in (GOLD, BLUE):
    tex[[0, -1]] *= .84
    tex[:, [0, -1]] *= .84
HAY[[4, 5, 11, 12]] = rgb("#9c3b22")

FARM[:, ::4] *= .72
PLANK[3::4] *= .72
BARK[:, ::3] *= .8


def grassy(top):
    side, r = DIRT.copy(), np.random.default_rng(20)
    for c, d in enumerate(r.integers(3, 6, T)):
        side[:d, c] = top[:d, c]
    return side


def ore(base, shades, seed):
    """Gem clusters with a dark rim set into stone."""
    tex, r = base.copy(), np.random.default_rng(seed)
    for cx, cy in [(3, 3), (10, 4), (5, 10), (12, 11)]:
        cx, cy = cx + r.integers(-1, 2), cy + r.integers(-1, 2)
        spots = [(0, 0), (1, 0), (0, 1), (1, 1), (-1, 1), (2, 0), (1, 2), (0, 2)][:r.integers(6, 9)]
        for dx, dy in spots:
            for ex, ey in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
                tex[(cy + dy + ey) % T, (cx + dx + ex) % T] = base[(cy + dy) % T, (cx + dx) % T] * .62
        for i, (dx, dy) in enumerate(spots):
            tex[(cy + dy) % T, (cx + dx) % T] = rgb(shades[i % len(shades)])
    return tex


ORES = {"diamond": ["#d6fffb", "#5fe8dd", "#2cb8b4"], "gold": ["#fff3a0", "#f8cf3c", "#d69a1c"],
        "redstone": ["#ff8a78", "#f0342a", "#b3130f"], "emerald": ["#b8ffca", "#36dc69", "#14a045"],
        "lapis": ["#7fa0ff", "#3a62e0", "#2243a8"], "coal": ["#3a3b40", "#26272b", "#17181b"]}

# material: (top, side) textures
BLOCKS = {"stone": (STONE, STONE), "deep": (DEEP, DEEP), "dirt": (DIRT, DIRT), "grass": (GRASS, grassy(GRASS)),
          "sand": (SAND, SAND), "snow": (SNOW, grassy(SNOW)), "water": (WATER, WATER), "mycelium": (MYCEL, grassy(MYCEL)),
          "farm": (FARM, DIRT), "leaf": (LEAF, LEAF), "cap": (CAP, CAP), "stem": (STEM, STEM), "lava": (LAVA, LAVA),
          "lamp": (LAMP, LAMP), "plank": (PLANK, PLANK), "log": (BARK, BARK),
          "beacon": (BEACON, BEACON), "fall": (WATER, FALL),
          "gold_block": (GOLD, GOLD), "blue_block": (BLUE, BLUE), "hay": (HAY_END, HAY)}
spots = CAP.copy()
for cy, cx, s in [(2, 2, 4), (9, 9, 5), (3, 11, 3), (11, 2, 3)]:
    spots[cy:cy + s, cx:cx + s] = rgb("#f3ead9")
BLOCKS["capspot"] = (spots, spots)
for i, (name, shades) in enumerate(ORES.items()):
    BLOCKS[name] = (ore(STONE, shades, 40 + i),) * 2
    BLOCKS["deep_" + name] = (ore(DEEP, shades, 60 + i),) * 2

# light given off: colour and reach in blocks
GLOW = {"lava": ("#ff7a1e", 5), "lamp": ("#ffb347", 8), "torch": ("#ffa040", 6), "beacon": ("#7ff5ee", 7)}


# 3x5 digits and 5x7 weekday initials, painted at double size on a block's top
DIGITS = {"0": "75557", "1": "26227", "2": "71747", "3": "71717", "4": "55711", "5": "74717", "6": "74757", "7": "71122",
          "8": "75757", "9": "75717"}
INITIALS = {"S": [15, 16, 16, 14, 1, 1, 30], "M": [17, 27, 21, 21, 17, 17, 17], "T": [31, 4, 4, 4, 4, 4, 4],
            "W": [17, 17, 17, 21, 21, 27, 17], "F": [31, 16, 16, 30, 16, 16, 16]}


def labelled(tex, label):
    """A framed copy of a texture with a date or weekday initial on it."""
    tex = tex.copy()
    tex[[0, -1]] *= .8
    tex[1:-1, [0, -1]] *= .8
    if not label:
        return tex
    if label in INITIALS:
        bits = np.array([[row >> (4 - c) & 1 for c in range(5)] for row in INITIALS[label]])
    else:
        gap = np.zeros((5, 1), int)
        cols = []
        for ch in label:
            cols += [np.array([[int(row) >> (2 - c) & 1 for c in range(3)] for row in DIGITS[ch]]), gap]
        bits = np.hstack(cols[:-1])
    bits = np.kron(bits, np.ones((2, 2), int)).astype(bool)
    h, w = bits.shape
    y, x = (T - h) // 2, (T - w) // 2
    dark = tex.mean() > 135
    tex[y:y + h, x:x + w][bits] = rgb("#1d2229" if dark else "#ffffff")
    return tex


def parse(name):
    """'grass#14+6' is a slab of grass 6 px tall with 14 on top. Returns (material, label, height)."""
    name, _, tall = name.partition("+")
    material, _, label = name.partition("#")
    return material, label, int(tall or T)


def sprite(rows, key):
    out = np.zeros((T, T, 4))
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch in key:
                out[r, c] = [*rgb(key[ch]), 255]
    return out


def wheat():
    out, r = np.zeros((T, T, 4)), np.random.default_rng(30)
    for c in range(1, T, 2):
        top = r.integers(1, 5)
        for y in range(top, T):
            col = ["#f1d569", "#dcb445", "#c4962f"][r.integers(0, 3)] if y < top + 7 else ["#8f9c35", "#a99a38"][r.integers(0, 2)]
            out[y, c] = [*rgb(col), 255]
            if y < top + 6 and r.random() < .6:
                out[y, c - 1] = [*rgb("#cfa53a"), 255]
    return out


PLANTS = {
    "wheat": wheat(),
    "sprout": sprite(["." * 16] * 11 + ["..g...g...g...g.", ".gg..gg..gg..gg.", ".gd..gd..gd..gd.", "..d...d...d...d.", "..d...d...d...d."],
                     {"g": "#6fc04a", "d": "#3f8f35"}),
    "torch": sprite(["." * 16] * 6 + [".......YY......."] * 1 + [".......WY......."] + [".......OO......."] + [".......bB......."] * 7,
                    {"Y": "#ffd75e", "W": "#fff6c9", "O": "#ff9a2e", "b": "#8a6539", "B": "#6b4d2b"}),
    "shroom": sprite(["." * 16] * 8 + [".....rrrrrr.....", "....rrwrrrwr....", "....rrrrwrrr....", "....rrrrrrrr...."] + [".......ss......."] * 4,
                     {"r": "#cb3a3a", "w": "#f6eee0", "s": "#dfd6c4"}),
}

LIGHTS = {
    # sky: ambient colour, sun: direct colour, glow: strength of block light
    "dark": dict(sky=np.array([.42, .48, .70]), sun=np.array([.46, .52, .70]), glow=1.45),
    "light": dict(sky=np.array([.60, .66, .76]), sun=np.array([.60, .54, .42]), glow=.25),
}
SUN = np.array([.42, .62, .95])
SUN /= np.linalg.norm(SUN)
NORMALS = {"top": (0, 0, 1), "right": (0, 1, 0), "left": (-1, 0, 0)}


def face_pixels(kind):
    """Pixel offsets of a face from its block's screen origin, with texel and in-block position."""
    out = []
    if kind == "top":
        for i in range(32):
            lo, hi = (-(i >> 1), i >> 1) if i < 16 else (-8 + ((i - 16) >> 1), 8 - ((i - 16) >> 1))
            for r in range(lo, hi):
                a, b = (i + .5) / 16, (r + .5) / 8
                fx, fy = np.clip([(a - b) / 2, (a + b) / 2], .001, .999)
                out.append((i, r - T, int(fy * T), int(fx * T), fx, fy, 1.001))
    else:
        for i in range(16):
            for j in range(16):
                u, v = (i + .5) / 16, (j + .5) / 16
                if kind == "right":
                    out.append((T + i, 7 - j - (i >> 1), 15 - j, i, u, 1.001, v))
                elif kind == "left":
                    out.append((i, -1 - j + (i >> 1), 15 - j, i, -.001, u, v))
                elif kind == "plant_a":  # upright plane along x
                    out.append((8 + i, 3 - j - (i >> 1), 15 - j, i, u, .5, v))
                else:  # upright plane along y
                    out.append((8 + i, -5 - j + (i >> 1), 15 - j, i, .5, u, v))
    return np.array(out)


FACES = {k: face_pixels(k) for k in ("top", "right", "left", "plant_a", "plant_b")}


FRAMES = 4
FLICKER = [1, .93, .86, .93]  # how bright torches and lava burn in each frame


def render(world, theme, margin=4, frame=0):
    """world maps (x, y, z) to a block or plant name. Returns (RGBA array, project), where
    project turns a world point into a pixel position in that array. frame moves falling water
    and firelight through a loop of FRAMES."""
    lt = LIGHTS[theme]
    glow = lt["glow"] * FLICKER[frame]
    cells = np.array(list(world))
    lo, hi = cells.min(0) - 2, cells.max(0) + 3
    solidity = np.zeros(hi - lo, bool)
    for c, m in world.items():
        if m not in PLANTS and "+" not in m:
            solidity[tuple(np.array(c) - lo)] = True

    def filled(p):
        p = np.asarray(p) - lo
        ok = ((p >= 0) & (p < solidity.shape)).all(-1)
        q = np.where(ok[..., None], p, 0)
        return solidity[q[..., 0], q[..., 1], q[..., 2]] & ok

    lamps = [(np.array(c) + .5, *GLOW[m]) for c, m in world.items() if m in GLOW and not (
        m not in PLANTS and all(filled(np.array(c) + d) for d in [(0, 0, 1), (0, 1, 0), (-1, 0, 0)]))]

    px, col, alpha, pos, nrm, emit, occ = [], [], [], [], [], [], []
    for (x, y, z), m in sorted(world.items(), key=lambda kv: (kv[0][1] - kv[0][0] + kv[0][2], kv[0][2])):
        ox, oy = T * (x + y), T // 2 * (y - x) - T * z
        plant = m in PLANTS
        name = m
        m, label, tall = parse(m)
        for kind in (("plant_a", "plant_b") if plant and m != "torch" else ("plant_a",) if plant else ("left", "right", "top")):
            n = np.array(NORMALS.get(kind, (0, 0, 1)))
            if not plant and tall == T and filled(np.array([x, y, z]) + n):
                continue
            f = FACES[kind]
            tex = PLANTS[m] if plant else BLOCKS[m][0 if kind == "top" else 1]
            if m == "fall" and kind != "top":
                tex = np.roll(tex, frame * T // FRAMES, 0)
            elif m == "torch" and frame % 2:
                tex = np.roll(tex, 1, 1) * (np.arange(T) < 8)[:, None, None] + tex * (np.arange(T) >= 8)[:, None, None]
            if not plant:
                if "+" in name and kind == "top":
                    tex = labelled(tex, label)
                tex = solid(tex)
            if tall < T:  # a slab: lower its top, or keep only the lower part of its sides
                f = f.copy()
                if kind == "top":
                    f[:, 1] += T - tall
                    f[:, 6] = tall / T
                else:
                    f = f[f[:, 6] < tall / T]
                    f[:, 2] -= T - tall
            texel = tex[f[:, 2].astype(int), f[:, 3].astype(int)]
            keep = texel[:, 3] > 0
            f, texel = f[keep], texel[keep]
            px.append(np.column_stack([ox + f[:, 0], oy + f[:, 1]]).astype(int))
            col.append(texel[:, :3])
            alpha.append(texel[:, 3])
            pos.append(f[:, 4:7] + (x, y, z))
            nrm.append(np.repeat(n[None], len(f), 0))
            bright = np.where((texel[:, :3].max(1) - texel[:, :3].min(1) > 90), .55, 0) if any(o in m for o in ORES) and "coal" not in m else 0
            if "+" in name and kind == "top" and m not in GLOW:
                bright = 2  # marks a day tile: true colour in any light, to match the legend
            emit.append(np.full(len(f), 1.) if m in GLOW else np.zeros(len(f)) + bright)
            # corner occlusion, interpolated across the face
            shade = np.ones(len(f))
            if not plant:
                axis = int(np.flatnonzero(n)[0])
                a1, a2 = [a for a in range(3) if a != axis]
                e1, e2 = np.eye(3, dtype=int)[[a1, a2]]
                base = np.array([x, y, z]) + n
                g = {}
                for s1 in (-1, 1):
                    for s2 in (-1, 1):
                        s, t, c = filled(base + s1 * e1), filled(base + s2 * e2), filled(base + s1 * e1 + s2 * e2)
                        g[s1, s2] = 1 - .2 * (3 if s and t else int(s) + int(t) + int(c))
                u, v = np.clip(f[:, 4 + a1], 0, 1), np.clip(f[:, 4 + a2], 0, 1)
                shade = (g[-1, -1] * (1 - u) * (1 - v) + g[1, -1] * u * (1 - v) + g[-1, 1] * (1 - u) * v + g[1, 1] * u * v)
            occ.append(shade)

    px, col, alpha, pos, nrm = map(np.concatenate, (px, col, alpha, pos, nrm))
    emit, occ = np.concatenate(emit), np.concatenate(occ)
    org = px.min(0) - margin
    w, h = px.max(0) - px.min(0) + 1 + 2 * margin
    flat = (px[:, 1] - org[1]) * w + px[:, 0] - org[0]
    # only the last texel painted on each pixel is visible, so only light those
    last = np.zeros(w * h, int) - 1
    last[flat] = np.arange(len(flat))
    vis = last[last >= 0]
    flat, col, alpha, pos, nrm, emit, occ = (a[vis] for a in (flat, col, alpha, pos, nrm, emit, occ))

    lit = np.clip(nrm @ SUN, 0, None)
    ray = pos + nrm * .02
    clear = lit > 0
    for step in np.arange(.15, 16, .2):
        clear &= ~filled(np.floor(ray + SUN * step).astype(int))
    face = np.where(nrm[:, 2] > 0, 1., np.where(nrm[:, 1] > 0, .78, .6))
    light = lt["sky"] * (face * occ)[:, None] + lt["sun"] * (lit * clear)[:, None] * 1.25
    for c, color, reach in lamps:
        d = c - pos
        dist = np.linalg.norm(d, axis=1)
        facing = np.clip((d * nrm).sum(1) / np.maximum(dist, .3), 0, 1) * .75 + .25
        light += (np.clip(1 - dist / reach, 0, 1) ** 1.7 * facing * occ * glow)[:, None] * rgb(color) / 255
    light = light / np.maximum(1, light.max(1, keepdims=True) / 1.35)
    glow_face = np.where(nrm[:, 2] > 0, .8, np.where(nrm[:, 1] > 0, 1.08, .52))
    light = np.maximum(light, (emit * np.where(emit == 1, glow_face, 1))[:, None])
    light[emit == 2] = .97
    img = np.zeros((w * h, 4))
    img[flat, :3] = np.clip(col * light, 0, 255)
    img[flat, 3] = alpha

    def project(x, y, z):
        return T * (x + y) - org[0], T / 2 * (y - x) - T * z - org[1]
    return img.reshape(h, w, 4).astype(np.uint8), project
