#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collage Montage - a photo montage plug-in for GIMP 3.2.

 =============================================================================
 Collage Montage for GIMP 3

 Created: 07 December 2026
 Author: Patrice Laborda (PixLab)
 Copyright: © 2026 Patrice Laborda
 Download: https://github.com/PatLabGit/GIMP-Stuff

 This program is free software: you can redistribute it and/or modify it
 under the terms of the GNU General Public License as published by the
 Free Software Foundation, either version 3 of the License, or (at your
 option) any later version.

 This program is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
 See the GNU General Public License for more details.

 License: GNU General Public License v3.0 (GPL-3.0)
 https://www.gnu.org/licenses/gpl-3.0.html
 =============================================================================

Every layer of the current image is one photo.  The photos are packed into a
collage without cropping or distortion.

Three tools, in Filters > Combine > Collage Montage & Shape:
  Collage Montage...  packs the photos into a collage.
  Contact Sheet...    captioned thumbnail pages.
  Shape Photos...     gives every photo its own shape.
"""

import json
import locale
import math
import os
import random
import re
import sys

import gi

gi.require_version("Gimp", "3.0")
from gi.repository import Gimp  # noqa: E402

gi.require_version("GimpUi", "3.0")
from gi.repository import GimpUi  # noqa: E402

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402
from gi.repository import Gegl, GLib, GObject  # noqa: E402

PROC_NAME = "python-fu-collage-montage"

# Paper sizes in millimetres (portrait) and screen sizes in pixels (portrait).
PAPER_MM = {"a0": (841, 1189), "a1": (594, 841), "a2": (420, 594),
            "a3": (297, 420), "a4": (210, 297)}
SCREEN_PX = {"square": (1080, 1080), "fullhd": (1080, 1920),
             "uhd": (2160, 3840)}
MAX_SIDE = 60000


# ---------------------------------------------------------------------------
# Translations
# The texts live in locales/<language>.json next to this file, for example
# locales/fr.json.  The key is the English text, the value is the
# translation.  GIMP's own interface language is used; when there is no file
# for it, or a text is missing, the English text is shown.
# ---------------------------------------------------------------------------

def language_codes():
    """Codes to try, best first, from GIMP's language: ['fr_FR', 'fr']."""
    found = []
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        found += os.environ.get(variable, "").split(":")
    try:
        found.append(locale.getlocale()[0] or "")
    except Exception:
        pass
    codes = []
    for part in found:
        part = part.split(".")[0].split("@")[0].strip().replace("-", "_")
        if not part or part in ("C", "POSIX"):
            continue
        if part.split("_")[0].lower() == "en":
            break                                   # English is wanted
        for code in (part, part.split("_")[0]):
            if code not in codes:
                codes.append(code)
    return codes


def load_translations():
    """The translations of the first language that has a file, or {}."""
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "locales")
    for code in language_codes():
        for name in (code, code.lower()):
            try:
                with open(os.path.join(folder, name + ".json"),
                          encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, ValueError):
                continue
            return {key: value for key, value in data.items()
                    if isinstance(value, str) and value.strip() and
                    key != "_language_name"}
    return {}


TEXTS = load_translations()
PLACEHOLDERS = re.compile(r"%[-+#0]*\d*(?:\.\d+)?[sdfi%]")


def _(text):
    """The translation of an English text (itself when there is none).

    A translation that changes the %d / %s placeholders is ignored, because
    it would break the message."""
    got = TEXTS.get(text)
    if got is None or (PLACEHOLDERS.findall(got) !=
                       PLACEHOLDERS.findall(text)):
        return text
    return got


# ---------------------------------------------------------------------------
# Layout engine (plain Python, no GIMP calls)
# ---------------------------------------------------------------------------

class Photo:
    def __init__(self, key, width, height, favourite=False, turned=False):
        self.key = key
        self.turned = turned                    # layout sees it turned 90 deg
        self.pad = 0                            # border width in px
        self.angle = 0.0                        # tilt in degrees, clockwise
        self.cx, self.cy = 0.0, 0.0             # centre of the layout box
        self.tw, self.th = width, height        # tile size (with border)
        self.iw, self.ih = width, height        # photo size inside the tile
        self.k = 0                              # border actually used
        self.ow, self.oh = width, height        # original size
        self.favourite = favourite
        self.x, self.y = 0, 0                   # placed position
        self.w, self.h = width, height          # placed size
        self.crop = None                        # scaled size before cropping


class LayoutError(Exception):
    pass


ZONED = ("small-centre", "big-centre", "rings")
RINGS_MINIMUM = 60

# Every arrangement except Grid is a mosaic: the canvas is cut again and again
# into two parts, side by side or one above the other, until each part holds
# one photo.  A part is stored as (a, b, kind, first, second) where
# width = a * height + b, so the spacing is exact and no photo is cropped or
# distorted.  An arrangement only decides how large each photo should be and
# roughly where it should go.


def _spread_points(count, rng):
    """Roughly evenly spaced points (0..1), in random order."""
    if count < 1:
        return []
    cols = max(1, int(round(math.sqrt(count))))
    rows = int(math.ceil(count / float(cols)))
    points = []
    for r in range(rows):
        in_row = min(cols, count - r * cols)
        for c in range(in_row):
            points.append(((c + 0.5) / in_row, (r + 0.5) / rows))
    rng.shuffle(points)
    return points


