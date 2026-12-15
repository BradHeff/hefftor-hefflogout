# =====================================================
#                  Author Brad Heffernan
# =====================================================
"""The full-screen logout overlay."""

import os
import shlex

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango

from . import config


def esc(text):
    return GLib.markup_escape_text(text or "")


def picture(path, size):
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
    except (GLib.Error, TypeError):
        return Gtk.Picture()
    pic = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(pb))
    pic.set_can_shrink(False)
    return pic


def round_avatar(path, size):
    """A square crop of path, drawn in a circle by CSS."""
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
        side = min(pb.get_width(), pb.get_height())
        pb = pb.new_subpixbuf((pb.get_width() - side) // 2, (pb.get_height() - side) // 2,
                              side, side).scale_simple(size, size, GdkPixbuf.InterpType.HYPER)
        pic = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(pb))
    except (GLib.Error, TypeError):
        pic = Gtk.Picture()
    pic.set_size_request(size, size)
    pic.set_can_shrink(False)
    pic.add_css_class("avatar")
    frame = Gtk.Box(halign=Gtk.Align.CENTER)
    frame.add_css_class("avatar-ring")
    frame.set_overflow(Gtk.Overflow.HIDDEN)
    frame.append(pic)
    return frame


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="HefftorLinux Logout", decorated=False)
        self.add_css_class("hefflogout")
        self.cfg = config.load()
        self.armed = None
        self.left = 0
        self.timer = None
        self.busy = False

        self.bg_css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.bg_css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        self.set_opacity_css(self.cfg["opacity"])

        overlay = Gtk.Overlay()
        self.set_child(overlay)
        # clicking the empty background cancels
        bg = Gtk.Box(hexpand=True, vexpand=True)
        click = Gtk.GestureClick()
        click.connect("released", lambda *_: self.cancel())
        bg.add_controller(click)
        overlay.set_child(bg)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                      halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        overlay.add_overlay(col)
        av = config.avatar()
        if av:
            col.append(round_avatar(av, 112))
        self.clock = Gtk.Label()
        self.clock.add_css_class("clock")
        col.append(self.clock)
        self.date = Gtk.Label()
        self.date.add_css_class("date")
        col.append(self.date)
        who = Gtk.Label(label=config.display_name())
        who.add_css_class("who")
        col.append(who)

        self.row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                               max_children_per_line=len(self.cfg["buttons"]),
                               min_children_per_line=1, column_spacing=18, row_spacing=18,
                               halign=Gtk.Align.CENTER, margin_top=34)
        self.buttons = {}
        for action in self.cfg["buttons"]:
            self.row.append(self.button(action))
        col.append(self.row)

        self.status = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER, margin_top=26,
                                max_width_chars=60)
        self.status.add_css_class("status")
        col.append(self.status)
        self.hint = Gtk.Label(margin_top=4)
        self.hint.add_css_class("hint")
        col.append(self.hint)

        gear = Gtk.MenuButton(icon_name="emblem-system-symbolic", tooltip_text="Settings (P)",
                              halign=Gtk.Align.END, valign=Gtk.Align.END,
                              margin_end=18, margin_bottom=18)
        gear.add_css_class("gear")
        gear.set_popover(self.settings_popover())
        self.gear = gear
        overlay.add_overlay(gear)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        GLib.timeout_add_seconds(1, self.tick)
        self.tick()
        self.show_hint()

    # ------------------------------------------------------------ widgets
    def button(self, action):
        b = Gtk.Button()
        b.add_css_class("action")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        disc = Gtk.Box(halign=Gtk.Align.CENTER)
        disc.add_css_class("disc")
        size = self.cfg["icon_size"]
        disc.append(picture(config.icon(self.cfg["theme"], action), size))
        box.append(disc)
        label = Gtk.Label(label=config.LABELS[action])
        label.add_css_class("label")
        box.append(label)
        key = self.cfg["binds"].get(action, "")
        if key:
            chip = Gtk.Label(label=key.upper() if len(key) == 1 else key, halign=Gtk.Align.CENTER)
            chip.add_css_class("keycap")
            box.append(chip)
        b.set_child(box)
        b.connect("clicked", lambda *_: self.pick(action))
        self.buttons[action] = b
        return b

    def settings_popover(self):
        pop = Gtk.Popover()
        grid = Gtk.Grid(column_spacing=12, row_spacing=10, margin_top=12, margin_bottom=12,
                        margin_start=12, margin_end=12)
        title = Gtk.Label(label="Logout screen", xalign=0)
        title.add_css_class("heading")
        grid.attach(title, 0, 0, 2, 1)
        names = config.themes() or ["standard"]
        self.theme_drop = Gtk.DropDown.new_from_strings(names)
        if self.cfg["theme"] in names:
            self.theme_drop.set_selected(names.index(self.cfg["theme"]))
        grid.attach(Gtk.Label(label="Icons", xalign=0), 0, 1, 1, 1)
        grid.attach(self.theme_drop, 1, 1, 1, 1)
        self.opacity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 20, 100, 5)
        self.opacity.set_value(self.cfg["opacity"])
        self.opacity.set_size_request(180, -1)
        self.opacity.connect("value-changed", lambda s: self.set_opacity_css(int(s.get_value())))
        grid.attach(Gtk.Label(label="Darkness", xalign=0), 0, 2, 1, 1)
        grid.attach(self.opacity, 1, 2, 1, 1)
        self.count = Gtk.SpinButton.new_with_range(0, 30, 1)
        self.count.set_value(self.cfg["countdown"])
        grid.attach(Gtk.Label(label="Seconds to wait", xalign=0), 0, 3, 1, 1)
        grid.attach(self.count, 1, 3, 1, 1)
        save = Gtk.Button(label="Save")
        save.add_css_class("suggested-action")
        save.connect("clicked", self.on_save)
        grid.attach(save, 1, 4, 1, 1)
        pop.set_child(grid)
        pop.connect("closed", lambda *_: self.grab_focus())
        return pop

    # ------------------------------------------------------------ state
    def set_opacity_css(self, opacity):
        css = "window.hefflogout { background-color: rgba(8, 6, 14, %.2f); }" % (opacity / 100)
        if hasattr(self.bg_css, "load_from_string"):
            self.bg_css.load_from_string(css)
        else:
            self.bg_css.load_from_data(css.encode(), -1)

    def tick(self):
        now = GLib.DateTime.new_now_local()
        self.clock.set_label(now.format("%H:%M"))
        self.date.set_label(now.format("%A %-d %B"))
        return True

    def show_hint(self):
        if self.armed:
            self.hint.set_label("Enter to go now  ·  Esc to cancel")
        else:
            self.hint.set_label("Press a key or click  ·  Esc to close")

    def pick(self, action):
        if self.busy:
            return
        if self.armed == action:
            self.run(action)            # second click: don't wait
            return
        self.stop_timer()
        if action == "lock" or self.cfg["countdown"] == 0:
            self.run(action)
            return
        self.armed = action
        self.left = self.cfg["countdown"]
        for a, b in self.buttons.items():
            (b.add_css_class if a == action else b.remove_css_class)("armed")
            (b.add_css_class if a != action else b.remove_css_class)("faded")
        self.update_countdown()
        self.timer = GLib.timeout_add_seconds(1, self.count_down)
        self.show_hint()

    def update_countdown(self):
        self.status.set_markup("%s in <b>%d</b>…" % (config.DOING[self.armed], self.left))

    def count_down(self):
        self.left -= 1
        if self.left <= 0:
            self.timer = None
            self.run(self.armed)
            return False
        self.update_countdown()
        return True

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None

    def cancel(self):
        if self.busy:
            return
        if not self.armed:
            self.get_application().quit()
            return
        self.stop_timer()
        self.armed = None
        for b in self.buttons.values():
            b.remove_css_class("armed")
            b.remove_css_class("faded")
        self.status.set_label("")
        self.show_hint()

    # ------------------------------------------------------------ actions
    def run(self, action):
        self.stop_timer()
        cmd = self.cfg["commands"].get(action, "")
        if action == "lock" and cmd.startswith("betterlockscreen -l") and not self.lock_cached():
            self.cache_then_lock(cmd)
            return
        self.launch(cmd)

    def launch(self, cmd):
        self.set_visible(False)
        try:
            GLib.spawn_async(shlex.split(cmd), flags=GLib.SpawnFlags.SEARCH_PATH)
        except (GLib.Error, ValueError) as e:
            self.set_visible(True)
            self.busy = False
            self.status.set_label("Couldn't run %s: %s" % (cmd, getattr(e, "message", e)))
            return
        self.get_application().quit()

    @staticmethod
    def lock_cached():
        cache = os.path.join(GLib.get_user_cache_dir(), "betterlockscreen", "current")
        return os.path.isdir(cache) and any(n.startswith("lock_") for n in os.listdir(cache))

    def cache_then_lock(self, cmd):
        wall = self.cfg["lock_wallpaper"]
        if not os.path.isfile(wall):
            self.status.set_label("Pick a lock picture in Lock Screen first.")
            return
        self.busy = True
        self.status.set_label("Preparing the lock screen for the first time. "
                              "This takes a few seconds…")
        self.hint.set_label("")
        try:
            proc = Gio.Subprocess.new(["betterlockscreen", "-u", wall, "--fx", "dim,blur,dimblur"],
                                      Gio.SubprocessFlags.STDOUT_SILENCE |
                                      Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error as e:
            self.busy = False
            self.status.set_label("betterlockscreen couldn't start: %s" % e.message)
            return
        proc.wait_async(None, lambda p, r: (p.wait_finish(r), self.launch(cmd)))

    def on_save(self, *_):
        names = config.themes() or ["standard"]
        try:
            config.save_user({"settings": {"opacity": int(self.opacity.get_value()),
                                           "countdown": int(self.count.get_value())},
                              "themes": {"theme": names[self.theme_drop.get_selected()]}})
        except OSError as e:
            self.status.set_label("Couldn't save: %s" % e.strerror)
            return
        self.gear.popdown()
        self.get_application().rebuild()

    def on_key(self, ctrl, keyval, keycode, state):
        name = Gdk.keyval_name(keyval) or ""
        if name == "Escape":
            self.cancel()
            return True
        if name in ("Return", "KP_Enter") and self.armed:
            self.run(self.armed)
            return True
        binds = self.cfg["binds"]
        if name.lower() == binds.get("settings", "").lower():
            self.gear.popup()
            return True
        for action in self.cfg["buttons"]:
            if name.lower() == binds.get(action, "").lower():
                self.pick(action)
                return True
        return False
