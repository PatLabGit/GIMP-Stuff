"""Pango and Cairo: word masks and the final image."""
import math
import random

import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

from wf_pack import Shape, pack, rows_from_alpha


class Renderer:
    def __init__(self, font="Sans Bold", cell=2):
        self.font = font
        self.cell = cell
        self.missing = set()
        self.wrap = (0, 0)
        self.wrap_below = 0
        self._scratch = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))

    def _layout(self, context, word, size, angle=0):
        layout = PangoCairo.create_layout(context)
        description = Pango.FontDescription.from_string(self.font)
        description.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(description)
        layout.set_text(word, -1)
        # A small line that is still wider than the image gets wrapped.
        limit = self.wrap[1 if angle else 0]
        if limit and size <= self.wrap_below and layout.get_pixel_size()[0] > limit:
            layout.set_width(limit * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        return layout

    def shape(self, word, size, angle, gap):
        layout = self._layout(self._scratch, word, size, angle)
        if layout.get_unknown_glyphs_count():
            self.missing.add(word)
        ink, _ = layout.get_pixel_extents()
        w, h = max(1, ink.width + 2), max(1, ink.height + 2)
        if angle:
            w, h = h, w
        surface = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
        context = cairo.Context(surface)
        info = (w, h, ink.x, ink.y, ink.width, ink.height)
        self._draw(context, word, size, angle, 0, 0, info)
        surface.flush()
        rows = rows_from_alpha(surface.get_data(), w, h, surface.get_stride(), self.cell)
        return Shape(rows, (w + self.cell - 1) // self.cell, gap), info

    def _draw(self, context, word, size, angle, x, y, info):
        w, h, ink_x, ink_y, ink_w, ink_h = info
        context.save()
        context.translate(x + w / 2, y + h / 2)
        context.rotate(math.radians(angle))
        context.translate(-ink_w / 2 - ink_x, -ink_h / 2 - ink_y)
        context.move_to(0, 0)
        PangoCairo.show_layout(context, self._layout(context, word, size, angle))
        context.restore()

    def build(self, words, width, height, **options):
        self.wrap = (int(width * 0.9), int(height * 0.9))
        big = options.get("max_size", 110)
        small = options.get("min_size", 12)
        # If some entries are left out, try again with everything a bit smaller.
        for _ in range(6):
            self.wrap_below = 2 * small
            placements, unplaced = pack(
                words, width, height, self.shape, cell=self.cell,
                **dict(options, max_size=big, min_size=small))
            if not unplaced or small <= 8:
                break
            big, small = int(big * 0.85), max(8, int(small * 0.85))
        return placements, unplaced

    def paint(self, context, placements, colors, seed=1):
        """Draw the words; each one gets a colour from the list."""
        pick = random.Random(seed)
        for word, size, angle, x, y, info in placements:
            context.set_source_rgb(*pick.choice(colors))
            self._draw(context, word, size, angle, x, y, info)

    def write_png(self, placements, width, height, path, colors=((0, 0, 0),),
                  background=None, offset=(0, 0), seed=1):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        context = cairo.Context(surface)
        if background:
            context.set_source_rgb(*background)
            context.paint()
        context.translate(*offset)
        self.paint(context, placements, colors, seed)
        surface.write_to_png(path)
