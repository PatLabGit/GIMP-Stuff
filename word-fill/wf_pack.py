"""Shape-aware packing. Each row of pixels is stored as one Python integer."""
import math
import random

_TO_BITS = bytes(48 if value < 40 else 49 for value in range(256))  # "0" / "1"


def rows_from_alpha(data, width, height, stride, cell):
    """Reduce an 8-bit alpha image to bit rows, one bit per cell x cell block."""
    out_width = (width + cell - 1) // cell
    rows = [0] * ((height + cell - 1) // cell)
    for y in range(height):
        bits = bytes(data[y * stride:y * stride + width]).translate(_TO_BITS)
        if b"1" not in bits:
            continue
        bits += b"0" * (out_width * cell - width)
        value = 0
        for k in range(cell):
            value |= int(bits[k::cell][::-1], 2)
        rows[y // cell] |= value
    return rows


def _smear(row, length):
    """OR a row with itself shifted right by 0 .. length-1."""
    done = 1
    while done < length:
        step = min(done, length - done)
        row |= row >> step
        done += step
    return row


class Shape:
    """A word mask plus its grown copy, used to keep the minimum gap."""

    def __init__(self, rows, width, gap):
        self.rows = rows
        self.width = width
        self.height = len(rows)
        wide = []
        for row in rows:
            row <<= gap
            grown = row
            for k in range(1, gap + 1):
                grown |= (row << k) | (row >> k)
            wide.append(grown)
        self.grown_width = width + 2 * gap
        self.grown_height = self.height + 2 * gap
        self.runs = []
        for y in range(self.grown_height):
            value = 0
            for source in range(max(0, y - 2 * gap), min(self.height, y + 1)):
                value |= wide[source]
            offset = 0
            while value:
                start = (value & -value).bit_length() - 1
                value >>= start
                length = (~value & (value + 1)).bit_length() - 1
                value >>= length
                self.runs.append((y, offset + start, length))
                offset += start + length
        random.Random(self.width * 31 + self.height).shuffle(self.runs)


class Board:
    def __init__(self, width, height, gap):
        self.gap = gap
        self.width = width + 2 * gap      # free border lets words reach the edge
        self.height = height + 2 * gap
        self.rows = [0] * self.height
        self.cache = {}
        self.used = 0

    def find(self, shape, rng, samples=1):
        """Return up to `samples` free (x, y) positions, searching every row."""
        span_x = self.width - shape.grown_width + 1
        span_y = self.height - shape.grown_height + 1
        if span_x <= 0 or span_y <= 0:
            return []
        valid = (1 << span_x) - 1
        order = list(range(span_y))
        rng.shuffle(order)
        found = []
        rows, cache = self.rows, self.cache
        for y in order:
            blocked = 0
            for count, (dy, start, length) in enumerate(shape.runs):
                line = y + dy
                if not rows[line]:
                    continue
                key = (line, length)
                smeared = cache.get(key)
                if smeared is None:
                    smeared = cache[key] = _smear(rows[line], length)
                blocked |= smeared >> start
                if count & 15 == 15 and blocked & valid == valid:
                    break
            free = valid & ~blocked
            if not free:
                continue
            start = rng.randrange(span_x)   # random free column
            upper = free >> start
            if upper:
                x = start + (upper & -upper).bit_length() - 1
            else:
                x = (free & -free).bit_length() - 1
            found.append((x, y))
            if len(found) >= samples:
                break
        return found

    def add(self, shape, x, y):
        for dy, row in enumerate(shape.rows):
            self.rows[y + self.gap + dy] |= row << (x + self.gap)
            self.used += bin(row).count("1")
        self.cache.clear()


def pack(words, width, height, make_shape, *, cell=2, seed=1, max_size=110,
         min_size=12, big_count=5, density=80, gap=2, vertical=0.4,
         repeat=True, progress=None,
         favourites=(), blocked=None, fav_share=0.05, tilt=0,
         direction="both",
         font_count=1, random_fonts=False, favourite_font=False):
    """Place words. Returns (placements, unplaced_words).

    make_shape(word, size, angle, gap_cells, font) returns (Shape, draw_info).
    A placement is (word, size, angle, x_px, y_px, draw_info).
    """
    rng = random.Random(seed)
    density = max(0, min(100, density)) / 100.0
    min_size = max(6, min(min_size, max_size))
    floor = min_size * max(1.0, max_size * 0.45 / min_size) ** (1 - density)
    gap_px = gap + (1 - density) * min_size
    gap_cells = int(math.ceil(gap_px / cell)) if gap_px > 0 else 0
    board = Board(width // cell, height // cell, gap_cells)
    free_cells = (width // cell) * (height // cell)
    if blocked:  # bit rows of cells that must stay empty
        border = (1 << board.width) - 1
        inside = ((1 << (width // cell)) - 1) << gap_cells
        board.rows = [border ^ inside] * board.height
        for y in range(height // cell):
            row = blocked[y] if y < len(blocked) else border
            board.rows[y + gap_cells] |= (row << gap_cells) & inside
            free_cells -= bin((row << gap_cells) & inside).count("1")
        for y in list(range(gap_cells)) + list(range(board.height - gap_cells, board.height)):
            board.rows[y] = border
        free_cells = max(1, free_cells)
    favourites = [w for w in favourites if w]
    weights = dict(words)
    for word in favourites:
        weights.setdefault(word, 1)
    if len(weights) > 1:  # lone letters fit every gap, so ask for fewer of them
        for word in weights:
            if len(word) == 1 and word not in favourites:
                weights[word] *= 0.25
    words = list(weights.items())
    placements, shapes, failed = [], {}, set()
    counts = {word: 0 for word, _ in words}
    ink = [0, 0]  # horizontal, vertical
    centres = {word: [] for word, _ in words}

    # Fonts use their own random numbers, so one font gives the same layout as before.
    font_rng = random.Random(seed + 1)
    order = [word for word, _ in words]
    font_rng.shuffle(order)
    font_of = {word: number % font_count for number, word in enumerate(order)}
    if favourite_font:
        font_of.update({word: -1 for word in favourites})

    def try_place(word, size, angle):
        if len(word) == 1:
            angle = tilt  # a lone "I" on its side reads as a dash
        key = (word, size, angle, font_of[word])
        if key in failed:
            return False
        if key not in shapes:
            shapes[key] = make_shape(word, size, angle, gap_cells, font_of[word])
        shape, info = shapes[key]
        options = board.find(shape, rng, samples=6 if centres[word] else 1)
        if not options:
            failed.add(key)
            return False

        def distance(position):   # prefer to stay away from the same word
            cx = position[0] + shape.width / 2
            cy = position[1] + shape.height / 2
            return min((math.hypot(cx - a, cy - b) for a, b in centres[word]), default=0)

        x, y = max(options, key=distance)
        before = board.used
        board.add(shape, x, y)
        ink[angle != tilt] += board.used - before
        centres[word].append((x + shape.width / 2, y + shape.height / 2))
        counts[word] += 1
        if random_fonts and font_of[word] >= 0:
            font_of[word] = font_rng.randrange(font_count)  # for its next copy
        placements.append((word, size, angle, x * cell, y * cell, info))
        if progress:
            progress(min(0.99, board.used / (0.45 * free_cells)))
        return True

    def readable(angle):   # never upside down
        return angle - 180 if angle > 90 else angle + 180 if angle < -90 else angle

    turned = []  # the second direction(s): a quarter turn from the main one
    if direction in ("both", "down"):
        turned.append(readable(tilt + 90))
    if direction in ("both", "up"):
        turned.append(readable(tilt - 90))

    def angles(word=None):
        if word in favourites or sum(ink) == 0:  # favourites: pure chance
            upright = rng.random() < vertical
        else:                                    # others: balance the picture
            upright = ink[1] < vertical * sum(ink)
        first = rng.choice(turned) if upright and vertical > 0 else tilt
        rest = [a for a in [tilt] + turned if a != first and (vertical > 0 or a == tilt)]
        return [first] + rest

    def ranked(group):
        return sorted(group, key=lambda w: ((counts[w] + 1) / weights[w], rng.random()))

    def next_words():
        """Small words come from the list; favourites only for their chosen share."""
        others = [w for w in counts if w not in favourites]
        chosen = [w for w in counts if w in favourites]
        if not others:
            return ranked(chosen)
        if chosen and rng.random() < fav_share:
            return ranked(chosen) + ranked(others)
        return ranked(others)

    def place_one(size):
        for word in next_words():
            for angle in angles(word):
                if try_place(word, size, angle):
                    return True
        return False

    if not words:
        return [], []

    if not repeat:
        unplaced = []
        ordered = sorted(words, key=lambda item: (-item[1], rng.random()))
        ordered.sort(key=lambda item: item[0] not in favourites)
        for index, (word, weight) in enumerate(ordered):
            big = word in favourites or (not favourites and index < big_count)
            start = max_size if big else max_size * (0.2 + 0.06 * weight)
            size = int(start)
            while size >= min_size:
                if any(try_place(word, size, angle) for angle in angles()):
                    break
                size = int(size * 0.85)
            else:
                unplaced.append(word)
        return placements, unplaced

    # The big words: favourites if there are any, otherwise any entry.
    big_total = max(big_count, len(favourites))
    for number in range(big_total):
        size = int(max_size * (1.0 if number == 0 else rng.uniform(0.72, 0.92)))
        if not favourites:
            while size >= floor and not place_one(size):
                size = int(size * 0.85)
            continue
        word = favourites[number % len(favourites)]
        choices = angles(word)
        smaller = [int(size * factor) for factor in (1, 0.85, 0.72)]
        if any(try_place(word, s, choices[0]) for s in smaller):
            continue
        while size >= floor and not any(try_place(word, size, a) for a in choices):
            size = int(size * 0.85)

    # Every entry appears once before any repeats. Longest first, because long
    # lines need long gaps that disappear as the board fills.
    for word in sorted((w for w in counts if not counts[w]), key=len, reverse=True):
        size = int(floor + max(0, max_size * 0.42 - floor) * rng.random() ** 2.2)
        while size >= min_size:
            if any(try_place(word, size, angle) for angle in angles()):
                break
            size = int(size * 0.85)

    levels, size = [], max_size * 0.42
    while size > floor * 1.08:
        levels.append(int(size))
        size *= 0.78
    levels.append(int(math.ceil(floor)))
    total = free_cells
    for index, size in enumerate(levels):
        last = index == len(levels) - 1
        quota = board.used + (total - board.used) * 0.13
        while (last or board.used < quota) and place_one(size):
            pass
    return placements, [word for word, count in counts.items() if not count]
