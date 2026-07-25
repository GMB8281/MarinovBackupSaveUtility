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
from utils.paths import expand_home_token, sanitize_folder_name, is_subpath
from utils.identity import write_marker


def _is_timestamp_name(name):
    name = str(name)

    if len(name) != 14 or not name.isdigit():
        return False

    try:
        datetime.datetime.strptime(name, "%Y%m%d%H%M%S")
        return True
    except ValueError:
        return False


def list_backup_dates(source):
    source = Path(source).expanduser().absolute()

    if not source.is_dir():
        return []

    if (source / "backup_info.xml").is_file() and _is_timestamp_name(source.name):
        return [source]

    roots = []

    marinov = source / "MarinovBackup"
    if marinov.is_dir():
        roots.append(marinov)

    if source.name == "MarinovBackup":
        roots.append(source)

    roots.append(source)

    candidates = []
    seen = set()

    for root in roots:
        if not root.is_dir():
            continue

        try:
            for d in root.iterdir():
                if (
                    d.is_dir()
                    and _is_timestamp_name(d.name)
                    and (d / "backup_info.xml").is_file()
                ):
                    key = str(d)
                    if key not in seen:
                        seen.add(key)
                        candidates.append(d)
        except (PermissionError, OSError):
            pass

    candidates.sort(key=lambda p: p.name, reverse=True)
    return candidates


def read_backup_info(date_dir):
    date_dir = Path(date_dir)
    info_file = date_dir / "backup_info.xml"

    if not info_file.is_file():
        raise FileNotFoundError(f"Arquivo de informações não encontrado: {info_file}")

    tree = ET.parse(info_file)
    root = tree.getroot()

    entries = []

    for game in root.findall("game"):
        name = game.get("name") or game.get("folder") or "SaveGame"
        folder = game.get("folder") or sanitize_folder_name(name)
        source = game.get("source") or ""
        uuid_value = game.get("uuid") or ""

        entries.append({
            "name": name,
            "folder": folder,
            "source": source,
            "uuid": uuid_value,
        })

    return entries


def get_restore_entries(date_dir):
    """
    Retorna os jogos do backup com o destino padrão já expandido,
    prontos para a tela de customização.
    """
    date_dir = Path(date_dir).expanduser().absolute()

    entries = read_backup_info(date_dir)

    result = []

    for entry in entries:
        default_target = ""

        if entry["source"]:
            default_target = str(
                Path(expand_home_token(entry["source"])).expanduser().absolute()
            )

        result.append({
            "name": entry["name"],
            "folder": entry["folder"],
            "uuid": entry.get("uuid", ""),
            "source": entry["source"],
            "default_target": default_target,
        })

    return result


def perform_restore(date_dir, overrides=None, progress_callback=None, cancel_check=None):
    date_dir = Path(date_dir).expanduser().absolute()
    overrides = dict(overrides or {})

    entries = read_backup_info(date_dir)

    if not entries:
        raise ValueError("Este backup não contém jogos.")

    prepared = []
    total_bytes = 0
    total_files = 0

    for entry in entries:
        src = date_dir / entry["folder"]

        if not src.exists():
            raise FileNotFoundError(f"Pasta de backup não encontrada: {src}")

        uuid_value = str(entry.get("uuid") or "")

        override_path = overrides.get(uuid_value) if uuid_value else None

        if override_path:
            target = Path(override_path).expanduser().absolute()
        else:
            if not entry["source"]:
                raise ValueError("Caminho de origem ausente no backup_info.xml.")

            target = Path(expand_home_token(entry["source"])).expanduser().absolute()

        if is_subpath(target, date_dir):
            raise ValueError(
                "O destino da restauração não pode estar dentro da própria pasta de backup."
            )

        b, f = count_tree(src)
        total_bytes += b
        total_files += f

        prepared.append((src, target, uuid_value))

    if progress_callback:
        progress_callback(0)

    reporter = ProgressReporter(total_bytes, total_files, progress_callback)

    for src, target, uuid_value in prepared:
        check_cancel(cancel_check)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_tree_progress(src, target, reporter, cancel_check)

        # Grava o UUID dentro da pasta restaurada. Assim, se essa pasta for
        # adicionada como jogo neste dispositivo, o mesmo UUID é reaproveitado,
        # mantendo o ciclo backup -> restauração -> backup sustentável.
        if uuid_value:
            write_marker(target, uuid_value)

    return True