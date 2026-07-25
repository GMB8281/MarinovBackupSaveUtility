from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QListWidgetItem,
)
from PyQt6.QtCore import Qt, QEvent, QSize
from PyQt6.QtGui import QIcon

from .widgets import TileGridWidget, GameListWidget, Button, find_button_in_direction
from .workers import BackupThread, RestoreThread

from utils.icons import icon_path
from utils.paths import is_under_mnt, format_timestamp


class BaseScreen(QWidget):
    def __init__(self, title="", parent=None):
        super().__init__(parent)

        self.screen_title = title

        self.root_layout = QVBoxLayout(self)
        self.root_layout.setContentsMargins(40, 16, 40, 30)
        self.root_layout.setSpacing(18)

    def on_show(self):
        pass

    def back(self):
        return False

    # ------------------------------------------------------------------ #
    # Navegação por setas entre botões (geométrica, estilo console).     #
    # Os botões consomem as setas (Button.keyPressEvent) e chamam este   #
    # método, que escolhe o botão mais próximo NA DIREÇÃO pressionada.   #
    # ------------------------------------------------------------------ #

    def handle_button_arrow(self, button, key):
        candidates = [
            b for b in self.findChildren(Button)
            if b is not button and b.isVisible() and b.isEnabled()
        ]

        target = find_button_in_direction(button, candidates, key)

        if target is not None:
            target.setFocus()

        # Sempre consome: se devolver para o Qt, ele aplica a navegação
        # linear automática dele entre botões.
        return True


class MainScreen(BaseScreen):
    def __init__(self, on_backup, on_restore):
        super().__init__("MarinovBackupSaveUtility")

        self.on_backup = on_backup
        self.on_restore = on_restore

        self.grid = TileGridWidget()
        self.grid.add_tile("Backup", "ic_game", {"action": "backup"})
        self.grid.add_tile("Restaurar", "ic_folder", {"action": "restore"})

        self.grid.itemActivated.connect(self._on_item)
        self.grid.itemClicked.connect(self._on_item)

        self.root_layout.addWidget(self.grid)

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        action = data.get("action")

        if action == "backup":
            self.on_backup()
        elif action == "restore":
            self.on_restore()

    def on_show(self):
        self.grid.setFocus()

        if self.grid.count() > 0:
            self.grid.setCurrentRow(0)


class GameRowWidget(QWidget):
    """
    Linha de jogo na tela de Backup.

    Ícone + nome/caminho à esquerda e um botão de excluir (ic_delete)
    à direita, alcançável com a seta para a direita.
    """

    def __init__(self, game, on_delete, parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 12, 10)
        layout.setSpacing(16)

        icon_label = QLabel()
        icon_label.setPixmap(QIcon(str(icon_path("ic_game"))).pixmap(QSize(64, 64)))
        icon_label.setFixedSize(64, 64)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        name_label = QLabel(game.get("name", ""))
        name_label.setObjectName("gameRowName")
        name_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        path_label = QLabel(game.get("path", ""))
        path_label.setObjectName("gameRowPath")
        path_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        text_box = QVBoxLayout()
        text_box.setSpacing(2)
        text_box.addWidget(name_label)
        text_box.addWidget(path_label)

        self.delete_btn = Button("")
        self.delete_btn.setObjectName("deleteBtn")
        self.delete_btn.setIcon(QIcon(str(icon_path("ic_delete"))))
        self.delete_btn.setIconSize(QSize(32, 32))
        self.delete_btn.setFixedSize(56, 56)
        self.delete_btn.setToolTip("Remover jogo")
        self.delete_btn.clicked.connect(lambda: on_delete(game))

        layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(text_box, 1)
        layout.addWidget(self.delete_btn, 0, Qt.AlignmentFlag.AlignVCenter)


