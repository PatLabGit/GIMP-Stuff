"""The Word Fill window. It does not import GIMP, so it can be tested alone."""
import json
import locale
import math
import os
import random

import cairo
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from wf_render import Renderer
from wf_words import parse_favourites, parse_words

HERE = os.path.dirname(os.path.abspath(__file__))

PALETTES = {
    "Black": "#080808",
    "Ocean": "#0b3954 #087e8b #1d6fa5 #5aa9c9",
    "Sunset": "#6a0d4f #c0392b #e67e22 #d4a017",
    "Forest": "#1e3d14 #3f7d20 #8a6d1d #5c3b1e",
    "Bright": "#d7263d #1b998b #2e294e #f46036 #7b2cbf",
    "Autumn": "#7f1d1d #b45309 #d97706 #854d0e #4d5d23",
    "Spring": "#3a9d5d #8cb82b #e86a92 #f2a65a #4ba3c3",
    "Winter": "#1b2a41 #324a5f #4f7cac #7d9bb5 #8d86c9",
    "Berry": "#4a0e4e #810b50 #b8255f #d9577e #5b2a86",
    "Jewel": "#0f4c81 #006d5b #7b1e57 #9b111e #4b0082",
    "Earth": "#3e2723 #6d4c41 #a1887f #8d6e3f #556b2f",
    "Fire": "#4a0404 #9d0208 #dc2f02 #f48c06 #faa307",
    "Lavender": "#3c2a63 #5e4b8b #8367c7 #a78bda #c77dba",
    "Tropical": "#007f5f #00a6a6 #f4a300 #ef476f #118ab2",
    "Vintage": "#264653 #2a9d8f #b08d57 #c8553d #6b4e31",
    "Slate": "#111827 #374151 #4b5563 #6b7280 #9ca3af",
    "Rainbow": "#d62828 #f77f00 #e0a800 #2b9348 #1d4ed8 #6a2c91",
    "Candy": "#ff4d8d #ff8fab #7bdff2 #b388eb #ffc43d",
    "Pastel": "#ffadad #ffd6a5 #fdffb6 #caffbf #a0c4ff #bdb2ff",
    "Neon": "#39ff14 #ff10f0 #00f5ff #fff01f #ff5e00",
    "Gold": "#8c6a1c #b8922e #d4af37 #e9cf72 #f7e7a9",
}

FILLS = {
    "builtin": "Word Fill palette",
    "one": "One color",
    "palette": "GIMP palette",
    "gradient": "GIMP gradient",
    "pattern": "GIMP pattern",
}

DIRECTIONS = {
    "both": "Both",
    "down": "Top to bottom",
    "up": "Bottom to top",
}

BACKGROUNDS = {
    "Transparent": "",
    "White": "#ffffff",
    "Cream": "#f7f1e3",
    "Navy": "#0d1b2a",
    "Black": "#000000",
    "Custom": "",
}


def _translations():
    names = []
    for variable in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        names += os.environ.get(variable, "").split(":")
    try:
        names.append(locale.getlocale()[0] or "")
    except ValueError:
        pass
    for name in names:
        name = name.split(".")[0]
        if name.startswith("French"):
            name = "fr"
        for code in (name, name.split("_")[0]):
            if code.startswith("en"):
                return {}
            path = os.path.join(HERE, "locales", code + ".json")
            if code.isalpha() or "_" in code:
                if os.path.isfile(path):
                    with open(path, encoding="utf-8") as handle:
                        return json.load(handle)
    return {}


STRINGS = _translations()


def t(text):
    return STRINGS.get(text, text)


class Cancelled(Exception):
    pass


def rgb(spec):
    color = Gdk.RGBA()
    color.parse(spec)
    return (color.red, color.green, color.blue)


