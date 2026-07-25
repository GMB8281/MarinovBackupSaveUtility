import json
import os
from pathlib import Path

from .identity import generate_uuid, read_marker, is_valid_uuid


def _default_config_path():
    try:
        base = Path.home() / ".config" / "MarinovBackupSaveUtility"
    except Exception:
        base = Path.cwd() / ".config" / "MarinovBackupSaveUtility"
    return base / "config.json"


class AppConfig:
    def __init__(self, path=None):
        self.path = Path(path) if path else _default_config_path()
        self.data = {
            "games": [],
            "destinations": [],
            "sources": [],
            "restore_overrides": {},
        }
        self.load()

    def load(self):
        try:
            if self.path.exists():
                loaded = json.loads(self.path.read_text(encoding="utf-8"))

                for key in ("games", "destinations", "sources"):
                    if key in loaded and isinstance(loaded[key], list):
                        self.data[key] = loaded[key]

                if isinstance(loaded.get("restore_overrides"), dict):
                    self.data["restore_overrides"] = loaded["restore_overrides"]
        except Exception:
            pass

        self._migrate()

    def _migrate(self):
        # Garante que todos os jogos tenham UUID (inclusive configs antigas).
        changed = False

        for game in self.data["games"]:
            if not is_valid_uuid(game.get("uuid")):
                game["uuid"] = self._new_uuid()
                changed = True

        if changed:
            self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    @property
    def games(self):
        return self.data["games"]

    @property
    def destinations(self):
        return self.data["destinations"]

    @property
    def sources(self):
        return self.data["sources"]

    @property
    def restore_overrides(self):
        return self.data["restore_overrides"]

    def _existing_uuids(self):
        existing = set()

        for game in self.data["games"]:
            value = str(game.get("uuid") or "")
            if value:
                existing.add(value)

        for key in self.data["restore_overrides"]:
            existing.add(str(key))

        return existing

    def _new_uuid(self):
        return generate_uuid(self._existing_uuids())

    def add_game(self, name, path):
        name = str(name or "").strip()
        path = os.path.abspath(os.path.expanduser(str(path or "")))

        if not name or not path or not os.path.isdir(path):
            return False

        for game in self.data["games"]:
            if game.get("path") == path:
                game["name"] = name

                if not is_valid_uuid(game.get("uuid")):
                    game["uuid"] = self._new_uuid()

                self.save()
                return True

        # Se a pasta já foi restaurada pelo aplicativo, reaproveita o UUID
        # do marcador. Isso mantém o mesmo UUID entre dispositivos.
        uuid_value = read_marker(path) or self._new_uuid()

        self.data["games"].append({
            "name": name,
            "path": path,
            "uuid": uuid_value,
        })
        self.save()
        return True

    def remove_game(self, game):
        """
        Remove um jogo da lista de backup.

        IMPORTANTE: isso remove apenas o cadastro do aplicativo.
        Nenhum arquivo do disco é apagado.
        """
        if isinstance(game, dict):
            path = game.get("path")
        else:
            path = str(game)

        if not path:
            return False

        before = len(self.data["games"])

        self.data["games"] = [
            g for g in self.data["games"]
            if g.get("path") != path
        ]

        if len(self.data["games"]) != before:
            self.save()
            return True

        return False

    def _add_path(self, key, path):
        path = os.path.abspath(os.path.expanduser(str(path or "")))

        if not path or not os.path.isdir(path):
            return False

        if path not in self.data[key]:
            self.data[key].append(path)
            self.save()

        return True

    def add_destination(self, path):
        return self._add_path("destinations", path)

    def add_source(self, path):
        return self._add_path("sources", path)

    def get_restore_override(self, uuid_value):
        return self.data["restore_overrides"].get(str(uuid_value))

    def set_restore_override(self, uuid_value, path):
        if not is_valid_uuid(uuid_value):
            return False

        path = os.path.abspath(os.path.expanduser(str(path or "")))

        if not path:
            return False

        self.data["restore_overrides"][str(uuid_value)] = path
        self.save()
        return True

    def set_restore_overrides(self, mapping):
        for uuid_value, path in (mapping or {}).items():
            self.set_restore_override(uuid_value, path)