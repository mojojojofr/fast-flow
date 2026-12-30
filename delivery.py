"""An X11 selection owner reports when another client requests the text."""
import gi
gi.require_version("Gdk","3.0")
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, Gdk


class Transcript(Gtk.Invisible):
    def __init__(self):
        super().__init__()
        self.realize()
        self.requested = False
        self.owned = False
        self.text = ""
        self.connect("selection-get", self.provide)
        self.connect("selection-clear-event", self.clear_text)
        for mime in ("UTF8_STRING", "STRING", "TEXT", "COMPOUND_TEXT", "text/plain;charset=utf-8", "text/plain"):
            Gtk.selection_add_target(self, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(mime, False), 1)

    def claim(self, text):
        self.text = text
        self.requested = False
        self.owned = Gtk.selection_owner_set(self,Gdk.SELECTION_CLIPBOARD,Gdk.CURRENT_TIME)
        self.get_display().flush()

    def provide(self,widget,data,info,timestamp):
        if data.set_text(self.text,-1):
            self.requested = True

    def clear_text(self,*args):
        self.owned = False
        self.text = ""
        return False
