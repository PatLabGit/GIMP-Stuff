#!/usr/bin/env python3
# Audio-SWARM for GIMP
# Copyright (C) 2026 Patrice Laborda (PixLab)
#
# This is free software: you can redistribute it and/or modify it under the
# terms of the GNU Affero General Public License as published by the Free
# Software Foundation, either version 3 of the License, or (at your option)
# any later version.
#
# It is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for
# more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.

"""Audio-SWARM for GIMP 3: draw an audio file as a sinusoidal wave on a new layer.

Filters > Render > Audio-SWARM...

The wave is built by ``swarm_engine`` (no GIMP code there) and handed to GIMP as a
path, which GIMP strokes onto a new, alpha-locked layer called "Audio-SWARM". The
wave fills the selection's bounding box, or the whole canvas without a selection.
"""
import json
import os
import sys

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("GimpUi", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, GimpUi, GLib, GObject  # noqa: E402

import swarm_engine as engine  # noqa: E402

PROCEDURE = "audio-swarm"
LAYER_NAME = "Audio-SWARM"
PATH_NAME = "Audio-SWARM wave"

SHAPE_LABELS = {"sine": "Sine", "triangle": "Triangle", "sawtooth": "Sawtooth", "square": "Square"}
ENVELOPE_LABELS = {
    "audio": "Follow audio", "soft": "Soft", "sharp": "Sharp", "bell": "Bell",
    "edges": "Edges", "fade_in": "Fade in", "fade_out": "Fade out", "flat": "Flat (no audio)",
}
MODE_LABELS = {"linear": "Linear", "circular": "Circular"}
COLOR_LABELS = {"foreground": "Foreground color", "gradient": "Active gradient (left to right)"}

# Numeric settings shown as a slider plus a spin box with +/- buttons.
SLIDERS = ("cycles", "amplitude", "compression", "roundness", "line-width",
           "inner-radius", "outer-radius", "rotation")

WINDOW_SIZE_FILE = "audio-swarm-window.json"   # stored in GIMP's user folder
MIN_WINDOW, MAX_WINDOW = 300, 4000
DEFAULT_WINDOW = (600, 750)                    # first time, before the user resizes it

DEFAULTS = engine.Params()
RW = GObject.ParamFlags.READWRITE


def window_size_file():
    return os.path.join(Gimp.directory(), WINDOW_SIZE_FILE)


def load_window_size():
    """The dialog size saved last time, or None."""
    try:
        with open(window_size_file(), "r", encoding="utf-8") as handle:
            width, height = (int(v) for v in json.load(handle))
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    if MIN_WINDOW <= width <= MAX_WINDOW and MIN_WINDOW <= height <= MAX_WINDOW:
        return width, height
    return None


def save_window_size(width, height):
    """Remember the dialog size; failing to save is never worth an error."""
    try:
        with open(window_size_file(), "w", encoding="utf-8") as handle:
            json.dump([int(width), int(height)], handle)
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def make_choice(labels):
    """A GimpChoice whose nicks are the engine's own names."""
    choice = Gimp.Choice.new()
    for index, (nick, label) in enumerate(labels.items()):
        choice.add(nick, index, label, "")
    return choice


class AudioSwarm(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROCEDURE]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, self.run, None)
        procedure.set_image_types("*")
        procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE |
                                       Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        procedure.set_menu_label("Audio-SWARM...")
        procedure.add_menu_path("<Image>/Filters/Render")
        procedure.set_documentation(
            "Draw an audio file as a sinusoidal wave on a new layer",
            "Reads one audio file (mp3, opus, ogg, m4a, wav...) with ffmpeg and strokes a wave "
            "shaped by its loudness on a new alpha-locked layer, inside the selection's bounding "
            "box (or the whole canvas).",
            name)
        procedure.set_attribution("Patrice Laborda (PixLab)", "Patrice Laborda (PixLab) - AGPL-3.0-or-later", "2026")

        procedure.add_file_argument("audio-file", "Audio file", "The audio file to draw",
                                    Gimp.FileChooserAction.OPEN, False, None, RW)
        procedure.add_choice_argument("mode", "Mode", "Linear wave or a ring",
                                      make_choice(MODE_LABELS), DEFAULTS.mode, RW)
        procedure.add_int_argument("cycles", "Oscillation cycles", "Full oscillations along the wave",
                                   1, engine.MAX_CYCLES, DEFAULTS.cycles, RW)
        procedure.add_double_argument("amplitude", "Amplitude", "Wave height, 0.01 to 1",
                                      0.01, 1.0, DEFAULTS.amplitude, RW)
        procedure.add_double_argument("compression", "Compression",
                                      "Positive squeezes cycles to the centre, negative to the ends",
                                      -1.0, 1.0, DEFAULTS.compression, RW)
        procedure.add_choice_argument("wave-shape", "Wave shape", "Base wave shape",
                                      make_choice(SHAPE_LABELS), DEFAULTS.shape, RW)
        procedure.add_double_argument("roundness", "Peak roundness", "0 sharp peaks, 1 fully rounded",
                                      0.0, 1.0, DEFAULTS.roundness, RW)
        procedure.add_choice_argument("envelope", "Envelope", "How the loudness shapes the wave",
                                      make_choice(ENVELOPE_LABELS), DEFAULTS.envelope, RW)
        procedure.add_double_argument("line-width", "Line width (px)", "Stroke width in pixels",
                                      0.5, 500.0, 3.0, RW)
        procedure.add_choice_argument("color-source", "Color", "What colors the wave",
                                      make_choice(COLOR_LABELS), "foreground", RW)
        procedure.add_boolean_argument("lock-alpha", "Lock transparency for easy recolor",
                                       "Lock the layer's alpha channel so fills only recolor the wave",
                                       False, RW)
        procedure.add_double_argument("inner-radius", "Inner radius (circular)",
                                      "Inner edge of the ring, fraction of the half-box",
                                      0.05, 0.97, DEFAULTS.inner_radius, RW)
        procedure.add_double_argument("outer-radius", "Outer radius (circular)",
                                      "Outer edge of the ring, fraction of the half-box",
                                      0.10, 0.98, DEFAULTS.outer_radius, RW)
        procedure.add_double_argument("rotation", "Rotation (circular, degrees)", "Rotate the ring",
                                      -360.0, 360.0, DEFAULTS.rotation, RW)
        return procedure

    # ------------------------------------------------------------------
    def run(self, procedure, run_mode, image, drawables, config, run_data):
        if run_mode == Gimp.RunMode.INTERACTIVE:
            GimpUi.init("audio-swarm.py")
            dialog = GimpUi.ProcedureDialog.new(procedure, config, "Audio-SWARM")
            for name in SLIDERS:
                try:
                    dialog.get_scale_entry(name, 1.0)   # created first, fill() then reuses it
                except (AttributeError, TypeError):
                    break                               # older API: plain spin boxes are fine
            dialog.fill(None)
            dialog.set_default_size(*(load_window_size() or DEFAULT_WINDOW))
            accepted = dialog.run()
            save_window_size(*dialog.get_size())    # resize once, it reopens that size
            dialog.destroy()
            if not accepted:
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())
        else:
            Gegl.init(None)

        try:
            self.draw(image, config)
        except (engine.EngineError, ValueError) as error:
            return self.fail(procedure, str(error))
        except GLib.Error as error:
            return self.fail(procedure, "GIMP error: " + error.message)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())

    @staticmethod
    def fail(procedure, message):
        Gimp.message("Audio-SWARM: " + message)
        return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, GLib.Error(message))

    # ------------------------------------------------------------------
    def draw(self, image, config):
        get = config.get_property
        audio = get("audio-file")
        if audio is None or not audio.get_path():
            raise ValueError("Choose an audio file.")
        params = engine.Params(
            mode=get("mode"), cycles=get("cycles"), amplitude=get("amplitude"),
            compression=get("compression"), shape=get("wave-shape"), roundness=get("roundness"),
            envelope=get("envelope"), inner_radius=get("inner-radius"),
            outer_radius=get("outer-radius"), rotation=get("rotation"))
        line_width = float(get("line-width"))
        use_gradient = get("color-source") == "gradient"
        lock_alpha = bool(get("lock-alpha"))

        x, y, width, height, has_selection = self.target_box(image)

        Gimp.progress_init("Audio-SWARM: reading audio...")
        try:
            levels = engine.levels_from_audio(audio.get_path())
            Gimp.progress_update(0.5)
            wave = engine.build_wave(params, levels, width, height)
            Gimp.progress_update(0.7)
            self.paint(image, wave, x, y, width, height, line_width, use_gradient, lock_alpha, has_selection)
            Gimp.progress_update(1.0)
        finally:
            Gimp.progress_end()
        Gimp.displays_flush()

    @staticmethod
    def target_box(image):
        """Selection bounding box (image coordinates), else the whole canvas."""
        result = Gimp.Selection.bounds(image)
        non_empty, x1, y1, x2, y2 = result[-5:]   # tolerate a leading success flag
        if non_empty and x2 > x1 and y2 > y1:
            return x1, y1, x2 - x1, y2 - y1, True
        return 0, 0, image.get_width(), image.get_height(), False

    def paint(self, image, wave, x, y, width, height, line_width, use_gradient, lock_alpha, has_selection):
        pad = int(line_width) + 4                  # room for the stroke outside the box
        layer_type = (Gimp.ImageType.GRAYA_IMAGE if image.get_base_type() == Gimp.ImageBaseType.GRAY
                      else Gimp.ImageType.RGBA_IMAGE)
        saved_selection = None
        image.undo_group_start()
        Gimp.context_push()
        try:
            if has_selection:
                # The stroke must not be clipped to a stretched or irregular selection.
                saved_selection = Gimp.Selection.save(image)
                Gimp.Selection.none(image)

            layer = Gimp.Layer.new(image, LAYER_NAME, width + 2 * pad, height + 2 * pad,
                                   layer_type, 100.0, Gimp.LayerMode.NORMAL)
            image.insert_layer(layer, None, 0)
            layer.set_offsets(x - pad, y - pad)
            layer.fill(Gimp.FillType.TRANSPARENT)

            path = Gimp.Path.new(image, PATH_NAME)
            path.stroke_new_from_points(Gimp.PathStrokeType.BEZIER,
                                        wave.control_points(x, y), wave.closed)
            image.insert_path(path, None, 0)

            Gimp.context_set_stroke_method(Gimp.StrokeMethod.LINE)
            Gimp.context_set_line_width(line_width)
            Gimp.context_set_line_cap_style(Gimp.CapStyle.ROUND)
            Gimp.context_set_line_join_style(Gimp.JoinStyle.ROUND)
            Gimp.context_set_antialias(True)
            Gimp.context_set_opacity(100.0)
            Gimp.context_set_paint_mode(Gimp.LayerMode.NORMAL)
            layer.edit_stroke_item(path)

            if use_gradient:
                # The gradient must only color the wave, so the alpha is locked while it is applied.
                layer.set_lock_alpha(True)
                layer.edit_gradient_fill(Gimp.GradientType.LINEAR, 0.0, False, 1, 0.2, True,
                                         float(pad), 0.0, float(pad + width), 0.0)
            # Left locked only if the user asked: later fills then recolor the wave, never its shape.
            layer.set_lock_alpha(lock_alpha)
            image.set_selected_layers([layer])
        finally:
            if saved_selection is not None:
                image.select_item(Gimp.ChannelOps.REPLACE, saved_selection)
                image.remove_channel(saved_selection)
            Gimp.context_pop()
            image.undo_group_end()


Gimp.main(AudioSwarm.__gtype__, sys.argv)
