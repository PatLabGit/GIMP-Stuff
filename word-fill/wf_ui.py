"""The Word Fill window. It does not import GIMP, so it can be tested alone."""
import json
import locale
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
    "One color": "",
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

    def __init__(self, width, height, settings_path, selection=None):
        # selection: (x, y, width, height, function(cell) -> blocked bit rows) or None
        self.image_size = (width, height)
        self.selection = selection
        self.settings_path = settings_path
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
        self._slider(layout, 6, "Seed", "seed", random.randrange(1, 100000), 1, 99999)
        self.toggles["selection"] = Gtk.CheckButton(label=t("Fill the current selection"),
                                                    active=self.selection is not None)
        self.toggles["selection"].set_sensitive(self.selection is not None)
        layout.attach(self.toggles["selection"], 0, 7, 3, 1)

        style = Gtk.Grid(row_spacing=8, column_spacing=8, border_width=8)
        self.controls.append_page(style, Gtk.Label(label=t("Style")))
        self.font = Gtk.FontButton(show_size=False, use_font=True)
        self.font.set_font("Sans Bold 14")
        self.palette = self._swatch_list(PALETTES, "Black")
        self.color = Gtk.ColorButton()
        self.color.set_rgba(Gdk.RGBA(0.1, 0.2, 0.5, 1))
        for row, (label, widget) in enumerate((("Font", self.font), ("Colors", self.palette),
                                               ("One color", self.color),
                                               ("Background", None),
                                               ("Custom", None))):
            style.attach(Gtk.Label(label=t(label), xalign=0), 0, row, 1, 1)
            if widget:
                style.attach(widget, 1, row, 1, 1)
        self.background = self._swatch_list(BACKGROUNDS, "Transparent")
        self.background_custom = Gtk.ColorButton()
        self.background_custom.set_rgba(Gdk.RGBA(0.9, 0.93, 0.98, 1))
        style.attach(self.background, 1, 3, 1, 1)
        style.attach(self.background_custom, 1, 4, 1, 1)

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
        for widget in (self.palette, self.background):
            widget.connect("changed", lambda *_: self.area.queue_draw())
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
        self.font.set_font(str(saved.get("font", "Sans Bold 14")))
        self.palette.set_active_id(saved.get("palette", "Black"))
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
                "background_color": self.background_custom.get_rgba().to_string()}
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

    def colors(self):
        name = self.palette.get_active_id() or "Black"
        if name == "One color":
            c = self.color.get_rgba()
            return [(c.red, c.green, c.blue)]
        return [rgb(spec) for spec in PALETTES[name].split()]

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
        renderer = Renderer(self.font.get_font(), cell)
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
                repeat=self.toggles["repeat"].get_active())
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
                                          self.colors(), self.result["seed"])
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
