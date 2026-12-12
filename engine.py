"""MIDI/OSC-Kern ohne GUI."""
import json, socket, struct, threading, time, pathlib

CFG = pathlib.Path.home() / ".ma3midimapper.json"

def _s(t):
    b = t.encode() + b"\0"
    return b + b"\0" * (-len(b) % 4)

def osc_pack(addr, *args):
    tags, data = ",", b""
    for a in args:
        if isinstance(a, str): tags += "s"; data += _s(a)
        elif isinstance(a, float): tags += "f"; data += struct.pack(">f", a)
        else: tags += "i"; data += struct.pack(">i", a)
    return _s(addr) + _s(tags) + data

def osc_unpack(d):
    def rs(i):
        e = d.index(b"\0", i)
        return d[i:e].decode(errors="replace"), (e + 4) & ~3
    addr, i = rs(0); tags, i = rs(i); out = []
    for t in tags[1:]:
        if t == "s": v, i = rs(i)
        elif t in "if": v = struct.unpack(">" + t, d[i:i+4])[0]; i += 4
        else: break
        out.append(v)
    return addr, out

def parse(msg):
    """-> (Typ, Kanal, Nummer, Wert 0..1) oder None"""
    st, ch = msg[0] & 0xF0, msg[0] & 0x0F
    if st in (0x80, 0x90): return "note", ch, msg[1], (msg[2] / 127 if st == 0x90 else 0)
    if st == 0xB0: return "cc", ch, msg[1], msg[2] / 127
    if st == 0xC0: return "pc", ch, msg[1], 1.0
    if st == 0xE0: return "pb", ch, 0, (msg[1] | msg[2] << 7) / 16383
    return None

class Engine:
    def __init__(self, path=CFG):
        self.path = path
        self.cfg = {"ip": "127.0.0.1", "tx": 8000, "rx": 9001, "prefix": "", "maps": {}}
        self.load(path)
        self.page, self.execs, self.seen = 1, {}, 0.0
        self.learn, self.ins, self.outs, self.leds = None, {}, {}, {}
        self.tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def load(self, p):
        try: self.cfg.update(json.loads(pathlib.Path(p).read_text()))
        except FileNotFoundError: pass
        self.leds = {}

    def save(self, p=None):
        p = pathlib.Path(p or self.path); tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cfg, indent=1)); tmp.replace(p)

    def send(self, addr, *args):
        pre = "/" + self.cfg["prefix"] if self.cfg["prefix"] else ""
        self.tx.sendto(osc_pack(pre + addr, *args), (self.cfg["ip"], self.cfg["tx"]))

    def midi(self, dev, raw):
        m = parse(raw)
        if not m: return
        typ, ch, num, val = m
        key = f"{dev}|{typ}|{ch}|{num}"
        if self.learn:
            if val > 0:
                self.cfg["maps"][key], self.learn = dict(self.learn), None
                self.leds = {}; self.save()
            return
        t = self.cfg["maps"].get(key)
        if not t: return
        if t["kind"] == "fader":
            self.send(f"/Page{self.page}/Fader{t['exec']}", int(round(val * 100)))
        elif t["kind"] == "key":
            self.send(f"/Page{self.page}/Key{t['exec']}", int(val > 0))
        elif val > 0:
            self.send("/cmd", t["cmd"])

    # ---- Ports: nur Control-Port der APC, gleiche Namen werden nummeriert
    def scan(self):
        import rtmidi
        for cls, store in ((rtmidi.MidiIn, self.ins), (rtmidi.MidiOut, self.outs)):
            count, found = {}, {}
            for i, n in enumerate(cls().get_ports()):
                if "APC" in n and any(x in n for x in ("Notes", "MIDIIN2", "MIDIOUT2")): continue
                base = n.rsplit(" ", 1)[0] if n.rsplit(" ", 1)[-1].isdigit() else n  # Windows-Index
                count[base] = count.get(base, 0) + 1
                found[f"{base} #{count[base]}"] = i
            for name in list(store):
                if name not in found: store.pop(name).close_port(); self.leds = {}
            for name, i in found.items():
                if name in store: continue
                p = cls(); p.open_port(i); store[name] = p; self.leds = {}
                if cls is rtmidi.MidiIn:
                    p.set_callback(lambda ev, d: self.midi(d, ev[0]), name)

    def rgb(self, dev, pad, r, g, b):
        data = [x for c in (r, g, b) for x in (c >> 7, c & 127)]
        self.outs[dev].send_message([0xF0, 0x47, 0x7F, 0x4F, 0x24, 0, 8, pad, pad, *data, 0xF7])

    def refresh_leds(self):
        for key, t in list(self.cfg["maps"].items()):
            dev, typ, ch, num = key.rsplit("|", 3); num = int(num)
            if typ != "note" or dev not in self.outs or "exec" not in t: continue
            e = self.execs.get(t["exec"])
            on = bool(e and e["active"])
            col = tuple(e["rgb"]) if on else (0, 0, 0)
            if self.leds.get(key) == col: continue
            if "APC" in dev and num < 64: self.rgb(dev, num, *col)
            else: self.outs[dev].send_message([0x90 | int(ch), num, 127 if on else 0])
            self.leds[key] = col

    def feedback(self, data):
        addr, a = osc_unpack(data)
        if addr.endswith("/mm/page"): self.page = a[0]
        elif addr.endswith("/mm/exec"):
            self.execs[a[0]] = {"fader": a[1], "active": a[2], "rgb": [max(0, min(255, x)) for x in a[3:6]]}
        else: return
        self.seen = time.time()

    def listen(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", self.cfg["rx"]))
        def run():
            while True:
                try: self.feedback(s.recvfrom(4096)[0])
                except (ValueError, IndexError, struct.error, OSError): pass
        threading.Thread(target=run, daemon=True).start()
