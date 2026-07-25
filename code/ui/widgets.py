from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QListView, QPushButton
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon

from utils.icons import icon_path


def find_button_in_direction(origin, candidates, key):
    """
    Navegação geométrica estilo console: encontra o botão candidato mais
    próximo do botão de origem NA DIREÇÃO da seta pressionada.

    O desvio no eixo contrário é penalizado 3x, para que "cima" vá para
    cima — nunca para o lado.
    """
    if not candidates:
        return None

    o = origin.mapToGlobal(origin.rect().center())

    best = None
    best_score = None

    for b in candidates:
        c = b.mapToGlobal(b.rect().center())
        dx = c.x() - o.x()
        dy = c.y() - o.y()

        if key == Qt.Key.Key_Left and dx >= 0:
            continue
        if key == Qt.Key.Key_Right and dx <= 0:
            continue
        if key == Qt.Key.Key_Up and dy >= 0:
            continue
        if key == Qt.Key.Key_Down and dy <= 0:
            continue

        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            score = abs(dx) + abs(dy) * 3
        else:
            score = abs(dy) + abs(dx) * 3

        if best_score is None or score < best_score:
            best_score = score
            best = b

    return best


class Button(QPushButton):
    """
    Botão da interface.

    - Ativa com Enter (o controle envia Enter como botão A).
    - Consome as setas e delega a navegação para a tela via
      handle_button_arrow(), impedindo a navegação linear automática do Qt.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def keyPressEvent(self, event):
        key = event.key()

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.isEnabled():
            self.click()
            event.accept()
            return

        if key in (
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
        ):
            widget = self.parent()

            while widget is not None:
                handler = getattr(widget, "handle_button_arrow", None)

                if handler is not None:
                    handler(self, key)
                    event.accept()
                    return

                widget = widget.parent()

        super().keyPressEvent(event)


class ActivatableListWidget(QListWidget):
    """Lista que ativa o item atual com Enter (botão A do controle)."""

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            item = self.currentItem()

            if item is None and self.count() > 0:
                self.setCurrentRow(0)
                item = self.currentItem()

            if item is not None:
                self.itemActivated.emit(item)
                event.accept()
                return

        super().keyPressEvent(event)


class TileGridWidget(ActivatableListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("tileGrid")

        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)

        self.setIconSize(QSize(104, 104))
        self.setGridSize(QSize(340, 240))
        self.setSpacing(12)

        self.setWordWrap(True)
        self.setWrapping(True)
        self.setUniformItemSizes(True)

        self.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.setTextElideMode(Qt.TextElideMode.ElideNone)

    def add_tile(self, text, icon_name, data=None):
        item = QListWidgetItem(QIcon(str(icon_path(icon_name))), str(text))
        item.setData(Qt.ItemDataRole.UserRole, data)
        item.setSizeHint(QSize(340, 228))
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        self.addItem(item)
        return item


class GameListWidget(ActivatableListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("gameList")

        self.setViewMode(QListView.ViewMode.ListMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)

        self.setIconSize(QSize(72, 72))
        self.setSpacing(8)
        self.setWordWrap(True)

        # IMPORTANTE: NÃO usar setUniformItemSizes(True) aqui.
        #
        # Essa lista mistura linhas de alturas diferentes (ex.: na tela
        # de Backup, as linhas de jogo usam um item widget customizado
        # com ícone + botão de excluir e precisam de mais altura do que
        # as linhas de texto simples "Adicionar jogo" / "Backup de todos
        # os jogos"). Com uniformItemSizes ativado, o Qt ignora o
        # sizeHint definido individualmente em cada item e força TODAS
        # as linhas a usarem uma única altura — por isso o ícone e o
        # botão de excluir ficavam cortados mesmo aumentando o sizeHint
        # da linha de jogo.
        self.setUniformItemSizes(False)

        self.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.setTextElideMode(Qt.TextElideMode.ElideNone)

    def add_entry(self, text, icon_name, data=None, height=95):
        item = QListWidgetItem(QIcon(str(icon_path(icon_name))), str(text))
        item.setData(Qt.ItemDataRole.UserRole, data)
        item.setSizeHint(QSize(0, height))

        self.addItem(item)
        return item