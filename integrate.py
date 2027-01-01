"""Register a per-user GNOME shortcut and launcher without replacing other bindings."""
from pathlib import Path
import shlex
import shutil
import sys
import subprocess
from gi.repository import Gio, GLib
from shortcuts import APP, has_hold_support
from runtime_paths import PACKAGED

def configure_holds(remove):
    # APT owns the system copy. A standalone install owns only its per-user copy.
    uuid = "fast-flow-holds@fast-flow.local"
    folder = Path(GLib.get_user_data_dir()) / "gnome-shell/extensions" / uuid
    schema = Gio.SettingsSchemaSource.get_default().lookup("org.gnome.shell", True)
    if not schema:
        return
    shell = Gio.Settings.new_full(schema, None, None)
    if remove:
        for key in ("enabled-extensions", "disabled-extensions"):
            ids = shell.get_strv(key)
            if uuid in ids:
                shell.set_strv(key, [item for item in ids if item != uuid])
        if not PACKAGED and folder.is_dir() and not folder.is_symlink():
            for name in ("extension.js", "metadata.json"):
                (folder / name).unlink(missing_ok=True)
            folder.rmdir()
        return
    version = subprocess.check_output(["gnome-shell", "--version"], text=True)
    if not version.startswith(("GNOME Shell 50.", "GNOME Shell 51.")):
        print("Mouse holds require GNOME Shell 50 or 51.")
        return
    if not PACKAGED:
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("extension.js", "metadata.json"):
            shutil.copyfile(Path(__file__).parent / uuid / name, folder / name)
    enabled = shell.get_strv("enabled-extensions")
    if shell.get_boolean("disable-user-extensions") or uuid in shell.get_strv("disabled-extensions"):
        print("Enable Fast Flow Holds in Extensions to use mouse dictation.")
    elif uuid not in enabled:
        if not shell.set_strv("enabled-extensions", enabled + [uuid]):
            print("GNOME did not allow Fast Flow Holds to be enabled.")
            return
        print("Sign out and back in once to activate mouse holds and backup key releases.")


try:
    configure_holds(sys.argv[1:] == ["remove"])
except (OSError, GLib.Error, subprocess.SubprocessError) as error:
    print(f"Fast Flow Holds setup failed: {error}", file=sys.stderr)

app = Path("/usr/bin/fast-flow") if PACKAGED else Path.home() / ".local/share/fast-flow/launch.sh"
if not PACKAGED and sys.argv[1:] == ["remove"]:
    subprocess.run(["systemctl", "--user", "disable", "--now", "fast-flow.service"])
    (Path.home() / ".config/systemd/user/fast-flow.service").unlink(missing_ok=True)
    subprocess.run(["systemctl", "--user", "daemon-reload"])
desktop = Path.home() / ".local/share/applications/io.local.FastFlow.desktop"
schema = "org.gnome.settings-daemon.plugins.media-keys"
key = "custom-keybindings"
path = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/fast-flow/"
settings = Gio.Settings.new(schema)
paths = settings.get_strv(key)
binding = Gio.Settings.new_with_path(schema + ".custom-keybinding", path)
if sys.argv[1:] == ["remove"]:
    settings.set_strv(key, [item for item in paths if item != path])
    for field in ("name", "command", "binding"):
        binding.reset(field)
    if not PACKAGED:
        desktop.unlink(missing_ok=True)
else:
    if not PACKAGED:
        desktop.parent.mkdir(exist_ok=True, parents=True)
        desktop.write_text(f"""[Desktop Entry]
Name=Fast Flow
Comment=Local English voice dictation
Exec="{app}"
Icon=audio-input-microphone
Type=Application
Categories=AudioVideo;Audio;
StartupNotify=false
X-GNOME-UsesNotifications=true
""")
    binding.set_string("name", "Fast Flow dictation")
    binding.set_string("command", shlex.join([str(app), "toggle"]))
    if path not in paths:
        binding.set_string("binding", "<Control><Alt>space")
        settings.set_strv(key, paths + [path])
Gio.Settings.sync()

# GNOME stores global shortcuts per desktop ID, separately from command shortcuts.
global_schema = "org.gnome.settings-daemon.global-shortcuts"
if not has_hold_support():
    if sys.argv[1:] != ["remove"]:
        print("Hold shortcuts unavailable. Press Ctrl+Alt+Space to start and again to stop.")
    sys.exit(0)
registry = Gio.Settings.new(global_schema)
apps = registry.get_strv("applications")
config = Gio.Settings.new_with_path(global_schema + ".application",
                                    f"/org/gnome/settings-daemon/global-shortcuts/{APP}/")
autostart = Path.home() / ".config/autostart/io.local.FastFlow.desktop"
if sys.argv[1:] == ["remove"]:
    autostart.unlink(missing_ok=True)
    registry.set_strv("applications", [item for item in apps if item != APP])
    config.reset("shortcuts")
else:
    if APP not in apps:
        config.set_value("shortcuts", GLib.Variant("a(sa{sv})", [("hold", {
            "shortcuts": GLib.Variant("as", ["<Control>space"]),
            "description": GLib.Variant("s", "Dictate while held"),
        })]))
        registry.set_strv("applications", [*apps, APP])
    autostart.unlink(missing_ok=True)
    print("Hold Ctrl+Space to dictate. Release to paste. Ctrl+Alt+Space toggles recording.")
Gio.Settings.sync()
