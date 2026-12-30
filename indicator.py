"""Small click-through XWayland popup, separate from the GTK 4 control window."""
import math
import json
from backend import paste
from delivery import Transcript
import os
import sys
import time
import cairo
import gi
gi.require_version("Gdk","3.0")
gi.require_version("Gtk","3.0")
from gi.repository import Gdk, GLib, Gtk

W,H = 268,54


class Indicator(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())
        self.set_default_size(W,H)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.connect("draw",self.paint)
        self.connect("realize", lambda w: w.get_window().input_shape_combine_region(cairo.Region(),0,0))
        self.clip = Transcript()
        self.latest = ""
        self.serial = 0
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self.clicked)
        self.mode = "off"
        self.level = self.target = self.alpha = 0
        self.last = self.until = 0
        self.running = False
        self.pending = b""
        GLib.io_add_watch(sys.stdin, GLib.IO_IN | GLib.IO_HUP, self.input)

    def input(self, source, condition):
        chunk = os.read(source.fileno(), 4096)
        if not chunk:
            Gtk.main_quit()
            return False
        lines = (self.pending + chunk).split(b"\n")
        self.pending = lines.pop()
        if not lines:
            return True
        for line in lines:
            mode,value,text = json.loads(line)
            if mode == "deliver":
                self.serial += 1
                self.latest = text
                self.clip.claim(text)
                self.display_mode("work")
                GLib.timeout_add(100, self.try_paste, self.serial)
            else:
                if mode in ("off","listen"):
                    self.serial += 1
                    self.latest = ""
                self.display_mode(mode, value)
        return True

    def try_paste(self, serial):
        if serial != self.serial:
            return False
        if not self.clip.owned:
            self.display_mode("copy")
            return False
        # Ignore any initial selection read by GNOME's clipboard manager.
        self.clip.requested = False
        try:
            paste()
        except GLib.Error:
            self.display_mode("copy")
            return False
        GLib.timeout_add(350, self.verify, serial)
        return False

    def verify(self, serial):
        if serial == self.serial:
            self.display_mode("done" if self.clip.requested else "copy")
        return False

    def clicked(self, window, event):
        if self.mode == "copy" and event.button == 1:
            if W/2+17 <= event.x < W/2+88:
                self.clip.claim(self.latest)
                self.display_mode("done")
            elif event.x >= W/2+88:
                self.display_mode("off")
        return True

    def display_mode(self, mode, value=0):
        now = time.monotonic()
        if mode != self.mode:
            self.mode = mode
            self.realize()
            region = cairo.Region()
            if mode == "copy":
                region.union(cairo.RectangleInt(15,5,W-30,H-10))
            self.get_window().input_shape_combine_region(region,0,0)
            self.until = now + {"copy":18,"done":.42,"empty":1.6,"mic":2,"error":2}.get(mode,0)
        self.target = float(value)
        if not self.running and mode != "off":
            display = self.get_display()
            pointer = display.get_default_seat().get_pointer()
            _,x,y = pointer.get_position()
            rect = display.get_monitor_at_point(x,y).get_workarea()
            self.move(rect.x+(rect.width-W)//2, rect.y+rect.height-H-46)
            self.show_all()
            self.last = now
            self.running = True
            GLib.timeout_add(16, self.frame)
        return True

    def frame(self):
        now = time.monotonic()
        dt = min(.1,now-self.last)
        self.last = now
        target = float(self.mode not in ("off","copy","done","empty","mic","error") or now<self.until)
        self.alpha += (target-self.alpha)*(1-math.exp(-dt*22))
        self.level += (self.target-self.level)*(1-math.exp(-dt*14))
        if not target and self.alpha < .02:
            self.hide()
            self.running = False
            self.mode = "off"
            return False
        self.queue_draw()
        return True

    def paint(self, window, cr):
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.translate(W/2,H/2 + (1-self.alpha)*5)
        cr.push_group()
        extent,radius = (97,22) if self.mode=="copy" else (37,17)
        cr.arc(extent,0,radius,-math.pi/2,math.pi/2)
        cr.arc(-extent,0,radius,math.pi/2,1.5*math.pi)
        cr.close_path()
        cr.set_source_rgba(.055,.07,.09,.94)
        cr.fill_preserve()
        cr.set_source_rgba(1,1,1,.18)
        cr.set_line_width(1)
        cr.stroke()
        t = time.monotonic()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(2.7)
        cr.set_source_rgb(.48,.94,.79)
        if self.mode in ("listen","work"):
            for i in range(-8,9):
                if self.mode == "work":
                    amp = 1+4*(.5+.5*math.cos(i*.56-t*7))**3
                else:
                    amp = 12*self.level*(.66+.34*math.sin(t*10+i*1.37))*(1-.58*abs(i)/8)
                    if amp < .18:
                        cr.arc(i*5,0,1.38,0,2*math.pi)
                        cr.fill()
                        continue
                cr.move_to(i*5,-amp)
                cr.line_to(i*5,amp)
                cr.stroke()
        elif self.mode == "copy":
            cr.set_font_size(12)
            cr.set_source_rgb(.94,.96,.98)
            cr.move_to(-100,4)
            cr.show_text("No paste detected")
            cr.new_path()
            cr.arc(72,0,14,-math.pi/2,math.pi/2)
            cr.arc(33,0,14,math.pi/2,1.5*math.pi)
            cr.close_path()
            cr.set_source_rgb(.48,.94,.79)
            cr.fill()
            cr.set_source_rgb(.04,.12,.11)
            cr.select_font_face("Sans",cairo.FONT_SLANT_NORMAL,cairo.FONT_WEIGHT_BOLD)
            cr.move_to(35,4)
            cr.show_text("Copy")
            cr.set_source_rgb(.8,.83,.86)
            cr.set_line_width(1.6)
            for y in (-4,4):
                cr.move_to(96,y)
                cr.line_to(104,-y)
            cr.stroke()
        elif self.mode == "done":
            cr.move_to(-6,0)
            cr.line_to(-2,4)
            cr.line_to(6,-5)
            cr.stroke()
        else:
            cr.set_source_rgb(1,.78,.51)
            cr.set_font_size(11)
            text = {"mic":"Check mic","empty":"Try again","error":"Open Fast Flow"}.get(self.mode,"")
            cr.move_to(-cr.text_extents(text).width/2,4)
            cr.show_text(text)
        cr.pop_group_to_source()
        cr.paint_with_alpha(self.alpha)
        return True


if __name__ == "__main__":
    popup = Indicator()
    Gtk.main()
