#!/usr/bin/env python3
# -*- coding: utf-8 -*-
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
        self.base = 1.0                         # size balancing factor
        self.w, self.h = width, height          # placed size
        self.x, self.y = 0, 0                   # placed position


class LayoutError(Exception):
    pass


def balance(photos, amount):
    """Shrink the larger photos towards a typical small one.

    amount 0 keeps the relative sizes, 1 gives (almost) equal areas.
    Nothing is ever enlarged and favourites are left alone.
    """
    areas = sorted(p.ow * p.oh for p in photos)
    target = areas[len(areas) // 4]
    for p in photos:
        p.base = 1.0
        area = p.ow * p.oh
        if amount > 0 and area > target and not p.favourite:
            p.base = (target / area) ** (amount / 2.0)


def apply_scale(photos, scale, fav_factor):
    for p in photos:
        f = p.base * scale
        if p.favourite:
            f = min(1.0, scale * fav_factor)
        p.w = max(1, int(round(p.ow * f)))
        p.h = max(1, int(round(p.oh * f)))


class FreeSpace:
    """Maximal-rectangles bookkeeping of the empty parts of the canvas."""

    def __init__(self, width, height):
        self.free = [(0, 0, width, height)]

    def occupy(self, x, y, w, h, min_w=1, min_h=1):
        x2, y2 = x + w, y + h
        keep, new = [], []
        for r in self.free:
            rx, ry, rw, rh = r
            rx2, ry2 = rx + rw, ry + rh
            if x >= rx2 or x2 <= rx or y >= ry2 or y2 <= ry:
                keep.append(r)
                continue
            if x - rx >= min_w and rh >= min_h:
                new.append((rx, ry, x - rx, rh))
            if rx2 - x2 >= min_w and rh >= min_h:
                new.append((x2, ry, rx2 - x2, rh))
            if y - ry >= min_h and rw >= min_w:
                new.append((rx, ry, rw, y - ry))
            if ry2 - y2 >= min_h and rw >= min_w:
                new.append((rx, y2, rw, ry2 - y2))
        # Drop new rectangles that lie inside another one.
        new.sort(key=lambda r: r[2] * r[3], reverse=True)
        for r in new:
            rx, ry, rw, rh = r
            for k in keep:
                if (k[0] <= rx and k[1] <= ry and
                        k[0] + k[2] >= rx + rw and k[1] + k[3] >= ry + rh):
                    break
            else:
                keep.append(r)
        self.free = keep

    def best(self, w, h, width, height, target, outward):
        """Top-left position for a w x h box, or None.

        outward=True  : as close to the canvas edges as possible.
        outward=False : as close to the target point as possible.
        """
        tx, ty = target
        hw, hh = width / 2.0, height / 2.0
        best_score, best_pos = None, None
        for rx, ry, rw, rh in self.free:
            if rw < w or rh < h:
                continue
            if outward:
                x = rx if abs(rx + w / 2.0 - hw) >= abs(
                    rx + rw - w / 2.0 - hw) else rx + rw - w
                y = ry if abs(ry + h / 2.0 - hh) >= abs(
                    ry + rh - h / 2.0 - hh) else ry + rh - h
                dx = (abs(x + w / 2.0 - hw) + w / 2.0) / hw
                dy = (abs(y + h / 2.0 - hh) + h / 2.0) / hh
                score = (-round(max(dx, dy), 3), -(dx + dy))
            else:
                x = int(min(max(tx - w / 2.0, rx), rx + rw - w))
                y = int(min(max(ty - h / 2.0, ry), ry + rh - h))
                dx = abs(x + w / 2.0 - tx) / hw
                dy = abs(y + h / 2.0 - ty) / hh
                score = (max(dx, dy), dx + dy)
            if best_score is None or score < best_score:
                best_score, best_pos = score, (x, y)
        return best_pos


def _spread_targets(count, width, height, rng):
    """Roughly evenly spaced points over the canvas, in random order."""
    if count < 1:
        return []
    cols = max(1, int(round(math.sqrt(count * width / float(height)))))
    rows = int(math.ceil(count / float(cols)))
    points = []
    for r in range(rows):
        in_row = min(cols, count - r * cols)
        for c in range(in_row):
            points.append(((c + 0.5) * width / in_row,
                           (r + 0.5) * height / rows))
    rng.shuffle(points)
    return points


def placement_plan(photos, width, height, arrangement, fav_position,
                   attempt, seed):
    """Order the photos and say how each one is to be placed.

    Returns (favourite_steps, other_steps); a step is
    (photo, target_point, outward).
    """
    rng = random.Random(seed * 1000 + attempt)
    centre = (width / 2.0, height / 2.0)
    jitter = 0.0 if attempt == 0 and seed == 1 else 0.15

    def size(p):
        if attempt % 3 == 1:
            value = max(p.w, p.h)
        elif attempt % 3 == 2:
            value = p.h * 2 + p.w
        else:
            value = p.w * p.h
        return value * (1.0 + rng.uniform(-jitter, jitter))

    def largest_first(items):
        return sorted(items, key=size, reverse=True)

    favourites, others = [], list(photos)
    if fav_position != "arrangement":
        favourites = largest_first([p for p in photos if p.favourite])
        others = [p for p in photos if not p.favourite]
    if fav_position == "spread":
        points = _spread_targets(len(favourites), width, height, rng)
        fav_steps = [(p, t, False) for p, t in zip(favourites, points)]
    else:
        fav_steps = [(p, centre, False) for p in favourites]

    if arrangement == "big-centre":
        steps = [(p, centre, False) for p in largest_first(others)]
    elif arrangement in ("small-centre", "frame"):
        # Packed from the outside in: big ones hit the edges first.
        steps = [(p, centre, True) for p in largest_first(others)]
    elif arrangement == "rings":
        # Built from the centre out: medium-large, medium, little, large.
        ranked = sorted(others, key=lambda p: p.w * p.h)
        n = len(ranked)
        cuts = [ranked[n * i // 4:n * (i + 1) // 4] for i in range(4)]
        little, medium, med_large, large = cuts
        steps = []
        for band in (med_large, medium, little, large):
            steps += [(p, centre, False) for p in largest_first(band)]
    elif arrangement == "balanced":
        ordered = largest_first(others)
        n_big = max(1, len(ordered) * 3 // 100) if ordered else 0
        points = _spread_targets(n_big, width, height, rng)
        steps = [(p, t, False) for p, t in zip(ordered[:n_big], points)]
        steps += [(p, centre, False) for p in ordered[n_big:]]
    else:  # random
        rng.shuffle(others)
        steps = [(p, centre, False) for p in others]
    return fav_steps, steps


def pack(photos, width, height, opt, attempt):
    """Place every photo. Returns False as soon as one does not fit."""
    spacing, margin = opt["spacing"], opt["margin"]
    # Each box carries its spacing on the right and bottom side.
    inner_w = width - 2 * margin + spacing
    inner_h = height - 2 * margin + spacing
    if inner_w <= 0 or inner_h <= 0:
        return False
    for p in photos:
        if p.w + spacing > inner_w or p.h + spacing > inner_h:
            return False
    min_w = min(p.w for p in photos) + spacing
    min_h = min(p.h for p in photos) + spacing
    space = FreeSpace(inner_w, inner_h)

    def place(step):
        p, target, outward = step
        w, h = p.w + spacing, p.h + spacing
        pos = space.best(w, h, inner_w, inner_h, target, outward)
        if pos is None:
            return False
        space.occupy(pos[0], pos[1], w, h, min_w, min_h)
        p.x, p.y = pos[0] + margin, pos[1] + margin
        return True

    fav_steps, steps = placement_plan(
        photos, inner_w, inner_h, opt["arrangement"], opt["fav_position"],
        attempt, opt["seed"])
    if not all(place(s) for s in fav_steps):
        return False
    if opt["arrangement"] == "frame":
        space.occupy(*frame_hole(inner_w, inner_h, opt["hole"]),
                     min_w=min_w, min_h=min_h)
    return all(place(s) for s in steps)


def frame_hole(width, height, percent):
    hw, hh = int(width * percent / 100.0), int(height * percent / 100.0)
    return ((width - hw) // 2, (height - hh) // 2, hw, hh)


def _try_pack(photos, width, height, opt):
    return any(pack(photos, width, height, opt, a)
               for a in range(opt["effort"]))


def _snapshot(photos):
    return [(p.w, p.h, p.x, p.y) for p in photos]


def _restore(photos, state):
    for p, (w, h, x, y) in zip(photos, state):
        p.w, p.h, p.x, p.y = w, h, x, y


def spread_out(photos, width, height, opt, passes):
    """Share the leftover room between the photos without overlapping."""
    spacing, margin = opt["spacing"], opt["margin"]
    left, top = margin, margin
    right, bottom = width - margin, height - margin

    # 1. Stretch the positions (not the photos) to fill the canvas.
    for pos, size, lo, hi in (("x", "w", left, right),
                              ("y", "h", top, bottom)):
        if opt["arrangement"] == "frame":
            break
        start = min(getattr(p, pos) + getattr(p, size) / 2.0 for p in photos)
        end = max(getattr(p, pos) + getattr(p, size) / 2.0 for p in photos)
        first = min(photos, key=lambda p: getattr(p, pos) +
                    getattr(p, size) / 2.0)
        last = max(photos, key=lambda p: getattr(p, pos) +
                   getattr(p, size) / 2.0)
        new_start = lo + getattr(first, size) / 2.0
        new_end = hi - getattr(last, size) / 2.0
        if end > start and new_end - new_start > end - start:
            k = (new_end - new_start) / (end - start)
            for p in photos:
                c = getattr(p, pos) + getattr(p, size) / 2.0
                c = new_start + (c - start) * k
                value = int(round(c - getattr(p, size) / 2.0))
                value = max(lo, min(value, hi - getattr(p, size)))
                setattr(p, pos, value)
            if _overlaps(photos, spacing):   # rounding or edge clamping
                return False

    hole = None
    if opt["arrangement"] == "frame":
        hx, hy, hw, hh = frame_hole(width - 2 * margin + spacing,
                                    height - 2 * margin + spacing,
                                    opt["hole"])
        hole = Photo(None, max(0, hw - spacing), max(0, hh - spacing))
        hole.x, hole.y = hx + margin, hy + margin

    # 2. Centre each photo in the free slack around it.
    others = photos + ([hole] if hole and hole.w and hole.h else [])
    for _ in range(passes):
        for p in photos:
            for pos, size, cross, csize, lo, hi in (
                    ("x", "w", "y", "h", left, right),
                    ("y", "h", "x", "w", top, bottom)):
                here, length = getattr(p, pos), getattr(p, size)
                c1 = getattr(p, cross) - spacing
                c2 = getattr(p, cross) + getattr(p, csize) + spacing
                low, high = lo, hi
                for q in others:
                    if q is p:
                        continue
                    qc = getattr(q, cross)
                    if qc >= c2 or qc + getattr(q, csize) <= c1:
                        continue
                    qp, qs = getattr(q, pos), getattr(q, size)
                    if qp + qs <= here:
                        low = max(low, qp + qs + spacing)
                    elif qp >= here + length:
                        high = min(high, qp - spacing)
                # Photos touching the canvas edge stay on it.
                if here > lo and here + length < hi and high - low >= length:
                    setattr(p, pos, (low + high - length) // 2)
    return True


def _overlaps(photos, spacing):
    """True if two photos are closer than the spacing (sweep along x)."""
    active = []
    for p in sorted(photos, key=lambda q: q.x):
        active = [q for q in active if q.x + q.w + spacing > p.x]
        for q in active:
            if (p.y < q.y + q.h + spacing and q.y < p.y + p.h + spacing):
                return True
        active.append(p)
    return False


# Mosaic: the canvas is cut again and again into two parts, side by side or
# one above the other, until each part holds one photo.  A part is stored as
# (a, b, kind, first, second) where  width = a * height + b,  so the spacing
# is exact and no photo is cropped or distorted.

def _mosaic_tree(items, ratio, spacing, rng):
    """items is a list of (photo, weight); ratio is the wanted width/height."""
    if len(items) == 1:
        p = items[0][0]
        return (p.ow / float(p.oh), 0.0, "leaf", p, None)
    total = sum(w for _, w in items)
    running, cut, nearest = 0.0, 1, None
    for i in range(len(items) - 1):
        running += items[i][1]
        gap = abs(running - total / 2.0)
        if nearest is None or gap < nearest:
            cut, nearest = i + 1, gap
    share = sum(w for _, w in items[:cut]) / total
    side_by_side = ratio >= 1.0
    if 0.5 < ratio < 2.0 and rng.random() < 0.3:
        side_by_side = not side_by_side

    # The second part is asked to make up for what the first one missed.
    if side_by_side:
        first = _mosaic_tree(items[:cut], ratio * share, spacing, rng)
        wanted = ratio - first[0]
        if wanted < ratio * (1 - share) * 0.3:
            wanted = ratio * (1 - share)
        second = _mosaic_tree(items[cut:], wanted, spacing, rng)
        return (first[0] + second[0], first[1] + second[1] + spacing,
                "row", first, second)
    first = _mosaic_tree(items[:cut], ratio / share, spacing, rng)
    inverse = 1.0 / ratio - 1.0 / first[0]
    if inverse <= 0.3 * (1 - share) / ratio:
        inverse = (1 - share) / ratio
    second = _mosaic_tree(items[cut:], 1.0 / inverse, spacing, rng)
    a = 1.0 / (1.0 / first[0] + 1.0 / second[0])
    b = a * (first[1] / first[0] + second[1] / second[0] - spacing)
    return (a, b, "column", first, second)


def _mosaic_place(node, x, y, w, h, spacing):
    a, b, kind, first, second = node
    if w < 1 or h < 1:
        raise LayoutError(
            "Some photos would become smaller than one pixel. Reduce the "
            "spacing, raise Size balancing or enlarge the canvas.")
    if kind == "leaf":
        x0, y0 = int(x + 0.5), int(y + 0.5)
        first.x, first.y = x0, y0
        first.w = max(1, int(x + w + 0.5) - x0)
        first.h = max(1, int(y + h + 0.5) - y0)
    elif kind == "row":
        left = first[0] * h + first[1]
        _mosaic_place(first, x, y, left, h, spacing)
        _mosaic_place(second, x + left + spacing, y,
                      w - left - spacing, h, spacing)
    else:
        top = (w - first[1]) / first[0]
        _mosaic_place(first, x, y, w, top, spacing)
        _mosaic_place(second, x, y + top + spacing,
                      w, h - top - spacing, spacing)


def mosaic(photos, opt, progress=None):
    """Edge to edge layout. Returns the canvas size."""
    spacing, margin = opt["spacing"], opt["margin"]
    width, height = opt["width"], opt["height"]
    inner_w, inner_h = width - 2 * margin, height - 2 * margin
    if inner_w < 1 or inner_h < 1:
        raise LayoutError("The outer margin is larger than the canvas.")
    keep = 1.0 - opt["balance"] / 100.0
    weights = [float(p.ow * p.oh) ** keep for p in photos]
    floor = max(weights) / 30.0
    weights = [max(w, floor) for w in weights]
    fav = (opt["fav_size"] / 100.0) ** 2
    items = [(p, w * fav if p.favourite else w)
             for p, w in zip(photos, weights)]
    total = sum(w for _, w in items)

    rng = random.Random(opt["seed"])
    trials = max(20, min(600, 60000 // len(photos))) * opt["effort"] // 2
    best, best_cost = None, None
    for trial in range(trials):
        order = list(items)
        rng.shuffle(order)
        tree = _mosaic_tree(order, inner_w / float(inner_h), spacing, rng)
        a, b = tree[0], tree[1]
        if inner_w - b <= 0:
            continue
        # How far from the canvas shape, and from the wanted photo sizes?
        shape = abs(math.log((inner_w - b) / a / inner_h))
        logs = []
        stack = [(tree, inner_w, (inner_w - b) / a)]
        while stack:
            node, w, h = stack.pop()
            if w < 1 or h < 1:
                break
            if node[2] == "leaf":
                logs.append((node[3], w * h))
            elif node[2] == "row":
                left = node[3][0] * h + node[3][1]
                stack.append((node[3], left, h))
                stack.append((node[4], w - left - spacing, h))
            else:
                top = (w - node[3][1]) / node[3][0]
                stack.append((node[3], w, top))
                stack.append((node[4], w, h - top - spacing))
        if len(logs) != len(photos):
            continue
        wanted = dict(items)
        off = [math.log(area / (wanted[p] / total)) for p, area in logs]
        mean = sum(off) / len(off)
        spread = math.sqrt(sum((v - mean) ** 2 for v in off) / len(off))
        cost = 8.0 * shape + spread
        if best_cost is None or cost < best_cost:
            best, best_cost = tree, cost
        if progress and trial % 20 == 0:
            progress(trial / float(trials))
    if best is None:
        raise LayoutError(
            "No mosaic fits. Reduce the spacing or enlarge the canvas.")

    a, b = best[0], best[1]
    if opt["mode"] == "auto-canvas":
        # Canvas sized from the resize %, its height following the layout.
        area = sum(p.ow * p.oh for p in photos) * (opt["resize"] / 100.0) ** 2
        inner_w = max(1, int(round(math.sqrt(area * inner_w / inner_h))))
        w, h = inner_w, (inner_w - b) / a
        inner_h = int(h + 0.5)
        width, height = inner_w + 2 * margin, inner_h + 2 * margin
    else:
        # Keep the canvas; any small mismatch becomes an even border.
        h = min(inner_h, (inner_w - b) / a)
        w = a * h + b
    _mosaic_place(best, margin + (inner_w - w) / 2.0,
                  margin + max(0.0, inner_h - h) / 2.0, w, h, spacing)
    return width, height


def centre_group(photos, width, height):
    """Put the packed group in the middle of the canvas."""
    for pos, size, total in (("x", "w", width), ("y", "h", height)):
        start = min(getattr(p, pos) for p in photos)
        end = max(getattr(p, pos) + getattr(p, size) for p in photos)
        shift = (total - start - end) // 2
        for p in photos:
            setattr(p, pos, getattr(p, pos) + shift)


def summary(photos, width, height):
    ratios = [p.w / float(p.ow) for p in photos]
    return {
        "width": width, "height": height,
        "min_percent": min(ratios) * 100, "max_percent": max(ratios) * 100,
        "fill": sum(p.w * p.h for p in photos) * 100.0 / (width * height),
        "smallest": min(min(p.w, p.h) for p in photos),
    }


def solve(photos, opt, progress=None):
    """Compute the layout. Returns a dictionary describing the result."""
    if not photos:
        raise LayoutError("There are no photo layers to arrange.")
    if opt["arrangement"] == "mosaic":
        width, height = mosaic(photos, opt, progress)
        return summary(photos, width, height)
    balance(photos, opt["balance"] / 100.0)
    fav = opt["fav_size"] / 100.0
    mode = opt["mode"]
    spacing, margin = opt["spacing"], opt["margin"]
    width, height = opt["width"], opt["height"]
    scale = opt["resize"] / 100.0

    def tick(fraction):
        if progress:
            progress(fraction)

    best = None
    if mode == "manual":
        apply_scale(photos, scale, fav)
        if not _try_pack(photos, width, height, opt):
            raise LayoutError(
                "The photos do not fit on a %d x %d px canvas at %d%%.\n"
                "Lower the resize percentage, enlarge the canvas, or use "
                "the 'Auto fit' sizing mode." % (width, height,
                                                 opt["resize"]))
        best = _snapshot(photos)

    elif mode == "auto-canvas":
        aspect = width / float(height)
        apply_scale(photos, scale, fav)
        area = sum((p.w + spacing) * (p.h + spacing) for p in photos)
        if opt["arrangement"] == "frame":
            area /= max(0.05, 1.0 - (opt["hole"] / 100.0) ** 2)
        lo = math.sqrt(area * aspect)
        lo = max(lo, max(p.w for p in photos) + 2 * margin,
                 (max(p.h for p in photos) + 2 * margin) * aspect)
        hi = lo
        for i in range(30):
            w, h = int(math.ceil(hi)), int(math.ceil(hi / aspect))
            if _try_pack(photos, w, h, opt):
                best, width, height = _snapshot(photos), w, h
                break
            lo, hi = hi, hi * 1.15
            tick(min(0.3, i * 0.03))
        if best is None:
            raise LayoutError("Could not find a canvas size for these photos.")
        for i in range(9):
            mid = (lo + hi) / 2.0
            w, h = int(math.ceil(mid)), int(math.ceil(mid / aspect))
            if _try_pack(photos, w, h, opt):
                best, width, height, hi = _snapshot(photos), w, h, mid
            else:
                lo = mid
            tick(0.3 + i * 0.07)

    else:  # auto-fit
        apply_scale(photos, 1.0, fav)
        if _try_pack(photos, width, height, opt):
            best, scale = _snapshot(photos), 1.0
        else:
            usable = max(1, width - 2 * margin) * max(1, height - 2 * margin)
            native = sum(p.w * p.h for p in photos)
            lo, hi = 0.0, min(1.0, math.sqrt(usable / float(native)) * 1.5)
            for i in range(14):
                mid = (lo + hi) / 2.0
                apply_scale(photos, mid, fav)
                if _try_pack(photos, width, height, opt):
                    best, scale, lo = _snapshot(photos), mid, mid
                else:
                    hi = mid
                tick(i / 15.0)
        if best is None:
            raise LayoutError(
                "The photos do not fit even when made very small. Reduce the "
                "spacing or margin, or enlarge the canvas.")

    _restore(photos, best)
    if opt["spread"]:
        passes = 4 if len(photos) <= 800 else 1
        if not spread_out(photos, width, height, opt, passes):
            _restore(photos, best)
    elif opt["arrangement"] != "frame":
        centre_group(photos, width, height)
    tick(1.0)
    return summary(photos, width, height)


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
        "spacing": "spacing", "margin": "margin", "spread": "spread-gaps",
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
            if (layer.get_width(), layer.get_height()) != (photo.w, photo.h):
                layer.scale(photo.w, photo.h, False)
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
    return text


def preview_dialog(photos, result, dpi):
    """Show the layout as rectangles. Returns 'build', 'back', 'shuffle'."""
    dialog = Gtk.Dialog(title="Collage preview")
    dialog.add_button("_Back to settings", 1)
    dialog.add_button("_Reshuffle", 2)
    dialog.add_button("B_uild collage", Gtk.ResponseType.OK)
    box = dialog.get_content_area()
    box.set_spacing(8)

    scale = min(800.0 / result["width"], 400.0 / result["height"])
    area = Gtk.DrawingArea()
    area.set_size_request(int(result["width"] * scale),
                          int(result["height"] * scale))
    area.set_halign(Gtk.Align.CENTER)
    ranked = sorted(p.w * p.h for p in photos)
    colours = [(0.95, 0.77, 0.36), (0.49, 0.74, 0.55),
               (0.40, 0.62, 0.80), (0.62, 0.50, 0.74)]

    def draw(_widget, cr):
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(0, 0, result["width"] * scale, result["height"] * scale)
        cr.fill()
        for p in photos:
            below = sum(1 for q in (1, 2, 3)
                        if p.w * p.h >= ranked[len(ranked) * q // 4])
            cr.set_source_rgb(*colours[below])
            cr.rectangle(p.x * scale, p.y * scale,
                         p.w * scale, p.h * scale)
            cr.fill()
            if p.favourite:
                cr.set_source_rgb(1, 0.1, 0.1)
                cr.set_line_width(2)
                cr.rectangle(p.x * scale, p.y * scale,
                             p.w * scale, p.h * scale)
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


def settings_dialog(procedure, config):
    dialog = GimpUi.ProcedureDialog.new(procedure, config, "Collage Montage")
    for name in ("canvas-width", "canvas-height", "resize-percent",
                 "balance", "spacing", "margin", "frame-opening",
                 "favourite-size"):
        dialog.get_scale_entry(name, 1.0)
    # One tab per group, so the window stays short enough for any screen.
    tabs = (
        ("canvas", "Canvas", [
            "output", "preset", "orientation", "dpi", "canvas-width",
            "canvas-height", "add-background", "background-color"]),
        ("photos", "Photos", [
            "sizing-mode", "resize-percent", "balance", "interpolation",
            "include-hidden"]),
        ("layout", "Layout", [
            "arrangement", "frame-opening", "spacing", "margin",
            "spread-gaps"]),
        ("extras", "Favourites and preview", [
            "favourite-size", "favourite-position", "effort", "seed",
            "show-preview"]),
    )
    for tab, title, names in tabs:
        dialog.get_label(tab + "-title", title, False, False)
        dialog.fill_box(tab + "-page", names)
    dialog.fill_notebook("tabs",
                         [tab + "-title" for tab, _, _ in tabs],
                         [tab + "-page" for tab, _, _ in tabs])
    dialog.fill(["tabs"])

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

    preset_changed()
    handlers = [config.connect("notify::" + n, preset_changed)
                for n in ("preset", "orientation", "dpi")]
    handlers += [config.connect("notify::" + n, slider_moved)
                 for n in ("canvas-width", "canvas-height")]
    accepted = dialog.run()
    for handler in handlers:
        config.disconnect(handler)
    dialog.destroy()
    return accepted


def run(procedure, run_mode, image, drawables, config, data):
    def finish(status, message=None):
        error = GLib.Error(message) if message else None
        return procedure.new_return_values(status, error)

    interactive = run_mode == Gimp.RunMode.INTERACTIVE
    if interactive:
        GimpUi.init(PROC_NAME)

    ask = interactive
    while True:
        if ask and not settings_dialog(procedure, config):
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

        if interactive and config.get_property("show-preview"):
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
        choice("sizing-mode", "Sizing mode", [
            ("auto-fit", "Auto fit: keep canvas, calculate resize"),
            ("auto-canvas", "Auto canvas: keep resize %, calculate size"),
            ("manual", "Manual: keep canvas and resize %")], "auto-fit",
            "Auto canvas keeps the shape of the chosen canvas")
        integer("resize-percent", "Resize photos (%)", 1, 100, 100,
                "Used by Auto canvas and Manual")
        integer("balance", "Size balancing (%)", 0, 100, 0,
                "0 keeps relative sizes, 100 makes areas about equal")
        choice("interpolation", "Resize quality", [
            ("none", "None"), ("linear", "Linear"), ("cubic", "Cubic"),
            ("nohalo", "NoHalo"), ("lohalo", "LoHalo")], "cubic")
        choice("arrangement", "Arrangement", [
            ("mosaic", "Mosaic: edge to edge, sizes adapt"),
            ("small-centre", "Small in the centre"),
            ("big-centre", "Big in the centre"),
            ("rings", "Rings"), ("balanced", "Balanced"),
            ("frame", "Frame (empty centre)"),
            ("random", "Random")], "mosaic")
        integer("frame-opening", "Frame opening (%)", 10, 80, 45,
                "Size of the empty centre, for Frame only")
        integer("spacing", "Space between photos (px)", 0, 100, 10)
        integer("margin", "Outer margin (px)", 0, 500, 20)
        boolean("spread-gaps", "Spread photos over the whole canvas", False,
                "Not used by Mosaic")
        integer("favourite-size", "Favourite size (%)", 100, 300, 150,
                "Layers with any colour tag are favourites")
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
        boolean("show-preview", "Show preview before building", False)
        return proc


if __name__ == "__main__":
    Gimp.main(CollageMontage.__gtype__, sys.argv)