class BackupScreen(BaseScreen):
    def __init__(self, config, on_game, on_add_game, on_backup_all, on_delete_game):
        super().__init__("Backup")

        self.config = config
        self.on_game = on_game
        self.on_add_game = on_add_game
        self.on_backup_all = on_backup_all
        self.on_delete_game = on_delete_game

        self.list = GameListWidget()
        self.list.itemActivated.connect(self._on_item)
        self.list.itemClicked.connect(self._on_item)
        self.list.installEventFilter(self)

        self.root_layout.addWidget(self.list)

    def _populate(self):
        self.list.clear()

        # Linhas de jogo: widget customizado com botão de excluir.
        #
        # A altura precisa cobrir o conteúdo da GameRowWidget (ícone de
        # 64px + margens verticais de 10px = 84px) MAIS o espaço que o
        # QSS de #gameList::item consome ao redor do item widget
        # (margin 4px + border 2px + padding 12px, nos dois lados = 36px).
        # Sem essa folga, o ícone e o botão de excluir ficam cortados.
        for game in self.config.games:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, {"action": "game", "game": game})
            item.setSizeHint(QSize(0, 128))
            self.list.addItem(item)
            self.list.setItemWidget(item, GameRowWidget(game, self.on_delete_game))

        # Itens padrão (sem botão de excluir).
        self.list.add_entry(
            "Adicionar jogo",
            "ic_add",
            {"action": "add"},
            90
        )

        self.list.add_entry(
            "Backup de todos os jogos",
            "ic_game",
            {"action": "all"},
            90
        )

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        action = data.get("action")

        if action == "game":
            self.on_game(data.get("game"))
        elif action == "add":
            self.on_add_game()
        elif action == "all":
            self.on_backup_all()

    def on_show(self):
        self._populate()
        self.list.setFocus()

        if self.list.count() > 0:
            self.list.setCurrentRow(0)

    # ------------------------------------------------------------------ #
    # Navegação: lista <-> botão de excluir                              #
    # ------------------------------------------------------------------ #

    def _delete_pairs(self):
        """Lista de (índice_da_linha, botão_de_excluir) das linhas de jogo."""
        pairs = []

        for i in range(self.list.count()):
            w = self.list.itemWidget(self.list.item(i))

            if w is not None and hasattr(w, "delete_btn"):
                pairs.append((i, w.delete_btn))

        return pairs

    def eventFilter(self, obj, event):
        if obj == self.list and event.type() == QEvent.Type.KeyPress:
            # Seta para direita numa linha de jogo foca o botão de excluir.
            if event.key() == Qt.Key.Key_Right:
                item = self.list.currentItem()
                widget = self.list.itemWidget(item) if item is not None else None

                if widget is not None and hasattr(widget, "delete_btn"):
                    widget.delete_btn.setFocus()
                    return True

        return super().eventFilter(obj, event)

    def handle_button_arrow(self, button, key):
        # Setas num botão de excluir:
        # - Esquerda: volta para a lista.
        # - Cima/Baixo: pula para o botão de excluir da linha vizinha.
        # - Direita: não há para onde ir (consome sem fazer nada).
        if key == Qt.Key.Key_Left:
            self.list.setFocus()
            return True

        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            pairs = self._delete_pairs()
            positions = [i for i, (_, btn) in enumerate(pairs) if btn is button]

            if positions:
                pos = positions[0]

                if key == Qt.Key.Key_Up:
                    target_pos = max(0, pos - 1)
                else:
                    target_pos = min(len(pairs) - 1, pos + 1)

                row_index, target_btn = pairs[target_pos]

                if target_btn is not button:
                    # Mantém o destaque da linha sincronizado com o botão.
                    self.list.setCurrentRow(row_index)
                    target_btn.setFocus()

            return True

        return True

    def keyPressEvent(self, event):
        # B/Esc num botão de excluir volta para a lista. Só sai da tela
        # na segunda pressionada, com a lista focada.
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
            if isinstance(self.focusWidget(), Button):
                self.list.setFocus()
                event.accept()
                return

        super().keyPressEvent(event)


