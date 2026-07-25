from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QSizePolicy,
    QGraphicsOpacityEffect,
)
from PyQt6.QtCore import (
    Qt,
    QTimer,
    QPoint,
    QEvent,
    QPropertyAnimation,
    QParallelAnimationGroup,
    QEasingCurve,
)

from .widgets import Button, find_button_in_direction

PANEL_HEIGHT = 540


class KeyboardOverlay(QWidget):
    """
    Teclado virtual estilo PlayStation: um painel que sobe por baixo da
    tela atual (que continua visível, escurecida por um véu).

    - Coluna lateral com OK / Cancelar (como no PS4).
    - Cursor piscando no campo de texto.
    - Navegação geométrica por setas (funciona com controle e teclado).
    - Digitação física continua funcionando.
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._on_accept = None
        self._on_cancel = None
        self._text = ""
        self._shift = False
        self._cursor_visible = True
        self._group = None
        self._open = False
        self._panel_h = PANEL_HEIGHT

        self.hide()

        # ------------------- véu semi-transparente ------------------- #
        self.veil = QWidget(self)
        self.veil.setObjectName("kbVeil")

        self._veil_effect = QGraphicsOpacityEffect(self.veil)
        self._veil_effect.setOpacity(0.0)
        self.veil.setGraphicsEffect(self._veil_effect)

        # ------------------------- painel ---------------------------- #
        self.panel = QWidget(self)
        self.panel.setObjectName("kbPanel")

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(44, 20, 44, 26)
        panel_layout.setSpacing(12)

        self.kb_title = QLabel("")
        self.kb_title.setObjectName("kbTitle")

        self.display = QLabel("")
        self.display.setObjectName("kbDisplay")
        self.display.setAlignment(
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        )
        self.display.setMinimumHeight(78)

        body = QHBoxLayout()
        body.setSpacing(22)

        # ------------------------- teclas ---------------------------- #
        keys_widget = QWidget()
        grid = QGridLayout(keys_widget)
        grid.setSpacing(7)
        grid.setContentsMargins(0, 0, 0, 0)

        self.all_buttons = []
        self.letter_buttons = []
        self._first_btn = None

        rows = [
            ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="],
            ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p", "´"],
            ["a", "s", "d", "f", "g", "h", "j", "k", "l", "ç", "^"],
            ["Shift", "z", "x", "c", "v", "b", "n", "m", ",", ".", ";", "Apagar"],
        ]

        for r, row in enumerate(rows):
            for c, key in enumerate(row):
                btn = self._make_key(key)
                grid.addWidget(btn, r, c)

                if self._first_btn is None:
                    self._first_btn = btn

        space_btn = self._make_key("Espaço")
        grid.addWidget(space_btn, len(rows), 0, 1, 12)

        # ------------------- coluna lateral (PS4) -------------------- #
        side = QVBoxLayout()
        side.setSpacing(10)

        self.ok_btn = Button("OK")
        self.cancel_btn = Button("Cancelar")

        self.ok_btn.setObjectName("kbSide")
        self.cancel_btn.setObjectName("kbSide")

        self.ok_btn.setFixedWidth(190)
        self.cancel_btn.setFixedWidth(190)
        self.ok_btn.setMinimumHeight(140)
        self.cancel_btn.setMinimumHeight(140)

        self.ok_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.cancel_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        self.ok_btn.clicked.connect(self._do_accept)
        self.cancel_btn.clicked.connect(self._do_cancel)

        self.ok_btn.installEventFilter(self)
        self.cancel_btn.installEventFilter(self)

        self.all_buttons.append(self.ok_btn)
        self.all_buttons.append(self.cancel_btn)

        side.addWidget(self.ok_btn)
        side.addWidget(self.cancel_btn)
        side.addStretch()

        body.addWidget(keys_widget, 1)
        body.addLayout(side)

        panel_layout.addWidget(self.kb_title)
        panel_layout.addWidget(self.display)
        panel_layout.addLayout(body, 1)

        # ---------------------- cursor piscando ---------------------- #
        self._cursor_timer = QTimer(self)
        self._cursor_timer.setInterval(530)
        self._cursor_timer.timeout.connect(self._blink)

    # ------------------------------------------------------------------ #
    # Construção de teclas                                               #
    # ------------------------------------------------------------------ #

    def _make_key(self, key):
        btn = Button(key)
        btn.setObjectName("kbKey")
        btn.setMinimumSize(64, 58)
        btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        btn.setProperty("key", key)

        btn.clicked.connect(self._on_key)
        btn.installEventFilter(self)

        self.all_buttons.append(btn)

        if len(key) == 1 and key.isalpha():
            self.letter_buttons.append((btn, key))

        return btn

    # ------------------------------------------------------------------ #
    # Abrir / fechar                                                     #
    # ------------------------------------------------------------------ #

    def open(self, title, initial, on_accept, on_cancel=None):
        self._on_accept = on_accept
        self._on_cancel = on_cancel

        self._text = str(initial or "")
        self._shift = False
        self._update_shift()

        self._cursor_visible = True
        self._update_display()

        self.kb_title.setText(title)

        self._open = True
        self.show()
        self.raise_()

        self._animate_panel(True)

        if self._first_btn is not None:
            self._first_btn.setFocus()

        self._cursor_timer.start()

    def _do_accept(self):
        text = self._text
        callback = self._on_accept
        self._shutdown()

        if callback is not None:
            callback(text)

    def _do_cancel(self):
        callback = self._on_cancel
        self._shutdown()

        if callback is not None:
            callback()

    def _shutdown(self):
        self._cursor_timer.stop()
        self._on_accept = None
        self._on_cancel = None
        self._animate_panel(False)

    def _on_closed(self):
        self._open = False
        self.hide()

        if self._group is not None:
            self._group.deleteLater()
            self._group = None

    # ------------------------------------------------------------------ #
    # Animação do painel                                                 #
    # ------------------------------------------------------------------ #

    def resizeEvent(self, event):
        if hasattr(self, "veil"):
            self.veil.setGeometry(0, 0, self.width(), self.height())

        if hasattr(self, "panel"):
            self._panel_h = min(PANEL_HEIGHT, max(440, int(self.height() * 0.78)))

            if self._open:
                self.panel.setGeometry(
                    0, self.height() - self._panel_h, self.width(), self._panel_h
                )
            else:
                self.panel.setGeometry(0, self.height(), self.width(), self._panel_h)

        super().resizeEvent(event)

    def _animate_panel(self, opening):
        if self._group is not None:
            self._group.stop()
            self._group.deleteLater()
            self._group = None

        group = QParallelAnimationGroup(self)

        pos_anim = QPropertyAnimation(self.panel, b"pos")
        pos_anim.setDuration(300)
        pos_anim.setEasingCurve(
            QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InCubic
        )

        if opening:
            pos_anim.setStartValue(QPoint(0, self.height()))
            pos_anim.setEndValue(QPoint(0, self.height() - self._panel_h))
        else:
            pos_anim.setStartValue(self.panel.pos())
            pos_anim.setEndValue(QPoint(0, self.height()))

        fade_anim = QPropertyAnimation(self._veil_effect, b"opacity")
        fade_anim.setDuration(260)
        fade_anim.setStartValue(self._veil_effect.opacity())
        fade_anim.setEndValue(1.0 if opening else 0.0)

        group.addAnimation(pos_anim)
        group.addAnimation(fade_anim)

        if not opening:
            group.finished.connect(self._on_closed)

        self._group = group
        group.start()

    # ------------------------------------------------------------------ #
    # Edição do texto                                                    #
    # ------------------------------------------------------------------ #

    def _insert(self, text):
        self._text += str(text)
        self._cursor_visible = True
        self._cursor_timer.start()  # reinicia: cursor fica aceso enquanto digita
        self._update_display()

    def _backspace(self):
        self._text = self._text[:-1]
        self._cursor_visible = True
        self._cursor_timer.start()
        self._update_display()

    def _blink(self):
        self._cursor_visible = not self._cursor_visible
        self._update_display()

    def _update_display(self):
        cursor = "|" if self._cursor_visible else ""
        self.display.setText(self._text + cursor)

    def _update_shift(self):
        for btn, base in self.letter_buttons:
            btn.setText(base.upper() if self._shift else base.lower())

    # ------------------------------------------------------------------ #
    # Teclas                                                             #
    # ------------------------------------------------------------------ #

    def _on_key(self):
        btn = self.sender()

        if btn is None:
            return

        key = btn.property("key")

        if key == "Shift":
            self._shift = not self._shift
            self._update_shift()
        elif key == "Espaço":
            self._insert(" ")
        elif key == "Apagar":
            self._backspace()
        elif key == "OK":
            self._do_accept()
        elif key == "Cancelar":
            self._do_cancel()
        else:
            text = key

            if self._shift and len(text) == 1 and text.isalpha():
                text = text.upper()

            self._insert(text)

    # ------------------------------------------------------------------ #
    # Navegação e eventos                                                #
    # ------------------------------------------------------------------ #

    def handle_button_arrow(self, button, key):
        candidates = [
            b for b in self.all_buttons
            if b is not button and b.isVisible() and b.isEnabled()
        ]

        target = find_button_in_direction(button, candidates, key)

        if target is not None:
            target.setFocus()

        return True

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress and isinstance(obj, Button):
            key = event.key()

            if key in (
                Qt.Key.Key_Up,
                Qt.Key.Key_Down,
                Qt.Key.Key_Left,
                Qt.Key.Key_Right,
            ):
                self.handle_button_arrow(obj, key)
                return True

            if key == Qt.Key.Key_Escape:
                self._do_cancel()
                return True

            if key == Qt.Key.Key_Backspace:
                self._backspace()
                return True

            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                return False

            text = event.text()

            if text and text.isprintable():
                self._insert(text)
                return True

        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()

        if key in (
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
        ):
            if self._first_btn is not None:
                self._first_btn.setFocus()
            event.accept()
            return

        if key == Qt.Key.Key_Escape:
            self._do_cancel()
            event.accept()
            return

        if key == Qt.Key.Key_Backspace:
            self._backspace()
            event.accept()
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._do_accept()
            event.accept()
            return

        text = event.text()

        if text and text.isprintable():
            self._insert(text)
            event.accept()
            return

        super().keyPressEvent(event)