#!/usr/bin/python3
"""Mangekyo Sharingan idle screensaver for GNOME (Wayland).

  sharingan.py                 show the eye now (any key / mouse closes it)
  sharingan.py --delay 10      show it after 10 s (tests the unattended case)
  sharingan.py --daemon        open automatically before the screen blanks
  sharingan.py --snapshot DIR  render sample frames to PNG files
"""
import argparse
import math
import time

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
gi.require_foreign("cairo")
from gi.repository import Gdk, Gio, GLib, Graphene, Gtk

from art import draw
from patterns import STYLES


# ---------------------------------------------------------------- windows

class EyeView(Gtk.Widget):
    """Draws at 1920 px wide at most and lets the GPU scale it to the screen."""

    def __init__(self, style, start):
        super().__init__()
        self.style, self.start = style, start

    def do_snapshot(self, snapshot):
        w, h = self.get_width(), self.get_height()
        scale = min(1.0, 1920 / max(w, 1))
        sw, sh = round(w * scale), round(h * scale)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
        draw(cairo.Context(surf), sw, sh, time.monotonic() - self.start,
             self.style)
        surf.flush()
        texture = Gdk.MemoryTexture.new(
            sw, sh, Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
            GLib.Bytes.new(bytes(surf.get_data())), surf.get_stride())
        snapshot.append_texture(texture, Graphene.Rect().init(0, 0, w, h))


class Eye:
    """One fullscreen window per monitor."""

    def __init__(self, style, on_dismiss):
        self.windows = []
        self.start = time.monotonic()
        monitors = Gdk.Display.get_default().get_monitors()
        for i in range(monitors.get_n_items()):
            win = Gtk.Window(title="Sharingan")
            area = EyeView(style, self.start)
            win.set_child(area)
            win.set_cursor(Gdk.Cursor.new_from_name("none"))

            keys = Gtk.EventControllerKey()
            keys.connect("key-pressed", lambda *_: on_dismiss() or True)
            win.add_controller(keys)
            click = Gtk.GestureClick(button=0)
            click.connect("pressed", lambda *_: on_dismiss())
            win.add_controller(click)
            motion = Gtk.EventControllerMotion()
            origin = []

            def moved(_c, x, y, origin=origin):
                if not origin or time.monotonic() - self.start < 0.5:
                    origin[:] = [x, y]
                elif math.hypot(x - origin[0], y - origin[1]) > 15:
                    on_dismiss()

            motion.connect("motion", moved)
            win.add_controller(motion)
            win.connect("close-request", lambda *_: on_dismiss())

            win.fullscreen_on_monitor(monitors.get_item(i))
            win.present()
            self.windows.append((win, area))
        self.timer = GLib.timeout_add(40, self.tick)  # 25 fps

    def tick(self):
        for _, area in self.windows:
            area.queue_draw()
        return True

    def close(self):
        GLib.source_remove(self.timer)
        for win, _ in self.windows:
            win.destroy()
        self.windows = []


# ---------------------------------------------------------------- daemon

def dbus(name, path, method, args=None):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    return bus.call_sync(name, path, name, method, args, None,
                         Gio.DBusCallFlags.NONE, 1000, None).unpack()[0]


class Daemon:
    """Open the eye `lead` seconds before GNOME would blank the screen."""

    def __init__(self, style, lead, after):
        self.style, self.lead, self.after = style, lead, after
        self.eye = None
        self.dismissed = False
        self.settings = Gio.Settings.new("org.gnome.desktop.session")
        GLib.timeout_add(250, self.poll)

    def threshold(self):
        if self.after:
            return self.after
        blank = self.settings.get_uint("idle-delay")
        if not blank:  # "Screen Blank: Never"
            return 300
        return max(blank - self.lead, 10)

    def poll(self):
        try:
            idle = dbus("org.gnome.Mutter.IdleMonitor",
                        "/org/gnome/Mutter/IdleMonitor/Core",
                        "GetIdletime") / 1000
            if idle < self.threshold():
                self.dismissed = False
                self.hide()
            elif dbus("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver",
                      "GetActive"):
                self.hide()
            elif not self.eye and not self.dismissed:
                # 8 = "inhibit idle": a video or presentation is running
                if not dbus("org.gnome.SessionManager",
                            "/org/gnome/SessionManager", "IsInhibited",
                            GLib.Variant("(u)", (8,))):
                    self.eye = Eye(self.style, self.dismiss)
        except GLib.Error as err:
            print("D-Bus:", err.message, flush=True)
        return True

    def dismiss(self):
        self.dismissed = True
        self.hide()

    def hide(self):
        if self.eye:
            self.eye.close()
            self.eye = None


def snapshot(folder, style):
    for t in (1.6, 3.5, 7.6, 9.4, 12.49, 16.0):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2560, 1440)
        draw(cairo.Context(surf), 2560, 1440, t, style)
        surf.write_to_png(f"{folder}/{style}-{t}.png")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--style", choices=STYLES, default="itachi")
    p.add_argument("--daemon", action="store_true")
    p.add_argument("--lead", type=int, default=60,
                   help="seconds before screen blank to open (default 60)")
    p.add_argument("--after", type=int,
                   help="open after this many idle seconds instead")
    p.add_argument("--delay", type=float, default=0)
    p.add_argument("--snapshot", metavar="DIR")
    a = p.parse_args()

    if a.snapshot:
        snapshot(a.snapshot, a.style)
        return

    if not Gtk.init_check():
        raise SystemExit("no display available")
    loop = GLib.MainLoop()
    if a.daemon:
        Daemon(a.style, a.lead, a.after)
    else:
        def show():
            def quit_():
                eye.close()
                loop.quit()
            eye = Eye(a.style, quit_)

        GLib.timeout_add(int(a.delay * 1000), lambda: show())
    loop.run()


if __name__ == "__main__":
    main()
