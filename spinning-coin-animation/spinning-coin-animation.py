#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BA_SPINNING_COIN_ANIM  --  port to GIMP 3.x (written for 3.2.x)

Creates the frames for a spinning coin animation in a NEW image.
Original (GIMP 2.x, Python-Fu) by Brian Andersen, July 2017.
Ported with new options to GIMP 3.x (written for 3.2.x) by Patrice Laborda (PixLab), 2026/12/14.
Download at https://github.com/PatLabGit/GIMP-Stuff 
=======================================================================
LAYER SETUP (top -> bottom in the Layers dialog)
  1. Top layer     = the FRONT of the coin
  2. Middle layer  = the BACK of the coin
  3. Bottom layer  = pattern for the coin's outer EDGE
                     (use a vertical gradient; horizontal gives moire)
=======================================================================
Your image is never modified: the plug-in works on a copy and opens the
finished frames (and only the frames) in a new image.

INSTALL (GIMP 3 requires each plug-in in its own folder with the same name):
  <your GIMP profile>/plug-ins/spinning-coin-animation/spinning-coin-animation.py
  On Linux/macOS make it executable:  chmod +x spinning-coin-animation.py
  (Edit > Preferences > Folders > Plug-ins shows the folders GIMP scans.)
  Restart GIMP. Menu: Filters > Animation > Spinning Coin Animation...

It is SLOW: Map Object runs once per frame.

