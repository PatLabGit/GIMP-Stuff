#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# move-path-nodes/move-path-nodes.py - GIMP 3.2 Plug-in
# Download: https://github.com/PatLabGit/GIMP-Stuff
#
# Created by: Patrice Laborda (PixLab)
# Creation date: 27/12/2026
# Copyright (C) 2026-2027 Patrice Laborda (PixLab)
# Updated: 02/01/2027 - denzjos: preview with mouse control and new options
# Preview mouse control and version 3 options: denzjos
# https://www.gimp-forum.net/Thread-Select-many-path-nodes-at-once-and-move-them?pid=48422#pid48422
#
# License: GNU General Public License v3.0 (GPL-3.0)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License
# as published by the Free Software Foundation, either
# version 3 of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
# Free Software Notice:
# This software is provided freely for personal and professional use.
# You are free to study, modify, share, and redistribute it under
# the terms of the GPL v3.
#
# Disclaimer:
# The author provides this software "as is" and accepts no liability
# for any damage, data loss, unexpected behaviour, or other consequences
# resulting from its use. Use it entirely at your own risk.
#
"""Move Path Nodes: move or delete selected path nodes (GIMP 3.2).

Two workflows, chosen when the plug-in starts:
  1. Select Area: the nodes inside the selection you made beforehand.
  2. Select Path Intersection: make one or more selections (any selection
     tool) while the plug-in runs, press a key in its window, then move the
     picked nodes.
"""
import json
import math
import os
import sys

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, Gimp, GimpUi, GLib, GObject, Gtk

PROC = 'plug-in-move-path-nodes'


def read_paths(image):
    """Remember the original strokes of every selected path."""
    saved = []
    for path in image.get_selected_paths():
        strokes = []
        for stroke_id in path.get_strokes():
            kind, points, closed = path.stroke_get_points(stroke_id)
            strokes.append((kind, list(points), closed))
        saved.append((path, strokes))
    return saved


def find_nodes(image, saved):
    """List the nodes inside the selection as (path, stroke, offset)."""
    width, height = image.get_width(), image.get_height()
    found = set()
    for p, (_path, strokes) in enumerate(saved):
        for s, (_kind, points, _closed) in enumerate(strokes):
            # 6 numbers per node: handle x,y / node x,y / handle x,y
            for i in range(0, len(points), 6):
                x, y = math.floor(points[i + 2]), math.floor(points[i + 3])
                if 0 <= x < width and 0 <= y < height:
                    if Gimp.Selection.value(image, x, y) >= 128:
                        found.add((p, s, i))
    return found


def whole_number(value):
    return math.floor(value + 0.5)


def moved_points(points, p, s, nodes, dx, dy, delete, whole=False):
    """One stroke's points with the chosen nodes moved or deleted."""
    new = []
    for i in range(0, len(points), 6):
        node = points[i:i + 6]
        if (p, s, i) in nodes:
            if delete:
                continue
            mx, my = dx, dy
            if whole:  # the node lands on a whole pixel, handles follow
                mx = whole_number(node[2] + whole_number(dx)) - node[2]
                my = whole_number(node[3] + whole_number(dy)) - node[3]
            node = [v + (my if j % 2 else mx) for j, v in enumerate(node)]
        new += node
    return new


def write_paths(saved, nodes, dx=0, dy=0, delete=False, whole=False):
    """Rebuild the paths from the originals, moving or deleting the chosen nodes."""
    for p, (path, strokes) in enumerate(saved):
        if not any(n[0] == p for n in nodes):
            continue
        for stroke_id in path.get_strokes():
            path.remove_stroke(stroke_id)
        for s, (kind, points, closed) in enumerate(strokes):
            new = moved_points(points, p, s, nodes, dx, dy, delete, whole)
            if new:  # a stroke with no nodes left disappears
                path.stroke_new_from_points(kind, new, closed)
    Gimp.displays_flush()


def show_paths(image, saved, visible=None):
    """Show all paths (or restore `visible`) without adding undo steps."""
    image.undo_freeze()
    before = [path.get_visible() for path, _ in saved]
    for n, (path, _) in enumerate(saved):
        path.set_visible(True if visible is None else visible[n])
    image.undo_thaw()
    Gimp.displays_flush()
    return before


