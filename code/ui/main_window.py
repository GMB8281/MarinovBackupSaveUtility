from datetime import datetime

from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QGraphicsOpacityEffect,
)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve

from .animated_stack import AnimatedStack
from .background import AmbientBackground
from .keyboard_overlay import KeyboardOverlay

from .screens import (
    MainScreen,
    BackupScreen,
    AddGameScreen,
    AddPathScreen,
    DestinationScreen,
    RestoreScreen,
    RestoreDatesScreen,
    ProgressScreen,
    MessageScreen,
    FileManagerScreen,
    ConfirmScreen,
    RestoreCustomScreen,
)

from logic.restore import list_backup_dates, get_restore_entries

DAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun",
          "jul", "ago", "set", "out", "nov", "dez"]


class MainWindow(QMainWindow):
    def __init__(self, config):
        super().__init__()

        self.config = config

        self.pending_backup_games = []
        self.pending_path_mode = None
        self.pending_restore_date = None

        self._history = []
        self._title_anim = None

        self.setWindowTitle("MarinovBackupSaveUtility")

        central = QWidget()
        central.setObjectName("appCentral")
        self.setCentralWidget(central)

        # Fundo ambiente (atrás de tudo).
        self.ambient = AmbientBackground(central)
        self.ambient.lower()

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ------------------- cabeçalho estilo PS4 --------------------- #
        header = QHBoxLayout()
        header.setContentsMargins(44, 26, 48, 4)

        self.title_label = QLabel("MarinovBackupSaveUtility")
        self.title_label.setObjectName("titleLabel")
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

        self._title_effect = QGraphicsOpacityEffect(self.title_label)
        self._title_effect.setOpacity(1.0)
        self.title_label.setGraphicsEffect(self._title_effect)

        self.clock_time = QLabel("")
        self.clock_time.setObjectName("clockTime")
        self.clock_time.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.clock_date = QLabel("")
        self.clock_date.setObjectName("clockDate")
        self.clock_date.setAlignment(Qt.AlignmentFlag.AlignRight)

        clock_box = QVBoxLayout()
        clock_box.setSpacing(0)
        clock_box.addWidget(self.clock_time)
        clock_box.addWidget(self.clock_date)

        header.addWidget(self.title_label, 1)
        header.addLayout(clock_box)

        layout.addLayout(header)

        # ------------------- pilha de telas animada ------------------- #
        self.stack = AnimatedStack(central)
        layout.addWidget(self.stack, 1)

        self.main_screen = MainScreen(
            self.show_backup_screen,
            self.show_restore_screen
        )

        self.backup_screen = BackupScreen(
            self.config,
            self.on_backup_game,
            self.show_add_game_screen,
            self.on_backup_all,
            self.on_delete_game
        )

        self.add_game_screen = AddGameScreen(
            self.on_add_game_ok,
            self.show_backup_screen,
            self.request_game_keyboard,
            self.request_game_file
        )

        self.destination_screen = DestinationScreen(
            self.config,
            self.on_destination_selected,
            self.show_add_destination_screen
        )

        self.add_path_screen = AddPathScreen(
            "Adicionar caminho",
            self.on_add_path_ok,
            self.on_add_path_cancel,
            self.request_path_file
        )

        self.restore_screen = RestoreScreen(
            self.config,
            self.on_restore_source_selected,
            self.show_add_source_screen
        )

        self.restore_dates_screen = RestoreDatesScreen(
            self.on_restore_date_selected
        )

        self.progress_screen = ProgressScreen(
            self.show_main_screen
        )

        self.message_screen = MessageScreen()
        self.file_screen = FileManagerScreen()
        self.confirm_screen = ConfirmScreen()

        self.restore_custom_screen = RestoreCustomScreen(
            self.on_restore_custom_ok,
            self.on_restore_custom_cancel,
            self.request_restore_file
        )

        self.stack.addWidget(self.main_screen)
        self.stack.addWidget(self.backup_screen)
        self.stack.addWidget(self.add_game_screen)
        self.stack.addWidget(self.destination_screen)
        self.stack.addWidget(self.add_path_screen)
        self.stack.addWidget(self.restore_screen)
        self.stack.addWidget(self.restore_dates_screen)
        self.stack.addWidget(self.progress_screen)
        self.stack.addWidget(self.message_screen)
        self.stack.addWidget(self.file_screen)
        self.stack.addWidget(self.confirm_screen)
        self.stack.addWidget(self.restore_custom_screen)

        # ------------- teclado virtual como overlay (PS4) ------------- #
        self.keyboard_overlay = KeyboardOverlay(central)

        # ---------------------------- relógio ------------------------- #
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

        self.show_main_screen()

    # ------------------------------------------------------------------ #
    # Visual                                                             #
    # ------------------------------------------------------------------ #

    def resizeEvent(self, event):
        central = self.centralWidget()

        if hasattr(self, "ambient"):
            self.ambient.setGeometry(0, 0, central.width(), central.height())

        if hasattr(self, "keyboard_overlay"):
            self.keyboard_overlay.setGeometry(0, 0, central.width(), central.height())

        super().resizeEvent(event)

    def _update_clock(self):
        now = datetime.now()

        self.clock_time.setText(now.strftime("%H:%M"))
        self.clock_date.setText(
            f"{DAYS[now.weekday()]}, {now.day} de {MONTHS[now.month - 1]} de {now.year}"
        )

    def _animate_title(self, text):
        if self._title_anim is not None:
            self._title_anim.stop()
            self._title_anim.deleteLater()

        effect = self._title_effect

        anim = QPropertyAnimation(effect, b"opacity")
        anim.setDuration(320)
        anim.setKeyValueAt(0.0, effect.opacity())
        anim.setKeyValueAt(0.45, 0.0)
        anim.setKeyValueAt(1.0, 1.0)
        anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        QTimer.singleShot(130, lambda: self.title_label.setText(text))

        anim.start()
        self._title_anim = anim

    # ------------------------------------------------------------------ #
    # Navegação (com direção automática da transição)                    #
    # ------------------------------------------------------------------ #

    def _change(self, screen):
        current = self.stack.currentWidget()

        if current is not screen:
            if screen in self._history:
                # Voltando: a transição desliza para a direita.
                back = True

                while self._history and self._history[-1] is not screen:
                    self._history.pop()

                if self._history:
                    self._history.pop()
            else:
                # Avançando: a transição desliza para a esquerda.
                back = False

                if current is not None:
                    self._history.append(current)

            self.stack.show_screen(screen, back=back)

        self._animate_title(screen.screen_title)
        screen.on_show()

    def show_main_screen(self):
        self._change(self.main_screen)

    def show_backup_screen(self):
        self._change(self.backup_screen)

    def show_restore_screen(self):
        self._change(self.restore_screen)

    def show_destination_screen(self):
        self._change(self.destination_screen)

    def show_add_game_screen(self):
        self.add_game_screen.reset()
        self._change(self.add_game_screen)

    def show_add_destination_screen(self):
        self.pending_path_mode = "destination"
        self.add_path_screen.screen_title = "Adicionar destino"
        self.add_path_screen.reset()
        self._change(self.add_path_screen)

    def show_add_source_screen(self):
        self.pending_path_mode = "source"
        self.add_path_screen.screen_title = "Adicionar origem"
        self.add_path_screen.reset()
        self._change(self.add_path_screen)

    def show_message(self, title, text, on_ok=None):
        if on_ok is None:
            on_ok = self.show_main_screen

        self.message_screen.setup(title, text, on_ok)
        self._change(self.message_screen)

    # ------------------------------------------------------------------ #
    # Janelas internas (teclado em overlay + explorador em tela)         #
    # ------------------------------------------------------------------ #

    def _open_keyboard(self, title, initial, on_accept):
        self.keyboard_overlay.open(title, initial, on_accept, None)

    def _open_file(self, start_path, on_accept, return_screen):
        def accept(path):
            self._change(return_screen)
            on_accept(path)

        def cancel():
            self._change(return_screen)

        self.file_screen.setup(start_path, accept, cancel)
        self._change(self.file_screen)

    def request_game_keyboard(self, initial, callback):
        self._open_keyboard("Digite o nome do jogo", initial, callback)

    def request_game_file(self, start_path, callback):
        self._open_file(start_path, callback, self.add_game_screen)

    def request_path_file(self, start_path, callback):
        self._open_file(start_path, callback, self.add_path_screen)

    def request_restore_file(self, start_path, callback):
        self._open_file(start_path, callback, self.restore_custom_screen)

    # ------------------------------------------------------------------ #
    # Fluxo de backup                                                    #
    # ------------------------------------------------------------------ #

    def on_backup_game(self, game):
        self.pending_backup_games = [game]
        self.show_destination_screen()

    def on_backup_all(self):
        if not self.config.games:
            self.show_message(
                "Backup",
                "Nenhum jogo cadastrado.",
                self.show_backup_screen
            )
            return

        self.pending_backup_games = list(self.config.games)
        self.show_destination_screen()

    def on_destination_selected(self, path):
        if not self.pending_backup_games:
            self.show_backup_screen()
            return

        self.progress_screen.start_backup(
            self.pending_backup_games,
            path
        )

        self._change(self.progress_screen)

    def on_add_game_ok(self, name, path):
        if self.config.add_game(name, path):
            self.show_backup_screen()
        else:
            self.show_message(
                "Adicionar jogo",
                "Não foi possível adicionar o jogo. Verifique nome e caminho.",
                lambda: self._change(self.add_game_screen)
            )

    def on_delete_game(self, game):
        def do_remove():
            self.config.remove_game(game)
            self.show_backup_screen()

        def do_cancel():
            self.show_backup_screen()

        self.confirm_screen.setup(
            "Remover jogo",
            f"Remover \"{game.get('name', '')}\" da lista de backup?\n\nNenhum arquivo será apagado.",
            do_remove,
            do_cancel
        )
        self._change(self.confirm_screen)

    def on_add_path_ok(self, path):
        if self.pending_path_mode == "destination":
            if not self.config.add_destination(path):
                self.show_message(
                    "Adicionar destino",
                    "Não foi possível adicionar o destino.",
                    lambda: self._change(self.add_path_screen)
                )
                return

            self.show_destination_screen()

        elif self.pending_path_mode == "source":
            if not self.config.add_source(path):
                self.show_message(
                    "Adicionar origem",
                    "Não foi possível adicionar a origem.",
                    lambda: self._change(self.add_path_screen)
                )
                return

            self.show_restore_screen()

        else:
            self.show_main_screen()

    def on_add_path_cancel(self):
        if self.pending_path_mode == "destination":
            self.show_destination_screen()
        elif self.pending_path_mode == "source":
            self.show_restore_screen()
        else:
            self.show_main_screen()

    # ------------------------------------------------------------------ #
    # Fluxo de restauração                                               #
    # ------------------------------------------------------------------ #

    def on_restore_source_selected(self, path):
        dates = list_backup_dates(path)

        if not dates:
            self.show_message(
                "Restaurar",
                "Nenhum backup encontrado nesta origem.",
                self.show_restore_screen
            )
            return

        if len(dates) == 1:
            self.on_restore_date_selected(str(dates[0]))
        else:
            self.restore_dates_screen.set_dates(dates)
            self._change(self.restore_dates_screen)

    def on_restore_date_selected(self, date_path):
        self.pending_restore_date = str(date_path)

        self.confirm_screen.setup(
            "Restaurar",
            "Deseja customizar o destino da restauração?",
            self.on_customize_yes,
            self.on_customize_no
        )
        self._change(self.confirm_screen)

    def on_customize_yes(self):
        try:
            entries = get_restore_entries(self.pending_restore_date)
        except Exception as e:
            self.show_message(
                "Restaurar",
                f"Erro ao ler o backup: {e}",
                self.show_restore_screen
            )
            return

        if not entries:
            self.show_message(
                "Restaurar",
                "Este backup não contém jogos.",
                self.show_restore_screen
            )
            return

        # Pré-preenche com os destinos salvos anteriormente (por UUID).
        for entry in entries:
            uuid_value = entry.get("uuid")
            saved = self.config.get_restore_override(uuid_value) if uuid_value else None
            entry["custom_target"] = saved

        self.restore_custom_screen.set_entries(entries)
        self._change(self.restore_custom_screen)

    def on_customize_no(self):
        # Usa os destinos permanentes salvos por UUID. Se não houver
        # destino salvo para um jogo, o destino original é usado.
        self.start_restore(
            self.pending_restore_date,
            dict(self.config.restore_overrides)
        )

    def on_restore_custom_ok(self, entries):
        overrides = {}

        for entry in entries:
            uuid_value = entry.get("uuid")
            custom = entry.get("custom_target")

            if uuid_value and custom:
                overrides[uuid_value] = custom

        # Salva permanentemente a associação UUID -> destino.
        self.config.set_restore_overrides(overrides)

        self.start_restore(self.pending_restore_date, overrides)

    def on_restore_custom_cancel(self):
        self.show_restore_screen()

    def start_restore(self, date_path, overrides=None):
        self.progress_screen.start_restore(date_path, overrides)
        self._change(self.progress_screen)

    # ------------------------------------------------------------------ #
    # Teclas globais (voltar)                                            #
    # ------------------------------------------------------------------ #

    def keyPressEvent(self, event):
        # Com o teclado aberto, quem resolve as teclas é o overlay.
        if self.keyboard_overlay.isVisible():
            super().keyPressEvent(event)
            return

        current = self.stack.currentWidget()
        key = event.key()

        if current == self.progress_screen:
            if key in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
                if current.ok_btn.isVisible():
                    current.ok_clicked()
                return

        # MessageScreen e ConfirmScreen resolvem o próprio B/Esc.
        if current == self.message_screen:
            super().keyPressEvent(event)
            return

        if current == self.confirm_screen:
            super().keyPressEvent(event)
            return

        if current == self.file_screen:
            super().keyPressEvent(event)
            return

        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace):
            if current == self.main_screen:
                self.close()
                return

            if current == self.backup_screen:
                self.show_main_screen()
                return

            if current == self.add_game_screen:
                self.show_backup_screen()
                return

            if current == self.destination_screen:
                self.show_backup_screen()
                return

            if current == self.add_path_screen:
                self.on_add_path_cancel()
                return

            if current == self.restore_screen:
                self.show_main_screen()
                return

            if current == self.restore_dates_screen:
                self.show_restore_screen()
                return

            if current == self.restore_custom_screen:
                self.on_restore_custom_cancel()
                return

        super().keyPressEvent(event)