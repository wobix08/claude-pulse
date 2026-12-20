"""Datenquellen der Leiste: Code-Sitzungen (vom Hook), Chat-Meldungen (Windows-Benachrichtigungen), Claude-Fenster."""
import json, os, re, shutil, sqlite3, tempfile, time, pathlib, ctypes
from ctypes import wintypes

# Daten im Benutzerordner, nicht in %APPDATA%: Die Claude-App (MSIX) sieht dort eine eigene Kopie.
DATEN = pathlib.Path.home() / ".claude-pulse"
SITZUNGEN = DATEN / "sitzungen"
GESEHEN = DATEN / "gesehen.json"
WPN = pathlib.Path(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db"))
CLAUDE_APP = "Claude_pzs8sxrjxfjjc!Claude"
AKTIV_STUNDEN = 12          # Code-Sitzungen, die so lange still sind, fallen aus der Strichanzeige
ANSEHEN_SEKUNDEN = 3        # so lange muss eine Sitzung im Vordergrund sein, damit sie als gelesen gilt


def _json_lesen(pfad, vorgabe):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except Exception:
        return vorgabe


def _json_schreiben(pfad, daten):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, pfad)


# ---------- Claude-Fenster ----------
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def _prozesspfad(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        puffer = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, puffer, ctypes.byref(n)):
            return puffer.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def _fenster_info(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    laenge = user32.GetWindowTextLengthW(hwnd)
    puffer = ctypes.create_unicode_buffer(laenge + 1)
    user32.GetWindowTextW(hwnd, puffer, laenge + 1)
    return pid.value, puffer.value


def claude_vordergrund_titel():
    """Sitzungstitel, wenn die Claude-App vorne ist, sonst None."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid, titel = _fenster_info(hwnd)
    if not _prozesspfad(pid).lower().endswith("\\claude.exe"):
        return None
    return re.sub(r"\s+[—-]\s+Claude$", "", titel).strip()


def claude_nach_vorne():
    """Hauptfenster der Claude-App in den Vordergrund holen."""
    gefunden = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def rueckruf(hwnd, _):
        if user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            pid, titel = _fenster_info(hwnd)
            if titel.endswith("Claude") and _prozesspfad(pid).lower().endswith("\\claude.exe"):
                gefunden.append(hwnd)
                return False
        return True

    user32.EnumWindows(rueckruf, 0)
    if gefunden:
        hwnd = gefunden[0]
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)


# ---------- Chat-Meldungen ----------
def _filetime_zu_unix(ft):
    return ft / 10_000_000 - 11_644_473_600


def chat_benachrichtigungen():
    """Alle Claude-Benachrichtigungen im Infocenter: Liste von (id, zeit, titel, text)."""
    ziel = pathlib.Path(tempfile.gettempdir()) / "randanzeiger_wpn.db"
    try:
        for endung in ("", "-wal", "-shm"):
            q = pathlib.Path(str(WPN) + endung)
            z = pathlib.Path(str(ziel) + endung)
            if q.exists():
                shutil.copyfile(q, z)
            elif z.exists():
                z.unlink()
        con = sqlite3.connect(ziel)
        try:
            zeilen = con.execute(
                "select n.Id, n.ArrivalTime, n.Payload from Notification n "
                "join NotificationHandler h on h.RecordId = n.HandlerId where h.PrimaryId = ?",
                (CLAUDE_APP,)).fetchall()
        finally:
            con.close()
    except Exception:
        return []
    ergebnis = []
    for nid, zeit, payload in zeilen:
        roh = payload.decode("utf-8", "ignore") if isinstance(payload, bytes) else str(payload or "")
        texte = [re.sub(r"<[^>]+>", "", t).strip() for t in re.findall(r"<text[^>]*>(.*?)</text>", roh, re.S)]
        texte = [_entities(t) for t in texte]
        ergebnis.append((nid, _filetime_zu_unix(zeit or 0), texte[0] if texte else "Claude",
                         texte[1] if len(texte) > 1 else ""))
    return ergebnis


def benachrichtigungen_entfernen(titel):
    """Alle Claude-Benachrichtigungen mit diesem Titel aus dem Windows-Infocenter entfernen."""
    try:
        from winrt.windows.ui.notifications.management import UserNotificationListener
        listener = UserNotificationListener.current
        for nid, _, t, _ in chat_benachrichtigungen():
            if t == titel:
                try:
                    listener.remove_notification(nid)
                except Exception:
                    pass
    except Exception:
        pass


def _entities(t):
    return (t.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
             .replace("&apos;", "'").replace("&#39;", "'").replace("&amp;", "&"))


# ---------- Gesamtzustand ----------
class Zustand:
    """Führt alle Quellen zusammen und merkt sich, was gelesen ist."""

    def __init__(self):
        g = _json_lesen(GESEHEN, {})
        self.code_gesehen = g.get("code", {})      # Sitzungs-id -> Zeit
        self.chat_gesehen = g.get("chat", {})      # Titel -> Zeit
        self.chat_ab = g.get("chat_ab") or time.time()  # ältere Benachrichtigungen zählen nicht
        self._vorne_titel, self._vorne_seit = None, 0.0
        self.zuletzt_geprueft = 0.0
        self._speichern()

    def _speichern(self):
        _json_schreiben(GESEHEN, {"code": self.code_gesehen, "chat": self.chat_gesehen, "chat_ab": self.chat_ab})

    def _code_sitzungen(self):
        liste = []
        if SITZUNGEN.exists():
            for f in SITZUNGEN.glob("*.json"):
                d = _json_lesen(f, None)
                if d:
                    liste.append(d)
        return liste

    def als_gelesen(self, eintrag):
        jetzt = time.time()
        if eintrag["quelle"] == "code":
            self.code_gesehen[eintrag["schluessel"]] = jetzt
        else:
            self.chat_gesehen[eintrag["schluessel"]] = jetzt
        self._speichern()

    def alle_gelesen(self, eintraege):
        for e in eintraege:
            if e["art"] == "nachricht":
                self.als_gelesen(e)

    def abfragen(self):
        """Liefert (eintraege, striche). eintraege = offene Punkte, neueste/wichtigste zuerst."""
        jetzt = time.time()
        code = self._code_sitzungen()
        code_titel = {c.get("titel") for c in code if c.get("titel")}

        # Ansehen: eine Sitzung, die einige Sekunden vorne ist, gilt als gelesen.
        vorne = claude_vordergrund_titel()
        if vorne != self._vorne_titel:
            self._vorne_titel, self._vorne_seit = vorne, jetzt
        elif vorne and jetzt - self._vorne_seit >= ANSEHEN_SEKUNDEN:
            geaendert = False
            for c in code:
                if c.get("titel") == vorne and c.get("zustand") == "nachricht" \
                        and self.code_gesehen.get(c["id"], 0) < c.get("geaendert", 0):
                    self.code_gesehen[c["id"]] = jetzt
                    geaendert = True
            if self.chat_gesehen.get(vorne, 0) < jetzt - 30:
                self.chat_gesehen[vorne] = jetzt
                geaendert = True
            if geaendert:
                self._speichern()

        eintraege, striche = [], []
        for c in code:
            offen = c.get("zustand") == "entscheidung" or (
                c.get("zustand") == "nachricht" and self.code_gesehen.get(c["id"], 0) < c.get("geaendert", 0))
            if offen:
                eintraege.append({"quelle": "code", "schluessel": c["id"], "art": c["zustand"],
                                  "titel": c.get("titel") or pathlib.Path(c.get("ordner", "")).name or "Code-Sitzung",
                                  "text": c.get("text", ""), "zeit": c.get("geaendert", jetzt)})
            if offen or jetzt - c.get("geaendert", 0) < AKTIV_STUNDEN * 3600:
                striche.append(c["zustand"] if offen else "ruhig")

        chats = {}
        for nid, zeit, titel, text in chat_benachrichtigungen():
            if titel in code_titel or zeit < self.chat_ab or zeit <= self.chat_gesehen.get(titel, 0):
                continue
            if titel not in chats or zeit > chats[titel]["zeit"]:
                chats[titel] = {"quelle": "chat", "schluessel": titel, "art": "nachricht",
                                "titel": titel, "text": text, "zeit": zeit}
        for e in chats.values():
            eintraege.append(e)
            striche.append("nachricht")

        rang = {"entscheidung": 0, "nachricht": 1}
        eintraege.sort(key=lambda e: (rang.get(e["art"], 2), -e["zeit"]))
        striche.sort(key=lambda s: {"entscheidung": 0, "nachricht": 1}.get(s, 2))
        self.zuletzt_geprueft = jetzt
        return eintraege, striche[:8]
