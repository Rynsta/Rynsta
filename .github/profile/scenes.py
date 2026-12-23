"""The block worlds on the profile: a calendar island per month and one diorama per project."""
import numpy as np

LETTERS = {
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "y": ["", "", "#...#", "#...#", "#...#", "#...#", ".####", "....#", ".###."],
    "n": ["", "", "#.##.", "##..#", "#...#", "#...#", "#...#"],
}


def write(world, word, x, y, z, block):
    """Stand a word up in blocks; z is the baseline."""
    for ch in word:
        for r, row in enumerate(LETTERS[ch]):
            for c, bit in enumerate(row):
                if bit == "#":
                    world[x + c, y, z + 6 - r] = block
        x += 7


def underground(world, x, y, top, depth, r, ores=.2, seed=5):
    """Fill a column from top - 1 down to -depth with rock, ore and the odd lava pocket."""
    for z in range(top - 1, -depth - 1, -1):
        deep = z < -3
        vein = np.random.default_rng([(x + z % 2) // 2, z // 2 + 50, seed])  # neighbours share a vein
        roll = vein.random() + r.random() * .08
        if roll < ores:
            kinds = ["diamond", "redstone", "emerald", "lapis", "diamond"] if deep else ["coal", "gold", "lapis", "emerald", "coal"]
            name = kinds[vein.integers(len(kinds))]
            world[x, y, z] = "deep_" + name if deep else name
        elif deep and vein.random() > .93:
            world[x, y, z] = "lava"
        else:
            world[x, y, z] = "deep" if deep else "stone"


def tree(world, x, y, z, tall=3):
    for i in range(tall):
        world[x, y, z + i] = "log"
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (0, 1, 2):
                if abs(dx) + abs(dy) < (3, 2, 1)[dz]:
                    world.setdefault((x + dx, y + dy, z + tall - 1 + dz), "leaf")


def mushroom(world, x, y, z, tall, r=2):
    for i in range(tall):
        world[x, y, z + i] = "stem"
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            edge = max(abs(dx), abs(dy)) == r
            if edge and abs(dx) == abs(dy):
                continue
            spot = "capspot" if (dx * 2 + dy * 3) % 4 == 0 else "cap"
            world[x + dx, y + dy, z + tall - (1 if edge else 0)] = spot


# contributions in a day, up to and including: block, height in px. Low steps, so no day hides another.
LEVELS = [(0, "water", 2), (9, "sand", 4), (24, "grass", 6), (10 ** 9, "snow", 9)]


def day_block(n):
    return next((block, tall) for most, block, tall in LEVELS if n <= most)


def month(days, best):
    """A calendar page as an island: weekdays along x, weeks along y, one slab per day. Only
    the first day of each week is numbered, so the colours stay readable. days is
    [(date, count)], best the busiest date of the year. Returns (world, point above the best
    day, or None)."""
    first = days[0][0]
    r = np.random.default_rng(first.month)
    offset = (first.isoweekday() - first.day + 1) % 7
    cells = {((offset + d.day - 1) % 7, 1 + (offset + d.day - 1) // 7): (d, n) for d, n in days}
    rows = max(y for _, y in cells) + 1
    world, summit = {}, None
    for x in range(7):
        world[x, 0, 1] = f"plank#{'SMTWTFS'[x]}+4"
        for y in range(rows):
            world[x, y, 0] = "stone"
            underground(world, x, y, 0, int(r.integers(1, 3)) + (0 < x < 6) + (0 < y < rows - 1), r, .3, 20 + first.month)
            if (x, y) not in cells:
                continue
            d, n = cells[x, y]
            block, tall = day_block(n)
            if d == best:
                block, summit = "beacon", (x, y, 1 + tall / 16)
            label = d.day if d == best or (x - 1, y) not in cells else ""
            world[x, y, 1] = f"{block}#{label}+{tall}"
    empty = [(x, y) for y in range(1, rows) for x in range(7) if (x, y) not in cells]
    for x, y in {empty[0], empty[-1]} if empty else ():
        world[x, y, 1] = "torch"
    # a run of quiet Sundays spills over the edge
    quiet = [y for y in range(1, rows) if (0, y) in cells and cells[0, y][1] == 0]
    if len(quiet) > 1:
        for y in quiet[:3]:
            for z in range(0, -int(r.integers(3, 5)), -1):
                world[-1, y, z] = "fall"
    return world, summit


def island(w, d, seed, top="grass", under="dirt", depth=5, ores=.3):
    """A floating island, surface at z = 0, thinning toward its edges."""
    r = np.random.default_rng(seed)
    world = {}
    for x in range(w):
        for y in range(d):
            out = ((x - (w - 1) / 2) / (w / 2)) ** 4 + ((y - (d - 1) / 2) / (d / 2)) ** 4
            world[x, y, 0] = top
            world[x, y, -1] = under
            underground(world, x, y, -1, max(2, round(depth * (1.15 - out * .6) + r.random() * 1.5)), r, ores)
    return world


def chud(logo):
    """CHUD's logo in blocks, standing in a mine. logo is rows of '.', 'g' (gold), 'b' (blue)."""
    w = len(logo[0]) + 6
    world = island(w, 9, 3, "stone", "stone", 5, .5)
    r = np.random.default_rng(8)
    for x, y, _ in [k for k in world if k[2] == 0]:
        if y < 2 or (x > w - 3 and y < 6):  # rock left standing behind the dig
            for z in range(1, 1 + int(r.integers(1, 4))):
                world[x, y, z] = ["stone", "stone", "diamond", "emerald", "lapis", "gold", "redstone"][r.integers(7)]
        elif y > 5 and r.random() < .2:
            world[x, y, 0] = ["diamond", "gold", "emerald"][r.integers(3)]
    for i, row in enumerate(logo):
        for c, bit in enumerate(row):
            if bit != ".":
                world[c + 3, 4, len(logo) - i] = "gold_block" if bit == "g" else "blue_block"
    for x, y in [(2, 6), (w - 4, 7), (w // 2, 7)]:
        world[x, y, 1] = "torch"
    return world


def fungus():
    world = island(11, 11, 5, "mycelium", "dirt", 5, .22)
    mushroom(world, 6, 4, 1, 7, 3)
    mushroom(world, 2, 8, 1, 3, 1)
    mushroom(world, 9, 8, 1, 4, 1)
    for x, y in [(4, 9), (6, 8), (1, 5), (7, 10), (5, 6), (3, 3)]:
        world[x, y, 1] = "shroom"
    world[4, 7, 1] = world[8, 9, 1] = "torch"
    return world


def replenish():
    """A wheat field mid-harvest: broken rows are already sprouting again."""
    world = island(11, 11, 6, "grass", "dirt", 5, .22)
    for x in range(1, 10):
        for y in range(1, 10):
            if x == 5:
                world[x, y, 0] = "water"
            else:
                world[x, y, 0] = "farm"
                world[x, y, 1] = "sprout" if y > 6 or (y == 6 and x < 5) else "wheat"
    for x, y, z in [(9, 0, 1), (8, 0, 1), (9, 0, 2)]:
        world[x, y, z] = "hay"
    world[1, 0, 1] = world[10, 9, 1] = "torch"
    tree(world, 3, 0, 1, 4)
    return world