def offset(angle, distance):
    # Same direction as GIMP's Linear Motion Blur wheel:
    # 0 = right, 90 = down, 180 = left, 270 = up
    rad = math.radians(angle)
    return distance * math.cos(rad), distance * math.sin(rad)


class Wheel(Gtk.DrawingArea):
    """Round angle control tied to the angle slider."""

    def __init__(self, adjustment):
        super().__init__()
        self.adj = adjustment
        self.set_size_request(72, 72)
        self.set_valign(Gtk.Align.CENTER)
        self.add_events(1 << 2 | 1 << 8 | 1 << 9)  # motion, press, release
        self.connect('draw', self.draw_wheel)
        self.connect('button-press-event', self.drag)
        self.connect('motion-notify-event', self.drag)
        adjustment.connect('value-changed', lambda *_: self.queue_draw())

    def draw_wheel(self, _widget, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 4
        c = self.get_style_context().get_color(self.get_state_flags())  # greys out too
        cr.set_source_rgba(c.red, c.green, c.blue, 1)
        cr.set_line_width(2)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        rad = math.radians(self.adj.get_value())
        ex, ey = cx + r * math.cos(rad), cy + r * math.sin(rad)
        cr.move_to(cx, cy)
        cr.line_to(ex, ey)
        cr.stroke()
        cr.arc(ex, ey, 4, 0, 2 * math.pi)
        cr.fill()

    def drag(self, _widget, event):
        if event.type.value_nick == 'motion-notify' and not event.state & (1 << 8):
            return False
        x = event.x - self.get_allocated_width() / 2
        y = event.y - self.get_allocated_height() / 2
        self.adj.set_value(math.degrees(math.atan2(y, x)) % 360)
        return True


class Pad(Gtk.DrawingArea):
    """Small view of the paths. Picked nodes are red; drag to move them."""

    def __init__(self, saved, nodes, angle=None, distance=None, delete=None,
                 whole=None):
        super().__init__()
        self.saved, self.nodes = saved, nodes
        self.angle, self.distance, self.delete = angle, distance, delete
        self.whole = whole
        self.start = None
        self.scale = 1.0
        xs, ys = [], []
        for _path, strokes in saved:
            for _kind, points, _closed in strokes:
                xs += points[2::6]
                ys += points[3::6]
        xs, ys = xs or [0], ys or [0]
        margin = 0.15 * max(max(xs) - min(xs), max(ys) - min(ys), 100)
        self.box = (min(xs) - margin, min(ys) - margin,
                    max(xs) + margin, max(ys) + margin)
        self.set_size_request(420, 300)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.connect('draw', self.draw_pad)
        if distance is not None:
            self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK |
                            Gdk.EventMask.BUTTON_RELEASE_MASK |
                            Gdk.EventMask.BUTTON1_MOTION_MASK)
            self.connect('button-press-event', self.press)
            self.connect('button-release-event', self.release)
            self.connect('motion-notify-event', self.motion)
            for adj in (angle, distance):
                adj.connect('value-changed', lambda *_: self.queue_draw())
            for check in (delete, whole):
                check.connect('toggled', lambda *_: self.queue_draw())

    def current(self):
        if self.distance is None:
            return 0, 0, False
        dx, dy = offset(self.angle.get_value(), self.distance.get_value())
        return dx, dy, self.delete.get_active()

    def draw_pad(self, _widget, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        x0, y0, x1, y1 = self.box
        k = self.scale = min(w / (x1 - x0), h / (y1 - y0))
        ox = (w - k * (x1 - x0)) / 2 - k * x0
        oy = (h - k * (y1 - y0)) / 2 - k * y0
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        cr.set_line_width(1.5)
        dx, dy, delete = self.current()
        whole = self.whole is not None and self.whole.get_active()
        for p, (_path, strokes) in enumerate(self.saved):
            for s, (_kind, points, closed) in enumerate(strokes):
                pts = moved_points(points, p, s, self.nodes, dx, dy, delete,
                                   whole)
                if not pts:
                    continue
                xy = [(ox + k * pts[i], oy + k * pts[i + 1])
                      for i in range(0, len(pts), 2)]
                count = len(xy) // 3  # (handle in, node, handle out)
                cr.set_source_rgb(0.2, 0.2, 0.2)
                cr.move_to(*xy[1])
                for n in range(count if closed else count - 1):
                    m = (n + 1) % count
                    cr.curve_to(*xy[3 * n + 2], *xy[3 * m], *xy[3 * m + 1])
                cr.stroke()
            for s, (_kind, points, _closed) in enumerate(strokes):
                for i in range(0, len(points), 6):
                    picked = (p, s, i) in self.nodes
                    if picked and delete:
                        continue
                    x, y = points[i + 2], points[i + 3]
                    if picked:
                        x, y = x + dx, y + dy
                        if whole:
                            x = whole_number(points[i + 2] + whole_number(dx))
                            y = whole_number(points[i + 3] + whole_number(dy))
                    cr.set_source_rgb(*((0.9, 0.1, 0.1) if picked
                                        else (0.45, 0.45, 0.45)))
                    cr.arc(ox + k * x, oy + k * y, 5 if picked else 3,
                           0, 2 * math.pi)
                    cr.fill()

    def press(self, _widget, event):
        if event.button == 1 and not self.delete.get_active():
            dx, dy, _ = self.current()
            self.start = (event.x, event.y, dx, dy)
        return True

    def release(self, *_):
        self.start = None
        return True

    def motion(self, _widget, event):
        if self.start:
            px, py, dx, dy = self.start
            dx += (event.x - px) / self.scale
            dy += (event.y - py) / self.scale
            self.angle.set_value(math.degrees(math.atan2(dy, dx)) % 360)
            self.distance.set_value(math.hypot(dx, dy))
        return True


def new_dialog(title):
    dialog = GimpUi.Dialog(title=title, role=PROC)
    dialog.set_keep_above(True)  # stays visible while you work on the image
    dialog.add_button('_Cancel', Gtk.ResponseType.CANCEL)
    return dialog


def size_file():
    return os.path.join(Gimp.directory(), 'move-path-nodes-window.json')


def load_sizes():
    try:
        with open(size_file(), encoding='utf-8') as f:
            sizes = json.load(f)
        return sizes if isinstance(sizes, dict) else {}
    except (OSError, ValueError):
        return {}


def restore_size(dialog, name):
    """Open the window at the size it had last time."""
    try:
        width, height = load_sizes()[name]
        dialog.set_default_size(int(width), int(height))
    except (KeyError, TypeError, ValueError):
        pass  # first run or unreadable file: keep the natural size


def save_size(dialog, name):
    # Our own file, so the size is kept after Cancel too
    sizes = load_sizes()
    sizes[name] = list(dialog.get_size())
    try:
        with open(size_file(), 'w', encoding='utf-8') as f:
            json.dump(sizes, f)
    except OSError:
        pass  # not worth stopping the plug-in for


def choose_workflow(default):
    """First step. Returns 1, 2 or None (cancelled)."""
    dialog = new_dialog('Move Path Nodes')
    dialog.add_button('_Next', Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                  border_width=12)
    dialog.get_content_area().add(box)
    area = Gtk.RadioButton.new_with_label_from_widget(
        None, '1. Select Area (use the current selection)')
    cross = Gtk.RadioButton.new_with_label_from_widget(
        area, '2. Select Path Intersection (pick with any selection tool)')
    box.add(area)
    box.add(cross)
    (cross if default == 2 else area).set_active(True)
    dialog.show_all()
    result = None
    if dialog.run() == Gtk.ResponseType.OK:
        result = 2 if cross.get_active() else 1
    dialog.destroy()
    return result


def pick_nodes(image, saved):
    """Collect nodes from each selection made on the image. None = cancelled."""
    Gimp.Selection.none(image)
    Gimp.displays_flush()
    picked = set()

    dialog = new_dialog('Select Path Intersection')
    dialog.add_button('_Next', Gtk.ResponseType.OK)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                  border_width=12)
    dialog.get_content_area().pack_start(box, True, True, 0)
    text = Gtk.Label(xalign=0, label=(
        '1. Choose any selection tool.\n'
        '2. Select around each intersection.\n'
        '3. Click this window and press any key.'))
    count = Gtk.Label(xalign=0, label='0 node(s) picked')
    pad = Pad(saved, picked)
    clear = Gtk.Button(label='Clear picks')
    for widget in (text, count, pad, clear):
        box.pack_start(widget, widget is pad, widget is pad, 0)

    def scan():
        if not Gimp.Selection.is_empty(image):
            found = find_nodes(image, saved) - picked
            if found:
                picked.update(found)
                count.set_text('%d node(s) picked' % len(picked))
                pad.queue_draw()
        return True  # keep the timer running

    def clear_picks(_button):
        Gimp.Selection.none(image)
        Gimp.displays_flush()
        picked.clear()
        count.set_text('0 node(s) picked')
        pad.queue_draw()

    def key(_widget, event):
        if event.keyval == Gdk.KEY_Escape:
            return False  # let Escape cancel
        if event.is_modifier:
            return False
        dialog.response(Gtk.ResponseType.OK)
        return True

    clear.connect('clicked', clear_picks)
    dialog.connect('key-press-event', key)
    timer = GLib.timeout_add(400, scan)
    result = None
    try:
        restore_size(dialog, 'pick')
        dialog.show_all()
        while dialog.run() == Gtk.ResponseType.OK:
            scan()
            if picked:
                result = set(picked)
                break
            count.set_text('No node picked yet: select around one.')
    finally:
        GLib.source_remove(timer)
        save_size(dialog, 'pick')
        dialog.destroy()
    return result


