import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const app = 'io.local.FastFlow';
const path = '/io/local/FastFlow/Holds';
const iface = 'io.local.FastFlow.Holds';
const {BUTTON1_MASK: left, BUTTON3_MASK: right, CONTROL_MASK: ctrl} = Clutter.ModifierType;
const buttons = left | right;

export default class FastFlowHolds extends Extension {
    enable() {
        this.mouse = this.keyboard = false;
        this.block = this.first = this.pulse = this.previous = 0;
        this.owner = Gio.bus_watch_name(Gio.BusType.SESSION, app,
            Gio.BusNameWatcherFlags.NONE, () => { this.running = true; },
            () => { this.running = this.mouse = this.keyboard = false; });
        this.watch = Gio.DBus.session.signal_subscribe(app, iface, 'Watch', path, null,
            Gio.DBusSignalFlags.NONE, (_b, _s, _p, _i, _n, params) => {
                [this.keyboard] = params.deepUnpack();
            });
        this.filter = Clutter.Event.add_filter(null, event => this.input(event));
        // Also check the physical button mask after grabs and lost releases.
        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 40, () => {
            if (this.running && (this.mouse || this.keyboard || this.previous)) {
                const mask = global.get_pointer()[2];
                // Mutter can report the right button as the second physical
                // bit. Only button events may initiate a chord.
                const secondary = mask & (right | Clutter.ModifierType.BUTTON2_MASK);
                const held = (mask & left) | (secondary ? right : 0);
                this.sample(this.previous & held, GLib.get_monotonic_time(), mask);
            }
            return GLib.SOURCE_CONTINUE;
        });
    }

    send(action) {
        Gio.DBus.session.emit_signal(app, path, iface, 'Input', new GLib.Variant('(s)', [action]));
    }

    sample(state, now, mask) {
        if (this.keyboard && !(mask & ctrl)) {
            this.keyboard = false;
            this.send('key-up');
        }
        if (!state)
            this.first = 0;
        if (state && !this.previous)
            this.first = now;
        if (state === buttons && this.previous !== buttons && now - this.first <= 220000) {
            this.mouse = true;
            this.pulse = now;
            this.send('mouse-down');
        } else if (this.mouse && state !== buttons) {
            this.mouse = false;
            this.first = 0;
            this.send('mouse-up');
        } else if (this.mouse && now - this.pulse >= 200000) {
            this.pulse = now;
            this.send('mouse-alive');
        }
        this.previous = state;
    }

    input(event) {
        if (!this.running)
            return Clutter.EVENT_PROPAGATE;
        const type = event.type();
        if (this.keyboard && type === Clutter.EventType.KEY_RELEASE &&
            [Clutter.KEY_space, Clutter.KEY_Control_L, Clutter.KEY_Control_R].includes(event.get_key_symbol())) {
            this.keyboard = false;
            this.send('key-up');
        }
        if (type !== Clutter.EventType.BUTTON_PRESS && type !== Clutter.EventType.BUTTON_RELEASE)
            return Clutter.EVENT_PROPAGATE;
        const button = event.get_button();
        if (button !== 1 && button !== 3)
            return Clutter.EVENT_PROPAGATE;
        const flag = button === 1 ? left : right;
        const press = type === Clutter.EventType.BUTTON_PRESS;
        const mask = event.get_state();
        const wasDown = this.mouse;
        this.sample(press ? this.previous | flag : this.previous & ~flag,
            GLib.get_monotonic_time(), mask);
        // Pair the first normal click with its release. Consume the second.
        if (press && this.mouse && !wasDown)
            this.block = button;
        if (this.block === button) {
            if (!press)
                this.block = 0;
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    disable() {
        if (this.mouse)
            this.send('mouse-up');
        if (this.keyboard)
            this.send('key-up');
        GLib.Source.remove(this.timer);
        Clutter.Event.remove_filter(this.filter);
        Gio.DBus.session.signal_unsubscribe(this.watch);
        Gio.bus_unwatch_name(this.owner);
        this.running = false;
    }
}
