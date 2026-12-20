"""Claude Pulse – Hooks in Claude Code und Windows-Autostart ein- und austragen.

Alle Pfade werden zur Laufzeit aus dem Ort dieses Ordners und des laufenden Python bestimmt,
damit es auf jedem Rechner und nach einem Verschieben des Ordners funktioniert.
"""
import json, os, pathlib, shutil, sys, winreg

GEBAUT = getattr(sys, "frozen", False)     # True in der fertigen exe (PyInstaller)
ORDNER = pathlib.Path(sys.executable).resolve().parent if GEBAUT else pathlib.Path(__file__).resolve().parent
HOOK = ORDNER / ("claude_pulse_hook.exe" if GEBAUT else "claude_pulse_hook.py")
APP = ORDNER / ("ClaudePulse.exe" if GEBAUT else "claude_pulse.pyw")
CLAUDE_EINSTELLUNGEN = pathlib.Path.home() / ".claude" / "settings.json"
KENNUNG = "claude_pulse_hook"             # daran erkennen wir unsere eigenen Hook-Einträge (.py und .exe)
WERKZEUGE = "AskUserQuestion|ExitPlanMode"
EREIGNISSE = {                              # Ereignis -> matcher (None = alle)
    "Stop": None, "Notification": None, "UserPromptSubmit": None, "SessionEnd": None,
    "PreToolUse": WERKZEUGE, "PostToolUse": WERKZEUGE,
}
RUN_SCHLUESSEL = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "ClaudePulse"


def _python(fenster=False):
    """python.exe (für den Hook, braucht stdin) oder pythonw.exe (für die Leiste, ohne Konsole)."""
    exe = pathlib.Path(sys.executable)
    ziel = exe.with_name("pythonw.exe" if fenster else "python.exe")
    return ziel if ziel.exists() else exe


def hook_befehl():
    if GEBAUT:
        return f'"{HOOK.as_posix()}"'
    return f'"{_python().as_posix()}" "{HOOK.as_posix()}"'


# ---------- Hooks ----------
def _lesen():
    try:
        return json.loads(CLAUDE_EINSTELLUNGEN.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _schreiben(daten):
    CLAUDE_EINSTELLUNGEN.parent.mkdir(parents=True, exist_ok=True)
    sicherung = CLAUDE_EINSTELLUNGEN.with_name("settings.json.claude-pulse.bak")
    if CLAUDE_EINSTELLUNGEN.exists() and not sicherung.exists():
        shutil.copy2(CLAUDE_EINSTELLUNGEN, sicherung)
    tmp = CLAUDE_EINSTELLUNGEN.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, CLAUDE_EINSTELLUNGEN)


def _ohne_unsere(hooks):
    """Alle Hook-Einträge entfernen, die auf claude_pulse_hook.py zeigen; leere Reste aufräumen."""
    neu = {}
    for ereignis, gruppen in (hooks or {}).items():
        behalten = []
        for gruppe in gruppen:
            befehle = [h for h in gruppe.get("hooks", []) if KENNUNG not in h.get("command", "")]
            if befehle:
                behalten.append({**gruppe, "hooks": befehle})
        if behalten:
            neu[ereignis] = behalten
    return neu


def hooks_aktiv():
    """True, wenn alle unsere Hooks mit dem aktuellen Pfad eingetragen sind."""
    hooks = _lesen().get("hooks", {})
    befehl = hook_befehl()
    for ereignis in EREIGNISSE:
        if not any(h.get("command") == befehl for g in hooks.get(ereignis, []) for h in g.get("hooks", [])):
            return False
    return True


def hooks_eintragen():
    daten = _lesen()
    hooks = _ohne_unsere(daten.get("hooks"))
    for ereignis, matcher in EREIGNISSE.items():
        gruppe = {"hooks": [{"type": "command", "command": hook_befehl()}]}
        if matcher:
            gruppe = {"matcher": matcher, **gruppe}
        hooks.setdefault(ereignis, []).append(gruppe)
    daten["hooks"] = hooks
    _schreiben(daten)


def hooks_austragen():
    daten = _lesen()
    if "hooks" not in daten:
        return
    hooks = _ohne_unsere(daten["hooks"])
    if hooks:
        daten["hooks"] = hooks
    else:
        daten.pop("hooks")
    _schreiben(daten)


# ---------- Autostart ----------
def autostart_befehl():
    if GEBAUT:
        return f'"{APP}"'
    return f'"{_python(fenster=True)}" "{APP}"'


def autostart_aktiv():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SCHLUESSEL) as k:
            return winreg.QueryValueEx(k, RUN_NAME)[0] == autostart_befehl()
    except OSError:
        return False


def autostart_setzen(an):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_SCHLUESSEL, 0, winreg.KEY_SET_VALUE) as k:
        if an:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_befehl())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    # Aufruf von Hand: python einrichtung.py install | uninstall
    befehl = sys.argv[1] if len(sys.argv) > 1 else ""
    if befehl == "install":
        hooks_eintragen()
        autostart_setzen(True)
        print("Claude Pulse: Hooks und Autostart eingetragen.")
    elif befehl == "uninstall":
        hooks_austragen()
        autostart_setzen(False)
        print("Claude Pulse: Hooks und Autostart entfernt.")
    else:
        print("Aufruf: python einrichtung.py install | uninstall")
