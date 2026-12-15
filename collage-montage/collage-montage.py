#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# Collage Montage Version 1 for GIMP 3
#
# Created: 07 December 2026
# Author: Patrice Laborda (PixLab)
# Copyright: © 2026 Patrice Laborda
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation, either version 3 of the License, or (at your
# option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# License: GNU General Public License v3.0 (GPL-3.0)
# https://www.gnu.org/licenses/gpl-3.0.html
# =============================================================================
"""Collage Montage - a photo montage plug-in for GIMP 3.2.

Every layer of the current image is one photo.  The photos are packed into a
collage without cropping or distortion.  Menu: Filters > Combine > Collage
Montage.
"""

import math
import random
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
# Layout engine (plain Python, no GIMP calls)
# ---------------------------------------------------------------------------

class Photo:
    def __init__(self, key, width, height, favourite=False):
        self.key = key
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
        return (p.ow / float(p.oh), 0.0, "leaf", p, None)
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
        raise LayoutError("The outer margin is larger than the canvas.")
    ratio = inner_w / float(inner_h)
    opening = opt["hole"] / 100.0
    if arrangement == "frame" and len(photos) < 4:
        raise LayoutError("Frame needs at least 4 photos.")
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
            "No layout fits: some photos would get no room at all. Reduce "
            "the spacing or margin, or enlarge the canvas.")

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
            "The grid does not fit. Reduce the spacing or margin, or enlarge "
            "the canvas.")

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