class WordFillWindow:
    """run() returns True when the user presses Create."""

    def __init__(self, width, height, settings_path, selection=None, resources=None):
        # selection: (x, y, width, height, function(cell) -> blocked bit rows) or None
        self.image_size = (width, height)
        self.selection = selection
        self.settings_path = settings_path
        # resources: names(kind) and load(kind, name) for GIMP palettes and co.
        self.resources = resources
        self.cache = {}
        self.errors = {}
        self.result = None
        self.result_key = None
        self.busy = False
        self.cancel_requested = False
        self.closed = False
        self._build()
        self._restore()

    # ---------------------------------------------------------------- layout
    def _slider(self, grid, row, label, key, value, low, high):
        adjustment = Gtk.Adjustment(value=value, lower=low, upper=high,
                                    step_increment=1, page_increment=10)
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adjustment)
        scale.set_draw_value(False)
        scale.set_digits(0)
        scale.set_round_digits(0)
        scale.set_hexpand(True)
        scale.set_size_request(170, -1)
        spin = Gtk.SpinButton(adjustment=adjustment, digits=0)
        spin.set_width_chars(5)
        grid.attach(Gtk.Label(label=t(label), xalign=0), 0, row, 1, 1)
        grid.attach(scale, 1, row, 1, 1)
        grid.attach(spin, 2, row, 1, 1)
        self.numbers[key] = adjustment

    def _build(self):
        width, height = self.image_size
        self.dialog = Gtk.Dialog(title="Word Fill")
        self.dialog.set_default_size(1100, 700)
        self.cancel_button = self.dialog.add_button(t("Close"), Gtk.ResponseType.CANCEL)
        self.preview_button = self.dialog.add_button(t("Preview"), Gtk.ResponseType.APPLY)
        self.shuffle_button = self.dialog.add_button(t("Reshuffle"), Gtk.ResponseType.YES)
        self.create_button = self.dialog.add_button(t("Create layer"), Gtk.ResponseType.OK)
        self.dialog.set_default_response(Gtk.ResponseType.APPLY)

        outer = Gtk.Box(spacing=12, border_width=10)
        self.dialog.get_content_area().pack_start(outer, True, True, 0)
        self.controls = Gtk.Notebook()
        outer.pack_start(self.controls, False, False, 0)

        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=8)
        self.controls.append_page(words, Gtk.Label(label=t("Words")))
        words.pack_start(Gtk.Label(label=t("Favourites (big words), separated by commas"), xalign=0), False, False, 0)
        self.favourites = Gtk.Entry()
        words.pack_start(self.favourites, False, False, 0)
        words.pack_start(Gtk.Label(label=t("Words or phrases, one per line"), xalign=0), False, False, 0)
        self.view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroll = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        scroll.set_min_content_height(220)
        scroll.set_min_content_width(330)
        scroll.add(self.view)
        words.pack_start(scroll, True, True, 0)
        buttons = Gtk.Box(spacing=6, homogeneous=True)
        for label, handler in (("Import TXT…", self._import), ("Clear", self._clear)):
            button = Gtk.Button(label=t(label))
            button.connect("clicked", handler)
            buttons.pack_start(button, True, True, 0)
        words.pack_start(buttons, False, False, 0)
        self.toggles = {}
        for key, label, active in (("split", "Split lines on spaces", False),
                                   ("repeat", "Repeat words to fill", True)):
            self.toggles[key] = Gtk.CheckButton(label=t(label), active=active)
            words.pack_start(self.toggles[key], False, False, 0)

        self.numbers = {}
        layout = Gtk.Grid(row_spacing=8, column_spacing=8, border_width=8)
        self.controls.append_page(layout, Gtk.Label(label=t("Layout")))
        self._slider(layout, 0, "Density", "density", 85, 0, 100)
        self._slider(layout, 1, "Largest size (px)", "biggest", max(20, int(height * 0.18)), 8, max(100, height // 2))
        self._slider(layout, 2, "Smallest size (px)", "smallest", max(10, int(height * 0.018)), 6, 200)
        self._slider(layout, 3, "Big words", "big", 5, 0, 20)
        self._slider(layout, 4, "Minimum gap (px)", "gap", 2, 0, 50)
        self._slider(layout, 5, "Vertical words (%)", "vertical", 50, 0, 100)
        self._slider(layout, 6, "Small favourites (%)", "share", 5, 0, 100)
        self._slider(layout, 7, "Seed", "seed", random.randrange(1, 100000), 1, 99999)
        self._slider(layout, 9, "Angle (°)", "tilt", 0, -90, 90)
        self.direction = Gtk.ComboBoxText()
        for key, label in DIRECTIONS.items():
            self.direction.append(key, t(label))
        self.direction.set_active_id("both")
        layout.attach(Gtk.Label(label=t("Vertical reading"), xalign=0), 0, 8, 1, 1)
        layout.attach(self.direction, 1, 8, 2, 1)
        self.dial = Gtk.DrawingArea(halign=Gtk.Align.CENTER)
        self.dial.set_size_request(90, 90)
        self.dial.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK
                             | Gdk.EventMask.SCROLL_MASK)
        self.dial.connect("draw", self._draw_dial)
        self.dial.connect("button-press-event", self._turn_dial)
        self.dial.connect("motion-notify-event", self._turn_dial)
        self.dial.connect("scroll-event", self._scroll_dial)
        self.numbers["tilt"].connect("value-changed", lambda *_: self.dial.queue_draw())
        layout.attach(self.dial, 1, 10, 1, 1)
        self.toggles["selection"] = Gtk.CheckButton(label=t("Fill the current selection"),
                                                    active=self.selection is not None)
        self.toggles["selection"].set_sensitive(self.selection is not None)
        layout.attach(self.toggles["selection"], 0, 11, 3, 1)

        style = Gtk.Grid(row_spacing=8, column_spacing=8, border_width=8)
        self.controls.append_page(style, Gtk.Label(label=t("Style")))
        fonts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=8)
        self.controls.insert_page(fonts, Gtk.Label(label=t("Fonts")), 2)
        fonts.pack_start(Gtk.Label(label=t("Main font"), xalign=0), False, False, 0)
        self.font = self._font_button("Sans Bold 14")
        fonts.pack_start(self.font, False, False, 0)
        fonts.pack_start(Gtk.Label(label=t("More fonts"), xalign=0), False, False, 0)
        self.extra_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        fonts.pack_start(self.extra_box, False, False, 0)
        self.extra_fonts = []
        self.add_font_button = Gtk.Button(label=t("Add font"))
        self.add_font_button.connect("clicked", lambda *_: self._add_font("Serif Bold 14"))
        fonts.pack_start(self.add_font_button, False, False, 0)
        self.font_mix = Gtk.ComboBoxText()
        self.font_mix.append("word", t("Same font for each word"))
        self.font_mix.append("random", t("Random font for every copy"))
        self.font_mix.set_active_id("word")
        fonts.pack_start(self.font_mix, False, False, 0)
        self.toggles_fav = Gtk.CheckButton(label=t("Own font for favourites"))
        fonts.pack_start(self.toggles_fav, False, False, 0)
        self.fav_font = self._font_button("Serif Bold 14")
        self.fav_font.set_sensitive(False)
        self.toggles_fav.connect("toggled", lambda w: self.fav_font.set_sensitive(w.get_active()))
        fonts.pack_start(self.fav_font, False, False, 0)
        self.fill = Gtk.ComboBoxText()
        for key, label in FILLS.items():
            if self.resources or key in ("builtin", "one"):
                self.fill.append(key, t(label))
        self.fill.set_active_id("builtin")
        self.palette = self._swatch_list(PALETTES, "Black")
        self.color = Gtk.ColorButton()
        self.color.set_rgba(Gdk.RGBA(0.1, 0.2, 0.5, 1))
        rows = [("Fill words with", self.fill),
                ("Word Fill palette", self.palette), ("One color", self.color)]
        self.fill_widgets = {"builtin": self.palette, "one": self.color}
        if self.resources:
            for kind in ("palette", "gradient", "pattern"):
                self.fill_widgets[kind] = self._resource_list(kind)
                rows.append((FILLS[kind], self.fill_widgets[kind]))
        if self.resources:
            self.toggles["turn"] = Gtk.CheckButton(label=t("Turn the pattern with each word"),
                                                   active=True)
            self.toggles["turn"].connect("toggled", lambda *_: self.area.queue_draw())
            rows.append(("", self.toggles["turn"]))
        rows += [("Background", None), ("Custom", None)]
        for row, (label, widget) in enumerate(rows):
            style.attach(Gtk.Label(label=t(label) if label else "", xalign=0), 0, row, 1, 1)
            if widget:
                style.attach(widget, 1, row, 1, 1)
        back = len(rows) - 2
        self.background = self._swatch_list(BACKGROUNDS, "Transparent")
        self.background_custom = Gtk.ColorButton()
        self.background_custom.set_rgba(Gdk.RGBA(0.9, 0.93, 0.98, 1))
        style.attach(self.background, 1, back, 1, 1)
        style.attach(self.background_custom, 1, back + 1, 1, 1)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.pack_start(right, True, True, 0)
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(520, 420)
        self.area.connect("draw", self._draw_preview)
        right.pack_start(self.area, True, True, 0)
        self.status = Gtk.Label(label=t("Press Preview."), xalign=0, wrap=True)
        right.pack_start(self.status, False, False, 0)
        row = Gtk.Box(spacing=6)
        self.progress = Gtk.ProgressBar(valign=Gtk.Align.CENTER)
        self.stop_button = Gtk.Button(label=t("Stop"), sensitive=False)
        self.stop_button.connect("clicked", self._stop)
        row.pack_start(self.progress, True, True, 0)
        row.pack_start(self.stop_button, False, False, 0)
        right.pack_start(row, False, False, 0)
        self.fill.connect("changed", self._fill_changed)
        self._fill_changed()
        for widget in [self.background, self.palette]:
            widget.connect("changed", lambda *_: self.area.queue_draw())
        for kind, widget in self.fill_widgets.items():
            if kind not in ("builtin", "one"):
                widget.connect("changed", self._fill_changed)
        for widget in (self.color, self.background_custom):
            widget.connect("color-set", lambda *_: self.area.queue_draw())
        self.dialog.connect("delete-event", self._on_close)

    def _swatch_list(self, entries, active):
        """A drop-down that shows each name next to its colours."""
        store = Gtk.ListStore(str, str, GdkPixbuf.Pixbuf)
        for name, specs in entries.items():
            strip = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 96, 14)
            strip.fill(0)
            colors = specs.split()
            for index, spec in enumerate(colors):
                part = 96 // len(colors)
                strip.new_subpixbuf(index * part, 0, part, 14).fill(int(spec[1:] + "ff", 16))
            store.append([name, t(name), strip])
        combo = Gtk.ComboBox(model=store, id_column=0)
        picture, text = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        combo.pack_start(picture, False)
        combo.add_attribute(picture, "pixbuf", 2)
        combo.pack_start(text, True)
        combo.add_attribute(text, "text", 1)
        combo.set_active_id(active)
        return combo

    # ----------------------------------------------------------------- fonts
    MAX_EXTRA_FONTS = 4

    def _font_button(self, font):
        button = Gtk.FontButton(show_size=False, use_font=True)
        button.set_font(font)
        return button

    def _add_font(self, font):
        if len(self.extra_fonts) >= self.MAX_EXTRA_FONTS:
            return
        row = Gtk.Box(spacing=4)
        button = self._font_button(font)
        row.pack_start(button, True, True, 0)
        remove = Gtk.Button(label="−")
        remove.set_tooltip_text(t("Remove this font"))
        remove.connect("clicked", self._remove_font, row, button)
        row.pack_start(remove, False, False, 0)
        self.extra_box.pack_start(row, False, False, 0)
        self.extra_fonts.append(button)
        self.add_font_button.set_sensitive(len(self.extra_fonts) < self.MAX_EXTRA_FONTS)
        row.show_all()

    def _remove_font(self, _button, row, font_button):
        self.extra_fonts.remove(font_button)
        row.destroy()
        self.add_font_button.set_sensitive(True)

    def _font_settings(self):
        return {"extra_fonts": [b.get_font() for b in self.extra_fonts],
                "font_mix": self.font_mix.get_active_id(),
                "fav_font_on": self.toggles_fav.get_active(),
                "fav_font": self.fav_font.get_font()}

    # -------------------------------------------------- GIMP resources, dial
    def _fill_changed(self, *_args):
        for kind, widget in self.fill_widgets.items():
            widget.set_sensitive(kind == self.fill.get_active_id())
        if "turn" in self.toggles:
            self.toggles["turn"].set_sensitive(self.fill.get_active_id() == "pattern")
        if hasattr(self, "area"):
            problem = self.fill_problem()
            if problem:
                self.status.set_text(problem)
            self.area.queue_draw()

    def _resource(self, kind, name):
        key = (kind, name)
        if key not in self.cache:
            try:
                self.cache[key] = self.resources.load(kind, name)
            except Exception as error:  # one bad resource must not close the window
                print("Word Fill: %s %r: %s" % (kind, name, error))
                self.cache[key] = None
                self.errors[key] = str(error)
        return self.cache[key]

    def _thumbnail(self, kind, data):
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 96, 16)
        context = cairo.Context(surface)
        if kind == "pattern":
            source = cairo.SurfacePattern(data)
            source.set_extend(cairo.EXTEND_REPEAT)
            context.set_source(source)
            context.paint()
        elif kind == "gradient":
            gradient = cairo.LinearGradient(0, 0, 96, 0)
            for index, color in enumerate(data):
                gradient.add_color_stop_rgba(index / (len(data) - 1), *color)
            context.set_source(gradient)
            context.paint()
        else:
            colors = data[:24]
            for index, color in enumerate(colors):
                context.set_source_rgb(*color)
                context.rectangle(index * 96 / len(colors), 0, 96 / len(colors) + 1, 16)
                context.fill()
        return Gdk.pixbuf_get_from_surface(surface, 0, 0, 96, 16)

    def _resource_list(self, kind):
        """A drop-down of GIMP resources; the thumbnails load while the window is idle."""
        store = Gtk.ListStore(str, str, GdkPixbuf.Pixbuf)
        for name in self.resources.names(kind):
            store.append([name, name, None])
        combo = Gtk.ComboBox(model=store, id_column=0)
        picture, text = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        picture.set_fixed_size(100, 18)
        combo.pack_start(picture, False)
        combo.add_attribute(picture, "pixbuf", 2)
        combo.pack_start(text, True)
        combo.add_attribute(text, "text", 1)
        combo.set_active(0)
        waiting = list(range(len(store)))

        def load_next():
            if not waiting or self.closed:
                return False
            row = store[waiting.pop(0)]
            data = self._resource(kind, row[0])
            if data:
                row[2] = self._thumbnail(kind, data)
            return True

        GLib.idle_add(load_next, priority=GLib.PRIORITY_LOW)
        return combo

    def fill_problem(self):
        """A sentence for the status line if the chosen GIMP fill failed, else ""."""
        mode = self.fill.get_active_id()
        if mode not in ("palette", "gradient", "pattern"):
            return ""
        name = self.fill_widgets[mode].get_active_id()
        if self._resource(mode, name):
            return ""
        return t("This fill could not be loaded.") + " " + self.errors.get((mode, name), "")

    def style(self):
        """What Renderer.paint needs to colour the words."""
        mode = self.fill.get_active_id() or "builtin"
        if mode == "one":
            c = self.color.get_rgba()
            return ("colors", [(c.red, c.green, c.blue)])
        if mode in ("palette", "gradient", "pattern"):
            data = self._resource(mode, self.fill_widgets[mode].get_active_id())
            if data:
                if mode == "pattern":
                    return (mode, data, self.toggles["turn"].get_active())
                return ("colors" if mode == "palette" else mode, data)
        name = self.palette.get_active_id() or "Black"
        return ("colors", [rgb(spec) for spec in PALETTES[name].split()])

    def _draw_dial(self, widget, context):
        a = widget.get_allocation()
        cx, cy = a.width / 2, a.height / 2
        radius = min(cx, cy) - 3
        ink = widget.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        context.set_source_rgba(ink.red, ink.green, ink.blue, 0.4)
        context.set_line_width(2)
        context.arc(cx, cy, radius, 0, 2 * math.pi)
        context.stroke()
        angle = math.radians(self.numbers["tilt"].get_value())
        context.set_source_rgb(ink.red, ink.green, ink.blue)
        context.move_to(cx, cy)
        context.line_to(cx + radius * math.cos(angle), cy + radius * math.sin(angle))
        context.stroke()
        context.arc(cx + radius * math.cos(angle), cy + radius * math.sin(angle), 5, 0, 2 * math.pi)
        context.fill()
        return False

    def _turn_dial(self, widget, event):
        a = widget.get_allocation()
        angle = math.degrees(math.atan2(event.y - a.height / 2, event.x - a.width / 2))
        if abs(angle) > 90:  # the left half mirrors onto the right
            angle = angle - 180 if angle > 0 else angle + 180
        self.numbers["tilt"].set_value(round(angle))
        return True

    def _scroll_dial(self, _widget, event):
        up = event.direction == Gdk.ScrollDirection.UP
        if up or event.direction == Gdk.ScrollDirection.DOWN:
            adjustment = self.numbers["tilt"]
            adjustment.set_value(adjustment.get_value() + (-5 if up else 5))
        return True

    # -------------------------------------------------------------- settings
    def _text(self):
        buffer = self.view.get_buffer()
        return buffer.get_text(*buffer.get_bounds(), False)

    def _restore(self):
        try:
            with open(self.settings_path, encoding="utf-8") as handle:
                saved = json.load(handle)
            assert isinstance(saved, dict)
        except (OSError, ValueError, AssertionError):
            return
        self.view.get_buffer().set_text(str(saved.get("text", "")))
        self.favourites.set_text(str(saved.get("favourites", "")))
        extra = saved.get("extra_fonts")
        for font in extra if isinstance(extra, list) else []:
            self._add_font(str(font))
        self.font_mix.set_active_id(saved.get("font_mix", "word"))
        self.toggles_fav.set_active(saved.get("fav_font_on") is True)
        self.fav_font.set_font(str(saved.get("fav_font", "Serif Bold 14")))
        self.font.set_font(str(saved.get("font", "Sans Bold 14")))
        if saved.get("palette") in PALETTES:
            self.palette.set_active_id(saved["palette"])
        # Older settings listed "One color" among the palettes.
        self.fill.set_active_id(
            saved.get("fill", "one" if saved.get("palette") == "One color" else "builtin"))
        self.direction.set_active_id(saved.get("direction", "both"))
        for kind, combo in self.fill_widgets.items():
            if kind not in ("builtin", "one") and saved.get("gimp_" + kind):
                combo.set_active_id(saved["gimp_" + kind])
        color = Gdk.RGBA()
        if color.parse(str(saved.get("color", ""))):
            self.color.set_rgba(color)
        # Older settings only had a "white background" switch.
        self.background.set_active_id(
            saved.get("background", "White" if saved.get("white") else "Transparent"))
        if color.parse(str(saved.get("background_color", ""))):
            self.background_custom.set_rgba(color)
        for key, widget in self.toggles.items():
            if key != "selection" and isinstance(saved.get(key), bool):
                widget.set_active(saved[key])
        for key, adjustment in self.numbers.items():
            if key != "seed" and isinstance(saved.get(key), int):
                adjustment.set_value(saved[key])

    def remember(self):
        data = {"text": self._text(), "favourites": self.favourites.get_text(),
                "font": self.font.get_font(), "palette": self.palette.get_active_id(),
                "color": self.color.get_rgba().to_string(),
                "background": self.background.get_active_id(),
                "background_color": self.background_custom.get_rgba().to_string(),
                "fill": self.fill.get_active_id(), "direction": self.direction.get_active_id()}
        data.update(self._font_settings())
        data.update({"gimp_" + k: w.get_active_id() for k, w in self.fill_widgets.items()
                     if k not in ("builtin", "one")})
        data.update({k: w.get_active() for k, w in self.toggles.items() if k != "selection"})
        data.update({k: int(a.get_value()) for k, a in self.numbers.items() if k != "seed"})
        try:
            with open(self.settings_path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
        except OSError:
            pass  # not being able to remember is no reason to fail

    # --------------------------------------------------------------- actions
    def _clear(self, _button):
        self.view.get_buffer().set_text("")

    def _import(self, _button):
        chooser = Gtk.FileChooserDialog(title=t("Import TXT…"), transient_for=self.dialog,
                                        action=Gtk.FileChooserAction.OPEN)
        chooser.add_buttons(t("Close"), Gtk.ResponseType.CANCEL, t("Open"), Gtk.ResponseType.ACCEPT)
        if chooser.run() == Gtk.ResponseType.ACCEPT:
            try:
                with open(chooser.get_filename(), encoding="utf-8-sig") as handle:
                    self.view.get_buffer().set_text(handle.read())
            except (OSError, UnicodeError):
                self.status.set_text(t("This file could not be read as UTF-8 text."))
        chooser.destroy()

    def _stop(self, _button):
        self.cancel_requested = True

    def _on_close(self, *_args):
        self.cancel_requested = self.closed = True
        return self.busy  # while packing, close once the loop has stopped

    def background_color(self):
        """(r, g, b), or None for a transparent layer."""
        name = self.background.get_active_id() or "Transparent"
        if name == "Custom":
            c = self.background_custom.get_rgba()
            return (c.red, c.green, c.blue)
        return rgb(BACKGROUNDS[name]) if BACKGROUNDS[name] else None

    def _layout_key(self):
        """Everything that changes where words go."""
        return (self._text(), self.favourites.get_text(), self.font.get_font(),
                self.direction.get_active_id(), str(self._font_settings()),
                tuple(int(a.get_value()) for a in self.numbers.values()),
                tuple(self.toggles[k].get_active() for k in ("split", "repeat", "selection")))

    def _progress(self, fraction):
        self.progress.set_fraction(fraction)
        while Gtk.events_pending():
            Gtk.main_iteration()
        if self.cancel_requested:
            raise Cancelled()

    def _busy(self, busy):
        self.busy = busy
        for widget in (self.controls, self.preview_button, self.shuffle_button,
                       self.create_button, self.cancel_button):
            widget.set_sensitive(not busy)
        self.stop_button.set_sensitive(busy)

    def generate(self):
        """Pack the words. Returns True on success."""
        key = self._layout_key()
        split = self.toggles["split"].get_active()
        words = parse_words(self._text(), split)
        favourites = parse_favourites(self.favourites.get_text())
        if not words and not favourites:
            self.status.set_text(t("Type some words first."))
            return False
        x, y, (width, height), mask = 0, 0, self.image_size, None
        if self.toggles["selection"].get_active():
            x, y, width, height, mask = self.selection
        area = width * height
        cell = 1 if area < 500000 else 2 if area < 4000000 else 4 if area < 16000000 else 8
        fonts = self._font_settings()
        renderer = Renderer(self.font.get_font(), cell, fonts["extra_fonts"],
                            fonts["fav_font"] if fonts["fav_font_on"] else None)
        number = {k: int(a.get_value()) for k, a in self.numbers.items()}
        self.cancel_requested = False
        self._busy(True)
        self.status.set_text(t("Placing words…"))
        try:
            self._progress(0)
            placements, unplaced = renderer.build(
                words, width, height, favourites=favourites,
                blocked=mask(cell) if mask else None, progress=self._progress,
                density=number["density"], max_size=number["biggest"],
                min_size=number["smallest"], big_count=number["big"], gap=number["gap"],
                vertical=number["vertical"] / 100, seed=number["seed"],
                fav_share=number["share"] / 100, tilt=number["tilt"],
                direction=self.direction.get_active_id() or "both",
                repeat=self.toggles["repeat"].get_active(),
                random_fonts=fonts["font_mix"] == "random")
        except Cancelled:
            self.status.set_text(t("Stopped."))
            return False
        finally:
            self._busy(False)
            self.progress.set_fraction(0)
        self.result = dict(renderer=renderer, placements=placements, offset=(x, y),
                           size=(width, height), seed=number["seed"])
        self.result_key = key
        notes = [t("{count} words placed.").format(count=len(placements))]
        if unplaced:
            notes.append(t("{count} entries didn't fit.").format(count=len(unplaced)))
        if renderer.missing:
            notes.append(t("Some characters can't be displayed."))
        if self.fill_problem():
            notes.append(self.fill_problem())
        self.status.set_text(" ".join(notes))
        self.area.queue_draw()
        return True

    def _draw_preview(self, widget, context):
        allocation = widget.get_allocation()
        width, height = self.image_size
        scale = min(allocation.width / width, allocation.height / height)
        context.translate((allocation.width - width * scale) / 2,
                          (allocation.height - height * scale) / 2)
        context.scale(scale, scale)
        context.rectangle(0, 0, width, height)
        context.clip()
        context.set_source_rgb(*(self.background_color() or (0.86, 0.86, 0.86)))
        context.paint()
        if self.result:
            context.translate(*self.result["offset"])
            self.result["renderer"].paint(context, self.result["placements"],
                                          self.style(), self.result["seed"])
        return False

    def run(self):
        self.dialog.show_all()
        while not self.closed:
            response = self.dialog.run()
            if response == Gtk.ResponseType.APPLY:
                self.generate()
            elif response == Gtk.ResponseType.YES:
                self.numbers["seed"].set_value(random.randrange(1, 100000))
                self.generate()
            elif response == Gtk.ResponseType.OK:
                # Create exactly what the preview shows, unless settings changed since.
                if self.result_key == self._layout_key() or self.generate():
                    self.remember()
                    return True
            else:
                break
        self.remember()
        return False

    def destroy(self):
        self.dialog.destroy()