def plan_bands(photos, opt, rng):
    """For the centre and ring layouts: bands of photos, centre first.

    Each band is a list of [photo, weight, x, y] and surrounds the previous
    one, so the order of sizes is guaranteed.
    """
    arrangement = opt["arrangement"]
    contrast = opt["contrast"] / 100.0
    boost = (opt["fav_size"] / 100.0) ** 2
    ranked = sorted(photos, key=lambda p: p.ow * p.oh)
    n = len(ranked)

    if arrangement == "rings":
        count = 4 if n >= 16 else max(1, n // 4)
    else:
        count = 1 + sum(n >= limit for limit in (10, 30, 80, 200))

    def cut_into(seq, parts):
        return [list(seq[len(seq) * i // parts:len(seq) * (i + 1) // parts])
                for i in range(parts)]

    if arrangement == "rings" and count == 4:
        little, medium, med_large, large = cut_into(ranked, 4)
        bands = [med_large, medium, little, large]
        sizes = [2 / 3.0, 1 / 3.0, 0.0, 1.0]
    else:
        order = ranked if arrangement != "big-centre" else ranked[::-1]
        sizes = [i / float(max(1, count - 1)) for i in range(count)]
        if arrangement == "big-centre":
            sizes = [1.0 - v for v in sizes]
        # Equally thick bands: the smaller the photos, the more a band takes.
        room = [(2 * i + 1) / (1.0 + (contrast - 1.0) * v) ** 2
                for i, v in enumerate(sizes)]
        least = min(4, n // count)
        counts = [max(least, int(n * r / sum(room))) for r in room]
        while sum(counts) > n:
            counts[counts.index(max(counts))] -= 1
        counts[room.index(max(room))] += n - sum(counts)
        bands, start = [], 0
        for c in counts:
            bands.append(list(order[start:start + c]))
            start += c
    sizes = [1.0 + (contrast - 1.0) * v for v in sizes]
    limit = opt.get("max_bands", len(bands))
    if limit < len(bands):                      # join the outer bands
        bands[limit - 1:] = [sum(bands[limit - 1:], [])]
        sizes = sizes[:limit]

    # Favourites may be moved, by swapping places with other photos.
    if opt["fav_position"] != "arrangement":
        slots = [(b, i) for b, band in enumerate(bands)
                 for i in range(len(band))]
        favourites = [p for p in ranked if p.favourite]
        if favourites:
            step = len(slots) / float(len(favourites))
            for k, p in enumerate(favourites):
                if opt["fav_position"] == "centre":
                    b, i = slots[k]
                else:
                    b, i = slots[int((k + 0.5) * step)]
                for b2, band in enumerate(bands):
                    if p in band:
                        i2 = band.index(p)
                        bands[b][i], bands[b2][i2] = p, bands[b][i]
                        break

    return [[[p, size * size * (boost if p.favourite else 1.0),
              rng.random(), rng.random()] for p in band]
            for band, size in zip(bands, sizes)]


def plan_items(photos, opt, rng):
    """[photo, weight (relative area), x, y] with x and y between 0 and 1."""
    arrangement = opt["arrangement"]
    boost = (opt["fav_size"] / 100.0) ** 2
    n = len(photos)
    keep = 1.0 - opt["balance"] / 100.0
    weights = [float(p.ow * p.oh) ** keep for p in photos]
    floor = max(weights) / 30.0
    items = [[p, max(w, floor) * (boost if p.favourite else 1.0),
              rng.random(), rng.random()]
             for p, w in zip(photos, weights)]
    if arrangement == "balanced":
        big = sorted(items, key=lambda i: i[1], reverse=True)
        big = big[:max(1, n * 15 // 100)]
        for item, point in zip(big, _spread_points(len(big), rng)):
            item[2], item[3] = point

    favourites = [item for item in items if item[0].favourite]
    if arrangement != "frame":
        if opt["fav_position"] == "spread":
            for item, point in zip(favourites,
                                   _spread_points(len(favourites), rng)):
                item[2], item[3] = point
        elif opt["fav_position"] == "centre":
            for item in favourites:
                item[2] = 0.5 + rng.uniform(-0.05, 0.05)
                item[3] = 0.5 + rng.uniform(-0.05, 0.05)
    return items


def _row(first, second, spacing):
    return (first[0] + second[0], first[1] + second[1] + spacing,
            "row", first, second)


def _column(first, second, spacing):
    a = 1.0 / (1.0 / first[0] + 1.0 / second[0])
    b = a * (first[1] / first[0] + second[1] / second[0] - spacing)
    return (a, b, "column", first, second)


def _tree(items, ratio, spacing, rng, flip):
    """Cut 'items' into a mosaic of about the given width/height ratio."""
    if len(items) == 1:
        p = items[0][0]
        r = p.ow / float(p.oh)
        # With a border the box is 2 * pad larger than the photo on both sides.
        return (r, 2.0 * p.pad * (1.0 - r), "leaf", p, None)
    side_by_side = ratio >= 1.0
    if 0.5 < ratio < 2.0 and rng.random() < flip:
        side_by_side = not side_by_side
    axis = 2 if side_by_side else 3
    items = sorted(items, key=lambda item: item[axis])
    total = sum(item[1] for item in items)
    running, cut, nearest = 0.0, 1, None
    for i in range(len(items) - 1):
        running += items[i][1]
        gap = abs(running - total / 2.0)
        if nearest is None or gap < nearest:
            cut, nearest = i + 1, gap
    share = sum(item[1] for item in items[:cut]) / total

    # The second part is asked to make up for what the first one missed.
    if side_by_side:
        first = _tree(items[:cut], ratio * share, spacing, rng, flip)
        wanted = ratio - first[0]
        if wanted < ratio * (1 - share) * 0.3:
            wanted = ratio * (1 - share)
        second = _tree(items[cut:], wanted, spacing, rng, flip)
        return _row(first, second, spacing)
    first = _tree(items[:cut], ratio / share, spacing, rng, flip)
    inverse = 1.0 / ratio - 1.0 / first[0]
    if inverse <= 0.3 * (1 - share) / ratio:
        inverse = (1 - share) / ratio
    second = _tree(items[cut:], 1.0 / inverse, spacing, rng, flip)
    return _column(first, second, spacing)


def _surround(items, ratio, opening, spacing, rng, inner):
    """Four mosaics around 'inner': top, bottom, left and right."""
    f = opening
    shares = [(1 - f) / 2, (1 - f) / 2, f * (1 - f) / 2, f * (1 - f) / 2]
    total = sum(item[1] for item in items)
    goals = [total * s / sum(shares) for s in shares]
    strips = [[], [], [], []]
    order = sorted(items, key=lambda i: i[1] * rng.uniform(0.7, 1.3),
                   reverse=True)
    for item in order:
        empty = [k for k in range(4) if not strips[k]]
        k = max(empty or range(4), key=lambda j: goals[j])
        strips[k].append(item)
        goals[k] -= item[1]
    band = ratio / ((1 - f) / 2)
    side = ratio * ((1 - f) / 2) / f
    top, bottom, left, right = [
        _tree(strip, wanted, spacing, rng, 0.25)
        for strip, wanted in zip(strips, (band, band, side, side))]
    middle = _row(_row(left, inner, spacing), right, spacing)
    return _column(_column(top, middle, spacing), bottom, spacing)


def _nested_tree(bands, ratio, spacing, rng):
    """Concentric bands, the first one in the middle."""
    tree = _tree(bands[0], ratio, spacing, rng, 0.3)
    covered = sum(item[1] for item in bands[0])
    for band in bands[1:]:
        total = covered + sum(item[1] for item in band)
        opening = min(0.92, max(0.2, math.sqrt(covered / total)))
        tree = _surround(band, ratio, opening, spacing, rng, tree)
        covered = total
    return tree


def _walk(node, x, y, w, h, spacing, out):
    """List (photo, x, y, w, h). False if something gets no room."""
    a, b, kind, first, second = node
    if w < 2 or h < 2:
        return False
    if kind == "leaf":
        out.append((first, x, y, w, h))
        return True
    if kind == "row":
        left = first[0] * h + first[1]
        return (_walk(first, x, y, left, h, spacing, out) and
                _walk(second, x + left + spacing, y, w - left - spacing, h,
                      spacing, out))
    top = (w - first[1]) / first[0]
    return (_walk(first, x, y, w, top, spacing, out) and
            _walk(second, x, y + top + spacing, w, h - top - spacing,
                  spacing, out))


def mosaic(photos, opt, progress=None):
    """All arrangements except Grid. Returns (canvas width, height, hole)."""
    spacing, margin = opt["spacing"], opt["margin"]
    arrangement = opt["arrangement"]
    width, height = opt["width"], opt["height"]
    inner_w, inner_h = width - 2 * margin, height - 2 * margin
    if inner_w < 2 or inner_h < 2:
        raise LayoutError(_("The outer margin is larger than the canvas."))
    ratio = inner_w / float(inner_h)
    opening = opt["hole"] / 100.0
    if arrangement == "frame" and len(photos) < 4:
        raise LayoutError(_("Frame needs at least 4 photos."))
    auto_canvas = opt["mode"] == "auto-canvas"
    if auto_canvas:
        k = opt["resize"] / 100.0
        # The spacing takes room too, so it is part of every photo's share.
        area = sum((p.ow * k + spacing) * (p.oh * k + spacing)
                   for p in photos) * opt.get("grow", 1.0) ** 2
        if arrangement == "frame":
            area /= 1.0 - opening ** 2
        inner_w = max(2.0, math.sqrt(area * ratio))
        inner_h = inner_w / ratio

    trials = max(30, min(800, 80000 // len(photos))) * opt["effort"] // 2
    best, best_cost = None, None
    for trial in range(trials):
        rng = random.Random(opt["seed"] * 100003 + trial)
        if arrangement in ZONED:
            bands = plan_bands(photos, opt, rng)
            items = [item for band in bands for item in band]
            tree = _nested_tree(bands, ratio, spacing, rng)
        elif arrangement == "frame":
            items = plan_items(photos, opt, rng)
            hole_leaf = (ratio, 0.0, "leaf", None, None)
            tree = _surround(items, ratio, opening, spacing, rng, hole_leaf)
        else:
            items = plan_items(photos, opt, rng)
            tree = _tree(items, ratio, spacing, rng, 0.3)
        a, b = tree[0], tree[1]
        if inner_w - b <= 0:
            continue
        natural_h = (inner_w - b) / a
        h = natural_h if auto_canvas else min(inner_h, natural_h)
        w = a * h + b
        leaves = []
        if not _walk(tree, 0.0, 0.0, w, h, spacing, leaves):
            continue

        # How far from the canvas shape, wanted sizes and wanted places?
        shape = abs(math.log(natural_h / inner_h))
        wanted = {item[0]: item for item in items}
        total = sum(item[1] for item in items)
        off, away, hole_error = [], 0.0, 0.0
        for p, x, y, pw, ph in leaves:
            cx, cy = (x + pw / 2.0) / w, (y + ph / 2.0) / h
            if p is None:
                hole_error = (abs(pw / w - opening) + abs(ph / h - opening) +
                              abs(cx - 0.5) + abs(cy - 0.5))
                continue
            item = wanted[p]
            off.append(math.log(pw * ph / (item[1] / total)))
            away += abs(cx - item[2]) + abs(cy - item[3])
        mean = sum(off) / len(off)
        cost = 8.0 * shape + math.sqrt(
            sum((v - mean) ** 2 for v in off) / len(off))
        if arrangement in ZONED:
            # The innermost band should really be in the middle.
            core = set(item[0] for item in bands[0])
            boxes = [leaf for leaf in leaves if leaf[0] in core]
            mid_x = (min(q[1] for q in boxes) +
                     max(q[1] + q[3] for q in boxes)) / 2.0 / w
            mid_y = (min(q[2] for q in boxes) +
                     max(q[2] + q[4] for q in boxes)) / 2.0 / h
            cost += 8.0 * (abs(mid_x - 0.5) + abs(mid_y - 0.5))
        elif arrangement == "balanced" or opt["fav_position"] != "arrangement":
            cost += 4.0 * away / len(off)
        cost += 8.0 * hole_error
        if best_cost is None or cost < best_cost:
            best, best_cost = (leaves, w, h), cost
        if progress and trial % 20 == 0:
            progress(trial / float(trials))
    if best is None:
        raise LayoutError(
            _("No layout fits: some photos would get no room at all. Reduce "
              "the spacing or margin, or enlarge the canvas."))

    leaves, w, h = best
    if auto_canvas:
        inner_w, inner_h = int(w + 0.5), int(h + 0.5)
        width, height = inner_w + 2 * margin, inner_h + 2 * margin
    # Any small mismatch with the canvas becomes an even border.
    dx = margin + max(0.0, inner_w - w) / 2.0
    dy = margin + max(0.0, inner_h - h) / 2.0
    hole = None
    for p, x, y, pw, ph in leaves:
        x0, y0 = int(x + dx + 0.5), int(y + dy + 0.5)
        pw = max(1, int(x + dx + pw + 0.5) - x0)
        ph = max(1, int(y + dy + ph + 0.5) - y0)
        if p is None:
            hole = (x0, y0, pw, ph)
        else:
            p.x, p.y, p.w, p.h, p.crop = x0, y0, pw, ph, None
    return width, height, hole


def _grid_cells(photos, cols, span, rows_hint, opt, rng):
    """Put photos in a grid. Returns ([(photo, col, row, span)], rows)."""
    used, placed = set(), []

    def free(c, r, size):
        return all((c + i, r + j) not in used
                   for i in range(size) for j in range(size))

    def put(p, c, r, size):
        used.update((c + i, r + j) for i in range(size) for j in range(size))
        placed.append((p, c, r, size))

    favourites = [p for p in photos if p.favourite] if span > 1 else []
    others = [p for p in photos if not (span > 1 and p.favourite)]
    if opt["seed"] != 1:                        # 1 keeps the layer order
        rng.shuffle(others)
    if favourites:
        size = min(span, cols)
        spots = [(c, r) for r in range(max(1, rows_hint - size + 1))
                 for c in range(cols - size + 1)]
        if opt["fav_position"] == "centre":
            targets = [(0.5, 0.5)] * len(favourites)
        else:
            targets = _spread_points(len(favourites), rng)
        for p, (tx, ty) in zip(favourites, targets):
            open_spots = [s for s in spots if free(s[0], s[1], size)]
            if open_spots:
                c, r = min(open_spots, key=lambda s: (
                    ((s[0] + size / 2.0) / cols - tx) ** 2 +
                    ((s[1] + size / 2.0) / rows_hint - ty) ** 2))
            else:
                c, r = 0, 1 + max(row for _, row in used)
            put(p, c, r, size)
    cell = 0
    for p in others:
        while (cell % cols, cell // cols) in used:
            cell += 1
        put(p, cell % cols, cell // cols, 1)
    return placed, 1 + max(row for _, row in used)


def box_shape(photos, choice):
    """Width / height of the Grid boxes."""
    shapes = sorted(p.ow / float(p.oh) for p in photos)
    if choice == "square":
        return 1.0
    if choice == "landscape":
        shapes = [v for v in shapes if v > 1.05] or [1.5]
    elif choice == "portrait":
        shapes = [v for v in shapes if v < 0.95] or [1 / 1.5]
    return shapes[len(shapes) // 2]         # the most typical one


def grid(photos, opt):
    """Identical cells. Returns (canvas width, height, None)."""
    spacing, margin = opt["spacing"], opt["margin"]
    width, height = opt["width"], opt["height"]
    inner_w, inner_h = width - 2 * margin, height - 2 * margin
    shape = box_shape(photos, opt["grid_shape"])
    exact = opt["grid_shape"] != "auto"
    fav = opt["fav_size"]
    span = 1 if fav <= 100 else (3 if fav >= 250 else 2)
    units = sum(span * span if p.favourite else 1 for p in photos)
    auto_canvas = opt["mode"] == "auto-canvas"
    if auto_canvas:
        area = sum(p.ow * p.oh for p in photos) / float(len(photos))
        area *= (opt["resize"] / 100.0) ** 2
        cell_w = max(1, int(round(math.sqrt(area * shape))))
        cell_h = max(1, int(round(cell_w / shape)))

    lowest = span if any(p.favourite for p in photos) else 1
    best, best_cost = None, None
    likely = math.sqrt(units * inner_w / (float(inner_h) * shape))
    first = max(lowest, min(units, int(likely * 0.7) - 1))
    last = max(first, min(units, int(likely * 1.4) + 2))
    for cols in range(first, last + 1):
        rows_hint = int(math.ceil(units / float(cols)))
        placed, rows = _grid_cells(photos, cols, span, rows_hint, opt,
                                   random.Random(opt["seed"]))
        if auto_canvas:
            cw, ch = cell_w, cell_h
            total_w = cols * cw + (cols - 1) * spacing
            total_h = rows * ch + (rows - 1) * spacing
            cost = abs(math.log(total_w / float(total_h) *
                                inner_h / float(inner_w)))
        else:
            cw = int((inner_w - (cols - 1) * spacing) // cols)
            ch = int((inner_h - (rows - 1) * spacing) // rows)
            if exact:           # keep the chosen shape, as large as fits
                cw = min(cw, int(ch * shape))
                ch = min(ch, int(round(cw / shape)))
            if cw < 2 or ch < 2:
                continue
            if exact:
                cost = -math.log(cw * ch / float(inner_w * inner_h) * units)
            else:
                cost = abs(math.log(cw / float(ch) / shape))
        cost += (cols * rows - units) / float(units)
        if best_cost is None or cost < best_cost:
            best, best_cost = (placed, cols, rows, cw, ch), cost
    if best is None:
        raise LayoutError(
            _("The grid does not fit. Reduce the spacing or margin, or enlarge "
              "the canvas."))

    placed, cols, rows, cw, ch = best
    total_w = cols * cw + (cols - 1) * spacing
    total_h = rows * ch + (rows - 1) * spacing
    if auto_canvas:
        width, height = total_w + 2 * margin, total_h + 2 * margin
    left, top = (width - total_w) // 2, (height - total_h) // 2

    # A partly filled last row is centred.
    last = [e for e in placed if e[2] + e[3] - 1 == rows - 1]
    shift = 0
    if rows > 1 and all(e[3] == 1 for e in last):
        shift = (cols - len(last)) * (cw + spacing) // 2

    for p, c, r, size in placed:
        box_w = size * cw + (size - 1) * spacing
        box_h = size * ch + (size - 1) * spacing
        x = left + c * (cw + spacing) + (shift if r == rows - 1 and
                                         size == 1 else 0)
        y = top + r * (ch + spacing)
        sx, sy = box_w / float(p.ow), box_h / float(p.oh)
        if opt["grid_fit"] == "crop":
            f = max(sx, sy)
            p.crop = (max(box_w, int(round(p.ow * f))),
                      max(box_h, int(round(p.oh * f))))
            p.x, p.y, p.w, p.h = x, y, box_w, box_h
        else:
            f = min(sx, sy)
            p.crop = None
            p.w = max(1, min(box_w, int(round(p.ow * f))))
            p.h = max(1, min(box_h, int(round(p.oh * f))))
            p.x, p.y = x + (box_w - p.w) // 2, y + (box_h - p.h) // 2
    return width, height, None


MAX_PAGES = 50


def split_pages(photos, opt):
    """Divide the photos over pages. Returns a list of lists."""
    mode = opt.get("pages_mode", "off")
    total = len(photos)
    if mode == "off" or total < 2:
        return [photos]
    if mode == "per-page":
        count = int(math.ceil(total / float(max(1, opt["per_page"]))))
    else:
        count = opt["page_count"]
    count = max(1, min(count, total))
    if count > MAX_PAGES:
        raise LayoutError(
            _("That would make %d pages, and %d is the maximum. Put more "
              "photos on each page.") % (count, MAX_PAGES))
    if count == 1:
        return [photos]
    pages = [[] for _ in range(count)]
    if opt.get("pages_order", "layers") == "mixed":
        # Favourites first, then big to small, dealt out like cards.
        ranked = sorted(photos, key=lambda p: (not p.favourite,
                                               -(p.ow * p.oh)))
        for i, p in enumerate(ranked):
            turn, slot = divmod(i, count)
            pages[slot if turn % 2 == 0 else count - 1 - slot].append(p)
    else:                                   # the layer order, in even parts
        base, extra = divmod(total, count)
        start = 0
        for i in range(count):
            size = base + (1 if i < extra else 0)
            pages[i] = photos[start:start + size]
            start += size
    return pages


def solve_pages(photos, opt, progress=None):
    """Returns (pages, results), one result for each page."""
    pages = split_pages(photos, opt)
    results = []
    for index, page in enumerate(pages):
        def step(fraction, index=index):
            if progress:
                progress((index + fraction) / float(len(pages)))
        results.append(solve(page, opt, step))
    return pages, results


def apply_style(photos, opt):
    """Work out tile size, border, tilt and photo size for every photo."""
    border = max(0, opt.get("border", 0))
    mode = opt.get("tilt_mode", "off")
    rng = random.Random(opt["seed"] * 7919 + 13)
    for p in photos:
        box_w, box_h = p.w, p.h
        p.cx, p.cy = p.x + box_w / 2.0, p.y + box_h / 2.0
        angle = 0.0
        if mode == "same":
            angle = float(opt.get("tilt_angle", 0))
        elif mode == "random":
            angle = rng.uniform(-1.0, 1.0) * opt.get("tilt_random", 0)
        p.angle = angle
        tw, th = box_w, box_h
        if angle and not p.turned:
            # Shrink so the tilted tile still fits inside its own box.
            t = math.radians(abs(angle))
            c, s_ = math.cos(t), math.sin(t)
            f = min(box_w / (box_w * c + box_h * s_),
                    box_h / (box_w * s_ + box_h * c))
            tw, th = max(1, int(box_w * f)), max(1, int(box_h * f))
        k = max(0, min(border, (min(tw, th) - 1) // 2))
        inner_w, inner_h = max(1, tw - 2 * k), max(1, th - 2 * k)
        if p.crop is not None:                  # Grid with Crop: fill it
            iw, ih = inner_w, inner_h
        elif k == 0 and not angle:              # nothing to adapt
            iw, ih = tw, th
        else:                                   # whole photo inside
            r = p.ow / float(p.oh)
            iw = min(inner_w, inner_h * r)
            ih = iw / r
            if ih > inner_h:
                ih = inner_h
                iw = ih * r
            iw, ih = max(1, int(round(iw))), max(1, int(round(ih)))
        p.k, p.iw, p.ih = k, iw, ih
        p.tw, p.th = iw + 2 * k, ih + 2 * k


# ---------------------------------------------------------------------------
# Shapes: fill an outline with photos
# ---------------------------------------------------------------------------

SHAPE_GRID = 1200                    # the shape is read at about this size


def shape_active(opt):
    return opt.get("shape_source", "off") != "off"


def uses_scatter(opt):
    if shape_active(opt):
        return (opt.get("shape_style") == "scatter" and
                opt.get("shape_source") != "path-line")
    return opt["arrangement"] == "scatter"


def shape_from_alpha(data, gw, gh, cell, ox, oy):
    """Turns a grey picture (0 to 255 per cell) into rows of runs."""
    table = bytes(255 if v > 127 else 0 for v in range(256))
    mask = bytearray(data.translate(table))
    soft = bytearray(data)                   # keeps the smooth edge for Cut
    rows = []
    for y in range(gh):
        line = bytes(mask[y * gw:(y + 1) * gw])
        rows.append([(m.start(), m.end())
                     for m in re.finditer(b"\xff+", line)])
    if not any(rows):
        raise LayoutError(_("The shape is empty: there is nothing selected, "
                          "or the layer is fully transparent."))
    blocks, start = [], 0
    for y in range(1, gh + 1):                 # equal rows form one block
        if y == gh or rows[y] != rows[start]:
            blocks.append((start, y, rows[start]))
            start = y
    return {"gw": gw, "gh": gh, "cell": cell, "ox": ox, "oy": oy,
            "rows": rows, "mask": soft, "blocks": blocks}


def _intersect(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo < hi:
            out.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


def _union(lists):
    items = sorted(run for runs in lists for run in runs)
    out = []
    for lo, hi in items:
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def shape_layout(photos, opt, shape, width, height, progress=None):
    """Justified rows of photos inside the shape. Returns the drawing info."""
    n = len(photos)
    scatter = uses_scatter(opt)
    cut = opt.get("shape_edge") == "cut"
    relax = [False]            # "Use all photos": the second, looser try
    spacing = 0 if scatter else opt["spacing"]
    margin = opt["margin"]
    rows, gh = shape["rows"], shape["gh"]
    filled = [i for i, r in enumerate(rows) if r]
    y0, y1 = filled[0], filled[-1] + 1
    x0 = min(r[0][0] for r in rows if r)
    x1 = max(r[-1][1] for r in rows if r)
    cs = min(max(1, width - 2 * margin) / float(x1 - x0),
             max(1, height - 2 * margin) / float(y1 - y0))
    ox = (width - (x1 - x0) * cs) / 2.0 - x0 * cs
    oy = (height - (y1 - y0) * cs) / 2.0 - y0 * cs
    top, bottom = oy + y0 * cs, oy + y1 * cs
    s = math.sqrt(1.0 + opt.get("overlap", 30) / 50.0) if scatter else 1.0
    inset_k = 0.0 if (cut or not scatter) else (s - 1.0) * 0.75

    def intervals(y, band, inset):
        r0 = int(math.floor((y - inset - oy) / cs + 1e-6))
        r1 = int(math.ceil((y + band + inset - oy) / cs - 1e-6)) - 1
        if cut or relax[0]:
            bands = [rows[r] for r in range(max(0, r0), min(gh - 1, r1) + 1)]
            runs = _union(bands)
            inset = 0
        else:
            if r0 < 0 or r1 >= gh:
                return []
            runs = rows[r0]
            for r in range(r0 + 1, r1 + 1):
                runs = _intersect(runs, rows[r])
                if not runs:
                    return []
        return [(ox + a * cs + inset, ox + b * cs - inset) for a, b in runs
                if (b - a) * cs > 2 * inset]

    def pick(pool, length, H, band):
        """Photos (positions in the pool) that fill 'length' best."""
        ratios = [p.ow / float(p.oh) for p in pool[:400 if relax[0] else 40]]
        base, total, first = None, 0.0, None
        for k in range(1, len(ratios) + 1):  # the next photos in a row
            total += ratios[k - 1]
            room = length - (k - 1) * spacing
            if room <= 0:
                break
            hk = room / total
            if hk < (0.5 if relax[0] else 0.75) * H:
                break
            if hk <= band:
                if base is None or abs(hk - H) < abs(base[1] - H):
                    base = (k, hk)
            else:
                first = (k, band)            # wide gap: use what there is
        if base is None:
            return (list(range(first[0])), first[1]) if first else None
        chosen = list(range(base[0]))
        reach = min(len(ratios), base[0] + 6)

        def height(items):
            room = length - (len(items) - 1) * spacing
            return room / sum(ratios[i] for i in items) if room > 0 else 0.0

        def cost(items):
            hk = height(items)
            low = 0.6 if relax[0] else 0.85
            return abs(hk - H) if low * H <= hk <= band else 1e18

        now = cost(chosen)
        for _i in range(8):                   # swap, add or drop one photo
            best_items, best_cost = None, now
            others = [j for j in range(reach) if j not in chosen]
            moves = [chosen + [j] for j in others]
            moves += [[c for c in chosen if c != i] for i in chosen if i]
            moves += [[j if c == i else c for c in chosen]
                      for i in chosen if i for j in others]
            for items in moves:
                if items and cost(items) < best_cost:
                    best_items, best_cost = items, cost(items)
            if best_items is None:
                break
            chosen, now = sorted(best_items), best_cost
        return chosen, height(chosen)

    def trial(order, H):
        band, inset = 1.1 * H, inset_k * H
        y, pool, placed = top, list(order), []
        while pool and y < bottom:
            row, row_h = [], 0.0
            for xa, xb in intervals(y, band, inset):
                if not pool:
                    break
                length = xb - xa
                if length < 1:
                    continue
                got = pick(pool, length, H, band)
                if got is None:
                    continue
                chosen, hk = got
                group = [pool[i] for i in chosen]
                for i in reversed(chosen):
                    del pool[i]
                total = sum(p.ow * hk / p.oh for p in group) + \
                    (len(group) - 1) * spacing
                x = xa + (length - total) / 2.0
                for p in group:
                    w = p.ow * hk / p.oh
                    row.append((p, x, w, hk))
                    x += w + spacing
                row_h = max(row_h, hk)
            if row:
                for p, x, w, hk in row:
                    placed.append((p, x, y + (row_h - hk) / 2.0, w, hk))
                y += row_h + spacing
            else:
                y += max(cs, H * 0.25)
        return placed if not pool else None

    area = sum((b - a) for r in rows for a, b in r) * cs * cs
    hi = math.sqrt(area / n) * 2.5
    lo = max(2.0, cs * 0.5)
    orders = []
    base = list(photos)
    if opt["seed"] != 1:
        random.Random(opt["seed"]).shuffle(base)
    orders.append(base)
    for extra in range(max(1, opt.get("effort", 2))):
        other = list(photos)
        random.Random(opt["seed"] * 31 + extra + 1).shuffle(other)
        orders.append(other)
    best, best_h = None, 0.0
    forced = False
    for attempt in (0, 1):
        if attempt:                          # nothing fitted: use all photos
            if not opt.get("use_all"):
                break
            relax[0], forced = True, True
            lo = 1.0
            best, best_h = None, 0.0
        for number, order in enumerate(orders):
            if best_h and best_h >= hi:
                break
            found, a, last_fail = None, hi, hi
            while a >= lo and found is None and a > best_h:
                found = trial(order, a)          # biggest size that fits all
                if found is None:
                    last_fail = a
                    a *= 0.85 if relax[0] else 0.94
            if found is None:
                continue
            for _i in range(4):                   # try a little bigger again
                mid = math.sqrt(a * last_fail)
                if last_fail <= a * 1.003:
                    break
                got = trial(order, mid)
                if got is None:
                    last_fail = mid
                else:
                    a, found = mid, got
            if a > best_h:
                best, best_h = found, a
            if progress:
                progress((number + 1.0) / len(orders))
        if best is not None:
            break
    if best is None:
        raise LayoutError(_("The shape is too small for this many photos. Use "
                          "a bigger canvas, fewer photos or a bigger shape, or "
                            "tick 'Use all photos' on the Shapes tab."))
    for p, x, y, w, h in best:
        p.x, p.y = int(round(x)), int(round(y))
        p.w, p.h = max(1, int(round(w))), max(1, int(round(h)))
        p.crop = None
    return {"cs": cs, "ox": ox, "oy": oy, "cut": cut, "forced": forced,
            "blocks": [
                (ox + ra * cs, oy + a * cs, (rb - ra) * cs, (b - a) * cs)
                for a, b, runs in shape["blocks"] for ra, rb in runs], "grid": shape}


def along_path(photos, opt, points, width, height):
    """Rows of photos of equal height along a path (1 to 3 rows)."""
    n = len(photos)
    spacing = opt["spacing"]
    keep = 1.0 - opt.get("overlap", 30) / 100.0
    follow = bool(opt.get("path_follow", True))
    border = max(0, opt.get("border", 0))
    rows = max(1, min(int(opt.get("path_rows", 1)), n))
    order = list(photos)
    mode = opt.get("path_order", "bottom")
    if mode == "bottom":
        order.reverse()                      # the bottom layer goes first
    elif mode == "random":
        random.Random(opt["seed"] * 7 + 3).shuffle(order)
    loose = opt.get("shape_style") == "scatter"
    spread = opt.get("path_spread", 50) / 100.0 if loose else 0.0
    turn_max = float(opt.get("scatter_rotation", 0)) if loose else 0.0
    rng = random.Random(opt["seed"] * 104729 + 11)
    ratio = {id(p): p.ow / float(p.oh) for p in order}
    lines = [order[r::rows] for r in range(rows)]     # zigzag along the path

    def depth(line):
        r = [ratio[id(p)] for p in line]
        return sum((r[i] + r[i + 1]) / 2.0 * keep
                   for i in range(len(r) - 1)) + (r[0] + r[-1]) / 2.0

    depths = [depth(line) for line in lines]
    xs, ys = [q[0] for q in points], [q[1] for q in points]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    cap = 0.5 * min(width, height)
    biggest = max(ratio.values())
    size, pitch_k = 0.0, 1.0 - 0.5 * (1.0 - keep)
    for _i in range(10):                      # photos stick out of the path
        half = (0.55 * math.hypot(biggest * size, size) + spread * size +
                (rows - 1) / 2.0 * (size * pitch_k + spacing))
        room_w = max(width * 0.1, width - 2 * (opt["margin"] + half))
        room_h = max(height * 0.1, height - 2 * (opt["margin"] + half))
        scale = min(room_w / bw if bw > 0 else 1e18,
                    room_h / bh if bh > 0 else 1e18)
        cum = [0.0]
        for a, b in zip(points, points[1:]):
            cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        total = cum[-1] * scale
        size = min([cap] + [(total - spacing * (len(line) - 1)) / d
                            for line, d in zip(lines, depths)])
        if size < 4:
            raise LayoutError(_("The path is too short for this many photos. "
                              "Use a longer path, a bigger canvas, fewer "
                                "photos or fewer rows."))
    ox = width / 2.0 - (min(xs) + bw / 2.0) * scale
    oy = height / 2.0 - (min(ys) + bh / 2.0) * scale

    def at(dist):                            # point and direction on the path
        dist = max(0.0, min(cum[-1], dist / scale))
        lo, hi = 0, len(cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if cum[mid] <= dist:
                lo = mid
            else:
                hi = mid
        a, b = points[lo], points[lo + 1]
        seg = max(1e-9, cum[lo + 1] - cum[lo])
        t = (dist - cum[lo]) / seg
        return (ox + (a[0] + (b[0] - a[0]) * t) * scale,
                oy + (a[1] + (b[1] - a[1]) * t) * scale,
                math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))

    for number, line in enumerate(lines):
        side_row = (number - (rows - 1) / 2.0) * (size * pitch_k + spacing)
        used = size * depths[number] + spacing * (len(line) - 1)
        dist = (total - used) / 2.0 + size * ratio[id(line[0])] / 2.0
        for i, p in enumerate(line):
            r = ratio[id(p)]
            cx, cy, angle = at(dist)
            a = math.radians(angle)
            side, along_jitter = side_row, 0.0
            if loose:
                side += rng.uniform(-1.0, 1.0) * spread * size
                along_jitter = rng.uniform(-1.0, 1.0) * 0.1 * size
            cx += -math.sin(a) * side + math.cos(a) * along_jitter
            cy += math.cos(a) * side + math.sin(a) * along_jitter
            if not follow:
                angle = 0.0
            else:
                while angle > 90:
                    angle -= 180
                while angle <= -90:
                    angle += 180
            tw, th = max(1, int(round(r * size))), max(1, int(round(size)))
            k = max(0, min(border, (min(tw, th) - 1) // 2))
            inner_w, inner_h = max(1, tw - 2 * k), max(1, th - 2 * k)
            iw = min(inner_w, inner_h * r)
            ih = iw / r
            iw, ih = max(1, int(round(iw))), max(1, int(round(ih)))
            if loose:
                angle += rng.uniform(-1.0, 1.0) * turn_max
            p.cx, p.cy, p.angle, p.turned, p.crop = cx, cy, angle, False, None
            p.k, p.iw, p.ih = k, iw, ih
            p.tw, p.th = iw + 2 * k, ih + 2 * k
            p.x, p.y = int(round(cx - p.tw / 2.0)), int(round(cy - p.th / 2.0))
            p.w, p.h = p.tw, p.th
            if i + 1 < len(line):
                dist += (r + ratio[id(line[i + 1])]) / 2.0 * size * keep + \
                    spacing
    photos[:] = order                        # later = on top
    line = [(ox + x * scale, oy + y * scale) for x, y in points]
    return {"line": line}


def apply_scatter(photos, opt, width, height):
    """Scattered prints: grow the boxes so they overlap, jitter and turn."""
    s = math.sqrt(1.0 + opt.get("overlap", 30) / 50.0)
    border = max(0, opt.get("border", 0))
    limit = float(opt.get("scatter_rotation", 0))
    outside = bool(opt.get("outside", False))
    margin = opt.get("margin", 0)
    rng = random.Random(opt["seed"] * 104729 + 5)
    jitter = min(0.3, 0.12 + (s - 1.0) * 0.4)
    for p in photos:
        gw, gh = p.w * s, p.h * s
        k = max(0, min(border, int((min(gw, gh) - 1) // 2)))
        inner_w, inner_h = max(1.0, gw - 2 * k), max(1.0, gh - 2 * k)
        r = p.ow / float(p.oh)
        iw = min(inner_w, inner_h * r)
        ih = iw / r
        iw, ih = max(1, int(round(iw))), max(1, int(round(ih)))
        tw, th = iw + 2 * k, ih + 2 * k
        angle = rng.uniform(-1.0, 1.0) * limit
        cx = p.x + p.w / 2.0 + rng.uniform(-1, 1) * jitter * p.w
        cy = p.y + p.h / 2.0 + rng.uniform(-1, 1) * jitter * p.h
        if not outside:
            t = math.radians(abs(angle))
            bw = tw * math.cos(t) + th * math.sin(t)
            bh = tw * math.sin(t) + th * math.cos(t)
            lo_x, hi_x = margin + bw / 2.0, width - margin - bw / 2.0
            lo_y, hi_y = margin + bh / 2.0, height - margin - bh / 2.0
            cx = width / 2.0 if lo_x > hi_x else min(max(cx, lo_x), hi_x)
            cy = height / 2.0 if lo_y > hi_y else min(max(cy, lo_y), hi_y)
        p.cx, p.cy, p.angle = cx, cy, angle
        p.k, p.iw, p.ih, p.tw, p.th = k, iw, ih, tw, th
        p.turned = False
        p.x, p.y = int(round(cx - tw / 2.0)), int(round(cy - th / 2.0))
        p.w, p.h = tw, th
    # Stacking order: random, favourites on top (later = on top).
    order = [p for p in photos if not p.favourite]
    rng.shuffle(order)
    photos[:] = order + [p for p in photos if p.favourite]


def clip_area(poly, width, height):
    """Area of a polygon inside the canvas rectangle."""
    for edge in range(4):
        out, count = [], len(poly)
        for i in range(count):
            a, b = poly[i], poly[(i + 1) % count]
            if edge == 0:
                da, db = a[0], b[0]
            elif edge == 1:
                da, db = width - a[0], width - b[0]
            elif edge == 2:
                da, db = a[1], b[1]
            else:
                da, db = height - a[1], height - b[1]
            if da >= 0:
                out.append(a)
            if (da >= 0) != (db >= 0):
                t = da / (da - db)
                out.append((a[0] + t * (b[0] - a[0]),
                            a[1] + t * (b[1] - a[1])))
        poly = out
        if not poly:
            return 0.0
    area = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def diamond_cells(size, angle, width, height, whole):
    """The cells of a square grid turned by 'angle', that show on the canvas.

    Returns {(i, j): visible share of the cell}."""
    ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    vx, vy = -uy, ux
    mx, my = width / 2.0, height / 2.0
    ii = [((x - mx) * ux + (y - my) * uy) / size
          for x in (0, width) for y in (0, height)]
    jj = [((x - mx) * vx + (y - my) * vy) / size
          for x in (0, width) for y in (0, height)]
    cells = {}
    for i in range(int(math.floor(min(ii))) - 1, int(math.ceil(max(ii))) + 2):
        for j in range(int(math.floor(min(jj))) - 1,
                       int(math.ceil(max(jj))) + 2):
            cx = mx + size * (i * ux + j * vx)
            cy = my + size * (i * uy + j * vy)
            poly = [(cx + size / 2.0 * (a * ux + b * vx),
                     cy + size / 2.0 * (a * uy + b * vy))
                    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            if whole:                    # every corner on the canvas
                if all(-0.5 <= x <= width + 0.5 and -0.5 <= y <= height + 0.5
                       for x, y in poly):
                    cells[(i, j)] = 1.0
                continue
            share = clip_area(poly, width, height) / (size * size)
            if share >= 0.06:
                cells[(i, j)] = min(1.0, share)
    return cells


def diamonds(photos, opt):
    """The diagonal collage: a turned grid of squares, some cells joined.

    Every photo gets one piece; the pieces at the edge are cut by the
    canvas. Sets the geometry on each photo and returns (w, h, None)."""
    count = len(photos)
    width, height = opt["width"], opt["height"]
    if opt["mode"] == "auto-canvas":
        area = sum(p.ow * p.oh for p in photos) * (opt["resize"] / 100.0) ** 2
        aspect = width / float(height)
        width = int(min(MAX_SIDE, max(100, math.sqrt(area * aspect))))
        height = int(min(MAX_SIDE, max(100, area / float(width))))
    angle = min(70, max(20, opt.get("diamond_angle", 45)))
    whole = opt.get("diamond_edges") == "whole"
    spread = abs(math.cos(math.radians(angle))) + \
        abs(math.sin(math.radians(angle)))
    if opt.get("diamond_size", 0) > 0:
        size = width / float(opt["diamond_size"] * spread)
        cells = diamond_cells(size, angle, width, height, whole)
        if len(cells) < count:
            raise LayoutError(
                _("That many diamonds do not fit: %d cells for %d photos. Use "
                  "a bigger 'Diamonds across' number, or Auto.") %
                (len(cells), count))
    else:
        wanted = count + int(count * opt.get("diamond_big", 15) / 100.0)
        guess = math.sqrt(width * height / float(wanted))
        low, high = guess * 0.6, guess * 1.6
        while len(diamond_cells(low, angle, width, height, whole)) < wanted:
            low *= 0.7
            if low < 4:
                raise LayoutError(_("Too many photos for this canvas."))
        while len(diamond_cells(high, angle, width, height, whole)) >= wanted:
            high *= 1.5
        for _i in range(25):
            mid = (low + high) / 2.0
            if len(diamond_cells(mid, angle, width, height, whole)) >= wanted:
                low = mid
            else:
                high = mid
        size = low
        cells = diamond_cells(size, angle, width, height, whole)

    # Join cells until there are exactly as many pieces as photos.
    blocks = None
    for attempt in range(30):
        rng = random.Random(opt["seed"] * 7919 + 101 + attempt)
        order = sorted(cells)
        rng.shuffle(order)
        free, blocks = set(cells), []
        need = len(cells) - count
        for i, j in order[:]:            # a few 2 x 2 pieces first
            if need < 6:
                break
            square = [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)]
            if all(c in free for c in square):
                free -= set(square)
                blocks.append((i, j, i + 1, j + 1))
                need -= 3
        for i, j in order:               # then pairs
            if need <= 0:
                break
            if (i, j) not in free:
                continue
            steps = [(1, 0), (0, 1), (-1, 0), (0, -1)]
            rng.shuffle(steps)
            for di, dj in steps:
                other = (i + di, j + dj)
                if other in free:
                    free -= {(i, j), other}
                    blocks.append((min(i, other[0]), min(j, other[1]),
                                   max(i, other[0]), max(j, other[1])))
                    need -= 1
                    break
        if need <= 0:
            blocks += [(i, j, i, j) for i, j in free]
            break
        blocks = None
    if blocks is None:
        raise LayoutError(_("The diamonds could not be joined up to match "
                          "the number of photos. Try fewer big diamonds."))

    ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    vx, vy = -uy, ux
    mx, my = width / 2.0, height / 2.0
    gap = opt.get("spacing", 0)
    pieces = []
    for i0, j0, i1, j1 in blocks:
        ci, cj = (i0 + i1) / 2.0, (j0 + j1) / 2.0
        cx, cy = mx + size * (ci * ux + cj * vx), my + \
            size * (ci * uy + cj * vy)
        hu = (i1 - i0 + 1) * size / 2.0 - gap / 2.0
        hv = (j1 - j0 + 1) * size / 2.0 - gap / 2.0
        share = sum(cells[(i, j)] for i in range(i0, i1 + 1)
                    for j in range(j0, j1 + 1)) / \
            float((i1 - i0 + 1) * (j1 - j0 + 1))
        pieces.append((hu * hv * share, cx, cy, max(hu, 2.0), max(hv, 2.0),
                       (i1 - i0 + 1) * (j1 - j0 + 1)))
    # Favourites get the biggest, best visible pieces.
    pieces.sort(key=lambda piece: -piece[0])
    rng = random.Random(opt["seed"] * 31 + 5)
    favourites = [p for p in photos if p.favourite]
    others = [p for p in photos if not p.favourite]
    rng.shuffle(others)
    queue = favourites + others
    border = max(0, opt.get("border", 0))
    for photo, (score, cx, cy, hu, hv, cellcount) in zip(queue, pieces):
        k = max(0, min(border, int(min(hu, hv)) - 2))

        def corners(a, b):
            return [(cx + sa * a * ux + sb * b * vx,
                     cy + sa * a * uy + sb * b * vy)
                    for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        photo.poly = corners(hu, hv)
        photo.inner = corners(hu - k, hv - k)
        xs = [x for x, y in photo.inner]
        ys = [y for x, y in photo.inner]
        photo.x, photo.y = int(math.floor(min(xs))), int(math.floor(min(ys)))
        photo.iw = int(math.ceil(max(xs))) - photo.x
        photo.ih = int(math.ceil(max(ys))) - photo.y
        photo.k = k
        photo.w, photo.h = photo.iw, photo.ih
        photo.tw, photo.th = photo.iw + 2 * k, photo.ih + 2 * k
        photo.cx, photo.cy = cx, cy
        photo.angle, photo.crop, photo.turned = 0.0, None, False
    return width, height, None


def solve(photos, opt, progress=None):
    """Compute the layout. Returns a dictionary describing the result."""
    if not photos:
        raise LayoutError(_("There are no photo layers to arrange."))
    relaxed = False
    scatter = uses_scatter(opt)
    shape = opt.get("shape")
    shape_info = None
    path_info = None
    base = opt
    if scatter and not shape:
        s = math.sqrt(1.0 + opt.get("overlap", 30) / 50.0)
        base = dict(opt, arrangement="mosaic", spacing=0,
                    resize=max(1, opt["resize"] / s))
    for p in photos:
        p.pad = 0 if scatter else max(0, opt.get("border", 0))
    if opt.get("path"):
        width, height, hole = opt["width"], opt["height"], None
        path_info = along_path(photos, opt, opt["path"], width, height)
    elif shape:
        width, height, hole = opt["width"], opt["height"], None
        shape_info = shape_layout(photos, opt, shape, width, height, progress)
    elif opt["arrangement"] == "grid":
        width, height, hole = grid(photos, opt)
    elif opt["arrangement"] == "diamonds":
        width, height, hole = diamonds(photos, opt)
    else:
        # If a layout cannot be made, try again with more even photo sizes.
        attempts = [{}, {"balance": max(60, opt["balance"]), "contrast": 200},
                    {"balance": 100, "contrast": 150, "max_bands": 2},
                    {"balance": 100, "contrast": 150, "max_bands": 1}]
        growth = ((1.0, 1.3, 1.7, 2.3, 3.2, 5.0, 8.0)
                  if opt["mode"] == "auto-canvas" else (1.0,))
        for number, changes in enumerate(attempts):
            try:
                for grow in growth:       # Auto canvas: a bigger canvas first
                    try:
                        width, height, hole = mosaic(
                            photos, dict(base, grow=grow, **changes), progress)
                        break
                    except LayoutError:
                        if grow == growth[-1]:
                            raise
                break
            except LayoutError:
                if number == len(attempts) - 1:
                    raise
        relaxed = number > 0
    if path_info:
        pass
    elif scatter:
        apply_scatter(photos, opt, width, height)
    elif opt["arrangement"] == "diamonds":
        pass
    else:
        apply_style(photos, opt)
    if progress:
        progress(1.0)
    ratios = [(p.crop[0] if p.crop else p.w) / float(p.ow) for p in photos]
    return {
        "width": width, "height": height, "hole": hole,
        "arrangement": opt["arrangement"], "relaxed": relaxed,
        "shape": shape_info, "path": path_info,
        "seed": opt["seed"], "shadow": bool(opt.get("shadow", False)),
        "radius": opt.get("corner_radius", 0) if opt.get("rounded") else 0,
        "border": opt.get("border", 0),
        "min_percent": min(ratios) * 100, "max_percent": max(ratios) * 100,
        "fill": (100.0 if opt["arrangement"] == "diamonds" else
                 sum(p.w * p.h for p in photos) * 100.0 / (width * height)),
        "smallest": min(min(p.w, p.h) for p in photos),
    }


# ---------------------------------------------------------------------------
# GIMP side
# ---------------------------------------------------------------------------

def collect_layers(layers, include_hidden):
    """All pixel layers, looking inside layer groups."""
    found = []
    for layer in layers:
        if not include_hidden and not layer.get_visible():
            continue
        if layer.is_group():
            found += collect_layers(layer.get_children(), include_hidden)
        else:
            found.append(layer)
    return found


def census_note(image, used, shape_used=False):
    """The line for the previews: how many layers become photos."""
    every = len(collect_layers(image.get_layers(), True))
    used = len(used)
    if used == every:
        return _("Photos used: all %d layers") % every
    extra = []
    if shape_used:
        extra.append(_("1 used as the shape"))
    rest = every - used - (1 if shape_used else 0)
    if rest > 0:
        extra.append(_("%d hidden") % rest)
    return _("Photos used: %d of %d layers%s") % (
        used, every, " (%s)" % ", ".join(extra) if extra else "")


def canvas_size(preset, orientation, dpi):
    if preset in PAPER_MM:
        w, h = (int(round(mm / 25.4 * dpi)) for mm in PAPER_MM[preset])
    elif preset in SCREEN_PX:
        w, h = SCREEN_PX[preset]
    else:
        return None
    if orientation == "landscape":
        w, h = h, w
    return min(w, MAX_SIDE), min(h, MAX_SIDE)


def read_options(config):
    names = {
        "mode": "sizing-mode", "arrangement": "arrangement",
        "resize": "resize-percent", "balance": "balance",
        "contrast": "centre-contrast", "grid_fit": "grid-fit",
        "grid_shape": "grid-shape",
        "spacing": "spacing", "margin": "margin",
        "hole": "frame-opening", "fav_size": "favourite-size",
        "fav_position": "favourite-position", "effort": "effort",
        "seed": "seed", "width": "canvas-width", "height": "canvas-height",
        "tilt_mode": "tilt-mode", "tilt_angle": "tilt-angle",
        "tilt_random": "tilt-random", "rounded": "rounded-corners",
        "corner_radius": "corner-radius", "border": "border-width",
        "shadow": "shadow", "pages_mode": "pages-mode",
        "per_page": "photos-per-page", "page_count": "page-count",
        "pages_order": "page-order", "overlap": "scatter-overlap",
        "scatter_rotation": "scatter-rotation", "outside": "scatter-outside",
        "shape_source": "shape-source", "shape_style": "fill-style",
        "shape_edge": "shape-edge", "path_order": "path-order",
        "path_follow": "path-follow", "path_spread": "path-spread",
        "path_rows": "path-rows", "use_all": "use-all",
        "diamond_size": "diamond-size", "diamond_big": "diamond-big",
        "diamond_edges": "diamond-edges", "diamond_angle": "diamond-angle",
    }
    opt = {key: config.get_property(prop) for key, prop in names.items()}
    size = canvas_size(config.get_property("preset"),
                       config.get_property("orientation"),
                       config.get_property("dpi"))
    if size:
        opt["width"], opt["height"] = size
    return opt


def interpolation_type(nick):
    return {
        "none": Gimp.InterpolationType.NONE,
        "linear": Gimp.InterpolationType.LINEAR,
        "cubic": Gimp.InterpolationType.CUBIC,
        "nohalo": Gimp.InterpolationType.NOHALO,
        "lohalo": Gimp.InterpolationType.LOHALO,
    }[nick]


def add_background(image, color):
    layer = Gimp.Layer.new(
        image, "Background", image.get_width(), image.get_height(),
        Gimp.ImageType.RGBA_IMAGE, 100.0, Gimp.LayerMode.NORMAL)
    image.insert_layer(layer, None, len(image.get_layers()))
    Gimp.context_set_foreground(color)
    layer.fill(Gimp.FillType.FOREGROUND)
    return layer


def round_corners(image, layer, x, y, width, height, radius):
    """Make the corners of 'layer' transparent (the layer must have alpha)."""
    image.select_round_rectangle(Gimp.ChannelOps.REPLACE, x, y, width, height,
                                 radius, radius)
    mask = layer.create_mask(Gimp.AddMaskType.SELECTION)
    layer.add_mask(mask)
    layer.remove_mask(Gimp.MaskApplyMode.APPLY)
    Gimp.Selection.none(image)


def _grey_cells(buffer, x, y, w, h, fmt):
    """Reads a region as one grey byte per cell, at most SHAPE_GRID wide."""
    scale = min(1.0, SHAPE_GRID / float(max(w, h)))
    rect = Gegl.Rectangle.new(x, y, w, h)
    if scale < 1.0:                         # quick way: GEGL scales for us
        try:
            try:
                data = bytes(buffer.get(rect, scale, fmt,
                                        Gegl.AbyssPolicy.NONE))
            except TypeError:
                data = bytes(buffer.get(rect, scale, None,
                                        Gegl.AbyssPolicy.NONE))
            ew, eh = w * scale, h * scale
            for gw in range(int(ew) - 2, int(ew) + 4):
                for gh in range(int(eh) - 2, int(eh) + 4):
                    if gw > 0 and gh > 0 and gw * gh == len(data):
                        return data, gw, gh, 1.0 / scale
        except Exception:
            pass
    # Safe way: read everything and thin it out here.
    try:
        data = bytes(buffer.get(rect, 1.0, fmt, Gegl.AbyssPolicy.NONE))
    except TypeError:
        data = bytes(buffer.get(rect, 1.0, None, Gegl.AbyssPolicy.NONE))
    if len(data) % (w * h):
        raise LayoutError(
            _("The shape could not be read. Try a smaller image."))
    bpp = len(data) // (w * h)
    index = 3 if (bpp == 4 and fmt == "A u8") else 0
    if bpp not in (1, 4):
        raise LayoutError(_("The shape could not be read (unusual image "
                          "format). Convert the image to 8 bit and try again."))
    step = max(1, int(math.ceil(max(w, h) / float(SHAPE_GRID))))
    out = bytearray()
    gw = len(range(0, w, step))
    for row in range(0, h, step):
        line = data[row * w * bpp:(row + 1) * w * bpp]
        out += line[index::bpp][::step]
    return bytes(out), gw, len(range(0, h, step)), float(step)


def shape_layer_of(image):
    """The top layer of the stack, which holds the shape."""
    layers = image.get_layers()
    if not layers:
        raise LayoutError(_("The image has no layers."))
    return layers[0]


def _selection_cells(image):
    """The current selection as grey cells, through a temporary layer."""
    result = Gimp.Selection.bounds(
        image)      # (ok, non_empty, x1, y1, x2, y2)
    x1, y1, x2, y2 = (int(v) for v in tuple(result)[-4:])
    w, h = x2 - x1, y2 - y1
    if w < 1 or h < 1:
        raise LayoutError(_("The selection is empty."))
    temp = Gimp.Layer.new(image, "shape temp", w, h,
                          Gimp.ImageType.RGBA_IMAGE, 100.0,
                          Gimp.LayerMode.NORMAL)
    image.insert_layer(temp, None, 0)
    try:
        temp.set_offsets(x1, y1)
        temp.fill(Gimp.FillType.TRANSPARENT)
        Gimp.context_set_foreground(Gegl.Color.new("white"))
        temp.edit_fill(Gimp.FillType.FOREGROUND)       # only inside selection
        data, gw, gh, cell = _grey_cells(temp.get_buffer(), 0, 0, w, h,
                                         "A u8")
    finally:
        image.remove_layer(temp)
    return shape_from_alpha(data, gw, gh, cell, x1, y1)


def read_shape(image, source):
    """The shape as a grid of cells, from the selection, a path or a layer."""
    if source == "selection":
        if Gimp.Selection.is_empty(image):
            raise LayoutError(_("Fill a shape: there is no selection. Make a "
                              "selection first, or choose another source."))
        return _selection_cells(image)
    if source == "path":
        paths = image.get_selected_paths() or []
        if not paths:
            paths = [p for p in image.get_paths() if p.get_visible()]
        if not paths:
            raise LayoutError(_("Fill a shape: no path found. Draw a path or "
                              "choose another source."))
        keep = None if Gimp.Selection.is_empty(image) else \
            Gimp.Selection.save(image)
        try:
            image.select_item(Gimp.ChannelOps.REPLACE, paths[0])
            if Gimp.Selection.is_empty(image):
                raise LayoutError(_("The path has no inside to fill."))
            return _selection_cells(image)
        finally:
            if keep is None:
                Gimp.Selection.none(image)
            else:
                image.select_item(Gimp.ChannelOps.REPLACE, keep)
                image.remove_channel(keep)
    layer = shape_layer_of(image)
    if layer.is_group() or not layer.has_alpha():
        raise LayoutError(
            _("The top layer must be the shape: a normal layer with "
              "transparency. Put it last in the stack (at the top), or choose "
              "another source."))
    ok, lx, ly = layer.get_offsets()
    data, gw, gh, cell = _grey_cells(layer.get_buffer(), 0, 0,
                                     layer.get_width(), layer.get_height(),
                                     "A u8")
    if min(data) > 250:
        raise LayoutError(
            _("The top layer is fully opaque, so it has no shape. The shape "
              "needs transparent areas: the photos fill the opaque part."))
    return shape_from_alpha(data, gw, gh, cell, lx, ly)


def read_path(image):
    """The longest stroke of the selected (or first visible) path."""
    paths = image.get_selected_paths() or []
    if not paths:
        paths = [p for p in image.get_paths() if p.get_visible()]
    if not paths:
        raise LayoutError(_("Photos along a path: no path found. Draw a path "
                          "(first point = where the photos start)."))
    path = paths[0]
    strokes = path.get_strokes()
    if isinstance(strokes, tuple) and strokes and \
            isinstance(strokes[0], (list, tuple)):
        strokes = strokes[0]
    best = []
    for stroke in strokes:
        got = path.stroke_interpolate(stroke, 1.0)
        coords = got
        if isinstance(got, tuple) and got and \
                isinstance(got[0], (list, tuple)):
            coords = got[0]
        coords = [float(v) for v in coords]
        points = []
        for x, y in zip(coords[0::2], coords[1::2]):
            if not points or abs(points[-1][0] - x) + \
                    abs(points[-1][1] - y) > 0.5:
                points.append((x, y))
        if len(points) > len(best):
            best = points
    if len(best) < 2:
        raise LayoutError(_("The path is too short: it needs at least two "
                          "points."))
    return best


def _mask_layer_from_source(source, image, kind):
    """The shape at full resolution as a layer of the new image.

    Returns (layer, x, y) in the source image's pixels, or None."""
    if kind == "layer":
        top = shape_layer_of(source)
        got = Gimp.Layer.new_from_drawable(top, image)
        ok, lx, ly = top.get_offsets()
        image.insert_layer(got, None, 0)
        return got, lx, ly
    keep = None
    if kind == "path":
        paths = source.get_selected_paths() or []
        if not paths:
            paths = [p for p in source.get_paths() if p.get_visible()]
        if not paths:
            return None
        keep = None if Gimp.Selection.is_empty(source) else \
            Gimp.Selection.save(source)
        source.select_item(Gimp.ChannelOps.REPLACE, paths[0])
    try:
        result = Gimp.Selection.bounds(source)
        x1, y1, x2, y2 = (int(v) for v in tuple(result)[-4:])
        w, h = x2 - x1, y2 - y1
        if w < 1 or h < 1:
            return None
        temp = Gimp.Layer.new(source, "shape temp", w, h,
                              Gimp.ImageType.RGBA_IMAGE, 100.0,
                              Gimp.LayerMode.NORMAL)
        source.insert_layer(temp, None, 0)
        try:
            temp.set_offsets(x1, y1)
            temp.fill(Gimp.FillType.TRANSPARENT)
            Gimp.context_set_foreground(Gegl.Color.new("white"))
            temp.edit_fill(Gimp.FillType.FOREGROUND)   # keeps the soft edge
            got = Gimp.Layer.new_from_drawable(temp, image)
        finally:
            source.remove_layer(temp)
        image.insert_layer(got, None, 0)
        return got, x1, y1
    finally:
        if kind == "path":
            if keep is None:
                Gimp.Selection.none(source)
            else:
                source.select_item(Gimp.ChannelOps.REPLACE, keep)
                source.remove_channel(keep)


def clip_to_shape(image, info, source=None):
    """Cut everything outside the shape away (Edge: Cut to shape).

    The cut follows the original selection, path or layer at full size, so
    the edge is smooth. The small layout grid is only a fallback."""
    grid = info["grid"]
    gw, gh, cs = grid["gw"], grid["gh"], info["cs"]
    Gimp.context_set_feather(False)
    done = False
    kind = grid.get("kind")
    if source is not None and kind in ("selection", "path", "layer"):
        try:
            got = _mask_layer_from_source(source, image, kind)
            if got is not None:
                layer, sx, sy = got
                f = cs / float(grid["cell"])
                try:
                    Gimp.context_set_interpolation(
                        Gimp.InterpolationType.CUBIC)
                    new_w = max(1, int(round(layer.get_width() * f)))
                    new_h = max(1, int(round(layer.get_height() * f)))
                    if (new_w, new_h) != (layer.get_width(),
                                          layer.get_height()):
                        layer.scale(new_w, new_h, False)
                    layer.set_offsets(
                        int(round(info["ox"] + (sx - grid["ox"]) * f)),
                        int(round(info["oy"] + (sy - grid["oy"]) * f)))
                    image.select_item(Gimp.ChannelOps.REPLACE, layer)
                    done = True
                finally:
                    image.remove_layer(layer)
        except Exception:
            done = False
    if not done:
        try:
            layer = Gimp.Layer.new(image, "shape", gw, gh,
                                   Gimp.ImageType.RGBA_IMAGE, 100,
                                   Gimp.LayerMode.NORMAL)
            image.insert_layer(layer, None, 0)
            pixels = bytearray(b"\xff" * (gw * gh * 4))
            pixels[3::4] = bytes(grid["mask"])
            buffer = layer.get_buffer()
            buffer.set(Gegl.Rectangle.new(0, 0, gw, gh), "R'G'B'A u8",
                       bytes(pixels))
            buffer.flush()
            layer.update(0, 0, gw, gh)
            Gimp.context_set_interpolation(Gimp.InterpolationType.CUBIC)
            layer.scale(int(round(gw * cs)), int(round(gh * cs)), False)
            layer.set_offsets(int(round(info["ox"])), int(round(info["oy"])))
            image.select_item(Gimp.ChannelOps.REPLACE, layer)
            image.remove_layer(layer)
        except Exception:                    # blocky but always works
            first = True
            for x, y, w, h in info["blocks"]:
                image.select_rectangle(
                    Gimp.ChannelOps.REPLACE if first else Gimp.ChannelOps.ADD,
                    int(x), int(y), int(math.ceil(w)), int(math.ceil(h)))
                first = False
    Gimp.Selection.invert(image)
    for layer in image.get_layers():
        if not layer.has_alpha():
            layer.add_alpha()
        layer.edit_clear()
    Gimp.Selection.none(image)


def read_style(config):
    return {
        "border_color": config.get_property("border-color"),
        "border_fill": config.get_property("border-fill"),
        "gradient_shape": config.get_property("gradient-shape"),
        "stamp": config.get_property("stamp-edge"),
        "diamond_crop": config.get_property("diamond-crop"),
        "rounded": config.get_property("rounded-corners"),
        "radius": config.get_property("corner-radius") / 100.0,
        "shadow": config.get_property("shadow"),
        "shadow_color": config.get_property("shadow-color"),
        "shadow_separate": config.get_property("shadow-separate"),
        "opacity": config.get_property("shadow-opacity"),
        "angle": config.get_property("shadow-angle"),
        "distance": config.get_property("shadow-distance"),
        "softness": config.get_property("shadow-softness"),
    }


def needs_style(photo, style):
    return bool(photo.k or photo.angle or style["rounded"] or
                style["shadow"])


def has_cutout(layer):
    """True when the photo has clearly transparent parts (a shaped photo)."""
    try:
        got = tuple(layer.histogram(Gimp.HistogramChannel.ALPHA, 0.0, 0.02))
        pixels, count = float(got[-3]), float(got[-2])
        return pixels > 0 and count / pixels > 0.005
    except Exception:
        return False


GRADIENT_SHAPES = {
    "linear": "LINEAR", "bilinear": "BILINEAR", "radial": "RADIAL",
    "square": "SQUARE", "conical-sym": "CONICAL_SYMMETRIC",
    "conical-asym": "CONICAL_ASYMMETRIC",
    "burst-angular": "SHAPEBURST_ANGULAR",
    "burst-spherical": "SHAPEBURST_SPHERICAL",
    "burst-dimpled": "SHAPEBURST_DIMPLED",
    "spiral-cw": "SPIRAL_CLOCKWISE", "spiral-ccw": "SPIRAL_ANTICLOCKWISE",
}
GRADIENT_LABELS = [
    ("linear", _("Linear")), ("bilinear", _("Bi-linear")), ("radial", _("Radial")),
    ("square", _("Square")), ("conical-sym", _("Conical (symmetric)")),
    ("conical-asym", _("Conical (asymmetric)")),
    ("burst-angular", _("Shaped burst (angular)")),
    ("burst-spherical", _("Shaped burst (spherical)")),
    ("burst-dimpled", _("Shaped burst (dimpled)")),
    ("spiral-cw", _("Spiral (clockwise)")),
    ("spiral-ccw", _("Spiral (anticlockwise)")),
]


def fill_frame(frame, style, width, height):
    """Fill a border layer (or the selection in it) with colour or gradient."""
    if style["border_fill"] == "gradient":
        try:
            name = GRADIENT_SHAPES.get(style.get("gradient_shape"),
                                       "LINEAR")
            kind = getattr(Gimp.GradientType, name, Gimp.GradientType.LINEAR)
            if name in ("LINEAR", "BILINEAR"):   # diagonal, top left to
                x1, y1 = 0.0, 0.0                # bottom right
            else:                                # from the middle outwards
                x1, y1 = width / 2.0, height / 2.0
            frame.edit_gradient_fill(kind, 0.0, False, 1, 0.0, True, x1, y1,
                                     float(width), float(height))
            return
        except Exception:
            pass                         # the plain colour is the fallback
    Gimp.context_set_foreground(style["border_color"])
    frame.edit_fill(Gimp.FillType.FOREGROUND)


def blur_frame(image, layer, width, height, left, top, k, shaped):
    """A blurred, slightly enlarged copy of the photo, to use as its border."""
    frame = Gimp.Layer.new_from_drawable(layer, image)
    image.insert_layer(frame, None, image.get_item_position(layer) + 1)
    frame.scale(width, height, False)
    frame.set_offsets(left, top)
    sp_blur(frame, max(3.0, 0.6 * k))
    if shaped:                           # make the soft edge solid again
        try:
            frame.curves_spline(Gimp.HistogramChannel.ALPHA,
                                [0.0, 0.0, 0.003, 1.0, 1.0, 1.0])
        except Exception:
            pass
    frame.set_name("Border")
    return frame


def stamp_spots(left, top, width, height, radius, outer):
    """Centres of the holes, on the outline of the (rounded) rectangle."""
    pitch = 3.0 * radius
    corner = min(float(outer), width / 2.0, height / 2.0)
    if corner < 2:                       # sharp corners: a hole on each one
        spots = []
        across = max(1, int(round(width / pitch)))
        for i in range(across + 1):
            x = left + i * width / float(across)
            spots += [(x, top), (x, top + height)]
        down = max(1, int(round(height / pitch)))
        for j in range(1, down):
            y = top + j * height / float(down)
            spots += [(left, y), (left + width, y)]
        return spots
    # Rounded corners: the holes follow the straight sides and the curves.
    r = corner
    parts = []                           # (length, point at distance d)
    corners = ((left + width - r, top + r, -90), (left + width - r,
               top + height - r, 0), (left + r, top + height - r, 90),
               (left + r, top + r, 180))
    straight = ((width - 2 * r, (left + r, top), (1, 0)),
                (height - 2 * r, (left + width, top + r), (0, 1)),
                (width - 2 * r, (left + width - r, top + height), (-1, 0)),
                (height - 2 * r, (left, top + height - r), (0, -1)))
    for number in range(4):
        length, start, direction = straight[number]
        parts.append((length, lambda d, st=start, di=direction:
                      (st[0] + di[0] * d, st[1] + di[1] * d)))
        cx, cy, begin = corners[number]
        parts.append((math.pi * r / 2.0, lambda d, cx=cx, cy=cy, b=begin:
                      (cx + r * math.cos(math.radians(b) + d / r),
                       cy + r * math.sin(math.radians(b) + d / r))))
    total = sum(length for length, _ in parts)
    count = max(4, int(round(total / pitch)))
    spots = []
    for i in range(count):
        at = i * total / float(count)
        for length, point in parts:
            if at <= length:
                spots.append(point(max(0.0, at)))
                break
            at -= length
    return spots


def stamp_polygon_spots(points, radius):
    """Centres of the holes along a polygon, one on every corner."""
    pitch = 3.0 * radius
    spots = []
    for i, (x1, y1) in enumerate(points):
        x2, y2 = points[(i + 1) % len(points)]
        count = max(1, int(round(math.hypot(x2 - x1, y2 - y1) / pitch)))
        for j in range(count):
            t = j / float(count)
            spots.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
    return spots


def stamp_holes(image, frame, left, top, width, height, k, level, outer=0,
                polygon=None):
    """Postage stamp perforation: half round holes along the outer edge.

    Low levels give big, few holes; high levels small, many. The size follows
    the border width, and a hole goes at most 85% into the border."""
    radius = k * (0.85 - 0.65 * (level - 1) / 99.0)
    if radius < 2.0:
        return
    Gimp.context_set_antialias(True)
    Gimp.context_set_feather(False)
    first = True
    if polygon:                          # a diamond: along its outline
        spots = stamp_polygon_spots(polygon, radius)
    else:
        spots = stamp_spots(left, top, width, height, radius, outer)
    for x, y in spots:
        image.select_ellipse(
            Gimp.ChannelOps.REPLACE if first else Gimp.ChannelOps.ADD,
            x - radius, y - radius, 2 * radius, 2 * radius)
        first = False
    frame.edit_clear()
    Gimp.Selection.none(image)


def add_border(image, layer, style, left, top, tile_w, tile_h, in_w, in_h,
               k, outer, shaped, outline=None):
    """A border layer under 'layer', merged with it. Returns the tile."""
    frame, blank = None, True
    if style["border_fill"] == "blur":
        try:
            frame = blur_frame(image, layer, tile_w, tile_h, left, top,
                               k, shaped)
            blank = False
        except Exception:
            frame, blank = None, True
    if frame is None:
        frame = Gimp.Layer.new(image, "Border", tile_w, tile_h,
                               Gimp.ImageType.RGBA_IMAGE, 100.0,
                               Gimp.LayerMode.NORMAL)
        image.insert_layer(frame, None,
                           image.get_item_position(layer) + 1)
        frame.set_offsets(left, top)
        frame.fill(Gimp.FillType.TRANSPARENT)
    done = False
    if shaped:                       # a shaped photo: the border follows
        try:                         # its outline, not the rectangle
            if outline:                  # exact corners, like a true diamond
                select_polygon(image, outline)
            else:
                image.select_item(Gimp.ChannelOps.REPLACE, layer)
                Gimp.Selection.grow(image, k)
            if blank:
                fill_frame(frame, style, tile_w, tile_h)
            else:
                Gimp.Selection.invert(image)
                frame.edit_clear()
            done = True
        except Exception:
            done = False
        Gimp.Selection.none(image)
        if done and outline and style.get("stamp", 0) > 0:
            try:
                stamp_holes(image, frame, left, top, tile_w, tile_h, k,
                            style["stamp"], 0, outline)
            except Exception:
                Gimp.Selection.none(image)
    if not done:
        if blank:
            fill_frame(frame, style, tile_w, tile_h)
        if outer > 0:
            round_corners(image, frame, left, top, tile_w, tile_h, outer)
        if outer - k > 0:
            round_corners(image, layer, left + k, top + k, in_w, in_h,
                          outer - k)
        if style.get("stamp", 0) > 0 and not shaped:
            try:
                stamp_holes(image, frame, left, top, tile_w, tile_h, k,
                            style["stamp"], outer)
            except Exception:
                Gimp.Selection.none(image)
    return image.merge_down(layer, Gimp.MergeType.EXPAND_AS_NECESSARY)


def make_tile(image, layer, photo, style):
    """Border, rounded corners, tilt and shadow for one photo.

    'layer' is already in the image. Returns the finished photo layer.
    """
    if photo.turned:                    # turned 90 degrees at the very end
        tile_w, tile_h, in_w, in_h = photo.th, photo.tw, photo.ih, photo.iw
    else:
        tile_w, tile_h, in_w, in_h = photo.tw, photo.th, photo.iw, photo.ih
    k = photo.k
    left = int(round(photo.cx - tile_w / 2.0))
    top = int(round(photo.cy - tile_h / 2.0))

    # 1. The photo itself, at its size inside the tile.
    if photo.crop is not None:          # Grid, crop: fill and cut the edges
        f = max(in_w / float(layer.get_width()),
                in_h / float(layer.get_height()))
        new_w = max(in_w, int(round(layer.get_width() * f)))
        new_h = max(in_h, int(round(layer.get_height() * f)))
        layer.scale(new_w, new_h, False)
        layer.resize(in_w, in_h, -((new_w - in_w) // 2),
                     -((new_h - in_h) // 2))
    elif (layer.get_width(), layer.get_height()) != (in_w, in_h):
        layer.scale(in_w, in_h, False)
    layer.add_alpha()
    layer.set_offsets(left + k, top + k)

    # 2. Rounded corners and border.
    outer = 0
    if style["rounded"]:
        outer = int(style["radius"] * min(tile_w, tile_h))
    Gimp.Selection.none(image)
    tile = layer
    if k > 0:
        tile = add_border(image, layer, style, left, top, tile_w, tile_h,
                          in_w, in_h, k, outer, has_cutout(layer))
    elif outer > 0:
        round_corners(image, layer, left, top, in_w, in_h, outer)

    # 3. Tilt, around the middle of the tile.
    if photo.angle:
        turned = tile.transform_rotate(math.radians(photo.angle), True,
                                       0.0, 0.0)
        if turned is not None:
            tile = turned
    tile.set_offsets(int(round(photo.cx - tile.get_width() / 2.0)),
                     int(round(photo.cy - tile.get_height() / 2.0)))
    return tile


def select_polygon(image, points):
    segs = []
    for x, y in points:
        segs += [float(x), float(y)]
    try:
        image.select_polygon(Gimp.ChannelOps.REPLACE, segs)
    except TypeError:
        image.select_polygon(Gimp.ChannelOps.REPLACE, len(segs), segs)


def make_diamond_tile(image, layer, photo, style):
    """One piece of the diagonal collage: the photo, upright, cut to its
    diamond (or rotated rectangle), with the border following the outline."""
    k, in_w, in_h = photo.k, photo.iw, photo.ih
    f = max(in_w / float(layer.get_width()), in_h / float(layer.get_height()))
    new_w = max(in_w, int(math.ceil(layer.get_width() * f)))
    new_h = max(in_h, int(math.ceil(layer.get_height() * f)))
    layer.scale(new_w, new_h, False)
    layer.add_alpha()
    keep = {"centre": 0.5, "high": 0.3, "top": 0.0}[style["diamond_crop"]]
    layer.resize(in_w, in_h, -((new_w - in_w) // 2),
                 -int((new_h - in_h) * keep))
    layer.set_offsets(photo.x, photo.y)
    Gimp.Selection.none(image)
    Gimp.context_set_antialias(True)
    Gimp.context_set_feather(False)
    select_polygon(image, photo.inner)
    Gimp.Selection.invert(image)
    layer.edit_clear()
    Gimp.Selection.none(image)
    if k > 0:
        xs = [x for x, y in photo.poly]
        ys = [y for x, y in photo.poly]
        left, top = int(math.floor(min(xs))), int(math.floor(min(ys)))
        return add_border(image, layer, style, left, top,
                          int(math.ceil(max(xs))) - left,
                          int(math.ceil(max(ys))) - top, in_w, in_h, k, 0,
                          True, photo.poly)
    return layer


def add_shadow(image, tile, style):
    """A soft shadow layer just below 'tile'.

    Returns (shadow, baked). 'baked' means its opacity is in its pixels, so
    it can be merged into the photo without making the photo see-through."""
    soft, distance = style["softness"], style["distance"]
    pad = int(distance + 3 * soft) + 2
    _ok, x, y = tile.get_offsets()
    shadow = Gimp.Layer.new(image, "Shadow", tile.get_width() + 2 * pad,
                            tile.get_height() + 2 * pad,
                            Gimp.ImageType.RGBA_IMAGE, 100.0,
                            Gimp.LayerMode.NORMAL)
    image.insert_layer(shadow, None, image.get_item_position(tile) + 1)
    shadow.set_offsets(x - pad, y - pad)
    shadow.fill(Gimp.FillType.TRANSPARENT)
    image.select_item(Gimp.ChannelOps.REPLACE, tile)     # the tile's outline
    Gimp.context_set_foreground(style["shadow_color"])
    baked = not style["shadow_separate"]
    if baked:                        # the opacity goes into the pixels
        Gimp.context_set_opacity(float(style["opacity"]))
    shadow.edit_fill(Gimp.FillType.FOREGROUND)
    Gimp.context_set_opacity(100.0)
    Gimp.Selection.none(image)
    if soft > 0:
        try:
            blur = Gimp.DrawableFilter.new(shadow, "gegl:gaussian-blur", "")
            config = blur.get_config()
            config.set_property("std-dev-x", float(soft))
            config.set_property("std-dev-y", float(soft))
            shadow.merge_filter(blur)
        except Exception:                # a hard shadow is better than none
            pass
    angle = math.radians(style["angle"])
    shadow.set_offsets(x - pad + int(round(distance * math.cos(angle))),
                       y - pad - int(round(distance * math.sin(angle))))
    if baked:
        return shadow, True
    shadow.set_opacity(float(style["opacity"]))
    return shadow, False


def shadowed(image, tile, style, name, tag):
    """Give 'tile' its shadow: on its own layer, or merged into the photo."""
    shadow, baked = add_shadow(image, tile, style)
    if baked and not style["shadow_separate"]:
        tile = image.merge_down(tile, Gimp.MergeType.EXPAND_AS_NECESSARY)
        tile.set_name(name)
        tile.set_color_tag(tag)
    return tile


def flatten_image(image, name, keep=None):
    """One layer, keeping transparency. The layer 'keep' (the background)
    stays separate, so its colour can be changed afterwards."""
    if keep is not None:
        keep.set_visible(False)
    layer = image.merge_visible_layers(Gimp.MergeType.CLIP_TO_IMAGE)
    if layer is not None:
        layer.set_name(name)
    if keep is not None:
        keep.set_visible(True)


def remember_settings(image, result, page, total):
    """Write the seed and arrangement into the image comment."""
    text = "Collage Montage: seed %d, arrangement %s" % (
        result["seed"], "shape" if result.get("shape")
        else result["arrangement"])
    if total > 1:
        text += ", page %d of %d" % (page, total)
    try:
        parasite = Gimp.Parasite.new("gimp-comment", 1,
                                     (text + "\0").encode("utf-8"))
        image.attach_parasite(parasite)
    except Exception:
        pass                    # a missing comment is not a problem


def shift_diamonds(photos, dx, dy):
    """Move the diamond pieces (their geometry) by (dx, dy)."""
    for p in photos:
        if getattr(p, "poly", None):
            p.x, p.y = p.x + dx, p.y + dy
            p.cx, p.cy = p.cx + dx, p.cy + dy
            p.poly = [(x + dx, y + dy) for x, y in p.poly]
            p.inner = [(x + dx, y + dy) for x, y in p.inner]


def build(source, photos, result, config, page=1, total=1):
    """Create the collage from the computed layout."""
    width, height = result["width"], result["height"]
    in_place = (config.get_property("output") == "current" and total == 1
                and not result.get("shape") and not result.get("path"))
    rgb = source.get_base_type() == Gimp.ImageBaseType.RGB
    style = read_style(config)
    # Diamonds are cut on a larger canvas: a selection cannot leave the
    # canvas, so pieces at the edge would not be cut cleanly. The canvas is
    # cropped back to its real size afterwards.
    spare = 0
    if any(getattr(p, "poly", None) for p in photos):
        spare = min(20000, max(max(p.tw, p.th) for p in photos) + 4)
        shift_diamonds(photos, spare, spare)

    Gimp.context_push()
    image = source
    try:
        if in_place:
            image.undo_group_start()
            image.resize(width + 2 * spare, height + 2 * spare, 0, 0)
        else:
            image = Gimp.Image.new_with_precision(
                width + 2 * spare, height + 2 * spare,
                Gimp.ImageBaseType.RGB, source.get_precision())
            image.undo_disable()
            profile = source.get_color_profile()
            if rgb and profile:
                image.set_color_profile(profile)
        dpi = float(config.get_property("dpi"))
        image.set_resolution(dpi, dpi)
        Gimp.context_set_interpolation(
            interpolation_type(config.get_property("interpolation")))
        Gimp.context_set_antialias(True)
        Gimp.context_set_feather(False)

        for i, photo in enumerate(photos):
            layer = photo.key
            name, tag = layer.get_name(), layer.get_color_tag()
            if not in_place:
                layer = Gimp.Layer.new_from_drawable(photo.key, image)
                image.insert_layer(layer, None, 0)
                layer.set_name(name)
                layer.set_visible(True)
                layer.set_color_tag(tag)
            if getattr(photo, "poly", None):
                layer = make_diamond_tile(image, layer, photo, style)
                layer.set_name(name)
                layer.set_color_tag(tag)
                if style["shadow"]:
                    layer = shadowed(image, layer, style, name, tag)
            elif needs_style(photo, style):
                layer = make_tile(image, layer, photo, style)
                layer.set_name(name)
                layer.set_color_tag(tag)
                if style["shadow"]:
                    layer = shadowed(image, layer, style, name, tag)
            else:
                new_w, new_h = photo.crop or (photo.w, photo.h)
                if (layer.get_width(), layer.get_height()) != (new_w, new_h):
                    layer.scale(new_w, new_h, False)
                if (new_w, new_h) != (photo.w, photo.h):     # Grid, crop
                    layer.resize(photo.w, photo.h, -((new_w - photo.w) // 2),
                                 -((new_h - photo.h) // 2))
                layer.set_offsets(photo.x, photo.y)
            Gimp.progress_update((i + 1) / float(len(photos)))

        if spare:
            image.crop(width, height, spare, spare)
        if result.get("shape") and result["shape"]["cut"]:
            clip_to_shape(image, result["shape"], source)
        background = None
        if config.get_property("add-background"):
            background = add_background(
                image, config.get_property("background-color"))
        scatter = (result.get("shape") is not None or
                   result.get("path") is not None or
                   config.get_property("arrangement") == "scatter")
        if total > 1 or config.get_property(
                "scatter-flatten" if scatter else "flatten"):
            flatten_image(image, "Collage" if total == 1 else
                          "Collage, page %d of %d" % (page, total),
                          background)
        if not in_place:
            remember_settings(image, result, page, total)
    finally:
        if spare:
            shift_diamonds(photos, -spare, -spare)
        Gimp.context_pop()
        if image is not None:
            if in_place:
                image.undo_group_end()
            elif image != source:
                image.undo_enable()

    if not in_place:
        Gimp.Display.new(image)
    Gimp.displays_flush()
    return image


def describe(photos, result, dpi, page=None):
    w, h = result["width"], result["height"]
    mm = 25.4 / dpi
    memory = (w * h + sum(p.w * p.h for p in photos)) * 4 / 1024.0 ** 3
    text = (_("Page %d of %d\n") % page if page and page[1] > 1 else "") + (
        _("Seed number: %d\n"
          "%d photos (%d favourites)\n"
          "Canvas: %d x %d px = %.1f x %.1f cm at %d DPI\n"
          "Photos resized to %.0f%% - %.0f%% of original\n"
          "Canvas filled: %.0f%%\n"
          "Shortest side of the smallest photo: %d px = %.1f mm\n"
          "Pixel memory at 8 bits: at least %.1f GB") % (
            result["seed"], len(photos), sum(p.favourite for p in photos),
            w, h,
            w * mm / 10, h * mm / 10, dpi, result["min_percent"],
            result["max_percent"], result["fill"], result["smallest"],
            result["smallest"] * mm, memory))
    if result["shadow"]:
        text += _("\nShadows are not drawn in this preview.")
    if result.get("shape") and result["shape"].get("forced"):
        text += (_("\nThe photos did not fit the shape, so the looser 'use "
                 "all photos' layout was used. Some photos may stick out of "
                   "the outline."))
    if result["relaxed"]:
        text += (_("\nPhoto sizes were evened out to make this layout fit. Less "
                 "spacing gives a truer result."))
    if (not result.get("shape") and result["arrangement"] == "rings"
            and len(photos) < RINGS_MINIMUM):
        text += (_("\nRings need about %d photos or more to be clearly visible.")
                 % RINGS_MINIMUM)
    return text


HUGE_PIXELS = 300 * 1000 * 1000


def confirm_huge(result, dpi):
    """Ask before building a giant image. True to go on."""
    w, h = result["width"], result["height"]
    if w * h <= HUGE_PIXELS:
        return True
    mm = 25.4 / dpi
    dialog = Gtk.MessageDialog(
        message_type=Gtk.MessageType.WARNING, text=_("This image will be huge"))
    dialog.format_secondary_text(
        _("The collage would be %d x %d px (%.0f megapixels), about "
          "%.0f x %.0f cm at %d DPI, and needs at least %.0f GB of memory "
          "for the pixels alone. GIMP may become very slow or run out of "
          "memory.\n\nGo on, or go back and use a lower photo size, a "
          "smaller canvas or Auto fit?")
        % (w, h, w * h / 1e6, w * mm / 10, h * mm / 10, dpi,
           w * h * 8 / 1024.0 ** 3))
    dialog.add_button(_("_Back to settings"), Gtk.ResponseType.CANCEL)
    dialog.add_button(_("_Build anyway"), Gtk.ResponseType.OK)
    answer = dialog.run()
    dialog.destroy()
    return answer == Gtk.ResponseType.OK


def size_file():
    """A small file in GIMP's user folder that keeps the preview sizes."""
    try:
        folder = Gimp.directory()
    except Exception:
        folder = os.path.expanduser("~")
    return os.path.join(folder, "collage-montage-windows.json")


def preview_size(kind, dialog, default):
    """The window size used last time ('collage' or 'sheet'), kept inside
    the screen."""
    try:
        with open(size_file(), encoding="utf-8") as handle:
            width, height = json.load(handle)[kind]
        width, height = int(width), int(height)
        if width < 240 or height < 200:
            return default
        screen = dialog.get_screen()
        return (min(width, screen.get_width()),
                min(height, screen.get_height() - 60))
    except Exception:
        return default


def remember_preview_size(kind, dialog):
    """Write the window size to the file when the preview is closed."""
    def closing(window, _response):
        try:
            sizes = {}
            try:
                with open(size_file(), encoding="utf-8") as handle:
                    sizes = json.load(handle)
            except Exception:
                pass
            sizes[kind] = [int(n) for n in window.get_size()]
            with open(size_file(), "w", encoding="utf-8") as handle:
                json.dump(sizes, handle)
        except Exception:
            pass
    dialog.connect("response", closing)


def preview_dialog(pages, results, dpi, note=""):
    """Show the layout as rectangles. Returns 'build', 'back', 'shuffle'."""
    dialog = Gtk.Dialog(title=_("Collage preview"))
    dialog.add_button(_("_Back to settings"), 1)
    dialog.add_button(_("_Reshuffle"), 2)
    dialog.add_button(_("B_uild collage"), Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_spacing(8)

    # The drawing follows the window size. Only the rectangles are redrawn,
    # the layout is not calculated again, so resizing stays fast.
    first = results[0]
    start = min(800.0 / first["width"], 400.0 / first["height"])
    area = Gtk.DrawingArea()
    area.set_size_request(240, 160)
    area.set_hexpand(True)
    area.set_vexpand(True)
    size = (int(first["width"] * start) + 40,
            int(first["height"] * start) + 200)
    size = preview_size("collage", dialog, size)
    remember_preview_size("collage", dialog)
    dialog.set_default_size(*size)
    colours = [(0.95, 0.77, 0.36), (0.49, 0.74, 0.55),
               (0.40, 0.62, 0.80), (0.62, 0.50, 0.74)]
    current = {"page": 0, "shapes": [], "result": first}

    def show_page(index):
        photos, result = pages[index], results[index]
        ranked = sorted(p.w * p.h for p in photos)
        cut = [ranked[len(ranked) * q // 4] for q in (1, 2, 3)]
        current["page"], current["result"] = index, result
        current["shapes"] = [
            (sum(1 for c in cut if p.w * p.h >= c), p.favourite,
             p.cx, p.cy, p.tw, p.th, 0.0 if p.turned else p.angle, p.k,
             getattr(p, "poly", None), getattr(p, "inner", None))
            for p in photos]
        label.set_text(describe(photos, result, dpi, (index + 1, len(pages)))
                       + ("\n" + note if note else ""))
        area.queue_draw()

    def outline(cr, w, h, r):
        """Rectangle centred on the origin, with rounded corners."""
        x, y = -w / 2.0, -h / 2.0
        r = max(0.0, min(r, w / 2.0, h / 2.0))
        if r < 0.8:
            cr.rectangle(x, y, w, h)
            return
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

    def draw(widget, cr):
        result = current["result"]
        radius = result["radius"] / 100.0
        room_w, room_h = widget.get_allocated_width(), \
            widget.get_allocated_height()
        scale = min(room_w / float(result["width"]),
                    room_h / float(result["height"]))
        cr.translate((room_w - result["width"] * scale) / 2.0,
                     (room_h - result["height"] * scale) / 2.0)
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(0, 0, result["width"] * scale, result["height"] * scale)
        cr.fill_preserve()
        cr.clip()                           # photos may stick out
        route = result.get("path")
        if route:
            cr.set_source_rgb(0.6, 0.6, 0.6)
            cr.set_line_width(2)
            for number, (px, py) in enumerate(route["line"]):
                (cr.move_to if number == 0 else cr.line_to)(px * scale,
                                                            py * scale)
            cr.stroke()
        shape = result.get("shape")
        if shape:
            cr.set_source_rgb(0.3, 0.3, 0.3)
            for bx, by, bw, bh in shape["blocks"]:
                cr.rectangle(bx * scale, by * scale, bw * scale, bh * scale)
            cr.fill()
            if shape["cut"]:                # photos are trimmed to the shape
                for bx, by, bw, bh in shape["blocks"]:
                    cr.rectangle(bx * scale, by * scale, bw * scale,
                                 bh * scale)
                cr.clip()
        for (band, favourite, cx, cy, w, h, angle, k, poly,
             inner) in current["shapes"]:
            if poly:                        # a diamond piece
                cr.save()
                for points, colour in ((poly, (0.92, 0.92, 0.92)),
                                       (inner, colours[band])):
                    if points is poly and k <= 0:
                        continue
                    cr.set_source_rgb(*colour)
                    for number, (px, py) in enumerate(points):
                        (cr.move_to if number == 0 else cr.line_to)(
                            px * scale, py * scale)
                    cr.close_path()
                    cr.fill()
                if favourite:
                    cr.set_source_rgb(0.85, 0.1, 0.1)
                    cr.set_line_width(2)
                    for number, (px, py) in enumerate(inner):
                        (cr.move_to if number == 0 else cr.line_to)(
                            px * scale, py * scale)
                    cr.close_path()
                    cr.stroke()
                cr.restore()
                continue
            cr.save()
            cr.translate(cx * scale, cy * scale)
            if angle:
                cr.rotate(math.radians(angle))
            r = radius * min(w, h) * scale
            if k > 0:                       # the border, light grey
                cr.set_source_rgb(0.92, 0.92, 0.92)
                outline(cr, w * scale, h * scale, r)
                cr.fill()
                w, h, r = w - 2 * k, h - 2 * k, max(0.0, r - k * scale)
            cr.set_source_rgb(*colours[band])
            outline(cr, w * scale, h * scale, r)
            cr.fill()
            if favourite:
                cr.set_source_rgb(1, 0.1, 0.1)
                cr.set_line_width(2)
                outline(cr, w * scale, h * scale, r)
                cr.stroke()
            cr.restore()
        return False

    area.connect("draw", draw)
    if len(pages) > 1:                      # page buttons
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.CENTER)
        for text, step in ((_("_Previous page"), -1), (_("_Next page"), 1)):
            button = Gtk.Button.new_with_mnemonic(text)
            button.connect("clicked", lambda _b, step=step: show_page(
                (current["page"] + step) % len(pages)))
            row.pack_start(button, False, False, 0)
        box.pack_start(row, False, False, 0)
    box.pack_start(area, True, True, 0)
    label = Gtk.Label(label="")
    box.pack_start(label, False, False, 4)
    show_page(0)
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    if response == Gtk.ResponseType.OK:
        return "build"
    return {1: "back", 2: "shuffle"}.get(response, "cancel")


LAST_TAB = [0]


def relevant_settings(config):
    """Which settings have an effect with the current choices."""
    shaped = config.get_property("shape-source") != "off"
    arrangement = "shape" if shaped else config.get_property("arrangement")
    tilt = config.get_property("tilt-mode")
    along = config.get_property("shape-source") == "path-line"
    scatter = ((shaped and not along and
                config.get_property("fill-style") == "scatter")
               or arrangement == "scatter")
    loose = along and config.get_property("fill-style") == "scatter"
    diamond = arrangement == "diamonds"
    return {
        "diamond-size": diamond, "diamond-big": diamond,
        "diamond-edges": diamond, "diamond-angle": diamond,
        "diamond-crop": diamond,
        "margin": not diamond,
        "rounded-corners": not diamond,
        "arrangement": not shaped,
        "centre-contrast": arrangement in ZONED,
        "frame-opening": arrangement == "frame",
        "grid-shape": arrangement == "grid",
        "grid-fit": arrangement == "grid",
        "balance": arrangement in ("mosaic", "balanced", "frame"),
        "sizing-mode": not shaped,
        "resize-percent": (not shaped and
                           config.get_property("sizing-mode") == "auto-canvas"),
        "favourite-size": not shaped and not diamond,
        "favourite-position": arrangement not in ("frame", "shape",
                                                  "diamonds"),
        "photos-per-page": config.get_property("pages-mode") == "per-page",
        "page-count": config.get_property("pages-mode") == "count",
        "page-order": config.get_property("pages-mode") != "off",
        "fill-style": shaped,
        "shape-edge": shaped and not along,
        "use-all": shaped and not along,
        "path-order": along,
        "path-follow": along,
        "path-rows": along,
        "scatter-overlap": scatter or along,
        "scatter-rotation": scatter or loose,
        "path-spread": loose,
        "scatter-outside": scatter and not shaped,
        "scatter-flatten": scatter or shaped,
        "flatten": not (scatter or shaped),
        "spacing": not scatter,
        "tilt-mode": not (scatter or along or diamond),
        "tilt-angle": not (scatter or along or diamond) and tilt == "same",
        "tilt-random": not (scatter or along or diamond) and
        tilt == "random",
        "corner-radius": (config.get_property("rounded-corners") and
                          not diamond),
        "border-fill": config.get_property("border-width") > 0,
        "stamp-edge": config.get_property("border-width") > 0,
        "border-color": (config.get_property("border-width") > 0 and
                         config.get_property("border-fill") == "colour"),
        "gradient-shape": config.get_property("border-width") > 0,
        "shadow-color": config.get_property("shadow"),
        "shadow-separate": config.get_property("shadow"),
        "shadow-opacity": config.get_property("shadow"),
        "shadow-angle": config.get_property("shadow"),
        "shadow-distance": config.get_property("shadow"),
        "shadow-softness": config.get_property("shadow"),
    }


ROWS_STYLE = {
    "tilt-mode": (_("Tilt"), [("off", _("Off")), ("same", _("Same angle")),
                              ("random", _("Random angle"))]),
    "border-fill": (_("Border fill"), [("colour", _("Colour")),
                                       ("gradient", _("Gradient")),
                                       ("blur", _("Blurred photo"))]),
}
ROWS_COLLAGE = {
    "output": (_("Output"), [("new", _("New image")),
                             ("current", _("Rearrange this image"))]),
    "orientation": (_("Orientation"), [("portrait", _("Portrait")),
                                       ("landscape", _("Landscape"))]),
    "pages-mode": (_("Split into pages"), [("off", _("No: one collage")),
                                           ("per-page", _("By photos per page")),
                                           ("count", _("By number of pages"))]),
    "page-order": (_("Photos on the pages"), [
        ("layers", _("In layer order")),
        ("mixed", _("Mixed: pages look alike"))]),
}
ROWS_SHAPES = {
    "empty-fill": (_("Empty part"), [("blur", _("Blurred photo")),
                                     ("colour", _("Colour")),
                                     ("gradient", _("Gradient"))]),
}
ROWS_SHEET = {
    "orientation": ROWS_COLLAGE["orientation"],
    "pages-mode": (_("Pages"), [("auto", _("Columns x rows per page")),
                                ("count", _("A number of pages"))]),
}


def radio_row(config, name, label, entries, handlers):
    """A choice shown as radio buttons side by side, tied to the setting."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
    title = Gtk.Label(label=label)
    title.set_xalign(0.0)
    row.pack_start(title, False, False, 0)
    buttons, group = {}, None
    for nick, text in entries:
        button = Gtk.RadioButton.new_with_label_from_widget(group, text)
        group = group or button
        button.set_active(config.get_property(name) == nick)
        button.connect("toggled", lambda b, nick=nick: b.get_active() and
                       config.get_property(name) != nick and
                       config.set_property(name, nick))
        buttons[nick] = button
        row.pack_start(button, False, False, 0)

    def follow(*_args):
        button = buttons.get(config.get_property(name))
        if button is not None and not button.get_active():
            button.set_active(True)

    handlers.append(config.connect("notify::" + name, follow))
    row.show_all()
    return row


def fill_page(dialog, config, page_id, names, rows, custom, handlers):
    """Like fill_box, but the settings listed in 'rows' are radio rows."""
    box = dialog.fill_box(page_id, [n for n in names if n not in rows])
    for position, name in enumerate(names):
        if name in rows:
            label, entries = rows[name]
            row = radio_row(config, name, label, entries, handlers)
            box.pack_start(row, False, False, 0)
            box.reorder_child(row, position)
            custom[name] = row
    return box


def join_fill_row(dialog, config, row, colour_name):
    """Put the colour button and a gradient shape list on a radio row,
    right after its first button.  Returns (colour button, shape list)."""
    try:
        colour = dialog.get_widget(colour_name, GObject.TYPE_NONE)
        if colour.get_parent() is not None:
            colour.get_parent().remove(colour)
        row.pack_start(colour, False, False, 0)
        row.reorder_child(colour, 2)
        colour.show()
        combo = Gtk.ComboBoxText()
        for nick, text in GRADIENT_LABELS:
            combo.append(nick, text)
        combo.set_active_id(config.get_property("gradient-shape"))
        combo.connect("changed", lambda c: c.get_active_id() and
                      config.set_property("gradient-shape",
                                          c.get_active_id()))
        combo.set_no_show_all(True)
        row.pack_start(combo, False, False, 0)
        row.reorder_child(combo, 2)
        return colour, combo
    except Exception:
        return None, None


def settings_dialog(procedure, config):
    """Returns None (cancel), 'build' or 'preview'."""
    dialog = GimpUi.ProcedureDialog.new(
        procedure, config, _("Collage Montage"))
    dialog.set_ok_label(_("_Build collage"))
    dialog.set_size_request(650, -1)            # wide enough for the labels
    for name in ("canvas-width", "canvas-height", "resize-percent",
                 "balance", "centre-contrast", "spacing", "margin",
                 "frame-opening", "favourite-size", "tilt-angle",
                 "tilt-random", "corner-radius", "border-width",
                 "stamp-edge", "shadow-opacity", "shadow-angle", "shadow-distance",
                 "shadow-softness", "photos-per-page", "page-count",
                 "scatter-overlap", "scatter-rotation", "path-spread",
                 "diamond-size", "diamond-big", "diamond-angle"):
        dialog.get_scale_entry(name, 1.0)

    # One tab per group, so the window stays short enough for any screen.
    tabs = (
        ("canvas", _("Canvas"), [
            "output", "preset", "orientation", "dpi", "canvas-width",
            "canvas-height", "add-background", "background-color",
            "pages-mode", "photos-per-page", "page-count", "page-order",
            "flatten"]),
        ("layout", _("Photos & Layout"), [
            "arrangement", "centre-contrast", "frame-opening", "grid-shape",
            "grid-fit", "spacing", "margin", "sizing-mode", "resize-percent",
            "balance", "interpolation", "include-hidden"]),
        ("style", _("Photo style"), [
            "tilt-mode", "tilt-angle", "tilt-random", "rounded-corners",
            "corner-radius", "border-width", "stamp-edge", "border-fill",
            "shadow",
            "shadow-color", "shadow-opacity", "shadow-angle", "shadow-distance",
            "shadow-softness", "shadow-separate"]),
        ("shapes", _("Shapes and overlap"), [
            "shape-source", "fill-style", "shape-edge", "use-all", "path-order",
            "path-follow", "path-rows", "path-spread", "scatter-overlap",
            "scatter-rotation", "scatter-outside", "scatter-flatten"]),
        ("extras", _("Favourites and variation"), [
            "favourite-size", "favourite-position", "diamond-size",
            "diamond-big", "diamond-edges", "diamond-angle", "diamond-crop",
            "effort", "seed"]),
    )
    pages, custom, row_handlers = {}, {}, []
    for tab, title, names in tabs:
        dialog.get_label(tab + "-title", title, False, False)
        if tab == "canvas":
            pages[tab] = fill_page(dialog, config, tab + "-page", names,
                                   ROWS_COLLAGE, custom, row_handlers)
        elif tab == "style":
            pages[tab] = fill_page(dialog, config, tab + "-page", names,
                                   ROWS_STYLE, custom, row_handlers)
            colour, combo = join_fill_row(dialog, config,
                                          custom["border-fill"],
                                          "border-color")
            if colour is not None:
                custom["border-color"] = colour
                custom["gradient-shape"] = combo
        else:
            pages[tab] = dialog.fill_box(tab + "-page", names)
    shape_note = Gtk.Label()
    shape_note.set_markup(
        _("<b>A shape is selected</b> on the \u201cShapes and overlap\u201d "
          "tab, so Arrangement cannot be used.\nTo choose an arrangement, set "
          "\u201cFill a shape\u201d to \u201cNo shape\u201d."))
    shape_note.set_line_wrap(True)
    shape_note.set_xalign(0.0)
    shape_note.set_no_show_all(True)
    try:
        pages["layout"].pack_start(shape_note, False, False, 4)
        pages["layout"].reorder_child(shape_note, 0)
    except Exception:
        shape_note = None
    notebook = dialog.fill_notebook("tabs",
                                    [tab + "-title" for tab, _, _ in tabs],
                                    [tab + "-page" for tab, _, _ in tabs])
    dialog.fill(["tabs"])
    if notebook is not None:
        notebook.set_current_page(LAST_TAB[0])    # back to the last tab used

    # "Arrangement" is the key setting of the tab, so its label is bold.
    try:
        arrangement_label = dialog.get_widget(
            "arrangement", GObject.TYPE_NONE).get_label()
        arrangement_label.set_markup("<b>%s</b>" % GLib.markup_escape_text(
            arrangement_label.get_text()))
    except (AttributeError, TypeError):
        pass                                   # plain label is fine

    wants_preview = [False]

    def ask_preview(_button):
        wants_preview[0] = True
        dialog.response(Gtk.ResponseType.OK)

    button = Gtk.Button.new_with_mnemonic(_("_Preview"))
    button.connect("clicked", ask_preview)
    dialog.get_content_area().pack_start(button, False, False, 6)
    button.show()

    busy = [False]

    def preset_changed(*_args):
        size = canvas_size(config.get_property("preset"),
                           config.get_property("orientation"),
                           config.get_property("dpi"))
        if size and not busy[0]:
            busy[0] = True
            config.set_property("canvas-width", size[0])
            config.set_property("canvas-height", size[1])
            busy[0] = False

    def slider_moved(*_args):
        if not busy[0]:
            busy[0] = True
            config.set_property("preset", "custom")
            busy[0] = False

    def grey_out(*_args):
        if shape_note is not None:
            shape_note.set_visible(
                config.get_property("shape-source") != "off")
        for name, useful in relevant_settings(config).items():
            widget = custom.get(name) or dialog.get_widget(
                name, GObject.TYPE_NONE)
            if widget:
                widget.set_sensitive(useful)
        gradient_now = config.get_property("border-fill") == "gradient"
        for name, shown in (("border-color", not gradient_now),
                            ("gradient-shape", gradient_now)):
            widget = custom.get(name)           # same spot, one at a time
            if widget is not None:
                widget.set_visible(shown)
        tilt_now = config.get_property("tilt-mode")     # one slider at a time
        for name, shown in (("tilt-angle", tilt_now != "random"),
                            ("tilt-random", tilt_now == "random")):
            widget = dialog.get_widget(name, GObject.TYPE_NONE)
            if widget:
                widget.set_visible(shown)

    preset_changed()
    grey_out()
    handlers = list(row_handlers)
    handlers += [config.connect("notify::" + n, preset_changed)
                 for n in ("preset", "orientation", "dpi")]
    handlers += [config.connect("notify::" + n, slider_moved)
                 for n in ("canvas-width", "canvas-height")]
    handlers += [config.connect("notify::" + n, grey_out)
                 for n in ("arrangement", "sizing-mode", "tilt-mode",
                           "shape-source", "fill-style",
                           "rounded-corners", "shadow", "pages-mode",
                           "border-width", "border-fill", "stamp-edge")]
    accepted = dialog.run()
    if notebook is not None:
        LAST_TAB[0] = notebook.get_current_page()
    for handler in handlers:
        config.disconnect(handler)
    dialog.destroy()
    if not accepted:
        return None
    return "preview" if wants_preview[0] else "build"


def run(procedure, run_mode, image, drawables, config, data):
    def finish(status, message=None):
        error = GLib.Error(message) if message else None
        return procedure.new_return_values(status, error)

    interactive = run_mode == Gimp.RunMode.INTERACTIVE
    if interactive:
        GimpUi.init(PROC_NAME)

    ask = interactive
    action = "build"
    while True:
        if ask:
            action = settings_dialog(procedure, config)
            if action is None:
                return finish(Gimp.PDBStatusType.CANCEL)

        layers = collect_layers(image.get_layers(),
                                config.get_property("include-hidden"))
        options = read_options(config)
        options["shape"] = None
        options["path"] = None
        if options["shape_source"] != "off":
            try:
                if options["shape_source"] == "path-line":
                    options["path"] = read_path(image)
                elif options["shape_source"] == "layer":
                    top = shape_layer_of(image).get_id()
                    layers = [l for l in layers if l.get_id() != top]
                if not options["path"]:
                    options["shape"] = read_shape(image,
                                                  options["shape_source"])
                    options["shape"]["kind"] = options["shape_source"]
            except Exception as problem:     # never fail silently
                if not interactive:
                    return finish(Gimp.PDBStatusType.EXECUTION_ERROR,
                                  str(problem))
                Gimp.message(str(problem))
                ask = True
                continue
        turn = (options["tilt_mode"] == "same" and
                options["arrangement"] != "diamonds" and
                not uses_scatter(options) and
                abs(options["tilt_angle"]) == 90)
        photos = [Photo(layer,
                        layer.get_height() if turn else layer.get_width(),
                        layer.get_width() if turn else layer.get_height(),
                        layer.get_color_tag() != Gimp.ColorTag.NONE, turn)
                  for layer in layers]
        Gimp.progress_init(_("Collage: computing the layout"))
        try:
            pages, results = solve_pages(photos, options,
                                         Gimp.progress_update)
        except LayoutError as problem:
            if not interactive:
                return finish(Gimp.PDBStatusType.EXECUTION_ERROR,
                              str(problem))
            Gimp.message(str(problem))
            ask = True
            continue

        if action == "preview":
            choice = preview_dialog(
                pages, results, config.get_property("dpi"),
                census_note(image, layers,
                            options["shape_source"] == "layer"))
            if choice == "cancel":
                return finish(Gimp.PDBStatusType.CANCEL)
            if choice == "back":
                ask = True
                continue
            if choice == "shuffle":
                config.set_property(
                    "seed", (config.get_property("seed") + 1) % 1000000)
                ask = False
                continue
        biggest = max(results, key=lambda r: r["width"] * r["height"])
        if interactive and not confirm_huge(biggest,
                                            config.get_property("dpi")):
            ask = True
            action = "build"
            continue
        break

    for number, (page, result) in enumerate(zip(pages, results), 1):
        Gimp.progress_init(_("Collage: resizing and placing photos, page %d "
                           "of %d") % (number, len(pages)))
        build(image, page, result, config, number, len(pages))
    Gimp.progress_end()
    enlarged = max(r["max_percent"] for r in results)
    if interactive and enlarged > 100.5:
        Gimp.message(_("Some photos were enlarged, up to %.0f%%, and may look "
                     "soft. A smaller canvas avoids this.") % enlarged)
    return finish(Gimp.PDBStatusType.SUCCESS)


# ---------------------------------------------------------------------------
# Contact sheet: a second menu entry
# ---------------------------------------------------------------------------

SHEET_PROC = "python-fu-contact-sheet"
MAX_SHEET_PAGES = 100
SHEET_PAPER_MM = {
    "a0": (841, 1189), "a1": (594, 841), "a2": (420, 594), "a3": (297, 420),
    "a4": (210, 297), "a5": (148, 210), "a6": (105, 148),
    "letter": (215.9, 279.4), "legal": (215.9, 355.6),
    "tabloid": (279.4, 431.8), "executive": (184.2, 266.7)}
SHEET_SCREEN_PX = {
    "hd": (1280, 720), "fullhd": (1920, 1080), "qhd": (2560, 1440),
    "uhd": (3840, 2160), "uhd8k": (7680, 4320), "square": (1080, 1080)}


def sheet_canvas(preset, orientation, dpi, custom_w=0, custom_h=0):
    if preset in SHEET_PAPER_MM:
        w, h = (int(round(mm / 25.4 * dpi)) for mm in SHEET_PAPER_MM[preset])
    elif preset in SHEET_SCREEN_PX:
        w, h = SHEET_SCREEN_PX[preset]
    else:
        return min(custom_w, MAX_SIDE), min(custom_h, MAX_SIDE)
    if (orientation == "landscape") != (w > h) and w != h:
        w, h = h, w
    return min(w, MAX_SIDE), min(h, MAX_SIDE)


def natural_key(text):
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", text)]


def strip_extension(name):
    found = re.match(r"^(.+)\.([A-Za-z0-9]{1,5})$", name)
    return found.group(1) if found else name


def sheet_caption(name, number, total, opt):
    parts = []
    if opt["caption_number"]:
        parts.append("%d / %d" % (number, total))
    if opt["caption_name"]:
        parts.append(name if opt["caption_ext"] else strip_extension(name))
    return "  ".join(parts)


def sheet_pages(count, opt):
    """Which photos (by position) go on which page. Returns (pages, rows)."""
    cols, rows = opt["columns"], opt["rows"]
    if opt["one_per_page"]:
        pages = [[i] * (cols * rows) for i in range(count)]
    elif opt["pages_mode"] == "count":
        pages_wanted = max(1, min(opt["page_count"], count))
        base, extra = divmod(count, pages_wanted)
        pages, start = [], 0
        for i in range(pages_wanted):
            size = base + (1 if i < extra else 0)
            pages.append(list(range(start, start + size)))
            start += size
        rows = max(1, int(math.ceil(max(len(p) for p in pages) / float(cols))))
    else:
        per = cols * rows
        pages = [list(range(i, min(i + per, count)))
                 for i in range(0, count, per)]
    if len(pages) > MAX_SHEET_PAGES:
        raise LayoutError(
            _("That would make %d pages, and %d is the maximum. Use more "
              "columns or rows, or fewer photos.") % (len(pages),
                                                      MAX_SHEET_PAGES))
    return pages, rows


def sheet_plan(sizes, opt):
    """The whole layout, in pixels. 'sizes' is (width, height) per photo."""
    width, height = opt["width"], opt["height"]
    cols = opt["columns"]
    pages, rows = sheet_pages(len(sizes), opt)
    margin, gap = opt["margin"], opt["spacing"]
    has_title = bool(opt["title"].strip())
    title_px = int(round(height * opt["title_size"] / 100.0)) if has_title \
        else 0
    title_h = int(title_px * 1.6)
    footer_px = max(10, int(round(height * 0.012)))
    footer_h = int(footer_px * 2.2) if opt["footer"] else 0
    top, bottom = margin + title_h, height - margin - footer_h
    cell_w = (width - 2 * margin - (cols - 1) * gap) / float(cols)
    cell_h = (bottom - top - (rows - 1) * gap) / float(rows)
    captions = opt["caption_name"] or opt["caption_number"]
    caption_px = max(6, int(round(cell_h * opt["caption_size"] / 100.0))) \
        if captions else 0
    caption_h = int(caption_px * 1.5)
    box_h = cell_h - caption_h
    frame = max(0, min(opt.get("border", 0), int(min(cell_w, box_h) / 4)))
    if cell_w < 8 or box_h < 8:
        raise LayoutError(_("There is no room for that many columns and rows "
                          "on this page. Use fewer, a bigger page or less "
                            "space and margin."))
    plan_pages, biggest = [], 0.0
    for number, page in enumerate(pages, 1):
        cells = []
        for slot, index in enumerate(page):
            row, col = divmod(slot, cols)
            x0 = margin + col * (cell_w + gap)
            y0 = top + row * (cell_h + gap)
            ow, oh = sizes[index]
            k = min((cell_w - 2 * frame) / ow, (box_h - 2 * frame) / oh)
            w, h = max(1, int(ow * k)), max(1, int(oh * k))
            biggest = max(biggest, k)
            cells.append({
                "index": index, "w": w, "h": h, "border": frame,
                "x": int(round(x0 + (cell_w - w) / 2.0)),
                "y": int(round(y0 + box_h - frame - h)),
                "cell_x": x0, "cell_w": cell_w,
                "caption_y": y0 + box_h + caption_h * 0.12})
        plan_pages.append({"number": number, "cells": cells})
    return {"width": width, "height": height, "pages": plan_pages,
            "rows": rows, "title_px": title_px, "title_y": margin,
            "caption_px": caption_px, "footer_px": footer_px,
            "footer_y": height - margin - footer_h + footer_px * 0.4,
            "max_percent": biggest * 100}


def read_sheet_options(config):
    names = {
        "preset": "preset", "orientation": "orientation", "dpi": "dpi",
        "width": "canvas-width", "height": "canvas-height",
        "columns": "columns", "rows": "rows", "pages_mode": "pages-mode",
        "page_count": "page-count", "one_per_page": "one-per-page",
        "order": "photo-order", "spacing": "spacing", "margin": "margin",
        "caption_name": "caption-name", "caption_ext": "caption-extension",
        "caption_number": "caption-number", "caption_size": "caption-size",
        "title": "title", "title_size": "title-size",
        "footer": "page-footer", "border": "border-width"}
    opt = {key: config.get_property(prop) for key, prop in names.items()}
    opt["width"], opt["height"] = sheet_canvas(
        opt["preset"], opt["orientation"], opt["dpi"], opt["width"],
        opt["height"])
    return opt


def sheet_text(image, text, font, px, color, centre_x, top_y, max_w):
    """A centred text layer, shortened in the middle when it is too wide."""
    if not text:
        return None
    layer = Gimp.TextLayer.new(image, text, font, float(px),
                               Gimp.Unit.pixel())
    if layer is None:
        return None
    image.insert_layer(layer, None, 0)
    layer.set_color(color)
    width = layer.get_width()
    for _ in range(4):
        if width <= max_w or len(text) <= 6:
            break
        keep = max(3, int(len(text) * max_w / float(width)) - 1)
        tail = keep // 3
        text = text[:keep - tail] + "\u2026" + (text[-tail:] if tail else "")
        layer.set_text(text)
        width = layer.get_width()
    layer.set_offsets(int(centre_x - width / 2.0), int(top_y))
    return layer


def build_sheet(source, layers, names, plan, page, config, opt, font):
    """One finished contact sheet page, as a new flattened image."""
    width, height = plan["width"], plan["height"]
    total = len(plan["pages"])
    color = config.get_property("text-colour")
    Gimp.context_push()
    image = None
    try:
        image = Gimp.Image.new_with_precision(
            width, height, Gimp.ImageBaseType.RGB, source.get_precision())
        image.undo_disable()
        profile = source.get_color_profile()
        if source.get_base_type() == Gimp.ImageBaseType.RGB and profile:
            image.set_color_profile(profile)
        dpi = float(opt["dpi"])
        image.set_resolution(dpi, dpi)
        Gimp.context_set_interpolation(
            interpolation_type(config.get_property("interpolation")))
        Gimp.context_set_antialias(True)
        Gimp.context_set_feather(False)
        count = len(layers)
        scaled = {}
        for number, cell in enumerate(page["cells"]):
            original = layers[cell["index"]]
            first = scaled.get(cell["index"])
            if cell["border"] > 0:              # the frame goes under the photo
                k = cell["border"]
                frame = Gimp.Layer.new(
                    image, "frame", cell["w"] + 2 * k, cell["h"] + 2 * k,
                    Gimp.ImageType.RGBA_IMAGE, 100.0, Gimp.LayerMode.NORMAL)
                image.insert_layer(frame, None, 0)
                Gimp.context_set_foreground(
                    config.get_property("border-colour"))
                frame.fill(Gimp.FillType.FOREGROUND)
                frame.set_offsets(cell["x"] - k, cell["y"] - k)
            if first is not None and opt["one_per_page"]:
                layer = first.copy()          # same photo: no new resizing
            else:
                layer = Gimp.Layer.new_from_drawable(original, image)
                image.insert_layer(layer, None, 0)    # before any scaling
                layer.scale(cell["w"], cell["h"], False)
                scaled[cell["index"]] = layer
                first = None
            if first is not None and opt["one_per_page"]:
                image.insert_layer(layer, None, 0)
            layer.set_visible(True)
            layer.set_offsets(cell["x"], cell["y"])
            text = sheet_caption(names[cell["index"]], cell["index"] + 1,
                                 count, opt)
            if text:
                sheet_text(image, text, font, plan["caption_px"], color,
                           cell["cell_x"] + cell["cell_w"] / 2.0,
                           cell["caption_y"], cell["cell_w"])
            Gimp.progress_update((number + 1) / float(len(page["cells"])))
        if opt["title"].strip():
            sheet_text(image, opt["title"].strip(), font, plan["title_px"],
                       color, width / 2.0, plan["title_y"],
                       width - 2 * opt["margin"])
        if opt["footer"]:
            sheet_text(image, _("Page %d of %d") % (page["number"], total), font,
                       plan["footer_px"], color, width / 2.0,
                       plan["footer_y"], width - 2 * opt["margin"])
        add_background(image, config.get_property("background-colour"))
        flatten_image(image, "Contact sheet, page %d of %d" % (
            page["number"], total))
        try:
            image.attach_parasite(Gimp.Parasite.new(
                "gimp-comment", 1, ("Contact Sheet, page %d of %d\0" % (
                    page["number"], total)).encode("utf-8")))
        except Exception:
            pass
    finally:
        Gimp.context_pop()
        if image is not None:
            image.undo_enable()
    Gimp.Display.new(image)
    Gimp.displays_flush()
    return image


def sheet_dialog(procedure, config):
    dialog = GimpUi.ProcedureDialog.new(procedure, config, _("Contact Sheet"))
    dialog.set_ok_label(_("_Make contact sheet"))
    dialog.set_size_request(560, -1)
    for name in ("canvas-width", "canvas-height", "columns", "rows",
                 "page-count", "spacing", "margin", "caption-size",
                 "title-size", "border-width"):
        dialog.get_scale_entry(name, 1.0)
    tabs = (
        ("page", _("Page"), [
            "preset", "orientation", "dpi", "canvas-width", "canvas-height",
            "background-colour", "margin", "spacing"]),
        ("photos", _("Photos"), [
            "columns", "rows", "pages-mode", "page-count", "one-per-page",
            "photo-order", "border-width", "border-colour", "interpolation",
            "include-hidden"]),
        ("text", _("Text"), [
            "caption-name", "caption-extension", "caption-number",
            "caption-size", "font", "text-colour", "title", "title-size",
            "page-footer"]),
    )
    custom, row_handlers = {}, []
    for tab, title, names in tabs:
        dialog.get_label(tab + "-title", title, False, False)
        fill_page(dialog, config, tab + "-page", names,
                  ROWS_SHEET, custom, row_handlers)
    notebook = dialog.fill_notebook(
        "tabs", [tab + "-title" for tab, _, _ in tabs],
        [tab + "-page" for tab, _, _ in tabs])
    dialog.fill(["tabs"])
    if notebook is not None:
        notebook.set_current_page(SHEET_TAB[0])
    wants_preview = [False]

    def ask_preview(_button):
        wants_preview[0] = True
        dialog.response(Gtk.ResponseType.OK)

    button = Gtk.Button.new_with_mnemonic(_("_Preview"))
    button.connect("clicked", ask_preview)
    dialog.get_content_area().pack_start(button, False, False, 6)
    button.show()

    busy = [False]

    def preset_changed(*_args):
        if config.get_property("preset") == "custom" or busy[0]:
            return
        size = sheet_canvas(config.get_property("preset"),
                            config.get_property("orientation"),
                            config.get_property("dpi"))
        busy[0] = True
        config.set_property("canvas-width", size[0])
        config.set_property("canvas-height", size[1])
        busy[0] = False

    def slider_moved(*_args):
        if not busy[0]:
            busy[0] = True
            config.set_property("preset", "custom")
            busy[0] = False

    def grey_out(*_args):
        useful = {
            "page-count": config.get_property("pages-mode") == "count" and
            not config.get_property("one-per-page"),
            "pages-mode": not config.get_property("one-per-page"),
            "rows": not (config.get_property("pages-mode") == "count" and
                         not config.get_property("one-per-page")),
            "caption-extension": config.get_property("caption-name"),
            "border-colour": config.get_property("border-width") > 0,
            "caption-size": (config.get_property("caption-name") or
                             config.get_property("caption-number")),
            "title-size": bool(config.get_property("title").strip()),
        }
        for name, ok in useful.items():
            widget = custom.get(name) or dialog.get_widget(
                name, GObject.TYPE_NONE)
            if widget:
                widget.set_sensitive(ok)

    preset_changed()
    grey_out()
    handlers = list(row_handlers)
    handlers += [config.connect("notify::" + n, preset_changed)
                 for n in ("preset", "orientation", "dpi")]
    handlers += [config.connect("notify::" + n, slider_moved)
                 for n in ("canvas-width", "canvas-height")]
    handlers += [config.connect("notify::" + n, grey_out)
                 for n in ("pages-mode", "one-per-page", "caption-name",
                           "caption-number", "title", "border-width")]
    accepted = dialog.run()
    if notebook is not None:
        SHEET_TAB[0] = notebook.get_current_page()
    for handler in handlers:
        config.disconnect(handler)
    dialog.destroy()
    if not accepted:
        return None
    return "preview" if wants_preview[0] else "build"


SHEET_TAB = [0]


def sheet_preview(plan, opt, names, config, note=""):
    """The pages as boxes with captions. Returns 'build', 'back', 'cancel'."""
    def colour(name, fallback):
        try:
            got = config.get_property(name).get_rgba()
            rgb = tuple(float(v) for v in got[:3])
            return rgb if len(rgb) == 3 else fallback
        except Exception:
            return fallback

    page_rgb = colour("background-colour", (1, 1, 1))
    text_rgb = colour("text-colour", (0, 0, 0))
    border_rgb = colour("border-colour", (0, 0, 0))
    dialog = Gtk.Dialog(title=_("Contact sheet preview"))
    dialog.add_button(_("_Back to settings"), 1)
    dialog.add_button(_("_Make contact sheet"), Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_spacing(8)
    width, height = plan["width"], plan["height"]
    start = min(520.0 / width, 440.0 / height)
    size = (int(width * start) + 40, int(height * start) + 140)
    size = preview_size("sheet", dialog, size)
    remember_preview_size("sheet", dialog)
    dialog.set_default_size(*size)
    area = Gtk.DrawingArea()
    area.set_size_request(240, 160)
    area.set_hexpand(True)
    area.set_vexpand(True)
    total = len(plan["pages"])
    current = {"page": 0}
    label = Gtk.Label(label="")

    def fitted(cr, text, size, room):
        cr.set_font_size(size)
        while len(text) > 4 and cr.text_extents(text)[2] > room:
            keep = max(3, len(text) - 2)
            tail = keep // 3
            text = text[:keep - tail] + "\u2026" + (text[-tail:] if tail
                                                    else "")
        return text

    def centred(cr, text, size, centre, top, room):
        if not text or size < 3:
            return
        text = fitted(cr, text, size, room)
        extents = cr.text_extents(text)
        cr.move_to(centre - extents[2] / 2.0 - extents[0], top + size * 0.8)
        cr.show_text(text)

    def draw(widget, cr):
        room_w, room_h = widget.get_allocated_width(), \
            widget.get_allocated_height()
        scale = min(room_w / float(width), room_h / float(height))
        cr.translate((room_w - width * scale) / 2.0,
                     (room_h - height * scale) / 2.0)
        cr.set_source_rgb(*page_rgb)
        cr.rectangle(0, 0, width * scale, height * scale)
        cr.fill()
        cr.select_font_face("Sans")
        page = plan["pages"][current["page"]]
        for cell in page["cells"]:
            k = cell["border"]
            if k:
                cr.set_source_rgb(*border_rgb)
                cr.rectangle((cell["x"] - k) * scale, (cell["y"] - k) * scale,
                             (cell["w"] + 2 * k) * scale,
                             (cell["h"] + 2 * k) * scale)
                cr.fill()
            cr.set_source_rgb(0.55, 0.70, 0.88)
            cr.rectangle(cell["x"] * scale, cell["y"] * scale,
                         cell["w"] * scale, cell["h"] * scale)
            cr.fill()
            text = sheet_caption(names[cell["index"]], cell["index"] + 1,
                                 len(names), opt)
            cr.set_source_rgb(*text_rgb)
            centred(cr, text, plan["caption_px"] * scale,
                    (cell["cell_x"] + cell["cell_w"] / 2.0) * scale,
                    cell["caption_y"] * scale, cell["cell_w"] * scale)
        cr.set_source_rgb(*text_rgb)
        if opt["title"].strip():
            centred(cr, opt["title"].strip(), plan["title_px"] * scale,
                    width * scale / 2.0, plan["title_y"] * scale,
                    (width - 2 * opt["margin"]) * scale)
        if opt["footer"]:
            centred(cr, _("Page %d of %d") % (page["number"], total),
                    plan["footer_px"] * scale, width * scale / 2.0,
                    plan["footer_y"] * scale,
                    (width - 2 * opt["margin"]) * scale)
        return False

    def show_page(index):
        current["page"] = index
        label.set_text(_("%d x %d px, %d columns x %d rows, page %d of %d") % (
            width, height, opt["columns"], plan["rows"], index + 1, total)
            + ("\n" + note if note else ""))
        area.queue_draw()

    area.connect("draw", draw)
    if total > 1:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.set_halign(Gtk.Align.CENTER)
        for text, step in ((_("_Previous page"), -1), (_("_Next page"), 1)):
            button = Gtk.Button.new_with_mnemonic(text)
            button.connect("clicked", lambda _b, step=step: show_page(
                (current["page"] + step) % total))
            row.pack_start(button, False, False, 0)
        box.pack_start(row, False, False, 0)
    box.pack_start(area, True, True, 0)
    box.pack_start(label, False, False, 4)
    show_page(0)
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    if response == Gtk.ResponseType.OK:
        return "build"
    return "back" if response == 1 else "cancel"


def run_sheet(procedure, run_mode, image, drawables, config, data):
    def finish(status, message=None):
        error = GLib.Error(message) if message else None
        return procedure.new_return_values(status, error)

    interactive = run_mode == Gimp.RunMode.INTERACTIVE
    if interactive:
        GimpUi.init(SHEET_PROC)
    ask = interactive
    while True:
        action = "build"
        if ask:
            action = sheet_dialog(procedure, config)
            if action is None:
                return finish(Gimp.PDBStatusType.CANCEL)
        layers = collect_layers(image.get_layers(),
                                config.get_property("include-hidden"))
        opt = read_sheet_options(config)
        try:
            if not layers:
                raise LayoutError(_("There are no photo layers to use."))
            names = {id(l): l.get_name() for l in layers}
            order = opt["order"]
            if order == "bottom":
                layers.reverse()
            elif order in ("name-az", "name-za"):
                layers.sort(key=lambda l: natural_key(l.get_name()),
                            reverse=(order == "name-za"))
            plan = sheet_plan([(l.get_width(), l.get_height())
                               for l in layers], opt)
            if action == "preview":
                answer = sheet_preview(plan, opt,
                                       [names[id(l)] for l in layers], config,
                                       census_note(image, layers))
                if answer == "cancel":
                    return finish(Gimp.PDBStatusType.CANCEL)
                if answer == "back":
                    ask = True
                    continue
            break
        except LayoutError as problem:
            if not interactive:
                return finish(Gimp.PDBStatusType.EXECUTION_ERROR,
                              str(problem))
            Gimp.message(str(problem))
            ask = True
    ordered_names = [names[id(l)] for l in layers]
    font = config.get_property("font") or Gimp.context_get_font()
    for page in plan["pages"]:
        Gimp.progress_init(_("Contact sheet: page %d of %d") % (
            page["number"], len(plan["pages"])))
        build_sheet(image, layers, ordered_names, plan, page, config, opt,
                    font)
    Gimp.progress_end()
    if interactive and plan["max_percent"] > 100.5:
        Gimp.message(_("Some photos were enlarged, up to %.0f%%, to fill their "
                     "boxes, and may look soft. Use fewer columns and rows "
                       "to make the boxes smaller.") % plan["max_percent"])
    return finish(Gimp.PDBStatusType.SUCCESS)


def make_sheet_procedure(plugin, name):
    proc = Gimp.ImageProcedure.new(
        plugin, name, Gimp.PDBProcType.PLUGIN, run_sheet, None)
    proc.set_image_types("*")
    proc.set_sensitivity_mask(
        Gimp.ProcedureSensitivityMask.DRAWABLE |
        Gimp.ProcedureSensitivityMask.DRAWABLES |
        Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
    proc.set_menu_label(_("Contact _Sheet..."))
    proc.add_menu_path(MENU_PATH)
    proc.set_documentation(
        _("Make contact sheets from all layers"),
        _("Puts every layer, uncropped, into a grid of captioned boxes, page "
          "after page, as new flattened images."), name)
    proc.set_attribution("Patrice Laborda (PixLab)",
                         "\u00a9 2026 Patrice Laborda, GNU GPL v3 - "
                         "https://github.com/PatLabGit/GIMP-Stuff", "2026")
    rw = GObject.ParamFlags.READWRITE

    def choice(prop, label, entries, default, hint=""):
        proc.add_choice_argument(prop, label, hint, make_choice(entries),
                                 default, rw)

    def integer(prop, label, low, high, default, hint=""):
        proc.add_int_argument(prop, label, hint, low, high, default, rw)

    def boolean(prop, label, default, hint=""):
        proc.add_boolean_argument(prop, label, hint, default, rw)

    choice("preset", _("Page size"), [
        ("a0", "A0"), ("a1", "A1"), ("a2", "A2"), ("a3", "A3"),
        ("a4", "A4"), ("a5", "A5"), ("a6", "A6"),
        ("letter", _("US Letter (8.5 x 11 in)")),
        ("legal", _("US Legal (8.5 x 14 in)")),
        ("tabloid", _("US Tabloid (11 x 17 in)")),
        ("executive", _("US Executive (7.25 x 10.5 in)")),
        ("hd", _("Screen: HD 1280 x 720")),
        ("fullhd", _("Screen: Full HD 1920 x 1080")),
        ("qhd", _("Screen: QHD 2560 x 1440")),
        ("uhd", _("Screen: UHD 4K 3840 x 2160")),
        ("uhd8k", _("Screen: 8K 7680 x 4320")),
        ("square", _("Screen: square 1080")),
        ("custom", _("Custom (width and height below)"))], "a4")
    choice("orientation", _("Orientation"), [
        ("portrait", _("Portrait")), ("landscape", _("Landscape"))], "portrait")
    integer("dpi", "DPI", 72, 1200, 300)
    integer("canvas-width", _("Page width (px)"), 100, MAX_SIDE, 2480)
    integer("canvas-height", _("Page height (px)"), 100, MAX_SIDE, 3508)
    Gegl.init(None)
    proc.add_color_argument("background-colour", _("Page colour"), "", True,
                            Gegl.Color.new("white"), rw)
    integer("margin", _("Outer margin (px)"), 0, 500, 100)
    integer("spacing", _("Space between boxes (px)"), 0, 300, 20)
    integer("columns", _("Columns"), 1, 30, 5)
    integer("rows", _("Rows"), 1, 40, 6,
            _("With 'Number of pages' the rows are worked out for you"))
    choice("pages-mode", _("Pages"), [
        ("auto", _("As many as needed: columns x rows per page")),
        ("count", _("A number of pages: rows are adjusted"))], "auto")
    integer("page-count", _("Number of pages"), 1, MAX_SHEET_PAGES, 2)
    boolean("one-per-page", _("One photo per page, repeated to fill the grid"),
            False, _("Every page shows one photo again and again"))
    choice("photo-order", _("Photo order"), [
        ("layers", _("Layer order, top layer first")),
        ("bottom", _("Layer order, bottom layer first")),
        ("name-az", _("By layer name, A to Z")),
        ("name-za", _("By layer name, Z to A"))], "layers")
    choice("interpolation", _("Resize quality"), [
        ("none", _("None")), ("linear", _("Linear")), ("cubic", _("Cubic")),
        ("nohalo", "NoHalo"), ("lohalo", "LoHalo")], "cubic")
    integer("border-width", _("Border around photos (px)"), 0, 50, 0,
            _("0 means no border"))
    proc.add_color_argument("border-colour", _("Border colour"), "", True,
                            Gegl.Color.new("black"), rw)
    boolean("include-hidden", _("Include hidden layers"), False)
    boolean("caption-name", _("Caption: layer name (file name)"), True)
    boolean("caption-extension", _("Show the extension (.jpg)"), False)
    boolean("caption-number", _("Caption: number x / out of y"), False)
    integer("caption-size", _("Caption size (% of box height)"), 2, 20, 7)
    default_font = None
    try:
        default_font = Gimp.Font.get_by_name("Sans-serif")
    except Exception:
        pass
    proc.add_font_argument("font", _("Font"), "", True, default_font, True, rw)
    proc.add_color_argument("text-colour", _("Text colour"), "", True,
                            Gegl.Color.new("black"), rw)
    proc.add_string_argument("title", _("Title (at the top of each page)"), "",
                             "", rw)
    integer("title-size", _("Title size (% of page height)"), 1, 15, 4)
    boolean("page-footer", _("Footer: Page i of N"), True)
    return proc


# ---------------------------------------------------------------------------
# Shape Photos: give every photo its own shape
# ---------------------------------------------------------------------------

SHAPES_PROC = "python-fu-shape-photos"
MENU_PATH = "<Image>/Filters/Combine/Collage Montage & Shape"
SP_BUILT_IN = ("circle", "rectangle", "diamond", "triangle", "hexagon",
               "polygon", "star", "heart", "flower")
SP_RATIOS = {"square": 1.0, "4:3": 4 / 3.0, "3:4": 3 / 4.0,
             "16:9": 16 / 9.0, "9:16": 9 / 16.0}
SP_CROP = {"centre": 0.5, "high": 0.3, "top": 0.0}
SP_GRID = 96


def sp_round_polygon(points, roundness):
    """A closed outline with rounded corners. Roundness goes from 0 to 100."""
    if roundness <= 0:
        return list(points)
    out, count = [], len(points)
    for i in range(count):
        before, here, after = points[i - 1], points[i], points[(i + 1) % count]
        d1 = (before[0] - here[0], before[1] - here[1])
        d2 = (after[0] - here[0], after[1] - here[1])
        l1, l2 = math.hypot(*d1), math.hypot(*d2)
        if l1 < 1e-9 or l2 < 1e-9:
            out.append(here)
            continue
        cut = min(l1, l2) * 0.5 * roundness / 100.0
        a = (here[0] + d1[0] / l1 * cut, here[1] + d1[1] / l1 * cut)
        b = (here[0] + d2[0] / l2 * cut, here[1] + d2[1] / l2 * cut)
        for k in range(9):
            t = k / 8.0
            out.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * here[0] +
                        t * t * b[0],
                        (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * here[1] +
                        t * t * b[1]))
    return out


def sp_outline(kind, points, rotation, roundness):
    """The shape as a closed outline that exactly fills a box from -1 to 1."""
    def ring(count, start, radius=1.0):
        return [(radius * math.cos(math.radians(start + 360.0 * i / count)),
                 radius * math.sin(math.radians(start + 360.0 * i / count)))
                for i in range(count)]

    points = max(3, min(int(points), 12))
    if kind == "circle":
        shape = ring(180, 0)
    elif kind == "rectangle":
        shape = sp_round_polygon([(-1, -1), (1, -1), (1, 1), (-1, 1)],
                                 roundness)
    elif kind == "diamond":
        shape = sp_round_polygon([(0, -1), (1, 0), (0, 1), (-1, 0)],
                                 roundness)
    elif kind == "triangle":
        shape = sp_round_polygon(ring(3, -90), roundness)
    elif kind == "hexagon":
        shape = sp_round_polygon(ring(6, 0), roundness)
    elif kind == "polygon":
        shape = sp_round_polygon(ring(points, -90), roundness)
    elif kind == "star":
        inner = max(0.35, min(0.7, 0.4 + 0.02 * (points - 5)))
        tips = []
        for i in range(points * 2):
            angle = math.radians(-90 + 180.0 * i / points)
            radius = 1.0 if i % 2 == 0 else inner
            tips.append((radius * math.cos(angle), radius * math.sin(angle)))
        shape = sp_round_polygon(tips, roundness)
    elif kind == "heart":
        shape = []
        for i in range(240):
            t = 2 * math.pi * i / 240.0
            shape.append((16 * math.sin(t) ** 3,
                          -(13 * math.cos(t) - 5 * math.cos(2 * t) -
                            2 * math.cos(3 * t) - math.cos(4 * t))))
    elif kind == "flower":
        shape = []
        for i in range(360):
            t = 2 * math.pi * i / 360.0
            r = 0.3 + 0.7 * abs(math.cos(points * t / 2.0))
            shape.append((r * math.cos(t - math.pi / 2),
                          r * math.sin(t - math.pi / 2)))
    else:
        raise LayoutError(_("Unknown shape: %s") % kind)
    if rotation % 360:
        c, s = math.cos(math.radians(rotation)), math.sin(
            math.radians(rotation))
        shape = [(x * c - y * s, x * s + y * c) for x, y in shape]
    xs, ys = [p[0] for p in shape], [p[1] for p in shape]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    return [((x - x0) / (x1 - x0) * 2 - 1, (y - y0) / (y1 - y0) * 2 - 1)
            for x, y in shape]


def sp_cells(outline, n=SP_GRID):
    """Which cells of an n x n grid over the box lie completely inside.

    A cell only counts when it is inside at its top, middle and bottom, so
    thin points (the notch of a heart) are never cut into the photo."""
    rows, count = [], len(outline)
    step = 2.0 / n
    for j in range(n):
        row = None
        for part in (0.04, 0.5, 0.96):
            y = -1 + (j + part) * step
            xs = []
            for i in range(count):
                (x1, y1), (x2, y2) = outline[i], outline[(i + 1) % count]
                if (y1 <= y) != (y2 <= y):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            line = bytearray(n)
            for k in range(0, len(xs) - 1, 2):
                first = int(math.ceil((xs[k] + 1) * n / 2.0 - 1e-9))
                last = int(math.floor((xs[k + 1] + 1) * n / 2.0 + 1e-9))
                for i in range(max(0, first), min(n, last)):
                    line[i] = 1
            row = line if row is None else bytearray(
                a & b for a, b in zip(row, line))
        rows.append(row)
    return rows


def sp_sums(rows, n=SP_GRID):
    """Running totals, so any rectangle of cells can be counted at once."""
    table = [[0] * (n + 1) for _ in range(n + 1)]
    for j in range(n):
        run = 0
        for i in range(n):
            run += rows[j][i]
            table[j + 1][i + 1] = table[j][i + 1] + run
    return table


def sp_fit(table, ratio, n=SP_GRID):
    """The biggest centred-ish rectangle that lies inside the shape.

    'ratio' is its width over its height measured in box units. Returns
    (half width in box units, centre x, centre y); the box is -1 to 1."""
    offsets = [k * 0.1 for k in range(-7, 8)]

    def inside(u):
        v = u / ratio
        for cy in offsets:
            j0 = int(math.floor((cy - v + 1) * n / 2.0))
            j1 = int(math.ceil((cy + v + 1) * n / 2.0))
            if j0 < 0 or j1 > n or j1 <= j0:
                continue
            for cx in offsets:
                i0 = int(math.floor((cx - u + 1) * n / 2.0))
                i1 = int(math.ceil((cx + u + 1) * n / 2.0))
                if i0 < 0 or i1 > n or i1 <= i0:
                    continue
                total = (table[j1][i1] - table[j0][i1] - table[j1][i0] +
                         table[j0][i0])
                if total == (i1 - i0) * (j1 - j0):
                    return cx, cy
        return None

    low, high, best = 0.0, min(1.0, ratio), None
    for _ in range(14):
        mid = (low + high) / 2.0
        got = inside(mid)
        if got:
            low, best = mid, (mid, got[0], got[1])
        else:
            high = mid
    if best is None:
        return 0.05, 0.0, 0.0
    return best[0] * 0.99, best[1], best[2]


def sp_boxes(sizes, spec, fit_for):
    """Tile box (width, height) and placement for each photo.

    'sizes' are the photos' pixel sizes. Returns one dictionary each."""
    out, enlarged = [], 0.0
    for pw, ph in sizes:
        aspect = pw / float(ph)
        ratio = spec["ratio"] or aspect
        if ratio is None or ratio <= 0:
            ratio = aspect
        info = {}
        if spec["fit"] == "whole":
            u, cx, cy = fit_for(aspect / ratio)
            bw = pw / u
            info.update(u=u, cx=cx, cy=cy, aspect=aspect)
        else:
            bw = min(float(pw), ph * ratio)
        bh = bw / ratio
        if spec["size"] == "pixels":
            k = spec["pixels"] / max(bw, bh)
        elif spec["size"] == "percent":
            k = spec["percent"] / 100.0
        else:
            k = 1.0
        bw, bh = max(8, int(round(bw * k))), max(8, int(round(bh * k)))
        if spec["fit"] == "whole":
            scale = info["u"] * bw / float(pw)
        else:
            scale = max(bw / float(pw), bh / float(ph))
        enlarged = max(enlarged, scale)
        info.update(bw=bw, bh=bh)
        out.append(info)
    return out, enlarged


def sp_shelves(boxes, gap):
    """Positions that lay the tiles out in rows. Returns (positions, w, h)."""
    total = sum((b["bw"] + gap) * (b["bh"] + gap) for b in boxes)
    width = max(max(b["bw"] for b in boxes) + 2 * gap,
                int(math.sqrt(total) * 1.4))
    while True:
        x = y = gap
        row_h, spots = 0, []
        for b in boxes:
            if x + b["bw"] + gap > width and x > gap:
                x, y, row_h = gap, y + row_h + gap, 0
            spots.append((x, y))
            x += b["bw"] + gap
            row_h = max(row_h, b["bh"])
        height = y + row_h + gap
        if height <= MAX_SIDE or width >= MAX_SIDE:
            break
        width = min(MAX_SIDE, int(width * 1.5))
    return spots, width, min(height, MAX_SIDE)


def sp_select(image, spec, x, y, bw, bh):
    """Select the shape in the tile at (x, y). Crisp, anti-aliased."""
    Gimp.context_set_antialias(True)
    Gimp.context_set_feather(False)
    kind = spec["kind"]
    turned = spec["rotation"] % 360
    if kind == "circle":
        image.select_ellipse(Gimp.ChannelOps.REPLACE, x, y, bw, bh)
    elif kind == "rectangle" and not turned:
        if spec["roundness"] > 0:
            r = spec["roundness"] / 100.0 * min(bw, bh) / 2.0
            image.select_round_rectangle(Gimp.ChannelOps.REPLACE, x, y,
                                         bw, bh, r, r)
        else:
            image.select_rectangle(Gimp.ChannelOps.REPLACE, x, y, bw, bh)
    else:
        segs = []
        for px, py in spec["outline"]:
            segs += [x + (px + 1) * bw / 2.0, y + (py + 1) * bh / 2.0]
        try:
            image.select_polygon(Gimp.ChannelOps.REPLACE, segs)
        except TypeError:
            image.select_polygon(Gimp.ChannelOps.REPLACE, len(segs), segs)


def sp_blur(layer, amount):
    try:
        blur = Gimp.DrawableFilter.new(layer, "gegl:gaussian-blur", "")
        config = blur.get_config()
        config.set_property("std-dev-x", float(amount))
        config.set_property("std-dev-y", float(amount))
        layer.merge_filter(blur)
    except Exception:
        pass                         # a sharp copy is better than none


def sp_tile(image, layer, spec, box, x, y):
    """Shape one photo. 'layer' is in the image. Returns the finished layer."""
    name, tag = layer.get_name(), layer.get_color_tag()
    pw, ph = layer.get_width(), layer.get_height()
    bw, bh = box["bw"], box["bh"]
    Gimp.Selection.none(image)

    def cover(item):
        s = max(bw / float(pw), bh / float(ph))
        nw, nh = max(bw, int(math.ceil(pw * s))), max(bh,
                                                      int(math.ceil(ph * s)))
        item.scale(nw, nh, False)
        item.add_alpha()
        item.resize(bw, bh, -((nw - bw) // 2),
                    -int((nh - bh) * SP_CROP[spec["crop"]]))
        item.set_offsets(x, y)

    extra = None
    if spec["fit"] == "fill":
        cover(layer)
    else:
        if spec["empty"] == "blur":
            extra = Gimp.Layer.new_from_drawable(layer, image)
            image.insert_layer(extra, layer.get_parent(),
                               image.get_item_position(layer) + 1)
        sw = max(1, int(round(box["u"] * bw)))
        sh = max(1, int(round(sw * ph / float(pw))))
        layer.scale(sw, sh, False)
        layer.add_alpha()
        layer.resize(bw, bh,
                     int(round((box["cx"] + 1) * bw / 2.0 - sw / 2.0)),
                     int(round((box["cy"] + 1) * bh / 2.0 - sh / 2.0)))
        layer.set_offsets(x, y)
        if spec["empty"] == "blur":
            pw, ph = extra.get_width(), extra.get_height()
            cover(extra)
            sp_blur(extra, 0.04 * max(bw, bh))
        elif spec["empty"] in ("colour", "gradient"):
            extra = Gimp.Layer.new(image, "fill", bw, bh,
                                   Gimp.ImageType.RGBA_IMAGE, 100.0,
                                   Gimp.LayerMode.NORMAL)
            image.insert_layer(extra, layer.get_parent(),
                               image.get_item_position(layer) + 1)
            fill_frame(extra, {"border_fill": spec["empty"],
                               "gradient_shape": spec["gradient_shape"],
                               "border_color": spec["colour"]}, bw, bh)
            extra.set_offsets(x, y)
        if extra is not None:
            layer = image.merge_down(layer,
                                     Gimp.MergeType.CLIP_TO_BOTTOM_LAYER)
    # The cut: the outline is drawn for this tile's own size.
    if spec["mask"] is not None:
        mask = Gimp.Layer.new_from_drawable(spec["mask"], image)
        image.insert_layer(mask, None, 0)
        mask.scale(bw, bh, False)
        mask.set_offsets(x, y)
        image.select_item(Gimp.ChannelOps.REPLACE, mask)
        image.remove_layer(mask)
    else:
        sp_select(image, spec, x, y, bw, bh)
    Gimp.Selection.invert(image)
    if not layer.has_alpha():
        layer.add_alpha()
    layer.edit_clear()
    Gimp.Selection.none(image)
    layer.set_name(name)
    layer.set_color_tag(tag)
    return layer


def sp_custom_grid(source, kind):
    """The cells of a shape drawn by the user, without drawing anything.

    Returns (cells, (x, y, width, height) of the shape in the image, the
    shape's proportions, the smooth picture (width, height, bytes) that
    the preview draws)."""
    grid = read_shape(source, kind)
    gw, gh, cell = grid["gw"], grid["gh"], grid["cell"]
    soft = grid["mask"]
    # The box reaches as far as the faint, soft edge of the shape (not only
    # its solid part), otherwise the cut would end in a flat line there.
    faint = bytes(1 if v >= 3 else 0 for v in range(256))
    spans = []
    for r in range(gh):
        line = bytes(soft[r * gw:(r + 1) * gw]).translate(faint)
        first = line.find(b"\x01")
        if first >= 0:
            spans.append((r, first, line.rfind(b"\x01") + 1))
    y0, y1 = max(0, spans[0][0] - 1), min(gh, spans[-1][0] + 2)
    x0 = max(0, min(sp[1] for sp in spans) - 1)
    x1 = min(gw, max(sp[2] for sp in spans) + 1)
    n = SP_GRID
    cells = []
    for j in range(n):
        gy = min(gh - 1, y0 + int((j + 0.5) * (y1 - y0) / n))
        line = bytearray(n)
        for i in range(n):
            gx = min(gw - 1, x0 + int((i + 0.5) * (x1 - x0) / n))
            line[i] = 1 if grid["mask"][gy * gw + gx] > 127 else 0
        cells.append(line)
    sx, sy = grid["ox"] + x0 * cell, grid["oy"] + y0 * cell
    sw, sh = (x1 - x0) * cell, (y1 - y0) * cell
    picture = (x1 - x0, y1 - y0, b"".join(
        bytes(soft[r * gw + x0:r * gw + x1]) for r in range(y0, y1)))
    return cells, (sx, sy, sw, sh), sw / float(sh), picture


def sp_custom_mask(source, image, kind, rect):
    """A hidden layer in 'image' that holds the user's shape for cutting."""
    got = _mask_layer_from_source(source, image, kind)
    if got is None:
        raise LayoutError(_("The shape could not be read."))
    base, lx, ly = got
    sx, sy, sw, sh = rect
    base.resize(max(1, int(sw)), max(1, int(sh)),
                -int(sx - lx), -int(sy - ly))
    base.set_visible(False)
    return base


def read_shape_options(config):
    names = {
        "kind": "shape-kind", "points": "shape-points",
        "rotation": "shape-rotation", "roundness": "shape-roundness",
        "proportion": "proportion", "fit": "fit-mode", "empty": "empty-fill",
        "crop": "crop-position", "size": "tile-size",
        "pixels": "tile-pixels", "percent": "tile-percent",
        "output": "output", "gap": "tile-gap",
        "hidden": "include-hidden", "interpolation": "interpolation"}
    spec = {key: config.get_property(prop) for key, prop in names.items()}
    spec["colour"] = config.get_property("empty-colour")
    spec["gradient_shape"] = config.get_property("gradient-shape")
    return spec


def shape_plan(sizes, offsets, full, spec, cells):
    """Where every shaped photo goes. Plain arithmetic, nothing is drawn.

    'sizes' and 'offsets' belong to the layers, 'full' is the image size."""
    table = sp_sums(cells)
    cache = {}

    def fit_for(ratio):
        key = round(ratio, 2)
        if key not in cache:
            cache[key] = sp_fit(table, ratio)
        return cache[key]

    boxes, biggest = sp_boxes(sizes, spec, fit_for)
    plan = {"boxes": boxes, "biggest": biggest, "cells": cells,
            "grew": False, "shift": (0, 0), "full": full, "rect": None,
            "picture": None}
    if spec["output"] == "side":
        spots, width, height = sp_shelves(boxes, spec["gap"])
        plan.update(spots=spots, canvas=(width, height))
        return plan
    spots = [(int(lx + w / 2.0 - b["bw"] / 2.0),
              int(ly + h / 2.0 - b["bh"] / 2.0))
             for (w, h), (lx, ly), b in zip(sizes, offsets, boxes)]
    # A selection cannot leave the canvas, so the canvas grows to hold
    # every shaped photo (like Image > Fit Canvas to Layers).
    full_w, full_h = full
    x0 = min([0] + [sx for sx, sy in spots])
    y0 = min([0] + [sy for sx, sy in spots])
    x1 = max([full_w] + [sx + b["bw"] for (sx, sy), b in zip(spots, boxes)])
    y1 = max([full_h] + [sy + b["bh"] for (sx, sy), b in zip(spots, boxes)])
    canvas = (full_w, full_h)
    if x0 < 0 or y0 < 0 or x1 > full_w or y1 > full_h:
        canvas = (int(x1 - x0), int(y1 - y0))
        spots = [(sx - x0, sy - y0) for sx, sy in spots]
        plan.update(grew=True, shift=(x0, y0))
    plan.update(spots=spots, canvas=canvas)
    return plan


def shape_setup(image, layers, spec):
    """The shape and the place of every photo (nothing is drawn yet)."""
    kind, rect, picture = spec["kind"], None, None
    if kind in SP_BUILT_IN:
        spec["outline"] = sp_outline(kind, spec["points"], spec["rotation"],
                                     spec["roundness"])
        cells, ratio = sp_cells(spec["outline"]), None
    else:
        cells, rect, drawn, picture = sp_custom_grid(image, kind)
        ratio = drawn if spec["proportion"] == "drawn" else None
    if spec["proportion"] in SP_RATIOS:
        ratio = SP_RATIOS[spec["proportion"]]
    spec["ratio"] = ratio
    sizes = [(l.get_width(), l.get_height()) for l in layers]
    offsets = [tuple(l.get_offsets()[1:]) for l in layers]
    plan = shape_plan(sizes, offsets, (image.get_width(), image.get_height()),
                      spec, cells)
    plan["rect"], plan["picture"] = rect, picture
    return plan


COLOURS = [(0.95, 0.77, 0.36), (0.49, 0.74, 0.55),
           (0.40, 0.62, 0.80), (0.62, 0.50, 0.74)]


def shape_preview(plan, spec, note=""):
    """The shaped photos as outlines on the finished canvas.

    Returns 'build', 'back' or 'cancel'."""
    width, height = plan["canvas"]
    boxes, spots = plan["boxes"], plan["spots"]
    dialog = Gtk.Dialog(title=_("Shape Photos preview"))
    dialog.add_button(_("_Back to settings"), 1)
    dialog.add_button(_("_Shape photos"), Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_spacing(8)
    start = min(800.0 / width, 400.0 / height)
    size = (int(width * start) + 40, int(height * start) + 160)
    size = preview_size("shapes", dialog, size)
    remember_preview_size("shapes", dialog)
    dialog.set_default_size(*size)
    area = Gtk.DrawingArea()
    area.set_size_request(240, 160)
    area.set_hexpand(True)
    area.set_vexpand(True)

    outline = spec.get("outline")        # a built-in shape: its outline
    runs = []                            # your own shape: rows of cells
    if outline is None:
        for j, row in enumerate(plan["cells"]):
            i = 0
            while i < len(row):
                if row[i]:
                    k = i
                    while k < len(row) and row[k]:
                        k += 1
                    runs.append((j, i, k))
                    i = k
                else:
                    i += 1
    cell_count = len(plan["cells"])
    pattern, kept, picture = None, [], plan["picture"]
    if picture is not None:              # your own shape: the smooth picture
        try:
            import cairo
            pw, ph, data = picture
            stride = cairo.ImageSurface.format_stride_for_width(
                cairo.FORMAT_A8, pw)
            buffer = bytearray(stride * ph)
            for row in range(ph):
                buffer[row * stride:row * stride + pw] = \
                    data[row * pw:(row + 1) * pw]
            surface = cairo.ImageSurface.create_for_data(
                buffer, cairo.FORMAT_A8, pw, ph, stride)
            pattern = cairo.SurfacePattern(surface)
            pattern.set_filter(cairo.FILTER_BEST)
            kept = [buffer, surface]     # must stay alive while drawing
        except Exception:
            pattern = None               # the blocky cells are used

    def trace(cr, x, y, w, h):
        if w < 4 or h < 4:
            cr.rectangle(x, y, w, h)
        elif outline is not None:
            for k, (px, py) in enumerate(outline):
                point = (x + (px + 1) * w / 2.0, y + (py + 1) * h / 2.0)
                if k == 0:
                    cr.move_to(*point)
                else:
                    cr.line_to(*point)
            cr.close_path()
        else:
            for j, i0, i1 in runs:
                cr.rectangle(x + i0 * w / cell_count,
                             y + j * h / cell_count,
                             (i1 - i0) * w / cell_count + 0.5,
                             h / cell_count + 0.5)

    def draw(widget, cr):
        room_w, room_h = widget.get_allocated_width(), \
            widget.get_allocated_height()
        scale = min(room_w / float(width), room_h / float(height))
        cr.translate((room_w - width * scale) / 2.0,
                     (room_h - height * scale) / 2.0)
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(0, 0, width * scale, height * scale)
        cr.fill()
        if plan["grew"]:                 # where the old canvas was
            full_w, full_h = plan["full"]
            cr.set_source_rgb(0.55, 0.55, 0.55)
            cr.set_dash([6, 4])
            cr.set_line_width(1)
            cr.rectangle(-plan["shift"][0] * scale, -plan["shift"][1] * scale,
                         full_w * scale, full_h * scale)
            cr.stroke()
            cr.set_dash([])
        for index, (info, (x, y)) in enumerate(zip(boxes, spots)):
            bx, by = x * scale, y * scale
            bw, bh = info["bw"] * scale, info["bh"] * scale
            red, green, blue = COLOURS[index % len(COLOURS)]
            cr.set_source_rgba(red, green, blue, 0.6)
            if pattern is not None and bw >= 4 and bh >= 4:
                cr.save()                # your own shape, smooth edges
                cr.translate(bx, by)
                cr.scale(bw / float(picture[0]), bh / float(picture[1]))
                cr.mask(pattern)
                cr.restore()
            else:
                trace(cr, bx, by, bw, bh)
                if outline is not None:
                    cr.fill_preserve()
                    cr.set_source_rgba(0.2, 0.2, 0.2, 0.8)
                    cr.set_line_width(1)
                    cr.stroke()
                else:
                    cr.fill()
            if "u" in info and bw >= 6:  # the whole photo inside the shape
                iw = info["u"] * bw
                ih = iw / info["aspect"]
                cr.set_source_rgba(1, 1, 1, 0.55)
                cr.rectangle(bx + (info["cx"] + 1) * bw / 2.0 - iw / 2.0,
                             by + (info["cy"] + 1) * bh / 2.0 - ih / 2.0,
                             iw, ih)
                cr.fill()
        return False

    lines = [_("%d shaped photos, result: %d x %d px") % (
        len(boxes), width, height)]
    if plan["grew"]:
        lines.append(_("The canvas grows from %d x %d px to hold every "
                       "shaped photo.") % tuple(plan["full"]))
    if spec["output"] == "side":
        memory = (width * height + sum(
            b["bw"] * b["bh"] for b in boxes)) * 4 / 1024.0 ** 3
        lines.append(_("Pixel memory at 8 bits: at least %.1f GB") % memory)
    if plan["biggest"] > 1.01:
        lines.append(_("Some photos were enlarged, up to %.0f%%, and may "
                       "look soft. Choose a smaller tile size.") %
                     (plan["biggest"] * 100))
    if note:
        lines.append(note)
    label = Gtk.Label(label="\n".join(lines))
    label.set_line_wrap(True)
    area.connect("draw", draw)
    box.pack_start(area, True, True, 0)
    box.pack_start(label, False, False, 4)
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    if response == Gtk.ResponseType.OK:
        return "build"
    return "back" if response == 1 else "cancel"


def run_shapes(procedure, run_mode, image, drawables, config, data):
    def finish(status, message=None):
        error = GLib.Error(message) if message else None
        return procedure.new_return_values(status, error)

    interactive = run_mode == Gimp.RunMode.INTERACTIVE
    if interactive:
        GimpUi.init(SHAPES_PROC)
    ask = interactive
    while True:
        action = "build"
        if ask:
            action = shape_dialog(procedure, config)
            if action is None:
                return finish(Gimp.PDBStatusType.CANCEL)
        spec = read_shape_options(config)
        kind = spec["kind"]
        custom = kind not in SP_BUILT_IN
        try:
            layers = collect_layers(image.get_layers(), spec["hidden"])
            if custom and kind == "layer":
                top = shape_layer_of(image).get_id()
                layers = [l for l in layers if l.get_id() != top]
            if not layers:
                raise LayoutError(_("There are no photo layers to shape."))
            plan = shape_setup(image, layers, spec)
            if action == "preview":
                answer = shape_preview(plan, spec, census_note(
                    image, layers, custom and kind == "layer"))
                if answer == "cancel":
                    return finish(Gimp.PDBStatusType.CANCEL)
                if answer == "back":
                    ask = True
                    continue
            break
        except LayoutError as problem:
            if not interactive:
                return finish(Gimp.PDBStatusType.EXECUTION_ERROR,
                              str(problem))
            Gimp.message(str(problem))
            ask = True
    in_place = spec["output"] == "current"
    side = spec["output"] == "side"
    boxes, spots, biggest = plan["boxes"], plan["spots"], plan["biggest"]
    Gimp.context_push()
    new_image, mask = None, None
    try:
        target = image
        if not in_place:
            target = Gimp.Image.new_with_precision(
                64 if side else image.get_width(),
                64 if side else image.get_height(),
                Gimp.ImageBaseType.RGB, image.get_precision())
            target.undo_disable()
            profile = image.get_color_profile()
            if image.get_base_type() == Gimp.ImageBaseType.RGB and profile:
                target.set_color_profile(profile)
            new_image = target
        else:
            image.undo_group_start()
        Gimp.context_set_interpolation(interpolation_type(
            spec["interpolation"]))
        Gimp.context_set_antialias(True)
        Gimp.context_set_feather(False)

        if custom:
            mask = sp_custom_mask(image, target, kind, plan["rect"])
        spec["mask"] = mask
        if side:
            target.resize(plan["canvas"][0], plan["canvas"][1], 0, 0)
        elif plan["grew"]:
            target.resize(plan["canvas"][0], plan["canvas"][1],
                          int(-plan["shift"][0]), int(-plan["shift"][1]))
        Gimp.progress_init(_("Shape Photos"))
        for i, (layer, box, spot) in enumerate(zip(layers, boxes, spots)):
            if not in_place:
                name, tag = layer.get_name(), layer.get_color_tag()
                layer = Gimp.Layer.new_from_drawable(layer, target)
                target.insert_layer(layer, None,
                                    len(target.get_layers()))
                layer.set_name(name)
                layer.set_color_tag(tag)
                layer.set_visible(True)
            sp_tile(target, layer, spec, box, spot[0], spot[1])
            Gimp.progress_update((i + 1) / float(len(layers)))
        if mask is not None:
            target.remove_layer(mask)
    except LayoutError as problem:
        if mask is not None:
            try:
                (new_image or image).remove_layer(mask)
            except Exception:
                pass
        if in_place:
            image.undo_group_end()
        Gimp.context_pop()
        return finish(Gimp.PDBStatusType.EXECUTION_ERROR, str(problem))
    if in_place:
        image.undo_group_end()
    else:
        new_image.undo_enable()
        Gimp.Display.new(new_image)
    Gimp.context_pop()
    Gimp.progress_end()
    Gimp.displays_flush()
    if interactive and biggest > 1.01:
        Gimp.message(_("Some photos were enlarged, up to %.0f%%, and may look "
                     "soft. Choose a smaller tile size.") % (biggest * 100))
    return finish(Gimp.PDBStatusType.SUCCESS)


SHAPE_TAB = [0]


def shape_dialog(procedure, config):
    """Returns None (cancel), 'build' or 'preview'."""
    dialog = GimpUi.ProcedureDialog.new(procedure, config, _("Shape Photos"))
    dialog.set_ok_label(_("_Shape photos"))
    dialog.set_size_request(560, -1)
    for name in ("shape-points", "shape-rotation", "shape-roundness",
                 "tile-pixels", "tile-percent", "tile-gap"):
        dialog.get_scale_entry(name, 1.0)
    tabs = (
        ("shape", _("Shape"), ["output", "shape-kind", "shape-points",
                               "shape-rotation", "shape-roundness",
                               "proportion"]),
        ("photos", _("Photos"), ["fit-mode", "crop-position", "empty-fill",
                                 "tile-size", "tile-pixels",
                                 "tile-percent", "tile-gap",
                                 "interpolation", "include-hidden"]),
    )
    custom, row_handlers = {}, []
    for tab, title, names in tabs:
        dialog.get_label(tab + "-title", title, False, False)
        if tab == "photos":
            fill_page(dialog, config, tab + "-page", names, ROWS_SHAPES,
                      custom, row_handlers)
            colour, combo = join_fill_row(dialog, config,
                                          custom["empty-fill"],
                                          "empty-colour")
            if colour is not None:
                custom["empty-colour"] = colour
                custom["gradient-shape"] = combo
        else:
            dialog.fill_box(tab + "-page", names)
    notebook = dialog.fill_notebook(
        "tabs", [tab + "-title" for tab, _, _ in tabs],
        [tab + "-page" for tab, _, _ in tabs])
    dialog.fill(["tabs"])
    if notebook is not None:
        notebook.set_current_page(SHAPE_TAB[0])

    wants_preview = [False]

    def ask_preview(_button):
        wants_preview[0] = True
        dialog.response(Gtk.ResponseType.OK)

    button = Gtk.Button.new_with_mnemonic(_("_Preview"))
    button.connect("clicked", ask_preview)
    dialog.get_content_area().pack_start(button, False, False, 6)
    button.show()

    def grey_out(*_args):
        kind = config.get_property("shape-kind")
        built = kind in SP_BUILT_IN
        fit = config.get_property("fit-mode")
        size = config.get_property("tile-size")
        empty = config.get_property("empty-fill")
        useful = {
            "shape-points": kind in ("polygon", "star", "flower"),
            "shape-rotation": built and kind != "circle",
            "shape-roundness": kind in ("rectangle", "diamond", "triangle",
                                        "hexagon", "polygon", "star"),
            "crop-position": fit == "fill",
            "empty-fill": fit == "whole",
            "empty-colour": fit == "whole" and empty == "colour",
            "gradient-shape": fit == "whole" and empty == "gradient",
            "tile-pixels": size == "pixels",
            "tile-percent": size == "percent",
            "tile-gap": config.get_property("output") == "side",
        }
        for name, ok in useful.items():
            widget = custom.get(name) or dialog.get_widget(
                name, GObject.TYPE_NONE)
            if widget:
                widget.set_sensitive(ok)
        for name, shown in (("empty-colour", empty != "gradient"),
                            ("gradient-shape", empty == "gradient")):
            widget = custom.get(name)           # same spot, one at a time
            if widget is not None:
                widget.set_visible(shown)

    grey_out()
    handlers = list(row_handlers)
    handlers += [config.connect("notify::" + n, grey_out)
                 for n in ("shape-kind", "fit-mode", "tile-size",
                           "empty-fill", "output")]
    accepted = dialog.run()
    if notebook is not None:
        SHAPE_TAB[0] = notebook.get_current_page()
    for handler in handlers:
        config.disconnect(handler)
    dialog.destroy()
    if not accepted:
        return None
    return "preview" if wants_preview[0] else "build"


def make_shapes_procedure(plugin, name):
    proc = Gimp.ImageProcedure.new(
        plugin, name, Gimp.PDBProcType.PLUGIN, run_shapes, None)
    proc.set_image_types("*")
    proc.set_sensitivity_mask(
        Gimp.ProcedureSensitivityMask.DRAWABLE |
        Gimp.ProcedureSensitivityMask.DRAWABLES |
        Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
    proc.set_menu_label(_("Shape _Photos..."))
    proc.add_menu_path(MENU_PATH)
    proc.set_documentation(
        _("Give every photo a shape"),
        _("Cuts every layer into a circle, heart, star or any other shape, "
          "each photo on its own layer."), name)
    proc.set_attribution("Patrice Laborda (PixLab)",
                         "\u00a9 2026 Patrice Laborda, GNU GPL v3 - "
                         "https://github.com/PatLabGit/GIMP-Stuff", "2026")
    rw = GObject.ParamFlags.READWRITE

    def choice(prop, label, entries, default, hint=""):
        proc.add_choice_argument(prop, label, hint, make_choice(entries),
                                 default, rw)

    def integer(prop, label, low, high, default, hint=""):
        proc.add_int_argument(prop, label, hint, low, high, default, rw)

    def boolean(prop, label, default, hint=""):
        proc.add_boolean_argument(prop, label, hint, default, rw)

    choice("shape-kind", _("Shape"), [
        ("circle", _("Circle (an ellipse for wide photos)")),
        ("rectangle", _("Rectangle (Roundness rounds the corners)")),
        ("diamond", _("Diamond")), ("triangle", _("Triangle")),
        ("hexagon", _("Hexagon")),
        ("polygon", _("Polygon (Points = number of sides)")),
        ("star", _("Star (Points = number of tips)")),
        ("heart", _("Heart")),
        ("flower", _("Flower (Points = number of petals)")),
        ("selection", _("Your selection")),
        ("path", _("Your path (the inside of it)")),
        ("layer", _("Your top layer (its opaque part)"))], "circle",
        _("Selection, path and top layer use the same rules as Collage "
          "Montage. The top layer is not shaped, it only gives the shape"))
    integer("shape-points", _("Points (sides, tips or petals)"), 3, 12, 5)
    integer("shape-rotation", _("Rotation (degrees)"), 0, 360, 0)
    integer("shape-roundness", _("Roundness of the corners (%)"), 0, 100, 0,
            _("0 keeps sharp corners, as in a crisp diamond"))
    choice("proportion", _("Proportions of the shape"), [
        ("photo", _("Same as each photo")), ("square", _("Square 1:1")),
        ("4:3", _("Landscape 4:3")), ("3:4", _("Portrait 3:4")),
        ("16:9", _("Wide 16:9")), ("9:16", _("Tall 9:16")),
        ("drawn", _("As drawn (your own shape only)"))], "photo",
        _("'Same as each photo' stretches the shape to the photo's "
          "proportions: a circle becomes an ellipse on a wide photo"))
    choice("fit-mode", _("Photo in the shape"), [
        ("fill", _("Fill the shape: the photo is cropped to fit")),
        ("whole", _("Whole photo inside the shape"))], "fill")
    choice("crop-position", _("Crop position"), [
        ("centre", _("Centre")),
        ("high", _("A little high (keeps faces)")),
        ("top", _("Top"))], "centre",
        _("Which part of the photo is kept when it has to be cropped"))
    choice("empty-fill", _("The empty part of the shape"), [
        ("blur", _("A blurred, enlarged copy of the photo")),
        ("colour", _("A colour")),
        ("gradient", _("Active gradient"))], "blur",
        _("A layer is always a rectangle, so the part of the shape the photo "
          "does not cover is filled"))
    Gegl.init(None)
    choice("gradient-shape", _("Gradient shape"), GRADIENT_LABELS, "linear",
           _("Shape of the gradient used for the empty part. The colours "
             "come from GIMP's active gradient"))
    proc.add_color_argument("empty-colour", _("Colour"), "", True,
                            Gegl.Color.new("white"), rw)
    choice("tile-size", _("Size of the shaped photos"), [
        ("own", _("Each photo keeps its own size")),
        ("pixels", _("All the same: longest side in pixels")),
        ("percent", _("Each photo scaled to a percentage"))], "own")
    integer("tile-pixels", _("Longest side (px)"), 16, 12000, 800)
    integer("tile-percent", _("Percentage of the original size"), 5, 400, 100)
    choice("output", _("Result"), [
        ("new", _("New image, layers in the same places")),
        ("side", _("New image, side by side (huge image, slower)")),
        ("current", _("This image (its layers are changed)"))], "new",
        _("'New image' keeps the photos where they are, on top of each "
          "other, so the image stays about as big as the original"))
    integer("tile-gap", _("Space between the photos (px)"), 0, 300, 20,
            _("Only for the side by side result"))
    choice("interpolation", _("Resize quality"), [
        ("none", _("None")), ("linear", _("Linear")), ("cubic", _("Cubic")),
        ("nohalo", "NoHalo"), ("lohalo", "LoHalo")], "cubic")
    boolean("include-hidden", _("Include hidden layers"), False)
    return proc


def make_choice(entries):
    choice = Gimp.Choice.new()
    for number, (nick, label) in enumerate(entries):
        choice.add(nick, number, label, "")
    return choice


class CollageMontage(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False

    def do_query_procedures(self):
        return [PROC_NAME, SHEET_PROC, SHAPES_PROC]

    def do_create_procedure(self, name):
        if name == SHEET_PROC:
            return make_sheet_procedure(self, name)
        if name == SHAPES_PROC:
            return make_shapes_procedure(self, name)
        proc = Gimp.ImageProcedure.new(
            self, name, Gimp.PDBProcType.PLUGIN, run, None)
        proc.set_image_types("*")
        proc.set_sensitivity_mask(
            Gimp.ProcedureSensitivityMask.DRAWABLE |
            Gimp.ProcedureSensitivityMask.DRAWABLES |
            Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        proc.set_menu_label(_("Collage Monta_ge..."))
        proc.add_menu_path(MENU_PATH)
        proc.set_documentation(
            _("Arrange all layers as a photo collage"),
            _("Packs every layer, without cropping or distortion, into a "
              "collage. Layers with a colour tag are favourites."), name)
        proc.set_attribution("Patrice Laborda (PixLab)",
                             "\u00a9 2026 Patrice Laborda, GNU GPL v3 - "
                             "https://github.com/PatLabGit/GIMP-Stuff", "2026")

        rw = GObject.ParamFlags.READWRITE

        def choice(prop, label, entries, default, hint=""):
            proc.add_choice_argument(prop, label, hint, make_choice(entries),
                                     default, rw)

        def integer(prop, label, low, high, default, hint=""):
            proc.add_int_argument(prop, label, hint, low, high, default, rw)

        def boolean(prop, label, default, hint=""):
            proc.add_boolean_argument(prop, label, hint, default, rw)

        choice("output", _("Output"), [
            ("new", _("New image")),
            ("current", _("Rearrange this image"))], "new")
        choice("preset", _("Canvas preset"), [
            ("a0", "A0"), ("a1", "A1"), ("a2", "A2"), ("a3", "A3"),
            ("a4", "A4"), ("square", _("Screen: square 1080")),
            ("fullhd", _("Screen: Full HD")), ("uhd", _("Screen: 4K")),
            ("custom", _("Custom (sliders)"))], "a2")
        choice("orientation", _("Orientation"), [
            ("portrait", _("Portrait")), ("landscape", _("Landscape"))], "portrait")
        integer("dpi", "DPI", 72, 1200, 300)
        choice("pages-mode", _("Split into pages"), [
            ("off", _("No: one collage")),
            ("per-page", _("By photos per page")),
            ("count", _("By number of pages"))], "off",
            _("Several pages are always made as new, flattened images"))
        integer("photos-per-page", _("Photos per page"), 4, 1000, 100)
        integer("page-count", _("Number of pages"), 2, MAX_PAGES, 2)
        choice("page-order", _("Photos on the pages"), [
            ("layers", _("In layer order")),
            ("mixed", _("Mixed: pages look alike"))], "layers")
        boolean("flatten", _("Flatten when done (photos on one layer)"), False,
                _("The background colour always stays on its own layer, so you "
                "can change it afterwards. Always on when there are several "
                  "pages, to save memory"))
        integer("canvas-width", _("Canvas width (px)"), 100, MAX_SIDE, 4961)
        integer("canvas-height", _("Canvas height (px)"), 100, MAX_SIDE, 7016)
        choice("sizing-mode", _("Photos sizing mode"), [
            ("auto-fit", _("Auto fit: keep canvas, calculate resize")),
            ("auto-canvas", _("Auto canvas: photo size % sets the canvas"))],
            "auto-fit",
            _("Auto canvas keeps the shape of the chosen canvas"))
        integer("resize-percent", _("Photo size (% of original)"), 1, 100, 50,
                _("Used by Auto canvas"))
        integer("balance", _("Size balancing (%)"), 0, 100, 0,
                _("For Mosaic, Balanced and Frame. 0 keeps relative sizes, "
                "100 makes areas about equal"))
        choice("interpolation", _("Resize quality"), [
            ("none", _("None")), ("linear", _("Linear")), ("cubic", _("Cubic")),
            ("nohalo", "NoHalo"), ("lohalo", "LoHalo")], "cubic")
        choice("arrangement", _("Arrangement"), [
            ("mosaic", _("Mosaic: free")),
            ("small-centre", _("Small in the centre")),
            ("big-centre", _("Big in the centre")),
            ("rings", _("Rings (60 photos or more)")),
            ("balanced", _("Balanced: big photos spread out")),
            ("frame", _("Frame (empty centre)")),
            ("grid", _("Grid: identical boxes")),
            ("scatter", _("Scattered prints: overlapping")),
            ("diamonds", _("Diamonds: diagonal mosaic"))], "mosaic")
        integer("centre-contrast", _("Size contrast (%)"), 150, 500, 300,
                _("Largest against smallest, for the centre and ring layouts"))
        integer("frame-opening", _("Frame opening (%)"), 10, 80, 45,
                _("Size of the empty centre, for Frame only"))
        choice("grid-shape", _("Grid box shape"), [
            ("auto", _("Auto: follows most photos")),
            ("landscape", _("Landscape")), ("portrait", _("Portrait")),
            ("square", _("Square"))], "auto")
        choice("grid-fit", _("Grid fit"), [
            ("borders", _("Borders: whole photo")),
            ("crop", _("Crop: fill the box"))], "borders")
        integer("scatter-overlap", _("Overlap (%)"), 0, 100, 30,
                _("How much the photos cover each other. Scattered prints only"))
        integer("scatter-rotation", _("Rotation, up to (degrees)"), 0, 45, 12,
                _("Each photo is turned left or right by a random angle"))
        boolean("scatter-outside", _("Allow photos outside the canvas"), False,
                _("Photos may stick out past the edge, like prints on a table"))
        choice("shape-source", _("Fill a shape"), [
            ("off", _("No shape")),
            ("selection", _("The current selection")),
            ("path", _("The path, as a shape (inside the outline)")),
            ("layer", _("The top layer: its opaque part")),
            ("path-line", _("The path, as a line (photos along it)"))], "off",
            _("The photos fill the shape and the result opens as a new image. "
              "For the top layer, put it last in the stack: it is not used as "
              "a photo."))
        choice("fill-style", _("Shape filling"), [
            ("rows", _("Tidy rows (best with 100 photos or more)")),
            ("scatter", _("Scattered prints (30 photos or more)"))], "rows",
            _("For a path line: Tidy rows is one neat row, Scattered prints "
              "spreads the photos loosely around the line"))
        choice("path-order", _("Order along the path"), [
            ("bottom", _("Bottom to top of the layer stack")),
            ("top", _("Top to bottom of the layer stack")),
            ("random", _("Random (follows the seed number)"))], "bottom",
            _("The first photo sits at the first point of the path"))
        boolean("path-follow", _("Turn photos to follow the path"), True)
        integer("path-rows", _("Rows along the path (1 to 3)"), 1, 3, 1,
                _("2 or 3 rows side by side. The photos zigzag along the path."))
        integer("path-spread", _("Spread across the path (%)"), 0, 100, 50,
                _("How far photos wander sideways from the line, as a share "
                "of the photo height. Scattered prints only"))
        choice("shape-edge", _("Shape edge"), [
            ("whole", _("Whole photos: nothing is cut")),
            ("cut", _("Cut to shape: photos reach the edge"))], "whole",
            _("Cut to shape trims the photos that cross the outline"))
        boolean("use-all", _("Use all photos, whatever it takes"), False,
                _("Normally the photos only go inside the shape. If they do "
                "not fit, you get a message. With this ticked, a second, "
                  "looser try shrinks the photos and lets some stick out of "
                  "the outline a little, so every photo is used. Tick Cut to "
                  "shape to trim the parts that stick out."))
        boolean("scatter-flatten", _("Flatten when done (photos on one layer)"),
                True,
                _("Untick to keep every photo on its own layer, so you can "
                "fine tune them. The background colour always stays on its "
                  "own layer. Several pages are always flattened."))
        integer("spacing", _("Space between photos (px)"), 0, 500, 10)
        integer("margin", _("Outer margin (px)"), 0, 500, 20)
        integer("favourite-size", _("Favourite size (%)"), 100, 300, 150,
                _("Layers with any colour tag are favourites. 150 = about 1.5 "
                "times wider and taller"))
        choice("favourite-position", _("Favourite position"), [
            ("arrangement", _("Follow the arrangement")),
            ("centre", _("Centre")), ("spread", _("Spread evenly"))],
            "arrangement")
        integer("diamond-size", _("Diamonds across (0 = automatic)"), 0, 60, 0,
                _("How many diamonds fit across the canvas. 0 chooses the size "
                "that matches your number of photos"))
        integer("diamond-big", _("Big diamonds (% of the photos)"), 0, 40, 15,
                _("Some pieces join 2 or 4 cells into a bigger photo. "
                "Favourites get the biggest ones"))
        choice("diamond-edges", _("Pieces at the canvas edge"), [
            ("cut", _("Keep them, cut by the edge")),
            ("whole", _("Whole diamonds only"))], "cut")
        integer("diamond-angle", _("Angle of the grid (degrees)"), 20, 70, 45,
                _("45 gives true diamonds"))
        choice("diamond-crop", _("Which part of the photo to keep"), [
            ("centre", _("Centre")), ("high", _("A little high (keeps faces)")),
            ("top", _("Top"))], "centre")
        boolean("add-background", _("Add a background colour"), True)

        Gegl.init(None)
        white = Gegl.Color.new("white")
        proc.add_color_argument("background-color", _("Background colour"), "",
                                True, white, rw)
        boolean("include-hidden", _("Include hidden layers"), False)
        integer("effort", _("Optimisation effort"), 1, 5, 2,
                _("Higher tries more layouts and takes longer"))
        integer("seed", _("Seed number (0 to 999999)"), 0, 999999, 1,
                _("The seed number affects the randomisation of the photo "
                "arrangement and placement on the canvas. The same number, "
                  "with the same photos and settings, gives the same layout."))
        choice("tilt-mode", _("Tilt"), [
            ("off", _("Off")), ("same", _("Same angle for all photos")),
            ("random", _("Random angle per photo"))], "off")
        integer("tilt-angle", _("Tilt angle (degrees)"), -90, 90, 10,
                _("Negative tilts left, positive tilts right. 90 turns the "
                "photos with no loss of space."))
        integer("tilt-random", _("Random tilt, up to (degrees)"), 1, 15, 5,
                _("Each photo gets its own angle, left or right"))
        boolean("rounded-corners", _("Rounded corners"), False)
        integer("corner-radius", _("Corner radius (% of shorter side)"), 1, 50,
                12, _("50 makes circles from square photos"))
        integer("border-width", _("Border width (px)"), 0, 100, 0,
                _("0 means no border"))
        integer("stamp-edge", _("Stamp edge (0 = off)"), 0, 100, 0,
                _("Perforated edge like a postage stamp. Low: big holes, few "
                "of them. High: small holes, many of them. The size follows "
                  "the border width"))
        choice("border-fill", _("Border"), [
            ("colour", _("Colour")), ("gradient", _("Active gradient")),
            ("blur", _("Blurred copy of the photo"))], "colour")
        choice("gradient-shape", _("Gradient shape"), GRADIENT_LABELS, "linear",
               _("Shape of the gradient used for the border. The colours come "
               "from GIMP's active gradient"))
        proc.add_color_argument("border-color", _("Border colour"), "", True,
                                Gegl.Color.new("white"), rw)
        boolean("shadow", _("Shadow"), False,
                _("Gives each photo a soft shadow. Slower with many photos."))
        proc.add_color_argument("shadow-color", _("Shadow colour"), "", True,
                                Gegl.Color.new("black"), rw)
        boolean("shadow-separate", _("Keep each shadow on its own layer"), False,
                _("Off: the shadow is merged into its photo, one layer per "
                "photo. On: every shadow is a separate layer under its photo"))
        integer("shadow-opacity", _("Shadow opacity (%)"), 0, 100, 60)
        integer("shadow-angle", _("Shadow direction (degrees)"), 0, 360, 315,
                _("0 is right, 90 is up, 315 is down and right"))
        integer("shadow-distance", _("Shadow distance (px)"), 0, 100, 8)
        integer("shadow-softness", _("Shadow softness (px)"), 0, 50, 6)
        return proc


if __name__ == "__main__":
    Gimp.main(CollageMontage.__gtype__, sys.argv)