def slider_row(adj, low, high):
    """A slider and an input field (with -/+) showing the same value.

    The slider has its own, shorter range so it stays precise; the field
    accepts the full range of `adj`.
    """
    short = Gtk.Adjustment(value=adj.get_value(), lower=low, upper=high,
                           step_increment=adj.get_step_increment(),
                           page_increment=adj.get_page_increment())
    busy = [False]

    def from_slider(_adj):
        if not busy[0]:
            busy[0] = True
            adj.set_value(short.get_value())
            busy[0] = False

    def to_slider(_adj):
        # While busy the change came from the slider: leave it alone.
        # Otherwise a value beyond its range just parks it at the end.
        if not busy[0]:
            busy[0] = True
            short.set_value(adj.get_value())
            busy[0] = False

    short.connect('value-changed', from_slider)
    adj.connect('value-changed', to_slider)
    slider = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL,
                       adjustment=short, draw_value=False, hexpand=True)
    slider.set_size_request(220, -1)
    slider.set_round_digits(2)
    slider.set_has_origin(low >= 0)  # no filled bar when 0 is in the middle
    field = Gtk.SpinButton(adjustment=adj, digits=2, numeric=True,
                           width_chars=8, xalign=1)
    return slider, field


def ask(image, saved, nodes, config):
    """Show the move dialog with a live preview. Returns True on OK."""
    dialog = new_dialog('Move Path Nodes')
    dialog.add_button('_OK', Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)

    grid = Gtk.Grid(row_spacing=8, column_spacing=8, border_width=12)
    dialog.get_content_area().pack_start(grid, True, True, 0)

    # "Values Zero" decides whether the last values come back
    zero = config.get_property('values-zero')
    angle = Gtk.Adjustment(value=0 if zero else config.get_property('angle'),
                           lower=0, upper=360, step_increment=1,
                           page_increment=15)
    distance = Gtk.Adjustment(
        value=0 if zero else config.get_property('distance'),
        lower=0, upper=7100, step_increment=1, page_increment=10)
    x0, y0 = offset(angle.get_value(), distance.get_value())
    pos_x, pos_y = (Gtk.Adjustment(value=v, lower=-5000, upper=5000,
                                   step_increment=1, page_increment=10)
                    for v in (x0, y0))
    syncing = [False]
    whole = Gtk.CheckButton(label='Move only between whole numbers',
                            active=config.get_property('whole-numbers'))

    def from_polar(*_):  # angle or distance changed: update X and Y
        if not syncing[0]:
            syncing[0] = True
            x, y = offset(angle.get_value(), distance.get_value())
            if whole.get_active():
                x, y = whole_number(x), whole_number(y)
            pos_x.set_value(x)
            pos_y.set_value(y)
            syncing[0] = False

    def from_xy(*_):  # X or Y changed: update angle and distance
        if not syncing[0]:
            syncing[0] = True
            x, y = pos_x.get_value(), pos_y.get_value()
            if whole.get_active():
                x, y = whole_number(x), whole_number(y)
                pos_x.set_value(x)
                pos_y.set_value(y)
            if x or y:
                angle.set_value(math.degrees(math.atan2(y, x)) % 360)
            distance.set_value(math.hypot(x, y))
            syncing[0] = False

    angle.connect('value-changed', from_polar)
    distance.connect('value-changed', from_polar)
    pos_x.connect('value-changed', from_xy)
    pos_y.connect('value-changed', from_xy)
    delete = Gtk.CheckButton(label='Delete selected nodes')  # off each time

    grid.attach(Gtk.Label(
        label='%d node(s) selected. Drag in the view to move them.' % len(nodes),
        xalign=0), 0, 0, 4, 1)
    pad = Pad(saved, nodes, angle, distance, delete, whole)
    grid.attach(pad, 0, 1, 4, 1)

    movers = [pad, whole]
    xy_rows = []
    for row, (text, adj, low, high) in enumerate((
            ('Angle', angle, 0, 360),
            ('Distance (px)', distance, 0, 500),  # type a number to go further
            ('Position X', pos_x, -500, 500),
            ('Position Y', pos_y, -500, 500)), 2):
        label = Gtk.Label(label=text, xalign=0)
        slider, field = slider_row(adj, low, high)
        if adj is pos_x or adj is pos_y:
            xy_rows.append((slider, field))
        grid.attach(label, 0, row, 1, 1)
        grid.attach(slider, 1, row, 1, 1)
        grid.attach(field, 2, row, 1, 1)
        movers += [label, slider, field]
    # GIMP image coordinates of the picked nodes (centre if there are several)
    xs = [saved[p][1][s][1][i + 2] for p, s, i in nodes]
    ys = [saved[p][1][s][1][i + 3] for p, s, i in nodes]
    for row, axis, values, adj in ((4, 'X', xs, pos_x), (5, 'Y', ys, pos_y)):
        box = Gtk.Entry(editable=False, can_focus=False,
                        width_chars=11, xalign=1)
        box.set_tooltip_text('GIMP %s coordinate in the image (px)' % axis)
        centre = (min(values) + max(values)) / 2

        def show(a, box=box, centre=centre, axis=axis):
            if whole.get_active():
                value = whole_number(centre) + whole_number(a.get_value())
                box.set_text('%s: %d' % (axis, value))
            else:
                box.set_text('%s: %.2f' % (axis, centre + a.get_value()))

        adj.connect('value-changed', show)
        show(adj)
        whole.connect('toggled', lambda _c, show=show, a=adj: show(a))
        grid.attach(box, 3, row, 1, 1)

    wheel = Wheel(angle)
    grid.attach(wheel, 3, 2, 1, 2)
    movers.append(wheel)
    grid.attach(whole, 0, 6, 4, 1)
    grid.attach(delete, 0, 7, 4, 1)
    preview = Gtk.CheckButton(label='Preview on image', active=True)
    grid.attach(preview, 0, 8, 4, 1)
    select_none = Gtk.CheckButton(
        label='Selection none',
        active=config.get_property('selection-none'))
    grid.attach(select_none, 0, 9, 4, 1)
    values_zero = Gtk.CheckButton(label='Values Zero', active=zero)
    grid.attach(values_zero, 0, 10, 4, 1)

    def apply_whole(*_):
        on = whole.get_active()
        for slider, field in xy_rows:
            slider.set_round_digits(0 if on else 2)
            field.set_digits(0 if on else 2)
        from_polar()

    whole.connect('toggled', apply_whole)
    apply_whole()

    pending = [0]

    def redraw():
        pending[0] = 0
        if preview.get_active():
            write_paths(saved, nodes,
                        *offset(angle.get_value(), distance.get_value()),
                        delete=delete.get_active(), whole=whole.get_active())
        else:
            write_paths(saved, nodes)  # show the originals
        return False

    def changed(*_):
        if not pending[0]:
            pending[0] = GLib.timeout_add(60, redraw)

    angle.connect('value-changed', changed)
    distance.connect('value-changed', changed)
    preview.connect('toggled', changed)
    delete.connect('toggled', changed)
    whole.connect('toggled', changed)
    # Moving does nothing when deleting, so grey those controls out
    delete.connect('toggled', lambda *_: [w.set_sensitive(
        not delete.get_active()) for w in movers])

    image.undo_freeze()  # previews must not fill the undo history
    try:
        restore_size(dialog, 'move')
        dialog.show_all()
        redraw()
        ok = dialog.run() == Gtk.ResponseType.OK
    finally:
        if pending[0]:
            GLib.source_remove(pending[0])
        write_paths(saved, nodes)  # put the originals back
        image.undo_thaw()

    # Used when leaving the plug-in, after OK and after Cancel
    config.set_property('selection-none', select_none.get_active())
    if ok:
        config.set_property('values-zero', values_zero.get_active())
        config.set_property('whole-numbers', whole.get_active())
        config.set_property('angle', angle.get_value())
        config.set_property('distance', distance.get_value())
        config.set_property('delete', delete.get_active())
    save_size(dialog, 'move')
    dialog.destroy()
    return ok