class AddGameScreen(BaseScreen):
    def __init__(self, on_ok, on_cancel, on_request_keyboard, on_request_file):
        super().__init__("Adicionar jogo")

        self.on_ok = on_ok
        self.on_cancel = on_cancel
        self.on_request_keyboard = on_request_keyboard
        self.on_request_file = on_request_file

        self.game_name = ""
        self.game_path = ""

        self.name_btn = Button("Nome: <clique para digitar>")
        self.path_btn = Button("Caminho: <clique para escolher>")

        self.name_btn.setMinimumHeight(70)
        self.path_btn.setMinimumHeight(70)

        self.name_btn.clicked.connect(self.edit_name)
        self.path_btn.clicked.connect(self.edit_path)

        button_layout = QHBoxLayout()

        self.ok_btn = Button("OK")
        self.cancel_btn = Button("Cancelar")

        self.ok_btn.setMinimumHeight(64)
        self.cancel_btn.setMinimumHeight(64)

        self.ok_btn.setEnabled(False)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.on_cancel)

        button_layout.addStretch()
        button_layout.addWidget(self.ok_btn)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.name_btn)
        self.root_layout.addWidget(self.path_btn)
        self.root_layout.addStretch()
        self.root_layout.addLayout(button_layout)

    def reset(self):
        self.game_name = ""
        self.game_path = ""
        self.update_fields()

    def update_fields(self):
        self.name_btn.setText(
            f"Nome: {self.game_name}" if self.game_name else "Nome: <clique para digitar>"
        )

        self.path_btn.setText(
            f"Caminho: {self.game_path}" if self.game_path else "Caminho: <clique para escolher>"
        )

        self.ok_btn.setEnabled(bool(self.game_name and self.game_path))

    def edit_name(self):
        self.on_request_keyboard(self.game_name, self.set_name)

    def edit_path(self):
        try:
            start = Path.home()
        except Exception:
            start = Path("/")

        self.on_request_file(start, self.set_path)

    def set_name(self, text):
        self.game_name = str(text or "").strip()
        self.update_fields()
        self.path_btn.setFocus()

    def set_path(self, path):
        self.game_path = str(path or "")
        self.update_fields()
        self.ok_btn.setFocus()

    def accept(self):
        if self.game_name and self.game_path:
            self.on_ok(self.game_name, self.game_path)

    def on_show(self):
        self.name_btn.setFocus()


class AddPathScreen(BaseScreen):
    def __init__(self, title, on_ok, on_cancel, on_request_file):
        super().__init__(title)

        self.on_ok = on_ok
        self.on_cancel = on_cancel
        self.on_request_file = on_request_file

        self.path = ""

        self.path_btn = Button("Caminho: <clique para escolher>")
        self.path_btn.setMinimumHeight(70)
        self.path_btn.clicked.connect(self.edit_path)

        button_layout = QHBoxLayout()

        self.ok_btn = Button("OK")
        self.cancel_btn = Button("Cancelar")

        self.ok_btn.setMinimumHeight(64)
        self.cancel_btn.setMinimumHeight(64)

        self.ok_btn.setEnabled(False)

        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.on_cancel)

        button_layout.addStretch()
        button_layout.addWidget(self.ok_btn)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.path_btn)
        self.root_layout.addStretch()
        self.root_layout.addLayout(button_layout)

    def reset(self):
        self.path = ""
        self.update_fields()

    def update_fields(self):
        self.path_btn.setText(
            f"Caminho: {self.path}" if self.path else "Caminho: <clique para escolher>"
        )

        self.ok_btn.setEnabled(bool(self.path))

    def edit_path(self):
        try:
            start = Path.home()
        except Exception:
            start = Path("/")

        self.on_request_file(start, self.set_path)

    def set_path(self, path):
        self.path = str(path or "")
        self.update_fields()
        self.ok_btn.setFocus()

    def accept(self):
        if self.path:
            self.on_ok(self.path)

    def on_show(self):
        self.path_btn.setFocus()


class DestinationScreen(BaseScreen):
    def __init__(self, config, on_destination, on_add_destination):
        super().__init__("Selecione o destino")

        self.config = config
        self.on_destination = on_destination
        self.on_add_destination = on_add_destination

        self.grid = TileGridWidget()
        self.grid.itemActivated.connect(self._on_item)
        self.grid.itemClicked.connect(self._on_item)

        self.root_layout.addWidget(self.grid)

    def _populate(self):
        self.grid.clear()

        for path in self.config.destinations:
            icon = "ic_hdd" if is_under_mnt(path) else "ic_folder"

            self.grid.add_tile(
                path,
                icon,
                {"action": "dest", "path": path}
            )

        self.grid.add_tile(
            "Adicionar destino",
            "ic_add",
            {"action": "add"}
        )

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        action = data.get("action")

        if action == "dest":
            self.on_destination(data.get("path"))
        elif action == "add":
            self.on_add_destination()

    def on_show(self):
        self._populate()
        self.grid.setFocus()

        if self.grid.count() > 0:
            self.grid.setCurrentRow(0)


