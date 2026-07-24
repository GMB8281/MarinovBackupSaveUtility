import math

from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter, QRadialGradient, QLinearGradient, QColor


class AmbientBackground(QWidget):
    """
    Fundo ambiente estilo PS4: brilhos azuis suaves que "respiram"
    lentamente sobre o degradê base (aplicado via stylesheet).

    Puramente decorativo — não intercepta nenhum evento.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self._phase = 0.0

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(90)

    def _tick(self):
        self._phase += 0.010
        self.update()

    def paintEvent(self, event):
        w = self.width()
        h = self.height()

        if w <= 0 or h <= 0:
            return

        p = QPainter(self)

        breath_a = (math.sin(self._phase) + 1.0) / 2.0
        breath_b = (math.sin(self._phase * 0.8 + 2.4) + 1.0) / 2.0

        # Brilho superior (atrás do título).
        glow_top = QRadialGradient(w * 0.5, -h * 0.30, w * 0.95)
        glow_top.setColorAt(0.0, QColor(0, 112, 209, int(58 + 26 * breath_a)))
        glow_top.setColorAt(1.0, QColor(0, 112, 209, 0))
        p.fillRect(0, 0, w, h, glow_top)

        # Brilho no canto inferior direito, em contrafase.
        glow_corner = QRadialGradient(w * 1.08, h * 1.18, w * 0.85)
        glow_corner.setColorAt(0.0, QColor(0, 70, 160, int(44 + 30 * breath_b)))
        glow_corner.setColorAt(1.0, QColor(0, 70, 160, 0))
        p.fillRect(0, 0, w, h, glow_corner)

        # Faixa de luz diagonal bem sutil.
        band = QLinearGradient(0, 0, w, h)
        band.setColorAt(0.0, QColor(255, 255, 255, 0))
        band.setColorAt(0.5, QColor(140, 190, 255, int(8 + 7 * breath_a)))
        band.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.fillRect(0, 0, w, h, band)

        p.end()