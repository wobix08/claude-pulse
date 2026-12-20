"""Claude Pulse – Update über GitHub-Releases (öffentliches Repo wobix08/claude-pulse).

Ablauf in der exe: neueste Version abfragen → ZIP laden und entpacken → kleines Skript ersetzt nach dem Beenden
die Dateien im Programmordner und startet Claude Pulse neu. In der Quellfassung (Python) wird nur die
Release-Seite geöffnet; dort aktualisiert man per git oder neuem Download.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile

REPO = "wobix08/claude-pulse"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
SEITE = f"https://github.com/{REPO}/releases/latest"
GEBAUT = getattr(sys, "frozen", False)
PROGRAMMORDNER = pathlib.Path(sys.executable).resolve().parent if GEBAUT else pathlib.Path(__file__).resolve().parent
ARBEIT = pathlib.Path(tempfile.gettempdir()) / "claude-pulse-update"


def _version(text):
    return tuple(int(z) for z in re.findall(r"\d+", text)[:3]) or (0,)


def _anfrage(url):
    return urllib.request.Request(url, headers={"User-Agent": "ClaudePulse-Updater",
                                                "Accept": "application/vnd.github+json"})


def suchen(aktuell):
    """Liefert None (aktuell) oder {"version", "url", "groesse", "seite"} für ein neueres Release."""
    with urllib.request.urlopen(_anfrage(API), timeout=15) as r:
        daten = json.load(r)
    neu = daten.get("tag_name", "").lstrip("v")
    if _version(neu) <= _version(aktuell):
        return None
    paket = next((a for a in daten.get("assets", []) if a["name"].lower().endswith("win64.zip")), None)
    return {"version": neu, "seite": daten.get("html_url", SEITE),
            "url": paket["browser_download_url"] if paket else None,
            "groesse": paket["size"] if paket else 0}


def laden(info, fortschritt=lambda anteil: None):
    """ZIP herunterladen und entpacken. Liefert den Ordner mit den neuen Programmdateien."""
    if ARBEIT.exists():
        shutil.rmtree(ARBEIT, ignore_errors=True)
    ARBEIT.mkdir(parents=True)
    zip_pfad = ARBEIT / "update.zip"
    with urllib.request.urlopen(_anfrage(info["url"]), timeout=30) as r, open(zip_pfad, "wb") as f:
        gesamt = int(r.headers.get("Content-Length") or info.get("groesse") or 0)
        geladen = 0
        while block := r.read(256 * 1024):
            f.write(block)
            geladen += len(block)
            if gesamt:
                fortschritt(geladen / gesamt)
    with zipfile.ZipFile(zip_pfad) as z:
        z.extractall(ARBEIT / "neu")
    neu = ARBEIT / "neu" / "ClaudePulse"
    if not (neu / "ClaudePulse.exe").exists():
        raise RuntimeError("ClaudePulse.exe fehlt im Update-Paket")
    return neu


def anwenden(neu, ziel=PROGRAMMORDNER, neu_starten=True):
    """Hilfsskript starten, das nach Ende dieses Prozesses die Dateien ersetzt und neu startet.
    Kopiert nur über (/E), löscht im Programmordner nichts außer veralteten Dateien in _internal."""
    pid = os.getpid()
    zeilen = [
        "@echo off",
        ":warten",
        f'tasklist /fi "PID eq {pid}" | find "{pid}" >nul && (timeout /t 1 /nobreak >nul & goto warten)',
        f'robocopy "{neu}\\_internal" "{ziel}\\_internal" /MIR /R:5 /W:1 /NFL /NDL /NJH /NJS >nul',
        f'robocopy "{neu}" "{ziel}" /E /XD "{neu}\\_internal" /R:5 /W:1 /NFL /NDL /NJH /NJS >nul',
    ]
    if neu_starten:
        zeilen.append(f'start "" "{ziel}\\ClaudePulse.exe"')
    zeilen.append(f'(goto) 2>nul & rd /s /q "{ARBEIT}"')
    skript = ARBEIT / "update.cmd"
    skript.write_text("\r\n".join(zeilen) + "\r\n", encoding="mbcs")
    # Vom eigenen Prozess lösen, sonst endet das Skript mit Claude Pulse (Job-Objekte beenden Kinder mit).
    grund = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(["cmd", "/c", str(skript)], cwd=str(ARBEIT.parent),
                         creationflags=grund | subprocess.CREATE_BREAKAWAY_FROM_JOB, close_fds=True)
    except OSError:  # Job erlaubt kein Ablösen
        subprocess.Popen(["cmd", "/c", str(skript)], cwd=str(ARBEIT.parent), creationflags=grund, close_fds=True)
