"""Claude Pulse: Leiste am Bildschirmrand, die offene Claude-Nachrichten und -Entscheidungen zeigt.

Start: .venv\\Scripts\\pythonw.exe claude_pulse.pyw
Griff (Punkte) ziehen = an einen anderen Rand schieben; Klick = Liste auf/zu; Rechtsklick = Menü.
"""
import math, sys, time, json, threading, webbrowser
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF, QLockFile, QLocale, QObject, Signal
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QPainterPath, QCursor, QFontDatabase, QFontMetricsF, QGuiApplication
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMenu, QFrame)

import quellen
import wellen
import einrichtung
import aktualisierung

# ---------- Aussehen ----------
GRUND = QColor(17, 19, 23, 238)
KANTE = QColor("#343a43")
TEXT = QColor("#e6e8eb")
GEDAEMPFT = QColor("#8a9099")
RUHE = QColor("#6b7380")
LEER_STRICH = QColor("#3a4049")
FARBE = {"nachricht": QColor("#5cc8e0"), "entscheidung": QColor("#e8b04a"), "ruhig": QColor("#4a515b")}
LANG, BREIT = 264, 48          # Leistenmaß (logische Pixel; Windows-Skalierung rechnet Qt selbst um)
GRIFF = 36                     # Länge der Griffzone am Anfang der Leiste
MAX_STRICHE = 5
EINSTELLUNGEN = quellen.DATEN / "einstellungen.json"
VERSION = "0.1.2"

# ---------- Sprache (Systemsprache Deutsch → Deutsch, sonst Englisch) ----------
TEXTE = {
    "ruhig": ("RUHIG", "IDLE"), "nachricht": ("NACHRICHT", "MESSAGE"), "entscheidung": ("ENTSCHEIDUNG", "DECISION"),
    "jetzt": ("gerade eben", "just now"), "min": ("vor {} min", "{} min ago"), "std": ("vor {} h", "{} h ago"),
    "tage": ("vor {} Tagen", "{} days ago"),
    "alle_gelesen": ("Alle Nachrichten als gelesen", "Mark all messages as read"), "welle": ("Welle", "Wave"),
    "aus": ("Aus", "Off"), "vorschau_n": ("Vorschau Nachricht", "Preview message"),
    "vorschau_e": ("Vorschau Entscheidung", "Preview decision"), "oeffnen": ("Claude öffnen", "Open Claude"),
    "autostart": ("Mit Windows starten", "Start with Windows"),
    "hooks": ("Code-Sitzungen verfolgen (Hooks)", "Track Code sessions (hooks)"),
    "beenden": ("Claude Pulse beenden", "Quit Claude Pulse"),
    "update_suchen": ("Nach Updates suchen", "Check for updates"),
    "update_da": ("Update verfügbar: {}", "Update available: {}"),
    "u_suche": ("Suche nach Updates …", "Checking for updates …"),
    "u_keins": ("Keine Updates gefunden.", "No updates found."),
    "u_keins_text": ("Version {} ist aktuell.", "Version {} is up to date."),
    "u_gefunden": ("Update gefunden: {}", "Update found: {}"),
    "u_gefunden_text": ("Installiert ist {}. Claude Pulse lädt das Update ({}\u00a0MB) und startet danach neu.",
                        "Installed: {}. Claude Pulse downloads the update ({}\u00a0MB) and restarts."),
    "u_quelle_text": ("Installiert ist {}. Diese Fassung läuft aus dem Quellcode: bitte per git oder neuem Download aktualisieren.",
                      "Installed: {}. This copy runs from source: update via git or a new download."),
    "u_jetzt": ("Jetzt aktualisieren", "Update now"), "u_seite": ("Release-Seite öffnen", "Open release page"),
    "u_spaeter": ("Später", "Later"), "u_ok": ("OK", "OK"),
    "u_laden": ("Lade Update … {} %", "Downloading update … {} %"),
    "u_neustart": ("Update geladen. Claude Pulse startet neu …", "Update downloaded. Restarting Claude Pulse …"),
    "u_fehler": ("Update fehlgeschlagen.", "Update failed."),
    "entfernen": ("Hooks und Autostart entfernen, beenden", "Remove hooks and autostart, then quit"),
    "wartet": ("{} WARTET", "{} WAITING"), "neu": ("{} NEU", "{} NEW"), "nichts": ("NICHTS OFFEN", "ALL CLEAR"),
    "nichts_titel": ("Nichts offen.", "All clear."),
    "nichts_text": ("Keine Sitzung wartet auf dich.", "No session is waiting for you."),
    "alle_gelesen_kurz": ("ALLE GELESEN", "MARK ALL READ"), "geprueft": ("GEPRÜFT {}", "CHECKED {}"),
    "tip_oeffnen": ("Claude öffnen", "Open Claude"), "tip_gelesen": (" und als gelesen markieren", " and mark as read"),
    "ringe": ("Ringe", "Rings"), "sonar": ("Sonar", "Sonar"), "kante": ("Kantenlicht", "Edge light"),
    "druck": ("Druckwelle", "Shockwave"),
}
DEUTSCH = QLocale.system().language() == QLocale.German