def run(procedure, run_mode, image, drawables, config, data):
    def stop(status, message):
        return procedure.new_return_values(status, GLib.Error(message))

    saved = read_paths(image)
    if not saved:
        return stop(Gimp.PDBStatusType.CALLING_ERROR,
                    'Select a path in the Paths panel first.')

    def cancelled():
        return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)

    interactive = run_mode == Gimp.RunMode.INTERACTIVE
    workflow = 1  # scripts and "Repeat" use the current selection
    if interactive:
        GimpUi.init(PROC)
        workflow = choose_workflow(config.get_property('workflow'))
        if workflow is None:
            return cancelled()
        config.set_property('workflow', workflow)

    if workflow == 1:
        if Gimp.Selection.is_empty(image):
            return stop(Gimp.PDBStatusType.CALLING_ERROR,
                        'Draw a selection around the nodes you want to move.')
        nodes = find_nodes(image, saved)
        if not nodes:
            return stop(Gimp.PDBStatusType.CALLING_ERROR,
                        'No nodes of the selected path are inside the selection.')

    if interactive:
        visible = show_paths(image, saved)
        ok = asked = False
        try:
            if workflow == 2:
                nodes = pick_nodes(image, saved)
            if nodes:
                ok = ask(image, saved, nodes, config)
                asked = True
        finally:
            show_paths(image, saved, visible)
            # Cancelled while picking: remove the plug-in's own selection
            if not ok and (config.get_property('selection-none') if asked
                           else workflow == 2):
                Gimp.Selection.none(image)
                Gimp.displays_flush()
        if not ok:
            return cancelled()

    image.undo_group_start()
    write_paths(saved, nodes, *offset(config.get_property('angle'),
                                      config.get_property('distance')),
                delete=config.get_property('delete'),
                whole=config.get_property('whole-numbers'))
    if config.get_property('selection-none'):
        Gimp.Selection.none(image)
    image.undo_group_end()
    Gimp.displays_flush()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)


