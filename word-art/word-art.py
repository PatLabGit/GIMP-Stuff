#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Word Art: a GIMP 3 Python plug-in that creates random text art.

Draws on the image that is currently open, using its full size. Iterates through installed fonts (or your own lines of text) and randomizes
size, position, color, opacity and rotation of each text layer.

Copyright (C) 2011 Andrei Roslovtsev ~ www.bytes-and-pixels.com
Updated and ported to GIMP 3 by rich2005, December 2026.
Tabs added by Patrice Laborda (PixLab), January 2027.

How this file is organised:
    1. Colour helpers
    2. make_poster()   creates the text layers
    3. show_dialog()   builds the window, including the two tabs
    4. run()           what happens when you choose the menu entry
    5. WordArt class   registers the plug-in and declares every setting

This program is free software; you can redistribute it and/or
modify it under the terms of the GNU General Public License
as published by the Free Software Foundation version 2
of the License.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA
"""

import math
import random
import re
import sys

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gegl', '0.4')
gi.require_version('Babl', '0.1')
from gi.repository import Babl, Gegl, Gimp, GimpUi, GLib, GObject, Gtk

PROC_NAME = "python-fu-word-art"   # unique name GIMP uses for this plug-in
RW = GObject.ParamFlags.READWRITE  # every setting can be read and changed
DIALOG_WIDTH = 550                 # minimum width of the window, in pixels


# ---------------------------------------------------------------------------
# 1. Colour helpers
# ---------------------------------------------------------------------------


def clamp(x, minimum, maximum):
    """Keep x between minimum and maximum."""
    return max(minimum, min(x, maximum))


def rgb_format():
    # Gamma-encoded sRGB, 0-255: the same numbers GIMP 2 used
    return Babl.format("R'G'B' u8")


def to_rgb(color):
    """Gegl.Color -> (red, green, blue)."""
    return tuple(color.get_bytes(rgb_format()).get_data())


def from_rgb(rgb):
    """(red, green, blue) -> Gegl.Color."""
    color = Gegl.Color.new("black")
    color.set_bytes(rgb_format(), GLib.Bytes.new(bytes(rgb)))
    return color


# ---------------------------------------------------------------------------
# 2. Creating the word art
# ---------------------------------------------------------------------------
def make_poster(image, config):
    """Add random text layers to `image`, using the settings in `config`."""
    p = config.get_property  # short alias: p("seed") reads the "seed" setting
    img_w, img_h = image.get_width(), image.get_height()

    # Each "base" value is randomly changed by up to its "variation" value
    base_rgb, tc_var = to_rgb(p("text-color")), p("color-variation")
    base_ts, ts_var = p("text-size"), p("size-variation")
    base_to, to_var = p("opacity"), p("opacity-variation")
    tr_var = p("rotation-variation")

    # Same seed + same settings = same result
    rng = random.Random(p("seed"))

    # Which fonts to use
    fonts = Gimp.fonts_get_list("")
    if p("font-range") == "limited":
        lower, upper = p("lower-limit"), p("upper-limit")
        if lower > upper:
            raise ValueError("Lower limit must not be greater than upper limit.")
        fonts = fonts[lower - 1:upper]  # 1-based, inclusive
    if not fonts:
        raise ValueError("No fonts found in the selected range.")

    # Which words to write
    if p("text-mode") == "input":
        # Keep only lines containing at least one word character
        strings = [s for s in (p("text") or "").split("\n") if re.search(r"\w", s)]
    else:
        strings = [font.get_name() for font in fonts]
    if not strings:
        raise ValueError("You didn't provide any text.")

    # How many text layers to create
    count = p("custom-count") if p("iterations") == "custom" else len(fonts)

    size_min = max(8, base_ts - ts_var)  # never smaller than 8 px
    size_max = max(size_min, base_ts + ts_var)

    # Optional solid background layer. It goes on top of your existing
    # layers (hiding them) and underneath the new text.
    if p("add-background"):
        # The layer type must match the image: colour, grayscale or indexed
        layer_type = {
            Gimp.ImageBaseType.RGB: Gimp.ImageType.RGBA_IMAGE,
            Gimp.ImageBaseType.GRAY: Gimp.ImageType.GRAYA_IMAGE,
            Gimp.ImageBaseType.INDEXED: Gimp.ImageType.INDEXEDA_IMAGE,
        }[image.get_base_type()]
        background = Gimp.Layer.new(image, "Word Art BG", img_w, img_h,
                                    layer_type, 100.0, Gimp.LayerMode.NORMAL)
        image.insert_layer(background, None, 0)  # None, 0 = top of the stack
        Gimp.context_set_background(p("background-color"))
        background.fill(Gimp.FillType.BACKGROUND)

    # Where to put the text. Purely random positions tend to clump, so divide
    # the image into a grid with at least one cell per text, then use the cells
    # in random order with a random position inside each one.
    cols = max(1, round(math.sqrt(count * img_w / img_h)))
    rows = math.ceil(count / cols)
    cells = [(col, row) for row in range(rows) for col in range(cols)]
    rng.shuffle(cells)

    Gimp.progress_init("Creating word art")

    for i in range(count):
        size = rng.randint(size_min, size_max)
        rgb = [rng.randint(clamp(c - tc_var, 0, 255), clamp(c + tc_var, 0, 255))
               for c in base_rgb]

        # "i % len(...)" starts again at the beginning when a list runs out
        layer = Gimp.TextLayer.new(image, strings[i % len(strings)],
                                   fonts[i % len(fonts)], size,
                                   Gimp.Unit.pixel())
        image.insert_layer(layer, None, 0)
        layer.set_color(from_rgb(rgb))

        angle = rng.randint(-tr_var, tr_var)
        if angle:
            # Rotate around the layer's own center
            layer = layer.transform_rotate(math.radians(angle), True, 0, 0)

        # Pick the spot for the CENTER of the text. set_offsets() wants the
        # top-left corner, so step back by half the layer's width and height.
        col, row = cells[i]
        center_x = (col + rng.random()) * img_w / cols
        center_y = (row + rng.random()) * img_h / rows
        layer.set_offsets(round(center_x - layer.get_width() / 2),
                          round(center_y - layer.get_height() / 2))

        opacity = clamp(rng.randint(base_to - to_var, base_to + to_var), 0, 100)
        layer.set_opacity(opacity)

        Gimp.progress_update((i + 1) / count)

    if p("flatten"):
        image.flatten()  # merges ALL layers, including your original ones


# ---------------------------------------------------------------------------
# 3. The dialog window and its tabs
# ---------------------------------------------------------------------------
#
# HOW TO MAKE TABS (copy this recipe into your own plug-in)
#
# GimpUi.ProcedureDialog builds widgets from the settings declared in
# do_create_procedure(). You refer to each widget by the setting's name.
# A tabbed window ("notebook") takes four steps:
#
#   Step 1  Make a title for each tab:
#               dialog.get_label("my-tab-label", "Title", False, False)
#           (the two False mean: no markup, no keyboard mnemonic)
#
#   Step 2  Make the contents of each tab, a box listing setting names
#           from top to bottom:
#               dialog.fill_box("my-page", ["setting-a", "setting-b"])
#
#   Step 3  Join titles and contents into a notebook. Both lists must be
#           in the same order:
#               dialog.fill_notebook("my-notebook",
#                                    ["my-tab-label", ...],
#                                    ["my-page", ...])
#
#   Step 4  Put the notebook in the window:
#               dialog.fill(["my-notebook"])
#
# The IDs ("my-tab-label", "my-page", "my-notebook") are names you invent.
# Each must be different, and none may be the same as a setting's name.
#
# To move a setting to another tab, move its name to the other list.
# To add a third tab, repeat steps 1 and 2, then add the new IDs to step 3.
# ---------------------------------------------------------------------------
def show_dialog(procedure, config):
    """Show the window. Returns True for OK, False for Cancel."""
    GimpUi.init(PROC_NAME)
    dialog = GimpUi.ProcedureDialog.new(procedure, config, "Word Art")
    dialog.set_size_request(DIALOG_WIDTH, -1)  # -1 = automatic height

    # Tabs, step 1: the titles
    dialog.get_label("general-tab-label", "General", False, False)
    dialog.get_label("appearance-tab-label", "Appearance", False, False)

    # Give every numeric input a slider in front of its number box. These
    # must be created before fill_box(), which then reuses them.
    # The ranges apply to the slider only: larger values can still be typed.
    font_count = clamp(len(Gimp.fonts_get_list("")), 2, 100000)
    slider_ranges = {
        "lower-limit": (1, font_count),
        "upper-limit": (1, font_count),
        "custom-count": (0, 500),
        "seed": (1, 2000),
        "color-variation": (0, 255),
        "text-size": (1, 300),
        "size-variation": (0, 300),
        "rotation-variation": (0, 180),
        "opacity": (1, 100),
        "opacity-variation": (0, 100),
    }
    for key, (low, high) in slider_ranges.items():
        scale = dialog.get_scale_entry(key, 1.0)
        scale.set_bounds(low, high, True)

    # Multi-line text box: Enter starts a new line
    dialog.get_label("text-label", "Text (one phrase per line)", False, False)
    text_view = dialog.get_widget("text", Gtk.TextView)
    text_view.set_accepts_tab(False)  # Tab still moves to the next control
    text_window = dialog.fill_scrolled_window("text-window", "text")
    text_window.set_min_content_height(160)
    text_window.set_shadow_type(Gtk.ShadowType.IN)

    # Tabs, step 2: the contents
    # General tab: fonts and text source
    dialog.fill_box("general-page", [
        "font-range", "lower-limit", "upper-limit", "iterations",
        "custom-count", "text-mode", "text-label", "text-window", "seed",
    ])

    # Appearance tab: colors and visual variation
    dialog.fill_box("appearance-page", [
        "add-background", "background-color", "text-color",
        "color-variation", "text-size", "size-variation",
        "rotation-variation", "opacity", "opacity-variation", "flatten",
    ])

    # Grey out the background color while "Add background layer" is unticked
    dialog.set_sensitive("background-color", True, config,
                         "add-background", False)

    # Tabs, step 3: join titles and contents
    dialog.fill_notebook(
        "settings-notebook",
        ["general-tab-label", "appearance-tab-label"],
        ["general-page", "appearance-page"],
    )
    # Tabs, step 4: put the notebook in the window
    dialog.fill(["settings-notebook"])

    accepted = dialog.run()
    dialog.destroy()
    return accepted


# ---------------------------------------------------------------------------
# 4. Running the plug-in
# ---------------------------------------------------------------------------
def run(procedure, run_mode, image, drawables, config, data):
    """Called by GIMP with the current image."""
    if run_mode == Gimp.RunMode.INTERACTIVE and not show_dialog(procedure, config):
        return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())

    image.undo_group_start()  # so that a single Undo removes everything
    Gimp.context_push()       # remember your current colors and tool settings
    selection = None
    try:
        # With an active selection, rotating a layer would only rotate the
        # selected pixels, so put the selection aside and restore it after.
        if not Gimp.Selection.is_empty(image):
            selection = Gimp.Selection.save(image)
            Gimp.Selection.none(image)

        Gimp.context_set_defaults()
        Gimp.context_set_transform_resize(Gimp.TransformResize.ADJUST)
        make_poster(image, config)
    except Exception as exc:
        error = GLib.Error.new_literal(Gimp.PlugIn.error_quark(), str(exc), 0)
        return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, error)
    finally:
        if selection is not None:
            image.select_item(Gimp.ChannelOps.REPLACE, selection)
            image.remove_channel(selection)
        Gimp.context_pop()
        image.undo_group_end()
        Gimp.displays_flush()  # refresh the screen

    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


# ---------------------------------------------------------------------------
# 5. Registering the plug-in with GIMP
# ---------------------------------------------------------------------------
def make_choice(*options):
    choice = Gimp.Choice.new()
    for number, (nick, label) in enumerate(options):
        choice.add(nick, number, label, "")
    return choice


class WordArt(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False, None, None

    def do_query_procedures(self):
        return [PROC_NAME]

    def do_create_procedure(self, name):
        Gegl.init(None)

        proc = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, run, None)
        # Needs an open image (any type); it doesn't matter which layers
        # are selected.
        proc.set_image_types("*")
        proc.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE |
                                  Gimp.ProcedureSensitivityMask.DRAWABLES |
                                  Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        proc.set_menu_label("_Word Art...")
        proc.add_menu_path("<Image>/Filters/Render")
        proc.set_documentation("Create a poster art from text strings",
                               "Create random poster art from text strings "
                               "on the current image", name)
        proc.set_attribution(
            "Andrei Roslovtsev, rich2005, Patrice Laborda (PixLab)",
            "Andrei Roslovtsev ~ www.bytes-and-pixels.com",
            "2011-2027")

        def add_int(key, label, low, high, default):
            proc.add_int_argument(key, label, label, low, high, default, RW)

        def add_choice(key, label, default, *options):
            proc.add_choice_argument(key, label, label, make_choice(*options), default, RW)

        def add_color(key, label, default):
            proc.add_color_argument(key, label, label, False,
                                    Gegl.Color.new(default), RW)

        # The settings. Arguments are: name, label, then the limits and default.
        # The name is what show_dialog() and make_poster() use.
        add_choice("font-range", "Font range", "all",
                   ("all", "All fonts"), ("limited", "Limited fonts"))
        add_int("lower-limit", "Lower limit", 1, 100000, 1)
        add_int("upper-limit", "Upper limit", 1, 100000, 10)
        add_choice("iterations", "Iterations", "fonts",
                   ("fonts", "Font number"), ("custom", "Custom"))
        add_int("custom-count", "Custom iterations", 0, 2000, 50)
        proc.add_boolean_argument("add-background", "Add background layer",
                                  "Add background layer", False, RW)
        add_color("background-color", "Background color", "#fafafa")
        add_color("text-color", "Base text color", "#8c9baf")
        add_int("color-variation", "Text color variation", 0, 255, 50)
        add_int("text-size", "Base text size (px)", 1, 2000, 24)
        add_int("size-variation", "Text size variation (px)", 0, 1000, 100)
        add_int("rotation-variation", "Rotation variation (degrees)", 0, 180, 10)
        add_int("opacity", "Base text opacity (%)", 1, 100, 80)
        add_int("opacity-variation", "Opacity variation (%)", 0, 100, 20)
        add_choice("text-mode", "Text options", "input",
                   ("names", "Font names"), ("input", "User input"))
        proc.add_string_argument("text", "Text", "One phrase per line",
                                 "Python\nGimp", RW)
        add_int("seed", "Random seed", 1, 2000, 1000)
        proc.add_boolean_argument("flatten", "Flatten image", "Flatten image", False, RW)

        return proc


Gimp.main(WordArt.__gtype__, sys.argv)
