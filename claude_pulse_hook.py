"""Claude Pulse – Hook für Claude Code: hält den Zustand jeder Code-Sitzung für die Leiste fest.

Aufruf durch die Hooks in ~/.claude/settings.json (trägt einrichtung.py ein), Ereignisdaten als JSON auf stdin.
Nur Standardbibliothek, muss schnell sein und darf nie Claude stören (Fehler werden geschluckt).

Zustände: "arbeitet" (nichts offen), "nachricht" (Antwort liegt vor), "entscheidung" (Claude wartet auf eine Wahl/Freigabe).
"""
import sys, json, os, time, pathlib

ORDNER = pathlib.Path.home() / ".claude-pulse" / "sitzungen"  # nicht %APPDATA%: die Claude-App sähe dort eine eigene Kopie
ENTSCHEIDUNGS_WERKZEUGE = {"AskUserQuestion", "ExitPlanMode"}


def titel_aus_protokoll(pfad):
    """Letzten Sitzungstitel (customTitle) aus dem Ende des Gesprächsprotokolls lesen."""
    try:
        with open(pfad, "rb") as f:
            f.seek(0, os.SEEK_END)
            groesse = f.tell()
            f.seek(max(0, groesse - 3_000_000))
            rest = f.read().decode("utf-8", "ignore")
        for zeile in reversed(rest.splitlines()):
            if '"custom-title"' in zeile or '"customTitle"' in zeile:
                try:
                    t = json.loads(zeile).get("customTitle")
                    if t:
                        return t
                except Exception:
                    pass
    except Exception:
        pass
    return ""


def main():
    daten = json.loads(sys.stdin.read() or "{}")
    sid = daten.get("session_id")
    if not sid:
        return
    ORDNER.mkdir(parents=True, exist_ok=True)
    datei = ORDNER / f"{sid}.json"
    alt = {}
    if datei.exists():
        try:
            alt = json.loads(datei.read_text(encoding="utf-8"))
        except Exception:
            alt = {}

    ereignis = daten.get("hook_event_name", "")
    zustand = alt.get("zustand", "arbeitet")
    text = alt.get("text", "")

    if ereignis == "SessionEnd":
        datei.unlink(missing_ok=True)
        return
    if ereignis == "UserPromptSubmit":
        zustand, text = "arbeitet", ""
    elif ereignis == "Stop":
        if zustand != "entscheidung":
            zustand, text = "nachricht", "Antwort liegt vor"
    elif ereignis == "Notification":
        meldung = daten.get("message", "") or ""
        if "permission" in meldung.lower() or "erlaubnis" in meldung.lower():
            zustand, text = "entscheidung", "Freigabe nötig"
        elif zustand == "arbeitet":
            zustand, text = "nachricht", "Wartet auf dich"
    elif ereignis == "PreToolUse":
        if daten.get("tool_name") in ENTSCHEIDUNGS_WERKZEUGE:
            zustand, text = "entscheidung", "Frage wartet"
    elif ereignis == "PostToolUse":
        if daten.get("tool_name") in ENTSCHEIDUNGS_WERKZEUGE and zustand == "entscheidung":
            zustand, text = "arbeitet", ""

    titel = titel_aus_protokoll(daten.get("transcript_path", "")) or alt.get("titel", "")
    neu = {
        "id": sid,
        "titel": titel,
        "ordner": daten.get("cwd", alt.get("ordner", "")),
        "zustand": zustand,
        "text": text,
        "seit": alt.get("seit", time.time()) if zustand == alt.get("zustand") else time.time(),
        "geaendert": time.time(),
    }
    tmp = datei.with_suffix(".tmp")
    tmp.write_text(json.dumps(neu, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, datei)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
