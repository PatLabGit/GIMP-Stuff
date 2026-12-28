#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# move-path-nodes/move-path-nodes.py - GIMP 3.2 Plug-in
# Download: https://github.com/PatLabGit/GIMP-Stuff
#
# Created by: Patrice Laborda (PixLab)
# Creation date: 27/12/2026
# Copyright (C) 2026 Patrice Laborda (PixLab)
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
"""Move Path Nodes: move or delete the path nodes inside the selection (GIMP 3.2)."""
import math
import sys

import gi
gi.require_version('Gimp', '3.0')
gi.require_version('GimpUi', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Gimp, GimpUi, GLib, GObject, Gtk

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


def write_paths(saved, nodes, dx=0, dy=0, delete=False):
    """Rebuild the paths from the originals, moving or deleting the chosen nodes."""
    for p, (path, strokes) in enumerate(saved):
        if not any(n[0] == p for n in nodes):
            continue
        for stroke_id in path.get_strokes():
            path.remove_stroke(stroke_id)
        for s, (kind, points, closed) in enumerate(strokes):
            new = []
            for i in range(0, len(points), 6):
                node = points[i:i + 6]
                if (p, s, i) in nodes:
                    if delete:
                        continue
                    node = [v + (dy if j % 2 else dx)
                            for j, v in enumerate(node)]
                new += node
            if new:  # a stroke with no nodes left disappears
                path.stroke_new_from_points(kind, new, closed)
    Gimp.displays_flush()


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


def ask(image, saved, nodes, config):
    """Show the dialog with a live preview. Returns True on OK."""
    GimpUi.init(PROC)
    dialog = GimpUi.Dialog(title='Move Path Nodes', role=PROC)
    dialog.add_button('_Cancel', Gtk.ResponseType.CANCEL)
    dialog.add_button('_OK', Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)

    grid = Gtk.Grid(row_spacing=8, column_spacing=8, border_width=12)
    dialog.get_content_area().add(grid)

    angle = Gtk.Adjustment(value=config.get_property('angle'), lower=0,
                           upper=360, step_increment=1, page_increment=15)
    distance = Gtk.Adjustment(value=config.get_property('distance'), lower=0,
                              upper=5000, step_increment=1, page_increment=10)

    grid.attach(Gtk.Label(label='%d node(s) selected' % len(nodes),
                          xalign=0), 0, 0, 2, 1)
    scales = []
    for row, (label, adj) in enumerate((('Angle', angle),
                                        ('Distance (px)', distance)), 1):
        scale = GimpUi.SpinScale.new(adj, label, 2)
        scale.set_size_request(300, -1)
        if adj is distance:
            scale.set_scale_limits(0, 500)  # type a number to go further
        scales.append(scale)
        grid.attach(scale, 0, row, 1, 1)
    wheel = Wheel(angle)
    grid.attach(wheel, 1, 1, 1, 2)
    movers = scales + [wheel]
    delete = Gtk.CheckButton(label='Delete selected nodes')  # off each time
    grid.attach(delete, 0, 3, 2, 1)
    preview = Gtk.CheckButton(label='Preview', active=True)
    grid.attach(preview, 0, 4, 2, 1)

    pending = [0]

    def redraw():
        pending[0] = 0
        if preview.get_active():
            write_paths(saved, nodes,
                        *offset(angle.get_value(), distance.get_value()),
                        delete=delete.get_active())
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
    # Angle and distance do nothing when deleting, so grey them out
    delete.connect('toggled', lambda *_: [w.set_sensitive(
        not delete.get_active()) for w in movers])

    image.undo_freeze()  # previews must not fill the undo history
    shown = [(path, path.get_visible()) for path, _ in saved]
    for path, _ in shown:
        path.set_visible(True)  # so the preview can be seen
    try:
        dialog.show_all()
        redraw()
        ok = dialog.run() == Gtk.ResponseType.OK
    finally:
        if pending[0]:
            GLib.source_remove(pending[0])
        write_paths(saved, nodes)  # put the originals back
        for path, visible in shown:
            path.set_visible(visible)
        image.undo_thaw()

    if ok:
        config.set_property('angle', angle.get_value())
        config.set_property('distance', distance.get_value())
        config.set_property('delete', delete.get_active())
    dialog.destroy()
    return ok


def run(procedure, run_mode, image, drawables, config, data):
    def stop(status, message):
        return procedure.new_return_values(status, GLib.Error(message))

    saved = read_paths(image)
    if not saved:
        return stop(Gimp.PDBStatusType.CALLING_ERROR,
                    'Select a path in the Paths panel first.')
    if Gimp.Selection.is_empty(image):
        return stop(Gimp.PDBStatusType.CALLING_ERROR,
                    'Draw a selection around the nodes you want to move.')
    nodes = find_nodes(image, saved)
    if not nodes:
        return stop(Gimp.PDBStatusType.CALLING_ERROR,
                    'No nodes of the selected path are inside the selection.')

    if run_mode == Gimp.RunMode.INTERACTIVE:
        if not ask(image, saved, nodes, config):
            Gimp.displays_flush()
            return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)

    image.undo_group_start()
    write_paths(saved, nodes, *offset(config.get_property('angle'),
                                      config.get_property('distance')),
                delete=config.get_property('delete'))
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
        proc.set_documentation('Move or delete the path nodes inside the selection',
                               'Moves them together by an angle and a distance, or deletes them.',
                               name)
        proc.set_attribution('Patrice Laborda (PixLab)', 'Patrice Laborda (PixLab)', '2026/12/27')
        proc.add_double_argument('angle', 'Angle', 'Direction in degrees',
                                 0, 360, 0, GObject.ParamFlags.READWRITE)
        proc.add_double_argument('distance', 'Distance', 'Distance in pixels',
                                 0, 5000, 10, GObject.ParamFlags.READWRITE)
        proc.add_boolean_argument('delete', 'Delete', 'Delete the nodes',
                                  False, GObject.ParamFlags.READWRITE)
        return proc


Gimp.main(MovePathNodes.__gtype__, sys.argv)
