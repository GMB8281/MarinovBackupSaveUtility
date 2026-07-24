import os
import shutil
from pathlib import Path


class OperationCancelled(Exception):
    pass


def check_cancel(cancel_check):
    if cancel_check is not None and cancel_check():
        raise OperationCancelled("Operação cancelada pelo usuário.")


def safe_remove(path):
    p = Path(path)

    if p.is_symlink() or p.is_file():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p)


def count_tree(path):
    total_bytes = 0
    total_files = 0
    p = Path(path)

    if not p.exists():
        return 0, 0

    for root, dirs, files in os.walk(p, followlinks=False):
        for d in dirs:
            dp = Path(root) / d
            if dp.is_symlink():
                total_files += 1

        for f in files:
            fp = Path(root) / f
            total_files += 1

            if not fp.is_symlink():
                try:
                    total_bytes += fp.stat().st_size
                except OSError:
                    pass

    return total_bytes, total_files


class ProgressReporter:
    def __init__(self, total_bytes, total_files, callback=None):
        self.total_bytes = max(0, int(total_bytes or 0))
        self.total_files = max(0, int(total_files or 0))
        self.callback = callback

        self.done_bytes = 0
        self.done_files = 0
        self.last_percent = -1

        self._emit(force=0)

    def add_bytes(self, n):
        self.done_bytes += max(0, int(n or 0))
        self._emit()

    def add_file(self):
        self.done_files += 1
        self._emit()

    def _emit(self, force=None):
        if force is not None:
            percent = int(force)
        elif self.total_bytes > 0:
            percent = int(min(100, (self.done_bytes * 100) / self.total_bytes))
        elif self.total_files > 0:
            percent = int(min(100, (self.done_files * 100) / self.total_files))
        else:
            percent = 100

        percent = max(0, min(100, percent))

        if percent != self.last_percent:
            self.last_percent = percent
            if self.callback is not None:
                self.callback(percent)


def _copy_file_progress(src, dst, reporter, cancel_check, chunk_size=1024 * 1024):
    src = Path(src)
    dst = Path(dst)

    check_cancel(cancel_check)

    safe_remove(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)

    try:
        size = src.stat().st_size
    except OSError:
        size = 0

    if size == 0:
        with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
            while True:
                check_cancel(cancel_check)
                buf = fsrc.read(chunk_size)
                if not buf:
                    break
                fdst.write(buf)

        reporter.add_file()
    else:
        with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
            while True:
                check_cancel(cancel_check)
                buf = fsrc.read(chunk_size)
                if not buf:
                    break
                fdst.write(buf)
                reporter.add_bytes(len(buf))

        reporter.add_file()

    try:
        shutil.copystat(src, dst)
    except OSError:
        pass


def copy_tree_progress(src, dst, reporter, cancel_check):
    src = Path(src)
    dst = Path(dst)

    if not src.exists():
        raise FileNotFoundError(f"Pasta não encontrada: {src}")

    if not src.is_dir():
        raise ValueError(f"Não é uma pasta: {src}")

    check_cancel(cancel_check)

    dst.mkdir(parents=True, exist_ok=True)

    try:
        shutil.copystat(src, dst)
    except OSError:
        pass

    for root, dirs, files in os.walk(src, followlinks=False):
        check_cancel(cancel_check)

        rel = Path(root).relative_to(src)
        target_root = dst / rel
        target_root.mkdir(parents=True, exist_ok=True)

        # Pastas que são symlinks
        for d in dirs:
            s = Path(root) / d
            t = target_root / d

            if s.is_symlink():
                check_cancel(cancel_check)

                try:
                    link = os.readlink(s)
                    safe_remove(t)
                    os.symlink(link, t)
                except OSError:
                    pass

                reporter.add_file()

        # Arquivos
        for f in files:
            s = Path(root) / f
            t = target_root / f

            if s.is_symlink():
                check_cancel(cancel_check)

                try:
                    link = os.readlink(s)
                    safe_remove(t)
                    os.symlink(link, t)
                except OSError:
                    pass

                reporter.add_file()
            else:
                _copy_file_progress(s, t, reporter, cancel_check)