EXPORT TIP: for a transparent coin, export the new image as GIF/WebP with
"As animation" and the frame disposal set to "One frame per layer (replace)".
"""

import sys

import gi

gi.require_version("Gimp", "3.0")
from gi.repository import Gimp  # noqa: E402

gi.require_version("GimpUi", "3.0")
from gi.repository import GimpUi  # noqa: E402

gi.require_version("Gegl", "0.4")
from gi.repository import Gegl  # noqa: E402
from gi.repository import GLib, GObject  # noqa: E402

PROC_NAME = "ba-spinning-coin-anim"
MAP_OBJECT_PROC = "plug-in-map-object"

# Original developer's values.
DEFAULT_COIN_SIZE = 0.25
MAX_COIN_SIZE = 0.45

# Degrees per step: only divisors of 360, so the loop closes seamlessly.
STEPS = (5, 6, 8, 9, 10, 12, 15, 18, 20, 24, 30)
DEFAULT_STEP = 10


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _wrap(angle):
    """Wrap an angle in degrees into the range (-180, 180]."""
    angle %= 360
    return angle if angle <= 180 else angle - 360


def frame_angles(step, out_of_phase, right_to_left):
    """Rotation angles for one full turn.

    Left to right is the original order. Out of phase starts 90 degrees
    further on (the original started at 100 with 10 degree steps).
    Right to left mirrors every angle, so the coin turns the other way.
    """
    count = 360 // step
    start = step + 90 if out_of_phase else 0
    angles = [_wrap(start + step * i) for i in range(count)]
    if right_to_left:
        angles = [_wrap(-a) for a in angles]
    return angles


def _prop_names(config):
    return [p.name for p in config.list_properties()]


def _try_set(config, candidates, value):
    """Set the first existing property from `candidates` to `value`.

    Returns the name that was set, or None if no candidate exists / took.
    """
    names = _prop_names(config)
    for cand in candidates:
        for name in (cand, cand.replace("_", "-")):
            if name in names:
                try:
                    config.set_property(name, value)
                except (TypeError, ValueError, GLib.Error):
                    continue
                try:
                    now = config.get_property(name)
                except Exception:
                    return name
                if isinstance(value, (str, bool, int, float)) and now != value:
                    continue
                return name
    return None


def _set_required(config, candidates, value, missing):
    if _try_set(config, candidates, value) is None:
        missing.append(candidates[0])


def _set_drawables(config, layer, missing):
    """Pass the target layer, trying every form GIMP 3 may expect."""
    names = _prop_names(config)
    errors = []

    def attempt(label, fn):
        try:
            fn()
            return True
        except Exception as exc:
            errors.append("%s: %s" % (label, exc))
            return False

    if "drawables" in names:
        if hasattr(config, "set_core_object_array") and attempt(
            "set_core_object_array",
            lambda: config.set_core_object_array("drawables", [layer]),
        ):
            return
        if attempt(
            "set_property(list)", lambda: config.set_property("drawables", [layer])
        ):
            return
        if hasattr(Gimp, "ObjectArray") and attempt(
            "set_property(ObjectArray)",
            lambda: config.set_property(
                "drawables", Gimp.ObjectArray.new(Gimp.Drawable, [layer], False)
            ),
        ):
            return
    if "drawable" in names and attempt(
        "set_property(drawable)", lambda: config.set_property("drawable", layer)
    ):
        return
    missing.append("drawables (could not set target layer: %s)" % "; ".join(errors))


def _choice_nicks(config, name):
    try:
        return list(config.find_property(name).get_choice().list_nicks())
    except Exception:
        return None


def _set_choice(config, name, wanted, missing):
    """Set a choice argument; `wanted` lists acceptable nicks, best first."""
    nicks = _choice_nicks(config, name)
    candidates = list(wanted)
    if nicks:
        key = wanted[-1]
        candidates += [n for n in nicks if key in n]
    for cand in candidates:
        try:
            config.set_property(name, cand)
        except Exception:
            continue
        try:
            if config.get_property(name) == cand:
                return
        except Exception:
            return
    missing.append("%s (valid values: %s)" % (name, nicks))


def describe_config(config):
    """Readable dump of the config, for error messages."""
    lines = []
    for name in sorted(_prop_names(config)):
        try:
            lines.append("%s = %r" % (name, config.get_property(name)))
        except Exception:
            lines.append("%s = <unreadable>" % name)
    return "\n".join(lines)


def build_config(proc, image, layer, top, bot, angle_z, coin_size, missing):
    """Build the Map Object config for one frame."""
    config = proc.create_config()

    _try_set(config, ["run-mode"], Gimp.RunMode.NONINTERACTIVE)
    _try_set(config, ["image"], image)
    _set_drawables(config, layer, missing)

    _set_choice(config, "map-type", ["map-cylinder", "cylinder"], missing)

    # viewpoint / position / axes
    for axis, v in zip("xyz", (0.25, 0.25, 3.0)):
        _set_required(config, ["viewpoint-" + axis], v, missing)
    for axis, v in zip("xyz", (0.5, 0.5, 0.0)):
        _set_required(config, ["position-" + axis], v, missing)
    for axis, v in zip("xyz", (1.0, 0.0, 0.0)):
        _set_required(config, ["first-axis-" + axis, "firstaxis-" + axis], v, missing)
    for axis, v in zip("xyz", (0.0, 1.0, 0.0)):
        _set_required(config, ["second-axis-" + axis, "secondaxis-" + axis], v, missing)

    # rotation
    for axis, v in zip("xyz", (90.0, 0.0, float(angle_z))):
        _set_required(
            config, ["rotation-angle-" + axis, "rotationangle-" + axis, "alpha"], v, missing
        )

    # light: "no light" like the original script
    _set_choice(config, "light-type", ["no-light", "none"], missing)
    _try_set(config, ["light-color", "lightcolor"], Gegl.Color.new("#ffffff"))
    for axis, v in zip("xyz", (-0.5, -0.5, 2.0)):
        _try_set(config, ["light-position-" + axis, "lightposition-" + axis], v)
    for axis, v in zip("xyz", (-1.0, -1.0, -1.0)):
        _try_set(config, ["light-direction-" + axis, "lightdirection-" + axis], v)

    # material
    _try_set(config, ["ambient-intensity"], 0.3)
    _try_set(config, ["diffuse-intensity"], 1.0)
    _try_set(config, ["diffuse-reflectivity"], 0.5)
    _try_set(config, ["specular-reflectivity"], 0.05)
    _try_set(config, ["highlight"], 27.0)

    # options
    _try_set(config, ["antialiasing"], True)
    _try_set(config, ["tiled"], False)
    _try_set(config, ["new-image", "create-new-image", "newimage"], False)
    _try_set(config, ["new-layer", "create-new-layer"], False)
    _try_set(config, ["transparent-background", "transparentbackground"], True)

    # cylinder geometry
    _set_required(config, ["cylinder-radius", "radius"], float(coin_size), missing)
    _set_required(config, ["cylinder-length", "cylinder_length"], 0.03, missing)
    for axis in "xyz":
        _try_set(config, ["scale-" + axis, axis + "-scale"], 0.0)

    # cylinder caps: top = front layer, bottom = back layer
    _set_required(
        config,
        ["cyl-top-drawable", "cylinder-top-drawable", "cylinder-top", "cyl-top"],
        top,
        missing,
    )
    _set_required(
        config,
        ["cyl-bottom-drawable", "cylinder-bottom-drawable", "cylinder-bottom", "cyl-bottom"],
        bot,
        missing,
    )
    return config


def _error(procedure, status, message):
    Gimp.message(message)
    return procedure.new_return_values(status, GLib.Error(message))


# --------------------------------------------------------------------------
# Main routine
# --------------------------------------------------------------------------
def spinning_coin(procedure, run_mode, image, drawables, config, run_data):
    if run_mode == Gimp.RunMode.INTERACTIVE:
        GimpUi.init(PROC_NAME)
        dialog = GimpUi.ProcedureDialog.new(
            procedure, config, "Spinning Coin Animation"
        )
        dialog.fill(None)
        if not dialog.run():
            dialog.destroy()
            return procedure.new_return_values(
                Gimp.PDBStatusType.CANCEL, GLib.Error()
            )
        dialog.destroy()

    step_nick = config.get_property("step")
    try:
        step = int(str(step_nick).split("-")[-1])
    except ValueError:
        step = DEFAULT_STEP
    right_to_left = config.get_property("direction") == "right-to-left"
    out_of_phase = config.get_property("out-of-phase")
    flip_back = config.get_property("flip-back")
    coin_size = config.get_property("coin-size")
    delay_ms = int(config.get_property("frame-delay"))

    if len(image.get_layers()) < 3:
        return _error(
            procedure,
            Gimp.PDBStatusType.CALLING_ERROR,
            "The image needs 3 layers: top = coin front, middle = coin back, "
            "bottom = edge pattern.",
        )

    map_proc = Gimp.get_pdb().lookup_procedure(MAP_OBJECT_PROC)
    if map_proc is None:
        return _error(
            procedure,
            Gimp.PDBStatusType.EXECUTION_ERROR,
            "Procedure '%s' was not found." % MAP_OBJECT_PROC,
        )

    # Work on a copy: the user's image is never touched.
    work = image.duplicate()
    work.undo_disable()
    source_layers = list(work.get_layers())  # top-most first
    top, bot, edge = source_layers[0], source_layers[1], source_layers[2]

    angles = frame_angles(step, out_of_phase, right_to_left)
    total = len(angles)

    Gimp.progress_init("Spinning coin")
    try:
        if flip_back:
            # The back of the coin is seen mirrored on the far side of the
            # cylinder, so pre-flip it horizontally and vertically.
            bot.transform_flip_simple(Gimp.OrientationType.HORIZONTAL, True, 0.0)
            bot.transform_flip_simple(Gimp.OrientationType.VERTICAL, True, 0.0)

        for n, angle in enumerate(angles):
            Gimp.progress_set_text(
                "Frame %d of %d (angle %d\u00b0)" % (n + 1, total, angle)
            )

            name = "Frame %02d" % (n + 1)
            if delay_ms > 0:
                name += " (%dms)" % delay_ms
            frame = edge.copy()
            frame.set_name(name)
            work.insert_layer(frame, None, 0)
            work.set_selected_layers([frame])

            missing = []
            cfg = build_config(
                map_proc, work, frame, top, bot, angle, coin_size, missing
            )
            if missing:
                props = ", ".join(sorted(_prop_names(cfg)))
                work.delete()
                return _error(
                    procedure,
                    Gimp.PDBStatusType.EXECUTION_ERROR,
                    "Map Object in this GIMP version has no argument matching: %s.\n"
                    "Available arguments: %s" % (", ".join(missing), props),
                )

            result = map_proc.run(cfg)
            status = result.index(0)
            if status != Gimp.PDBStatusType.SUCCESS:
                detail = ""
                try:
                    err = result.index(1)
                    detail = getattr(err, "message", None) or str(err)
                except Exception:
                    pass
                msg = (
                    "Map Object failed at frame %d of %d (angle %d).\n"
                    "Status: %s\nMessage: %s\nArguments sent:\n%s"
                    % (
                        n + 1,
                        total,
                        angle,
                        status.value_nick,
                        detail or "(none)",
                        describe_config(cfg),
                    )
                )
                work.delete()
                return _error(procedure, Gimp.PDBStatusType.EXECUTION_ERROR, msg)

            Gimp.progress_update((n + 1) / total)

        # Keep only the finished frames in the new image.
        for layer in source_layers:
            work.remove_layer(layer)
    finally:
        Gimp.progress_end()

    work.undo_enable()
    Gimp.Display.new(work)
    Gimp.displays_flush()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


# --------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------
class SpinningCoin(Gimp.PlugIn):
    def do_set_i18n(self, name):
        return False

    def do_query_procedures(self):
        return [PROC_NAME]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(
            self, name, Gimp.PDBProcType.PLUGIN, spinning_coin, None
        )
        procedure.set_image_types("RGB*")
        procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE)
        procedure.set_menu_label("Spinning Coin Animation...")
        procedure.add_menu_path("<Image>/Filters/Animation")
        procedure.set_documentation(
            "Generate the frames of a spinning coin animation in a new image",
            "Layers: top = coin front, middle = coin back, bottom = edge "
            "pattern. Your image is not modified; the frames open in a new "
            "image.",
            name,
        )
        procedure.set_attribution("Brian Andersen", "Brian Andersen", "July 2017")

        # Degrees per step (with the resulting frame count in the label).
        step_choice = Gimp.Choice.new()
        for i, s in enumerate(STEPS):
            step_choice.add(
                "step-%d" % s, i, "%d\u00b0 per frame (%d frames)" % (s, 360 // s), ""
            )
        procedure.add_choice_argument(
            "step",
            "Smoothness",
            "Smaller steps give a smoother animation but more frames and a "
            "much longer render",
            step_choice,
            "step-%d" % DEFAULT_STEP,
            GObject.ParamFlags.READWRITE,
        )

        direction = Gimp.Choice.new()
        direction.add("left-to-right", 0, "Left to right", "")
        direction.add("right-to-left", 1, "Right to left", "")
        procedure.add_choice_argument(
            "direction",
            "Spin direction",
            "Visual direction in which the coin turns",
            direction,
            "left-to-right",
            GObject.ParamFlags.READWRITE,
        )

        procedure.add_double_argument(
            "coin-size",
            "Coin size",
            "Coin radius relative to the image. The default is the original "
            "safe margin; larger values may clip at the image border.",
            0.10,
            MAX_COIN_SIZE,
            DEFAULT_COIN_SIZE,
            GObject.ParamFlags.READWRITE,
        )

        procedure.add_boolean_argument(
            "flip-back",
            "Flip back layer (horizontal + vertical)",
            "Flip the middle layer both ways first so the back of the coin "
            "does not look inverted",
            True,
            GObject.ParamFlags.READWRITE,
        )

        procedure.add_boolean_argument(
            "out-of-phase",
            "Start 90\u00b0 out of phase",
            "Start the turn 90 degrees further on (for a second, offset coin)",
            False,
            GObject.ParamFlags.READWRITE,
        )

        procedure.add_int_argument(
            "frame-delay",
            "Frame delay in layer names (ms, 0 = off)",
            "Writes e.g. (100ms) into each frame's name; GIF/WebP export reads "
            "it and it overrides the export dialog's delay. 0 leaves the "
            "names plain so the export dialog decides.",
            0,
            1000,
            0,
            GObject.ParamFlags.READWRITE,
        )
        return procedure


Gimp.main(SpinningCoin.__gtype__, sys.argv)
