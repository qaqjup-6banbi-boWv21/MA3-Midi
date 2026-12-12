import sys, time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import *
from engine import Engine

STYLE = """QWidget{background:#14161c;color:#e8e8e8;font-size:13px}
QPushButton,QComboBox,QLineEdit{background:#262b3a;border:1px solid #3b4258;border-radius:4px;padding:6px}
QPushButton:checked{background:#d9a400;color:#000}"""

class Window(QWidget):
    def __init__(self):
        super().__init__(); self.e = Engine(); self.err = ""
        self.setWindowTitle("MA3 MIDI Mapper"); v = QVBoxLayout(self)
        top = QHBoxLayout(); v.addLayout(top); self.status = QLabel(); top.addWidget(self.status, 1)
        self.dev = QComboBox(); top.addWidget(self.dev)
        for text, fn in (("Gerät zeigen", self.identify), ("Befehl lernen", self.command),
                         ("Import", self.imp), ("Export", self.exp)):
            b = QPushButton(text); b.clicked.connect(fn); top.addWidget(b)
        g = QGridLayout(); v.addLayout(g); self.cells = []
        rows = [(400, "key"), (300, "key"), (200, "fader"), (200, "key"), (100, "key")]
        for r, (base, kind) in enumerate(rows):
            for c in range(15):
                t = {"kind": kind, "exec": base + c + 1}
                b = QPushButton(str(t["exec"])); b.setMinimumSize(58, 150 if kind == "fader" else 36)
                b.clicked.connect(lambda _, t=t: self.arm(t))
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda _, t=t: self.clear(t))
                g.addWidget(b, r, c); self.cells.append((b, t))
        v.addWidget(QLabel("Klick: MIDI Learn. Rechtsklick: Zuweisung löschen."))
        try: self.e.listen()
        except OSError as x: self.err = f"Feedback-Port {self.e.cfg['rx']} belegt: {x}"
        for ms, fn in ((2000, self.scan), (50, self.tick)):
            tm = QTimer(self); tm.timeout.connect(fn); tm.start(ms)
        self.scan()

    def scan(self):
        try: self.e.scan(); self.err = "" if self.err.startswith("MIDI") else self.err
        except Exception as x: self.err = f"MIDI-Fehler: {x}"
        names = sorted(self.e.outs)
        if names != [self.dev.itemText(i) for i in range(self.dev.count())]:
            self.dev.clear(); self.dev.addItems(names)

    def arm(self, t): self.e.learn = t

    def clear(self, t):
        m = self.e.cfg["maps"]
        for k in [k for k, x in m.items() if x == t]:
            dev, typ, ch, num = k.rsplit("|", 3)
            if typ == "note" and "APC" in dev and int(num) < 64 and dev in self.e.outs:
                self.e.rgb(dev, int(num), 0, 0, 0)
            del m[k]
        self.e.save()

    def command(self):
        s, ok = QInputDialog.getText(self, "Befehl", "grandMA3-Befehlszeile, z. B. Page + oder Clear")
        if ok and s: self.arm({"kind": "cmd", "cmd": s})

    def identify(self):
        d = self.dev.currentText()
        if d not in self.e.outs or "APC" not in d: return
        for p in range(64): self.e.rgb(d, p, 0, 0, 255)
        def off():
            if d in self.e.outs:
                for p in range(64): self.e.rgb(d, p, 0, 0, 0)
                self.e.leds = {}
        QTimer.singleShot(1500, off)

    def exp(self):
        p = QFileDialog.getSaveFileName(self, "Profil speichern", "profil.json", "*.json")[0]
        if p: self.e.save(p)

    def imp(self):
        p = QFileDialog.getOpenFileName(self, "Profil laden", "", "*.json")[0]
        if not p: return
        try: self.e.load(p); self.e.save()
        except (ValueError, OSError) as x: QMessageBox.warning(self, "Import", f"Profil nicht lesbar: {x}")

    def tick(self):
        e = self.e; mapped = list(e.cfg["maps"].values())
        for b, t in self.cells:
            x = e.execs.get(t["exec"])
            rgb = x["rgb"] if x else (38, 43, 58)
            if x and not x["active"]: rgb = [c // 3 for c in rgb]
            text = f"{t['exec']}{' ●' if t in mapped else ''}"
            if t["kind"] == "fader" and x: text += f"\n{x['fader']}%"
            border = "3px solid #ffd000" if e.learn == t else "1px solid #3b4258"
            css = f"background:rgb({rgb[0]},{rgb[1]},{rgb[2]});border:{border}"
            if b.text() != text: b.setText(text)
            if b.styleSheet() != css: b.setStyleSheet(css)
        fb = "Feedback aktiv" if time.time() - e.seen < 8 else "kein Feedback aus MA3"
        self.status.setText(self.err or f"MIDI-Eingänge: {len(e.ins)} | Page {e.page} | {fb}" +
                            (" | MIDI Learn: Element bewegen" if e.learn else ""))
        try: e.refresh_leds()
        except Exception as x: self.err = f"MIDI-Fehler: {x}"

app = QApplication(sys.argv); app.setStyleSheet(STYLE)
w = Window(); w.show(); sys.exit(app.exec())
