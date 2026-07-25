import random
from pathlib import Path

# Arquivo gravado dentro das pastas de backup/restauradas para manter o
# UUID vivo entre dispositivos.
MARKER_FILENAME = ".marinov_id"


def is_valid_uuid(value):
    value = str(value or "").strip()
    return len(value) == 7 and value.isdigit()


def generate_uuid(existing=None):
    """
    Gera um UUID de 7 dígitos, aleatório e não sequencial,
    garantindo que não exista na coleção informada.
    """
    existing = set(str(x) for x in (existing or set()))

    while True:
        value = str(random.randint(1000000, 9999999))

        if value not in existing:
            return value


def read_marker(folder):
    """Lê o UUID gravado no marcador dentro da pasta, se existir."""
    try:
        marker = Path(folder) / MARKER_FILENAME

        if marker.is_file():
            value = marker.read_text(encoding="utf-8").strip()

            if is_valid_uuid(value):
                return value
    except Exception:
        pass

    return None


def write_marker(folder, uuid_value):
    """Grava o UUID no marcador dentro da pasta."""
    try:
        if not is_valid_uuid(uuid_value):
            return False

        folder = Path(folder)

        if not folder.is_dir():
            return False

        (folder / MARKER_FILENAME).write_text(
            str(uuid_value) + "\n",
            encoding="utf-8"
        )
        return True
    except Exception:
        return False