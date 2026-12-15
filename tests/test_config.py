"""hefflogout settings. Run: python3 tests/test_config.py"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tmp = Path(tempfile.mkdtemp())
os.environ["XDG_CONFIG_HOME"] = str(tmp)
os.environ["HEFFLOGOUT_GLOBAL"] = str(ROOT / "etc/hefflogout.conf")
os.environ["HEFFLOGOUT_SHARE"] = str(ROOT / "usr/share/hefflogout")
sys.path.insert(0, str(ROOT / "usr/lib/hefflogout"))
from heff import config  # noqa: E402


def test_defaults_from_etc():
    os.environ["DESKTOP_SESSION"] = "/usr/share/xsessions/bspwm"
    c = config.load()
    assert c["buttons"] == ["logout", "restart", "shutdown", "suspend", "lock"]
    assert c["commands"]["logout"] == "bspc quit"
    assert c["commands"]["lock"] == "betterlockscreen -l dimblur"
    assert c["binds"]["shutdown"] == "S" and c["countdown"] == 5 and c["theme"] == "standard"


def test_user_overrides_only_what_it_sets():
    config.save_user({"settings": {"opacity": 55}, "themes": {"theme": "papirus"}})
    c = config.load()
    assert c["opacity"] == 55 and c["theme"] == "papirus" and c["icon_size"] == 64
    Path(config.USER).write_text("[settings]\nopacity=900\nbuttons=reboot,lock\n[themes]\ntheme=../x\n")
    c = config.load()
    assert c["opacity"] == 100 and c["buttons"] == ["lock"] and c["theme"] == "standard"


def test_logout_commands():
    assert config.logout_command({"DESKTOP_SESSION": "herbstluftwm"}) == "herbstclient quit"
    assert config.logout_command({"XDG_SESSION_DESKTOP": "xfce"}) == "xfce4-session-logout --logout"
    assert config.logout_command({"XDG_SESSION_ID": "3"}) == "loginctl terminate-session 3"
    assert os.path.isfile(config.icon("papirus", "shutdown"))
    assert os.path.isfile(config.icon("nope", "lock", hot=True))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
