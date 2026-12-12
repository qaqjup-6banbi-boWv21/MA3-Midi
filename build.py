# Auf dem Zielsystem ausführen (Mac -> .app, Windows -> .exe)
import PyInstaller.__main__ as p, sys
p.run(["midimapper.py", "--name", "MA3MidiMapper", "--windowed", "--noconfirm",
       "--hidden-import", "rtmidi"] + (["--onefile"] if sys.platform == "win32" else []))
