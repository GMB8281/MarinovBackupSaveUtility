from PyQt6.QtWidgets import QWidget, QGraphicsOpacityEffect
from PyQt6.QtCore import (
    QPoint,
    QPropertyAnimation,
    QParallelAnimationGroup,
    QEasingCurve,
)


class AnimatedStack(QWidget):
    """
    Pilha de telas com transição deslizante (estilo console):

    - Navegação para frente: a tela nova entra pela direita,
      a atual sai para a esquerda.
    - Navegação para trás: o inverso.

    A tela que sai recebe um fade sutil durante o slide.
    """

    DURATION = 300

    def __init__(self, parent=None):
        super().__init__(parent)

        self._screens = []
        self._current = None

        self._group = None
        self._anim_old = None
        self._anim_new = None

    # ------------------------------------------------------------------ #
    # API                                                                #
    # ------------------------------------------------------------------ #

    def addWidget(self, widget):
        widget.setParent(self)
        widget.hide()
        self._screens.append(widget)

        if self._current is None:
            self._current = widget
            widget.setGeometry(self.rect())
            widget.show()

    def currentWidget(self):
        return self._current

    def show_screen(self, widget, back=False):
        if widget is self._current or widget not in self._screens:
            return

        # Se houver animação em andamento, conclui imediatamente.
        self._finish_animation()

        old = self._current
        new = widget

        w = self.width()
        h = self.height()

        if w <= 1 or h <= 1:
            # Ainda sem layout: troca simples.
            if old is not None:
                old.hide()
            new.setGeometry(0, 0, max(w, 0), max(h, 0))
            new.show()
            self._current = new
            return

        offset = -w if back else w

        new.setGeometry(offset, 0, w, h)
        new.show()
        new.raise_()

        # Fade sutil na tela que sai.
        effect = QGraphicsOpacityEffect(old)
        effect.setOpacity(1.0)
        old.setGraphicsEffect(effect)

        anim_old_pos = QPropertyAnimation(old, b"pos")
        anim_old_pos.setDuration(self.DURATION)
        anim_old_pos.setStartValue(QPoint(0, 0))
        anim_old_pos.setEndValue(QPoint(-offset, 0))
        anim_old_pos.setEasingCurve(QEasingCurve.Type.OutCubic)

        anim_old_fade = QPropertyAnimation(effect, b"opacity")
        anim_old_fade.setDuration(self.DURATION)
        anim_old_fade.setStartValue(1.0)
        anim_old_fade.setEndValue(0.35)
        anim_old_fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        anim_new_pos = QPropertyAnimation(new, b"pos")
        anim_new_pos.setDuration(self.DURATION)
        anim_new_pos.setStartValue(QPoint(offset, 0))
        anim_new_pos.setEndValue(QPoint(0, 0))
        anim_new_pos.setEasingCurve(QEasingCurve.Type.OutCubic)

        group = QParallelAnimationGroup(self)
        group.addAnimation(anim_old_pos)
        group.addAnimation(anim_old_fade)
        group.addAnimation(anim_new_pos)
        group.finished.connect(self._on_animation_finished)

        self._group = group
        self._anim_old = old
        self._anim_new = new
        self._current = new

        group.start()

    # ------------------------------------------------------------------ #
    # Interno                                                            #
    # ------------------------------------------------------------------ #

    def resizeEvent(self, event):
        for w in self._screens:
            if w is not self._anim_old and w is not self._anim_new:
                w.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    def _on_animation_finished(self):
        self._cleanup_animation()

    def _finish_animation(self):
        if self._group is None:
            return

        try:
            self._group.finished.disconnect(self._on_animation_finished)
        except TypeError:
            pass

        self._group.stop()
        self._cleanup_animation()

    def _cleanup_animation(self):
        if self._anim_old is not None:
            self._anim_old.setGraphicsEffect(None)  # destrói o efeito
            self._anim_old.hide()
            self._anim_old.move(0, 0)

        if self._anim_new is not None:
            self._anim_new.move(0, 0)

        if self._group is not None:
            self._group.deleteLater()

        self._group = None
        self._anim_old = None
        self._anim_new = None