# =====================================================
#                  Author Brad Heffernan
# =====================================================
"""Settings: /etc/hefflogout.conf, then ~/.config/hefflogout/hefflogout.conf
on top. Only keys the user changes are written to the user file, so new
defaults in /etc still reach people who saved settings before."""

import configparser
import os
import pwd

GLOBAL = os.environ.get("HEFFLOGOUT_GLOBAL", "/etc/hefflogout.conf")
USER = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "hefflogout", "hefflogout.conf")
SHARE = os.environ.get("HEFFLOGOUT_SHARE", "/usr/share/hefflogout")

ACTIONS = ["logout", "restart", "shutdown", "suspend", "hibernate", "lock"]
LABELS = {"logout": "Log out", "restart": "Restart", "shutdown": "Shut down",
          "suspend": "Suspend", "hibernate": "Hibernate", "lock": "Lock"}
# What the countdown says while it waits.
DOING = {"logout": "Logging out", "restart": "Restarting", "shutdown": "Shutting down",
         "suspend": "Suspending", "hibernate": "Hibernating"}
DEFAULT_COMMANDS = {"restart": "systemctl reboot", "shutdown": "systemctl poweroff",
                    "suspend": "systemctl suspend", "hibernate": "systemctl hibernate",
                    "lock": "betterlockscreen -l dimblur"}
DEFAULT_BINDS = {"lock": "K", "restart": "R", "shutdown": "S", "hibernate": "H",
                 "suspend": "U", "logout": "L", "cancel": "Escape", "settings": "P"}
LOGOUT = {"herbstluftwm": "herbstclient quit", "bspwm": "bspc quit", "openbox": "openbox --exit",
          "i3": "i3-msg exit", "xfce": "xfce4-session-logout --logout",
          "jwm": "pkill jwm", "awesome": "pkill awesome", "qtile": "pkill qtile",
          "xmonad": "pkill xmonad", "dwm": "pkill dwm", "spectrwm": "pkill spectrwm"}


def parser(*paths):
    p = configparser.RawConfigParser(interpolation=None, strict=False)
    for path in paths:
        try:
            p.read(path, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError):
            pass
    return p


def themes():
    try:
        return sorted(n for n in os.listdir(os.path.join(SHARE, "themes"))
                      if os.path.isfile(os.path.join(SHARE, "themes", n, "shutdown.svg")))
    except OSError:
        return []


def logout_command(env=os.environ):
    desktop = env.get("DESKTOP_SESSION", "") or env.get("XDG_SESSION_DESKTOP", "")
    desktop = os.path.basename(desktop).lower()
    for name, cmd in LOGOUT.items():
        if desktop == name or desktop.startswith(name):
            return cmd
    return "loginctl terminate-session " + env.get("XDG_SESSION_ID", "self")


def load():
    p = parser(GLOBAL, USER)

    def get(section, key, default):
        return p.get(section, key, fallback=default).strip() if p.has_section(section) else default

    def num(key, default, lo, hi):
        try:
            return max(lo, min(hi, int(get("settings", key, default))))
        except ValueError:
            return default

    buttons = [b.strip() for b in get("settings", "buttons", ",".join(ACTIONS[:4] + ["lock"])).split(",")]
    buttons = [b for b in buttons if b in ACTIONS] or ["logout", "restart", "shutdown", "lock"]
    theme = get("themes", "theme", "standard")
    if theme not in themes():
        theme = "standard"
    commands = dict(DEFAULT_COMMANDS)
    for a in ACTIONS:
        commands[a] = get("commands", a, commands.get(a, ""))
    commands["logout"] = get("commands", "logout", "") or logout_command()
    binds = {a: get("binds", a, k) for a, k in DEFAULT_BINDS.items()}
    return {
        "opacity": num("opacity", 80, 0, 100),
        "icon_size": num("icon_size", 64, 24, 160),
        "countdown": num("countdown", 5, 0, 30),
        "buttons": buttons,
        "theme": theme,
        "lock_wallpaper": get("settings", "lock_wallpaper", ""),
        "commands": commands,
        "binds": binds,
    }


def save_user(changes):
    """Write {section: {key: value}} into the user file, keeping the rest."""
    p = parser(USER)
    for section, values in changes.items():
        if not p.has_section(section):
            p.add_section(section)
        for k, v in values.items():
            p.set(section, k, str(v))
    os.makedirs(os.path.dirname(USER), exist_ok=True)
    tmp = USER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        p.write(f, space_around_delimiters=False)
    os.replace(tmp, USER)


def display_name():
    try:
        u = pwd.getpwuid(os.getuid())
    except KeyError:
        return os.environ.get("USER", "")
    return u.pw_gecos.split(",")[0].strip() or u.pw_name


def avatar():
    user = os.environ.get("USER") or ""
    for path in (os.path.expanduser("~/.face"), "/var/lib/AccountsService/icons/" + user,
                 os.path.join(SHARE, "logo.png")):
        if os.path.isfile(path) and os.access(path, os.R_OK):
            return path
    return None


def icon(theme, action, hot=False):
    name = ("cancel" if action == "cancel" else action) + ("_blur" if hot else "") + ".svg"
    path = os.path.join(SHARE, "themes", theme, name)
    return path if os.path.isfile(path) else os.path.join(SHARE, "themes", "standard", name)