class RestoreScreen(BaseScreen):
    def __init__(self, config, on_source, on_add_source):
        super().__init__("Restaurar")

        self.config = config
        self.on_source = on_source
        self.on_add_source = on_add_source

        self.grid = TileGridWidget()
        self.grid.itemActivated.connect(self._on_item)
        self.grid.itemClicked.connect(self._on_item)

        self.root_layout.addWidget(self.grid)

    def _populate(self):
        self.grid.clear()

        for path in self.config.sources:
            icon = "ic_hdd" if is_under_mnt(path) else "ic_folder"

            self.grid.add_tile(
                path,
                icon,
                {"action": "source", "path": path}
            )

        self.grid.add_tile(
            "Adicionar origem",
            "ic_add",
            {"action": "add"}
        )

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        action = data.get("action")

        if action == "source":
            self.on_source(data.get("path"))
        elif action == "add":
            self.on_add_source()

    def on_show(self):
        self._populate()
        self.grid.setFocus()

        if self.grid.count() > 0:
            self.grid.setCurrentRow(0)


class RestoreDatesScreen(BaseScreen):
    def __init__(self, on_date):
        super().__init__("Selecionar data do backup")

        self.on_date = on_date
        self.dates = []

        self.list = GameListWidget()
        self.list.itemActivated.connect(self._on_item)
        self.list.itemClicked.connect(self._on_item)

        self.root_layout.addWidget(self.list)

    def set_dates(self, dates):
        self.dates = dates
        self.list.clear()

        for d in dates:
            text = f"{format_timestamp(d.name)}\n{d}"

            self.list.add_entry(
                text,
                "ic_folder",
                {"action": "date", "path": str(d)},
                120
            )

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        if data.get("action") == "date":
            self.on_date(data.get("path"))

    def on_show(self):
        self.list.setFocus()

        if self.list.count() > 0:
            self.list.setCurrentRow(0)


class ProgressScreen(BaseScreen):
    def __init__(self, on_ok):
        super().__init__("Fazendo Backup...")

        self.on_ok = on_ok
        self.mode = "backup"
        self.thread = None

        self.root_layout.addStretch()

        self.message = QLabel("Fazendo backup")
        self.message.setObjectName("progressMessage")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("percentLabel")
        self.percent_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.root_layout.addWidget(self.message)
        self.root_layout.addWidget(self.progress_bar)
        self.root_layout.addWidget(self.percent_label)

        self.root_layout.addStretch()

        button_layout = QHBoxLayout()

        self.ok_btn = Button("OK")
        self.cancel_btn = Button("Cancelar")

        self.ok_btn.setMinimumWidth(240)
        self.cancel_btn.setMinimumWidth(240)

        self.ok_btn.setMinimumHeight(64)
        self.cancel_btn.setMinimumHeight(64)

        self.ok_btn.clicked.connect(self.ok_clicked)
        self.cancel_btn.clicked.connect(self.cancel_operation)

        self.ok_btn.hide()

        button_layout.addStretch()
        button_layout.addWidget(self.ok_btn)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addStretch()

        self.root_layout.addLayout(button_layout)
        self.root_layout.addStretch()

    def start_backup(self, games, destination):
        self.mode = "backup"
        self.screen_title = "Fazendo Backup..."
        self._start(BackupThread(games, destination, self))

    def start_restore(self, date_dir, overrides=None):
        self.mode = "restore"
        self.screen_title = "Restaurando Backup..."
        self._start(RestoreThread(date_dir, overrides, self))

    def _start(self, thread):
        self._cleanup_thread()

        self.thread = thread

        self._set_running_ui()

        self.thread.progress.connect(self.set_progress)
        self.thread.success.connect(self.on_success)
        self.thread.error.connect(self.on_error)
        self.thread.cancelled.connect(self.on_cancelled)

        self.thread.start()

    def _set_running_ui(self):
        self.message.setText(
            "Fazendo backup" if self.mode == "backup" else "Restaurando backup"
        )

        self.progress_bar.show()
        self.progress_bar.setValue(0)

        self.percent_label.show()
        self.percent_label.setText("0%")

        self.cancel_btn.show()
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setText("Cancelar")

        self.ok_btn.hide()

    def set_progress(self, value):
        self.progress_bar.setValue(value)
        self.percent_label.setText(f"{value}%")

    def _set_finished_ui(self, msg):
        self.progress_bar.hide()
        self.percent_label.hide()
        self.cancel_btn.hide()

        self.message.setText(msg)

        self.ok_btn.show()
        self.ok_btn.setFocus()

    def on_success(self, _):
        self._set_finished_ui(
            "Backup concluído" if self.mode == "backup" else "Restauração concluída"
        )

    def on_error(self, msg):
        self._set_finished_ui(f"Erro: {msg}")

    def on_cancelled(self):
        self._set_finished_ui("Operação cancelada")

    def cancel_operation(self):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
            self.cancel_btn.setEnabled(False)
            self.cancel_btn.setText("Cancelando...")

    def ok_clicked(self):
        self._cleanup_thread()
        self.on_ok()

    def _cleanup_thread(self):
        if self.thread is None:
            return

        try:
            self.thread.progress.disconnect(self.set_progress)
            self.thread.success.disconnect(self.on_success)
            self.thread.error.disconnect(self.on_error)
            self.thread.cancelled.disconnect(self.on_cancelled)
        except TypeError:
            pass

        if self.thread.isRunning():
            self.thread.wait(3000)

        if not self.thread.isRunning():
            self.thread.deleteLater()
            self.thread = None

    def on_show(self):
        if self.ok_btn.isVisible():
            self.ok_btn.setFocus()
        elif self.cancel_btn.isVisible():
            self.cancel_btn.setFocus()

    def back(self):
        if self.ok_btn.isVisible():
            self.ok_clicked()
            return True

        return False


