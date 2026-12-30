"""Listen for a single shortcut using the desktop's press/release portal."""
from gi.repository import Gio, GLib
import uuid

APP = "io.local.FastFlow"
DEST = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
IFACE = "org.freedesktop.portal.GlobalShortcuts"


def has_hold_support():
    schemas = Gio.SettingsSchemaSource.get_default()
    name = "org.gnome.settings-daemon.global-shortcuts"
    return all(schemas.lookup(schema, True) is not None for schema in (name, name+".application"))


class Shortcut:
    session = None

    def __init__(self, change, status):
        self.change, self.status = change, status
        # Use a dedicated connection so registration precedes all portal requests.
        self.bus = Gio.DBusConnection.new_for_address_sync(
            Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None),
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT |
            Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        self.bus.call_sync(DEST, PATH, "org.freedesktop.host.portal.Registry",
                           "Register", GLib.Variant("(sa{sv})", (APP, {})), None, 0, 3000, None)
        self.bus.signal_subscribe(DEST, "org.freedesktop.portal.Session", "Closed",
                                  None, None, 0, self.closed)
        self.bus.signal_subscribe(DEST, IFACE, None, PATH, None, 0, self.signal)
        self.request("CreateSession", "a{sv}", (), self.created,
                     session_handle_token=GLib.Variant("s", "flow" + uuid.uuid4().hex))

    def request(self, method, signature, args, callback, **options):
        token = "r" + uuid.uuid4().hex
        options["handle_token"] = GLib.Variant("s", token)
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{token}"

        def response(bus, sender, path, interface, signal, params):
            bus.signal_unsubscribe(sub)
            code, result = params.unpack()
            if code:
                self.status("Hold shortcut unavailable")
                return
            try:
                callback(result)
            except GLib.Error as error:
                self.status(str(error))

        sub = self.bus.signal_subscribe(DEST, "org.freedesktop.portal.Request",
                                        "Response", path, None, 0, response)
        self.bus.call_sync(DEST, PATH, IFACE, method,
                           GLib.Variant("(" + signature + ")", (*args, options)),
                           None, 0, 3000, None)

    def closed(self, bus, sender, path, interface, signal, params):
        if path == self.session:
            self.status("Hold shortcut unavailable")

    def created(self, result):
        self.session = result["session_handle"]
        shortcut = ("hold", {"description": GLib.Variant("s", "Dictate while held"),
                             "preferred_trigger": GLib.Variant("s", "CTRL+space")})
        self.request("BindShortcuts", "oa(sa{sv})sa{sv}",
                     (self.session, [shortcut], ""), self.listed)

    def listed(self, result):
        self.update(result["shortcuts"])

    def update(self, shortcuts):
        desc = dict(shortcuts).get("hold", {}).get("trigger_description")
        if desc:
            desc = desc.removeprefix("Press ")
            if desc.lower() in ("<control>space", "<primary>space", "ctrl+space"):
                desc = "Ctrl + Space"
        self.status(f"Hold {desc} to dictate" if desc else "Hold shortcut unavailable")

    def signal(self, bus, sender, path, interface, signal, params):
        session, name, *rest = params.unpack()
        if self.session != session:
            return
        if signal == "ShortcutsChanged":
            self.update(name)
        elif name == "hold" and signal in ("Activated", "Deactivated"):
            self.change(signal == "Activated")
