#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Word Fill for GIMP 3.2+
# Copyright (C) 2026 Patrice Laborda (PixLab) 
#
# Download at https://github.com/PatLabGit/GIMP-Stuff
# 
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
"""Word Fill for GIMP 3.2+. Copyright (C) 2026 Patrice Laborda (PixLab). GPL-3.0-or-later."""
import os
import sys
import tempfile

import gi
gi.require_version("Gimp", "3.0")
gi.require_version("GimpUi", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, GimpUi, Gio, GLib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wf_pack import rows_from_alpha
from wf_ui import WordFillWindow, t

NAME = "plug-in-pixlab-word-fill"


def read_selection(image):
    """(x, y, width, height, blocked_rows(cell)) for the selection, or None."""
    if Gimp.Selection.is_empty(image):
        return None
    found = Gimp.Selection.bounds(image)
    x1, y1, x2, y2 = list(found)[-4:]
    width, height = x2 - x1, y2 - y1
    buffer = image.get_selection().get_buffer()
    data = bytes(buffer.get(Gegl.Rectangle.new(x1, y1, width, height), 1.0,
                            "Y u8", Gegl.AbyssPolicy.CLAMP))
    outside = data.translate(bytes(255 - value for value in range(256)))
    # A cell is blocked if any of its pixels is outside the selection.
    return (x1, y1, width, height,
            lambda cell: rows_from_alpha(outside, width, height, width, cell))


class WordFill(Gimp.PlugIn):
    def do_query_procedures(self):
        return [NAME]

    def do_set_i18n(self, name):
        return False

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, self.run, None)
        procedure.set_image_types("*")
        procedure.set_menu_label("Word Fill…")
        procedure.add_menu_path("<Image>/Filters/Render/")
        procedure.set_documentation(t("Fill the image with words"),
                                    t("Fill the image with words"), name)
        procedure.set_attribution("Patrice Laborda (PixLab)", "Patrice Laborda (PixLab)", "2026/12/29")
        return procedure

    def run(self, procedure, run_mode, image, drawables, config, data):
        if run_mode != Gimp.RunMode.INTERACTIVE:
            return procedure.new_return_values(Gimp.PDBStatusType.CALLING_ERROR, GLib.Error())
        GimpUi.init(NAME)
        Gegl.init(None)
        try:
            selection = read_selection(image)
        except Exception as error:  # the rest of the plug-in still works
            selection = None
            Gimp.message("Word Fill: " + t("The selection could not be read.") + " " + str(error))
        window = WordFillWindow(image.get_width(), image.get_height(),
                                os.path.join(Gimp.directory(), "word-fill.json"), selection)
        accepted = window.run()
        if accepted:
            self.add_layer(image, window)
        window.destroy()
        status = Gimp.PDBStatusType.SUCCESS if accepted else Gimp.PDBStatusType.CANCEL
        return procedure.new_return_values(status, GLib.Error())

    def add_layer(self, image, window):
        result = window.result
        handle, path = tempfile.mkstemp(suffix=".png")
        os.close(handle)
        try:
            result["renderer"].write_png(
                result["placements"], image.get_width(), image.get_height(), path,
                window.colors(), window.background_color(),
                result["offset"], result["seed"])
            layer = Gimp.file_load_layer(
                Gimp.RunMode.NONINTERACTIVE, image, Gio.File.new_for_path(path))
            layer.set_name("Word Fill (seed %d)" % result["seed"])
            image.undo_group_start()
            image.insert_layer(layer, None, 0)
            image.undo_group_end()
            Gimp.displays_flush()
        finally:
            os.unlink(path)


Gimp.main(WordFill.__gtype__, sys.argv)