class MessageScreen(BaseScreen):
    def __init__(self):
        super().__init__("Aviso")

        self.on_ok = None

        self.root_layout.addStretch()

        self.label = QLabel("")
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("font-size: 27px;")

        self.ok_btn = Button("OK")
        self.ok_btn.setMinimumWidth(240)
        self.ok_btn.setMinimumHeight(64)
        self.ok_btn.clicked.connect(self.ok_clicked)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(self.ok_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.label)
        self.root_layout.addStretch()
        self.root_layout.addLayout(button_layout)
        self.root_layout.addStretch()

    def setup(self, title, text, on_ok=None):
        self.screen_title = title
        self.label.setText(text)
        self.on_ok = on_ok

    def on_show(self):
        self.ok_btn.setFocus()

    def ok_clicked(self):
        if self.on_ok is not None:
            self.on_ok()

    def keyPressEvent(self, event):
        key = event.key()

        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
            self.ok_clicked()
            event.accept()
            return

        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            focused = self.focusWidget()

            if isinstance(focused, Button):
                super().keyPressEvent(event)
                return

            self.ok_clicked()
            event.accept()
            return

        super().keyPressEvent(event)


class FileManagerScreen(BaseScreen):
    def __init__(self):
        super().__init__("Explorador de arquivos")

        self.on_accept = None
        self.on_cancel = None

        try:
            self.current = Path.home()
        except Exception:
            self.current = Path("/")

        self.path_label = QLabel(str(self.current))
        self.path_label.setObjectName("pathLabel")
        self.path_label.setWordWrap(True)

        self.list = GameListWidget()
        self.list.itemActivated.connect(self._on_item)
        self.list.itemClicked.connect(self._on_item)
        self.list.installEventFilter(self)

        button_layout = QHBoxLayout()

        self.select_btn = Button("Selecionar pasta")
        self.cancel_btn = Button("Cancelar")

        self.select_btn.setMinimumHeight(64)
        self.cancel_btn.setMinimumHeight(64)

        self.select_btn.clicked.connect(self._accept_current)
        self.cancel_btn.clicked.connect(self._cancel)

        button_layout.addStretch()
        button_layout.addWidget(self.select_btn)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.path_label)
        self.root_layout.addWidget(self.list)
        self.root_layout.addLayout(button_layout)

    def setup(self, start_path, on_accept, on_cancel):
        self.on_accept = on_accept
        self.on_cancel = on_cancel

        try:
            start = Path(start_path).expanduser() if start_path else Path.home()
        except Exception:
            start = Path("/")

        if not start.is_dir():
            try:
                start = Path.home()
            except Exception:
                start = Path("/")

        if not start.is_dir():
            start = Path("/")

        self.current = start.absolute()
        self._populate()

    def on_show(self):
        self.list.setFocus()

        if self.list.count() > 0:
            self.list.setCurrentRow(0)

    def _populate(self):
        self.list.clear()
        self.path_label.setText(str(self.current))

        if self.current != self.current.parent:
            self.list.add_entry(
                ".. [Voltar]",
                "ic_folder",
                {"action": "up"},
                85
            )

        try:
            dirs = sorted(
                [p for p in self.current.iterdir() if p.is_dir()],
                key=lambda x: x.name.lower()
            )

            for p in dirs:
                icon = "ic_hdd" if is_under_mnt(p) else "ic_folder"

                self.list.add_entry(
                    p.name + "/",
                    icon,
                    {"action": "dir", "path": str(p)},
                    85
                )

        except PermissionError:
            self.path_label.setText(f"{self.current} (sem permissão de leitura)")
        except OSError as e:
            self.path_label.setText(f"{self.current} (erro: {e})")

        if self.list.count() > 0:
            self.list.setCurrentRow(0)

        self.list.setFocus()

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        action = data.get("action")

        if action == "up":
            self.go_up()
        elif action == "dir":
            self._set_dir(data.get("path"))

    def _set_dir(self, path):
        p = Path(path).expanduser().absolute()

        if p.is_dir():
            self.current = p
            self._populate()

    def go_up(self):
        if self.current != self.current.parent:
            self._set_dir(self.current.parent)

    def _accept_current(self):
        if self.on_accept is not None:
            self.on_accept(str(self.current))

    def _cancel(self):
        if self.on_cancel is not None:
            self.on_cancel()

    # ------------------------------------------------------------------ #
    # Navegação                                                          #
    # ------------------------------------------------------------------ #

    def handle_button_arrow(self, button, key):
        # Seta para cima nos botões volta para a lista (último item,
        # já que os botões ficam embaixo dela).
        if key == Qt.Key.Key_Up:
            self.list.setFocus()

            if self.list.count() > 0:
                self.list.setCurrentRow(self.list.count() - 1)

            return True

        return super().handle_button_arrow(button, key)

    def eventFilter(self, obj, event):
        if obj == self.list and event.type() == QEvent.Type.KeyPress:
            key = event.key()

            # Seta para baixo no último item desce para os botões.
            if key == Qt.Key.Key_Down:
                if self.list.count() == 0 or self.list.currentRow() == self.list.count() - 1:
                    self.select_btn.setFocus()
                    return True

            if key == Qt.Key.Key_Backspace:
                self.go_up()
                return True

            if key == Qt.Key.Key_Escape:
                self._cancel()
                return True

        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        key = event.key()

        if key == Qt.Key.Key_Escape:
            self._cancel()
            event.accept()
            return

        if key == Qt.Key.Key_Backspace:
            self.go_up()
            event.accept()
            return

        super().keyPressEvent(event)


