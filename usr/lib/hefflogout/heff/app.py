# =====================================================
#                  Author Brad Heffernan
# =====================================================
"""hefflogout application. Running it again while it's open closes it, so
the same key opens and closes the screen."""

import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID  # noqa: E402
from .window import Window  # noqa: E402

HERE = os.path.dirname(os.path.realpath(__file__))


class LogoutApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        GLib.set_application_name("Logout")
        GLib.set_prgname("hefflogout")
        self.window = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(HERE, "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        if self.window:
            self.quit()            # second launch toggles it off
            return
        self.show()

    def show(self):
        self.window = self.new_window()
        self.window.present()

    def new_window(self):
        win = Window(self)
        # Size it to the first monitor as well, for window managers that
        # ignore the full-screen request.
        monitors = Gdk.Display.get_default().get_monitors()
        if monitors.get_n_items():
            geo = monitors.get_item(0).get_geometry()
            win.set_default_size(geo.width, geo.height)
        win.fullscreen()
        return win

    def rebuild(self):
        old = self.window
        self.window = self.new_window()
        self.window.present()
        if old:
            old.destroy()


def main(argv):
    return LogoutApp().run(argv)
