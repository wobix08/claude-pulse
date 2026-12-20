# PyInstaller-Bauplan: ClaudePulse.exe (Leiste, ohne Konsole) und claude_pulse_hook.exe (klein, nur Standardbibliothek)
# in einem gemeinsamen Ordner. Bauen: werkzeuge\bauen.py
from PyInstaller.utils.hooks import collect_submodules

winrt_module = collect_submodules("winrt")
weglassen = ["tkinter", "unittest", "pydoc", "doctest", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick"]

app = Analysis(["claude_pulse.pyw"], hiddenimports=winrt_module, excludes=weglassen)
# Qt-Teile, die Claude Pulse nicht nutzt (Software-OpenGL, Quick/QML, PDF, Netzwerk, Übersetzungen, Zusatz-Plattformen)
UNNOETIG = ("opengl32sw", "Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6OpenGL", "Qt6Network", "Qt6VirtualKeyboard",
            "/translations/", "\\translations\\", "qdirect2d", "qoffscreen", "qminimal", "qpdf", "qtuiotouch",
            "libssl", "_ssl")
app.binaries = [b for b in app.binaries if not any(u in b[0] for u in UNNOETIG)]
app.datas = [d for d in app.datas if not any(u in d[0] for u in UNNOETIG)]

hook = Analysis(["claude_pulse_hook.py"], excludes=weglassen + ["PySide6", "winrt"])

app_exe = EXE(PYZ(app.pure), app.scripts, [], exclude_binaries=True, name="ClaudePulse",
              console=False, icon="claude_pulse.ico", version=None)
hook_exe = EXE(PYZ(hook.pure), hook.scripts, [], exclude_binaries=True, name="claude_pulse_hook",
               console=True, icon="claude_pulse.ico")

COLLECT(app_exe, app.binaries, app.datas, hook_exe, hook.binaries, hook.datas, name="ClaudePulse")