class ConfirmScreen(BaseScreen):
    def __init__(self):
        super().__init__("Confirmar")

        self.on_yes = None
        self.on_no = None

        self.root_layout.addStretch()

        self.label = QLabel("")
        self.label.setWordWrap(True)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("font-size: 30px;")

        button_layout = QHBoxLayout()

        self.yes_btn = Button("Sim")
        self.no_btn = Button("Não")

        self.yes_btn.setMinimumWidth(220)
        self.no_btn.setMinimumWidth(220)
        self.yes_btn.setMinimumHeight(64)
        self.no_btn.setMinimumHeight(64)

        self.yes_btn.clicked.connect(self._yes)
        self.no_btn.clicked.connect(self._no)

        button_layout.addStretch()
        button_layout.addWidget(self.yes_btn)
        button_layout.addWidget(self.no_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.label)
        self.root_layout.addStretch()
        self.root_layout.addLayout(button_layout)
        self.root_layout.addStretch()

    def setup(self, title, question, on_yes, on_no):
        self.screen_title = title
        self.label.setText(question)
        self.on_yes = on_yes
        self.on_no = on_no

    def on_show(self):
        self.no_btn.setFocus()

    def _yes(self):
        if self.on_yes is not None:
            self.on_yes()

    def _no(self):
        if self.on_no is not None:
            self.on_no()

    def keyPressEvent(self, event):
        # B/Esc confirma o "Não" (ação segura), independente do fluxo
        # que abriu esta tela (restauração, remoção de jogo, etc.).
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
            self._no()
            event.accept()
            return

        super().keyPressEvent(event)


