import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

from .common import (
    OperationCancelled,
    check_cancel,
    count_tree,
    ProgressReporter,
    copy_tree_progress,
)
from utils.paths import generalize_home, sanitize_folder_name, is_subpath
from utils.identity import write_marker


def _xml_safe(value):
    return "".join(ch for ch in str(value) if ord(ch) >= 32 or ch in "\n\r\t")


def _backup_folder_name(src, game):
    """
    O nome da pasta do backup é o nome da pasta de origem.

    Ex.: origem /var/mnt/HDD/Downloads/87948945/ -> 87948945

    Se não for possível obter o nome da pasta, usa o nome do jogo.
    """
    base = Path(src).name.strip()

    if base:
        return sanitize_folder_name(base)

    return sanitize_folder_name(game.get("name", ""))


def _write_backup_info(backup_dir, entries):
    root = ET.Element("marinov_backup_info")
    root.set("version", "2")
    root.set("created", datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"))

    for entry in entries:
        attrs = {
            "name": _xml_safe(entry.get("name", "")),
            "folder": _xml_safe(entry.get("folder", "")),
            "source": _xml_safe(entry.get("source", "")),
        }

        if entry.get("uuid"):
            attrs["uuid"] = _xml_safe(entry["uuid"])

        ET.SubElement(root, "game", attrs)

    try:
        ET.indent(root, space="  ")
    except AttributeError:
        pass

    tree = ET.ElementTree(root)
    tree.write(
        Path(backup_dir) / "backup_info.xml",
        encoding="utf-8",
        xml_declaration=True
    )


def perform_backup(games, destination, progress_callback=None, cancel_check=None):
    if not games:
        raise ValueError("Nenhum jogo selecionado para backup.")

    dest = Path(destination).expanduser().absolute()
    dest.mkdir(parents=True, exist_ok=True)

    marinov = dest / "MarinovBackup"
    marinov.mkdir(parents=True, exist_ok=True)

    now = datetime.datetime.now()
    while True:
        ts = now.strftime("%Y%m%d%H%M%S")
        backup_dir = marinov / ts
        if not backup_dir.exists():
            break
        now += datetime.timedelta(seconds=1)

    backup_dir.mkdir(parents=True, exist_ok=False)

    prepared = []
    entries = []
    used_folders = set()

    total_bytes = 0
    total_files = 0

    for game in games:
        name = str(game.get("name", "")).strip() or "SaveGame"
        uuid_value = str(game.get("uuid", "") or "")
        src = Path(game.get("path", "")).expanduser().absolute()

        if not src.exists():
            raise FileNotFoundError(f"Pasta do jogo não encontrada: {src}")

        if not src.is_dir():
            raise ValueError(f"O caminho do jogo não é uma pasta: {src}")

        if is_subpath(marinov, src):
            raise ValueError(
                f"O destino do backup não pode estar dentro da pasta de origem: {src}"
            )

        folder = _backup_folder_name(src, game)
        base = folder
        counter = 2

        while folder in used_folders or (backup_dir / folder).exists():
            folder = f"{base}_{counter}"
            counter += 1

        used_folders.add(folder)

        b, f = count_tree(src)
        total_bytes += b
        total_files += f

        entries.append({
            "name": name,
            "folder": folder,
            "source": generalize_home(src),
            "uuid": uuid_value,
        })
        prepared.append((src, backup_dir / folder, uuid_value))

    if progress_callback:
        progress_callback(0)

    reporter = ProgressReporter(total_bytes, total_files, progress_callback)

    for src, dst, uuid_value in prepared:
        check_cancel(cancel_check)
        copy_tree_progress(src, dst, reporter, cancel_check)

        # Marca a pasta do backup com o UUID do jogo. Como essa pasta é
        # copiada de volta na restauração, o UUID sobrevive a qualquer
        # transporte entre dispositivos.
        if uuid_value:
            write_marker(dst, uuid_value)

    check_cancel(cancel_check)
    _write_backup_info(backup_dir, entries)

    return str(backup_dir)