class MovePathNodes(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROC]

    def do_set_i18n(self, name):
        return False

    def do_create_procedure(self, name):
        proc = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN,
                                       run, None)
        proc.set_image_types('*')
        proc.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE |
                                  Gimp.ProcedureSensitivityMask.DRAWABLES |
                                  Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        proc.set_menu_label('Move Path Nodes...')
        proc.add_menu_path('<Image>/Tools')
        proc.set_documentation('Move or delete selected path nodes',
                               'Moves them together by an angle and a distance, or deletes them.',
                               name)
        proc.set_attribution('Patrice Laborda (PixLab)', 'Patrice Laborda (PixLab)', '2026/12/27')
        proc.add_double_argument('angle', 'Angle', 'Direction in degrees',
                                 0, 360, 0, GObject.ParamFlags.READWRITE)
        proc.add_double_argument('distance', 'Distance', 'Distance in pixels',
                                 0, 7100, 10, GObject.ParamFlags.READWRITE)
        proc.add_boolean_argument('delete', 'Delete', 'Delete the nodes',
                                  False, GObject.ParamFlags.READWRITE)
        proc.add_int_argument('workflow', 'Workflow',
                              '1 = Select Area, 2 = Select Path Intersection',
                              1, 2, 1, GObject.ParamFlags.READWRITE)
        proc.add_boolean_argument('selection-none', 'Selection none',
                                  'Remove the selection when leaving', True,
                                  GObject.ParamFlags.READWRITE)
        proc.add_boolean_argument('whole-numbers',
                                  'Move only between whole numbers',
                                  'Move in whole pixels', True,
                                  GObject.ParamFlags.READWRITE)
        proc.add_boolean_argument('values-zero', 'Values Zero',
                                  'Start the next time with the sliders at 0',
                                  True, GObject.ParamFlags.READWRITE)
        return proc


Gimp.main(MovePathNodes.__gtype__, sys.argv)