class RestoreCustomScreen(BaseScreen):
    def __init__(self, on_ok, on_cancel, on_request_file):
        super().__init__("Customizar restauração")

        self.on_ok = on_ok
        self.on_cancel = on_cancel
        self.on_request_file = on_request_file

        self.entries = []

        self.list = GameListWidget()
        self.list.itemActivated.connect(self._on_item)
        self.list.itemClicked.connect(self._on_item)
        self.list.installEventFilter(self)

        button_layout = QHBoxLayout()

        self.ok_btn = Button("OK")
        self.cancel_btn = Button("Cancelar")

        self.ok_btn.setMinimumWidth(200)
        self.cancel_btn.setMinimumWidth(200)
        self.ok_btn.setMinimumHeight(64)
        self.cancel_btn.setMinimumHeight(64)

        self.ok_btn.clicked.connect(self._ok)
        self.cancel_btn.clicked.connect(self._cancel)

        button_layout.addStretch()
        button_layout.addWidget(self.ok_btn)
        button_layout.addWidget(self.cancel_btn)
        button_layout.addStretch()

        self.root_layout.addWidget(self.list)
        self.root_layout.addLayout(button_layout)

    def set_entries(self, entries):
        # entries: lista de dicts com name, folder, uuid, source,
        # default_target e custom_target (opcional)
        self.entries = entries
        self._populate()

    def _populate(self):
        self.list.clear()

        for index, entry in enumerate(self.entries):
            custom = entry.get("custom_target")

            if custom:
                destination = f"Personalizado: {custom}"
            else:
                destination = f"Original: {entry.get('default_target') or entry.get('source')}"

            text = f"{entry.get('name', '')}\n{destination}"

            self.list.add_entry(
                text,
                "ic_game",
                {"action": "edit", "index": index},
                120
            )

    def _on_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)

        if not data:
            return

        if data.get("action") != "edit":
            return

        index = data.get("index")
        entry = self.entries[index]

        start = entry.get("custom_target") or entry.get("default_target") or Path.home()

        self.on_request_file(start, lambda path, e=entry: self._set_custom(e, path))

    def _set_custom(self, entry, path):
        entry["custom_target"] = str(path)

        index = self.entries.index(entry)
        self._populate()

        if 0 <= index < self.list.count():
            self.list.setCurrentRow(index)

        self.list.setFocus()

    def _ok(self):
        if self.on_ok is not None:
            self.on_ok(self.entries)

    def _cancel(self):
        if self.on_cancel is not None:
            self.on_cancel()

    def on_show(self):
        self._populate()
        self.list.setFocus()

        if self.list.count() > 0:
            self.list.setCurrentRow(0)

    # ------------------------------------------------------------------ #
    # Navegação                                                          #
    # ------------------------------------------------------------------ #

    def handle_button_arrow(self, button, key):
        # Seta para cima nos botões volta para a lista (último item,
        # já que os botões ficam embaixo dela). Nunca "para o lado".
        if key == Qt.Key.Key_Up:
            self.list.setFocus()

            if self.list.count() > 0:
                self.list.setCurrentRow(self.list.count() - 1)

            return True

        return super().handle_button_arrow(button, key)

    def eventFilter(self, obj, event):
        if obj == self.list and event.type() == QEvent.Type.KeyPress:
            key = event.key()

            # Seta para baixo no último item (ou lista vazia) desce
            # para os botões OK / Cancelar.
            if key == Qt.Key.Key_Down:
                if self.list.count() == 0 or self.list.currentRow() == self.list.count() - 1:
                    self.ok_btn.setFocus()
                    return True

        return super().eventFilter(obj, event)