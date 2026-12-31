"""Pango and Cairo: word masks and the final image."""
import math
import random
import sys

import cairo
import gi
gi.require_version("Pango", "1.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Pango

from wf_pack import Shape, pack, rows_from_alpha

# Text is drawn through GTK, because GIMP for Windows has no "PangoCairo" module.


def pattern_surface(rgba, width, height):
    """Straight RGBA bytes as a Cairo image (premultiplied, native byte order)."""
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, width)
    data = bytearray(stride * height)
    if sys.byteorder == "little" and rgba[3::4] == b"\xff" * (width * height):
        data[0::4], data[1::4], data[2::4], data[3::4] = (
            rgba[2::4], rgba[1::4], rgba[0::4], rgba[3::4])  # opaque: just reorder
        return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, width, height, stride)
    for y in range(height):
        for x in range(width):
            r, g, b, a = rgba[(y * width + x) * 4:(y * width + x) * 4 + 4]
            value = (a << 24) | ((r * a // 255) << 16) | ((g * a // 255) << 8) | (b * a // 255)
            data[y * stride + x * 4:y * stride + x * 4 + 4] = value.to_bytes(4, sys.byteorder)
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, width, height, stride)


class Renderer:
    def __init__(self, font="Sans Bold", cell=2, extra_fonts=(), favourite_font=None):
        self.fonts = [font, *extra_fonts]
        self.favourite_font = favourite_font
        self.cell = cell
        self.missing = set()
        self.wrap = (0, 0)
        self.wrap_below = 0
        self._masks = {}
        self._label = Gtk.Label()
        style = Gtk.CssProvider()
        style.load_from_data(b"label { color: #000000; text-shadow: none; }")
        self._style = self._label.get_style_context()
        self._style.add_provider(style, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

    def _layout(self, word, size, angle, font):
        layout = self._label.create_pango_layout(word)
        description = Pango.FontDescription.from_string(font)
        description.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(description)
        # A small line that is still wider than the image gets wrapped.
        limit = self.wrap[1 if abs(angle) > 45 else 0]
        if limit and size <= self.wrap_below and layout.get_pixel_size()[0] > limit:
            layout.set_width(limit * Pango.SCALE)
            layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        return layout

    def _mask(self, word, size, angle, info):
        """The word as an 8-bit image: the same pixels for packing and painting."""
        key = (word, size, angle, info, self.wrap_below)
        if key not in self._masks:
            w, h, ink_x, ink_y, ink_w, ink_h, font = info
            surface = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
            context = cairo.Context(surface)
            context.translate(w / 2, h / 2)
            context.rotate(math.radians(angle))
            context.translate(-ink_w / 2 - ink_x, -ink_h / 2 - ink_y)
            Gtk.render_layout(self._style, context, 0, 0, self._layout(word, size, angle, font))
            surface.flush()
            self._masks[key] = surface
        return self._masks[key]

    def shape(self, word, size, angle, gap, number=0):
        font = self.favourite_font if number < 0 else self.fonts[number]
        layout = self._layout(word, size, angle, font)
        if layout.get_unknown_glyphs_count():
            self.missing.add(word)
        ink, _ = layout.get_pixel_extents()
        cos, sin = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
        w = max(1, math.ceil(ink.width * cos + ink.height * sin - 1e-6) + 2)
        h = max(1, math.ceil(ink.width * sin + ink.height * cos - 1e-6) + 2)
        info = (w, h, ink.x, ink.y, ink.width, ink.height, font)
        surface = self._mask(word, size, angle, info)
        rows = rows_from_alpha(surface.get_data(), w, h, surface.get_stride(), self.cell)
        return Shape(rows, (w + self.cell - 1) // self.cell, gap), info

    def build(self, words, width, height, **options):
        self.wrap = (int(width * 0.9), int(height * 0.9))
        big = options.get("max_size", 110)
        small = options.get("min_size", 12)
        # If some entries are left out, try again with everything a bit smaller.
        for _ in range(6):
            self.wrap_below = 2 * small
            placements, unplaced = pack(
                words, width, height, self.shape, cell=self.cell,
                font_count=len(self.fonts), favourite_font=bool(self.favourite_font),
                **dict(options, max_size=big, min_size=small))
            if not unplaced or small <= 8:
                break
            big, small = int(big * 0.85), max(8, int(small * 0.85))
        return placements, unplaced

    def paint(self, context, placements, style, seed=1):
        """Draw the words. style is one of:
        ("colors", [(r, g, b), ...])      each word gets one of them
        ("gradient", [(r, g, b, a), ...]) runs along every word
        ("pattern", cairo.ImageSurface, turn)  tiled inside the words; when turn is
                                          true it rotates with each word
        """
        kind, value = style[:2]
        turn = kind == "pattern" and len(style) > 2 and style[2]
        pick = random.Random(seed)
        if kind == "pattern":
            source = cairo.SurfacePattern(value)
            source.set_extend(cairo.EXTEND_REPEAT)
        for word, size, angle, x, y, info in placements:
            if kind == "colors":
                context.set_source_rgb(*pick.choice(value))
            elif kind == "pattern":
                matrix = cairo.Matrix()
                if turn:  # anchor the tiles to the word, along its reading direction
                    matrix.rotate(-math.radians(angle))
                    matrix.translate(-(x + info[0] / 2), -(y + info[1] / 2))
                source.set_matrix(matrix)
                context.set_source(source)
            else:  # from the first letter to the last, whatever the direction
                cx, cy, half = x + info[0] / 2, y + info[1] / 2, info[4] / 2
                dx = math.cos(math.radians(angle)) * half
                dy = math.sin(math.radians(angle)) * half
                gradient = cairo.LinearGradient(cx - dx, cy - dy, cx + dx, cy + dy)
                for index, color in enumerate(value):
                    gradient.add_color_stop_rgba(index / (len(value) - 1), *color)
                context.set_source(gradient)
            context.mask_surface(self._mask(word, size, angle, info), x, y)

    def write_png(self, placements, width, height, path, style=("colors", [(0, 0, 0)]),
                  background=None, offset=(0, 0), seed=1):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        context = cairo.Context(surface)
        if background:
            context.set_source_rgb(*background)
            context.paint()
        context.translate(*offset)
        self.paint(context, placements, style, seed)
        surface.write_to_png(path)
