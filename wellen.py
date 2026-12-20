"""Signalwelle: läuft bei einer neuen Meldung vom Statuspunkt der Leiste etwa 10 % über den Bildschirm.

Ein durchsichtiges Fenster über dem ganzen Bildschirm, das Klicks durchlässt und nur während der Welle sichtbar ist.
"""
import math, time
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient, QLinearGradient, QBrush
from PySide6.QtWidgets import QWidget

VARIANTEN = {  # Schlüssel: (Anzeigename, Dauer in s)
    "ringe": ("Ringe", 1.5),
    "sonar": ("Sonar", 1.7),
    "kante": ("Kantenlicht", 1.7),
    "druck": ("Druckwelle", 1.3),
}
REICHWEITE = 0.10   # Anteil der Bildschirmbreite
RICHTUNG = {"rechts": (-1, 0), "links": (1, 0), "oben": (0, 1), "unten": (0, -1)}
WINKEL = {"rechts": 180, "links": 0, "oben": 270, "unten": 90}   # Qt-Winkel zur Bildschirmmitte hin


def aus(u):
    return 1 - (1 - min(1.0, max(0.0, u))) ** 3


class Welle(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.takt = QTimer(self, timeout=self._schritt)
        self.takt.setInterval(16)
        self.t_fest = None   # nur für Bildtests

    def abspielen(self, variante, zentrum_global, rand, farbe, bildschirm):
        if variante not in VARIANTEN:
            return
        self.variante, self.rand, self.farbe = variante, rand, QColor(farbe)
        g = bildschirm.geometry()
        self.setGeometry(g)
        self.zentrum = QPointF(zentrum_global) - QPointF(g.topLeft())
        self.R = g.width() * REICHWEITE
        self.dauer = VARIANTEN[variante][1]
        self.start = time.time()
        self.show()
        self.raise_()
        self.takt.start()

    def _schritt(self):
        if time.time() - self.start >= self.dauer:
            self.takt.stop()
            self.hide()
        else:
            self.update()

    def _farbe(self, alpha):
        c = QColor(self.farbe)
        c.setAlphaF(max(0.0, min(1.0, alpha)))
        return c

    def paintEvent(self, _):
        t = self.t_fest if self.t_fest is not None else (time.time() - self.start) / self.dauer
        g = QPainter(self)
        g.setRenderHint(QPainter.Antialiasing)
        getattr(self, "_" + self.variante)(g, min(1.0, t))

    # --- Varianten ---
    def _blitz(self, g, t):
        """Kurzes Aufleuchten am Statuspunkt, gemeinsam für alle Varianten."""
        a = max(0.0, 1 - t * 4)
        if a <= 0:
            return
        grad = QRadialGradient(self.zentrum, 26)
        grad.setColorAt(0, self._farbe(0.55 * a))
        grad.setColorAt(1, self._farbe(0))
        g.setPen(Qt.NoPen)
        g.setBrush(QBrush(grad))
        g.drawEllipse(self.zentrum, 26, 26)

    def _ringe(self, g, t):
        """Drei feine Ringe, nacheinander, laufen nach außen und verblassen."""
        self._blitz(g, t)
        g.setBrush(Qt.NoBrush)
        for k in range(3):
            u = (t - k * 0.17) / 0.66
            if not 0 < u < 1:
                continue
            r = 12 + (self.R - 12) * aus(u)
            g.setPen(QPen(self._farbe(0.85 * (1 - u) ** 1.4), 2.2 - 1.2 * u))
            g.drawEllipse(self.zentrum, r, r)

    def _sonar(self, g, t):
        """Gerichtete Bögen zur Bildschirmmitte hin, wie ein Peilsignal."""
        self._blitz(g, t)
        g.setBrush(Qt.NoBrush)
        mitte = WINKEL[self.rand]
        spanne = 110
        for k in range(4):
            u = (t - k * 0.13) / 0.6
            if not 0 < u < 1:
                continue
            r = 18 + (self.R * 1.05 - 18) * aus(u)
            g.setPen(QPen(self._farbe(0.9 * (1 - u) ** 1.2), 3.2 - 2 * u, Qt.SolidLine, Qt.RoundCap))
            g.drawArc(QRectF(self.zentrum.x() - r, self.zentrum.y() - r, 2 * r, 2 * r),
                      int((mitte - spanne / 2) * 16), int(spanne * 16))

    def _kante(self, g, t):
        """Lichtband läuft am Bildschirmrand entlang, dazu ein weicher Schein nach innen."""
        self._blitz(g, t)
        dx, dy = RICHTUNG[self.rand]
        senkrecht = dx != 0
        laenge = self.R * 2.6 * aus(t / 0.7)
        tiefe = self.R * (0.25 + 0.75 * aus(t / 0.5))
        hell = math.sin(min(1.0, t) * math.pi) ** 0.8
        c, w, h = self.zentrum, self.width(), self.height()
        g.setPen(Qt.NoPen)
        # Schein nach innen: elliptischer Verlauf, an der Kante zentriert
        rand_punkt = QPointF(w if dx < 0 else (0 if dx > 0 else c.x()), h if dy < 0 else (0 if dy > 0 else c.y()))
        if senkrecht:
            rand_punkt.setY(c.y())
        grad = QRadialGradient(QPointF(0, 0), 1.0)
        grad.setColorAt(0, self._farbe(0.36 * hell))
        grad.setColorAt(0.55, self._farbe(0.12 * hell))
        grad.setColorAt(1, self._farbe(0))
        g.save()
        g.translate(rand_punkt)
        g.scale(tiefe, laenge) if senkrecht else g.scale(laenge, tiefe)
        g.setBrush(QBrush(grad))
        g.drawEllipse(QPointF(0, 0), 1.0, 1.0)
        g.restore()
        lang = QLinearGradient(QPointF(c.x(), c.y() - laenge) if senkrecht else QPointF(c.x() - laenge, c.y()),
                               QPointF(c.x(), c.y() + laenge) if senkrecht else QPointF(c.x() + laenge, c.y()))
        # helle Linie direkt an der Kante
        stift = QLinearGradient(lang.start(), lang.finalStop())
        stift.setColorAt(0, self._farbe(0))
        stift.setColorAt(0.5, self._farbe(0.95 * hell))
        stift.setColorAt(1, self._farbe(0))
        g.setPen(QPen(QBrush(stift), 3))
        if senkrecht:
            x = w - 1.5 if dx < 0 else 1.5
            g.drawLine(QPointF(x, c.y() - laenge), QPointF(x, c.y() + laenge))
        else:
            y = h - 1.5 if dy < 0 else 1.5
            g.drawLine(QPointF(c.x() - laenge, y), QPointF(c.x() + laenge, y))

    def _druck(self, g, t):
        """Ein breiter, weicher Lichtring wie eine Druckwelle."""
        self._blitz(g, t)
        g.setPen(Qt.NoPen)
        for k, staerke in ((0, 0.5), (0.22, 0.22)):
            u = (t - k) / (1 - k)
            if not 0 < u < 1:
                continue
            r = 20 + (self.R * 1.1 - 20) * aus(u)
            band = 0.22
            grad = QRadialGradient(self.zentrum, r)
            grad.setColorAt(0, self._farbe(0))
            grad.setColorAt(1 - band, self._farbe(0))
            grad.setColorAt(1 - band * 0.35, self._farbe(staerke * (1 - u) ** 1.3))
            grad.setColorAt(1, self._farbe(0))
            g.setBrush(QBrush(grad))
            g.drawEllipse(self.zentrum, r, r)