def solve(photos, opt, progress=None):
    """Compute the layout. Returns a dictionary describing the result."""
    if not photos:
        raise LayoutError("There are no photo layers to arrange.")
    relaxed = False
    if opt["arrangement"] == "grid":
        width, height, hole = grid(photos, opt)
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
                            photos, dict(opt, grow=grow, **changes), progress)
                        break
                    except LayoutError:
                        if grow == growth[-1]:
                            raise
                break
            except LayoutError:
                if number == len(attempts) - 1:
                    raise
        relaxed = number > 0
    if progress:
        progress(1.0)
    ratios = [(p.crop[0] if p.crop else p.w) / float(p.ow) for p in photos]
    return {
        "width": width, "height": height, "hole": hole,
        "arrangement": opt["arrangement"], "relaxed": relaxed,
        "min_percent": min(ratios) * 100, "max_percent": max(ratios) * 100,
        "fill": sum(p.w * p.h for p in photos) * 100.0 / (width * height),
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


def build(source, photos, result, config):
    """Create the collage from the computed layout."""
    width, height = result["width"], result["height"]
    in_place = config.get_property("output") == "current"
    rgb = source.get_base_type() == Gimp.ImageBaseType.RGB

    Gimp.context_push()
    image = source
    try:
        if in_place:
            image.undo_group_start()
            image.resize(width, height, 0, 0)
        else:
            image = Gimp.Image.new_with_precision(
                width, height, Gimp.ImageBaseType.RGB, source.get_precision())
            image.undo_disable()
            profile = source.get_color_profile()
            if rgb and profile:
                image.set_color_profile(profile)
        dpi = float(config.get_property("dpi"))
        image.set_resolution(dpi, dpi)
        Gimp.context_set_interpolation(
            interpolation_type(config.get_property("interpolation")))

        for i, photo in enumerate(photos):
            layer = photo.key
            if not in_place:
                layer = Gimp.Layer.new_from_drawable(photo.key, image)
                image.insert_layer(layer, None, 0)
                layer.set_name(photo.key.get_name())
                layer.set_visible(True)
                layer.set_color_tag(photo.key.get_color_tag())
            new_w, new_h = photo.crop or (photo.w, photo.h)
            if (layer.get_width(), layer.get_height()) != (new_w, new_h):
                layer.scale(new_w, new_h, False)
            if (new_w, new_h) != (photo.w, photo.h):     # Grid, crop
                layer.resize(photo.w, photo.h, -((new_w - photo.w) // 2),
                             -((new_h - photo.h) // 2))
            layer.set_offsets(photo.x, photo.y)
            Gimp.progress_update((i + 1) / float(len(photos)))

        if config.get_property("add-background"):
            add_background(image, config.get_property("background-color"))
    finally:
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


def describe(photos, result, dpi):
    w, h = result["width"], result["height"]
    mm = 25.4 / dpi
    memory = (w * h + sum(p.w * p.h for p in photos)) * 4 / 1024.0 ** 3
    text = (
        "%d photos (%d favourites)\n"
        "Canvas: %d x %d px = %.1f x %.1f cm at %d DPI\n"
        "Photos resized to %.0f%% - %.0f%% of original\n"
        "Canvas filled: %.0f%%\n"
        "Shortest side of the smallest photo: %d px = %.1f mm\n"
        "Pixel memory at 8 bits: at least %.1f GB" % (
            len(photos), sum(p.favourite for p in photos), w, h,
            w * mm / 10, h * mm / 10, dpi, result["min_percent"],
            result["max_percent"], result["fill"], result["smallest"],
            result["smallest"] * mm, memory))
    if result["max_percent"] > 100.5:
        text += ("\nSome photos are enlarged and may look soft: use a smaller "
                 "canvas or Auto canvas.")
    if result["relaxed"]:
        text += ("\nPhoto sizes were evened out to make this layout fit. Less "
                 "spacing gives a truer result.")
    if result["arrangement"] == "rings" and len(photos) < RINGS_MINIMUM:
        text += ("\nRings need about %d photos or more to be clearly visible."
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
        message_type=Gtk.MessageType.WARNING, text="This image will be huge")
    dialog.format_secondary_text(
        "The collage would be %d x %d px (%.0f megapixels), about "
        "%.0f x %.0f cm at %d DPI, and needs at least %.0f GB of memory "
        "for the pixels alone. GIMP may become very slow or run out of "
        "memory.\n\nGo on, or go back and use a lower photo size, a "
        "smaller canvas or Auto fit?"
        % (w, h, w * h / 1e6, w * mm / 10, h * mm / 10, dpi,
           w * h * 8 / 1024.0 ** 3))
    dialog.add_button("_Back to settings", Gtk.ResponseType.CANCEL)
    dialog.add_button("_Build anyway", Gtk.ResponseType.OK)
    answer = dialog.run()
    dialog.destroy()
    return answer == Gtk.ResponseType.OK


def preview_dialog(photos, result, dpi):
    """Show the layout as rectangles. Returns 'build', 'back', 'shuffle'."""
    dialog = Gtk.Dialog(title="Collage preview")
    dialog.add_button("_Back to settings", 1)
    dialog.add_button("_Reshuffle", 2)
    dialog.add_button("B_uild collage", Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_spacing(8)

    # The drawing follows the window size. Only the rectangles are redrawn,
    # the layout is not calculated again, so resizing stays fast.
    start = min(800.0 / result["width"], 400.0 / result["height"])
    area = Gtk.DrawingArea()
    area.set_size_request(240, 160)
    area.set_hexpand(True)
    area.set_vexpand(True)
    dialog.set_default_size(int(result["width"] * start) + 40,
                            int(result["height"] * start) + 200)
    ranked = sorted(p.w * p.h for p in photos)
    cut = [ranked[len(ranked) * q // 4] for q in (1, 2, 3)]
    colours = [(0.95, 0.77, 0.36), (0.49, 0.74, 0.55),
               (0.40, 0.62, 0.80), (0.62, 0.50, 0.74)]
    shapes = [(sum(1 for c in cut if p.w * p.h >= c), p.favourite,
               p.x, p.y, p.w, p.h) for p in photos]

    def draw(widget, cr):
        room_w, room_h = widget.get_allocated_width(), \
            widget.get_allocated_height()
        scale = min(room_w / float(result["width"]),
                    room_h / float(result["height"]))
        cr.translate((room_w - result["width"] * scale) / 2.0,
                     (room_h - result["height"] * scale) / 2.0)
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(0, 0, result["width"] * scale, result["height"] * scale)
        cr.fill()
        for band, favourite, x, y, w, h in shapes:
            cr.set_source_rgb(*colours[band])
            cr.rectangle(x * scale, y * scale, w * scale, h * scale)
            cr.fill()
            if favourite:
                cr.set_source_rgb(1, 0.1, 0.1)
                cr.set_line_width(2)
                cr.rectangle(x * scale, y * scale, w * scale, h * scale)
                cr.stroke()
        return False

    area.connect("draw", draw)
    box.pack_start(area, True, True, 0)
    label = Gtk.Label(label=describe(photos, result, dpi))
    box.pack_start(label, False, False, 4)
    dialog.show_all()
    response = dialog.run()
    dialog.destroy()
    if response == Gtk.ResponseType.OK:
        return "build"
    return {1: "back", 2: "shuffle"}.get(response, "cancel")


LAST_TAB = [0]


def relevant_settings(config):
    """Which settings have an effect with the current choices."""
    arrangement = config.get_property("arrangement")
    return {
        "centre-contrast": arrangement in ZONED,
        "frame-opening": arrangement == "frame",
        "grid-shape": arrangement == "grid",
        "grid-fit": arrangement == "grid",
        "balance": arrangement in ("mosaic", "balanced", "frame"),
        "resize-percent":
            config.get_property("sizing-mode") == "auto-canvas",
        "favourite-position": arrangement != "frame",
    }


def settings_dialog(procedure, config):
    """Returns None (cancel), 'build' or 'preview'."""
    dialog = GimpUi.ProcedureDialog.new(procedure, config, "Collage Montage")
    dialog.set_ok_label("_Build collage")
    for name in ("canvas-width", "canvas-height", "resize-percent",
                 "balance", "centre-contrast", "spacing", "margin",
                 "frame-opening", "favourite-size"):
        dialog.get_scale_entry(name, 1.0)

    # One tab per group, so the window stays short enough for any screen.
    tabs = (
        ("canvas", "Canvas", [
            "output", "preset", "orientation", "dpi", "canvas-width",
            "canvas-height", "add-background", "background-color"]),
        ("layout", "Photos & Layout", [
            "arrangement", "centre-contrast", "frame-opening", "grid-shape",
            "grid-fit", "spacing", "margin", "sizing-mode", "resize-percent",
            "balance", "interpolation", "include-hidden"]),
        ("extras", "Favourites and variation", [
            "favourite-size", "favourite-position", "effort", "seed"]),
    )
    for tab, title, names in tabs:
        dialog.get_label(tab + "-title", title, False, False)
        dialog.fill_box(tab + "-page", names)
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

    button = Gtk.Button.new_with_mnemonic("_Preview")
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
        for name, useful in relevant_settings(config).items():
            widget = dialog.get_widget(name, GObject.TYPE_NONE)
            if widget:
                widget.set_sensitive(useful)

    preset_changed()
    grey_out()
    handlers = [config.connect("notify::" + n, preset_changed)
                for n in ("preset", "orientation", "dpi")]
    handlers += [config.connect("notify::" + n, slider_moved)
                 for n in ("canvas-width", "canvas-height")]
    handlers += [config.connect("notify::" + n, grey_out)
                 for n in ("arrangement", "sizing-mode")]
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
        photos = [Photo(layer, layer.get_width(), layer.get_height(),
                        layer.get_color_tag() != Gimp.ColorTag.NONE)
                  for layer in layers]
        Gimp.progress_init("Collage: computing the layout")
        try:
            result = solve(photos, read_options(config),
                           Gimp.progress_update)
        except LayoutError as problem:
            if not interactive:
                return finish(Gimp.PDBStatusType.EXECUTION_ERROR,
                              str(problem))
            Gimp.message(str(problem))
            ask = True
            continue

        if action == "preview":
            choice = preview_dialog(photos, result,
                                    config.get_property("dpi"))
            if choice == "cancel":
                return finish(Gimp.PDBStatusType.CANCEL)
            if choice == "back":
                ask = True
                continue
            if choice == "shuffle":
                config.set_property(
                    "seed", (config.get_property("seed") + 1) % 10000)
                ask = False
                continue
        if interactive and not confirm_huge(result,
                                            config.get_property("dpi")):
            ask = True
            action = "build"
            continue
        break

    Gimp.progress_init("Collage: resizing and placing photos")
    build(image, photos, result, config)
    Gimp.progress_end()
    if interactive and result["max_percent"] > 100.5:
        Gimp.message("Some photos were enlarged, up to %.0f%%, and may look "
                     "soft. A smaller canvas avoids this."
                     % result["max_percent"])
    return finish(Gimp.PDBStatusType.SUCCESS)


def make_choice(entries):
    choice = Gimp.Choice.new()
    for number, (nick, label) in enumerate(entries):
        choice.add(nick, number, label, "")
    return choice


class CollageMontage(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False

    def do_query_procedures(self):
        return [PROC_NAME]

    def do_create_procedure(self, name):
        proc = Gimp.ImageProcedure.new(
            self, name, Gimp.PDBProcType.PLUGIN, run, None)
        proc.set_image_types("*")
        proc.set_sensitivity_mask(
            Gimp.ProcedureSensitivityMask.DRAWABLE |
            Gimp.ProcedureSensitivityMask.DRAWABLES |
            Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        proc.set_menu_label("Collage Monta_ge...")
        proc.add_menu_path("<Image>/Filters/Combine")
        proc.set_documentation(
            "Arrange all layers as a photo collage",
            "Packs every layer, without cropping or distortion, into a "
            "collage. Layers with a colour tag are favourites.", name)
        proc.set_attribution("Collage Montage", "Collage Montage", "2026")

        rw = GObject.ParamFlags.READWRITE

        def choice(prop, label, entries, default, hint=""):
            proc.add_choice_argument(prop, label, hint, make_choice(entries),
                                     default, rw)

        def integer(prop, label, low, high, default, hint=""):
            proc.add_int_argument(prop, label, hint, low, high, default, rw)

        def boolean(prop, label, default, hint=""):
            proc.add_boolean_argument(prop, label, hint, default, rw)

        choice("output", "Output", [
            ("new", "New image"),
            ("current", "Rearrange this image")], "new")
        choice("preset", "Canvas preset", [
            ("a0", "A0"), ("a1", "A1"), ("a2", "A2"), ("a3", "A3"),
            ("a4", "A4"), ("square", "Screen: square 1080"),
            ("fullhd", "Screen: Full HD"), ("uhd", "Screen: 4K"),
            ("custom", "Custom (sliders)")], "a2")
        choice("orientation", "Orientation", [
            ("portrait", "Portrait"), ("landscape", "Landscape")], "portrait")
        integer("dpi", "DPI", 72, 1200, 300)
        integer("canvas-width", "Canvas width (px)", 100, MAX_SIDE, 4961)
        integer("canvas-height", "Canvas height (px)", 100, MAX_SIDE, 7016)
        choice("sizing-mode", "Photos sizing mode", [
            ("auto-fit", "Auto fit: keep canvas, calculate resize"),
            ("auto-canvas", "Auto canvas: photo size % sets the canvas")],
            "auto-fit",
            "Auto canvas keeps the shape of the chosen canvas")
        integer("resize-percent", "Photo size (% of original)", 1, 100, 50,
                "Used by Auto canvas")
        integer("balance", "Size balancing (%)", 0, 100, 0,
                "For Mosaic, Balanced and Frame. 0 keeps relative sizes, "
                "100 makes areas about equal")
        choice("interpolation", "Resize quality", [
            ("none", "None"), ("linear", "Linear"), ("cubic", "Cubic"),
            ("nohalo", "NoHalo"), ("lohalo", "LoHalo")], "cubic")
        choice("arrangement", "Arrangement", [
            ("mosaic", "Mosaic: free"),
            ("small-centre", "Small in the centre"),
            ("big-centre", "Big in the centre"),
            ("rings", "Rings (60 photos or more)"),
            ("balanced", "Balanced: big photos spread out"),
            ("frame", "Frame (empty centre)"),
            ("grid", "Grid: identical boxes")], "mosaic")
        integer("centre-contrast", "Size contrast (%)", 150, 500, 300,
                "Largest against smallest, for the centre and ring layouts")
        integer("frame-opening", "Frame opening (%)", 10, 80, 45,
                "Size of the empty centre, for Frame only")
        choice("grid-shape", "Grid box shape", [
            ("auto", "Auto: follows most photos"),
            ("landscape", "Landscape"), ("portrait", "Portrait"),
            ("square", "Square")], "auto")
        choice("grid-fit", "Grid fit", [
            ("borders", "Borders: whole photo"),
            ("crop", "Crop: fill the box")], "borders")
        integer("spacing", "Space between photos (px)", 0, 500, 10)
        integer("margin", "Outer margin (px)", 0, 500, 20)
        integer("favourite-size", "Favourite size (%)", 100, 300, 150,
                "Layers with any colour tag are favourites. 150 = about 1.5 "
                "times wider and taller")
        choice("favourite-position", "Favourite position", [
            ("arrangement", "Follow the arrangement"),
            ("centre", "Centre"), ("spread", "Spread evenly")],
            "arrangement")
        boolean("add-background", "Add a background colour", True)

        Gegl.init(None)
        white = Gegl.Color.new("white")
        proc.add_color_argument("background-color", "Background colour", "",
                                True, white, rw)
        boolean("include-hidden", "Include hidden layers", False)
        integer("effort", "Optimisation effort", 1, 5, 2,
                "Higher tries more layouts and takes longer")
        integer("seed", "Layout variation", 0, 9999, 1,
                "Change the number for a different layout")
        return proc


if __name__ == "__main__":
    Gimp.main(CollageMontage.__gtype__, sys.argv)