def tr(schluessel, *werte):
    return TEXTE[schluessel][0 if DEUTSCH else 1].format(*werte)


def einstellungen_lesen():
    return quellen._json_lesen(EINSTELLUNGEN, {})


def einstellungen_aendern(**neu):
    e = einstellungen_lesen()
    e.update(neu)
    quellen._json_schreiben(EINSTELLUNGEN, e)


def schrift(familien, groesse, gewicht=QFont.Normal, abstand=0.0):
    vorhanden = set(QFontDatabase.families())
    name = next((f for f in familien if f in vorhanden), familien[-1])
    f = QFont(name)
    f.setPixelSize(groesse)
    f.setWeight(gewicht)
    if abstand:
        f.setLetterSpacing(QFont.PercentageSpacing, 100 + abstand)
    return f


MONO = ["JetBrains Mono", "Cascadia Mono", "Consolas"]
SANS = ["Inter", "Segoe UI Variable Text", "Segoe UI"]


def zeit_text(t):
    d = max(0, time.time() - t)
    if d < 60:
        return tr("jetzt")
    if d < 3600:
        return tr("min", int(d // 60))
    if d < 86400:
        return tr("std", int(d // 3600))
    return tr("tage", int(d // 86400))


# ---------- Leiste ----------
class Leiste(QWidget):
    def __init__(self, zustand):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.zustand = zustand
        self.eintraege, self.striche = [], []
        self.ziehen = False
        self.druck_pos = None
        self.tafel = Tafel(self)
        e = einstellungen_lesen()
        self.rand = e.get("rand", "rechts")
        self.anteil = e.get("anteil", 0.35)
        self.bildschirm_name = e.get("bildschirm")
        self.welle_variante = e.get("welle", "ringe")
        self.welle = wellen.Welle()
        self.bekannt = None   # Meldungen beim letzten Abfragen; None = erster Durchlauf, noch keine Welle
        self.platzieren()

        self.daten_takt = QTimer(self, timeout=self.aktualisieren)
        self.daten_takt.start(1500)
        self.update_info = None          # vom stillen Hintergrund-Check gefundenes Update
        self.update_dialog = UpdateDialog(self)
        self.update_takt = QTimer(self, timeout=self.update_still_pruefen)
        self.update_takt.start(24 * 3600 * 1000)
        QTimer.singleShot(15000, self.update_still_pruefen)
        self.puls_takt = QTimer(self, timeout=self.update)
        self.puls_takt.setInterval(33)
        self.aktualisieren()

    # --- Lage ---
    @property
    def senkrecht(self):
        return self.rand in ("links", "rechts")

    def bildschirm(self):
        for s in QGuiApplication.screens():
            if s.name() == self.bildschirm_name:
                return s
        return QGuiApplication.primaryScreen()

    def platzieren(self):
        g = self.bildschirm().availableGeometry()
        if self.senkrecht:
            w, h = BREIT, LANG
            y = g.top() + round(self.anteil * (g.height() - h))
            x = g.right() - w + 1 if self.rand == "rechts" else g.left()
        else:
            w, h = LANG, BREIT
            x = g.left() + round(self.anteil * (g.width() - w))
            y = g.top() if self.rand == "oben" else g.bottom() - h + 1
        self.setGeometry(x, y, w, h)
        self.update()
        if self.tafel.isVisible():
            self.tafel.platzieren()

    def speichern(self):
        einstellungen_aendern(rand=self.rand, anteil=self.anteil, bildschirm=self.bildschirm_name,
                              welle=self.welle_variante)

    def an_rand_ziehen(self, punkt):
        s = QGuiApplication.screenAt(punkt) or QGuiApplication.primaryScreen()
        g = s.availableGeometry()
        abst = {"links": punkt.x() - g.left(), "rechts": g.right() - punkt.x(),
                "oben": punkt.y() - g.top(), "unten": g.bottom() - punkt.y()}
        self.rand = min(abst, key=abst.get)
        self.bildschirm_name = s.name()
        if self.senkrecht:
            mitte = punkt.y() - GRIFF / 2 + LANG / 2
            self.anteil = (mitte - LANG / 2 - g.top()) / max(1, g.height() - LANG)
        else:
            mitte = punkt.x() - GRIFF / 2 + LANG / 2
            self.anteil = (mitte - LANG / 2 - g.left()) / max(1, g.width() - LANG)
        self.anteil = min(1.0, max(0.0, self.anteil))
        self.platzieren()

    # --- Daten ---
    def aktualisieren(self):
        self.eintraege, self.striche = self.zustand.abfragen()
        schluessel = {(e["quelle"], e["schluessel"], e["art"], int(e["zeit"])) for e in self.eintraege}
        if self.bekannt is not None:
            neu = [e for e in self.eintraege
                   if (e["quelle"], e["schluessel"], e["art"], int(e["zeit"])) not in self.bekannt]
            if neu:
                self.welle_zeigen("entscheidung" if any(e["art"] == "entscheidung" for e in neu) else "nachricht")
        self.bekannt = schluessel
        aktiv = bool(self.eintraege)
        if aktiv and not self.puls_takt.isActive():
            self.puls_takt.start()
        elif not aktiv and self.puls_takt.isActive():
            self.puls_takt.stop()
        self.update()
        if self.tafel.isVisible():
            self.tafel.fuellen()

    def gesamt(self):
        if any(e["art"] == "entscheidung" for e in self.eintraege):
            return "entscheidung"
        return "nachricht" if self.eintraege else "leer"

    # --- Maus ---
    def im_griff(self, pos):
        return (pos.y() if self.senkrecht else pos.x()) < GRIFF

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.druck_pos = ev.position()
            self.ziehen = self.im_griff(ev.position())
        elif ev.button() == Qt.RightButton:
            self.menue(ev.globalPosition().toPoint())

    def mouseMoveEvent(self, ev):
        self.setCursor(Qt.SizeAllCursor if (self.ziehen or self.im_griff(ev.position())) else Qt.PointingHandCursor)
        if self.ziehen:
            self.an_rand_ziehen(ev.globalPosition().toPoint())

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        if self.ziehen:
            self.ziehen = False
            self.speichern()
        elif self.druck_pos is not None:
            if self.tafel.isVisible():
                self.tafel.hide()
            elif time.time() - self.tafel.geschlossen_um > 0.25:
                self.tafel.zeigen()
        self.druck_pos = None

    def welle_zeigen(self, art):
        if self.welle_variante not in wellen.VARIANTEN:
            return
        zentrum = self.mapToGlobal(self.p(62).toPoint())
        self.welle.abspielen(self.welle_variante, zentrum, self.rand, FARBE[art], self.screen())

    def welle_waehlen(self, variante):
        self.welle_variante = variante
        self.speichern()
        self.welle_zeigen("nachricht")

    def menue(self, punkt):
        m = QMenu(self)
        m.setStyleSheet(Tafel.MENUE_STIL)
        m.addAction(tr("alle_gelesen"), self.alle_gelesen)
        wm = m.addMenu(tr("welle"))
        wm.setStyleSheet(Tafel.MENUE_STIL)
        for schl in wellen.VARIANTEN:
            a = wm.addAction(tr(schl), lambda s=schl: self.welle_waehlen(s))
            a.setCheckable(True)
            a.setChecked(schl == self.welle_variante)
        a = wm.addAction(tr("aus"), lambda: self.welle_waehlen("aus"))
        a.setCheckable(True)
        a.setChecked(self.welle_variante == "aus")
        wm.addSeparator()
        wm.addAction(tr("vorschau_n"), lambda: self.welle_zeigen("nachricht"))
        wm.addAction(tr("vorschau_e"), lambda: self.welle_zeigen("entscheidung"))
        m.addAction(tr("oeffnen"), quellen.claude_nach_vorne)
        bekannt = self.update_info["version"] if self.update_info else None
        m.addAction(tr("update_da", bekannt) if bekannt else tr("update_suchen"), self.update_dialog.zeigen)
        m.addSeparator()
        a = m.addAction(tr("autostart"), self.autostart_umschalten)
        a.setCheckable(True)
        a.setChecked(einrichtung.autostart_aktiv())
        a = m.addAction(tr("hooks"), self.hooks_umschalten)
        a.setCheckable(True)
        a.setChecked(einrichtung.hooks_aktiv())
        m.addSeparator()
        m.addAction(tr("beenden"), QApplication.quit)
        m.addAction(tr("entfernen"), self.entfernen)
        m.exec(punkt)

    def autostart_umschalten(self):
        an = not einrichtung.autostart_aktiv()
        einrichtung.autostart_setzen(an)
        einstellungen_aendern(autostart=an)

    def hooks_umschalten(self):
        an = not einrichtung.hooks_aktiv()
        einrichtung.hooks_eintragen() if an else einrichtung.hooks_austragen()
        einstellungen_aendern(hooks=an)

    def entfernen(self):
        """Für Deinstallation: alles austragen, was Claude Pulse außerhalb seines Ordners eingetragen hat."""
        einrichtung.hooks_austragen()
        einrichtung.autostart_setzen(False)
        einstellungen_aendern(hooks=False, autostart=False)
        QApplication.quit()

    def update_still_pruefen(self):
        """Ohne Fenster prüfen; ein Fund erscheint nur als Menütext."""
        self.update_dialog.im_hintergrund(lambda info: setattr(self, "update_info", info))

    def alle_gelesen(self):
        for e in self.eintraege:
            if e["art"] == "nachricht":
                quellen.benachrichtigungen_entfernen(e["titel"])
        self.zustand.alle_gelesen(self.eintraege)
        self.aktualisieren()

    # --- Zeichnen ---
    def p(self, u, v=None):
        """Punkt aus Leisten-Koordinaten: u entlang der Leiste, v quer (Mitte = BREIT/2)."""
        v = BREIT / 2 if v is None else v
        return QPointF(v, u) if self.senkrecht else QPointF(u, v)

    def paintEvent(self, _):
        g = QPainter(self)
        g.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        ueber = 14  # Rand-Seite über das Fenster hinaus verlängern → dort eckig, innen rund
        r = {"rechts": QRectF(0.5, 0.5, w + ueber, h - 1), "links": QRectF(-ueber, 0.5, w + ueber - 0.5, h - 1),
             "oben": QRectF(0.5, -ueber, w - 1, h + ueber - 0.5), "unten": QRectF(0.5, 0.5, w - 1, h + ueber)}[self.rand]
        pfad = QPainterPath()
        pfad.addRoundedRect(r, 10, 10)
        g.fillPath(pfad, GRUND)
        g.setPen(QPen(KANTE, 1))
        g.drawPath(pfad)

        art = self.gesamt()
        farbe = FARBE.get(art, RUHE)
        phase = (time.time() % 1.8) / 1.8

        # Griff: 2 × 3 Punkte
        g.setPen(Qt.NoPen)
        g.setBrush(QColor("#5a616b"))
        for i in range(3):
            for j in (-1, 1):
                g.drawEllipse(self.p(12 + i * 5.5, BREIT / 2 + j * 3), 1.4, 1.4)
        g.setPen(QPen(QColor("#2b3038"), 1))
        a, b = self.p(GRIFF - 4, 14), self.p(GRIFF - 4, BREIT - 14)
        g.drawLine(a, b)

        # Statusring
        mitte = self.p(62)
        g.setBrush(Qt.NoBrush)
        g.setPen(QPen(LEER_STRICH, 1))
        g.drawEllipse(mitte, 11, 11)
        if art != "leer":
            c = QColor(farbe)
            c.setAlphaF(0.55 * (1 - phase))
            g.setPen(QPen(c, 1))
            rr = 11 * (1 + 1.1 * phase)
            g.drawEllipse(mitte, rr, rr)
            puls = 0.5 + 0.5 * math.cos(phase * 2 * math.pi)
            punkt = QColor(farbe)
            punkt.setAlphaF(0.45 + 0.55 * puls)
            g.setPen(Qt.NoPen)
            g.setBrush(punkt)
            rp = 4 * (0.82 + 0.18 * puls)
            g.drawEllipse(mitte, rp, rp)
        else:
            g.setPen(Qt.NoPen)
            g.setBrush(RUHE)
            g.drawEllipse(mitte, 4, 4)

        # Zahl
        g.setFont(schrift(MONO, 18, QFont.Medium))
        g.setPen(TEXT if art != "leer" else RUHE)
        zm = self.p(98)
        g.drawText(QRectF(zm.x() - 24, zm.y() - 12, 48, 24), Qt.AlignCenter, f"{min(len(self.eintraege), 99):02d}")

        # Striche (eine je Sitzung)
        striche = self.striche[:MAX_STRICHE] or ["leer"] * 3
        ende = LANG - 14
        g.setPen(Qt.NoPen)
        for i, s in enumerate(reversed(striche)):
            u = ende - i * 6 - 3
            g.setBrush(FARBE.get(s, LEER_STRICH) if s != "ruhig" else QColor("#4a515b"))
            if s == "leer":
                g.setBrush(LEER_STRICH)
            m = self.p(u + 1.5)
            rect = QRectF(m.x() - 8, m.y() - 1.5, 16, 3) if self.senkrecht else QRectF(m.x() - 1.5, m.y() - 8, 3, 16)
            g.drawRoundedRect(rect, 1, 1)
        strich_anfang = ende - len(striche) * 6

        # Wort
        wort = tr({"leer": "ruhig"}.get(art, art))
        f = schrift(MONO, 11, QFont.Normal, 18)
        g.setFont(f)
        g.setPen(farbe if art != "leer" else GEDAEMPFT)
        lm = self.p((114 + strich_anfang) / 2)
        breite = QFontMetricsF(f).horizontalAdvance(wort) + 4
        g.save()
        g.translate(lm)
        if self.senkrecht:
            g.rotate(-90)
        g.drawText(QRectF(-breite / 2, -8, breite, 16), Qt.AlignCenter, wort)
        g.restore()


# ---------- Ausgeklappte Liste ----------
class Bote(QObject):
    """Bringt Ergebnisse aus dem Download-Faden sicher in den Qt-Hauptfaden."""
    fertig = Signal(object)
    fortschritt = Signal(float)


class UpdateDialog(QWidget):
    """Kleines Fenster im Stil der Liste: Update suchen, melden, laden, neu starten."""

    def __init__(self, leiste):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.leiste = leiste
        self.info = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(Tafel.STIL + """
            QPushButton#haupt { background: #e6e8eb; color: #121418; border: none; border-radius: 6px; padding: 0 16px; }
            QPushButton#neben { background: transparent; color: #c4c9d0; border: 1px solid #343a43; border-radius: 6px; padding: 0 16px; }
            QPushButton#neben:hover { border-color: #5a616b; color: #e6e8eb; }""")
        self.setFixedWidth(360)
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        rahmen = QFrame(objectName="rahmen")
        aussen.addWidget(rahmen)
        l = self.rahmen_layout = QVBoxLayout(rahmen)
        l.setContentsMargins(18, 14, 18, 16)
        l.setSpacing(8)
        self.kopf = QLabel(f"CLAUDE PULSE · {VERSION}", objectName="kopf")
        self.kopf.setFont(schrift(MONO, 11, QFont.Normal, 10))
        self.titel = QLabel()
        self.titel.setFont(schrift(SANS, 15, QFont.Medium))
        self.text = QLabel()
        self.text.setFont(schrift(SANS, 13))
        self.text.setWordWrap(True)
        self.text.setStyleSheet("color: #8a9099;")
        l.addWidget(self.kopf)
        l.addSpacing(4)
        l.addWidget(self.titel)
        l.addWidget(self.text)
        l.addSpacing(6)
        knoepfe = QHBoxLayout()
        knoepfe.addStretch()
        self.neben = QPushButton(objectName="neben")
        self.haupt = QPushButton(objectName="haupt")
        for k in (self.neben, self.haupt):
            k.setMinimumHeight(36)
            k.setFont(schrift(SANS, 13, QFont.Medium))
            k.setCursor(Qt.PointingHandCursor)
            knoepfe.addWidget(k)
        l.addLayout(knoepfe)
        self.neben.clicked.connect(self.hide)
        self.haupt.clicked.connect(self._haupt_klick)
        self.bote = Bote()
        self.bote.fertig.connect(lambda f: f())
        self.bote.fortschritt.connect(lambda a: self.titel.setText(tr("u_laden", int(a * 100))))

    def _zustand(self, titel, text="", haupt=None, neben=None):
        self.titel.setText(titel)
        self.text.setText(text)
        self.text.setVisible(bool(text))
        self.haupt.setVisible(bool(haupt))
        self.neben.setVisible(bool(neben))
        if haupt:
            self.haupt.setText(haupt)
        if neben:
            self.neben.setText(neben)
        for lay in (self.rahmen_layout, self.layout()):
            lay.invalidate()
            lay.activate()
        self.resize(self.width(), self.layout().sizeHint().height())
        g = self.leiste.bildschirm().availableGeometry()
        self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _im_faden(self, arbeit, danach):
        def lauf():
            try:
                ergebnis = arbeit()
                self.bote.fertig.emit(lambda: danach(ergebnis, None))
            except Exception as fehler:
                self.bote.fertig.emit(lambda: danach(None, fehler))
        threading.Thread(target=lauf, daemon=True).start()

    def im_hintergrund(self, rueckgabe):
        self._im_faden(lambda: aktualisierung.suchen(VERSION), lambda info, fehler: rueckgabe(info) if not fehler else None)

    def zeigen(self):
        self.modus = "warten"
        self._zustand(tr("u_suche"))
        self.show()
        self.raise_()
        self._im_faden(lambda: aktualisierung.suchen(VERSION), self._gefunden)

    def _gefunden(self, info, fehler):
        self.info = info
        self.leiste.update_info = info
        if fehler:
            self.modus = "zu"
            self._zustand(tr("u_fehler"), str(fehler), haupt=tr("u_ok"))
        elif not info:
            self.modus = "zu"
            self._zustand(tr("u_keins"), tr("u_keins_text", VERSION), haupt=tr("u_ok"))
        elif aktualisierung.GEBAUT and info["url"]:
            self.modus = "laden"
            mb = max(1, round(info["groesse"] / 1e6))
            self._zustand(tr("u_gefunden", info["version"]), tr("u_gefunden_text", VERSION, mb),
                          haupt=tr("u_jetzt"), neben=tr("u_spaeter"))
        else:
            self.modus = "seite"
            self._zustand(tr("u_gefunden", info["version"]), tr("u_quelle_text", VERSION),
                          haupt=tr("u_seite"), neben=tr("u_spaeter"))

    def _haupt_klick(self):
        if self.modus == "seite":
            webbrowser.open(self.info["seite"])
            self.hide()
        elif self.modus == "laden":
            self.modus = "warten"
            self._zustand(tr("u_laden", 0))
            self._im_faden(lambda: aktualisierung.laden(self.info, self.bote.fortschritt.emit), self._geladen)
        else:
            self.hide()

    def _geladen(self, neu, fehler):
        if fehler:
            self.modus = "zu"
            self._zustand(tr("u_fehler"), str(fehler), haupt=tr("u_ok"))
            return
        self._zustand(tr("u_neustart"))
        aktualisierung.anwenden(neu)
        QTimer.singleShot(800, QApplication.quit)


class Tafel(QWidget):
    STIL = """
        #rahmen { background: rgba(17,19,23,242); border: 1px solid #343a43; border-radius: 10px; }
        QLabel { color: #e6e8eb; background: transparent; }
        #kopf, #fuss { color: #8a9099; }
        #trenner { background: #2b3038; max-height: 1px; min-height: 1px; }
        QPushButton#oeffnen { background: transparent; border: 1px solid #343a43; border-radius: 6px; color: #c4c9d0; }
        QPushButton#oeffnen:hover { border-color: #5a616b; color: #e6e8eb; }
        QPushButton#leise { background: transparent; border: none; color: #8a9099; padding: 0; }
        QPushButton#leise:hover { color: #e6e8eb; }
    """
    MENUE_STIL = """
        QMenu { background: #15171b; color: #e6e8eb; border: 1px solid #343a43; padding: 4px; }
        QMenu::item { padding: 7px 18px; border-radius: 4px; }
        QMenu::item:selected { background: #262a31; }
        QMenu::separator { height: 1px; background: #2b3038; margin: 4px 6px; }
    """

    def __init__(self, leiste):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Popup)
        self.leiste = leiste
        self.geschlossen_um = 0.0
        self.signatur = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(self.STIL)
        self.setFixedWidth(340)
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        self.rahmen = QFrame(objectName="rahmen")
        aussen.addWidget(self.rahmen)
        self.inhalt = QVBoxLayout(self.rahmen)
        self.inhalt.setContentsMargins(0, 0, 0, 0)
        self.inhalt.setSpacing(0)

    def hideEvent(self, ev):
        self.geschlossen_um = time.time()
        super().hideEvent(ev)

    def zeigen(self):
        self.signatur = None
        self.fuellen()
        self.show()
        self.platzieren()

    def platzieren(self):
        self.adjustSize()
        l = self.leiste.geometry()
        g = self.leiste.bildschirm().availableGeometry()
        w, h, abstand = self.width(), self.height(), 12
        rand = self.leiste.rand
        if rand == "rechts":
            x, y = l.left() - abstand - w, l.top()
        elif rand == "links":
            x, y = l.right() + abstand, l.top()
        elif rand == "oben":
            x, y = l.left(), l.bottom() + abstand
        else:
            x, y = l.left(), l.top() - abstand - h
        x = min(max(x, g.left() + 4), g.right() - w - 4)
        y = min(max(y, g.top() + 4), g.bottom() - h - 4)
        self.move(x, y)

    def _leeren(self):
        while self.inhalt.count():
            el = self.inhalt.takeAt(0)
            if el.widget():
                el.widget().deleteLater()

    def _trenner(self):
        t = QFrame(objectName="trenner")
        self.inhalt.addWidget(t)

    def fuellen(self):
        ee = self.leiste.eintraege
        sig = json.dumps([(e["schluessel"], e["art"], int(e["zeit"]) // 60) for e in ee]) + str(int(time.time()) // 60)
        if sig == self.signatur:
            self._fuss_zeit()
            return
        self.signatur = sig
        self._leeren()
        mono11 = schrift(MONO, 11, QFont.Normal, 10)

        kopf = QWidget()
        kl = QHBoxLayout(kopf)
        kl.setContentsMargins(16, 13, 16, 13)
        links = QLabel("CLAUDE", objectName="kopf")
        links.setFont(mono11)
        n_ent = sum(e["art"] == "entscheidung" for e in ee)
        if n_ent:
            rechts_text, farbe = tr("wartet", n_ent), "#e8b04a"
        elif ee:
            rechts_text, farbe = tr("neu", len(ee)), "#5cc8e0"
        else:
            rechts_text, farbe = tr("nichts"), "#8a9099"
        rechts = QLabel(rechts_text)
        rechts.setFont(mono11)
        rechts.setStyleSheet(f"color: {farbe};")
        kl.addWidget(links)
        kl.addStretch()
        kl.addWidget(rechts)
        self.inhalt.addWidget(kopf)
        self._trenner()

        if not ee:
            leer = QWidget()
            ll = QVBoxLayout(leer)
            ll.setContentsMargins(16, 24, 16, 22)
            ll.setSpacing(5)
            a = QLabel(tr("nichts_titel"))
            a.setFont(schrift(SANS, 15, QFont.Medium))
            b = QLabel(tr("nichts_text"))
            b.setFont(schrift(SANS, 13))
            b.setStyleSheet("color: #8a9099;")
            ll.addWidget(a)
            ll.addWidget(b)
            self.inhalt.addWidget(leer)
        for e in ee[:12]:
            self.inhalt.addWidget(self._zeile(e, mono11))
        self._trenner()

        fuss = QWidget()
        fl = QHBoxLayout(fuss)
        fl.setContentsMargins(16, 6, 10, 6)
        self.fuss_label = QLabel(objectName="fuss")
        self.fuss_label.setFont(mono11)
        fl.addWidget(self.fuss_label)
        fl.addStretch()
        if any(e["art"] == "nachricht" for e in ee):
            alle = QPushButton(tr("alle_gelesen_kurz"), objectName="leise")
            alle.setFont(mono11)
            alle.setCursor(Qt.PointingHandCursor)
            alle.setMinimumHeight(32)
            alle.clicked.connect(self.leiste.alle_gelesen)
            fl.addWidget(alle)
        self.inhalt.addWidget(fuss)
        self._fuss_zeit()
        if self.isVisible():
            self.platzieren()

    def _fuss_zeit(self):
        t = time.strftime("%H:%M:%S", time.localtime(self.leiste.zustand.zuletzt_geprueft or time.time()))
        self.fuss_label.setText(tr("geprueft", t))

    def _zeile(self, e, mono11):
        farbe = "#e8b04a" if e["art"] == "entscheidung" else "#5cc8e0"
        z = QWidget()
        zl = QHBoxLayout(z)
        zl.setContentsMargins(16, 10, 12, 10)
        zl.setSpacing(12)
        punkt = QLabel()
        punkt.setFixedSize(8, 8)
        punkt.setStyleSheet(f"background: {farbe}; border-radius: 4px;")
        zl.addWidget(punkt, 0, Qt.AlignVCenter)
        mitte = QVBoxLayout()
        mitte.setSpacing(3)
        titel = QLabel()
        titel.setFont(schrift(SANS, 13, QFont.Medium))
        fm = titel.fontMetrics()
        titel.setText(fm.elidedText(e["titel"], Qt.ElideRight, 230))
        titel.setToolTip(e["titel"] + (f"\n{e['text']}" if e["text"] else ""))
        art = tr(e["art"])
        quelle = "CODE" if e["quelle"] == "code" else "CHAT"
        meta = QLabel(f"<span style='color:{farbe}'>{art}</span>"
                      f"<span style='color:#8a9099'> · {quelle} · {zeit_text(e['zeit'])}</span>")
        meta.setFont(mono11)
        mitte.addWidget(titel)
        mitte.addWidget(meta)
        zl.addLayout(mitte, 1)
        knopf = QPushButton("›", objectName="oeffnen")
        knopf.setFixedSize(36, 36)
        knopf.setFont(schrift(SANS, 18))
        knopf.setCursor(Qt.PointingHandCursor)
        knopf.setToolTip(tr("tip_oeffnen") + (tr("tip_gelesen") if e["art"] == "nachricht" else ""))
        knopf.clicked.connect(lambda _=False, e=e: self.oeffnen(e))
        zl.addWidget(knopf, 0, Qt.AlignVCenter)
        return z

    def oeffnen(self, e):
        if e["art"] == "nachricht":
            self.leiste.zustand.als_gelesen(e)
        quellen.benachrichtigungen_entfernen(e["titel"])
        self.hide()
        quellen.claude_nach_vorne()
        self.leiste.aktualisieren()


def einrichten():
    """Erster Start: Hooks und Autostart eintragen. Danach: Pfade nachziehen, falls der Ordner verschoben wurde."""
    e = einstellungen_lesen()
    try:
        if e.get("hooks", True) and not einrichtung.hooks_aktiv():
            einrichtung.hooks_eintragen()
        if e.get("autostart", True) and not einrichtung.autostart_aktiv():
            einrichtung.autostart_setzen(True)
        einstellungen_aendern(hooks=e.get("hooks", True), autostart=e.get("autostart", True))
    except Exception:
        pass


def main():
    quellen.DATEN.mkdir(parents=True, exist_ok=True)
    sperre = QLockFile(str(quellen.DATEN / "claude-pulse.lock"))
    if not sperre.tryLock(100):
        return  # läuft schon
    app = QApplication(sys.argv)
    app.setApplicationName("Claude Pulse")
    app.setQuitOnLastWindowClosed(False)
    einrichten()
    leiste = Leiste(quellen.Zustand())
    leiste.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
