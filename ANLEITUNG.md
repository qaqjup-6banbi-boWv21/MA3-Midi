# MA3 MIDI Mapper (erste Version)

## Start (einmalig bauen)
Python 3.11+ installieren, dann im Ordner:

    pip install PySide6 python-rtmidi pyinstaller
    python build.py

Ergebnis liegt in `dist/`. Diese App braucht kein Python mehr.

## grandMA3: Menu > In & Out > OSC
Enable Input und Enable Output einschalten.

| Zeile | Port | Destination IP | Receive | Receive Command | Send | Send Command |
|---|---|---|---|---|---|---|
| 1 | 8000 | 127.0.0.1 | Yes | Yes | No | No |
| 2 | 9001 | 127.0.0.1 | No | No | No | Yes |

Prefix leer, Mode UDP, FaderRange 100.

## Plugin
`mm_feedback.lua` und `.xml` in den Ordner `gma3_library/datapools/plugins` kopieren,
im Plugin-Pool importieren und starten.

## Erster Test
1. Sequence mit farbiger Appearance auf Executor 201 legen.
2. Im Mapper das große Feld 201 anklicken, APC-Fader bewegen.
3. Feld 101 anklicken, Pad drücken. Das Pad leuchtet bei aktivem Executor in der Farbe.
