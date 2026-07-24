from PyQt6.QtCore import QThread, pyqtSignal

from logic.backup import perform_backup
from logic.restore import perform_restore
from logic.common import OperationCancelled


class BackupThread(QThread):
    progress = pyqtSignal(int)
    success = pyqtSignal(str)
    error = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, games, destination, parent=None):
        super().__init__(parent)

        self.games = games
        self.destination = destination
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            result = perform_backup(
                self.games,
                self.destination,
                progress_callback=self.progress.emit,
                cancel_check=lambda: self._cancelled,
            )
            self.success.emit(str(result))
        except OperationCancelled:
            self.cancelled.emit()
        except Exception as e:
            self.error.emit(str(e))


class RestoreThread(QThread):
    progress = pyqtSignal(int)
    success = pyqtSignal(str)
    error = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, date_dir, overrides=None, parent=None):
        super().__init__(parent)

        self.date_dir = date_dir
        self.overrides = dict(overrides or {})
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            perform_restore(
                self.date_dir,
                overrides=self.overrides,
                progress_callback=self.progress.emit,
                cancel_check=lambda: self._cancelled,
            )
            self.success.emit(str(self.date_dir))
        except OperationCancelled:
            self.cancelled.emit()
        except Exception as e:
            self.error.emit(str(e))